"""Trace the limbs of one tree in the November photos, when the leaves are off.

A branch is a thin line in every photo that sees it, and the lines agree on one direction in space. Each voxel around the
tree gets, for 13 directions, the mean strength of the image lines that run that way. The limbs are the cheapest paths
along supported directions to the trunk foot, longest first. Views left out of the tracing test the result: the limbs
must lie on lines there, and clearly more often than the same limbs turned about the trunk.
Writes the limbs in metres from the trunk foot, with a check sheet beside the file.
"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

from mcity import ROOT, n24

a = argparse.ArgumentParser(description=__doc__)
a.add_argument('--at', type=float, nargs=2, required=True, metavar=('X', 'Y'), help='trunk foot, MAP metres')
a.add_argument('--height', type=float, required=True)
a.add_argument('--radius', type=float, required=True)
a.add_argument('--views', type=int, default=30)
a.add_argument('--reach', type=float, default=60., help='farthest camera, m')
a.add_argument('--keep', type=float, default=.4, help='share of the voxels that enter the direction test')
a.add_argument('--voxel', type=float, default=.1)
a.add_argument('--limbs', type=int, default=60)
a.add_argument('--support', type=float, default=.42, help='least mean support of a limb')
a.add_argument('--shortest', type=float, default=.07, help='least length of a limb as a share of the height')
a.add_argument('--crown', type=float, default=0., help='height above the foot below which no limb leaves the trunk, read from the photos')
a.add_argument('--sector', type=float, nargs=2, metavar=('A', 'B'), help='use only cameras between these compass-free azimuths about the tree (degrees from +x towards +y), for a tree with a wall behind it')
a.add_argument('--trunk', type=float, nargs='+', default=(), metavar='DX DY H', help='points of a trunk measured beforehand, m from the foot, lowest first (default: search it above an upright foot)')
a.add_argument('--over', type=float, default=1.1, help='a limb tip must exceed the floor by this factor')
a.add_argument('--drawn', type=Path, help='limbs drawn by hand in single photos, a list of {"view": [g, cam], "lines": [[[u, v], ...], ...]}, trunk first; a line may begin with the number of its parent, -1 for a stem of its own; '
               'their depth is found from the other views, and the traced limbs grow from them')
a.add_argument('--known', type=Path, help='thick limbs measured beforehand: a list of {"parent": number or -1, "line": [[dx, dy, h], ...]} in metres from the foot, trunk first; the rest grows from them')
a.add_argument('--ground', type=float, help='MAP height of the trunk foot, read from the photos (default: the ground grid)')
a.add_argument('--ignore', type=Path, help='straight things in front of or behind the tree, such as fence rails and signal posts: a list of [[x, y, z], [x, y, z], width] in MAP metres. '
               'No photo is read along them')
a.add_argument('--threads', type=int, default=6)
a.add_argument('--output', type=Path, required=True)
a.add_argument('--sheet', type=Path, help='check sheet (default: beside the output)')
o = a.parse_args()
cv2.setNumThreads(1)
BINS = 12

x, y = o.at
Z = np.load(ROOT/'work/foundations.npy', mmap_mode='r')
z = float(Z[int(np.clip((y+48)*4, 0, Z.shape[0]-1)), int(np.clip((x+75)*4, 0, Z.shape[1]-1))])
foot = np.array([x, y, z if o.ground is None else o.ground])
beams = json.loads(o.ignore.read_text()) if o.ignore else []


def image(v, points):
    """Pixels of points measured from the trunk foot, and which of them fall in the picture."""
    K, dist = n24.calibration(v[3])[:2]
    k1, k2, p1, p2 = np.ravel(dist)[:4]
    q = (points+foot-v[4][:3, 3]) @ v[4][:3, :3]
    front = q[:, 2] > 1
    u, w = q[:, 0]/np.where(front, q[:, 2], 1), q[:, 1]/np.where(front, q[:, 2], 1)
    r2 = u*u+w*w
    s = 1+k1*r2+k2*r2*r2
    px = np.c_[K[0, 0]*(u*s+2*p1*u*w+p2*(r2+2*u*u))+K[0, 2], K[1, 1]*(w*s+p1*(r2+2*w*w)+2*p2*u*w)+K[1, 2]]
    return px, front & (r2 < 1.3) & (px > 0).all(1) & (px < [1919, 1199]).all(1), q[:, 2]


def candidates():
    """Views that show most of the crown."""
    g, poses = n24.poses(False)
    box = np.array([(r*np.cos(t), r*np.sin(t), h) for h in np.linspace(.3, 1, 5)*o.height for r in (0, .8*o.radius) for t in np.arange(4)*np.pi/2])
    for cam in n24.CAMS:
        M = poses @ n24.cam0_from_camera(cam)
        far = np.hypot(M[:, 0, 3]-x, M[:, 1, 3]-y)
        for i in np.flatnonzero((g % 10 != 0) & (far < o.reach) & (far > o.radius)):
            v = (float(far[i]), float(np.degrees(np.arctan2(M[i, 1, 3]-y, M[i, 0, 3]-x)) % 360), int(g[i]), cam, M[i])
            if o.sector and (v[1]-o.sector[0]) % 360 > (o.sector[1]-o.sector[0]) % 360:
                continue
            d = M[i, :3, 2] @ (foot+[0, 0, o.height/2]-M[i, :3, 3])
            if d > 2:
                share = image(v, box)[1].mean()
                if share > .7:
                    yield v[0]*(1+2*(1-share)), v


best = {}
for rank, v in sorted(candidates(), key=lambda c: c[0]):
    best.setdefault((int(v[1]//4), int(v[0]//12)), v)
pool_ = sorted(best.values(), key=lambda v: v[0])
views = []                                                           # near ones first, but every direction gets its turn
while pool_ and len(views) < o.views+8:
    turn = [min([abs((v[1]-w[1]+180) % 360-180) for w in views], default=180) for v in pool_]
    views.append(pool_.pop(int(np.argmin([v[0]/o.height-min(t, 40)/12 for v, t in zip(pool_, turn)]))))
if len(views) < 8:
    raise SystemExit(f'only {len(views)} views of this tree')


def lines(v):
    """Strength of the image lines in 12 directions, spread by the position error of about 4 cm."""
    im = cv2.imread(str(n24.photo(v[2], v[3])))
    corners = np.array([(r*np.cos(t), r*np.sin(t), h) for h in (0, o.height*1.05) for r in (o.radius,) for t in np.arange(8)*np.pi/4])
    px, _, depth = image(v, corners)
    x0, y0 = np.clip(px.min(0).astype(int)-20, 0, [1800, 1100])
    x1, y1 = np.clip(px.max(0).astype(int)+20, [x0+60, y0+60], [1920, 1200])
    f = np.log(im[y0:y1, x0:x1].astype('f').mean(2)+12)
    out = np.zeros((BINS, *f.shape), 'f')
    for sigma in (1.2, 2.2, 4., 7.):
        g = cv2.GaussianBlur(f, (0, 0), sigma)
        xx, yy, xy = (cv2.Sobel(g, cv2.CV_32F, *k, ksize=3)*sigma**2/s for k, s in (((2, 0), 4), ((0, 2), 4), ((1, 1), 4)))
        root = np.sqrt((xx-yy)**2/4+xy**2)
        ridge = np.maximum(np.abs((xx+yy)/2)+root-2*np.abs(np.abs((xx+yy)/2)-root), 0)      # one strong curvature, one weak
        light = np.where(xx+yy > 0, 1., .8)                          # branches are darker than the sky, lighter than the woods
        angle = (np.arctan2(2*xy, xx-yy)/2+np.where(xx+yy > 0, np.pi/2, 0)) % np.pi         # along the line
        r = light*ridge/(ridge+.05)
        for b in range(BINS):
            off = np.abs((angle-b*np.pi/BINS+np.pi/2) % np.pi-np.pi/2)
            out[b] = np.maximum(out[b], r*np.clip(1.5-off/np.radians(16), 0, 1))
    k = 2*int(np.clip(round(.035*1100/max(np.median(depth), 1)), 1, 6))+1
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    out = np.stack([cv2.dilate(b, disc) for b in out])
    hood = n24.hood(v[3])
    ok = (np.ones(f.shape, 'u1') if hood is None else (hood[y0:y1, x0:x1] == 0).astype('u1')).copy()
    for start, end, width in beams:
        t = np.linspace(0, 1, 200)[:, None]
        px, seen, depth = image(v, np.asarray(start)*(1-t)+np.asarray(end)*t-foot)
        for i in np.flatnonzero(seen[:-1] & seen[1:]):
            thick = max(3, int(round(width*1100/depth[i]))+2)
            cv2.line(ok, *[tuple(np.round(q-[x0, y0]).astype(int).tolist()) for q in px[i:i+2]], 0, thick)
    ok = ok > 0
    return (out*255).astype('u1'), out.max(0), ok, (x0, y0), im


with ThreadPoolExecutor(o.threads) as pool:
    shots = list(pool.map(lines, views))
test = list(range(3, len(views), 5))                                 # left out of the tracing
used_views = [i for i in range(len(views)) if i not in test]
STEPS = np.array([(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1) if (i, j, k) > (0, 0, 0)])


def support(points, direction, which):
    """Mean line strength at these points, for any direction (None) or along the given one."""
    good, seen = np.zeros(len(points), 'f'), np.zeros(len(points), 'f')
    for i in which:
        v, (stack, any_, ok_, (x0, y0), _) = views[i], shots[i]
        px, ok, depth = image(v, points)
        c, r = np.round(px[:, 0]).astype(int)-x0, np.round(px[:, 1]).astype(int)-y0
        ok &= (c >= 0) & (r >= 0) & (c < any_.shape[1]) & (r < any_.shape[0])
        ok[ok] = ok_[r[ok], c[ok]]
        k = np.flatnonzero(ok)
        if direction is None:
            good[k] += any_[r[k], c[k]]
            seen[k] += 1
            continue
        d = direction if direction.ndim == 2 else np.broadcast_to(direction, points.shape)
        e = image(v, points[k]+.1*d[k])[0]-px[k]
        w = np.clip(np.hypot(*e.T)*depth[k]/110, 0, 1)**2            # a branch seen end-on says nothing
        rise = (points[k, 2]+foot[2]-v[4][2, 3])/depth[k]            # level lines at camera height all fall on the horizon
        w = np.where((np.abs(d[k, 2]) < .3) & (np.abs(rise) < .045), 0, w)
        b = np.round(np.arctan2(e[:, 1], e[:, 0])/np.pi*BINS).astype(int) % BINS
        good[k] += w*stack[b, r[k], c[k]]/255.
        seen[k] += w
    return np.where(seen > .3*len(which), good/np.maximum(seen, 1e-3), 0), seen


known = np.array([0., 0., 0., *o.trunk]).reshape(-1, 3)              # trunk points given by hand


def aside(p):
    """Distance from the trunk, level with the point."""
    return np.hypot(*(p[:, :2]-np.stack([np.interp(p[:, 2], known[:, 2], known[:, i]) for i in (0, 1)], 1)).T)


n, m = int(np.ceil((o.radius+np.abs(known[:, :2]).max())/o.voxel)), int(np.ceil(o.height*1.06/o.voxel))

sketch = json.loads(o.drawn.read_text()) if o.drawn else []
for part in sketch:                                                  # the drawn lines of one photo help to find those of the others
    g, cam = part['view']
    at, poses = n24.poses(False)
    plate = np.zeros((BINS, 1200, 1920), 'u1')
    for line in part['lines']:
        q = np.asarray([p for p in line if not isinstance(p, int)], float)
        for u, w in zip(q[:-1], q[1:]):
            b = int(np.round(np.arctan2(*(w-u)[::-1])/np.pi*BINS))
            for k, value in ((-1, 130), (1, 130), (0, 255)):
                layer = np.ascontiguousarray(np.zeros((1200, 1920), 'u1'))
                cv2.line(layer, tuple(np.round(u*8).astype(int).tolist()), tuple(np.round(w*8).astype(int).tolist()), value, 9, cv2.LINE_8, 3)
                plate[(b+k) % BINS] = np.maximum(plate[(b+k) % BINS], layer)
    part['plate'], part['pose'] = plate, (0, 0, g, cam, poses[int(np.flatnonzero(at == g)[0])] @ n24.cam0_from_camera(cam))


def drawn_support(points, direction, skip):
    """How many of the other drawn photos have a drawn line here that runs this way."""
    total = np.zeros(len(points))
    for part in sketch:
        if part['view'] == skip:
            continue
        px, ok, _ = image(part['pose'], points)
        e = image(part['pose'], points+.1*direction)[0]-px
        b = np.round(np.arctan2(e[:, 1], e[:, 0])/np.pi*BINS).astype(int) % BINS
        c, r = np.round(px[:, 0]).astype(int).clip(0, 1919), np.round(px[:, 1]).astype(int).clip(0, 1199)
        total += np.where(ok, part['plate'][b, r, c]/255., 0)
    return total


def lift(view, line, known):
    """Depth of a limb drawn in one photo: the smoothest way through the depths at which the other photos show a line in the same place."""
    g, cam = view
    at, poses = n24.poses(False)
    M = poses[int(np.flatnonzero(at == g)[0])] @ n24.cam0_from_camera(cam)
    K, dist = n24.calibration(cam)[:2]
    line = np.asarray(line, float)
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    middle = float((foot-M[:3, 3]) @ M[:3, 2])
    k = max(3, int(round(along[-1]*middle/K[0, 0]/.3))+1)
    px = np.stack([np.interp(np.linspace(0, along[-1], k), along, c) for c in line.T], 1)
    ray = np.c_[cv2.undistortPoints(px[:, None], K, dist)[:, 0], np.ones(k)] @ M[:3, :3].T
    step, slopes = .15, np.arange(-4, 5)
    depth = middle+np.arange(-int(1.15*o.radius/step), int(1.15*o.radius/step)+1)*step
    P = M[:3, 3]+ray[:, None]*depth[None, :, None]-foot               # point, depth
    Q = np.r_[P[1:], 2*P[-1:]-P[-2:-1]]
    good = np.full((k, len(depth), len(slopes)), -9.)
    for j, e in enumerate(slopes):
        d = np.arange(len(depth))
        ok = (d+e >= 0) & (d+e < len(depth))
        run = Q[:, d[ok]+e]-P[:, d[ok]]
        ends, run = P[:, ok].reshape(-1, 3), (run/np.linalg.norm(run, axis=2)[..., None]).reshape(-1, 3)
        good[:, ok, j] = (support(ends, run, used_views)[0]+.3*drawn_support(ends, run, view)).reshape(k, -1)
    if known is not None:                                            # it leaves a limb that is already in place
        good[0] -= np.clip(np.linalg.norm(P[0][:, None]-known[None], axis=2).min(1)-.35, 0, 3)[:, None]*4
    total, back = good[0].copy(), []
    bend = .03*(slopes[:, None]-slopes[None])**2
    for i in range(1, k):
        first = np.full((len(depth), len(slopes)), -99.)
        source = np.zeros((len(depth), len(slopes)), int)
        for j, e in enumerate(slopes):                               # the old slope leads from the old depth to the new one
            d = np.arange(len(depth))
            ok = (d-e >= 0) & (d-e < len(depth))
            value = total[d[ok]-e, j][:, None]-bend[j][None]
            better = value > first[ok]
            first[ok] = np.where(better, value, first[ok])
            source[ok] = np.where(better, j, source[ok])
        total = first+good[i]
        back.append(source)
    d, j = np.unravel_index(int(total.argmax()), total.shape)
    way = [d]
    for source in back[::-1]:
        j = source[d, j]
        d = d-slopes[j]
        way.append(d)
    way = np.array(way[::-1])
    curve = P[np.arange(k), way]
    return ndimage.gaussian_filter1d(curve, 1., axis=0, mode='nearest')


hand = []
for l in json.loads(o.known.read_text()) if o.known else []:
    line = np.array(l['line'], float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    line = np.stack([np.interp(np.linspace(0, s[-1], max(3, int(s[-1]/.2)+1)), s, c) for c in line.T], 1)
    line[1:-1] = ndimage.gaussian_filter1d(line, 1., axis=0, mode='nearest')[1:-1]
    run = np.gradient(line, axis=0)
    good = support(line, run/np.maximum(np.linalg.norm(run, axis=1), 1e-6)[:, None], used_views)[0]
    hand.append(dict(parent=l['parent'], support=round(float(good.mean()), 2), length=round(float(s[-1]), 2), line=np.round(line, 2).tolist()))
    print(f'known {len(hand)-1}: support {good.mean():.2f}, {s[-1]:.1f} m')
for part in sketch:
    for line in part['lines']:
        home = -1
        if hand:                                                     # [parent, [u, v], ...], or the nearest limb
            home, line = (line[0], line[1:]) if isinstance(line[0], int) else (None, line)
        body = np.concatenate([np.array(l['line']) for i, l in enumerate(hand) if home in (None, -1, i)]) if hand else None
        curve = lift(part['view'], line, body if home != -1 else None)
        if part is not sketch[0]:                                    # keep only what the first photo did not give
            away = cKDTree(np.concatenate([np.stack([np.interp(np.arange(0, len(l['line'])-.9, .25), np.arange(len(l['line'])), c) for c in np.array(l['line']).T], 1) for l in hand])).query(curve)[0] > .45
            if away.mean() < .5 or away.sum() < 4:
                continue
            curve = curve[max(0, int(np.argmax(away))-1):]
        run = np.gradient(curve, axis=0)
        s = support(curve, run/np.maximum(np.linalg.norm(run, axis=1), 1e-6)[:, None], used_views)[0]
        gap = 0.
        if hand and home != -1:                                      # begin on the parent
            near = np.linalg.norm(body-curve[0], axis=1)
            gap, curve = float(near.min()), np.r_[body[near.argmin()][None], curve[1:]]
            home = home if home is not None else int(np.argmin([np.linalg.norm(np.array(l['line'])-curve[0], axis=1).min() for l in hand]))
        hand.append(dict(parent=home, support=round(float(s.mean()), 2),
                         length=round(float(np.linalg.norm(np.diff(curve, axis=0), axis=1).sum()), 2), line=np.round(curve, 2).tolist()))
        print(f'drawn {len(hand)-1}: support {s.mean():.2f}, {hand[-1]["length"]:.1f} m, from {home} at {gap:.2f} m, ends {np.round(curve[-1], 1).tolist()}')


shape = (2*n+1, 2*n+1, m)
grid = np.stack(np.meshgrid(np.arange(-n, n+1), np.arange(-n, n+1), np.arange(m), indexing='ij'), -1).reshape(-1, 3).astype('f')*o.voxel
inside = np.flatnonzero(aside(grid) < o.radius)
grid = grid[inside]


def spread(call, points):
    with ThreadPoolExecutor(o.threads) as pool:
        return np.concatenate(list(pool.map(call, np.array_split(points, max(1, len(points)//40000)))))


rough = spread(lambda q: support(q, None, used_views)[0], grid)
axis = aside(grid)
stem = (axis < (1.5*o.voxel if o.trunk else .3)) & (grid[:, 2] < max(.3*o.height, known[-1, 2]))       # the foot hides in grass or behind a fence
keep = ((rough > np.quantile(rough, 1-o.keep)) & ((grid[:, 2] > o.crown) | (axis < .3))) | stem
grid, inside, stem = grid[keep], inside[keep], stem[keep]
unit = STEPS/np.linalg.norm(STEPS, axis=1)[:, None]
score = np.stack([spread(lambda q, u=u: support(q, u, used_views)[0], grid) for u in unit])
floor = float(np.quantile(score.max(0), .5))                         # what twigs and background give everywhere
score[:, stem] = np.maximum(score[:, stem], .9 if o.trunk else .45)

index = np.full(np.prod(shape), -1)
index[inside] = np.arange(len(grid))
index = index.reshape(shape)
rows, cols, data = [], [], []
for e, d in enumerate(STEPS):
    cut = [(slice(max(0, -c), s-max(0, c)), slice(max(0, c), s-max(0, -c))) for c, s in zip(d, shape)]
    p, q = index[tuple(c[0] for c in cut)].ravel(), index[tuple(c[1] for c in cut)].ravel()
    ok = (p >= 0) & (q >= 0)
    p, q = p[ok], q[ok]
    s = np.minimum(score[e, p], score[e, q])
    rows.append(p); cols.append(q); data.append((.04+np.clip(1-(s-floor*.8)/(.85-floor*.8), 0, 1)**2)*np.linalg.norm(d)*o.voxel)
graph = coo_matrix((np.concatenate(data), (np.concatenate(rows), np.concatenate(cols))), shape=(len(grid),)*2).tocsr()
root = int(np.argmin(np.linalg.norm(grid, axis=1)))
length, tree = np.linalg.norm(grid, axis=1), cKDTree(grid)
start = [root]
if hand:                                                             # the rest grows from the drawn limbs
    body = np.concatenate([np.stack([np.interp(np.linspace(0, len(l['line'])-1, 4*len(l['line'])), np.arange(len(l['line'])), c) for c in np.array(l['line']).T], 1) for l in hand])
    owner = np.concatenate([np.full(4*len(l['line']), i) for i, l in enumerate(hand)])
    gap, node = tree.query(body)
    start, pick = np.unique(node[gap < o.voxel], return_index=True)
    owner = dict(zip(start.tolist(), owner[gap < o.voxel][pick].tolist()))
    length = cKDTree(body).query(grid)[0]
far, back, _ = dijkstra(graph, directed=False, indices=start, return_predecessors=True, min_only=True)

top = score.max(0)
free = (top > max(o.support, floor*o.over)) & np.isfinite(far)
used, limbs, taken = {root: (-1, 0)}, [], {}
if hand:
    limbs, used = list(hand), {i: (l, 0) for i, l in owner.items()}
    for p, close in zip(start, tree.query_ball_point(grid[start], max(1.5*o.voxel, .02*o.height))):
        free[close] = False
        for q in close:
            taken.setdefault(q, p)
for tip in np.argsort(-(length-far)):                                # far from the foot by a cheap way
    if len(limbs) >= o.limbs:
        break
    if not free[tip]:
        continue
    path = [int(tip)]
    while path[-1] not in used and path[-1] not in taken:
        path.append(int(back[path[-1]]))
    if path[-1] in taken:                                            # close beside a limb: join it
        path.append(taken[path[-1]])
    path = path[::-1]
    line = grid[path].astype(float)
    size = float(np.linalg.norm(np.diff(line, axis=0), axis=1).sum())
    if size < o.shortest*o.height:
        free[tip] = False
        continue
    smooth = ndimage.gaussian_filter1d(line, 2.5, axis=0, mode='nearest')
    smooth[0], smooth[-1] = line[0], line[-1]
    along = np.gradient(smooth, axis=0)
    along /= np.maximum(np.linalg.norm(along, axis=1), 1e-6)[:, None]
    s = support(smooth, along, used_views)[0]
    s = np.where(stem[path], np.maximum(s, .45), s)
    free[np.unique(np.concatenate(tree.query_ball_point(line[::2], max(2.5*o.voxel, .025*o.height))).astype(int))] = False
    if s.mean() < o.support or np.quantile(ndimage.uniform_filter1d(s, 7, mode='nearest'), .1) < .6*o.support:
        continue
    pick = np.unique(np.r_[np.arange(0, len(smooth), 3), len(smooth)-1])
    limbs.append(dict(parent=used[path[0]][0], support=round(float(s.mean()), 2), length=round(size, 2), line=np.round(smooth[pick], 2).tolist()))
    for i, p in enumerate(path[1:]):
        used[p] = (len(limbs)-1, i)
    for i, close in enumerate(tree.query_ball_point(line, max(2*o.voxel, .03*o.height))):
        for p in close:
            taken.setdefault(p, path[i])


def check(turn, which):
    """Support of each point of the limbs in these views, turned about the trunk by this angle."""
    c, s = np.cos(turn), np.sin(turn)
    got = []
    for l in limbs:
        q = np.array(l['line'])
        stand = np.stack([*(np.interp(q[:, 2], known[:, 2], known[:, i]) for i in (0, 1)), 0*q[:, 2]], 1)
        q = (q-stand) @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])+stand
        d = np.gradient(q, axis=0)
        got.append(support(q, d/np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None], which)[0])
    return got or [np.zeros(1)]


lean = [float(np.interp(o.height*.25, np.array(limbs[0]['line'])[:, 2], np.array(limbs[0]['line'])[:, i])) for i in (0, 1)] if limbs else [0, 0]
turns = np.radians(np.arange(40, 330, 35))
for name, which in (('pick', test[::2]), ('proof', test[1::2])):     # choose limbs by the first pair, report the second
    real, turned = check(0, which), [check(t, which) for t in turns]
    for i, l in enumerate(limbs):
        l[name] = [round(float(real[i].mean()), 2), round(float(np.mean([t[i].mean() for t in turned])), 2)]
real, turned = check(0, test), [check(t, test) for t in turns]
real, turned = float(np.concatenate(real).mean()), [float(np.concatenate(t).mean()) for t in turned]
o.output.parent.mkdir(parents=True, exist_ok=True)
o.output.write_text(json.dumps(dict(at=[x, y], height=o.height, unseen=round(real, 3), turned=round(float(np.mean(turned)), 3),
                                    views=[[v[2], v[3]] for v in views], limbs=limbs)))
print(f'{len(views)} views, {min(v[0] for v in views):.0f} to {max(v[0] for v in views):.0f} m, {len(set(int(v[1]//30) for v in views))} of 12 directions; '
      f'trunk at {o.height*.25:.1f} m stands {np.round(lean, 2).tolist()} m from the foot; '
      f'{len(limbs)} limbs, {sum(l["length"] for l in limbs):.0f} m; floor {floor:.2f}; support in {len(test)} unused views {real:.2f}, turned {np.mean(turned):.2f} (max {max(turned):.2f})')

sheet = []
for i in ([test[0], test[len(test)//2], test[-1]] if len(test) > 2 else test):
    v, im = views[i], shots[i][4]
    ends = image(v, np.array([[0, 0, 0], [0, 0, o.height]]))[0]
    c, e = ends.mean(0).astype(int), int(np.clip(np.linalg.norm(ends[0]-ends[1])*.62, 80, 590))
    x0, y0 = np.clip(c[0]-e, 0, 1920-2*e), np.clip(c[1]-e, 0, 1200-2*e)
    drawn = im.copy()
    for j, l in enumerate(limbs):
        px = image(v, np.array(l['line']))[0]
        cv2.polylines(drawn, [np.round(px*8).astype(int)], False, tuple(int(c) for c in cv2.applyColorMap(np.uint8([[j*47 % 256]]), 2)[0, 0]), 2, cv2.LINE_AA, 3)
    row = np.hstack([cv2.resize(q[y0:y0+2*e, x0:x0+2*e], (680, 680), interpolation=cv2.INTER_AREA) for q in (im, drawn)])
    cv2.putText(row, f'g{v[2]} c{v[3]} {v[0]:.0f} m, from {v[1]:.0f} deg (unused view)', (8, 22), 0, .6, (0, 0, 255), 2, cv2.LINE_AA)
    sheet.append(row)
sheet_file = o.sheet or o.output.with_suffix('.jpg')
cv2.imwrite(str(sheet_file), np.vstack(sheet), [1, 90])
