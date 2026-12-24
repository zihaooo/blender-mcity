"""Place the woodland outside the fence and write it to layout/fitted/woodland.json.

Presence comes from the crowns that stand above our ground in the overhead reference, height from the
lower of that and the limit that scripts/measure/canopy.py carves from the July sky masks. Only positions and
sizes are taken. The measured trees and shrubs lie in layout/placements/vegetation.json, which this script only reads.
The photographs have the last word: scripts/measure/tree_heights.py takes away what stands in the gate shed or
the water tower, or before the shed, and cuts every tree that would stand in open sky. Then see scripts/measure/tree_skyline.py. About half a minute.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import shapely as sh
from scipy import ndimage

from mcity import ROOT, WORK
from mcity.plan import WOODLAND, vegetation, write_woodland
from mcity.ground import X, Y, surface
from mcity.observe import index
from tree_heights import clear, lower

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--limit', default=str(WORK/'canopy_limit.npz'))
parser.add_argument('--near', type=float, default=26., help='distance to the drive within which the finer models are used')
parser.add_argument('--output', type=Path, default=WOODLAND)
args = parser.parse_args()

plan = vegetation()
rng = np.random.default_rng(7)
X0, Y0, X1, Y1, S = -72., -73., 224., 399., .5
gx, gy = np.arange(X0, X1, S)+S/2, np.arange(Y0, Y1, S)+S/2
A, B = np.meshgrid(gx, gy)
shape = A.shape

data = np.load(WORK/'ref_objects.npz')
r, g, b = data['rgb'].astype('f').T
h, xy = data['h'], data['xyz'][:, :2]
i = ((xy-[X0, Y0])/S).astype(int)
ok = (h > 1.2) & (h < 34) & (g > r) & (g > b*1.03) & (i >= 0).all(1) & (i < [shape[1], shape[0]]).all(1)
cell, h = i[ok, 1]*shape[1]+i[ok, 0], h[ok]
order = np.lexsort((h, cell))
u, first, count = np.unique(cell[order], return_index=True, return_counts=True)
crown = np.zeros(A.size)
crown[u] = h[order][first+(.9*(count-1)).astype(int)]
crown = crown.reshape(shape)

limit = np.load(args.limit)
at = [(B-limit['y0'])/limit['cell'], (A-limit['x0'])/limit['cell']]
top = ndimage.map_coordinates(limit['top'], at, order=1, mode='nearest')

# Outside means beyond the fences, or beyond this line where the site has none.
fences = json.loads((ROOT/'layout/placements/fences.json').read_text())
line = plan['site_outline']
site = sh.Polygon(line)
outside = ~sh.contains_xy(site, A, B)
for bare in plan['bare']:                                    # open ground that the photos show without trees
    outside &= ~sh.contains_xy(sh.Polygon(bare), A, B)
by_fence = sh.dwithin(site.exterior, sh.points(A, B), 1.6)
track = sh.MultiPoint(np.array([p[:2, 3] for p in index()[1]]))
reach = sh.distance(track, sh.points(A, B))

# Smooth height of the canopy where the reference holds enough of it.
present = ndimage.uniform_filter((crown > 0).astype(float), 5)
crown[crown < 2.2] = 0                                       # weeds and the fence cloth
tall = ndimage.percentile_filter(crown, 88, 7)
# The reference blurs the crown tops low, the sky masks bound them from above: use the bound within a third of the reference.
height = np.where(outside & (present > .22), np.minimum(np.where(tall > 5, 1.35*tall, tall), top+.4), 0)
height[by_fence & (height < 4)] = 0
# Beyond the reach of the reference, one row of crowns along each belt carries the outline against the sky.
for belt in plan['belts']:
    path = sh.LineString(belt)
    near_belt = sh.dwithin(path, sh.points(A, B), 2.5)
    use = near_belt & outside & (ndimage.maximum_filter(height, 13) == 0) & (top > 4)
    wave = 1+.14*np.sin(A/9+B/7)+.1*np.sin(A/4.1-B/5.3)
    height[use] = (top*.86*wave)[use]


def in_view(height, step=1., margin=.4):
    """Cells whose crown top rises above everything nearer to at least one point of the drive."""
    floor = surface()(np.stack([A.clip(X[0]+2, X[-1]-2), B.clip(Y[0]+2, Y[-1]-2)], -1))
    seen = np.zeros(shape, int)
    phi = np.radians(np.arange(0, 360, .4))
    points = np.array([p[:3, 3] for p in index()[1]])
    for o in points[::60]:
        best = np.full(len(phi), -1.)
        for d in np.arange(4, 320, step):
            i, j = ((o[0]+d*np.cos(phi)-X0)/S).astype(int), ((o[1]+d*np.sin(phi)-Y0)/S).astype(int)
            ok = (i >= 0) & (j >= 0) & (i < shape[1]) & (j < shape[0])
            i, j = i.clip(0, shape[1]-1), j.clip(0, shape[0]-1)
            use = ok & (height[j, i] > 0)
            angle = np.where(use, (floor[j, i]+height[j, i]-o[2])/d, -1.)
            np.add.at(seen, (j[use & (angle > best)], i[use & (angle > best)]), 1)
            best = np.maximum(best, angle-margin/d)
    return ndimage.maximum_filter(seen, 5) >= 8


def width(h):
    return float(np.interp(h, [1.5, 4, 8, 14, 22, 32], [1.9, 3.9, 6, 8.6, 11, 12.5]))


def kind(x, y, h, near):
    """Mix of kinds by height and by side of the site, as the photos show it."""
    p = rng.random()
    if h < 4.6:
        return 'olive' if near and p < .2 else 'scrub'
    if h < 9.5:
        return ('olive' if p < .2 and h < 6.5 else 'thicket' if p < .8 or y > 200 else 'locust') if near else 'far_thicket'
    dark = p < (.7 if x < 70 and y > 236 else .45)
    return ('oak' if dark else 'ash') if near else ('far_oak' if dark else 'far_ash')


rows = []


BUSHES = ('scrub', 'thicket', 'olive', 'locust', 'olive_tall')         # foliage down to the ground


def add(k, x, y, z, w):
    """Note a tree, moved away from the fence until its lower branches clear the cloth."""
    here = sh.Point(x, y)
    foot = sh.shortest_line(site.exterior, here)
    room, clear = foot.length, (.66 if k in BUSHES else .5)*w
    if 0 < room < clear:
        (a, b), (c, d) = foot.coords
        x, y = a+(c-a)/room*clear, b+(d-b)/room*clear
    if k in ('thicket', 'olive') and sh.distance(track, sh.Point(x, y)) < 11:
        k += '_near'
    rows.append([k, int(rng.integers(1, 3)), round(float(x), 1), round(float(y), 1), round(float(z), 1), round(w, 1), int(rng.integers(0, 360))])


taken = np.zeros(shape, bool)
for x, y, w in [(v[2], v[3], v[5]) for v in plan['landmarks']]:
    taken |= np.hypot(A-x, B-y) < .72*w
height = np.where(in_view(height), height, 0)
score = np.where(taken, 0, height+rng.uniform(0, .6, shape))
while score.max() > 2.6:
    j, i = np.unravel_index(np.argmax(score), shape)
    x, y, z = gx[i], gy[j], height[j, i]
    w = width(z)*rng.uniform(.9, 1.12)
    near = reach[j, i] < args.near
    k = kind(x, y, z, near)
    add(k, x, y, z, w)
    gap = (.72 if z < 9.5 else .62)*w                        # tall crowns are open and overlap
    box = np.s_[max(0, j-20):j+21, max(0, i-20):i+21]
    score[box][np.hypot(A[box]-x, B[box]-y) < gap] = 0
# Undergrowth between the fence and the tall trees, whose trunks would otherwise stand on bare ground: two staggered rows.
bare = [sh.Polygon(v) for v in plan['bare']]
for deep, step in ((3., 2.8), (6.8, 3.4), (11., 4.)):
    for s in np.arange(0, site.exterior.length, step):
        p, q = site.exterior.interpolate(s), site.exterior.interpolate(s+.5)
        for n in ((q.y-p.y, p.x-q.x), (p.y-q.y, q.x-p.x)):
            x, y = p.x+n[0]*2*deep, p.y+n[1]*2*deep
            i, j = int((x-X0)/S), int((y-Y0)/S)
            if site.contains(sh.Point(x, y)) or not (5 < i < shape[1]-5 and 5 < j < shape[0]-5):
                continue
            low = [v for v in rows+plan['landmarks'] if np.hypot(v[2]-x, v[3]-y) < (2.4 if v[4] < 9 else 1.2)]
            if height[max(0, j-9):j+10, max(0, i-9):i+10].max() > 6.5 and not low and not any(sh.contains_xy(v, x, y) for v in bare):
                add('olive' if rng.random() < .3 else 'thicket', x, y, rng.uniform(4.2, 5.6)+.12*deep, rng.uniform(4, 5))
# A low row under each far belt closes the view to the horizon below the crowns.
for belt in plan['belts']:
    path = sh.LineString(belt)
    for s in np.arange(0, path.length, 3.8):
        p = path.interpolate(s)
        i, j = int((p.x-X0)/S), int((p.y-Y0)/S)
        z = min(rng.uniform(3.4, 5.6), .85*top[min(j, shape[0]-1), min(i, shape[1]-1)])
        if z > 2 and not any(sh.contains_xy(v, p.x, p.y) for v in bare):
            add('far_thicket', p.x+rng.normal(), p.y+rng.normal(), z, rng.uniform(4.6, 6))
rows = lower(clear(rows))
write_woodland(rows, args.output)
names, n = np.unique([v[0] for v in rows], return_counts=True)
print(len(rows), 'woodland trees', dict(zip(names.tolist(), n.tolist())))
