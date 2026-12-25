"""True height of the roads, gravel and walks, as a correction to the fitted ground.

An edge read on a photograph lands 2 to 4 cm to the side for every centimetre of error in the
height it is projected onto, so the ground has to be right before edges are placed. Two
measurements are combined: the photographs of both drives, laid on the ground at trial
heights every metre along the edges, agree best at the true height; and the dense SfM points
on the pavement. Lanes hold few SfM points, so the camera tracks are added: a camera rides
at a constant height above the road. A smooth field through all is written on a 1 m grid.

.venv/bin/python scripts/measure/road_grade.py            writes layout/fitted/road_grade.json
Add --posts FILE to keep the measured edge posts, and to reuse them when the file exists.
Run terrain_grade.py and mesh.py afterwards.
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np
import shapely as sh
from scipy import sparse
from scipy.ndimage import binary_dilation, median_filter
from scipy.spatial import cKDTree

import edge_ortho
from components.roads.sidewalk.layout import ramp_scale
from components.roads.surface.layout import openings, surfaces
from mcity import BACKBONE, ROOT, n24
from mcity.ground import surface

X0, X1, Y0, Y1 = -60, 200, -50, 372
NX, NY = X1-X0+1, Y1-Y0+1
TOP = .115                                  # walk top above the gutter joint
TRIAL = np.arange(-.40, .301, .01)          # heights tried, metres from the present ground
SOFT = ('grass', 'gravel', 'mulch', 'bare_earth', 'sidewalk', 'island', 'sidewalk_refuge', 'sidewalk_warning', 'sidewalk_cut',
        'sidewalk_tactile', 'sidewalk_pad', 'curb', 'curb_drop', 'curb_path', 'curb_gutter')
S = {}


def pavement(layers):
    """Road surface only: the road layers run on below the medians and islands, which stand above it."""
    raised = sh.union_all([layers[k] for k in SOFT if k in layers and k not in ('grass', 'gravel', 'curb_gutter')])
    return sh.union_all([v for k, v in layers.items() if k not in SOFT]).buffer(.01).buffer(-.01).difference(raised.buffer(.02))


def edge_posts(layers, step=1.):
    """Patches just inside the edges: kind, centre, outward normal, step above the ground, reach across the edge."""
    walk = sh.union_all([layers[k] for k in ('sidewalk', 'sidewalk_cut', 'sidewalk_pad', 'sidewalk_tactile')])
    rows = []
    for kind, area, lift, inner, outer, inset in (('road', pavement(layers), 0., -.4, .3, .35),
                                                  ('gravel', layers['gravel'], 0., -.25, .2, .25),
                                                  ('walk', walk.buffer(.02).buffer(-.02), .115, -.4, .3, .35)):
        for part in sh.get_parts(area):
            if part.area < 1:
                continue
            for ring in (part.exterior, *part.interiors):
                if ring.length < 3:
                    continue
                s = np.arange(0, ring.length, step)
                at = lambda q: sh.get_coordinates(sh.line_interpolate_point(ring, q % ring.length))
                xy, t = at(s), at(s+.3)-at(s-.3)
                t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
                n = np.c_[t[:, 1], -t[:, 0]]
                n[sh.contains_xy(part, *(xy+.05*n).T)] *= -1
                rows += [(kind, c, m, lift, inner, outer) for c, m in zip(xy-inset*n, n)]
    return rows


@lru_cache(80)
def image(path):
    return cv2.imread(path, 0)


def choose(drive, centre, normal, z, many=10):
    """Views that hold the patch well, spread in direction."""
    v = S[drive]
    t = np.array([-normal[1], normal[0]])
    corners = np.array([centre+a*normal+b*t for a in (-.45, .45) for b in (-.6, .6)])
    corners = np.c_[corners, np.full(4, z)]
    found = []
    for i in v['tree'].query_ball_point(centre, 9.):
        view = v['views'][i]
        uv, depth = edge_ortho.project(corners, view['pose'], *v['lens'][view['cam']])
        if depth.min() < .8 or not ((uv > 4) & (uv < [1915, 1195])).all():
            continue
        hood = v['hood'][view['cam']]
        if hood is not None and hood[np.rint(uv[:, 1]).astype(int), np.rint(uv[:, 0]).astype(int)].any():
            continue
        across = np.linalg.norm(uv[2]-uv[0])/.9
        along = np.linalg.norm(uv[1]-uv[0])/1.2
        found.append((across*min(1, along/40)**.5, i))
    if len(found) < 3:
        return []
    found.sort(reverse=True)
    score = np.array([q for q, _ in found])
    c = v['at'][[i for _, i in found]]
    slope = (c[:, :2]-centre)/(c[:, 2]-z)[:, None]
    pick = [0]
    while len(pick) < many:
        d = np.min(np.linalg.norm(slope[:, None]-slope[pick][None], axis=2), axis=1)*(score/score[0])**.5*(score > .25*score[0])
        j = int(d.argmax())
        if d[j] < .12:
            break
        pick.append(j)
    return [(found[j][1], slope[j]) for j in pick]


def sweep(post):
    """Height at which the views of each drive agree best."""
    cv2.setNumThreads(1)
    kind, centre, normal, lift, inner, outer = post
    t = np.array([-normal[1], normal[0]])
    q = centre+np.arange(inner, outer, 1/80)[None, :, None]*normal+np.arange(.6, -.6, -1/80)[:, None, None]*t
    base = np.concatenate([q, S['ground'](q)[..., None]+lift], axis=-1)
    out = []
    for drive in ('n24', 'fns'):
        views = choose(drive, centre, normal, float(base[..., 2].mean()))
        if len(views) < 3:
            continue
        stack = []
        for i, _ in views:
            view = S[drive]['views'][i]
            row = []
            for h in TRIAL:
                uv, _ = edge_ortho.project((base+[0, 0, h]).reshape(-1, 3), view['pose'], *S[drive]['lens'][view['cam']])
                p = cv2.remap(image(view['file']), uv.reshape(*q.shape).astype('f'), None, cv2.INTER_LINEAR).astype('f')
                p = cv2.GaussianBlur(p, (0, 0), .8)
                p -= cv2.GaussianBlur(p, (0, 0), 10)
                p -= p.mean()
                row.append((p/max(np.linalg.norm(p), 1e-6)).ravel())
            stack.append(row)
        stack = np.array(stack)
        slope = np.array([k for _, k in views])
        w = np.minimum(np.linalg.norm(slope[:, None]-slope[None], axis=2), 2.)      # wide pairs say most about height
        w[w < .35] = 0
        w = np.triu(w, 1)
        if w.sum() < 1:
            continue
        s = (np.einsum('ihp,jhp->hij', stack, stack)*w).sum((1, 2))/w.sum()
        j = int(s.argmax())
        if j in (0, len(TRIAL)-1):
            continue
        clear = float(s[j]-s[np.abs(np.arange(len(s))-j) > 5].max())
        if s[j] > .3 and s[j]-np.median(s) > .2 and clear > .05:
            a, b, c = s[j-1:j+2]
            out.append((TRIAL[j]+.01*(a-c)/(2*(a-2*b+c)), clear))
    if not out or (len(out) == 2 and abs(out[0][0]-out[1][0]) > .04):
        return None
    dh, clear = np.mean(out, axis=0)
    return *centre, dh+lift, min(1, clear/.2)*(1.4 if len(out) == 2 else .3)      # one drive alone can lock onto a wrong height


def dense(points, residual, cell, least):
    """Densest half of the points in each cell: centre, residual, weight."""
    key = np.floor(points/cell).astype(int)
    order = np.lexsort((residual, key[:, 1], key[:, 0]))
    key, points, residual = key[order], points[order], residual[order]
    first = np.flatnonzero(np.r_[True, (np.diff(key, axis=0) != 0).any(axis=1)])
    out = []
    for a, b in zip(first, np.r_[first[1:], len(points)]):
        if b-a < least:
            continue
        r, h = residual[a:b], max(3, (b-a+1)//2)
        width = r[h-1:]-r[:b-a-h+1]
        j = int(width.argmin())
        out.append((*points[a:b].mean(axis=0), r[j:j+h].mean(), min(b-a, 20)/20/(1+(width[j]/.03)**2)))
    return np.array(out)


def tracks(base, solid, step=.5):
    """Road height under the front camera of both drives: x, y, height, weight; a sample every half metre.
    Where the drives pass side by side at different heights, one of them is wrong and neither counts for much."""
    now, rows = surface(), []
    july = np.load(BACKBONE/'sfm_full.npz')['world_from_cam0']
    ids, november = n24.poses(False)
    for pose in (july[[i for i in range(len(july)) if (i+2) % 10]], np.array([p for i, p in zip(ids, november) if i % 10])):
        c = pose[:, :3, 3]
        c = c[sh.contains_xy(solid, *c[:, :2].T)]
        move = np.linalg.norm(np.diff(c[:, :2], axis=0), axis=1)
        c = c[np.r_[0, np.flatnonzero(np.diff(np.floor(np.cumsum(np.where(move < 5, move, step))/step)))+1]]
        height = np.median(c[:, 2]-now(c[:, :2]))
        rows.append(np.c_[c[:, :2], median_filter(c[:, 2]-height-base(c[:, :2]), 5, mode='nearest')])
        print('Camera height above the road', height.round(3), 'm,', len(c), 'samples')
    out = []
    for own, other in (rows, rows[::-1]):
        near = cKDTree(other[:, :2]).query_ball_point(own[:, :2], 1.6)
        apart = np.array([own[i, 2]-np.median(other[j, 2]) if j else 0. for i, j in enumerate(near)])
        out.append(np.c_[own, .7/(1+(median_filter(apart, 9, mode='nearest')/.02)**2)**2])
    return np.vstack(out)


def plausible(posts, lanes, base, gravel, reach=6.):
    """Which posts to keep, and which of them to trust.

    A road falls towards its edge by at most a few centimetres a metre, so a post is compared with
    the lane beside it. Beside an embankment the fitted ground is far too steep for a road, and the
    plain height difference decides. Clear matches in both drives that agree with their neighbours stay."""
    # A clear match in both drives gives 2.8 on roads and walks, 1.4 on gravel; one drive gives at most .6.
    keep, sure = np.ones(len(posts), bool), posts[:, 3] > np.where(sh.contains_xy(gravel, *posts[:, :2].T), 1., 2.)
    zp, zl = base(posts[:, :2]), base(lanes[:, :2])
    for i, near in enumerate(cKDTree(lanes[:, :2]).query_ball_point(posts[:, :2], reach)):
        if not near:
            continue
        d = np.linalg.norm(lanes[near, :2]-posts[i, :2], axis=1)
        lane, far = np.array(near)[d < d.min()+1], d.min()
        rise, drop = posts[i, 2]-np.median(lanes[lane, 2]), zp[i]-np.median(zl[lane])
        bank = abs(drop) > .06*far and abs(rise+drop) < .03+.05*far
        keep[i] = bank or -.06-.025*far < rise < .06
        sure[i] |= bank
    clear = np.flatnonzero(posts[:, 3] > 2.5)
    for i, near in zip(clear, cKDTree(posts[clear, :2]).query_ball_point(posts[clear, :2], 2.5)):
        keep[i] |= (np.abs(posts[clear[near], 2]-posts[i, 2]) < .03).sum() > 2
    return keep, sure


def observations(xy):
    u = xy-[X0, Y0]
    i = np.clip(np.floor(u).astype(int), 0, [NX-2, NY-2])
    x, y = (u-i).T
    w = np.c_[(1-x)*(1-y), x*(1-y), y*(1-x), x*y]
    col = (i[:, 0]+i[:, 1]*NX)[:, None]+[0, 1, NX, NX+1]
    return sparse.csr_matrix((w.ravel(), col.ravel(), np.arange(len(w)+1)*4), shape=(len(w), NX*NY))


def fit(data, base, stiffness=.1):
    """Smooth field through [x, y, residual, weight, sure]; outliers lose their weight. It may bend more beside embankments."""
    d = lambda n: sparse.diags([-1., 1.], [0, 1], shape=(n-1, n))
    gram = lambda a, w=None: a.T @ (a if w is None else sparse.diags(w) @ a)
    ix, iy = sparse.eye(NX), sparse.eye(NY)
    x, y = np.meshgrid(np.arange(X0, X1+1.), np.arange(Y0, Y1+1.))
    steep = np.hypot(*np.gradient(base(np.stack([x, y], 2)))) > .09
    soft = np.where(binary_dilation(steep, iterations=2), .2, 1.)
    bend = gram(sparse.kron(iy, d(NX-1) @ d(NX)), soft[:, 1:-1].ravel())+gram(sparse.kron(d(NY-1) @ d(NY), ix), soft[1:-1].ravel())
    bend += 2*gram(sparse.kron(d(NY), d(NX)), soft[1:, 1:].ravel())
    slope = sparse.kron(iy, gram(d(NX)))+sparse.kron(gram(d(NY)), ix)
    prior = stiffness*(bend+.02*slope)+.0005*sparse.eye(NX*NY)
    a, z = observations(data[:, :2]), np.zeros(NX*NY)
    sure = data[:, 4] > 0                       # edge posts of a single drive are judged by the rest
    for step, spread in enumerate((.15, .08, .05, .05, .05)):
        w = data[:, 3]/(1+((data[:, 2]-a @ z)/np.where(sure, spread, .03))**2)**2
        if step < 2:
            w = np.where(sure, w, 0)
        z = sparse.linalg.spsolve((prior+a.T @ sparse.diags(w) @ a).tocsc(), a.T @ (w*data[:, 2]))
    return z


def measure(layers, base, opts):
    """Edge posts: x, y, height above the fitted ground, weight."""
    S['ground'], ramps = base, openings()
    for drive, load in (('n24', edge_ortho.november_views), ('fns', edge_ortho.july_views)):
        views, lens = load(opts.gap)
        at = np.array([v['pose'][:3, 3] for v in views])
        S[drive] = dict(views=views, lens=lens, hood=edge_ortho.hoods(views), at=at, tree=cKDTree(at[:, :2]))
    posts = edge_posts(layers)
    with ProcessPoolExecutor(opts.jobs, mp_context=get_context('fork')) as ex:
        found = list(ex.map(sweep, posts, chunksize=20))
    swept = []
    for post, row in zip(posts, found):
        if row:
            step = TOP*ramp_scale(np.array([row[:2]]), ramps)[0] if post[0] == 'walk' else 0.
            swept.append((*row[:2], row[2]-step, row[3]*(1. if post[0] == 'gravel' else 2.)))
    return np.array(swept)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--output', default=ROOT/'layout/fitted/road_grade.json')
    parser.add_argument('--gap', type=float, default=.7, help='least travel between two used instants, metres')
    parser.add_argument('--jobs', type=int, default=26)
    parser.add_argument('--posts', type=Path, help='.npy of the measured edge posts: read if it exists, else written')
    opts = parser.parse_args()
    layers = surfaces()
    base = surface(terrain=False, road=False)
    if opts.posts and opts.posts.exists():
        swept = np.load(opts.posts)
    else:
        swept = measure(layers, base, opts)
        if opts.posts:
            np.save(opts.posts, swept)
    print(len(swept), 'edge posts measured')

    cloud = np.vstack([np.load(BACKBONE/'sfm_backbone.npz')['xyz'],
                       n24.transform(np.load(n24.SFM/'sfm_backbone.npz')['xyz'], n24.july_from_n24())])
    walk = layers['sidewalk'].buffer(-.3)
    solid = pavement({k: v for k, v in layers.items() if k not in ('pad_office', 'bridge', 'segment_paver', 'roundabout_blue')})
    lanes = tracks(base, solid)
    keep, sure = plausible(swept, lanes, base, layers['gravel'])
    print((~keep).sum(), 'edge posts left out: too far from the height of the lane beside them')
    rows = [np.c_[swept, sure][keep], np.c_[lanes, np.ones(len(lanes))]]
    for area, cell, least, step in ((solid, .5, 5, 0.), (walk, 1.5, 12, TOP)):
        inside = cloud[sh.contains_xy(area, *cloud[:, :2].T)]
        r = inside[:, 2]-base(inside[:, :2])-(step*ramp_scale(inside[:, :2], openings()) if step else 0.)
        near = np.abs(r) < .4
        found = dense(inside[near, :2], r[near], cell, least)
        if step:                                # plants and posts scatter the points on the walks: only tight groups count
            found = found[found[:, 3] > .12]
        rows.append(np.c_[found, np.ones(len(found))])
    data = np.vstack(rows)
    x, y = np.meshgrid(np.arange(X0, X1+1), np.arange(Y0, Y1+1))
    block = ((np.floor(data[:, 0]/4).astype(int)*7+np.floor(data[:, 1]/4).astype(int)*13) % 5) == 0
    miss = np.abs(data[block, 2]-observations(data[block, :2]) @ fit(data[~block], base))
    print('Error in 4 m blocks held back, P50/P80:', np.percentile(miss, [50, 80]).round(3), 'before:', np.percentile(np.abs(data[block, 2]), [50, 80]).round(3))
    hard = sh.union_all([v for k, v in layers.items() if k != 'grass'])
    t = np.clip((7-sh.distance(sh.points(x, y), hard))/5, 0, 1)
    mm = np.rint(1000*fit(data, base).reshape(NY, NX)*t*t*(3-2*t)).astype(int)
    mm[np.abs(mm) < 2] = 0
    print('Correction', mm.min(), 'to', mm.max(), 'mm')
    spans = []
    for r, line in enumerate(mm):
        used = np.flatnonzero(line)
        for part in np.split(used, np.flatnonzero(np.diff(used) > 4)+1) if len(used) else []:
            spans.append([int(X0+part[0]), int(Y0+r), line[part[0]:part[-1]+1].tolist()])
    text = ['{', '  "frame": "MAP metres. Correction in millimetres on a 1 m grid under the roads, gravel and walks: x of the first value, y, values eastward.",',
            f'  "x": [{X0}, {X1}], "y": [{Y0}, {Y1}],', '  "rows": [']
    text += ['    '+json.dumps(s, separators=(',', ':'))+(',' if i < len(spans)-1 else '') for i, s in enumerate(spans)]
    with open(opts.output, 'w') as f:
        f.write('\n'.join(text+['  ]', '}'])+'\n')


if __name__ == '__main__':
    main()
