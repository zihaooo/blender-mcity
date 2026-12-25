"""Scatter clumps of tall grass, reeds and weeds in the stands of layout/placements/tall_grass.json. Writes layout/fitted/grass_clumps.json.

A stand is an outline, or a line along the foot of a fence, with its kinds and a height range. Only the
clumps are written, never the stands. Run it after every change of paving,
curbs, walks or terrain.
  Place    The feet of a clump stay off paving, curbs, walks and gravel of work/site.npz. Small fringes close
           the strip beside them.
  Height   In stands marked "measured" it follows the July SfM points on the grass, elsewhere the growth above
           our ground in the overhead reference, always within the stand's range.
  Kinds    Flowers and dry grass stand where the July photos show pink or tan (work/lawn_colour.npz, from
           scripts/measure/lawn_colour.py). "rim": metres of dry grass inside the paving.
  Stone    Stands with "stone" instead of "outline" are weeds in crushed stone. Their number follows the share of
           stone that they hide in the July photos (layout/fitted/stone_weeds.json, from scripts/measure/stone_weeds.py).
  Corrections read in the photos: "low" are places with a largest height, "single" are plants added as they are,
           "between" are plants per square metre that stand among the others, "fringe" is the height range beside paving.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import shapely as sh
from scipy import ndimage
from scipy.spatial import cKDTree

from mcity import BACKBONE, ROOT, WORK
from mcity.plan import CLUMPS, write_clumps

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--margin', type=float, default=.12, help='metres kept free between the feet of a clump and paving')
parser.add_argument('--plan', type=Path, default=ROOT/'layout/placements/tall_grass.json')
parser.add_argument('--colour', type=Path, default=WORK/'lawn_colour.npz')
parser.add_argument('--weeds', type=Path, default=ROOT/'layout/fitted/stone_weeds.json', help='cover of the stone from scripts/measure/stone_weeds.py')
parser.add_argument('--output', type=Path, default=CLUMPS)
args = parser.parse_args()

plan = json.loads(args.plan.read_text())
X0, Y0, X1, Y1, S = -45., -45., 200., 375., .1
W, H = round((X1-X0)/S), round((Y1-Y0)/S)

site = np.load(WORK/'site.npz', allow_pickle=True)
grass = [i for i, n in enumerate(site['names']) if str(n) == 'grass']
paved = np.zeros((H, W), np.uint8)
corner = site['xyz'][site['tri']][:, :, :2]
for t in corner[~np.isin(site['ids'], grass)]:
    cv2.fillConvexPoly(paved, np.round((t-[X0, Y0])/S*16-8).astype('i4'), 1, shift=4)
clear = ndimage.distance_transform_edt(paved == 0)*S
piece = ndimage.label(paved == 0)[0]
F = .025                         # a finer grid for the feet beside paving
sharp = np.zeros((round((Y1-Y0)/F), round((X1-X0)/F)), np.uint8)
for t in corner[~np.isin(site['ids'], grass)]:
    cv2.fillConvexPoly(sharp, np.round((t-[X0, Y0])/F*16-8).astype('i4'), 1, shift=4)
sharp = cv2.distanceTransform((sharp == 0).astype('u1'), cv2.DIST_L2, 5)*F

ref = np.load(WORK/'ref_objects.npz')
wave = ndimage.zoom(np.random.default_rng(5).normal(size=(90, 70)), 8, order=3)      # uneven growth, about 4 m from crest to crest
wave = np.clip(1+.2*wave/wave.std(), .65, 1.4)
low = (ref['h'] > .1) & (ref['h'] < 2.8)
C = .5
cell = ((ref['xyz'][low, :2]-[X0, Y0])/C).astype(int)
inside = (cell >= 0).all(1) & (cell < [int((X1-X0)/C), int((Y1-Y0)/C)]).all(1)
top = np.zeros((int((Y1-Y0)/C), int((X1-X0)/C)))
np.maximum.at(top, (cell[inside, 1], cell[inside, 0]), ref['h'][low][inside])
top = ndimage.median_filter(top, 3)


# How pink the photographed grass is, over 1.5 m: where the meadow flowers stand. Unknown where no photo shows it in sun.
photo = np.load(args.colour)['rgb']


def tone(value, reach):
    known = np.isfinite(value)
    weight = ndimage.gaussian_filter(known.astype('f4'), reach)
    return np.where(weight > .1, ndimage.gaussian_filter(np.where(known, value, 0).astype('f4'), reach)/np.maximum(weight, .1), np.nan)


pink = tone(np.log(photo[..., 0]*photo[..., 2]/photo[..., 1]**2), 15)
tan = tone(np.log(photo[..., 0]/photo[..., 1]), 7)       # dry grass is as red as it is green
drift = ndimage.zoom(np.random.default_rng(8).normal(size=(62, 37)), (H/62/5, W/37/5), order=3)   # patches about 7 m wide where unseen
drift /= drift.std()
DRY = {'dry': 1.2, 'gold': .2, 'flowers': -.2, 'weeds': -.2}
FLOWERY = {'dry': -.4, 'flowers': 1., 'meadow': .15, 'gold': -.2, 'tall': -.9, 'weeds': -.7, 'clump': -.9}


def growth():
    """Local top of the unmown grass from the July SfM points: 90th percentile of their height within 1.5 m."""
    p = np.load(BACKBONE/'sfm_backbone.npz')['xyz']
    dtm = np.load(WORK/'foundations.npy')
    p = p[(p[:, 0] > X0) & (p[:, 0] < X1) & (p[:, 1] > Y0) & (p[:, 1] < Y1)]
    h = p[:, 2]-ndimage.map_coordinates(dtm, [(p[:, 1]+48)*4, (p[:, 0]+75)*4], order=1)
    k = (h > .05) & (h < 1.6)
    return cKDTree(p[k, :2]), h[k]


tree, rise = growth()
rough = ndimage.zoom(np.random.default_rng(15).normal(size=(210, 123)), 4, order=3)      # tufts and gaps, 2 m from crest to crest
rough = np.clip(1+.3*rough/rough.std(), .5, 1.7)


def top_at(x, y, measured):
    near = tree.query_ball_point((x, y), 1.5) if measured else []
    return np.percentile(rise[near], 90) if len(near) >= 8 else at(top, x, y, C)*(1.5 if measured else 1)


def at(grid, x, y, step):
    return grid[int(np.clip((y-Y0)/step, 0, grid.shape[0]-1)), int(np.clip((x-X0)/step, 0, grid.shape[1]-1))]


def scatter(area, gap, rng):
    """Poisson-disc points in an area, over a jittered hexagonal grid."""
    x0, y0, x1, y1 = area.bounds
    points = []
    for j, y in enumerate(np.arange(y0, y1+gap, gap*.87)):
        for x in np.arange(x0+(j % 2)*gap/2, x1+gap, gap):
            p = np.array([x, y])+rng.uniform(-.24, .24, 2)*gap
            if sh.contains_xy(area, *p):
                points.append(p)
    return points


# Weeds in stone: usual width and height, and the square metres of stone that one of them hides from a car 6 m away,
# so that photo and render show the same share.
IN_STONE = {'sprouts': (.9, .18, .064), 'mat': (.5, .08, .095), 'fringe': (.2, .12, .055), 'fringe_dry': (.2, .12, .055)}


def in_stone(stand, rng):
    """Weeds between crushed stone, as many as hide the measured share of it. Plants at random places hide each other too."""
    rows = json.loads(args.weeds.read_text())
    half, clumps = rows['cell']/2, []
    for x0, y0, cover in rows['stands'][stand['name']]:
        for kind, share in stand['kinds'].items():
            wide, high, hides = IN_STONE[kind]
            if kind == 'mat':
                share *= cover/.3               # dense places are mats
            for _ in range(rng.poisson(-np.log(1-min(cover, .92))*4*half**2*share/hides)):
                for _ in range(8):              # a place near the cell, in the stone and off metal covers
                    x, y = rng.uniform(-half, half, 2)+rng.normal(0, half, 2)+(x0, y0)
                    room = at(beside, x, y, F)
                    if room > .08 and all(np.hypot(x-u, y-v) > r for u, v, r in stand.get('bare', [])):
                        break
                else:
                    continue
                size = min(wide*rng.uniform(.75, 1.2), max(2.2*room, .5*wide))
                clumps.append([kind, int(rng.integers(1, 4)), round(float(x), 2), round(float(y), 2), round(float(high*rng.uniform(.65, 1.35)), 2),
                               round(float(size), 2), int(rng.integers(360))])
    return clumps


beside = np.zeros_like(sharp, np.uint8)
for t in corner[np.isin(site['ids'], [i for i, n in enumerate(site['names']) if str(n) == 'gravel'])]:
    cv2.fillConvexPoly(beside, np.round((t-[X0, Y0])/F*16-8).astype('i4'), 1, shift=4)
beside = cv2.distanceTransform(beside, cv2.DIST_L2, 5)*F

placed = {}
for number, stand in enumerate(plan['stands']):
    rng = np.random.default_rng(100+number)
    if 'stone' in stand:
        placed[stand['name']] = in_stone(stand, rng)
        print(f"{stand['name']:24} {len(placed[stand['name']]):18} clumps in stone")
        continue
    kinds, share = list(stand['kinds']), np.array(list(stand['kinds'].values()), float)
    lo, hi = stand['height']
    measured, rim = stand.get('measured', False), stand.get('rim')
    wide = stand['width']
    area = sh.Polygon(stand['outline']) if 'outline' in stand else sh.LineString(stand['line']).buffer(stand['reach'], cap_style='flat', single_sided=False)
    clumps = []
    seen = np.array([v for v in (at(pink, x, y, S) for x, y in scatter(area, 1., np.random.default_rng(1))) if np.isfinite(v)])
    middle, spread = (np.median(seen), max(seen.std(), .02)) if len(seen) > 30 else (0., 1.)
    sere = np.array([v for v in (at(tan, x, y, S) for x, y in scatter(area, 1., np.random.default_rng(1))) if np.isfinite(v)])
    usual, range_ = (np.median(sere), max(sere.std(), .02)) if len(sere) > 30 else (0., 1.)
    main = None
    if stand.get('one_piece'):      # leave out mown strips that a walk cuts off
        spots = [at(piece, x, y, S) for x, y in scatter(area, .5, np.random.default_rng(0))]
        main = np.bincount([p for p in spots if p]).argmax()
    # Feet stay off paving: a clump keeps its own radius, at its largest size, from it.
    for size, gap in ((wide, wide*stand.get('gap', .62)), (wide*.55, wide*.55*stand.get('gap', .62)), (.5, .3), (.28, .2)):
        for x, y in scatter(area, gap, rng):
            free = at(clear, x, y, S)-args.margin
            big = free > wide*.46 and 'line' not in stand
            edge = at(sharp, x, y, F)
            if size <= .5:          # low fringe that closes the strip beside paving
                if 'line' in stand or not size*.6+.02 < edge < {.5: wide*.55*.6+.1, .28: .36}[size]:
                    continue
            elif big != (size == wide) or edge < size*.6+.02:
                continue
            if main is not None and at(piece, x, y, S) != main:
                continue
            if rng.random() > stand.get('cover', 1.):
                continue
            height = np.clip(top_at(x, y, measured)*at(wave, x, y, C)*(at(rough, x, y, C) if measured else 1), lo, hi)*rng.uniform(.82, 1.15)*(1 if big or 'line' in stand else .8)
            here = at(pink, x, y, S)
            lean = (here-middle)/spread if np.isfinite(here) and len(seen) > 30 else at(drift, x, y, 5*S)
            odds = share*np.exp(1.3*np.clip(lean, -2, 2)*np.array([FLOWERY.get(k, 0.) for k in kinds]))
            here = at(tan, x, y, S)
            dry = np.clip((here-usual)/range_, -2, 2) if np.isfinite(here) and len(sere) > 30 else 0.
            if rim:
                dry = min(dry+3*np.clip(1-edge/rim, 0, 1), 2.5)
            odds *= np.exp(1.3*dry*np.array([DRY.get(k, 0.) for k in kinds]))
            kind = str(rng.choice(kinds, p=odds/odds.sum()))
            if size <= .5:
                kind = 'fringe_dry' if 'dry' in kinds and rng.random() < 1/(1+np.exp(.4-1.3*dry)) else 'fringe'
                height = rng.uniform(*stand['fringe']) if 'fringe' in stand else np.clip(height*.75, .15, .5)*(1 if size == .5 else .7)
            for spot in stand.get('low', []):       # lower plants, read in the photos
                if np.hypot(x-spot['at'][0], y-spot['at'][1]) < spot['radius']:
                    height = min(height, spot['height'])
            clumps.append([kind, int(rng.integers(1, 4)), round(float(x), 2), round(float(y), 2), round(float(height), 2),
                           round(float(size*rng.uniform(.9, 1.15)), 2), int(rng.integers(360))])
    for kind, number in stand.get('between', {}).items():
        for x, y in scatter(area, (.6/number)**.5, rng):
            if rng.random() < .6 and at(sharp, x, y, F) > .3:         # 60 % of a grid with 1.7 times the plants looks less even
                clumps.append([kind, int(rng.integers(1, 4)), round(float(x), 2), round(float(y), 2), round(float(rng.uniform(.3, .55)), 2), .3, int(rng.integers(360))])
    clumps += stand.get('single', [])               # single plants read in the photos, as rows of the output
    placed[stand['name']] = clumps
    print(f"{stand['name']:24} {area.area:7.0f} m2 {len(clumps):5} clumps")

write_clumps(placed, args.output)
print(sum(map(len, placed.values())), 'clumps')
