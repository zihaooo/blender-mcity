"""Scatter clumps of tall grass, reeds and weeds in the stands of layout/placements/tall_grass.json. Writes layout/fitted/grass_clumps.json.

A stand is an outline, or a line along the foot of a fence, with its kinds and a height range. Only the
clumps are written, never the stands. Run it after every change of paving,
curbs, walks or terrain.
  Place    The feet of a clump stay off paving, curbs, walks and gravel of work/site.npz. Small fringes close
           the strip beside them.
  Height   In stands marked "measured" it follows the July SfM points on the grass, elsewhere the growth above
           our ground in the overhead reference, always within the stand's range.
  Kinds    Flowers and dry grass stand where the July photos show pink or tan (layout/fitted/lawn_colour.npz, from
           scripts/measure/lawn_colour.py). "rim": metres of dry grass inside the paving.
  Stone    Stands with "stone" instead of "outline" are weeds in crushed stone. Their number follows the share of
           stone that they hide in the July photos (layout/fitted/gravel_plants.json, from scripts/measure/gravel_plants.py).
  Paving   The stand with "paving" are the plants in cracks and joints of layout/weeds_in_pavement.json.
           "tall" of a point is the height and width of one tall stem in its middle, m.
           Stands with "plants" are single plants read in the photos, as rows of the output.
  Groups   Neighbouring clumps choose their kind together (--group), a few choose alone (--stray). "groups" of a stand are
           places read in the photos where one kind prevails.
  Corrections read in the photos: "low" are places with a largest height, "single" are plants added as they are,
           "between" are plants per square metre that stand among the others, "fringe" is the height range beside paving.
           "holes" are outlines that stay free, like a slab on the ground.
           "edge" is the small kind that stands beside paving and closes the gaps between the others, "fill" only closes the gaps,
           "lean_over" how far the plants reach over the paving, m.
           "along" are sections of a fence, in metres along its line, with their own kinds and cover,
           and with their own height where the measurement fails.
           "red" is a line in crushed stone along which most weeds have red stems.
  Fences   In stands marked "screened" the height follows layout/fitted/fence_plants.json, and nothing stands where
           the lawn is mown up to the fence. "unread" are places where that measurement saw something else.
           "fence" names the fence in layout/placements/fences.json: clumps stand in front of its cloth, not in it.
"""
import argparse
import json
import zlib
from pathlib import Path

import cv2
import numpy as np
import shapely as sh
from scipy import ndimage
from scipy.spatial import cKDTree

from mcity import BACKBONE, FITTED, ROOT, WORK
from mcity.plan import CLUMPS, write_clumps

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--margin', type=float, default=.12, help='metres kept free between the feet of a clump and paving')
parser.add_argument('--plan', type=Path, default=ROOT/'layout/placements/tall_grass.json')
parser.add_argument('--colour', type=Path, default=FITTED/'lawn_colour.npz')
parser.add_argument('--weeds', type=Path, default=ROOT/'layout/fitted/gravel_plants.json', help='cover of the gravel from scripts/measure/gravel_plants.py')
parser.add_argument('--fences', type=Path, default=ROOT/'layout/fitted/fence_plants.json', help='plant heights from scripts/measure/fence_plants.py')
parser.add_argument('--fence_posts', type=Path, default=ROOT/'layout/placements/fences.json', help='posts of the fences')
parser.add_argument('--paving', type=Path, default=ROOT/'layout/weeds_in_pavement.json', help='cracks and joints with plants, read in the July photos')
parser.add_argument('--output', type=Path, default=CLUMPS)
parser.add_argument('--group', type=float, default=2.4, help='metres from one group of a kind to the next, 0: every clump chooses alone')
parser.add_argument('--stray', type=float, default=.15, help='share of clumps that choose alone all the same')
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
DRY = {'dry': 1.2, 'gold': .2, 'flowers': -.2, 'weeds': -.2, 'leafy': -.2}
LARGEST = {'fleabane': (.32, .44), 'tussock': (.85, 1.35)}        # height and width that a small kind may reach, m: stretched further, its flowers get too big
LOWEST = {'tall': .55, 'weeds': .45, 'thistle': .55}     # height of the lowest plant of these kinds, m: pressed flat, their leaves turn into streaks
FLOWERY = {'dry': -.4, 'flowers': 1., 'meadow': .15, 'gold': -.2, 'tall': -.9, 'weeds': -.7, 'leafy': -.7, 'clump': -.9}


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
IN_STONE = {'sprig': (.4, .18, .03), 'mat': (.5, .08, .095), 'fringe': (.2, .12, .055), 'fringe_dry': (.2, .12, .055)}
EDGE = .04                 # metres from the middle of a plant to the edge of the stone; the weeds grow up to the asphalt
# Wide plants are drawn narrower at the edge, and nothing stands in front of them there, so more of them are needed for the same
# share: metres from the edge, times as many. Set so that photo and render agree at every distance.
MORE = (.08, .22, .45, .9, 1.8), (4.8, 3., 1.4, .75, 1.35)


def in_stone(stand, rng):
    """Weeds between crushed stone, as many as hide the measured share of it. Plants at random places hide each other too."""
    rows, area, clumps = json.loads(args.weeds.read_text()), sh.Polygon(stand['stone']), []
    red, dice = stand.get('red'), np.random.default_rng(31)         # a stretch where most stems are red
    stretch = sh.LineString(red['line']).buffer(red['reach']) if red else None
    size = rows['cell']
    for west, south, digits in rows['rows']:
        for n, digit in enumerate(digits):
            x0, y0 = west+n*size, south
            if not area.contains(sh.Point(x0+size/2, y0+size/2)):
                continue
            cover = 0 if digit == '.' else int(digit)/9
            for a, b, c, d, least in stand.get('least', []):        # places too far from the car for the measurement
                if a < x0+size/2 < c and b < y0+size/2 < d:
                    cover = max(cover, least)
            if not cover:
                continue
            for kind, share in stand['kinds'].items():
                wide, high, hides = IN_STONE[kind]
                if kind == 'mat':
                    share *= cover/.3           # dense places are mats
                for _ in range(rng.poisson(-np.log(1-min(cover, .92))*size**2*share/hides*MORE[1][0])):
                    for _ in range(8):          # a place in or just beside the cell, in the stone and off metal covers
                        x, y = rng.uniform(-.25*size, 1.25*size, 2)+(x0, y0)
                        room = at(beside, x, y, F)
                        if room > EDGE and all(np.hypot(x-u, y-v) > r for u, v, r in stand.get('bare', [])):
                            break
                    else:
                        continue
                    if rng.random() > (np.interp(room, *MORE) if wide > .3 else 1)/MORE[1][0]:
                        continue
                    across = min(wide*rng.uniform(.75, 1.2), max(2.2*room, .5*wide))
                    row = [kind, int(rng.integers(1, 4)), round(float(x), 2), round(float(y), 2), round(float(high*rng.uniform(.65, 1.35)), 2),
                           round(float(across), 2), int(rng.integers(360))]
                    if red and kind == 'sprig' and stretch.contains(sh.Point(x, y)) and dice.random() < red['share']:
                        row[0] = 'sprig_red'
                    for spot in stand.get('low', []):
                        if np.hypot(x-spot['at'][0], y-spot['at'][1]) < spot['radius']:
                            row[4] = min(row[4], round(float(spot['height']*dice.uniform(.6, 1.2)), 2))
                    clumps.append(row)
    return clumps


IN_PAVING = {'green': 'joint', 'broad': 'joint_broad', 'dry': 'joint_dry'}
STEMS = 6             # upright stems on a metre of weeds, estimated by eye in photos g3486, g3701 and g5873 of camera 2


def in_paving():
    """Plants along cracks and joints. "cover" is the share of the length that they fill; they stand in groups with gaps between them.
    Each place has its own random numbers, so that a change of one place leaves the others as they are."""
    clumps = []
    for place in json.loads(args.paving.read_text())['places']:
        kind, (lo, hi) = IN_PAVING[place['look']], place['height']
        rng = np.random.default_rng(zlib.crc32(json.dumps(place.get('line') or place['point']).encode()))
        if 'point' in place:
            r = place['size']/2
            wide = min(max(1.1*r, .06), .14)
            n = max(3, round(2.2*(r/wide)**2*4))
            way, far = rng.random(n)*2*np.pi, max(r-wide/3, 0)*np.sqrt(rng.random(n))
            spots = np.c_[place['point'][0]+far*np.cos(way), place['point'][1]+far*np.sin(way)]
            upright = .15
        else:
            line, wide = sh.LineString(place['line']), min(max(place['width'], .05), .14)
            along = np.arange(rng.uniform(0, .5), 1e-9+line.length/(.45*wide))*.45*wide
            if not len(along):
                along = np.array([line.length/2])
            groups = ndimage.gaussian_filter1d(rng.normal(size=len(along)), .12/(.45*wide), mode='wrap')
            along = along[groups.argsort().argsort() < max(1, round(place['cover']*len(along)))]
            here, next_ = (points_along(line, along+d) for d in (0, .01))
            side = (next_-here)[:, ::-1]*(-1, 1)
            side /= np.maximum(np.hypot(*side.T), 1e-9)[:, None]
            spots = here+side*(rng.uniform(-.5, .5, len(along))*max(place['width']-.6*wide, .01))[:, None]
            upright = min(STEMS*.45*wide, .5)
        for x, y in spots:
            if hi > .14:                                   # single upright stems above low, creeping plants
                high = rng.random() < upright
                height = hi*rng.uniform(.6, 1) if high else lo*rng.uniform(.8, 1.7)
            else:
                high, height = False, lo+(hi-lo)*rng.random()**2.2          # few plants reach the upper value
            clumps.append(['joint_high' if high else kind, int(rng.integers(1, 4)), round(float(x), 3), round(float(y), 3), round(float(height), 3),
                           round(float(max(wide, .12 if high else 0)*rng.uniform(.9, 1.35)), 3), int(rng.integers(360))])
        if 'tall' in place:                                # one tall stem in the middle: its height and width, m
            clumps.append(['joint_tall', int(rng.integers(1, 4)), *place['point'], *place['tall'], int(rng.integers(360))])
    return clumps


def points_along(line, along):
    return sh.get_coordinates(sh.line_interpolate_point(line, along))


beside = np.zeros_like(sharp, np.uint8)
for t in corner[np.isin(site['ids'], [i for i, n in enumerate(site['names']) if str(n) == 'gravel'])]:
    cv2.fillConvexPoly(beside, np.round((t-[X0, Y0])/F*16-8).astype('i4'), 1, shift=4)
beside = cv2.distanceTransform(beside, cv2.DIST_L2, 5)*F


def field(seed):
    """Smooth random field with values spread evenly between 0 and 1."""
    n = np.random.default_rng(seed).normal(size=(int((Y1-Y0)/args.group)+2, int((X1-X0)/args.group)+2))
    f = ndimage.zoom(n, args.group/C, order=3)[:int((Y1-Y0)/C)+1, :int((X1-X0)/C)+1]
    return (f.ravel().argsort().argsort().reshape(f.shape)+.5)/f.size


FIELDS = {k: field(300+i) for i, k in enumerate(('meadow', 'flowers', 'gold', 'tall', 'weeds', 'dry', 'clump', 'reed', 'cattail', 'stems', 'fringe', 'fringe_dry', 'carpet', 'leafy', 'bents', 'fleabane', 'thistle', 'tussock', 'herbs'))} if args.group else {}


OPEN = {'weeds': .2, 'tall': .15}        # share of these clumps that leave their place to the second choice, so that no kind stands quite alone


def choose(kinds, p, x, y, u, v):
    """One kind with the chances p. With groups, neighbours decide alike: the largest of ln p plus a smooth Gumbel field keeps the chances."""
    alone = kinds[int(np.searchsorted(np.cumsum(p), (u/args.stray if args.group and u < args.stray else u)*.999999))]
    if not args.group or u < args.stray:
        return alone
    order = np.argsort([-(np.log(max(q, 1e-9))-np.log(-np.log(at(FIELDS[k], x, y, C)))) for k, q in zip(kinds, p)])
    return kinds[int(order[1 if len(order) > 1 and v < OPEN.get(kinds[int(order[0])], 0) else 0])]


def fence_height(stand):
    """Measured height of the plants at the foot of a screened fence, as a function of x, y. None where no photo shows it."""
    row = np.array(json.loads(args.fences.read_text())[stand['name']], float)     # null becomes nan
    for spot in stand.get('unread', []):            # torn screen, or trees behind the fence: no plant at its foot
        row[np.hypot(*(row[:, :2]-spot['at']).T) < spot['radius'], 2] = np.nan

    def at_fence(x, y):
        near = row[np.hypot(*(row[:, :2]-(x, y)).T) < .65, 2]
        return float(np.nanpercentile(near, 70)) if np.isfinite(near).any() else None
    return at_fence


def before_cloth(clump, name, share=.45, front=.1):
    """The clump moved out of the cloth of a fence, which would cut it off straight. "share": how much of its width a clump needs, "front": how far
    the cloth hangs before the posts, m. Clumps in the wire of a fence without cloth stay."""
    fence = json.loads(args.fence_posts.read_text())[name]
    posts, spot = sh.LineString([p[:2] for p in fence['posts']]), sh.Point(clump[2:4])
    metre, off = posts.project(spot), posts.distance(spot)
    need = front+share*clump[5]
    if off >= need or off < .02 or any(a <= metre <= b for a, b in fence.get('bare', [])):
        return clump
    foot = np.array(posts.interpolate(metre).coords[0])
    moved = foot+(np.array(clump[2:4])-foot)*(need+.1*off)/off
    return [*clump[:2], *(round(float(v), 2) for v in moved), *clump[4:]]


placed = {}
for number, stand in enumerate(plan['stands']):
    rng, extra = np.random.default_rng(100+number), np.random.default_rng(900+number)
    if 'stone' in stand:
        placed[stand['name']] = in_stone(stand, rng)
        print(f"{stand['name']:24} {len(placed[stand['name']]):18} clumps in stone")
        continue
    if stand.get('paving'):
        placed[stand['name']] = in_paving()
        print(f"{stand['name']:24} {len(placed[stand['name']]):18} plants in cracks and joints")
        continue
    if 'plants' in stand:                           # read one by one in the photos
        placed[stand['name']] = stand['plants']
        print(f"{stand['name']:24} {len(stand['plants']):18} single plants")
        continue
    kinds, share = list(stand['kinds']), np.array(list(stand['kinds'].values()), float)
    lo, hi = stand['height']
    measured, rim = stand.get('measured', False), stand.get('rim')
    wide = stand['width']
    edging, over = stand.get('edge'), stand.get('lean_over', 0)
    filler = stand.get('fill', edging)
    area = sh.Polygon(stand['outline']) if 'outline' in stand else sh.LineString(stand['line']).buffer(stand['reach'], cap_style='flat', single_sided=False)
    clumps = []
    seen = np.array([v for v in (at(pink, x, y, S) for x, y in scatter(area, 1., np.random.default_rng(1))) if np.isfinite(v)])
    middle, spread = (np.median(seen), max(seen.std(), .02)) if len(seen) > 30 else (0., 1.)
    sere = np.array([v for v in (at(tan, x, y, S) for x, y in scatter(area, 1., np.random.default_rng(1))) if np.isfinite(v)])
    usual, range_ = (np.median(sere), max(sere.std(), .02)) if len(sere) > 30 else (0., 1.)
    fence = fence_height(stand) if stand.get('screened') else None
    run = sh.LineString(stand['line']) if 'along' in stand else None
    main = None
    if stand.get('one_piece'):      # leave out mown strips that a walk cuts off
        spots = [at(piece, x, y, S) for x, y in scatter(area, .5, np.random.default_rng(0))]
        main = np.bincount([p for p in spots if p]).argmax()
    # Feet stay off paving: a clump keeps its own radius, at its largest size, from it.
    for size, gap in ((wide, wide*stand.get('gap', .62)), (wide*.55, wide*.55*stand.get('gap', .62)), (.5, .3), (.28, .2)):
        for x, y in scatter(area, gap, rng):
            free = at(clear, x, y, S)-args.margin+over
            big = free > wide*.46 and 'line' not in stand
            edge = at(sharp, x, y, F)+over
            if size <= .5:          # low fringe that closes the strip beside paving
                if 'line' in stand or not size*.6+.02 < edge < {.5: wide*.55*.6+.1, .28: .36}[size]:
                    continue
            elif big != (size == wide) or edge < size*.6+.02:
                continue
            if main is not None and at(piece, x, y, S) != main:
                continue
            metre = run.project(sh.Point(x, y)) if run else 0
            part = next((p for p in stand.get('along', []) if p['from'] <= metre < p['to']), {})
            if rng.random() > part.get('cover', stand.get('cover', 1.)):
                continue
            usually = np.array([part['kinds'].get(k, 0.) for k in kinds]) if part else share
            height = np.clip(top_at(x, y, measured)*at(wave, x, y, C)*(at(rough, x, y, C) if measured else 1), lo, hi)*rng.uniform(.82, 1.15)*(1 if big or 'line' in stand else .8)
            seen_height = fence(x, y) if fence and 'height' not in part else None
            if 'height' in part:                    # read by eye, where the screen hides the feet of the plants
                height = rng.uniform(*part['height'])
            if seen_height is not None:
                if seen_height < .1:                # mown up to the fence
                    continue
                height = min(seen_height, 1.4)*rng.uniform(.95, 1.2)
            here = at(pink, x, y, S)
            lean = (here-middle)/spread if np.isfinite(here) and len(seen) > 30 else at(drift, x, y, 5*S)
            odds = usually*np.exp(1.3*np.clip(lean, -2, 2)*np.array([FLOWERY.get(k, 0.) for k in kinds]))
            here = at(tan, x, y, S)
            dry = np.clip((here-usual)/range_, -2, 2) if np.isfinite(here) and len(sere) > 30 else 0.
            if rim:
                dry = min(dry+3*np.clip(1-edge/rim, 0, 1), 2.5)
            odds *= np.exp(1.3*dry*np.array([DRY.get(k, 0.) for k in kinds]))
            for spot in stand.get('groups', []):      # groups read in the photos
                if np.hypot(x-spot['at'][0], y-spot['at'][1]) < spot['radius']:
                    odds[kinds.index(spot['kind'])] *= 60
            kind = choose(kinds, odds/odds.sum(), x, y, rng.random(), extra.random())
            if size <= .5:
                kind = 'fringe_dry' if 'dry' in kinds and rng.random() < 1/(1+np.exp(.4-1.3*dry)) else 'fringe'
                if edging and rng.random() < .8:
                    kind = edging
                height = rng.uniform(*stand['fringe']) if 'fringe' in stand else np.clip(height*.75, .15, .5)*(1 if size == .5 else .7)
            for spot in stand.get('low', []):       # lower plants, read in the photos
                if np.hypot(x-spot['at'][0], y-spot['at'][1]) < spot['radius']:
                    height = min(height, spot['height'])
            if seen_height is not None and seen_height < .3 and rng.random() < .8:
                kind = 'fringe'
            if height < LOWEST.get(kind, 0) and filler:     # where the growth is low, grass and vetch stand instead
                low_kinds = ('tussock', 'meadow') if rng.random() < .5 else ('meadow', 'tussock')
                kind = next((k for k in low_kinds if k in kinds), filler)
            tallest, widest = LARGEST.get(kind, (9., 9.))
            clumps.append([kind, int(rng.integers(1, 4)), round(float(x), 2), round(float(y), 2), round(float(min(height, tallest)), 2),
                           round(float(min(size*rng.uniform(.9, 1.15), widest)), 2), int(rng.integers(360))])
    if filler and clumps:                           # small plants close the gaps that are left
        spots = scatter(area, .4, extra)
        placed_at, across = cKDTree([c[2:4] for c in clumps]), np.array([c[5] for c in clumps])
        for x, y in spots:
            far, which = placed_at.query((x, y), 8)
            known = np.isfinite(far)
            if (far[known] < .42*across[which[known]]).any() or at(sharp, x, y, F) < (.2 if edging else .45):
                continue
            if main is not None and at(piece, x, y, S) != main:
                continue
            height = min([rng.uniform(.25, .45)]+[spot['height'] for spot in stand.get('low', []) if np.hypot(x-spot['at'][0], y-spot['at'][1]) < spot['radius']])
            clumps.append([filler, int(rng.integers(1, 4)), round(float(x), 2), round(float(y), 2), round(float(height), 2), round(float(rng.uniform(.55, .75)), 2), int(rng.integers(360))])
    for kind, number in stand.get('between', {}).items():
        for x, y in scatter(area, (.6/number)**.5, rng):
            if rng.random() < .6 and at(sharp, x, y, F) > .3:         # 60 % of a grid with 1.7 times the plants looks less even
                clumps.append([kind, int(rng.integers(1, 4)), round(float(x), 2), round(float(y), 2), round(float(rng.uniform(.3, .55)), 2), .3, int(rng.integers(360))])
    for hole in stand.get('holes', []):             # slabs that lie free: clumps beside them are narrower, their blades may lean over the edge
        slab, kept = sh.Polygon(hole), []
        for c in clumps:
            across = round(min(c[5], slab.distance(sh.Point(c[2], c[3]))/.4), 2)
            if across >= .4 or across == c[5]:
                kept.append([*c[:5], across, *c[6:]])
        clumps = kept
    if 'fence' in stand:
        clumps = [before_cloth(c, stand['fence']) for c in clumps]
    clumps += stand.get('single', [])               # single plants read in the photos, as rows of the output
    placed[stand['name']] = clumps
    print(f"{stand['name']:24} {area.area:7.0f} m2 {len(clumps):5} clumps")

write_clumps(placed, args.output)
print(sum(map(len, placed.values())), 'clumps')
