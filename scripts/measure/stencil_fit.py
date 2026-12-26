"""Place, direction and size of the painted letters and arrows, from all photographs. It changes no layout file.

PYTHONPATH=src:.:scripts/measure .venv/bin/python scripts/measure/stencil_fit.py --output work/stencils.json [--only 24 25]

Each photograph near a symbol is unrolled onto the ground of the model, 1 cm a point, and split into paint and pavement. The mean of the
photographs of one passage is a map of the paint. Shift, turn, length and width of the symbol are chosen so that the difference from this
map is smallest. Passages are fitted one by one: their spread says how sure a value is. Letters that are worn away on one side pull the
size: read `left` (share of the paint that still differs) before using a size. The height of the ground must be right first.
"""
import argparse
import json
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import minimize
from scipy.ndimage import map_coordinates
import shapely as sh

import edge_ortho
from edge_place import Top
from paint_shift import V, load_views, moment
from paint_solve import NOVEMBER, PAUSE
from components.road.marking.model import MARKINGS
from components.road.marking.stencils import stencil

CELL, RIM, FAR, COARSE = .01, .35, 13., .035
S = {}


def grid(kind):
    x0, y0, x1, y1 = stencil(kind).bounds
    return np.meshgrid(np.arange(x0-RIM, x1+RIM, CELL), np.arange(y0-RIM, y1+RIM, CELL))


def on_map(p, x, y, bearing):
    c, s = np.cos(np.radians(bearing)), np.sin(np.radians(bearing))
    return np.stack([c*p[..., 0]+s*p[..., 1]+x, -s*p[..., 0]+c*p[..., 1]+y], -1)


def photo(job):
    drive, i, todo = job
    cv2.setNumThreads(1)
    views, lens, hoods = V[drive]
    v, image, found = views[i], None, []
    for n in todo:
        xyz, shape, model = S[n]
        uv, deep = edge_ortho.project(xyz, v['pose'], *lens[v['cam']])
        ok = (deep > .8) & (uv > 3).all(1) & (uv < [1915, 1195]).all(1)
        if ok[model.ravel()].mean() < .97:
            continue
        hood = hoods[v['cam']]
        uv = np.where(ok[:, None], uv, 10).astype('f').reshape(*shape, 2)
        if hood is not None:
            ok &= np.asarray(hood)[uv[..., 1].astype(int), uv[..., 0].astype(int)].ravel() == 0
            if ok[model.ravel()].mean() < .97:
                continue
        down, over = uv[1:, 1:]-uv[:-1, 1:], uv[1:, 1:]-uv[1:, :-1]
        step = np.abs(down[..., 0]*over[..., 1]-down[..., 1]*over[..., 0])[model[1:, 1:]]        # square pixels per cell
        if CELL/np.sqrt(max(np.median(step), 1e-9)) > COARSE:
            continue
        if image is None:
            image = cv2.imread(str(v['file']))
        grey = cv2.remap(image, uv[..., 0], uv[..., 1], cv2.INTER_LINEAR).astype('f') @ np.array([.1, .45, .45], 'f')
        grey[~ok.reshape(shape)] = np.nan
        far = cv2.dilate(model.astype('u1'), np.ones((13, 13))) == 0
        dark = np.nanmedian(grey[far])
        light = np.nanquantile(grey[model], .7)
        if not light > 1.15*dark+5:
            continue
        found.append((n, drive, moment(str(v['file'])), np.clip((grey-dark)/(light-dark), -.3, 1.3).astype('f2')))
    return found


def fit(paint, soft, gx, gy):
    """Shift, turn and size that move the symbol of the layout onto this map of the paint."""
    middle = np.array([gx.mean(), gy.mean()])
    ok = np.isfinite(paint)
    target = np.where(ok, paint, 0)
    lot = soft.sum()

    def cost(v):
        a = np.radians(v[2]*10)
        c, s = np.cos(a), np.sin(a)
        x, y = gx-middle[0]-v[0]*.1, gy-middle[1]-v[1]*.1
        x, y = (c*x-s*y)/(1+v[3]*.1), (s*x+c*y)/(1+v[4]*.1)
        m = map_coordinates(soft, [(y+middle[1]-gy[0, 0])/CELL, (x+middle[0]-gx[0, 0])/CELL], order=1)
        return np.abs(m-target)[ok].sum()/lot
    # the shift first, over the whole range at once; then all five values together
    size = [cv2.getOptimalDFTSize(k) for k in soft.shape]
    link = np.fft.irfft2(np.fft.rfft2(target, size)*np.conj(np.fft.rfft2(soft-soft.mean(), size)), size)
    reach = int(.3/CELL)
    near = np.roll(link, (reach, reach), (0, 1))[:2*reach+1, :2*reach+1]
    j, i = np.unravel_index(near.argmax(), near.shape)
    first = np.array([(i-reach)*CELL*10, (j-reach)*CELL*10, 0, 0, 0])
    best = minimize(cost, first, method='Nelder-Mead', options=dict(xatol=.004, fatol=2e-5, maxiter=500, initial_simplex=first+np.vstack([np.zeros(5), np.diag([.2, .2, .15, .25, .25])])))
    v = best.x
    return [v[0]*.1, v[1]*.1, v[2]*10, 1+v[3]*.1, 1+v[4]*.1, best.fun, cost(np.zeros(5))]


def one(job):
    n, passage, paint, count = job
    kind = MARKINGS['stencils'][n][0]
    gx, gy = grid(kind)
    model = sh.contains_xy(stencil(kind), gx, gy).astype('f')
    # soft threshold: worn paint counts less, the edge stays where it is
    return n, passage, count, fit(np.where(np.isfinite(paint), np.clip(2*paint-.5, 0, 1), np.nan), cv2.GaussianBlur(model, (0, 0), 1.2), gx, gy)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--only', type=int, nargs='*')
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--maps', type=Path, help='folder for one picture per symbol and the map of its paint in each drive')
    ap.add_argument('--processes', type=int, default=4)
    opts = ap.parse_args()
    top, rows = Top(), MARKINGS['stencils']
    todo = [n for n in range(len(rows)) if opts.only is None or n in opts.only]
    at = {}
    for n in todo:
        kind, x, y, bearing = rows[n]
        gx, gy = grid(kind)
        p = on_map(np.stack([gx, gy], -1), x, y, bearing)
        z = top(p[::10, ::10].reshape(-1, 2)).reshape(p[::10, ::10].shape[:2])
        z = np.where(np.isfinite(z), z, np.nanmedian(z)).astype('f')
        j, i = np.meshgrid(np.arange(gx.shape[0])/10, np.arange(gx.shape[1])/10, indexing='ij')
        z = map_coordinates(z, [j, i], order=1, mode='nearest')
        S[n] = np.c_[p.reshape(-1, 2), z.ravel()], gx.shape, sh.contains_xy(stencil(kind), gx, gy)
        at[n] = np.array([x, y])
    xy = np.array([at[n] for n in todo])
    load_views(.8, (*xy.min(0), *xy.max(0)))
    jobs = []
    for drive, (views, _, _) in V.items():
        for i, v in enumerate(views):
            d = xy-v['pose'][:2, 3]
            near = [todo[k] for k in np.flatnonzero((np.linalg.norm(d, axis=1) < FAR) & (d @ v['pose'][:2, 2] > 1.5))]
            if near:
                jobs.append((drive, i, near))
    print(len(jobs), 'photos', flush=True)
    seen = {}
    with get_context('fork').Pool(opts.processes) as pool:
        for part in pool.imap_unordered(photo, jobs, chunksize=2):
            for n, drive, t, paint in part:
                seen.setdefault((n, drive), []).append((t, paint))
        todo = []
        for (n, drive), found in seen.items():
            t = np.array([f[0] for f in found])
            order = np.argsort(t)
            for k, part in enumerate(np.split(order, np.flatnonzero(np.diff(t[order]) > PAUSE)+1)):
                if len(part) >= 3:
                    stack = np.stack([found[i][1] for i in part]).astype('f')
                    todo.append((n, k+(NOVEMBER if drive == 'n24' else 0), np.nanmedian(stack, 0), len(part)))
        out = pool.map(one, todo, chunksize=1)
        pool.close()
        pool.join()
    result = {}
    for n in sorted({o[0] for o in out}):
        f = np.array([o[3] for o in out if o[0] == n])
        july = np.array([o[1] < NOVEMBER for o in out if o[0] == n])
        kind, x, y, bearing = rows[n]
        w = np.clip(1-f[:, 5], .05, 1)
        mid = np.average(f, 0, w)
        spread = f.std(0)/max(1, np.sqrt(len(f)-1))
        px, py = on_map(np.array(mid[:2])+0*mid[:2], 0, 0, bearing)
        result[n] = dict(kind=kind, move=[round(float(v), 4) for v in (px, py)], turn=round(float(mid[2]), 2), size=np.round(mid[3:5], 4).tolist(),
                         spread=np.round(spread[:5], 4).tolist(), left=np.round(mid[5:], 3).tolist(), passages=len(f), july=int(july.sum()), each=np.round(f, 4).tolist())
        print(f'{n:2d} {kind:13} right {100*mid[0]:+5.1f} ahead {100*mid[1]:+5.1f} cm (+-{100*spread[0]:.1f} {100*spread[1]:.1f}) turn {mid[2]:+5.1f} deg  size across {mid[3]:.3f} along {mid[4]:.3f} '
              f'(+-{spread[3]:.3f} {spread[4]:.3f})  difference {mid[6]:.2f} -> {mid[5]:.2f}  {len(f)} passages, {july.sum()} in July')
        if opts.maps:
            opts.maps.mkdir(parents=True, exist_ok=True)
            mean = {name: np.nan_to_num(np.nanmedian(np.stack(some), 0)) for name, j in (('july', True), ('november', False))
                    if (some := [o[2] for o in todo if o[0] == n and (o[1] < NOVEMBER) == j])}
            np.savez_compressed(opts.maps/f'{n:02d}.npz', **mean)
            tiles = list(mean.values())
            edge = cv2.morphologyEx(S[n][2].astype('u1'), cv2.MORPH_GRADIENT, np.ones((2, 2), 'u1')) > 0
            show = []
            for t in tiles:
                q = np.repeat((np.clip(t, 0, 1)*255).astype('u1')[..., None], 3, 2)
                q[edge] = (0, 0, 255)
                show.append(q[::-1])
            cv2.imwrite(str(opts.maps/f'{n:02d}_{kind}.png'), np.hstack(show))
    opts.output.write_text(json.dumps(result))


if __name__ == '__main__':
    main()
