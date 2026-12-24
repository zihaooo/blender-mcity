"""Bring the woodland of layout/fitted/woodland.json up to the skyline of the July photographs.

Run it after scripts/measure/vegetation.py and a build, on an assembly pass of that build:

  render.py FOLDER --sample VIEWS.json --assembly-pass --samples 1 --batch
  tree_skyline.py --asm FOLDER --sample VIEWS.json [--write]

Every 20th image column gives the elevation of the skyline in the photograph and in the scene. Distant trees that stand in
open sky are cut first; scripts/measure/tree_heights.py only looks 60 m far. Where the scene is too low over plants or a fence, trees
that stand there grow. What is still missing gets new trees: a gap seen from several places points to one spot, because only
there do the views ask for the same height. Within 35 m of the drive a new tree also needs a crown in the overhead reference.
No tree may rise above the height that nine tenths of the columns through it allow, and tree_heights.py checks the result.
Without --write nothing changes.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path

import cv2
import numpy as np
import shapely as sh
from scipy.spatial import cKDTree

from mcity.passes import labels
from mcity import WORK
from mcity.camera import calibration, view_camera, view_files
from mcity.plan import vegetation, write_woodland
from tree_heights import clear, ground, lower

OVER = ('tree', 'shrub', 'tall_grass', 'fence')     # what may form the scene's skyline in a column that is judged here
CELL = 2.5


def columns(folder, names, view):
    """Skyline of one view: elevation in the photograph and in the scene, azimuth, camera position, view number, assembly."""
    cv2.setNumThreads(1)
    path, _, mask = view_files(view)
    if mask is None or not Path(mask).exists():
        return []
    sky, seen = cv2.imread(str(mask), 0) > 127, labels(folder, view).astype(int)
    empty = np.array([not n for n in names])
    pose, (k, d), found = np.array(view['pose']), calibration(view['cam']), []
    for u in range(20, 1900, 20):
        photo, scene = sky[:, u-3:u+4].mean(1) > .5, empty[seen[:, u-3:u+4]].mean(1) > .5
        if not photo[:8].all() or not scene[:8].all():       # something tall reaches the top of the image
            continue
        i, j = int(np.argmin(photo)), int(np.argmin(scene))
        q = np.c_[cv2.undistortPoints(np.array([[[u, i]], [[u, j]]], float), k, d)[:, 0], [1, 1]] @ pose[:3, :3].T
        up = np.degrees(np.arctan2(q[:, 2], np.hypot(q[:, 0], q[:, 1])))
        below = seen[j:j+60, u-3:u+4].ravel()
        below = below[~empty[below]]
        name = str(names[np.bincount(below).argmax()]) if len(below) else ''
        if name.startswith(OVER):
            found.append((up[0], up[1], np.degrees(np.arctan2(q[0, 1], q[0, 0])), *pose[:3, 3], view['g']*10+view['cam'], name))
    return found


class Skyline:
    """The judged columns, and what a tree at some place would do to them."""

    def __init__(self, found):
        self.photo, self.scene, self.azimuth, *eye, self.view = np.array([f[:7] for f in found], float).T
        self.eye, self.name = np.stack(eye, 1), [f[7] for f in found]
        self.place = np.unique((self.eye[:, :2]//6).astype(int), axis=0, return_inverse=True)[1].ravel()

    def through(self, x, y, half, near=8., far=220.):
        """Columns that pass within half a width of this spot, and their distance."""
        away = np.array([x, y])-self.eye[:, :2]
        dist = np.hypot(*away.T)
        turn = np.abs((np.degrees(np.arctan2(away[:, 1], away[:, 0]))-self.azimuth+180) % 360-180)
        k = np.flatnonzero((turn < np.degrees(half/np.maximum(dist, 1))) & (dist > near) & (dist < far))
        return k, dist[k]

    def allowed(self, k, dist, floor):
        """Height above the ground at which a top there would touch the photograph's skyline."""
        return self.eye[k, 2]+np.tan(np.radians(self.photo[k]))*dist-floor

    def grow(self, x, y, floor, height, width):
        k, dist = self.through(x, y, .35*width)
        self.scene[k] = np.maximum(self.scene[k], np.degrees(np.arctan2(floor+.93*height-self.eye[k, 2], dist)))

    def report(self, title):
        off = self.scene-self.photo
        print(f'{title}: {len(off)} columns, mean error {np.abs(off).mean():.2f} deg, more than 1 deg too low {100*(off < -1).mean():.1f}%, too high {100*(off > 1).mean():.1f}%', flush=True)


def shorter(line, rows, first):
    """Cut trees that form a skyline which the photographs do not show. first: number of the first row in the scene."""
    count, kept, own = 0, [], {}
    for k, name in enumerate(line.name):
        own.setdefault(name, []).append(k)
    for number, r in enumerate(rows, first):
        k = np.array(own.get(f'tree_line_{number:03d}', []), int)
        dist = np.hypot(*(np.array(r[2:4])-line.eye[k, :2]).T)
        k, dist = k[dist > 8], dist[dist > 8]
        if len(set(line.view[k])) >= 4 and np.median(line.scene[k]-line.photo[k]) > 1:
            limit = float(np.percentile(line.allowed(k, dist, ground(r[2], r[3])), 40))
            if r[4] > limit+1:
                line.scene[k] = np.minimum(line.scene[k], line.photo[k])
                count += 1
                if limit < 2.5:
                    continue
                r = ['far_thicket' if limit <= 6.5 and r[0] in ('far_oak', 'far_ash') else r[0], *r[1:4], round(limit, 1), round(r[5]*(limit/r[4])**.5, 1), r[6]]
        kept.append(r)
    return kept, count


def taller(line, rows):
    """Let trees grow that stand under a gap."""
    most = {}
    for r in rows:
        most[r[0]] = max(most.get(r[0], 0), r[4])
    count = 0
    for i, r in enumerate(rows):
        floor = ground(r[2], r[3])
        k, dist = line.through(r[2], r[3], .3*r[5], far=150.)
        if len(set(line.view[k])) < 4 or np.median(line.photo[k]-line.scene[k]) < .7:
            continue
        height = round(float(min(np.percentile(line.allowed(k, dist, floor), 10)-.3, 1.4*r[4], most[r[0]])), 1)
        if height > r[4]+.5:
            rows[i] = [*r[:4], height, round(r[5]*(height/r[4])**.5, 1), r[6]]
            line.grow(r[2], r[3], floor, height, rows[i][5])
            count += 1
    return count


def added(line, plan, most=250, views=6, places=4):
    """New trees where the gaps seen from several places ask for the same height."""
    site, bare = sh.Polygon(plan['site_outline']), [sh.Polygon(b) for b in plan['bare']]
    grid = [(x, y) for y in np.arange(-72, 398, CELL) for x in np.arange(-72, 223, CELL)]
    grid = [g for g in grid if site.distance(sh.Point(g)) > 2.6 and not any(b.contains(sh.Point(g)) for b in bare)]
    data = np.load(WORK/'ref_objects.npz')
    red, green, blue = data['rgb'].astype('f').T
    crowns = np.unique(data['xyz'][(data['h'] > 2.2) & (green > red) & (green > 1.03*blue), :2].round(), axis=0)
    near = cKDTree(line.eye[:, :2]).query(grid)[0] < 35
    held = cKDTree(crowns).query(grid)[0] < 2.5
    grid = [g for g, n, c in zip(grid, near, held) if c or not n]
    rng, rows, floor = np.random.default_rng(11), [], np.array([ground(*g) for g in grid])
    stand = np.array([[r[2], r[3], r[4], r[5]] for r in plan['landmarks']+plan['outside']])

    def score(i):
        """Best agreeing height at this cell and how many views stand behind it."""
        k, dist = line.through(*grid[i], 1.6)
        gap = line.photo[k]-line.scene[k] > 1
        k, dist = k[gap], dist[gap]
        if len(k) < views:
            return 0, 0.
        want = line.allowed(k, dist, floor[i])
        best = (0, 0.)
        for h in np.unique(np.round(want*2)/2):
            fit = np.abs(want-h) <= .8
            if 3 <= h <= 26 and len(set(line.place[k[fit]])) >= places:
                best = max(best, (len(set(line.view[k[fit]])), float(h)))
        return best

    table = [score(i) for i in range(len(grid))]
    while len(rows) < most:
        i = max(range(len(grid)), key=lambda q: table[q][0])
        if table[i][0] < views:
            break
        now = score(i)                                      # earlier trees may have closed this gap
        if now != table[i]:
            table[i] = now
            continue
        (x, y), h = grid[i], now[1]
        w = float(np.interp(h, [1.5, 4, 8, 14, 22, 32], [1.9, 3.9, 6, 8.6, 11, 12.5]))
        k, dist = line.through(x, y, .3*w)
        h = min(h, float(np.percentile(line.allowed(k, dist, floor[i]), 10)))
        table[i] = (0, 0.)
        if h < 3 or site.distance(sh.Point(x, y)) < .5*w or (np.hypot(*(stand[:, :2]-(x, y)).T) < .3*(stand[:, 3]+w)).any():
            continue
        dark = rng.random() < .5
        kind = 'far_thicket' if h < 9.5 else 'far_oak' if dark else 'far_ash'
        row = [kind, int(rng.integers(1, 3)), round(float(x+rng.uniform(-.6, .6)), 1), round(float(y+rng.uniform(-.6, .6)), 1), round(h, 1), round(w, 1), int(rng.integers(0, 360))]
        if clear([row]) != [row]:
            continue
        rows.append(row)
        stand = np.r_[stand, [[row[2], row[3], h, w]]]
        line.grow(row[2], row[3], floor[i], h, w)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--asm', type=Path, required=True, help='folder of the assembly pass')
    parser.add_argument('--sample', type=Path, required=True, help='its July views')
    parser.add_argument('--jobs', type=int, default=10)
    parser.add_argument('--write', action='store_true', help='change layout/fitted/woodland.json')
    opts = parser.parse_args()
    names = json.loads((opts.asm/'assemblies.json').read_text())
    views = [v for v in json.loads(opts.sample.read_text()) if v.get('drive', 'fns') == 'fns' and (v['g']+2) % 10]
    with ProcessPoolExecutor(opts.jobs) as pool:
        line = Skyline([f for found in pool.map(partial(columns, opts.asm, names), views, chunksize=4) for f in found])
    line.report('Scene')
    plan = vegetation()
    # The strip of grass under the far trees is numbered after the last of them.
    shown, listed = sum(str(n).startswith('tree_line_') for n in names)-1, len(plan['landmarks'])+len(plan['outside'])
    if shown != listed:
        raise SystemExit(f'The assembly pass shows {shown} woodland trees and the file lists {listed}. Build the scene and render the pass again first.')
    plan['outside'], cut = shorter(line, plan['outside'], len(plan['landmarks'])+1)
    line.report(f'Estimate with {cut} lower trees')
    plan['outside'] = clear(plan['outside'])
    grown = taller(line, plan['outside'])
    line.report(f'Estimate with {grown} taller trees')
    new = added(line, plan)
    line.report(f'Estimate with {len(new)} new trees')
    print('new', dict(Counter(r[0] for r in new)))
    plan['outside'] = lower(plan['outside']+new, opts.jobs)
    if opts.write:
        write_woodland(plan['outside'])
        print(f"{len(plan['outside'])} woodland trees written", flush=True)


if __name__ == '__main__':
    main()
