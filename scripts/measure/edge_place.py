"""Place and height of the ground edges, from many photographs at once. For measurement only; it changes no layout file.

PYTHONPATH=src:. .venv/bin/python scripts/measure/edge_place.py walk --output work/edges_walk.json

An edge drawn at a wrong height appears beside its true place, by the height error times the slope of the view. Each
photograph gives one cross profile of the edge at the height of the scene. The pair of shift and height error that lines
up the colour steps of all photographs wins, and it changes only slowly along the edge.

Kinds: walk (walks to gravel or grass), seam (concrete, pavers, driveways, aprons, bridge and disk to other paving),
gravel (gravel to grass), edge (road to gravel or grass), joint (gutter to road), face (curb to gutter), back (curb to
what lies behind it). Each row of the output is one edge: its samples xy, the normal away from the named surface, the
shift t and the height error dz in metres (+ = the edge lies further out, or higher, than in the scene), the agreement
q of the photographs from 0 to 1, the agreement q0 of the scene as it is, the spread st of t in metres, the range of
view slopes, and the number of photographs k. Trust samples with q > 0.35, st < 0.1 and a range above 2; look at the
others on strips (edge_ortho.py). Build the mesh first. About ten minutes for all walks with 28 processes.
"""
import argparse
from collections import defaultdict
import json
from multiprocessing import get_context
from pathlib import Path

import cv2
import matplotlib.tri as mtri
import numpy as np
from scipy.ndimage import gaussian_filter1d
import shapely as sh

import edge_ortho
from mcity import WORK
from mcity.layout import surfaces
from components.road.sidewalk.profile import height

STEP = .5                               # metres between samples along an edge
ACROSS = np.arange(-1.3, 1.3, .01)      # the cross profile
ALONG = np.linspace(-.35, .35, 8)       # and the points whose median colour it takes
RISE = np.arange(-.24, .241, .01)       # height errors that are tried
STEEPEST = 6.5                          # largest slope of a view, metres sideways per metre of height
PER_SLOPE = 4                           # photographs of one camera with a similar slope
PAVED = 'segment', 'intersection', 'roundabout', 'crossing', 'pad', 'highway'
SEAMS = ('segment_concrete', 'highway_concrete', 'segment_paver', 'segment_driveway', 'segment_apron', 'pad_concrete',
         'bridge', 'roundabout_blue', 'roundabout_apron')
# Kind: largest shift, where the colours of both sides are read (inside from, to, outside from, to), pull towards the scene.
KINDS = {'walk': (.9, (-.75, -.25, .35, 1.), .03), 'seam': (.45, (-.7, -.15, .15, .7), .12), 'gravel': (.7, (-.4, -.12, .2, .8), .03),
         'edge': (.6, (-.8, -.2, .15, .5), .05), 'joint': (.35, (-.3, -.07, .12, .7), .12), 'back': (.35, (-.2, -.04, .12, .7), .12),
         'face': (.35, (-.15, -.03, .06, .3), .12)}
VIEWS = {}


def load_views(only=None):
    for drive, load in (('n24', edge_ortho.november_views), ('fns', edge_ortho.july_views)):
        if only not in (None, drive):
            continue
        views, lens = load(.7)
        VIEWS[drive] = (views, lens, edge_ortho.hoods(views), np.array([v['pose'][:3, 3] for v in views]), np.array([v['pose'][:2, 2] for v in views]))


def layers():
    """The surfaces as they are seen: the later ones cover the earlier ones."""
    drawn, covered, seen = surfaces(), sh.Polygon(), {}
    for name in reversed(drawn):
        shape = sh.make_valid(drawn[name])
        seen[name] = shape.difference(covered)
        covered = sh.union_all([covered, shape])
    return seen


def boundaries(kind, seen):
    """(name, surface, line) of every edge of this kind that is longer than 1.2 m."""
    def some(*starts):
        return sh.union_all([sh.make_valid(v) for k, v in seen.items() if k.startswith(starts)])

    def between(a, b):
        return a.boundary.intersection(b.buffer(.03))
    grass = sh.box(-75, -48, 215, 400).difference(some('').buffer(.004))
    gravel, road, walk, gutter = (some(*n) for n in (('gravel',), PAVED, ('sidewalk',), ('curb_gutter',)))
    curb = sh.union_all([seen[k] for k in ('curb', 'curb_drop', 'curb_path') if k in seen])
    if kind == 'walk':
        free = walk.boundary.difference(some('curb').buffer(.05))
        found = [('walk to gravel', walk, free.intersection(gravel.buffer(.03))),
                 ('walk to grass', walk, free.difference(gravel.buffer(.03)).difference(road.buffer(.03)))]
    elif kind == 'gravel':
        found = [('gravel to grass', gravel, between(gravel, grass))]
    elif kind == 'edge':
        found = [('road to gravel', road, between(road, gravel)), ('road to grass', road, between(road, grass))]
    elif kind == 'joint':
        found = [('gutter to road', gutter, between(gutter, road))]
    elif kind == 'face':
        found = [('curb to gutter', curb, between(curb, gutter))]
    elif kind == 'back':
        found = [(f'curb to {name}', curb, between(curb, other)) for name, other in (('grass', grass), ('gravel', gravel), ('walk', walk))]
    else:
        found = [(name, seen[name], between(seen[name], sh.union_all([gutter, *(v for k, v in seen.items() if k.startswith(PAVED) and k != name)])))
                 for name in SEAMS if name in seen]
    for name, area, line in found:
        for part in sh.get_parts(sh.line_merge(line) if line.geom_type == 'MultiLineString' else line):
            if part.geom_type == 'LineString' and part.length > 1.2:
                yield name, area, part


class Top:
    """Height of the finished surface: the mesh with its curbs, walks and ramps."""
    def __init__(self):
        self.site = dict(np.load(WORK/'site.npz'))
        self.xy, self.tri = self.site['xyz'][:, :2], self.site['tri']
        self.centre = self.xy[self.tri].mean(1)

    def __call__(self, p):
        middle = p.mean(0)
        near = np.flatnonzero(abs(self.centre-middle).max(1) < abs(p-middle).max()+3)
        nodes, index = np.unique(self.tri[near], return_inverse=True)
        found = mtri.Triangulation(*self.xy[nodes].T, index.reshape(-1, 3)).get_trifinder()(*p.T)
        k = near[np.maximum(found, 0)]
        a, b, c = self.xy[self.tri[k]].transpose(1, 0, 2)
        cross = lambda u, v: u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0]
        weight = np.stack([cross(b-p, c-p), cross(c-p, a-p), cross(a-p, b-p)], 1)/cross(b-a, c-a)[:, None]
        z = np.stack([self.site['xyz'][self.tri[k][:, j], 2]+height(self.site, self.site['delta'][k], self.tri[k][:, j]) for j in range(3)], 1)
        return np.where(found < 0, np.nan, (weight*z).sum(1))


def sample(name, area, line, top):
    s = np.arange(.25, line.length, STEP)
    if len(s) < 2:
        return None
    at = lambda t: sh.get_coordinates(sh.line_interpolate_point(line, np.clip(t, 0, line.length)))
    q, along = at(s), at(s+.4)-at(s-.4)
    along /= np.linalg.norm(along, axis=1)[:, None]
    out = np.stack([-along[:, 1], along[:, 0]], 1)
    if sh.contains_xy(area, *(q+.08*out).T).mean() > .5:
        out = -out
    z = np.concatenate([top(q[i:i+40]-.06*out[i:i+40]) for i in range(0, len(q), 40)])
    ok = np.isfinite(z)
    return dict(name=name, s=s, q=q, out=out, along=along, z=np.interp(s, s[ok], z[ok]))


def choose(place):
    """Photographs of one sample, from near and far and from as many slopes as there are."""
    q, out, z = place
    picked = []
    for drive, (views, _, _, at, axis) in VIEWS.items():
        d = q-at[:, :2]
        far2, ahead = (d**2).sum(1), (d*axis).sum(1)
        near = np.flatnonzero((far2 < 26**2) & (ahead > .8))
        slope = ((q-at[near, :2])@out)/(at[near, 2]-z)
        bins = defaultdict(list)
        for j in np.argsort(far2[near]):
            key = int(np.floor(slope[j]/1.2)), views[near[j]]['cam']
            if abs(slope[j]) <= STEEPEST and len(bins[key]) < PER_SLOPE:
                bins[key].append((drive, int(near[j])))
        picked += [v for b in bins.values() for v in b]
    return picked


def profiles(job):
    """Colour across the edge at every sample this photograph shows: (sample, slope, metres per pixel, colours)."""
    drive, i, places = job
    views, lens, hood, at, _ = VIEWS[drive]
    view, mask, image, found = views[i], hood[views[i]['cam']], None, []
    for n, q, out, along, z in places:
        p = q+ACROSS[:, None, None]*out+ALONG[None, :, None]*along
        uv, deep = edge_ortho.project(np.c_[p.reshape(-1, 2), np.full(p[..., 0].size, z)], view['pose'], *lens[view['cam']])
        uv = np.clip(uv, -1e6, 1e6).astype('f').reshape(*p.shape)
        ok = ((uv > 3) & (uv < [1915, 1195])).all(-1) & (deep.reshape(p.shape[:2]) > .6)
        if ok[30:-30].mean() < .98:
            continue
        if mask is not None and np.asarray(mask)[np.clip(uv[..., 1], 0, 1199).astype(int), np.clip(uv[..., 0], 0, 1919).astype(int)].any():
            continue
        if image is None:
            image = cv2.GaussianBlur(cv2.imread(str(view['file'])), (3, 3), 0)
        lab = cv2.cvtColor(cv2.remap(image, uv[..., 0], uv[..., 1], cv2.INTER_LINEAR), cv2.COLOR_BGR2LAB).astype('f')
        colour = np.median(lab, 1)
        colour[~ok.all(1)] = np.nan
        pixels = np.linalg.norm(np.diff(uv[:, 4], axis=0), axis=1)[100:160].mean()
        found.append((n, float((q-at[i, :2])@out/(at[i, 2]-z)), .01/max(pixels, .05), colour.astype('f2')))
    return found


def agreement(job):
    """Mean strength of the colour step over all photographs, for every shift and height error of one sample."""
    rows, shifts, sides = job
    rows = [r for r in rows if abs(r[0]) <= STEEPEST]
    crowd = np.bincount([int(np.floor(r[0]))+8 for r in rows], minlength=20)
    total, weights, slopes = np.zeros((len(shifts), len(RISE)), 'f'), 0., []
    for slope, size, colour in rows:
        ok = np.isfinite(colour[:, 0])
        if ok.mean() < .8:
            continue
        c = np.stack([np.interp(ACROSS, ACROSS[ok], colour[ok, k].astype('f')) for k in range(3)], 1)*[.7, 1.6, 1.3]
        inside = np.median(c[(ACROSS > sides[0]) & (ACROSS < sides[1])], 0)
        step = np.median(c[(ACROSS > sides[2]) & (ACROSS < sides[3])], 0)-inside
        contrast = np.linalg.norm(step)
        if contrast < 6:
            continue
        blur = max(2.5, size/.01*.7, abs(slope)*.8)
        edge = gaussian_filter1d(np.clip((c-inside)@step/contrast**2, -.5, 1.5), blur, order=1)*blur*2.5
        weight = 1/(1+(size/.05)**2+(slope/6)**2)*min(1, contrast/20)/np.sqrt(crowd[int(np.floor(slope))+8])
        total += weight*np.interp(shifts[:, None]+slope*RISE[None], ACROSS, np.clip(edge, 0, 1.2), left=0, right=0)
        weights += weight
        slopes.append(slope)
    return total/max(weights, 1e-6), weights, slopes


def follow(score):
    """Best path through (sample, shift, height error) that moves at most 6 cm sideways and 1 cm in height per sample."""
    moves = [(a, b, .0035*abs(a)+.012*abs(b)) for a in range(-6, 7) for b in (-1, 0, 1)]
    best, back = score[0], []
    for row in score[1:]:
        value, came = np.full(best.shape, -99., 'f'), np.zeros(best.shape, 'i2')
        for k, (a, b, cost) in enumerate(moves):
            moved = np.full(best.shape, -99., 'f')
            moved[max(0, a):len(best)+min(0, a), max(0, b):best.shape[1]+min(0, b)] = \
                best[max(0, -a):len(best)+min(0, -a), max(0, -b):best.shape[1]+min(0, -b)]-cost
            better = moved > value
            value[better], came[better] = moved[better], k
        best = row+value
        back.append(came)
    path = [np.unravel_index(best.argmax(), best.shape)]
    for came in reversed(back):
        a, b, _ = moves[came[path[-1]]]
        path.append((path[-1][0]-a, path[-1][1]-b))
    return np.array(path[::-1])


def result(edge, scores, counts, shifts, pull):
    weight = np.minimum([s[1] for s in scores], 3)[:, None, None]
    smooth = lambda a, by: gaussian_filter1d(a, by, axis=0, mode='nearest')
    score = smooth(np.stack([s[0] for s in scores])*weight, 1.5)/np.maximum(smooth(weight, 1.5), 1e-6)
    path = follow(score-.1*(RISE/.12)**2-pull*(shifts[:, None]/.5)**2)
    n = np.arange(len(score))
    q = score[n, path[:, 0], path[:, 1]]
    spread = (score.max(2) > q[:, None]-.05).sum(1)*.01/2
    slopes = [np.ptp(np.percentile(s[2] or [0], [8, 92])) for s in scores]
    flat = lambda a, digits=3: np.round(np.asarray(a, float), digits).tolist()
    return dict(name=edge['name'], s=flat(edge['s'], 2), xy=flat(edge['q']), normal=flat(edge['out'], 4), t=flat(smooth(shifts[path[:, 0]], 1.)),
                dz=flat(smooth(RISE[path[:, 1]], 1.)), q=flat(q), q0=flat(score[:, abs(shifts).argmin(), abs(RISE).argmin()]),
                st=flat(spread), slopes=flat(slopes, 1), k=counts)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('kind', choices=KINDS)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--box', type=float, nargs=4, help='x0 y0 x1 y1: only edges whose middle lies here')
    ap.add_argument('--drive', choices=('fns', 'n24'), help='photos of one drive only: fns is July, n24 November')
    ap.add_argument('--jobs', type=int, default=28)
    opts = ap.parse_args()
    reach, sides, pull = KINDS[opts.kind]
    shifts, top = np.arange(-reach, reach+.001, .01), Top()
    edges = []
    for name, area, line in boundaries(opts.kind, layers()):
        x, y = line.interpolate(.5, normalized=True).coords[0]
        if not opts.box or (opts.box[0] < x < opts.box[2] and opts.box[1] < y < opts.box[3]):
            edges.append(sample(name, area, line, top))
    edges = [e for e in edges if e]
    places = [(e['q'][j], e['out'][j], e['along'][j], e['z'][j]) for e in edges for j in range(len(e['s']))]
    print(len(edges), 'edges', len(places), 'samples', flush=True)
    load_views(opts.drive)
    cv2.setNumThreads(1)
    with get_context('fork').Pool(opts.jobs) as pool:
        by_photo, rows = defaultdict(list), [[] for _ in places]
        for n, (place, views) in enumerate(zip(places, pool.map(choose, [(p[0], p[1], p[3]) for p in places], 16))):
            for v in views:
                by_photo[v].append((n, *place))
        for found in pool.imap_unordered(profiles, [(*v, p) for v, p in by_photo.items()], 2):
            for n, *row in found:
                rows[n].append(row)
        print(sum(map(len, rows)), 'profiles from', len(by_photo), 'photographs', flush=True)
        scores = pool.map(agreement, [(r, shifts, sides) for r in rows], 8)
    out, start = [], 0
    for e in edges:
        part = slice(start, start+len(e['s']))
        out.append(result(e, scores[part], [len(r) for r in rows[part]], shifts, pull))
        start = part.stop
    opts.output.write_text(json.dumps(out)+'\n')
    t, dz, q, st = (np.concatenate([o[k] for o in out]) for k in ('t', 'dz', 'q', 'st'))
    good = (q > .35) & (st < .1)
    print(f'{good.mean():.0%} of the samples are clear. Shift and height error, typical and 95 % (cm):',
          *(np.round(np.percentile(abs(v[good]), [50, 95])*100, 1).tolist() for v in (t, dz)))


if __name__ == '__main__':
    main()
