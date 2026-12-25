"""How much of the crushed stone is hidden by weeds, in cells of half a metre, from close July photos. Writes layout/fitted/stone_weeds.json.

Stone is bright and neutral. Leaves, dry grass and red stems all have less blue than the bright stone in the same photo.
The share is that of the slanted view from the car, median over the closest photos: a plant also hides the stone behind it.
scripts/build/tall_grass.py turns the share into a number of plants. The guardrail is left out. Cells that no close photo
shows get the mean of the nearest cells. Stands: those with "stone" in layout/placements/tall_grass.json.
"""
import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import shapely as sh
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree

from mcity import BACKBONE, DRIVE, ROOT, WORK
from mcity.camera import project

CELL, STEP, NEAR, LESS = .5, .03, 9.5, .14      # metres: cell, sample distance, most metres to the camera; least lack of blue

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('--plan', type=Path, default=ROOT/'layout/placements/tall_grass.json')
parser.add_argument('--site', type=Path, default=WORK/'site.npz')
parser.add_argument('--ground', type=Path, default=WORK/'foundations.npy')
parser.add_argument('--views', type=Path, default=WORK/'survey_views.json', help='views with poses, for the places of the cameras on the car')
parser.add_argument('--output', type=Path, default=ROOT/'layout/fitted/stone_weeds.json')
args = parser.parse_args()
cv2.setNumThreads(1)

front = np.load(BACKBONE/'sfm_full.npz')['world_from_cam0']
frames = list(csv.DictReader((DRIVE/'index/frames.csv').open()))
rig = {}
for v in json.loads(args.views.read_text()):
    rig.setdefault(v['g'], {})[v['cam']] = np.array(v['pose'])
rig = next(r for r in rig.values() if len(r) == 5)
rig = {c: np.linalg.inv(rig[0])@p for c, p in rig.items()}
ground = np.load(args.ground)
site = np.load(args.site, allow_pickle=True)
stone = site['xyz'][site['tri'][site['ids'] == list(site['names']).index('gravel')]][:, :, :2]

placed = json.loads((ROOT/'layout/placements/site.json').read_text())
rails = []
for number, run in enumerate(placed['guardrails'], 1):
    top = placed['guardrail_profiles'][str(number)]['top_z']
    s = np.arange(0, len(run)-1, .25)
    rails.append(np.c_[[np.interp(s, np.arange(len(run)), np.array(run)[:, k]) for k in (0, 1)]+[np.interp(s/(len(run)-1), np.linspace(0, 1, len(top)), top)]].T)


def beam(shape, pose, cam):
    mask = np.zeros(shape, np.uint8)
    for r in rails:
        (a, da), (b, db) = project(r+[0, 0, .03], pose, cam), project(r-[0, 0, .36], pose, cam)
        for j in range(len(r)-1):
            corners = np.array([a[j], a[j+1], b[j+1], b[j]])
            if min(da[j], da[j+1], db[j], db[j+1]) > .5 and np.abs(corners).max() < 6000:
                cv2.fillConvexPoly(mask, np.round(corners).astype('i4'), 1)
    return cv2.dilate(mask, np.ones((5, 5))) > 0


def measure(stand):
    area = sh.Polygon(stand['stone'])
    for x, y, r in stand.get('bare', []):
        area = area.difference(sh.Point(x, y).buffer(r))
    x0, y0, x1, y1 = (np.array(area.bounds)/CELL).round()*CELL
    mask = np.zeros((round((y1-y0)/STEP)+1, round((x1-x0)/STEP)+1), np.uint8)
    for t in stone:
        if (t.max(0) > (x0, y0)).all() and (t.min(0) < (x1, y1)).all():
            cv2.fillConvexPoly(mask, np.round((t-[x0, y0])/STEP*16-8).astype('i4'), 1, shift=4)
    j, i = np.nonzero(mask)
    p = np.c_[x0+(i+.5)*STEP, y0+(j+.5)*STEP]
    p = p[sh.contains_xy(area, *p.T)]
    p = np.c_[p, map_coordinates(ground, [(p[:, 1]+48)*4, (p[:, 0]+75)*4], order=1)]
    cell, where, size = np.unique(np.floor((p[:, :2]-[x0, y0])/CELL), axis=0, return_inverse=True, return_counts=True)
    where, middle = where.ravel(), (cell+.5)*CELL+[x0, y0]
    jobs, last = [], None
    for g, pose in enumerate(front):            # photos of all cameras every 1.2 m, no held-out instants
        at = pose[:2, 3]
        if (g+2) % 10 and np.hypot(*(middle-at).T).min() < NEAR and (last is None or np.hypot(*(at-last)) > 1.2):
            jobs, last = jobs+[(g, c) for c in rig], at

    def read(job):
        g, c = job
        pose = front[g]@rig[c]
        k = np.flatnonzero(np.hypot(*(p[:, :2]-pose[:2, 3]).T) < NEAR)
        uv, depth = project(p[k], pose, c)
        ok = (depth > 1) & (uv > 4).all(1) & (uv[:, 0] < 1915) & (uv[:, 1] < 1195)
        k, uv = k[ok], np.round(uv[ok]).astype(int)
        if len(k) < 2000:
            return None
        base = DRIVE/'chunks'/frames[g]['chunk']/'processed/native/000'
        photo = cv2.imread(str(base/'images'/f"{int(frames[g]['t']):03d}_{c}.png"))
        hidden = beam(photo.shape[:2], pose, c)
        if (base/'ego_masks'/f'{c}.png').exists():
            hidden |= cv2.dilate(cv2.imread(str(base/'ego_masks'/f'{c}.png'), 0), np.ones((9, 9))) > 0
        on = np.zeros(photo.shape[:2], bool)
        on[uv[:, 1], uv[:, 0]] = True
        on &= ~hidden
        photo = cv2.GaussianBlur(photo, (0, 0), .7).astype('f4')+2
        warm, light = np.log((photo[..., 1]+photo[..., 2])/2/photo[..., 0]), photo.sum(2)
        if on.sum() < 1500:
            return None
        bright = on & (light > np.percentile(light[on], 60)) & (light < 740)
        if bright.sum() < 50:
            return None
        plant = warm > np.percentile(warm[bright], 30)+LESS
        see = ~hidden[uv[:, 1], uv[:, 0]]
        k, uv = k[see], uv[see]
        n = np.bincount(where[k], minlength=len(cell))
        share = np.bincount(where[k], plant[uv[:, 1], uv[:, 0]], minlength=len(cell))/np.maximum(n, 1)
        far = np.hypot(*(middle-pose[:2, 3]).T)
        return np.where((n > .7*size) & (size > 40), share, np.nan), far
    with ThreadPoolExecutor(3) as pool:
        seen = [r for r in pool.map(read, jobs) if r]
    share, far = (np.array(x) for x in zip(*seen))
    closest = np.argsort(np.where(np.isfinite(share), far, 99), 0)[:8]
    share = np.take_along_axis(share, closest, 0)
    known = np.isfinite(share).sum(0) >= 2
    cover = np.full(len(cell), np.nan)
    cover[known] = np.nanmedian(share[:, known], 0)
    print(f"{stand['name']}: {known.sum()} of {len(cell)} cells seen, cover 10/50/90 % {np.percentile(cover[known], [10, 50, 90]).round(2)}")
    _, near = cKDTree(middle[known]).query(middle[~known], k=4)
    cover[~known] = cover[known][near].mean(1)
    return [[round(float(x), 2), round(float(y), 2), round(float(c), 2)] for (x, y), c in zip(middle, cover)]


out = {s['name']: measure(s) for s in json.loads(args.plan.read_text())['stands'] if 'stone' in s}
about = 'Share of the crushed stone that weeds hide, seen from the car. Written by scripts/measure/stone_weeds.py. Rows: middle of the cell x, y; share.'
args.output.write_text('{"about": '+json.dumps(about)+f', "cell": {CELL},\n "stands": {{\n  '+',\n  '.join(
    f'"{n}": [\n   '+',\n   '.join(json.dumps(r) for r in rows)+']' for n, rows in out.items())+'}}\n')
