"""Sharp overhead maps of the pavement for reading cracks: light as a share of the asphalt around it, 1 cm per pixel, one file per drive.

Every cell of half a metre takes its light from the photos that show it finest. The photos are moved onto each other first: poses and
ground height leave 1 to 5 cm between them, which would smear a crack. The light of every photo is divided by the light of the asphalt in it, so
exposure and lens shading leave no steps. What only few of the photos show, such as the shadow of the scanner car, drops out.

    pavement_maps.py --drive fns --output DIR [--jobs 3] [--part 0 2]     one file per block of 16 m
    pavement_maps.py --drive fns --output DIR --join                      DIR/fns.npy: light / asphalt * 100, 0: not seen; south row first, origin (-52, -42)

Instants with g % 10 == 3 (July) or 5 (November) are left out: they stay for checks. Held-out instants are never used.
"""
import os
for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'
import argparse
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
import sys
import time

import cv2
import numpy as np
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree
import shapely as sh

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT), str(ROOT/'scripts/measure')]
from edge_ortho import hoods, july_views, november_views, project   # noqa: E402
from mcity import BACKBONE, n24   # noqa: E402

X0, Y0, X1, Y1, R = -52, -42, 198, 368, 100   # the map, metres; pixels per metre
BLOCK, EDGE, CELL = 16, 1, .5                 # metres
LAYERS, REACH, FINEST = 6, 17, 160            # photos per cell; metres; more pixels per metre than this do not count
CLEAR, LEAST = 12, 8                          # pixels per metre: photos coarser than CLEAR count only where no finer one shows the place, below LEAST none does
CHECK = {'fns': 3, 'n24': 5}                  # g % 10 of the instants that stay for checks
PLAY, WINDOW = .07, 1.                        # largest move of a photo, half the window it is read in, metres
NODE = 10                                     # map pixels between two exact places in a photo
S = {}
cv2.setNumThreads(1)
LINEAR = np.arange(256)/255
LINEAR = np.where(LINEAR <= .04045, LINEAR/12.92, ((LINEAR+.055)/1.055)**2.4).astype('f')


def photos(drive, gap):
    """The photos of a drive without the instants that stay for checks, and the lenses."""
    if drive == 'fns':
        views, lens = july_views(gap)
        with np.load(BACKBONE/'sfm_full.npz') as f:
            track = f['world_from_cam0']
        g = np.arange(len(track))
    else:
        views, lens = november_views(gap)
        g, track = n24.poses(False)
    tree, out = cKDTree(track[:, :3].reshape(len(track), -1)), []
    for v in views:                                                       # the photos of an instant follow each other, the front camera first
        if v['cam'] == 0:
            at = g[tree.query(v['pose'][:3].ravel())[1]]
        if at % 10 != CHECK[drive]:
            out.append(v)
    return out, lens


def pixels(x, y, view):
    uv, z = project(np.c_[x, y, map_coordinates(S['z'], [y-Y0, x-X0], order=1)], view['pose'], *S['lens'][view['cam']])
    return uv, (uv[:, 0] > 4) & (uv[:, 0] < 1915) & (uv[:, 1] > 4) & (uv[:, 1] < 1195) & (z > .5)


def fineness(x, y, view):
    """Pixels of the photo per metre of ground in the direction where they are fewest; 0 where the photo does not show the place."""
    a, ok = pixels(x, y, view)
    hood = S['hood'][view['cam']]
    if hood is not None:
        i = np.flatnonzero(ok)
        ok[i] = hood[np.rint(a[i, 1]).astype(int), np.rint(a[i, 0]).astype(int)] == 0
    b, c = (pixels(x+u, y+v, view)[0]-a for u, v in ((.02, 0), (0, .02)))
    p, q, r, s = b[:, 0]/.02, c[:, 0]/.02, b[:, 1]/.02, c[:, 1]/.02
    big = p*p+q*q+r*r+s*s
    return np.where(ok, np.sqrt(np.maximum(big-np.sqrt(np.maximum(big*big-4*(p*s-q*r)**2, 0)), 0)/2), 0)


def picture(view, corner, size):
    """The part of a photo that shows the ground from corner (x, y) over size metres: light, -1 on the hood; and its first row and column."""
    x, y = (q.ravel() for q in np.meshgrid(*(np.linspace(c, c+s, 40) for c, s in zip(corner, size))))
    uv, ok = pixels(x, y, view)
    (c, r), (d, q) = (np.clip(f(uv[ok], 0)+e, 0, [1920, 1200]).astype(int) for f, e in ((np.min, -30), (np.max, 30)))
    out = LINEAR[cv2.imread(view['file'])[r:q, c:d]] @ np.array([.07, .72, .21], 'f')
    hood = S['hood'][view['cam']]
    if hood is not None:
        out[cv2.dilate(hood, np.ones((9, 9)))[r:q, c:d] > 0] = -1
    return out.astype('f'), (r, c)


def tone(value, use):
    """The light of the asphalt: the mean over about half a metre without what is far from it. And where it is known."""
    q = R//10
    size = (value.shape[1]//q, value.shape[0]//q)
    small, w = (cv2.resize(a.astype('f'), size, interpolation=cv2.INTER_AREA) for a in (value*use, use))
    small, w = small/np.maximum(w, 1e-6), (w > .9).astype('f')
    out = small
    for limit in (np.inf, .35, .2, .2):
        good = w*(np.abs(small-out) <= limit*np.maximum(out, 1e-6))
        mass = cv2.GaussianBlur(good, (0, 0), 5)
        out = np.where(mass > .01, cv2.GaussianBlur(good*small, (0, 0), 5)/np.maximum(mass, 1e-6), out)
    return (cv2.resize(p.astype('f'), value.shape[::-1], interpolation=cv2.INTER_LINEAR) for p in (out, mass))


def spread(n):
    """Matrix (n, n/NODE+1) that takes values at the nodes, on the borders of every NODE-th pixel, to the pixels between them."""
    at = (np.arange(n)+.5)/NODE
    low = at.astype(int)
    out = np.zeros((n, n//NODE+1), 'f')
    out[np.arange(n), low], out[np.arange(n), low+1] = 1-(at-low), at-low
    return out


def sample(part):
    """One photo on the ground: share of the asphalt light, nan where not seen."""
    (im, corner), box = part['picture'], part['box']
    gx, gy = np.meshgrid(*part['nodes'])
    uv, ok = pixels((gx+part['move'][0]).ravel(), (gy+part['move'][1]).ravel(), part['view'])
    uv = np.where(ok[:, None], uv-corner[::-1], -1e4).reshape(*gx.shape, 2)
    rows, cols = (spread(b.stop-b.start) for b in box)
    grid = np.stack([rows @ uv[:, :, i].astype('f') @ cols.T for i in (0, 1)], 2)
    value = cv2.remap(im, grid, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=-1)
    good = value > 0
    base, sure = tone(value, good & S['clean'][box])
    return np.where(good & (sure > .01), value/np.maximum(base, 1e-4), np.nan).astype('f')


def join(parts, n):
    """Mean of the photos without those that differ from the middle one, so without moving shadows. The layers of a pixel are filled in the order of the photos."""
    layers, weight, fill = np.full((LAYERS+2, n, n), np.nan, 'f'), np.zeros((LAYERS+2, n, n), 'f'), np.zeros((n, n), 'i8')
    for part in parts:
        box, value = part['box'], sample(part)
        level = fill[box]
        r, c = np.nonzero(np.isfinite(value) & (part['weight'] > 9) & (level < len(layers)))
        at = level[r, c], r+box[0].start, c+box[1].start
        layers[at], weight[at] = value[r, c], part['weight'][r, c]
        level[r, c] += 1
    order = np.sort(np.where(np.isfinite(layers), layers, np.inf), 0)
    middle = np.take_along_axis(order, np.minimum(fill*5//8, len(order)-1)[None], 0)[0]      # a little above the median: shadows are dark, light spots are rare
    with np.errstate(invalid='ignore'):
        w = np.where(np.abs(layers-middle) < .12+.25*middle, weight, 0)
    return (np.nan_to_num(layers)*w).sum(0)/np.maximum(w.sum(0), 1e-9), w.sum(0) > 0


def relief(value):
    """Lines and grain without the slow changes, the same for paint of any brightness."""
    value = np.minimum(value, 1.3)
    return cv2.GaussianBlur(value, (0, 0), 1.2)-cv2.GaussianBlur(value, (0, 0), 12)


def adjust(parts, total, seen, m):
    """Move every photo so that its lines and its grain lie on those of all photos together. The mean of the photos keeps its place."""
    n, p, h = len(total)//NODE+1, int(PLAY*R), int(WINDOW*R)
    moves, mass = np.zeros((2, n, n), 'f'), np.zeros((n, n), 'f')
    flat = relief(np.where(seen, total, 1))
    for part in parts:
        cells, box, move = part['cells'], part['box'], part['move']
        value = relief(np.nan_to_num(sample(part), nan=1.))
        sums = np.zeros((3, *cells.shape), 'f')
        for r, c in np.argwhere(cells):
            r0, r1 = (int(np.clip((r+.5)*m+s, p, value.shape[0]-p)) for s in (-h, h))
            c0, c1 = (int(np.clip((c+.5)*m+s, p, value.shape[1]-p)) for s in (-h, h))
            piece = flat[box][r0:r1, c0:c1]
            if min(piece.shape) < m or piece.std() < .01:
                continue
            fit = cv2.matchTemplate(value[r0-p:r1+p, c0-p:c1+p], piece, cv2.TM_CCOEFF_NORMED)
            _, top, _, (u, v) = cv2.minMaxLoc(fit)
            if top > .2 and 0 < u < 2*p and 0 < v < 2*p:
                bend = [(q[0]-q[2])/(2*(q[0]-2*q[1]+q[2])-1e-9) for q in (fit[v, u-1:u+2], fit[v-1:v+2, u])]
                sums[:, r, c] = top**2*(u-p+bend[0])/R, top**2*(v-p+bend[1])/R, top**2
        blur = [cv2.GaussianBlur(q, (0, 0), .8) for q in sums]
        step = np.stack([cv2.resize(q/(blur[2]+.02), move.shape[:0:-1], interpolation=cv2.INTER_LINEAR) for q in blur[:2]])
        part['move'] = np.clip(move+step, -PLAY, PLAY)
        part['place'] = tuple(slice(b.start//NODE, b.stop//NODE+1) for b in box)
        w = np.pad(part['weight'][::NODE, ::NODE], (0, 1), mode='edge')
        moves[(slice(None), *part['place'])] += part['move']*w
        mass[part['place']] += w
    blur = lambda q: cv2.GaussianBlur(q, (0, 0), .5*R/NODE)
    moves = np.stack([blur(q) for q in moves])/np.maximum(blur(mass), 1e-6)
    for part in parts:
        part['move'] = part['move']-moves[(slice(None), *part['place'])]


def filled(shape, corner, n):
    mask = np.zeros((n, n), 'u1')
    for p in sh.get_parts(shape.intersection(sh.box(*corner, corner[0]+n/R, corner[1]+n/R).buffer(1))):
        if p.geom_type == 'Polygon' and not p.is_empty:
            cv2.fillPoly(mask, [((np.asarray(r.coords)-corner)*R*16-8).round().astype(np.int32) for r in (p.exterior, *p.interiors)], 1, shift=4)
    return mask > 0


def block(job):
    bx, by = job
    start = time.time()
    n, m = (BLOCK+2*EDGE)*R, int(CELL*R)
    k, corner = n//m, (bx-EDGE, by-EDGE)
    road = filled(S['road'], corner, n)
    S['clean'] = road & ~filled(S['paint'], corner, n)
    cx, cy = (q.ravel() for q in np.meshgrid(*(q+(np.arange(k)+.5)*CELL for q in corner)))
    wanted = cv2.resize(cv2.dilate(road.astype('u1'), np.ones((31, 31))).astype('f'), (k, k), interpolation=cv2.INTER_AREA).ravel() > 0
    near = np.flatnonzero(np.linalg.norm(S['at']-[bx+BLOCK/2, by+BLOCK/2], axis=1) < REACH+BLOCK*.75)
    fine = np.zeros((len(near), k*k), 'f')
    for i, v in enumerate(near):
        c = S['views'][v]['pose'][:2, 3]
        j = np.flatnonzero(wanted & ((cx-c[0])**2+(cy-c[1])**2 < REACH**2))
        if len(j):
            fine[i, j] = np.minimum(fineness(cx[j], cy[j], S['views'][v]), FINEST)
    if not fine.any():
        return job, 0, 0
    order = np.argsort(-fine, 0, kind='stable')[:LAYERS]
    best = np.take_along_axis(fine, order, 0)
    good = best > np.maximum(np.maximum(.45*best[0], np.minimum(.6*best[0], CLEAR)), LEAST)
    parts = []
    for i in np.unique(order[good]):
        cells = ((order == i) & good).any(0).reshape(k, k)
        rows, cols = np.flatnonzero(cells.any(1)), np.flatnonzero(cells.any(0))
        a, b, c, d = max(rows[0]-1, 0), min(rows[-1]+2, k), max(cols[0]-1, 0), min(cols[-1]+2, k)
        cells, weight = cells[a:b, c:d], (cells*fine[i].reshape(k, k))[a:b, c:d]
        weight = cv2.GaussianBlur(cv2.resize(weight.astype('f'), ((d-c)*m, (b-a)*m), interpolation=cv2.INTER_NEAREST), (0, 0), .12*R)**2
        view, first = S['views'][near[i]], (corner[0]+c*CELL, corner[1]+a*CELL)
        nodes = [f+np.arange(s*m//NODE+1)*NODE/R for f, s in zip(first, (d-c, b-a))]
        parts.append(dict(view=view, box=np.s_[a*m:b*m, c*m:d*m], cells=cells, weight=weight, nodes=nodes,
                          picture=picture(view, first, ((d-c)*CELL, (b-a)*CELL)), move=np.zeros((2, len(nodes[1]), len(nodes[0])), 'f')))
    parts.sort(key=lambda p: p['view']['file'])
    total, seen = join(parts, n)
    for _ in range(2):
        adjust(parts, total, seen, m)
        total, seen = join(parts, n)
    np.savez_compressed(S['out']/f'{S["drive"]}_x{bx}_y{by}.npz', light=np.where(seen, np.clip(total*100, 1, 255), 0).round().astype('u1'),
                        fine=best[0].reshape(k, k).astype('u1'))
    return job, len(parts), time.time()-start


def joined(opts):
    """All blocks as one map. Neighbours pass into each other over the metre on both sides of their border."""
    blocks = {tuple(int(q[1:]) for q in f.stem.split('_')[1:]): f for f in sorted(opts.output.glob(f'{opts.drive}_x*.npz'))}
    out = np.lib.format.open_memmap(opts.output/f'{opts.drive}.npy', 'w+', 'u1', ((Y1-Y0)*R, (X1-X0)*R))
    fine = np.zeros((int((Y1-Y0)/CELL), int((X1-X0)/CELL)), 'u1')
    n, k, e = (BLOCK+2*EDGE)*R, int((BLOCK+2*EDGE)/CELL), int(EDGE/CELL)
    ramp = np.minimum((np.arange(n)+.5)/(2*EDGE*R), 1)
    ramp = np.minimum(ramp, ramp[::-1]).astype('f')
    for (bx, by), f in blocks.items():
        total, mass = np.zeros((n, n), 'f'), np.zeros((n, n), 'f')
        for dx in (-BLOCK, 0, BLOCK):
            for dy in (-BLOCK, 0, BLOCK):
                if (bx+dx, by+dy) in blocks:
                    with np.load(blocks[bx+dx, by+dy]) as part:
                        light = part['light'].astype('f')
                    here, there = (tuple(slice(max(s*d*R, 0), n+min(s*d*R, 0)) for d in (dy, dx)) for s in (1, -1))
                    w = (np.outer(ramp, ramp)*(light > 0))[there]
                    total[here] += light[there]*w
                    mass[here] += w
        core = np.s_[EDGE*R:-EDGE*R, EDGE*R:-EDGE*R]
        with np.load(f) as part:
            for whole, piece, r in ((out, (total/np.maximum(mass, 1e-6)).round().astype('u1')[core], R), (fine, part['fine'][e:-e, e:-e], int(1/CELL))):
                place = whole[(by-Y0)*r:, (bx-X0)*r:][:BLOCK*r, :BLOCK*r]
                place[:] = piece[:place.shape[0], :place.shape[1]]
    np.save(opts.output/f'{opts.drive}_fine.npy', fine)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--drive', choices=('fns', 'n24'), required=True)
    ap.add_argument('--gap', type=float, default=.35, help='least travel between two used instants, metres')
    ap.add_argument('--jobs', type=int, default=3)
    ap.add_argument('--part', type=int, nargs=2, default=(0, 1), help='only every n-th block, from this one')
    ap.add_argument('--at', type=float, nargs='*', help='only the blocks that hold these points: x y x y ...')
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--join', action='store_true')
    opts = ap.parse_args()
    opts.output.mkdir(parents=True, exist_ok=True)
    if opts.join:
        joined(opts)
        return
    from pavement_cracks import ground
    from mcity.ground import surface
    views, lens = photos(opts.drive, opts.gap)
    gx, gy = np.meshgrid(np.arange(X0, X1+1), np.arange(Y0, Y1+1))
    road, _, paint = ground()
    S.update(views=views, lens=lens, hood=hoods(views), at=np.array([v['pose'][:2, 3] for v in views]), z=surface()(np.stack([gx, gy], 2)).astype('f'),
             road=road, paint=paint.buffer(.03), out=opts.output, drive=opts.drive)
    jobs = [(x, y) for y in range(Y0, Y1, BLOCK) for x in range(X0, X1, BLOCK) if road.intersects(sh.box(x, y, x+BLOCK, y+BLOCK))]
    if opts.at:
        wanted = {(int((x-X0)//BLOCK*BLOCK+X0), int((y-Y0)//BLOCK*BLOCK+Y0)) for x, y in np.reshape(opts.at, (-1, 2))}
        jobs = [j for j in jobs if j in wanted]
    jobs = jobs[opts.part[0]::opts.part[1]]
    print(opts.drive, len(views), 'photos', len(jobs), 'blocks', flush=True)
    with ProcessPoolExecutor(opts.jobs, mp_context=get_context('fork')) as pool:
        for job, count, took in pool.map(block, jobs):
            print(job, count, 'photos', round(took), 's', flush=True)


if __name__ == '__main__':
    main()
