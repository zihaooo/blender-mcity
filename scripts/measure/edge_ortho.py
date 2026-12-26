"""Sharp orthophotos of the ground for tracing edges, for measurement only.

Every ground cell takes its colour from the closest camera passes, so a line stays as
sharp as in the best photograph. A second height can be given for raised features: a
curb top 11 cm above the road is displaced by up to 40 cm if it is drawn at road level.
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import map_coordinates

from mcity import BACKBONE, DRIVE, ROOT
from mcity.camera import calibration, views as rig_views
from mcity.ground import surface

X0, Y0, X1, Y1 = -52, -42, 198, 368
TILE = 16
S = {}


JUMPS = [s['g'] for s in json.loads((ROOT/'layout/review/july_camera_height.json').read_text())['stretches']]      # July instants with a wrong camera height


def steady(photos):
    """The photos without those of JUMPS. November photos all stay."""
    return [v for v in photos if not any(a <= v.get('g', -1) <= b for a, b in JUMPS)]


def july_views(gap):
    import csv
    with np.load(BACKBONE/'sfm_full.npz') as f:
        poses = f['world_from_cam0']
    with (DRIVE/'index/frames.csv').open() as f:
        rows = list(csv.DictReader(f))
    first = [v for v in rig_views() if v['g'] == 0]
    front = np.array(first[0]['pose'])
    rig = {v['cam']: np.linalg.solve(front, np.array(v['pose'])) for v in first}
    last, out = np.full(3, 1e9), []
    for g, row in enumerate(rows):
        if (g+2) % 10 == 0 or np.linalg.norm(poses[g, :3, 3]-last) < gap:
            continue
        last = poses[g, :3, 3]
        base = DRIVE/'chunks'/row['chunk']/'processed/native/000'
        name = row.get('t') or row.get('frame') or row.get('local')
        for cam, m in rig.items():
            out.append(dict(g=g, cam=cam, pose=poses[g] @ m, file=str(base/f'images/{int(name):03d}_{cam}.png'),
                            hood=str(base/f'ego_masks/{cam}.png')))
    return out, {c: calibration(c) for c in rig}


def november_views(gap):
    from mcity import n24
    ids, poses = n24.poses(False)
    last, out = np.full(3, 1e9), []
    for g, pose in zip(ids, poses):
        if g % 10 == 0 or np.linalg.norm(pose[:3, 3]-last) < gap:
            continue
        last = pose[:3, 3]
        for cam in n24.CAMS:
            try:
                out.append(dict(g=int(g), cam=cam, pose=pose @ n24.cam0_from_camera(cam), file=str(n24.photo(g, cam)), hood='n24'))
            except ValueError:
                pass
    return out, {c: n24.calibration(c) for c in n24.CAMS}


def hoods(views):
    out = {}
    for v in views:
        if v['cam'] not in out:
            if v['hood'] == 'n24':
                from mcity import n24
                out[v['cam']] = n24.hood(v['cam'])
            else:
                out[v['cam']] = cv2.imread(v['hood'], 0) if v['cam'] in (0, 5) else None
    return out


def project(xyz, pose, k, d):
    p = (xyz-pose[:3, 3]) @ pose[:3, :3]
    z = np.maximum(p[:, 2], 1e-6)
    x, y = p[:, 0]/z, p[:, 1]/z
    k1, k2, p1, p2 = d[:4]
    r = x*x+y*y
    f = 1+r*(k1+r*k2)
    return np.stack([(x*f+2*p1*x*y+p2*(r+2*x*x))*k[0, 0]+k[0, 2], (y*f+p1*(r+2*y*y)+2*p2*x*y)*k[1, 1]+k[1, 2]], 1), p[:, 2]


def tile(job):
    tx, ty = job
    cv2.setNumThreads(1)
    n = TILE*S['res']
    x = tx+(np.arange(n)+.5)/S['res']
    y = ty+(np.arange(n)+.5)/S['res']
    gx, gy = np.meshgrid(x, y)
    h = [map_coordinates(S['z'], [gy-Y0, gx-X0], order=1)+up for up in S['lift']]
    total = [np.zeros((n, n, 3), 'f') for _ in h]
    mass = [np.zeros((n, n), 'f') for _ in h]
    mid = np.array([tx+TILE/2, ty+TILE/2])
    near = np.flatnonzero(np.linalg.norm(S['at']-mid, axis=1) < S['reach']+TILE*.71)
    for i in near:
        v = S['views'][i]
        c, axis = v['pose'][:3, 3], v['pose'][:2, 2]
        dx, dy = gx-c[0], gy-c[1]
        r2 = dx*dx+dy*dy
        ahead = dx*axis[0]+dy*axis[1]
        use = (r2 < S['reach']**2) & (ahead > 1.2) & (ahead**2 > r2*.3)
        if not use.any():
            continue
        im = None
        for up, (t, m) in enumerate(zip(total, mass)):
            iy, ix = np.nonzero(use)
            uv, z = project(np.c_[gx[iy, ix], gy[iy, ix], h[up][iy, ix]], v['pose'], *S['lens'][v['cam']])
            ok = (uv[:, 0] > 3) & (uv[:, 0] < 1916) & (uv[:, 1] > 3) & (uv[:, 1] < 1196) & (z > .5)
            iy, ix, uv = iy[ok], ix[ok], uv[ok]
            if not len(iy):
                continue
            hood = S['hood'][v['cam']]
            if hood is not None:
                ok = hood[np.rint(uv[:, 1]).astype(int), np.rint(uv[:, 0]).astype(int)] == 0
                iy, ix, uv = iy[ok], ix[ok], uv[ok]
            w = 1/(1+r2[iy, ix]/6)**4
            better = w > .02*np.maximum(m[iy, ix], 1e-12)
            iy, ix, uv, w = iy[better], ix[better], uv[better], w[better]
            if not len(iy):
                continue
            if im is None:
                im = cv2.imread(v['file'])
                if im is None:
                    break
            pad = -len(uv) % 256
            grid = np.pad(uv, ((0, pad), (0, 0))).reshape(-1, 256, 2).astype('f')
            colour = cv2.remap(im, grid, None, cv2.INTER_LINEAR).reshape(-1, 3)[:len(uv)]
            t[iy, ix] += colour*w[:, None]
            m[iy, ix] += w
    return tx, ty, [np.clip(t/np.maximum(m, 1e-12)[:, :, None], 0, 255).astype('u1') for t, m in zip(total, mass)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--drive', choices=('fns', 'n24'), default='fns')
    ap.add_argument('--resolution', type=int, default=40, help='pixels per metre')
    ap.add_argument('--lift', type=float, nargs='+', default=[0., .115], help='heights above the road surface, metres')
    ap.add_argument('--gap', type=float, default=.7, help='least travel between two used instants, metres')
    ap.add_argument('--reach', type=float, default=13)
    ap.add_argument('--box', type=float, nargs=4, help='only this part: x0 y0 x1 y1')
    ap.add_argument('--output', type=Path, required=True, help='folder; one .npy per height')
    ap.add_argument('--jobs', type=int, default=24)
    opts = ap.parse_args()
    views, lens = (july_views if opts.drive == 'fns' else november_views)(opts.gap)
    gx, gy = np.meshgrid(np.arange(X0, X1+1), np.arange(Y0, Y1+1))
    S.update(views=views, lens=lens, hood=hoods(views), at=np.array([v['pose'][:2, 3] for v in views]), res=opts.resolution,
             reach=opts.reach, lift=opts.lift, z=surface()(np.stack([gx, gy], 2)).astype('f'))
    opts.output.mkdir(parents=True, exist_ok=True)
    size = ((Y1-Y0)*opts.resolution, (X1-X0)*opts.resolution, 3)
    maps = [np.lib.format.open_memmap(opts.output/f'{opts.drive}_{int(round(up*100)):02}.npy', 'w+', 'u1', size) for up in opts.lift]
    x0, y0, x1, y1 = opts.box or (X0, Y0, X1, Y1)
    jobs = [(x, y) for y in range(Y0, Y1, TILE) for x in range(X0, X1, TILE)
            if x < x1 and x+TILE > x0 and y < y1 and y+TILE > y0 and
            np.linalg.norm(S['at']-[x+TILE/2, y+TILE/2], axis=1).min() < opts.reach+TILE*.71]
    print(len(views), 'views', len(jobs), 'tiles', flush=True)
    with ProcessPoolExecutor(opts.jobs, mp_context=get_context('fork')) as ex:
        for tx, ty, parts in ex.map(tile, jobs):
            r, c = (ty-Y0)*opts.resolution, (tx-X0)*opts.resolution
            for m, p in zip(maps, parts):
                part = m[r:r+p.shape[0], c:c+p.shape[1]]
                part[:] = p[:part.shape[0], :part.shape[1]]


if __name__ == '__main__':
    main()
