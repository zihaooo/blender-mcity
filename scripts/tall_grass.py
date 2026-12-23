"""Scatter clumps of tall grass, reeds and weeds in the stands of layout/placements/tall_grass.json.

A stand is an outline, or a line along the foot of a fence, with its kinds and a height range. Only the
clumps are rewritten. They stay on grass: every clump keeps its distance from paving, curbs, walks and
gravel in work/site.npz. Within a stand's range the height follows the growth above our ground in the
overhead reference.
"""
import argparse
import json

import cv2
import numpy as np
import shapely as sh
from scipy import ndimage

from mcity import ROOT, WORK

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--margin', type=float, default=.12, help='metres kept free between the feet of a clump and paving')
args = parser.parse_args()

target = ROOT/'layout/placements/tall_grass.json'
plan = json.loads(target.read_text())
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


for number, stand in enumerate(plan['stands']):
    rng = np.random.default_rng(100+number)
    kinds, share = list(stand['kinds']), np.array(list(stand['kinds'].values()), float)
    lo, hi = stand['height']
    wide = stand['width']
    area = sh.Polygon(stand['outline']) if 'outline' in stand else sh.LineString(stand['line']).buffer(stand['reach'], cap_style='flat', single_sided=False)
    clumps = []
    main = None
    if stand.get('one_piece'):      # leave out mown strips that a walk cuts off
        spots = [at(piece, x, y, S) for x, y in scatter(area, .5, np.random.default_rng(0))]
        main = np.bincount([p for p in spots if p]).argmax()
    for size, gap in ((wide, wide*stand.get('gap', .62)), (wide*.55, wide*.55*stand.get('gap', .62))):
        for x, y in scatter(area, gap, rng):
            free = at(clear, x, y, S)-args.margin
            big = free > wide*.46 and 'line' not in stand
            if big != (size == wide) or free < size*.27:
                continue
            if main is not None and at(piece, x, y, S) != main:
                continue
            if rng.random() > stand.get('cover', 1.):
                continue
            height = np.clip(at(top, x, y, C)*at(wave, x, y, C), lo, hi)*rng.uniform(.82, 1.15)*(1 if big or 'line' in stand else .8)
            kind = str(rng.choice(kinds, p=share/share.sum()))
            clumps.append([kind, int(rng.integers(1, 4)), round(float(x), 2), round(float(y), 2), round(float(height), 2),
                           round(float(size*rng.uniform(.9, 1.15)), 2), int(rng.integers(360))])
    stand['clumps'] = clumps
    print(f"{stand['name']:24} {area.area:7.0f} m2 {len(clumps):5} clumps")

head = {k: v for k, v in plan.items() if k != 'stands'}
lines = []
for s in plan['stands']:
    body = ', '.join(f'{json.dumps(k)}: {json.dumps(v)}' for k, v in s.items() if k != 'clumps')
    rows = ',\n   '.join(json.dumps(r) for r in s['clumps'])
    lines.append('{%s, "clumps": [\n   %s]}' % (body, rows))
target.write_text('{'+',\n '.join(f'{json.dumps(k)}: {json.dumps(v)}' for k, v in head.items())+',\n "stands": [\n  '+',\n  '.join(lines)+']}\n')
print(sum(len(s['clumps']) for s in plan['stands']), 'clumps')
