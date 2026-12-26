"""How high plants stand at the foot of the screened fences, every half metre, from the July photos. Writes layout/fitted/fence_plants.json.

The screens are dark, so green in front of them is a plant. For every place along the line of a stand and every height from
0 to 1.8 m: the share of green pixels, median over the photos. The plant ends where less than 40 % are green.
Only stands with "screened": true in layout/placements/tall_grass.json. Through an open fence the lawn behind looks the same.
The places are stored too, so scripts/build/tall_grass.py finds the height again when a line moves a little.
"""
import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import map_coordinates

from mcity import BACKBONE, DRIVE, FITTED, ROOT, WORK
from mcity.camera import project

STEP, NEAR, FACING, GREEN = .5, 14., .6, .045     # metres along the fence, most metres to the camera, least sine of the angle of view, least excess of green
HEIGHTS, SIDE = np.arange(-.1, 1.81, .05), np.arange(-.2, .21, .1)

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('--plan', type=Path, default=ROOT/'layout/placements/tall_grass.json')
parser.add_argument('--views', type=Path, default=FITTED/'survey_views.json', help='views with poses, for the places of the cameras on the car')
parser.add_argument('--output', type=Path, default=ROOT/'layout/fitted/fence_plants.json')
args = parser.parse_args()
cv2.setNumThreads(1)

front = np.load(BACKBONE/'sfm_full.npz')['world_from_cam0']
frames = list(csv.DictReader((DRIVE/'index/frames.csv').open()))
rig = {}
for v in json.loads(args.views.read_text()):
    rig.setdefault(v['g'], {})[v['cam']] = np.array(v['pose'])
rig = next(r for r in rig.values() if len(r) == 5)
rig = {c: np.linalg.inv(rig[0])@p for c, p in rig.items()}
ground = np.load(WORK/'foundations.npy')


def measure(line):
    along = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
    s = np.arange(0, along[-1], STEP)
    p = np.column_stack([np.interp(s, along, line[:, k]) for k in (0, 1)])
    way = np.gradient(p, axis=0)
    way /= np.hypot(*way.T)[:, None]
    z = map_coordinates(ground, [(p[:, 1]+48)*4, (p[:, 0]+75)*4], order=1)
    jobs, last = [], None
    for g, pose in enumerate(front):                # one photo of each camera every 2 m, no held-out instants
        at = pose[:2, 3]
        if (g+2) % 10 and np.hypot(*(p-at).T).min() < NEAR and (last is None or np.hypot(*(at-last)) > 2.):
            jobs, last = jobs+[(g, c) for c in rig], at

    def read(job):
        g, c = job
        pose = front[g]@rig[c]
        d = p-pose[:2, 3]
        r = np.hypot(*d.T)
        k = np.flatnonzero((r < NEAR) & (np.abs(d[:, 0]*way[:, 1]-d[:, 1]*way[:, 0])/r > FACING))
        if not len(k):
            return []
        x = np.array([[*(p[i]+e*way[i]), z[i]+h] for i in k for h in HEIGHTS for e in SIDE])
        uv, depth = project(x, pose, c)
        fits = ((depth > 1) & (uv > 5).all(1) & (uv[:, 0] < 1914) & (uv[:, 1] < 1194)).reshape(len(k), -1).all(1)
        if not fits.any():
            return []
        base = DRIVE/'chunks'/frames[g]['chunk']/'processed/native/000'
        photo = cv2.GaussianBlur(cv2.imread(str(base/'images'/f"{int(frames[g]['t']):03d}_{c}.png")), (0, 0), 1.).astype('f4')
        uv = uv.reshape(len(k), len(HEIGHTS), len(SIDE), 2)[fits]
        there = [uv[..., 1], uv[..., 0]]
        b, m, q = (map_coordinates(photo[..., i], there, order=1) for i in range(3))
        full = ((2*m-b-q)/(b+m+q).clip(20) > GREEN).mean(2)
        full[(map_coordinates(cv2.imread(str(base/'ego_masks'/f'{c}.png'), 0), there, order=0) > 0).any(2)] = np.nan
        return list(zip(k[fits], full))
    seen = [[] for _ in s]
    with ThreadPoolExecutor(2) as pool:
        for rows in pool.map(read, jobs):
            for i, full in rows:
                seen[i].append(full)
    top = []
    for rows in seen:
        share = np.nanmedian(rows, 0)[HEIGHTS > .02] if len(rows) > 1 else None
        if share is None or np.isnan(share).any():
            top.append(None)
            continue
        gap = np.flatnonzero(share < .4)
        top.append(round(float(HEIGHTS[HEIGHTS > .02][gap[0]-1]) if len(gap) and gap[0] else 0. if len(gap) else 1.8, 2))
    return p, top


out = {}
for stand in json.loads(args.plan.read_text())['stands']:
    if stand.get('screened'):
        places, top = measure(np.array(stand['line'], float))
        out[stand['name']] = [[round(float(x), 2), round(float(y), 2), t] for (x, y), t in zip(places, top)]
        known = [t for t in top if t is not None]
        print(f"{stand['name']}: {len(known)} of {len(top)} places seen, plant height 10/50/90 % {np.percentile(known, [10, 50, 90]).round(2)} m")
about = 'Height of the plants at the foot of screened fences. Written by scripts/measure/fence_plants.py. Rows: x, y, height; null = not seen.'
args.output.write_text('{"about": '+json.dumps(about)+',\n '+',\n '.join(f'"{n}": [\n  '+',\n  '.join(json.dumps(r) for r in rows)+']' for n, rows in out.items())+'}\n')
