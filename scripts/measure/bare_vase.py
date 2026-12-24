"""Trace the limbs of a small tree seen from close by in the November photos, when the leaves are off.

For the narrow vases that scripts/measure/bare_tree.py cannot separate. Whole limbs are tested instead of voxels: smooth curves
from the trunk to every point of the crown, then from the limbs found so far to the points around them. A curve scores
the mean strength of the image lines along its exact direction in all views. The best one is fitted closer and
kept, the lines it explains are erased from the photos, and the next one is chosen. The first limbs also correct the
small error of each camera position (a shift of a few pixels), after which the search starts again with a finer line.
Views left out of the tracing test the result as in bare_tree.py. Writes the same file.
"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from mcity import ROOT, n24

a = argparse.ArgumentParser(description=__doc__)
a.add_argument('--at', type=float, nargs=2, required=True, metavar=('X', 'Y'), help='trunk foot, MAP metres')
a.add_argument('--height', type=float, required=True)
a.add_argument('--radius', type=float, required=True)
a.add_argument('--crown', type=float, required=True, help='height above the foot of the lowest limb')
a.add_argument('--forks', type=float, default=.6, help='limbs leave the trunk from the crown height to this much above it, m')
a.add_argument('--flat', type=float, default=65., help='largest angle of a limb from the vertical, degrees')
a.add_argument('--steep', type=float, nargs=2, default=[99., 0.], metavar=('Z', 'ANGLE'), help='above this height the largest angle is this one')
a.add_argument('--views', type=int, default=40)
a.add_argument('--reach', type=float, default=12., help='farthest camera, m')
a.add_argument('--limbs', type=int, nargs='+', default=[16, 50, 36], help='most limbs of each order')
a.add_argument('--margin', type=float, nargs=3, default=[.012, .02, .045], help='least support above that of the surroundings, for each order')
a.add_argument('--threads', type=int, default=4)
a.add_argument('--seed', type=int, default=1)
a.add_argument('--output', type=Path, help='needed unless --score')
a.add_argument('--score', type=Path, help='only test this limb file in the views left out; give the options it was traced with')
a.add_argument('--sheet', type=Path)
o = a.parse_args()
if not o.score and not o.output:
    a.error('give --output or --score')
cv2.setNumThreads(1)
BINS, rng = 18, np.random.default_rng(o.seed)
x, y = o.at
Z = np.load(ROOT/'work/foundations.npy', mmap_mode='r')
foot = np.array([x, y, float(Z[int((y+48)*4), int((x+75)*4)])])


def image(v, points, shift=(0, 0)):
    """Pixels of points measured from the trunk foot, which of them fall in the picture, and their depth."""
    K, dist = n24.calibration(v[3])[:2]
    k1, k2, p1, p2 = np.ravel(dist)[:4]
    q = (points.astype('f')-np.float32(v[4][:3, 3]-foot)) @ np.float32(v[4][:3, :3])
    z = np.maximum(q[..., 2], .5)
    u, w = q[..., 0]/z, q[..., 1]/z
    r2 = u*u+w*w
    s = 1+k1*r2+k2*r2*r2
    px = np.stack([K[0, 0]*(u*s+2*p1*u*w+p2*(r2+2*u*u))+K[0, 2]+shift[0], K[1, 1]*(w*s+p1*(r2+2*w*w)+2*p2*u*w)+K[1, 2]+shift[1]], -1)
    return px, (q[..., 2] > .5) & (r2 < 1.3) & (px > 0).all(-1) & (px < [1919, 1199]).all(-1), z


def choose():
    """Near views of the whole crown, every direction in turn."""
    g, poses = n24.poses(False)
    box = np.array([(r*np.cos(t), r*np.sin(t), h) for h in np.linspace(.3, 1, 5)*o.height for r in (0, .8*o.radius) for t in np.arange(4)*np.pi/2])
    best = {}
    for cam in n24.CAMS:
        M = poses @ n24.cam0_from_camera(cam)
        far = np.hypot(M[:, 0, 3]-x, M[:, 1, 3]-y)
        for i in np.flatnonzero((g % 10 != 0) & (far < o.reach) & (far > o.radius+.8)):
            v = (float(far[i]), float(np.degrees(np.arctan2(M[i, 1, 3]-y, M[i, 0, 3]-x)) % 360), int(g[i]), cam, M[i])
            if M[i, :3, 2] @ (foot+[0, 0, o.height/2]-M[i, :3, 3]) > 1.5:
                share = image(v, box)[1].mean()
                if share > .7:
                    key = int(v[1]//3), int(v[0]//5)
                    rank = v[0]*(1+2*(1-share))
                    if key not in best or rank < best[key][0]:
                        best[key] = rank, v
    pool, views = [v for _, v in best.values()], []
    while pool and len(views) < o.views:
        turn = [min([abs((v[1]-w[1]+180) % 360-180) for w in views], default=180) for v in pool]
        views.append(pool.pop(int(np.argmin([v[0]/o.height-min(t, 40)/8 for v, t in zip(pool, turn)]))))
    return views


def lines(v):
    """Strength of the thin lines in BINS directions, one picture for each."""
    im = cv2.imread(str(n24.photo(v[2], v[3])))
    px = image(v, np.array([(o.radius*np.cos(t), o.radius*np.sin(t), h) for h in (0, o.height*1.05) for t in np.arange(8)*np.pi/4]))[0]
    x0, y0 = np.clip(px.min(0).astype(int)-30, 0, [1800, 1100])
    x1, y1 = np.clip(px.max(0).astype(int)+30, [x0+60, y0+60], [1920, 1200])
    f = np.log(im[y0:y1, x0:x1].astype('f').mean(2)+12)
    out = np.zeros((BINS, *f.shape), 'f')
    for sigma in (1.2, 2., 3.4, 6.):
        g = cv2.GaussianBlur(f, (0, 0), sigma)
        xx, yy, xy = (cv2.Sobel(g, cv2.CV_32F, *k, ksize=3)*sigma**2/s for k, s in (((2, 0), 4), ((0, 2), 4), ((1, 1), 4)))
        root = np.sqrt((xx-yy)**2/4+xy**2)
        ridge = np.maximum(np.abs((xx+yy)/2)+root-2*np.abs(np.abs((xx+yy)/2)-root), 0)
        light = np.where(xx+yy > 0, 1., .85)
        angle = (np.arctan2(2*xy, xx-yy)/2+np.where(xx+yy > 0, np.pi/2, 0)) % np.pi
        r = light*ridge/(ridge+.06)
        for b in range(BINS):
            off = np.abs((angle-b*np.pi/BINS+np.pi/2) % np.pi-np.pi/2)
            out[b] = np.maximum(out[b], r*np.clip(1.6-off/np.radians(10), 0, 1))
    hood = n24.hood(v[3])
    ok = np.ones(f.shape, bool) if hood is None else hood[y0:y1, x0:x1] == 0
    return out, ok, (int(x0), int(y0)), im


def widen(shot, v, error, local=True):
    """Lines spread by the position error in metres. local: less the level around them, so that woods behind count for nothing."""
    depth = max(v[0], 1)
    k = 2*int(np.clip(round(error*1100/depth), 1, 14))+1
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    if not local:
        return np.stack([(cv2.dilate(b, disc)*255).astype('u1') for b in shot[0]])
    m = 2*int(np.clip(round(.22*1100/depth), 8, 80))+1
    wide = [cv2.dilate(b, disc) for b in shot[0]]
    return np.stack([((b-cv2.blur(b, (m, m)))*127).astype('i1') for b in wide])


def spread(call, items):
    with ThreadPoolExecutor(o.threads) as pool:
        return list(pool.map(call, items))


def heading(c):
    """Unit direction along each curve (n, points, 3)."""
    d = np.gradient(c, axis=1)
    return d/np.maximum(np.linalg.norm(d, axis=-1, keepdims=True), 1e-6)


def rate(curves, which, stacks, shifts):
    """Support of every point of every curve: mean line strength along it over these views."""
    P = curves.reshape(-1, 3)
    D = heading(curves).reshape(-1, 3)

    def one(i):
        v, stack, (_, ok_, (x0, y0), _) = views[i], stacks[i], shots[i]
        px, ok, depth = image(v, P, shifts[i])
        e = image(v, P+.05*D, shifts[i])[0]-px
        w = np.clip(np.hypot(e[:, 0], e[:, 1])*depth/55, 0, 1)**2    # a branch seen end-on says nothing
        w = np.where((np.abs(D[:, 2]) < .3) & (np.abs((P[:, 2]+foot[2]-v[4][2, 3])/depth) < .045), 0, w)
        c, r = np.round(px[:, 0]).astype(int)-x0, np.round(px[:, 1]).astype(int)-y0
        ok &= (c >= 0) & (r >= 0) & (c < stack.shape[2]) & (r < stack.shape[1])
        c, r = np.where(ok, c, 0), np.where(ok, r, 0)
        ok &= ok_[r, c]
        b = np.round(np.arctan2(e[:, 1], e[:, 0])/np.pi*BINS).astype(int) % BINS
        w = w*ok
        return w*stack[b, r, c]/float(np.iinfo(stack.dtype).max), w
    got = spread(one, which)
    total, seen = sum(g[0] for g in got), sum(g[1] for g in got)
    return np.where(seen > .25*len(which), total/np.maximum(seen, 1e-3), 0).reshape(curves.shape[:2])


def bend(S, E, sag, side, n):
    """Curves from S to E, bowed down by a share of the length and to one side."""
    t = np.linspace(0, 1, n)[:, None]
    d = E-S
    size = np.linalg.norm(d, axis=-1, keepdims=True)
    left = np.cross(d, [0, 0, 1.])
    left /= np.maximum(np.linalg.norm(left, axis=-1, keepdims=True), 1e-6)
    low = np.cross(d, left)/np.maximum(size, 1e-6)
    low *= np.where(low[:, 2:] > 0, -1, 1)
    off = (low*sag[:, None]+left*side[:, None])*size
    return (S[:, None]+d[:, None]*t+4*t*(1-t)*off[:, None]).astype('f')


def least_rise(z):
    """Least rise over the length of a limb at this height."""
    return np.where(z > o.steep[0], np.cos(np.radians(o.steep[1]+10)), np.cos(np.radians(min(o.flat+12, 100))))


BOWS = np.array([(0, 0), (.1, 0), (.2, 0), (-.07, 0), (.05, .09), (.05, -.09)])


def gain(curves, s, floor):
    """Supported length: a limb must stand out along all of it, not only on average."""
    step = np.diff(curves, axis=1)
    long = np.linalg.norm(step, axis=-1)
    size = np.linalg.norm(curves[:, -1]-curves[:, 0], axis=-1)
    weak = np.sort(s, axis=1)[:, :max(1, s.shape[1]//4)].mean(1)
    level = np.maximum(least_rise(curves[:, :-1, 2])-step[..., 2]/np.maximum(long, 1e-6), 0).mean(1)       # rails and boards run level, limbs do not
    wind = long.sum(1)/np.maximum(size, 1e-3)-1
    return size**.8*(.7*s.mean(1)+.3*weak-floor-1.5*level-.4*wind), size


def closer(line, floor, shifts, hold):
    """Fit one curve better: move its points at random, keep what raises the support."""
    k = np.linspace(0, 1, len(line))
    knots = np.linspace(0, 1, 5)
    best, value = line, -9.
    for step in (.05, .04, .03, .04, .03, .02, .015, .012, .01):
        stacks = coarse if step > .03 and value < 0 else fine
        move = rng.normal(size=(96, 5, 3))*step
        move[:, 0] *= 0 if hold else 1
        move[0] = 0
        if hold:
            move[:, 1] *= .6
        w = np.stack([np.interp(k, knots, e) for e in np.eye(5)], 1)
        w = np.stack([np.convolve(np.pad(c, 2, 'edge'), [.1, .2, .4, .2, .1], 'valid') for c in w.T], 1)
        w[0], w[-1] = np.eye(5)[0], np.eye(5)[-1]
        tries = best[None]+np.einsum('pk,nkj->npj', w, move).astype('f')
        got = gain(tries, rate(tries, used, stacks, shifts), floor)[0]
        i = int(np.argmax(got))
        best, value = tries[i], got[i] if stacks is fine else -1.
    return best, value


def erase(line, shifts, wide):
    """Take the lines explained by this limb out of the photos."""
    for i, stacks in [(i, q) for i in used for q in (coarse, fine)]:
        px, ok, depth = image(views[i], line, shifts[i])
        px = np.round(px-shots[i][2]).astype(int)
        for p, q, d, width in zip(px[:-1], px[1:], depth, np.linspace(*wide, len(px)-1)):
            e = q-p
            if np.hypot(*e) < 1:
                continue
            m = int(np.clip(2*width*1100/d, 3, 40))
            lo = np.maximum(np.minimum(p, q)-m, 0)
            hi = np.minimum(np.maximum(p, q)+m+1, [stacks[i].shape[2], stacks[i].shape[1]])
            if (hi <= lo).any():
                continue
            mask = np.zeros((hi-lo)[::-1], 'u1')
            cv2.line(mask, tuple(int(c) for c in p-lo), tuple(int(c) for c in q-lo), 1, m)
            b = int(round(np.arctan2(e[1], e[0])/np.pi*BINS))
            for c in (b-2, b-1, b, b+1, b+2):
                part = stacks[i][c % BINS, lo[1]:hi[1], lo[0]:hi[0]]
                part[(mask > 0) & (part > 0)] = 0


def search(starts, ends, floor, shifts, most, shortest, points=13, start_dir=None):
    """Best curves among all pairs of start and end, one after the other. starts, ends: (n, 3)."""
    few, stacks = used[::3], coarse
    bows = np.tile(BOWS, (len(starts), 1))
    S, E = np.repeat(starts, len(BOWS), 0), np.repeat(ends, len(BOWS), 0)
    if start_dir is not None:
        start_dir = np.repeat(start_dir, len(BOWS), 0)
    C = bend(S, E, bows[:, 0], bows[:, 1], points)
    if start_dir is not None:                                        # a branch does not turn back at its fork
        d = C[:, 1]-C[:, 0]
        C = C[(d*start_dir).sum(1) > .35*np.linalg.norm(d, axis=1)]
    value = np.concatenate([gain(c, rate(c, few, stacks, shifts), floor)[0] for c in np.array_split(C, max(1, len(C)//40000))])
    top = np.argsort(-value)
    cell = np.round(C[top, -1]/.1).astype(int) @ [1, 1000, 1000000]  # two curves for each end, or the best limb crowds out the rest
    for _ in range(2):
        rest = np.setdiff1d(np.arange(len(cell)), np.unique(cell, return_index=True)[1])
        first_ = np.unique(cell, return_index=True)[1]
        picked = np.concatenate([picked, top[first_]]) if _ else top[first_]
        top, cell = top[rest], cell[rest]
    top = picked[np.argsort(-value[picked])][:9000]
    C = C[top]
    value = np.concatenate([gain(c, rate(c, used, stacks, shifts), floor)[0] for c in np.array_split(C, max(1, len(C)//6000))])
    kept, fresh = [], np.zeros(len(C), int)
    global taken
    while len(kept) < most:
        i = int(np.argmax(value))
        if value[i] <= 0:
            break
        if fresh[i] < len(kept):                                     # score again after the last erasing, best first
            again = np.argsort(-value)[:400]
            again = again[fresh[again] < len(kept)]
            value[again] = gain(C[again], rate(C[again], used, stacks, shifts), floor)[0]
            fresh[again] = len(kept)
            continue
        line, _ = closer(C[i], floor, shifts, True)
        s = rate(line[None], used, fine, shifts)[0]
        g, size = gain(line[None], s[None], floor)
        value[i] = -9
        if g[0] <= 0 or size[0] < shortest:
            continue
        if len(taken) and (np.linalg.norm(line[len(line)//3:, None]-np.concatenate(taken)[None], axis=2).min(1) < .05).mean() > .4:
            continue                                                 # runs beside a limb that is already there
        taken.append(line)
        kept.append((line, float(s.mean()), float(size[0])))
        erase(line, shifts, (.055, .035) if points > 9 else (.035, .03))
    return kept


def trunk(shifts):
    """Straight stem up to the lowest limb."""
    best, line = -9, None
    base, top = np.array([0, 0.]), np.array([0, 0.])
    t = np.linspace(.06, 1, 12)[:, None]
    for step in (.06, .04, .025, .015, .01):
        m = rng.normal(size=(400, 4))*step*2
        m[0] = 0
        p = np.stack([np.c_[(base+k[:2])*(1-t)+(top+k[2:])*t, t*o.crown] for k in m]).astype('f')
        got = rate(p, used, coarse if step > .03 else fine, shifts).mean(1)
        i = int(np.argmax(got))
        base, top, best, line = base+m[i, :2], top+m[i, 2:], got[i], p[i]
    return np.vstack([[*(line[0, :2]+(line[0]-line[1])[:2]), 0], line]), float(best)


def align(parts, which, sharp, reach=14):
    """Shift of each view, in pixels, that lays these limbs on its lines."""
    P = np.concatenate([p for p in parts])
    D = np.concatenate([heading(p[None])[0] for p in parts])

    def one(i):
        v, stack, (x0, y0) = views[i], sharp[i], shots[i][2]
        px, ok, depth = image(v, P)
        e = image(v, P+.05*D)[0]-px
        b = np.round(np.arctan2(e[:, 1], e[:, 0])/np.pi*BINS).astype(int) % BINS
        best = -1, (0, 0)
        for dx in range(-reach, reach+1, 2):
            for dy in range(-reach, reach+1, 2):
                c, r = np.round(px[:, 0]+dx).astype(int)-x0, np.round(px[:, 1]+dy).astype(int)-y0
                k = ok & (c >= 0) & (r >= 0) & (c < stack.shape[2]) & (r < stack.shape[1])
                s = (stack[b[k], r[k], c[k]]/255.).mean()-.0025*np.hypot(dx, dy) if k.any() else 0
                best = max(best, (s, (dx, dy)))
        return best[1]
    return dict(zip(which, spread(one, which)))


views = choose()
if len(views) < 8:
    raise SystemExit(f'only {len(views)} views of this tree')
shots = spread(lines, views)
test = list(range(3, len(views), 5))
used = [i for i in range(len(views)) if i not in test]
shifts = {i: (0, 0) for i in range(len(views))}
cells = np.stack(np.meshgrid(*[np.arange(-o.radius, o.radius+.01, .1)]*2, np.arange(o.crown+.15, o.height*1.02, .1), indexing='ij'), -1).reshape(-1, 3)
cells = cells[np.hypot(cells[:, 0], cells[:, 1]) < o.radius]


def first(error, most):
    """Trunk and the limbs that leave it, the leader first."""
    global coarse, fine
    coarse, fine = (dict(enumerate(spread(lambda i: widen(shots[i], views[i], e), range(len(views))))) for e in (max(error, .045), error))
    stem, best = trunk(shifts)
    axis = (stem[-1]-stem[1])/(stem[-1, 2]-stem[1, 2])
    z = np.arange(o.crown-.05, o.crown+o.forks+.01, .1)
    S = stem[-1]+axis*(z-stem[-1, 2])[:, None]*[.6, .6, 1]           # the leader is not known yet: go straight on
    global taken
    kept, taken = [], []
    erase(stem, shifts, (.07, .06))
    for n in (1, most-1):
        s, e = [q.ravel() for q in np.meshgrid(np.arange(len(S)), np.arange(len(cells)), indexing='ij')]
        d = cells[e]-S[s]
        size = np.linalg.norm(d, axis=1)
        ok = (size > .45) & (d[:, 2] > np.cos(np.radians(o.flat if kept else 30))*size)
        kept += search(S[s[ok]], cells[e[ok]], o.margin[0], shifts, n, .45)
        if kept:
            c = kept[0][0]
            S = np.stack([np.interp(z[z > c[0, 2]], c[:, 2], q) for q in c.T], 1)
            S = np.vstack([S, stem[-1:], (stem[-1]+stem[-2])[None]/2, c[:1]])
    return stem, best, kept


def ways(kept, stem):
    return [stem.astype('f')]+[k[0] for k in kept]


clean = dict(enumerate(spread(lambda i: widen(shots[i], views[i], .035, False), range(len(views)))))
none = {i: (0, 0) for i in shifts}


def check(turn, fitted):
    """Support of all limbs in the views left out, turned about the trunk by this angle."""
    c, s = np.cos(turn), np.sin(turn)
    got = []
    for l in limbs[1:]:
        q = (np.array(l['line'])-[*stem[-1][:2], 0]) @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])+[*stem[-1][:2], 0]
        got.append(np.repeat(rate(q[None].astype('f'), test, clean, fitted)[0].mean(), max(1, int(l['length']*10))))
    return float(np.concatenate(got).mean())


turns = np.radians(np.arange(40, 330, 35))
if o.score:                                                          # a finished file, after limbs were dropped by hand
    limbs = json.loads(o.score.read_text())['limbs']
    line = np.array(limbs[0]['line'])
    stem = line[line[:, 2] <= max(o.crown+.01, line[1, 2])]
    real, turned = check(0, none), [check(t, none) for t in turns]
    print(f'{o.score.name}: {len(limbs)} limbs, {sum(l["length"] for l in limbs):.0f} m; support in {len(test)} unused views {real:.3f}, '
          f'turned {np.mean(turned):.3f} (max {max(turned):.3f})')
    raise SystemExit
stem, best, kept = first(.04, 8)
print(f'{len(views)} views, {min(v[0] for v in views):.0f} to {max(v[0] for v in views):.0f} m; stem {best:.2f}, first limbs {[round(k[1], 2) for k in kept]}')
for error in (.028, .018):
    sharp = dict(enumerate(spread(lambda i: widen(shots[i], views[i], error/2, False), range(len(views)))))
    shifts.update(align(ways(kept, stem), range(len(views)), sharp))
    stem, best, kept = first(error, o.limbs[0])
    print(f'error {error}: shifts {np.mean([np.hypot(*s) for s in shifts.values()]):.1f} px; stem {best:.2f}, limbs {[round(k[1], 2) for k in kept]}')

limbs = [dict(parent=-1, support=round(best, 2), length=round(float(np.linalg.norm(np.diff(stem, axis=0), axis=1).sum()), 2), line=stem)]
if kept[0][0][0, 2] > stem[-1, 2]+.04:                               # the trunk goes on to the leader
    limbs[0]['line'] = np.vstack([stem, kept[0][0][0]])
limbs += [dict(parent=0, support=round(s, 2), length=round(l, 2), line=c) for c, s, l in kept]
young = list(range(1, len(limbs)))
for order, most in enumerate(o.limbs[1:]):                           # branches of the limbs found so far
    S, D, own = [], [], []
    for j in range(1, len(limbs)):
        c = limbs[j]['line']
        k = np.linspace(.2, 1., max(2, int(limbs[j]['length']/.1)))*(len(c)-1)
        S.append(np.stack([np.interp(k, np.arange(len(c)), q) for q in c.T], 1))
        h = heading(c[None])[0]
        D.append(np.stack([np.interp(k, np.arange(len(c)), q) for q in h.T], 1))
        own.append(np.full(len(k), j))
    S, D, own = map(np.concatenate, (S, D, own))
    n = 160000 if order == 0 else 110000
    s = rng.integers(0, len(S), n)
    size = rng.uniform(.22, [.95, .6][min(order, 1)], n)
    way = rng.normal(size=(n, 3))
    way /= np.linalg.norm(way, axis=1)[:, None]
    way = D[s]+way*rng.uniform(.2, 1.1, n)[:, None]+[0, 0, .15]
    way /= np.linalg.norm(way, axis=1)[:, None]
    E = S[s]+way*size[:, None]
    ok = (np.hypot(E[:, 0], E[:, 1]) < o.radius) & (E[:, 2] < o.height*1.03) & (E[:, 2] > o.crown-.1)
    got = search(S[s][ok], E[ok], o.margin[min(order, 1)+1], shifts, most, .18, points=7, start_dir=D[s][ok])
    for c, q, l in got:
        limbs.append(dict(parent=int(own[np.linalg.norm(S-c[0], axis=1).argmin()]), support=round(q, 2), length=round(l, 2), line=c))
    print(f'order {order+2}: {len(got)} limbs, support {[g[1].__round__(2) for g in got][:8]} ... {[g[1].__round__(2) for g in got][-4:]}')

for l in limbs:
    l['line'] = np.round(np.array(l['line']), 3).tolist()
real, turned = check(0, none), [check(t, none) for t in turns]
o.output.parent.mkdir(parents=True, exist_ok=True)
o.output.write_text(json.dumps(dict(at=[x, y], height=o.height, unseen=round(real, 3), turned=round(float(np.mean(turned)), 3),
                                    views=[[v[2], v[3]] for v in views], limbs=limbs)))
print(f'trunk at {o.crown:.1f} m stands {np.round(stem[-1][:2], 2).tolist()} m from the foot, at the ground {np.round(stem[0][:2], 2).tolist()}; {len(limbs)} limbs, {sum(l["length"] for l in limbs):.0f} m; '
      f'support in {len(test)} unused views {real:.3f}, turned {np.mean(turned):.3f} (max {max(turned):.3f}); with the shifts of these views {check(0, shifts):.3f}')
sheet = []
order = sorted(test, key=lambda i: views[i][1])
for i in [order[0], order[len(order)//2], order[-1]]:
    v, im = views[i], shots[i][3]
    ends = image(v, np.array([[0, 0, 0], [0, 0, o.height]]))[0]
    c, e = ends.mean(0).astype(int), int(np.clip(np.linalg.norm(ends[0]-ends[1])*.56, 80, 590))
    x0, y0 = np.clip(c[0]-e, 0, 1920-2*e), np.clip(c[1]-e, 0, 1200-2*e)
    f = 900/(2*e)
    crop = cv2.resize(im[y0:y0+2*e, x0:x0+2*e], (900, 900), interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_CUBIC)
    drawn = crop.copy()
    for j, l in enumerate(limbs):
        px = (image(v, np.array(l['line']), shifts[i])[0]-[x0, y0])*f
        cv2.polylines(drawn, [np.round(px*8).astype(int)], False, tuple(int(c) for c in cv2.applyColorMap(np.uint8([[j*47 % 256]]), 2)[0, 0]), 2 if j < 1+len(kept) else 1, cv2.LINE_AA, 3)
    row = np.hstack([crop, drawn])
    cv2.putText(row, f'g{v[2]} c{v[3]} {v[0]:.0f} m, from {v[1]:.0f} deg (unused view)', (8, 22), 0, .6, (0, 0, 255), 2, cv2.LINE_AA)
    sheet.append(row)
cv2.imwrite(str(o.sheet or o.output.with_suffix('.jpg')), np.vstack(sheet), [1, 90])
