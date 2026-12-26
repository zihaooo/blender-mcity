"""Moves the sealed cracks to where the July photos show them on the ground as built. Run it after every change of the ground height.

PYTHONPATH=src:. .venv/bin/python scripts/measure/crack_shift.py read NAME X0 Y0 X1 Y1 [--as-drawn] [--drive n24] [--stride 1.25] [--jobs 5]
PYTHONPATH=src:. .venv/bin/python scripts/measure/crack_shift.py fit

The cracks were traced on overhead maps, and a trace on ground that is 2 cm too high lands 5 to 8 cm to the side. Paint needs a high threshold and hides this:
sealer is the layer darker than half-way between the asphalt and the darkest lines, with a threshold of its own in every photo and cell.

read: lays every photo flat on the ground, cuts it into cells of 2.5 m and finds the shift of its sealer layer against the traced cracks. All photos of a cell together
give the place on the ground as built (place), and place and height (east, north, dz); dz far from 0 means that the ground is wrong, not the crack. Every passage and
direction counts alike. Writes work/crack_shift/NAME_DRIVE.json, all in cm. --as-drawn: against the cracks as moved by the present table, to check it.
fit: smooth shift from all July cells in work/crack_shift, layout/fitted/crack_shift.json; components/road/detail/crack/shapes.py reads it. A cell counts across the
cracks in it, hardly along them, because a straight crack shows no shift along itself. MAP metres."""
import argparse
import csv
import json
import re
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
import shapely as sh

from mcity import ROOT, n24
from components.road.detail.crack.shapes import moved
from components.road.marking.model import strokes
import edge_ortho
from edge_place import Top, layers

CELL, FINE, SEEK = 2.5, .01, .18                  # size of a cell, size of a pixel on the ground, largest shift that is looked for, metres
FAR, NEAR, SHARP = 10.5, 1.2, .35                 # distance of the photos in metres; fewest photo pixels per cm
AGREE = 5.                                         # metres over which the two halves of the cameras are compared
SEALER, DARK, ALIKE = .05, .3, .5                 # least area of sealer in a cell, m2; how much darker it must be (logarithm), and the least agreement of the shapes
GRID, SMOOTH, FULL, REACH, MOST = 2., 1.1, 1.8, 4., 15.   # metres: distance of the grid points, width of the average, distance to the next cell up to which the shift is full and where it has ended; largest shift, cm
PHOTOS, LEFT, ODD = 9, 3., 3.                     # a cell seen in one passage only needs this many photos; largest misfit, and largest difference from the cells around it, cm
ALONG = .05                                       # weight of a reading along the cracks against across them
OUT, TABLE = ROOT/'work/crack_shift', ROOT/'layout/fitted/crack_shift.json'


def outlines(as_drawn=False):
    rows = json.loads((ROOT/'layout/fitted/pavement_sealer.json').read_text())['outlines']
    shapes = [sh.Polygon(q[0], q[1:]) for q in rows]
    if as_drawn:
        shapes = [sh.transform(q, moved) for q in shapes]
    return [q if q.is_valid else q.buffer(0) for q in shapes]


def raster(shape, corner, size):
    """Mask of a shape; corner: north-west, metres."""
    mask = np.zeros(size, 'u1')
    for part in sh.get_parts(shape):
        if part.geom_type == 'Polygon' and not part.is_empty:
            for k, ring in enumerate((part.exterior, *part.interiors)):
                at = (np.array(ring.coords)-corner)/[FINE, -FINE]-.5      # OpenCV counts from the middle of a pixel, the ground points of a cell too
                cv2.fillPoly(mask, [np.rint(at*16).astype(int)], 0 if k else 1, cv2.LINE_8, 4)
    return mask


def cells(box, stride, as_drawn):
    around = sh.box(box[0]-1, box[1]-1, box[2]+1, box[3]+1)
    sealer = [q for q in outlines(as_drawn) if q.intersects(around)]
    paint = sh.union_all([r[4] for r in strokes() if r[4].intersects(around)]+[sh.Point(0, 0).buffer(.01)]).buffer(.06)
    paved = [sh.make_valid(v) for k, v in layers().items() if k.startswith(('segment', 'intersection', 'roundabout', 'pad', 'highway')) and 'concrete' not in k]
    asphalt = sh.union_all(paved).intersection(around).buffer(-.1).difference(paint)
    top, rim, out = Top(), int(SEEK/FINE), []
    for x in np.arange(box[0], box[2]-CELL+1e-6, stride):
        for y in np.arange(box[1], box[3]-CELL+1e-6, stride):
            x0, y0, x1, y1 = x-SEEK, y-SEEK, x+CELL+SEEK, y+CELL+SEEK
            h, w = int(round((y1-y0)/FINE)), int(round((x1-x0)/FINE))
            here = sh.box(x0, y0, x1, y1)
            drawn = raster(sh.union_all([q.intersection(here) for q in sealer if q.intersects(here)]), (x0, y1), (h, w))
            use = raster(asphalt.intersection(here), (x0, y1), (h, w))
            if (drawn*use)[rim:-rim, rim:-rim].sum()*FINE**2 < SEALER:
                continue
            gx, gy = np.meshgrid(x0+FINE*(np.arange(w)+.5), y1-FINE*(np.arange(h)+.5))
            z = top(np.stack(np.meshgrid(np.linspace(x0, x1, 9), np.linspace(y1, y0, 9)), -1).reshape(-1, 2))
            z = np.where(np.isfinite(z), z, np.nanmedian(z)).reshape(9, 9).astype('f')
            xyz = np.stack([gx, gy, cv2.resize(z, (w, h), interpolation=cv2.INTER_LINEAR)], -1).reshape(-1, 3).astype('f8')
            out.append(dict(at=(round(float(x+CELL/2), 2), round(float(y+CELL/2), 2)), drawn=drawn, use=use, xyz=xyz, z=float(np.median(z))))
    return out


def peak(q):
    """Place of the best agreement, finer than a pixel; None at the rim."""
    _, best, _, (x, y) = cv2.minMaxLoc(q)
    if best < ALIKE or not (0 < x < q.shape[1]-1 and 0 < y < q.shape[0]-1):
        return None

    def part(a, b, c):
        return .5*(a-c)/(a-2*b+c) if abs(a-2*b+c) > 1e-9 else 0
    return best, x+part(q[y, x-1], q[y, x], q[y, x+1]), y+part(q[y-1, x], q[y, x], q[y+1, x])


def look(i):
    """Readings of photo i: (cell, instant, camera, east, north, how far a point 1 m too high moves east and north, agreement found, agreement now)."""
    view, image, out = VIEWS[i], None, []
    centre, ahead, hood = view['pose'][:3, 3], view['pose'][:2, 2], HOODS[view['cam']]
    rim = int(SEEK/FINE)
    for k, c in enumerate(CELLS):
        way = np.array(c['at'])-centre[:2]
        if not NEAR < np.hypot(*way) < FAR or way@ahead < -1:
            continue
        h, w = c['drawn'].shape
        uv, depth = edge_ortho.project(c['xyz'], view['pose'], *LENSES[view['cam']])
        uv = uv.astype('f').reshape(h, w, 2)
        ok = (depth.reshape(h, w) > .7) & (uv > 4).all(-1) & (uv < [1914, 1194]).all(-1)
        if ok.mean() < .6:
            continue
        sides = np.stack([uv[h//2, w//2+10]-uv[h//2, w//2-10], uv[h//2+10, w//2]-uv[h//2-10, w//2]])
        if not np.sqrt(abs(np.linalg.det(sides)))/20 > SHARP:
            continue
        if hood is not None:
            ok &= np.asarray(hood)[np.clip(uv[..., 1], 0, 1199).astype(int), np.clip(uv[..., 0], 0, 1919).astype(int)] == 0
        ok &= c['use'] > 0
        if ok.sum() < .5*c['use'].sum() or (c['drawn'] & ok).sum() < 400:
            continue
        if image is None:
            image = cv2.imread(str(view['file']))
        flat = cv2.remap(image, uv[..., 0], uv[..., 1], cv2.INTER_LINEAR).astype('f')
        light = np.log((flat/255)**2.2@np.float32([.07, .72, .21])+.004)
        plain = ok & (cv2.dilate(c['drawn'], np.ones((19, 19), 'u1')) == 0)
        if plain.sum() < 2000:
            continue
        base = cv2.GaussianBlur((light*plain).astype('f'), (0, 0), 35)/(cv2.GaussianBlur(plain.astype('f'), (0, 0), 35)+1e-4)
        light = cv2.GaussianBlur(np.where(ok, light-base, 0).astype('f'), (0, 0), .8)
        inside = (cv2.erode(c['drawn'], np.ones((3, 3), 'u1')) > 0) & ok
        level = np.median(light[inside]) if inside.sum() > 100 else np.percentile(light[ok], 2)
        if level > -DARK:
            continue
        photo = cv2.GaussianBlur(((light < level/2) & ok).astype('f'), (0, 0), 1.2)
        shape = cv2.GaussianBlur((c['drawn']*ok).astype('f'), (0, 0), 1.2)[rim:-rim, rim:-rim]
        q = cv2.matchTemplate(photo, shape, cv2.TM_CCOEFF_NORMED)
        found = peak(q)
        if found:
            best, x, y = found
            up = centre[2]-c['z']
            out.append((k, INSTANT(view['file']), int(view['cam']), 100*FINE*float(x-rim), -100*FINE*float(y-rim), float(way[0]/up), float(way[1]/up), float(best), float(q[rim, rim])))
    return out


def instants(drive):
    if drive == 'n24':
        stamps = np.array([int(r['stamp_ns']) for r in n24.frames()])
        return lambda f: int(abs(stamps-int(Path(f).stem)).argmin())
    number = {(r['chunk'], int(r['t'])): int(r['g']) for r in csv.DictReader(open(ROOT/'data/mcity_fns/index/frames.csv'))}
    return lambda f: number[next(p for p in Path(f).parts if re.match(r'fns_\d+_\d+', p)), int(Path(f).stem.split('_')[0])]


def solve(cell, rows):
    """Place and height of one cell from its readings."""
    r = np.array(sorted(q[1:] for q in rows))
    cut = np.r_[0, np.flatnonzero(np.diff(r[:, 0]) > 60)+1, len(r)]
    passage = np.repeat(np.arange(len(cut)-1), np.diff(cut))
    weight = r[:, 6]**2
    side = passage*100+(np.degrees(np.arctan2(r[:, 4], r[:, 5]))//45+4).astype(int)
    for u in np.unique(side):
        weight[side == u] /= weight[side == u].sum()**.5
    one, no = np.ones(len(r)), np.zeros(len(r))
    lhs, rhs, both = np.concatenate([np.c_[one, no, r[:, 4]], np.c_[no, one, r[:, 5]]]), np.r_[r[:, 2], r[:, 3]], np.r_[weight, weight]

    def fit(columns):
        w = both.copy()
        for _ in range(12):
            s = np.linalg.lstsq(lhs[:, columns]*w[:, None]**.5, rhs*w**.5, rcond=None)[0]
            off = abs(rhs-lhs[:, columns]@s)
            w = both/np.maximum(1, off)
        return [float(q) for q in s], float(np.average(off, weights=both))
    (east, north, dz), left = fit([0, 1, 2])
    place, left_place = fit([0, 1])
    alike = [float(np.average(r[:, k], weights=weight)) for k in (7, 6)]
    return dict(at=cell['at'], place=place, left_place=left_place, east=east, north=north, dz=dz, left=left, now=float(np.average(abs(rhs), weights=both)), n=len(r),
                passages=[int(r[passage == j, 0].min()) for j in np.unique(passage)], match=alike)


def read(a):
    global VIEWS, LENSES, HOODS, CELLS, INSTANT
    cv2.setNumThreads(1)
    VIEWS, LENSES = (edge_ortho.july_views if a.drive == 'fns' else edge_ortho.november_views)(.5)
    VIEWS = [v for v in edge_ortho.steady(VIEWS) if a.cameras is None or int(v['cam']) in a.cameras]
    HOODS, CELLS, INSTANT = edge_ortho.hoods(VIEWS), cells(a.box, a.stride, a.as_drawn), instants(a.drive)
    a.folder.mkdir(parents=True, exist_ok=True)
    out = []
    if CELLS:
        at = np.array([c['at'] for c in CELLS])
        near = [i for i, v in enumerate(VIEWS) if np.hypot(*(at-v['pose'][:2, 3]).T).min() < FAR]
        with get_context('fork').Pool(a.jobs) as pool:
            rows = [r for part in pool.imap_unordered(look, near, chunksize=4) for r in part]
        groups = [[r for r in rows if r[0] == k] for k in range(len(CELLS))]
        out = [solve(c, g) for c, g in zip(CELLS, groups) if len(g) >= 8]
    (a.folder/f'{a.name}_{a.drive}{"_check" if a.as_drawn else ""}.json').write_text(json.dumps(out))
    print(f'{a.name}: {len(CELLS)} cells, {len(out)} read')
    if out:
        place = np.array([c['place'] for c in out])
        print('cracks lie off by %.1f cm (median), %.1f (worst tenth); height that the photos would like: %+.1f cm (median)' % (
            np.median(np.hypot(*place.T)), np.percentile(np.hypot(*place.T), 90), np.median([c['dz'] for c in out])))


def direction(kept):
    """For each cell the 2 x 2 matrix that keeps what a shift does across the cracks in it."""
    lines = [sh.LineString(ring.coords) for q in outlines() for p in sh.get_parts(q) for ring in (p.exterior, *p.interiors)]
    tree, out = sh.STRtree(lines), []
    for c in kept:
        (x, y), total = c['at'], np.zeros((2, 2))
        box = sh.box(x-CELL/2, y-CELL/2, x+CELL/2, y+CELL/2)
        for part in sh.get_parts(sh.intersection([lines[i] for i in tree.query(box)], box)):
            for piece in sh.get_parts(part):
                way = np.diff(np.asarray(piece.coords), axis=0)
                side = np.c_[-way[:, 1], way[:, 0]]
                total += (side.T/np.maximum(np.hypot(*side.T), 1e-9))@side
        out.append(total/max(np.trace(total), 1e-9)+ALONG*np.eye(2))
    return np.array(out)


def grid(folder, box=None):
    """Smooth shifts in cm from the cells read into a folder, on points GRID apart: south-west corner, array (north, east, 2)."""
    best = {}
    for name in sorted(folder.glob('*_fns.json')):
        for c in json.loads(name.read_text()):
            key = tuple(c['at'])
            if key not in best or c['n'] > best[key]['n']:
                best[key] = c
    kept = [c for c in best.values() if c['left_place'] < LEFT and (c['n'] >= PHOTOS or len(c['passages']) > 1) and np.hypot(*c['place']) < MOST]
    at, shift = np.array([c['at'] for c in kept]), np.array([c['place'] for c in kept])
    across = direction(kept)
    weight = np.sqrt([c['n'] for c in kept])/np.array([.5+c['left_place'] for c in kept])
    tree = cKDTree(at)

    def smooth(p, skip=None):
        """Shift at p, in cm; None far from every cell."""
        near = [i for i in tree.query_ball_point(p, REACH) if i != skip and weight[i]]
        if not near:
            return None
        d = np.hypot(*(at[near]-p).T)
        m = (weight[near]*(np.exp(-(d/SMOOTH)**2/2)+1e-6*np.exp(-d)))[:, None, None]*across[near]
        return np.linalg.solve(m.sum(0), np.einsum('nij,nj->i', m, shift[near]))*np.clip((REACH-d.min())/(REACH-FULL), 0, 1)
    for _ in range(3):                            # cells that stand alone against the ones around them, measured across their own cracks
        off = np.zeros(len(at))
        for i in np.flatnonzero(weight):
            around = smooth(at[i], i)
            if around is not None and np.hypot(*(at[tree.query_ball_point(at[i], FULL*1.5)]-at[i]).T).max() > 0:
                off[i] = np.sqrt((shift[i]-around)@across[i]@(shift[i]-around))
        weight = np.where(off > ODD, 0, weight)
    low, high = box or (np.floor((at.min(0)-REACH)/GRID)*GRID, np.ceil((at.max(0)+REACH)/GRID)*GRID)
    line = [[smooth(np.array([x, y])) for x in np.arange(low[0], high[0]+.1, GRID)] for y in np.arange(low[1], high[1]+.1, GRID)]
    print(f'{folder.name}: {len(best)} cells, {len(kept)} good enough, {int((weight == 0).sum())} left out as odd')
    return (low, high), np.array([[(0., 0.) if q is None else q for q in row] for row in line])


def fit(a):
    """The shift from all cameras, as far as two halves of them, the ones that look ahead and the ones that look back, find it independently."""
    box, whole = grid(a.folder)
    if a.halves:
        one, two = (grid(f, box)[1] for f in a.halves)
        near = lambda q: gaussian_filter(q, AGREE/GRID)
        share = np.clip(near((one*two).sum(-1))/np.maximum(near((whole**2).sum(-1)), 1e-6), 0, 1)
        whole = whole*share[..., None]
    low, rows = box[0], [[[int(round(10*float(v))) for v in q] for q in row] for row in whole]
    text = ',\n'.join('  '+json.dumps(q, separators=(',', ':')) for q in rows)
    a.output.write_text('{"frame": "MAP metres. shift: mm to the east and north, rows from south to north, points `step` apart, the first one at `corner`",\n'
                     ' "source": "scripts/measure/crack_shift.py: the sealer in all July photos against the traced cracks, as far as the cameras that look ahead and those that look back agree",\n'
                     ' "corner": %s, "step": %g, "shift": [\n%s\n ]}\n' % (json.dumps([float(q) for q in low]), GRID, text))
    size = np.hypot(*np.array(rows).reshape(-1, 2).T)
    print(f'largest shift {size.max():.0f} mm, median {np.median(size[size > 0]):.0f} mm')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser('read')
    p.add_argument('name')
    p.add_argument('box', type=float, nargs=4)
    p.add_argument('--drive', choices=('fns', 'n24'), default='fns')
    p.add_argument('--as-drawn', action='store_true')
    p.add_argument('--stride', type=float, default=1.25, help='distance of the cells, metres')
    p.add_argument('--cameras', type=int, nargs='+', help='only these cameras: a grid from some cameras can be tested on the others')
    p.add_argument('--folder', type=Path, default=OUT)
    p.add_argument('--jobs', type=int, default=5)
    p.set_defaults(do=read)
    p = sub.add_parser('fit')
    p.add_argument('--folder', type=Path, default=OUT)
    p.add_argument('--halves', type=Path, nargs=2, help='folders read with --cameras 0 1 2 and with --cameras 3 5')
    p.add_argument('--output', type=Path, default=TABLE)
    p.set_defaults(do=fit)
    a = ap.parse_args()
    a.do(a)
