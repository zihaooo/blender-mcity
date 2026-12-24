"""Straightened photograph of an upright surface along a plan line, for measurement only.

Used to read where banners, posts and openings sit on a fence or wall. Each cell takes its
colour from the closest and most frontal July photographs.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import shapely as sh

from edge_ortho import hoods, july_views, november_views, project
from mcity.ground import surface


def unroll(line, low, high, step, views, lens, hood, reach=16.):
    """Image rows run from the top down, columns along the line."""
    line = sh.LineString(line)
    s = np.arange(0, line.length, step)
    xy = sh.get_coordinates(sh.line_interpolate_point(line, s))
    t = np.gradient(xy, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    normal = np.c_[-t[:, 1], t[:, 0]]
    ground = surface()(xy)
    up = np.arange(high, low, -step)
    total, mass = np.zeros((len(up), len(s), 3)), np.zeros((len(up), len(s)))
    for v in views:
        c = v['pose'][:3, 3]
        d = c[:2]-xy
        r = np.linalg.norm(d, axis=1)
        if r.min() > reach:
            continue
        front = np.abs((d*normal).sum(axis=1))/r
        col = np.flatnonzero((r < reach) & (front > .3) & (((xy-c[:2]) @ v['pose'][:2, 2]) > .5))
        if len(col) < 4:
            continue
        k, h = np.meshgrid(col, np.arange(len(up)))
        k, h = k.ravel(), h.ravel()
        uv, z = project(np.c_[xy[k], ground[k]+up[h]], v['pose'], *lens[v['cam']])
        ok = (uv > 3).all(axis=1) & (uv < [1916, 1196]).all(axis=1) & (z > .5)
        mask = hood[v['cam']]
        if mask is not None:
            q = np.rint(np.clip(uv, 0, [1919, 1199])).astype(int)
            ok &= mask[q[:, 1], q[:, 0]] == 0
        w = (front[k]**2/(1+r[k]**2/20))**4
        ok &= w > .05*mass[h, k]
        if ok.sum() < 200:
            continue
        k, h, uv, w = k[ok], h[ok], uv[ok].astype('f'), w[ok]
        pad = -len(uv) % 1024
        grid = np.pad(uv, ((0, pad), (0, 0))).reshape(-1, 1024, 2)
        colour = cv2.remap(cv2.imread(v['file']), grid, None, cv2.INTER_LINEAR).reshape(-1, 3)[:len(k)]
        total[h, k] += colour*w[:, None]
        mass[h, k] += w
    return (total/np.maximum(mass, 1e-12)[:, :, None]).clip(0, 255).astype('u1')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--line', required=True, help='JSON list of MAP points')
    ap.add_argument('--height', type=float, nargs=2, default=[-.3, 3.])
    ap.add_argument('--step', type=float, default=.02)
    ap.add_argument('--drive', choices=('fns', 'n24'), default='fns')
    ap.add_argument('--gap', type=float, default=1.)
    ap.add_argument('--output', type=Path, required=True)
    opts = ap.parse_args()
    views, lens = (july_views if opts.drive == 'fns' else november_views)(opts.gap)
    im = unroll(json.loads(opts.line), *opts.height, opts.step, views, lens, hoods(views))
    cv2.imwrite(str(opts.output), im)
    print(im.shape)


if __name__ == '__main__':
    main()
