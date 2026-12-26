"""How much of the gravel is hidden by grass and weeds, in cells of a quarter metre, from close July photos. Writes layout/fitted/gravel_plants.json.

Stone is neutral. Green and dry plants both have less blue. The neutral colour of a photo comes from the bright stones in it and
must lie close to that of the asphalt in it, because a strip that is fully overgrown shows no stone.
The share is that of the slanted view from the car, median over the closest photos: a plant also hides the stone behind it.
The guardrails and the car are left out, and cells beside drums and cones take the mean of their neighbours, like cells that no
close photo shows. scripts/build/lawn.py turns the share into tufts. Run it again when the outline of the gravel changes.
"""
import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree

from mcity import BACKBONE, DRIVE, FITTED, ROOT, WORK
from mcity.camera import project

X0, Y0, X1, Y1 = -45., -45., 200., 375.
CELL, STEP, NEAR, LESS = .25, .04, 9.5, .14     # metres: cell, sample distance, most metres to the camera; least lack of blue
ROAD = -.018, -.05, .02                         # stone against asphalt in photos of bare stone, and how far a photo may be off that
CLOSEST, FILL = 9, 4.                           # photos per cell; metres over which an unseen cell takes the mean of its neighbours
MOVABLE = 'drum_', 'cone_', 'divider_', 'delineator_', 'sand_barrel'
BINS = 80, .02, -.6                             # histogram of the lack of blue: number, width, start

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('--site', type=Path, default=WORK/'site.npz')
parser.add_argument('--ground', type=Path, default=WORK/'foundations.npy')
parser.add_argument('--views', type=Path, default=FITTED/'survey_views.json', help='views with poses, for the places of the cameras on the car')
parser.add_argument('--every', type=float, default=1.2, help='metres of the drive from one instant to the next')
parser.add_argument('--threads', type=int, default=4)
parser.add_argument('--output', type=Path, default=ROOT/'layout/fitted/gravel_plants.json')
args = parser.parse_args()
cv2.setNumThreads(1)

site = np.load(args.site, allow_pickle=True)
name = site['names'][site['ids']].astype(str)
corner = site['xyz'][site['tri']][:, :, :2]
ground = np.load(args.ground)
front = np.load(BACKBONE/'sfm_full.npz')['world_from_cam0']
frames = list(csv.DictReader((DRIVE/'index/frames.csv').open()))
rig = {}
for v in json.loads(args.views.read_text()):
    rig.setdefault(v['g'], {})[v['cam']] = np.array(v['pose'])
rig = next(r for r in rig.values() if len(r) == 5)
rig = {c: np.linalg.inv(rig[0])@p for c, p in rig.items()}


def raster(keep, shrink=0):
    mask = np.zeros((round((Y1-Y0)/STEP), round((X1-X0)/STEP)), 'u1')
    for t in corner[keep]:
        cv2.fillConvexPoly(mask, np.round((t-[X0, Y0])/STEP*16-8).astype('i4'), 1, shift=4)
    return cv2.erode(mask, np.ones((2*shrink+1,)*2)) if shrink else mask


def points(mask, step):
    j, i = np.nonzero(mask[::step, ::step])
    p = np.c_[X0+(i*step+.5)*STEP, Y0+(j*step+.5)*STEP]
    return np.c_[p, map_coordinates(ground, [(p[:, 1]+48)*4, (p[:, 0]+75)*4], order=1)]


def index(p):
    """Points sorted by blocks of 2 m."""
    k = np.floor((p[:, :2]-[X0, Y0])/2).astype(int)
    k = k[:, 1]*1000+k[:, 0]
    order = np.argsort(k, kind='stable')
    block, start = np.unique(k[order], return_index=True)
    return order, np.c_[(block % 1000+.5)*2+X0, (block//1000+.5)*2+Y0], np.r_[start, len(order)]


def around(blocks, at, reach):
    order, middle, start = blocks
    near = np.flatnonzero(np.hypot(*(middle-at).T) < reach+1.42)
    return np.concatenate([order[start[i]:start[i+1]] for i in near]) if len(near) else np.zeros(0, int)


asphalt = (np.char.startswith(name, 'segment') & ~np.isin(name, ['segment_concrete', 'segment_paver', 'segment_apron'])
           | np.char.startswith(name, 'intersection') | np.isin(name, ['highway', 'pad_northeast', 'pad_southeast']))
stone, road = points(raster(name == 'gravel'), 1), points(raster(asphalt, 4), 4)
cell, where, size = np.unique(np.floor((stone[:, :2]-[X0, Y0])/CELL).astype(int)@[1, 100000], return_inverse=True, return_counts=True)
cell = np.c_[cell % 100000, cell//100000]
middle = (cell+.5)*CELL+[X0, Y0]
stones, roads = index(stone), index(road)

placed = json.loads((ROOT/'layout/placements/site.json').read_text())
rails = []
for number, run in enumerate(placed['guardrails'], 1):
    top = placed['guardrail_profiles'][str(number)]['top_z']
    s = np.arange(0, len(run)-1, .25)
    rails.append(np.c_[[np.interp(s, np.arange(len(run)), np.array(run)[:, k]) for k in (0, 1)]+[np.interp(s/(len(run)-1), np.linspace(0, 1, len(top)), top)]].T)


def beam(shape, pose, cam):
    mask = np.zeros(shape, 'u1')
    for r in rails:
        if np.hypot(*(r[:, :2]-pose[:2, 3]).T).min() > 20:
            continue
        (a, da), (b, db) = project(r+[0, 0, .03], pose, cam), project(r-[0, 0, .36], pose, cam)
        for j in range(len(r)-1):
            corners = np.array([a[j], a[j+1], b[j+1], b[j]])
            if min(da[j], da[j+1], db[j], db[j+1]) > .5 and np.abs(corners).max() < 6000:
                cv2.fillConvexPoly(mask, np.round(corners).astype('i4'), 1)
    return cv2.dilate(mask, np.ones((5, 5))) > 0


def read(job):
    """The cells a photo shows, their distance and share, or None."""
    g, c = job
    pose = front[g]@rig[c]
    at = pose[:2, 3]

    def seen(p):
        uv, depth = project(p, pose, c)
        ok = (depth > 1) & (uv > 4).all(1) & (uv[:, 0] < 1915) & (uv[:, 1] < 1195)
        return ok, np.round(uv[ok]).astype(int)[:, ::-1].T
    k = around(stones, at, NEAR)
    if len(k) < 800:
        return None
    ok, px = seen(stone[k])
    k = k[ok]
    if len(k) < 800:
        return None
    base = DRIVE/'chunks'/frames[g]['chunk']/'processed/native/000'
    photo = cv2.imread(str(base/'images'/f"{int(frames[g]['t']):03d}_{c}.png"))
    hidden = beam(photo.shape[:2], pose, c)
    if (base/'ego_masks'/f'{c}.png').exists():
        hidden |= cv2.dilate(cv2.imread(str(base/'ego_masks'/f'{c}.png'), 0), np.ones((9, 9))) > 0
    photo = cv2.GaussianBlur(photo, (0, 0), .7).astype('f4')+2
    lack, light = np.log((photo[..., 1]+photo[..., 2])/2/photo[..., 0]), photo.sum(2)
    free = ~hidden[tuple(px)]
    k, px = k[free], px[:, free]
    if len(k) < 800:
        return None
    here, shine = lack[tuple(px)], light[tuple(px)]
    bright = (shine > np.percentile(shine, 60)) & (shine < 740)
    if bright.sum() < 50:
        return None
    neutral = np.percentile(here[bright], 30)
    r = around(roads, at, 9)
    if len(r) > 300:
        _, q = seen(road[r])
        q = q[:, ~hidden[tuple(q)]]
        if q.shape[1] > 300:
            shine = light[tuple(q)]
            usual = np.median(lack[tuple(q)][shine > np.percentile(shine, 40)])+ROAD[0]
            neutral = np.clip(neutral, usual+ROAD[1], usual+ROAD[2])
    ids, of = np.unique(where[k], return_inverse=True)
    n = np.bincount(of)
    known = n > .6*size[ids]
    return ids[known], np.hypot(*(middle[ids[known]]-at).T), (np.bincount(of, here > neutral+LESS)/n)[known]


jobs, last = [], None
for g, pose in enumerate(front):                # no held-out instants
    if (g+2) % 10 and (last is None or np.hypot(*(pose[:2, 3]-last)) > args.every) and len(around(stones, pose[:2, 3], NEAR)) > 800:
        jobs, last = jobs+[(g, c) for c in rig], pose[:2, 3]
with ThreadPoolExecutor(args.threads) as pool:
    ids, far, share = (np.concatenate(x) for x in zip(*(r for r in pool.map(read, jobs) if r)))
order = np.lexsort((far, ids))
cover = np.full(len(middle), np.nan)
for row in np.split(order, np.flatnonzero(np.diff(ids[order]))+1):
    if len(row) > 1:
        cover[ids[row[0]]] = np.median(share[row[:CLOSEST]])

objects = np.array([(float(r['x']), float(r['y'])) for r in csv.DictReader((ROOT/'layout/objects.csv').open()) if r['name'].startswith(MOVABLE) and not r['removed']])
cover[cKDTree(objects).query(middle)[0] < .5] = np.nan
known = np.isfinite(cover)
gap, near = cKDTree(middle[known]).query(middle[~known], k=6)
cover[~known] = np.where(gap[:, 0] < FILL, cover[known][near].mean(1), np.nan)
print(f'{len(cover)} cells, {known.sum()} measured, {np.isfinite(cover).sum()-known.sum()} from their neighbours; cover 10/50/90 % {np.percentile(cover[known], [10, 50, 90]).round(2)}')

grid = np.full(cell.max(0)[::-1]+1, -1)
grid[cell[:, 1], cell[:, 0]] = np.where(np.isfinite(cover), np.round(9*np.nan_to_num(cover)), -1)
rows = []
for j, line in enumerate(grid):
    i = np.flatnonzero(line >= 0)
    for run in np.split(i, np.flatnonzero(np.diff(i) > 4)+1) if len(i) else ():
        rows.append(json.dumps([X0+run[0]*CELL, Y0+j*CELL, ''.join('.' if d < 0 else str(d) for d in line[run[0]:run[-1]+1])]))
args.output.write_text('{"about": "Share of the gravel hidden by plants, in ninths (0 to 9), in cells of a quarter metre. Written by scripts/measure/gravel_plants.py. '
                       'Rows: x and y of the south-west corner of the first cell, then one digit per cell to the east; a dot has no gravel or no photo.",\n'
                       f' "cell": {CELL},\n "rows": [\n  '+',\n  '.join(rows)+'\n ]}\n')
