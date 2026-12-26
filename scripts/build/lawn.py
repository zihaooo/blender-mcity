"""Positions of the short blades on the mown lawns, and the map that drives the lawn's colour. Writes work/lawn.npz.

.venv/bin/python scripts/build/lawn.py

Settings: layout/placements/lawn.json. Inputs: the ground mesh (work/site.npz), the tall stands and the fence in
layout/placements/, and the lawn colour in the July photos (layout/fitted/lawn_colour.npz, from scripts/measure/lawn_colour.py).
Run it after every change of paving, curbs, walks, terrain or tall stands.

points  x, y, share of the full blade height, for each size of tile: big 50 cm, mid 25 cm, tuft 12 cm, straw 15 cm
stone   x, y, width and height as shares of the full tuft: blades in the gravel, most of them where the lawn grows over its edge.
        stone_dry: the dry ones, stone_leaf: low weeds with small leaves. Together they hide the measured share of the stone
        (layout/fitted/gravel_plants.json, from scripts/measure/gravel_plants.py)
map     0.25 m cells: direction of the mowing lines/180, their strength, dryness (0.5 = average)
ground  fingerprint of the ground mesh; the build stops when the ground is another one
"""
import argparse
import json
from pathlib import Path
import sys

import cv2
import numpy as np
import shapely as sh
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

from mcity import FITTED, ROOT, WORK

from components.vegetation.tall_grass.basis import ground_key

X0, Y0, X1, Y1 = -45., -45., 200., 375.       # the map; the blades start further west
BOX = -62., -45., 200., 375.
CELL, PAD = .025, 2.                          # raster of the paving
OPEN_RIM = 12.                                # metres over which the blades end at the limits of the open side
SOIL = 'grass', 'island'                      # ground that carries a lawn; islands are the raised medians
PHOTO = .1                                    # cells of the photographed colour


def fence_ring(runs):
    """The site outline: the fence runs of fences.json, joined end to end."""
    left = {k: np.array(v['posts'])[:, :2] for k, v in runs.items() if isinstance(v, dict)}
    ring = list(left.pop('west'))
    while left:
        ends = [(np.linalg.norm((r[-1] if flip else r[0])-ring[-1]), k, flip) for k, r in left.items() for flip in (0, 1)]
        _, k, flip = min(ends, key=lambda e: e[0])
        run = left.pop(k)
        ring += list(run[::-1] if flip else run)
    ring = sh.Polygon(ring)
    if not ring.is_valid:
        raise ValueError('The fence runs do not join to a simple outline')
    return ring


def raster(shape, corners, value=1, to=None):
    for c in corners:
        cv2.fillConvexPoly(shape, to(c), value, shift=4)
    return shape


def grid(size, box):
    x, y = np.meshgrid(np.arange(box[0]+size/2, box[2], size), np.arange(box[1]+size/2, box[3], size))
    return x.ravel(), y.ravel()


def in_gravel(plants, stands, bare, border, tan, usual, how):
    """Tufts in the gravel. They stand in groups, and because they are upright they hide more stone than they cover (how['hides']).
    plants: gravel_plants.json. bare: function of x, y, true where a tuft may stand. border: function of x, y, metres to the lawn."""
    size, step = plants['cell'], how['spacing']
    w, h = round((X1-X0)/size), round((Y1-Y0)/size)
    cover = np.full((h, w), np.nan, 'f4')
    for x, y, digits in plants['rows']:
        i, j = round((x-X0)/size), round((y-Y0)/size)
        cover[j, i:i+len(digits)] = [np.nan if d == '.' else int(d)/9 for d in digits]
    known = np.isfinite(cover).astype('f4')                     # up to the edge of the gravel: the mean of the cells beside it
    around = cv2.blur(np.nan_to_num(cover), (3, 3))/np.maximum(cv2.blur(known, (3, 3)), 1e-6)
    cover = np.where(known > 0, cover, np.where(cv2.blur(known, (3, 3)) > .01, around, 0)).astype('f4')
    for strip in how.get('strips', []):
        line = np.round((np.array(strip['line'])-[X0, Y0])/size*16-8).astype('i4')
        one = cv2.polylines(np.zeros((h, w), 'u1'), [line], False, 1, round(strip['width']/size), shift=4).astype('f4')
        cover = np.maximum(cover, strip['share']*cv2.GaussianBlur(one, (0, 0), .3/size))
    x, y = grid(step, (X0, Y0, X1, Y1))
    rng = np.random.default_rng(31)
    x, y = x+rng.uniform(-.45, .45, len(x))*step, y+rng.uniform(-.45, .45, len(y))*step
    here = map_coordinates(cover, [(y-Y0)/size-.5, (x-X0)/size-.5], order=1, mode='nearest')
    wide, most = how['fringe']                                  # the lawn frays out over the stone
    fringe = most*np.clip(1-border(x, y)/wide, 0, 1)
    here = np.maximum(here, fringe)
    k = here > .02
    x, y, here, fringe = x[k], y[k], here[k], fringe[k]
    k = bare(x, y)
    for s in stands:                                            # these have their own weeds
        if 'stone' in s:
            k &= ~sh.contains_xy(sh.Polygon(s['stone']), x, y)
    x, y, here, fringe = x[k], y[k], here[k], fringe[k]
    noise = rng.normal(size=(round((Y1-Y0)/.05), round((X1-X0)/.05))).astype('f4')
    groups = sum(share*(g/g.std()) for share, g in ((.7, gaussian_filter(noise, how['group']/.05)), (.3, gaussian_filter(noise[::-1], 5*how['group']/.05))))
    groups = groups[((y-Y0)/.05).astype(int).clip(0, noise.shape[0]-1), ((x-X0)/.05).astype(int).clip(0, noise.shape[1]-1)]+how['scatter']*rng.normal(size=len(x))
    level = groups.argsort().argsort()/len(groups)
    k = level < here**how['hides']
    x, y, level, here, fringe = x[k], y[k], level[k], here[k], fringe[k]
    full = 1-level/np.maximum(here**how['hides'], 1e-6)         # 0 at the rim of a group, 1 in its middle
    full *= np.clip(.35+here, 0, 1)                             # single sprigs in bare stone are small
    (few, all_), (start, end) = how['blades'], how['overgrown']     # blades where the lawn closes over the stone, low weeds elsewhere
    odds = np.maximum(few+(all_-few)*np.clip((here-start)/(end-start), 0, 1), fringe)
    dry = tan[((y-Y0)/PHOTO).astype(int).clip(0, tan.shape[0]-1), ((x-X0)/PHOTO).astype(int).clip(0, tan.shape[1]-1)]
    share = how['dry_share'][0]+(how['dry_share'][1]-how['dry_share'][0])*np.clip((dry-usual)/.2, 0, 1)
    for u, v, r, much in how.get('dry_places', []):
        share = np.where(np.hypot(x-u, y-v) < r, much, share)
    dice = rng.random(len(x))
    kind = np.where(rng.random(len(x)) < share, 'dry', np.where(dice < odds, 'blade', 'leaf'))
    row = {}
    for key, name in (('stone', 'blade'), ('stone_dry', 'dry'), ('stone_leaf', 'leaf')):
        k = kind == name
        (a, b), (low, high), n = how[name]['width'], how[name]['height'], k.sum()
        row[key] = np.c_[x[k], y[k], a+(b-a)*full[k]**.5*rng.uniform(.7, 1, n), (low+(high-low)*full[k]**.7)*rng.uniform(.8, 1.2, n)]
    return row


def points(plan, stands, fences, rgb, plants=None):
    x0, y0, x1, y1 = BOX
    shape = round((y1-y0+2*PAD)/CELL), round((x1-x0+2*PAD)/CELL)
    to = lambda q: np.round((np.asarray(q)-[x0-PAD, y0-PAD])/CELL*16-8).astype('i4')
    at = lambda a, x, y: a[((y-y0+PAD)/CELL).astype(int), ((x-x0+PAD)/CELL).astype(int)]
    inside = lambda x, y: (np.clip(x, x0, x1-.001), np.clip(y, y0, y1-.001))

    site = np.load(WORK/'site.npz', allow_pickle=True)
    name = site['names'][site['ids']].astype(str)
    corner = site['xyz'][site['tri']][:, :, :2]
    hard = ~np.isin(name, SOIL) & (corner.max(1) > [x0-PAD, y0-PAD]).all(1) & (corner.min(1) < [x1+PAD, y1+PAD]).all(1)
    far = lambda mask: cv2.distanceTransform((mask == 0).astype('u1'), cv2.DIST_L2, 5)*CELL
    clear = far(raster(np.zeros(shape, 'u1'), corner[hard], to=to))
    gravel = far(raster(np.zeros(shape, 'u1'), corner[hard & (name == 'gravel')], to=to))
    other = far(raster(np.zeros(shape, 'u1'), corner[hard & (name != 'gravel')], to=to))
    soil = far(raster(np.zeros(shape, 'u1'), corner[np.isin(name, SOIL) & (corner.max(1) > [x0-PAD, y0-PAD]).all(1) & (corner.min(1) < [x1+PAD, y1+PAD]).all(1)], to=to))

    tall, rim = np.zeros(shape, 'u1'), np.zeros(shape, 'u1')
    for s in stands:
        if 'outline' in s:
            cv2.fillPoly(tall, [to(s['outline'])], 1, shift=4)
            if s['name'] in plan['dry_rims']:
                cv2.fillPoly(rim, [to(s['outline'])], 1+list(plan['dry_rims']).index(s['name']), shift=4)
    tall = cv2.erode(tall, np.ones((21, 21), 'u1'))          # the lawn runs a little way into the tall grass
    tall[clear < .4] = 0                                     # and closes the strip between it and the paving

    # Blades grow inside the fence. Where the site has none they thin out with the distance from the drive.
    path = cKDTree(np.array([v['pose'] for v in json.loads((FITTED/'survey_views.json').read_text())])[:, :2, 3])
    ring = fence_ring(fences).buffer(.15)
    sh.prepare(ring)
    dice = np.random.default_rng(12)
    reach, (a0, b0, a1, b1) = plan['open_side']['reach'], plan['open_side']['box']

    def share(x, y):
        """1 inside the fence, 0 outside, and between them on the open side."""
        out = sh.contains_xy(ring, x, y).astype('f4')
        k = np.flatnonzero((out == 0) & (x > a0) & (y > b0) & (x < a1) & (y < b1))
        rim = np.minimum.reduce([x[k]-a0, y[k]-b0, a1-x[k], b1-y[k]])/OPEN_RIM
        out[k] = np.clip(np.minimum((1.8*reach-path.query(np.c_[x[k], y[k]])[0])/(.8*reach), rim), 0, 1)**1.5
        return out

    # Strips where little grows: the share of the blades that stands there.
    thin = np.ones(shape, 'f4')
    for strip in plan.get('thin', []):
        cv2.polylines(thin, [to(strip['line'])], False, strip['share'], round(strip['width']/CELL), shift=4)

    def within(x, y):
        return dice.random(len(x)) < share(x, y)*at(thin, x, y)

    # Tiles that fit between the paving, smaller ones towards it, and upright tufts along it.
    cell = lambda x, y, s: ((x-x0)//s+((y-y0)//s)*100000).astype(int)
    lawn = lambda x, y, keep: (at(clear, x, y) > keep) & (at(tall, x, y) == 0)
    x, y = grid(.5, BOX)
    big = lawn(x, y, .85)
    wide = cv2.erode(thin, np.ones((21, 21), 'u1'))
    big[big] = (share(x[big], y[big]) == 1) & (at(wide, x[big], y[big]) == 1)      # smaller tiles where the lawn thins out
    p, q = grid(.25, BOX)
    mid = ~np.isin(cell(p, q, .5), cell(x[big], y[big], .5)) & lawn(p, q, .45) & (at(cv2.erode(thin, np.ones((11, 11), 'u1')), p, q) == 1)
    u, v = grid(.0625, BOX)
    jitter = np.random.default_rng(2).uniform(-.025, .025, (2, len(u)))
    u, v = inside(u+jitter[0], v+jitter[1])
    taken = np.isin(cell(u, v, .5), cell(x[big], y[big], .5)) | np.isin(cell(u, v, .25), cell(p[mid], q[mid], .25))
    tuft = ~taken & lawn(u, v, .01) & (at(other, u, v) > .05)   # up to the edge of the gravel and close to the paving
    mid[mid], tuft[tuft] = within(p[mid], q[mid]), within(u[tuft], v[tuft])

    # Straw: along the gravel where the photos show dry grass, and on the dry rims.
    rng = np.random.default_rng(6)
    a, b = grid(.16, BOX)
    a = a+rng.uniform(-.07, .07, len(a))
    b = b+rng.uniform(-.07, .07, len(b))
    a, b = inside(a, b)
    near = lawn(a, b, .13) & (at(gravel, a, b) < .7)
    a, b = a[near], b[near]
    near = within(a, b)
    a, b = a[near], b[near]
    known = np.isfinite(rgb[..., 0])
    tan = np.where(known, np.log(np.maximum(rgb[..., 0], 1e-4)/np.maximum(rgb[..., 1], 1e-4)), 0).astype('f4')
    seen = cv2.GaussianBlur(known.astype('f4'), (0, 0), 3)
    tan = np.where(seen > .15, cv2.GaussianBlur(tan, (0, 0), 3)/np.maximum(seen, .15), np.median(tan[known]))
    usual = np.median(tan[known])
    dry = tan[((b-Y0)/PHOTO).astype(int).clip(0, tan.shape[0]-1), ((a-X0)/PHOTO).astype(int).clip(0, tan.shape[1]-1)]
    straw = rng.random(len(a)) < (.05+.45*np.clip((dry-usual)/.2, 0, 1))*np.clip(1.2-at(gravel, a, b)/.6, .1, 1)
    c, d = grid(.13, BOX)
    c = c+rng.uniform(-.06, .06, len(c))
    d = d+rng.uniform(-.06, .06, len(d))
    c, d = inside(c, d)
    edge, which = at(clear, c, d), at(rim, c, d)
    odds = np.zeros(len(c))
    for i, (share, wide) in enumerate(plan['dry_rims'].values(), 1):
        odds = np.where(which == i, share*np.clip(1.5-edge/wide, 0, 1), odds)
    k = (edge > .13) & (rng.random(len(c)) < odds)

    # Beside paving the grass is low. Read on the July photos that look across a lawn at its edge.
    low, full = plan['blades']['edge_share'], plan['blades']['full_from']
    # Beside gravel the mower does not reach as low: the grass there is as high as .3 m from paving.
    rise = lambda x, y: np.c_[x, y, np.clip(low+(1-low)*(np.minimum(at(other, x, y), at(gravel, x, y)+.3)-.1)/(full-.1), low, 1)]
    weeds = in_gravel(plants, stands, lambda x, y: (at(gravel, x, y) == 0) & (at(other, x, y) > .05), lambda x, y: at(soil, x, y), tan, usual, plan['gravel']) if plants else {}
    return dict(**weeds, big=rise(x[big], y[big]), mid=rise(p[mid], q[mid]), tuft=rise(u[tuft], v[tuft]),
                straw=rise(np.r_[a[straw], c[k]], np.r_[b[straw], d[k]]))


def colour_map(plan, rgb, spots, mask):
    """Mowing lines traced by hand on the photographed pattern; dryness from the photos."""
    s = .25
    w, h = int((X1-X0)/s), int((Y1-Y0)/s)
    turn, strength = np.full((h, w), .5, 'f4'), np.full((h, w), .25, 'f4')
    for x0, y0, x1, y1, degrees, much in plan['mowing']:
        box = slice(int((y0-Y0)/s), int((y1-Y0)/s)), slice(int((x0-X0)/s), int((x1-X0)/s))
        turn[box], strength[box] = degrees/180, much
    strength = cv2.GaussianBlur(strength, (0, 0), 3)
    tan = np.log(rgb[..., 0]/rgb[..., 1])
    known = np.isfinite(tan)
    tan = np.where(known, np.clip(tan-np.nanmedian(tan), -.3, .3), 0).astype('f4')
    soft = lambda a: cv2.GaussianBlur(a.astype('f4'), (0, 0), 30)
    broad = cv2.resize(soft(tan)/np.maximum(soft(known), .2), (w, h), interpolation=cv2.INTER_AREA)
    spots = spots.astype('f4')
    spots = np.where(np.isfinite(spots) & (cv2.erode(mask, np.ones((15, 15), 'u1')) > 0), spots, 0)
    spots = cv2.resize(cv2.GaussianBlur(spots, (0, 0), 3), (w, h), interpolation=cv2.INTER_AREA)
    dry = np.clip(.5+1.2*broad+1.6*np.where(abs(spots) > .03, spots, 0), 0, 1).astype('f4')
    for strip in plan.get('thin', []):
        line = np.round((np.array(strip['line'])-[X0, Y0])/s*16-8).astype('i4')
        cv2.polylines(dry, [line], False, strip['dry'], max(round(strip['width']/s), 1), shift=4)
    return (np.dstack([turn, strength, dry])*255).round().astype('u1')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--layout', type=Path, default=ROOT/'layout/placements')
    ap.add_argument('--colour', type=Path, default=FITTED/'lawn_colour.npz')
    ap.add_argument('--plants', type=Path, default=ROOT/'layout/fitted/gravel_plants.json', help='share of the gravel hidden by plants')
    ap.add_argument('--output', type=Path, default=WORK/'lawn.npz')
    opts = ap.parse_args()
    read = lambda name: json.loads((opts.layout/f'{name}.json').read_text())
    plan, photo = read('lawn'), np.load(opts.colour)
    found = points(plan, read('tall_grass')['stands'], read('fences'), photo['rgb'], json.loads(opts.plants.read_text()) if 'gravel' in plan else None)
    np.savez_compressed(opts.output, ground=ground_key(WORK/'site.npz'), map=colour_map(plan, photo['rgb'], photo['spots'], photo['mask']), **found)
    print({k: len(v) for k, v in found.items()})


if __name__ == '__main__':
    main()
