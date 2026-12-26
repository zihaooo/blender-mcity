"""Hold the tree heights of the layout against the July sky masks.

A tree whose top stands in open sky is too tall. Each row is projected into every backbone view that shows its top, and the
highest point that still lies on something other than sky is the limit of that view. The second lowest view, or the lowest
tenth of many views, gives the limit of the tree, so a single bad mask does not decide. scripts/measure/vegetation.py calls clear()
and lower() on the woodland it places. Run alone, this script checks all trees and changes nothing.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path

import cv2
import numpy as np

from mcity import DRIVE, FITTED, ROOT, WORK
from mcity.plan import WOODLAND, vegetation
from mcity.camera import calibration

SLACK = 1.              # metres a top may stand above its limit
LOW = 2.5               # a tree that may not even reach this height goes
UP = np.arange(.5, 34, .5)


def ground(x, y):
    """Height of the 25 cm ground grid; beyond its border the edge height continues, as in the tree model."""
    grid = np.load(WORK/'foundations.npy', mmap_mode='r')
    return float(grid[int(np.clip((y+48)*4, 0, grid.shape[0]-1)), int(np.clip((x+75)*4, 0, grid.shape[1]-1))])


def clear(rows, before=9., low=1.8):
    """Take away what stands in the gate shed, against its walls or in the water tower, and keep the view of the shed's front free."""
    plan = json.loads((ROOT/'layout/placements/site.json').read_text())
    shed, tower = plan['gate_shed'], plan['water_tower']
    x, y, yaw = shed['front']
    c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    kept = []
    for row in rows:
        dx, dy = row[2]-x, row[3]-y
        ahead, aside, reach = dx*c+dy*s, abs(dy*c-dx*s), .35*row[5]
        if -shed['depth']-reach < ahead < reach and aside < shed['width']/2+reach:
            continue
        if np.hypot(row[2]-tower[0], row[3]-tower[1]) < 3.2+reach:      # 3.2 m: radius of its foot
            continue
        if 0 <= ahead < before and aside < shed['width']/2+low and row[4] > low:
            if row[4] > 3:
                continue
            row = [*row[:4], low, *row[5:]]
        kept.append(row)
    return kept


def look(at, wide, tall, views):
    """Per view and tree: the height up to which the photograph shows no open sky."""
    cv2.setNumThreads(1)
    found = []
    for view in views:
        path = DRIVE/f"sfm/backbone/images/cam{view['cam']}/{view['g']:05}.png"
        if not path.exists():
            continue
        path = path.resolve()
        mask = cv2.imread(str(path.parents[1]/'sky_masks'/path.name), 0)
        if mask is None:
            continue
        sky = cv2.erode((mask > 127).astype('u1'), np.ones((5, 5), 'u1')) > 0
        pose, (k, d) = np.array(view['pose']), calibration(view['cam'])
        away = at[:, :2]-pose[:2, 3]
        far = np.linalg.norm(away, axis=1)
        for i in np.flatnonzero((away @ pose[:2, 2]/far > .7) & (far < 60) & (far > 5)):
            across = np.linspace(-.3, .3, 5)[:, None]*wide[i]*pose[:3, 0]
            points = (at[i]+across)[:, None]+np.c_[UP*0, UP*0, UP]
            q = (points.reshape(-1, 3)-pose[:3, 3]) @ pose[:3, :3]
            if q[:, 2].min() < 1:
                continue
            u = cv2.projectPoints(q[:, None], np.zeros(3), np.zeros(3), k, d)[0][:, 0]
            inside = ((u >= 0) & (u < (sky.shape[1], sky.shape[0]))).all(1).reshape(5, -1)
            if not inside[:, np.abs(UP-tall[i]) <= max(.25, .05*tall[i])].all():      # the photograph must show where the top stands
                continue
            u, solid = u.reshape(5, -1, 2)[inside].astype(int), np.zeros(inside.shape, bool)
            solid[inside] = ~sky[u[:, 1], u[:, 0]]
            found.append((int(i), max(UP[s].max() if s.any() else 0. for s in solid)))
    return found


def limits(rows, jobs=10):
    """Highest top that the photographs allow for each row; NaN where no two views show it. About 15 seconds."""
    views = [v for v in json.loads((FITTED/'survey_views.json').read_text()) if (v['g']+2) % 10]
    at = np.array([[r[2], r[3], ground(r[2], r[3])] for r in rows])
    task = partial(look, at, np.array([r[5] for r in rows]), np.array([r[4] for r in rows]))
    seen, top = defaultdict(list), np.full(len(rows), np.nan)
    with ProcessPoolExecutor(jobs) as pool:
        for found in pool.map(task, [views[i::64] for i in range(64)]):
            for i, limit in found:
                seen[i].append(limit)
    for i, each in seen.items():
        if len(each) > 1:
            top[i] = sorted(each)[max(1, len(each)//10)]
    return top


def lower(rows, jobs=10):
    """Rows cut down to their limits. A lower tree is seen by other views, so this repeats until all stand below the sky."""
    for turn in range(6):
        top = limits(rows, jobs)
        high = [i for i, r in enumerate(rows) if r[4] > top[i]+SLACK]
        print(f'Sky check {turn+1}: {np.isfinite(top).sum()} of {len(rows)} trees measured, {len(high)} too tall', flush=True)
        if not high:
            return rows
        cut = set(high)
        rows = [r if i not in cut else [('far_thicket' if top[i] <= 6.5 and r[0] in ('far_oak', 'far_ash') else r[0]), r[1], r[2], r[3],
                                        round(float(top[i]), 1), round(float(r[5]*(top[i]/r[4])**.5), 1), r[6]]
                for i, r in enumerate(rows) if i not in cut or top[i] >= LOW]
    raise RuntimeError(f'{len(high)} trees are still too tall after {turn+1} rounds')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--woodland', type=Path, default=WOODLAND, help='another result of vegetation.py')
    parser.add_argument('--jobs', type=int, default=10)
    opts = parser.parse_args()
    plan = vegetation(opts.woodland)
    names = [f'{kind}_{i:03d}' for kind, rows in (('tree', plan['inside']), ('tree_line', plan['landmarks']+plan['outside'])) for i in range(1, len(rows)+1)]
    rows = plan['inside']+plan['landmarks']+plan['outside']
    top = limits(rows, opts.jobs)
    high = sorted(((r[4]-t, n, r, float(t)) for n, r, t in zip(names, rows, top) if r[4] > t+SLACK), reverse=True)
    print(f'{np.isfinite(top).sum()} of {len(rows)} trees measured, {len(high)} more than {SLACK:g} m too tall')
    for over, name, row, limit in high:
        print(f'  +{over:.1f} m  {name}  {row}  limit {limit:g} m')
    raise SystemExit(bool(high))


if __name__ == '__main__':
    main()
