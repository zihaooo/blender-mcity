"""Carve the July sky masks into an upper limit for the canopy height at each point of the site.

A cell cannot hold foliage when several cameras see sky through it. What is left is an outer limit: tight
for the first row of trees and loose behind it. Writes work/canopy_limit.npz (top, seen, x0, y0, cell).
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json

import cv2
import numpy as np
from scipy import ndimage

from mcity import DRIVE, FITTED, WORK
from mcity.camera import calibration, pinhole
from mcity.ground import X, Y, surface

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--cell', type=float, default=2.)
parser.add_argument('--workers', type=int, default=24)
parser.add_argument('--output', default=str(WORK/'canopy_limit.npz'))
args = parser.parse_args()

gx, gy, gz = np.arange(-110, 262, args.cell), np.arange(-110, 442, args.cell), np.arange(2, 36, .5)
A, B = np.meshgrid(gx, gy)
ground = surface()(np.stack([A.clip(X[0]+2, X[-1]-2), B.clip(Y[0]+2, Y[-1]-2)], -1))
P = np.stack(np.broadcast_arrays(A[..., None], B[..., None], ground[..., None]+gz), -1).astype('f')
flat = P.reshape(-1, 3)


def carve(views):
    """Count, for every cell, the cameras that look at it and those that see sky there."""
    cv2.setNumThreads(1)
    sky, seen = np.zeros((2, len(flat)), 'u2')
    for view, path in views:
        mask = cv2.erode((cv2.imread(path, 0) > 0).astype('u1'), np.ones((7, 7), 'u1'))
        pose, (k, d), (w, h, f) = np.array(view['pose'], 'f'), calibration(view['cam']), pinhole(view['cam'])
        q = np.einsum('ni,ij->nj', P[:, :, 0].reshape(-1, 3)-pose[:3, 3], pose[:3, :3])   # einsum stays on one thread
        column = np.flatnonzero((q[:, 2] > 1.5) & (np.abs(q[:, 0]) < q[:, 2]*w/2/f))
        idx = (column[:, None]*len(gz)+np.arange(len(gz))).ravel()
        c = np.einsum('ni,ij->nj', flat[idx]-pose[:3, 3], pose[:3, :3])
        x, y = c[:, 0]/c[:, 2], c[:, 1]/c[:, 2]
        ok = np.abs(y) < h/2/f
        idx, x, y = idx[ok], x[ok], y[ok]
        r = x*x+y*y
        s = 1+d[0]*r+d[1]*r*r
        u = k[0, 0]*(x*s+2*d[2]*x*y+d[3]*(r+2*x*x))+k[0, 2]
        v = k[1, 1]*(y*s+d[2]*(r+2*y*y)+2*d[3]*x*y)+k[1, 2]
        ok = (u >= 0) & (v >= 0) & (u < 1919) & (v < 1199)
        seen[idx[ok]] += 1
        sky[idx[ok]] += mask[v[ok].astype(int), u[ok].astype(int)]
    return sky, seen


if __name__ == '__main__':
    rows = {int(r['g']): r for r in csv.DictReader(open(DRIVE/'sfm/backbone.csv'))}
    tasks = []
    for view in json.loads((FITTED/'survey_views.json').read_text()):
        assert (view['g']+2) % 10, 'held-out instant'
        r = rows[view['g']]
        folder = DRIVE/'chunks'/r['chunk']/'processed/native/000/sky_masks'
        tasks.append((view, str(folder/f"{int(r['t']):03d}_{view['cam']}.png")))
    sky, seen = np.zeros((2, len(flat)))
    with ProcessPoolExecutor(args.workers) as pool:
        for a, b in pool.map(carve, [tasks[i::args.workers] for i in range(args.workers)]):
            sky += a
            seen += b
    free = (sky >= 4) & (sky > .12*np.maximum(seen, 1))
    solid = (~free & (seen >= 4)).reshape(P.shape[:3])
    solid = ndimage.binary_opening(solid, np.ones((1, 1, 2), bool))
    top = np.where(solid.any(2), gz[len(gz)-1-solid[:, :, ::-1].argmax(2)]+.5, 0)
    np.savez_compressed(args.output, top=top, seen=seen.reshape(P.shape[:3]).max(2), x0=gx[0], y0=gy[0], cell=args.cell)
    print('Canopy limit, median and 95th percentile', np.percentile(top[top > 0], [50, 95]))
