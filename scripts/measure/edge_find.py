"""Finds edges on the road that lie elsewhere in the photo than in the render: the signed error map of a list of views, with a box round
every problem.

.venv/bin/python scripts/measure/edge_find.py VIEWS.json RENDERS POSITIONS OUT [--px 2] [--cm 2] [--jobs 8] [--maps]

VIEWS is a list of camera views as in work/review.json. RENDERS and POSITIONS hold <stem>.png and <stem>.npy on the padded pinhole grid: the
picture, and the point of the scene that each pixel shows (scripts/measure/view_positions.py). Layout and work/site.npz must be those of the
rendered scene.

Every edge of the render on the ground is a sample. A strip of 16 px across it is compared with the photo, each with its own brightness, since
only the shape of the edge counts. The shift with the best agreement becomes centimetres on the ground, across the edge. A problem is a row of at
least 4 samples over 30 px of one feature that are shifted the same way by more than --px pixels and --cm centimetres. The names come from the
layout: paint, crack, joint, cover, border of two surfaces. Shadows, plants and grass have no name and are left out.

OUT/samples.pkl       all samples, the input of edge_judge.py
OUT/problems.json     the problems, one row each
OUT/unmatched.json    strong edges that match nowhere within 32 px: to be looked at
OUT/<stem>.jpg        with --maps: the photo, below it the difference, red = photo brighter, blue = photo darker. Yellow box = problem, green = no match

A box is a question, not an answer: worn paint, shadows and the parallel edges of a curb give false ones. Go on with edge_judge.py, which asks the
other photos, and look at the place with edge_look.py before anything is moved."""
import argparse
import json
import pickle
from collections import defaultdict
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np
import shapely as sh

from components.road.cover import shapes as covers
from components.road.detail.crack import shapes as cracks
from components.road.detail.joint import shapes as joints
from components.road.marking.model import strokes
from edge_place import Top, layers
from mcity.camera import render_to_photo, view_camera, view_files
from mcity.review import stem

cv2.setNumThreads(1)                                   # before the first picture: its threads do not survive the split into processes
ACROSS = np.arange(-20, 20.01, .5, dtype='f')          # px across the edge, first search
FAR = np.arange(-46, 46.01, .5, dtype='f')             # the same for the wide search
ALONG = np.arange(-8, 8.1, 2, dtype='f')               # px along the edge, averaged
REACH = 32.                                            # farthest sample, m
RED, BLUE, YELLOW, GREEN = (60, 60, 255), (255, 140, 40), (0, 255, 255), (80, 255, 80)


def light(picture):
    """Logarithm of the linear brightness."""
    return np.log((picture.astype('f')/255)**2.2 @ np.float32([.07, .72, .21])+.004)


class Drawn:
    """What the layout draws on the ground: named outlines and surfaces."""

    def __init__(self, reach):
        self.reach, self.top, self.surfaces = reach, Top(), {k: sh.make_valid(v) for k, v in layers().items()}
        named = [(f'paint {r[0]}', p.boundary) for r in strokes() if not r[0].startswith('black')
                 for p in sh.get_parts(r[4]) if p.geom_type == 'Polygon']
        named += [('sealer' if kind == 'sealed' else 'open crack', p.boundary)
                  for kind, group in cracks.drawn().items() for p in group if not p.is_empty]
        named += [(f'joint {r[1]}', sh.union_all(sh.polygons(np.asarray(r[2])[:, :, :2])).boundary) for r in joints.sheets()]
        named += [('cover', p.boundary) for p in sh.get_parts(covers.outlines(0.))]
        named += [(f'border {k}', v.boundary) for k, v in self.surfaces.items()]
        self.names, self.tree = [n for n, _ in named], sh.STRtree([g for _, g in named])
        self.kinds, self.inside = list(self.surfaces), sh.STRtree(list(self.surfaces.values()))

    @staticmethod
    def rank(name):
        return 0 if name.startswith('paint') else 1 if name.startswith(('sealer', 'open', 'cover')) else 2 if name.startswith('joint') else 3

    def name(self, xy, cm_per_px):
        hit = self.tree.query(sh.Point(xy), predicate='dwithin', distance=min(max(self.reach, .016*abs(cm_per_px)), .2))
        return min((self.names[k] for k in hit), key=self.rank) if len(hit) else ''

    def surface(self, xy):
        out = np.array(['lawn/none']*len(xy), dtype=object)
        for q, k in zip(*self.inside.query(sh.points(xy), predicate='within')):
            out[q] = self.kinds[k]
        return out


def edges(render, seen, eye, hood, top):
    """Samples: pixel, direction across the edge, point of the scene, and whether it lies on the ground."""
    smooth = cv2.GaussianBlur(render, (0, 0), 1.)
    gx, gy = (cv2.Sobel(smooth, cv2.CV_32F, *d, scale=.125) for d in ((1, 0), (0, 1)))
    steep = np.hypot(gx, gy)
    h, w = steep.shape
    away = np.linalg.norm(seen-eye.astype('f'), axis=2)
    use = (away > 1) & (away < REACH) & (np.abs(seen).sum(2) > 0)
    if hood.any():
        use &= cv2.dilate((hood > 0).astype('u1'), np.ones((25, 25), 'u1')) == 0
    use[:26], use[-26:], use[:, :26], use[:, -26:] = False, False, False, False
    yy, xx = np.mgrid[0:h, 0:w].astype('f')
    nx, ny = gx/(steep+1e-9), gy/(steep+1e-9)

    def beside(k):
        return cv2.remap(steep, xx+k*nx, yy+k*ny, cv2.INTER_LINEAR)
    crest = np.where((steep >= beside(1)) & (steep > beside(-1)) & (steep > .012) & use, steep, 0)
    b = 7                                              # one sample in each block of 7 x 7: the strongest
    rows, cols = h//b, w//b
    block = crest[:rows*b, :cols*b].reshape(rows, b, cols, b).transpose(0, 2, 1, 3).reshape(rows, cols, -1)
    full, k = block.max(2) > 0, block.argmax(2)
    iy, ix = np.nonzero(full)
    y, x = iy*b+k[full]//b, ix*b+k[full] % b
    ground = seen[y, x].astype(float)
    z = top(ground[:, :2])
    level = np.isfinite(z) & (abs(ground[:, 2]-z) < .16) & (ground[:, 2] < eye[2]-.9)

    def thin(i, most):
        return i[np.linspace(0, len(i)-1, min(len(i), most)).astype(int)] if len(i) else i
    keep = np.sort(np.r_[thin(np.flatnonzero(level), 24000), thin(np.flatnonzero(~level), 2500)])
    y, x = y[keep], x[keep]
    return np.c_[x, y].astype('f'), np.c_[nx[y, x], ny[y, x]], ground[keep], level[keep]


def profiles(picture, points, across, n, t, piece):
    """Brightness across every edge, averaged along it."""
    grid = (points[:, None, None]+across[None, :, None, None]*n[:, None, None]+ALONG[None, None, :, None]*t[:, None, None]).astype('f')
    out = [cv2.remap(picture, g[..., 0], g[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).reshape(-1, len(across), len(ALONG)).mean(2)
           for g in (grid[i:i+piece].reshape(-1, len(ALONG), 2) for i in range(0, len(points), piece))]
    return np.concatenate(out) if out else np.zeros((0, len(across)))


def match(photo, render, half, shifts, apart):
    """Best shift of each profile (index), its agreement, that of the best other shift, the ratio of contrasts, the contrast, and all agreements."""
    mid = photo.shape[1]//2
    base = render[:, mid-half:mid+half+1]
    base = base-base.mean(1, keepdims=True)
    contrast, r = base.std(1), np.arange(len(base))
    same, spread = np.zeros((len(base), len(shifts))), np.zeros((len(base), len(shifts)))
    for i, d in enumerate(shifts):
        f = photo[:, mid-half+d:mid+half+1+d]
        f = f-f.mean(1, keepdims=True)
        spread[:, i] = f.std(1)
        same[:, i] = (f*base).mean(1)/(spread[:, i]*contrast+1e-6)
    i = same.argmax(1)
    other = np.where(np.abs(np.arange(len(shifts))[None]-i[:, None]) > apart, same, -1).max(1)
    return i, same[r, i], other, spread[r, i]/(contrast+1e-6), contrast, same


def one(view):
    """All samples of one view."""
    name, cam, lens, (photo_file, hood, *_) = stem(view), view['cam'], view_camera(view), view_files(view)
    picture, hood = cv2.imread(str(photo_file)), np.asarray(hood)
    seen = render_to_photo(np.load(OPTS.positions/(name+'.npy')), cam, lens)
    eye = np.array(view['pose'])[:3, 3]
    photo, render = (cv2.GaussianBlur(light(q), (0, 0), 1.) for q in (picture, render_to_photo(cv2.imread(str(OPTS.renders/(name+'.png'))), cam, lens)))
    c, n, ground, level = edges(render, seen, eye, hood, DRAWN.top)
    t = np.c_[-n[:, 1], n[:, 0]]
    shifts = np.arange(-24, 25)
    i, best, other, ratio, contrast, same = match(*(profiles(q, c, ACROSS, n, t, 400) for q in (photo, render)), 16, shifts, 7)
    r, j = np.arange(len(i)), np.clip(i, 1, len(shifts)-2)
    a, b, d = same[r, j-1], same[r, j], same[r, j+1]
    shift = .5*(shifts[j]+np.clip(.5*(a-d)/(a-2*b+d-1e-9), -1, 1))
    good = (i > 0) & (i < len(shifts)-1) & (best > .88) & (other < best-.06) & (ratio > .35) & (ratio < 4) & (contrast > .02)
    wide, lost = np.zeros(len(c), bool), np.flatnonzero(~good & (contrast > .05) & level)
    if len(lost):                                      # no match: search again 32 px to both sides with a longer strip and stricter limits
        far = np.arange(-64, 65)
        i2, best2, other2, ratio2, _, _ = match(*(profiles(q, c[lost], FAR, n[lost], t[lost], 170) for q in (photo, render)), 28, far, 9)
        ok = (best2 > .93) & (other2 < best2-.12) & (ratio2 > .4) & (ratio2 < 2.5) & (i2 > 0) & (i2 < len(far)-1) & (abs(far[i2]) > 16)
        shift[lost[ok]], best[lost[ok]], ratio[lost[ok]] = .5*far[i2[ok]], best2[ok], ratio2[ok]
        good[lost[ok]] = wide[lost[ok]] = True

    def at(p):
        return cv2.remap(seen, p[:, 0].astype('f').reshape(-1, 1), p[:, 1].astype('f').reshape(-1, 1), cv2.INTER_LINEAR).reshape(-1, 3)
    along = (at(c+4*t)-at(c-4*t))[:, :2] if len(c) else np.zeros((0, 2))
    along /= np.linalg.norm(along, axis=1)[:, None]+1e-9
    side = np.c_[-along[:, 1], along[:, 0]]
    cm_per_px = 100*((at(c+3*n)-at(c-3*n))[:, :2]/6*side).sum(1) if len(c) else np.zeros(0)
    names = np.array(['']*len(c), dtype=object)
    for q in np.flatnonzero(level):
        names[q] = DRAWN.name(ground[q, :2], cm_per_px[q])
    between = np.stack([DRAWN.surface(ground[:, :2]+e*side*.12) for e in (-1, 1)], 1) if len(c) else np.zeros((0, 2), object)
    out = dict(stem=name, g=view['g'], cam=cam, drive=view.get('drive', 'fns'), px=c, n=n, xy=ground, shift=shift, cm=shift*cm_per_px, cmpx=cm_per_px,
               side=side, best=best, now=same[:, 24], ratio=ratio, good=good, level=level, name=names, surf=between,
               far=np.linalg.norm(ground-eye, axis=1), contrast=contrast, wide=wide)
    return out, (photo, render, picture)


def problems(s):
    """Rows of shifted samples of one feature."""
    i = np.flatnonzero(s['good'] & (s['name'] != '') & (abs(s['shift']) > OPTS.px) & (abs(s['cm']) > OPTS.cm) & (s['far'] < 26))
    c, move = s['px'][i], s['side'][i]*s['cm'][i][:, None]
    key = ['border' if q.startswith('border') else q for q in s['name'][i]]
    above = list(range(len(i)))

    def root(k):
        while above[k] != k:
            above[k] = above[above[k]]
            k = above[k]
        return k
    for p in range(len(i)):
        for q in np.flatnonzero(abs(c-c[p]).max(1) < 22):
            if q > p and key[q] == key[p] and move[p] @ move[q] > 0:
                above[root(p)] = root(q)
    groups, out = defaultdict(list), []
    for k in range(len(i)):
        groups[root(k)].append(i[k])
    for g in map(np.array, groups.values()):
        q = s['px'][g]
        if len(g) < 4 or np.linalg.norm(q.max(0)-q.min(0)) < 30:
            continue

        def most(values):
            u, n = np.unique(np.array(values, str), return_counts=True)
            return str(u[n.argmax()])

        def mid(values, digits=1):
            return round(float(np.median(values)), digits)
        p, m = s['xy'][g], np.median(s['side'][g]*s['cm'][g][:, None], 0)
        out.append(dict(view=s['stem'], name=most(s['name'][g]), between=most(['|'.join(sorted(map(str, r))) for r in s['surf'][g]]), n=len(g),
                        px=mid(abs(s['shift'][g])), cm=mid(abs(s['cm'][g])), east=round(float(m[0]), 1), north=round(float(m[1]), 1),
                        at=[round(float(e), 1) for e in np.median(p, 0)[:2]], ground=[round(float(e), 1) for e in (*p.min(0)[:2], *p.max(0)[:2])],
                        box=[int(e) for e in (*q.min(0), *q.max(0))], far=mid(s['far'][g]), match=[mid(s['now'][g], 2), mid(s['best'][g], 2)]))
    return sorted(out, key=lambda o: -o['n']*o['cm'])


def unmatched(s):
    """Strong edges of paint, sealer, joints and covers that match nowhere."""
    strong, out = s['level'] & (s['name'] != '') & (s['contrast'] > .12) & (s['far'] < 14), []
    for name in np.unique(s['name'][strong & ~s['good']].astype(str)):
        e, all_ = np.flatnonzero(strong & ~s['good'] & (s['name'] == name)), (strong & (s['name'] == name)).sum()
        if not name.startswith('border') and len(e) >= 6 and len(e) >= .6*all_:
            q = s['px'][e]
            out.append(dict(view=s['stem'], name=name, n=len(e), of=int(all_), at=[round(float(v), 1) for v in np.median(s['xy'][e], 0)[:2]],
                            box=[int(v) for v in (*q.min(0), *q.max(0))]))
    return out


def signed(photo, render, picture, found, lost, file):
    """The photo and below it the difference without its slow part, so that light and exposure do not count."""
    def detail(q):
        return q-cv2.GaussianBlur(q, (0, 0), 35)
    d = detail(photo)-detail(render)
    k = np.clip(abs(d)/.5, 0, 1)[..., None]
    out = np.where((d > 0)[..., None], 40+k*(np.float32(RED)-40), 40+k*(np.float32(BLUE)-40)).astype('u1')
    for o, text, colour in [(o, f"{o['name']} {o['cm']} cm", YELLOW) for o in found]+[(o, o['name']+' no match', GREEN) for o in lost]:
        x0, y0, x1, y1 = o['box']
        cv2.rectangle(out, (x0-8, y0-8), (x1+8, y1+8), colour, 2)
        cv2.putText(out, text, (x0-6, max(16, y0-12)), 0, .5, colour, 1, cv2.LINE_AA)
    cv2.imwrite(str(file), np.vstack([picture, out]), [cv2.IMWRITE_JPEG_QUALITY, 85])


def job(view):
    s, pictures = one(view)
    found, lost = problems(s), unmatched(s)
    if OPTS.maps:
        signed(*pictures, found, lost, OPTS.out/(s['stem']+'.jpg'))
    return s, found, lost


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('views', 'renders', 'positions', 'out'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--px', type=float, default=2, help='least shift of a problem in the picture')
    parser.add_argument('--cm', type=float, default=2, help='least shift of a problem on the ground')
    parser.add_argument('--reach', type=float, default=.03, help='an edge of the render gets the name of an outline this close, in metres')
    parser.add_argument('--jobs', type=int, default=8)
    parser.add_argument('--maps', action='store_true', help='write the signed pictures')
    OPTS = parser.parse_args()
    OPTS.out.mkdir(parents=True, exist_ok=True)
    DRAWN = Drawn(OPTS.reach)
    VIEWS = [v for v in json.loads(OPTS.views.read_text()) if (OPTS.renders/(stem(v)+'.png')).exists() and (OPTS.positions/(stem(v)+'.npy')).exists()]
    with get_context('fork').Pool(OPTS.jobs) as pool:
        results = pool.map(job, VIEWS, chunksize=1)
    (OPTS.out/'samples.pkl').write_bytes(pickle.dumps([r[0] for r in results]))
    for k, file in ((1, 'problems.json'), (2, 'unmatched.json')):
        (OPTS.out/file).write_text(json.dumps([o for r in results for o in r[k]], indent=0))
    print(len(VIEWS), 'views,', sum(len(r[1]) for r in results), 'problems,', sum(len(r[2]) for r in results), 'edges without a match')
    for s, found, _ in results:
        m = s['good'] & (s['name'] != '')
        if m.any():
            over = np.mean((abs(s['shift'][m]) > OPTS.px) & (abs(s['cm'][m]) > OPTS.cm))
            print(f"{s['stem']}: {m.sum()} edges, median {np.median(abs(s['shift'][m])):.1f} px, over the limits {100*over:.0f} %, {len(found)} problems")
