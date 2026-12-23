"""Measure how far each object is from where the photographs show it, and how far it is turned.

The visible surface of an object is drawn into its best photographs from its own mesh.
Its outline and material edges carry a direction. A shift scores the mean of cos(2d)
over those edges, d being the angle to the photograph's edge at the same pixel, so a
true edge gives 1 and random texture 0. One 3-D shift is fitted to all photographs
together, then a turn about the vertical axis with the shift free to follow.

Fences, guardrails, barriers and cables are cut into five-metre pieces, and only the
offset across them is used. Half of the instants against the other half gives the
repeatability. --jitter moves and turns every object by a known random amount first.

Inputs: scripts/scene_triangles.py and render.py --assembly-pass of the same scene.
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')   # one thread per worker process
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np

from mcity.camera import view_files
from position_lines import GROUND, SHARED, family, labels, lens, load, prepare_grids, project

SKIP = {*GROUND, 'tree', 'tree_line', 'site_overview', 'sun', 'bridge', 'boulder', 'sandbag', 'water_tower'}
LONG = {'fence', 'guardrail', 'barrier', 'span', 'facade', 'divider', 'gantry', 'tunnel'}
# These look the same from every side, or their bearing carries no meaning.
ROUND = {'cone', 'drum', 'impact_barrel', 'signal_pole', 'utility_pole', 'globe', 'bollard', 'gate_bollard', 'hydrant',
         'planter', 'bin', 'pail', 'pedestrian_marker', 'bare_post', 'construction_stand', 'bracket', 'cantilever',
         'impact_cushion', 'snow_maker', 'chair', 'table'}
# Moved between the drives: judge them on the July photographs alone.
MOVABLE = {'drum', 'cone', 'pail', 'planter', 'chair', 'table', 'bench', 'bin', 'pedestrian_marker', 'swing_gate',
           'impact_barrel', 'covered_unit', 'snow_maker', 'test_frame', 'rack', 'dispenser'}
GROUPS = {
    'signal head': {'head'},
    'signal support': {'signal_pole', 'mast_arm', 'bracket', 'cantilever', 'span'},
    'street lamp': {'lamp', 'globe'},
    'channelizer': {'cone', 'drum', 'impact_barrel', 'pail', 'pedestrian_marker'},
    'barrier and fence': {'fence', 'guardrail', 'barrier', 'divider', 'impact_cushion', 'swing_gate'},
    'structure': {'facade', 'gantry', 'tunnel', 'bus_stop', 'pavilion', 'yard_garage', 'yard_office', 'test_frame'},
}
REACH = .6


def group(fam):
    for name, members in GROUPS.items():
        if fam in members:
            return name
    if 'sign' in fam and fam != 'crossing_signal' or fam in {'street_name', 'guide_board', 'exit_board'} or fam.startswith('construction'):
        return 'sign'
    return 'cabinet and other'


def units(path, seed=3, density=16000):
    """Surface points of every object, or of each five-metre piece of a long one."""
    with np.load(path) as f:
        v, t, m, a, names, asm, pose = (f[k] for k in ('v', 't', 'm', 'a', 'names', 'asm', 'pose'))
    rng = np.random.default_rng(seed)
    order = np.argsort(a, kind='stable')
    cut = np.searchsorted(a[order], np.arange(len(asm)+1))
    out = []
    for i, name in enumerate(asm):
        fam = family(name)
        k = order[cut[i]:cut[i+1]]
        k = k[~np.isin(names[m[k]], ['clear'])]
        if fam in SKIP or not len(k):
            continue
        p, q, r = (v[t[k, j]] for j in range(3))
        size = np.linalg.norm(np.cross(q-p, r-p), axis=1)/2
        if size.sum() < 1e-4:
            continue
        lo, hi = v[t[k]].min(axis=(0, 1)), v[t[k]].max(axis=(0, 1))
        long = fam in LONG and max(hi[:2]-lo[:2]) > 8
        n = density*(int(max(hi[:2]-lo[:2])/5)+1 if long else 1)
        j = rng.choice(len(k), min(n, 700000), p=size/size.sum())
        s, w = np.sqrt(rng.random(len(j))), rng.random(len(j))
        xyz = p[j]*(1-s)[:, None]+q[j]*(s*(1-w))[:, None]+r[j]*(s*w)[:, None]
        paint = m[k][j]
        base = dict(name=str(name), family=fam, group=group(fam), index=i, origin=pose[i][:3, 3],
                    facing=not long and fam not in ROUND and group(fam) not in ('barrier and fence', 'structure'))
        if not long:
            centre = np.r_[(lo[:2]+hi[:2])/2, (lo[2]+hi[2])/2]
            out.append(dict(base, unit=str(name), xyz=xyz.astype('f'), paint=paint, centre=centre, axis=None))
            continue
        cell = np.floor(xyz[:, :2]/5).astype(int)
        # Every second piece of the long runs is enough.
        for c in np.unique(cell, axis=0):
            if fam in ('fence', 'guardrail', 'barrier') and c.sum() % 2:
                continue
            u = (cell == c).all(axis=1)
            if u.sum() < 1500:
                continue
            part = xyz[u]
            d = part[:, :2]-part[:, :2].mean(axis=0)
            axis = np.linalg.svd(d[::max(1, len(d)//2000)], full_matrices=False)[2][0]
            pick = rng.permutation(np.flatnonzero(u))[:density]
            out.append(dict(base, unit=f'{name}@{c[0]*5},{c[1]*5}', xyz=xyz[pick].astype('f'), paint=paint[pick],
                            centre=(part.min(axis=0)+part.max(axis=0))/2, axis=axis))
    return out, names, asm


def turned(unit, angle, shift=(0, 0, 0)):
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    p = unit['xyz']-unit['origin']
    return np.c_[p[:, 0]*c-p[:, 1]*s, p[:, 0]*s+p[:, 1]*c, p[:, 2]]+unit['origin']+np.asarray(shift)


def draw(points, paint, pose, view, box, scale):
    """Material seen at each pixel of a scaled crop, nearest surface first."""
    uv, z = project(points, pose, view)
    q = np.rint((uv-box[:2])*scale).astype(int)
    w, h = box[2:]
    ok = (z > .5) & (q >= 0).all(axis=1) & (q[:, 0] < w) & (q[:, 1] < h)
    q, z, paint = q[ok], z[ok], paint[ok]
    order = np.argsort(-z)
    img = np.zeros((h, w), 'u1')
    deep = np.full((h, w), 1e9, 'f')
    img[q[order, 1], q[order, 0]] = paint[order]
    deep[q[order, 1], q[order, 0]] = z[order]
    # A point may show through a gap in front of it: take the nearest depth around it.
    front = cv2.erode(deep, np.ones((3, 3), 'u1'))
    img[deep > front+.25] = 0
    fill = cv2.morphologyEx((img > 0).astype('u1'), cv2.MORPH_CLOSE, np.ones((3, 3), 'u1'))
    img = np.where((img == 0) & (fill > 0), cv2.dilate(img, np.ones((3, 3), 'u1')), img)
    return img


def outline(img, tone):
    """Edge pixels of a drawn object with cos and sin of twice their normal's angle."""
    colour = tone[img]
    soft = cv2.GaussianBlur(colour, (0, 0), 1)
    gx, gy = (cv2.Sobel(soft, cv2.CV_32F, *d) for d in ((1, 0), (0, 1)))
    size = gx**2+gy**2
    best = size.argmax(axis=2)[:, :, None]
    gx, gy = (np.take_along_axis(g, best, 2)[:, :, 0] for g in (gx, gy))
    edge = (cv2.dilate(img, np.ones((3, 3), 'u1')) != img) & (img > 0)
    size = np.maximum(gx**2+gy**2, 1e-6)
    return edge, (gx**2-gy**2)/size, 2*gx*gy/size


def response(photo):
    """The photograph's edge direction in the same form, near zero in texture and flat areas."""
    soft = cv2.GaussianBlur(photo, (0, 0), .8)
    gx, gy = (cv2.Sobel(soft, cv2.CV_32F, *d) for d in ((1, 0), (0, 1)))
    size = gx**2+gy**2
    best = size.argmax(axis=2)[:, :, None]
    gx, gy, size = (np.take_along_axis(g, best, 2)[:, :, 0] for g in (gx, gy, size))
    weight = 1/(size+14.**2)
    return [cv2.GaussianBlur(x*weight, (0, 0), .9) for x in (gx**2-gy**2, 2*gx*gy)]


def likeness(lab, img, use):
    """Log odds that a pixel belongs to the object, from the colours inside and around its drawn shape."""
    inside = img > 0
    size = max(3, int(np.sqrt(inside.sum())/6) | 1)
    ring = (cv2.dilate(inside.astype('u1'), np.ones((4*size+1, 4*size+1), 'u1')) > 0) & ~inside & use
    core = inside & use
    if core.sum() < 30 or ring.sum() < 30:
        return np.zeros(img.shape, 'f')
    q = [np.clip(((lab[:, :, i]-lo)/step).astype(int), 0, n-1) for i, lo, step, n in ((0, 0, 9, 12), (1, -45, 7, 13), (2, -45, 7, 13))]
    code = q[0]*169+q[1]*13+q[2]
    tables = []
    for part in (core, ring):
        h = np.bincount(code[part], minlength=12*169).reshape(12, 13, 13).astype('f')
        for axis in range(3):   # soften the histogram by one bin
            h = h+.5*(np.roll(h, 1, axis)+np.roll(h, -1, axis))
        tables.append((h/h.sum()+2e-4).ravel())
    odds = np.clip(np.log(tables[0]/tables[1]), -2, 2)[code]
    odds[~use] = 0
    return cv2.GaussianBlur(odds.astype('f'), (0, 0), .7)


def prepare(unit, views, asm_folder, tone, most=8):
    """Crops and edge maps of the photographs that show the object best."""
    centre = unit['centre']
    options = []
    corners = np.array([unit['xyz'].min(axis=0), unit['xyz'].max(axis=0)])
    corners = np.array([[corners[i, 0], corners[j, 1], corners[k, 2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)])
    for k, view in enumerate(views):
        if view.get('drive') == 'n24' and (unit['family'] in MOVABLE or unit['family'].startswith('construction')):
            continue
        pose = np.array(view['pose'])
        d = np.linalg.norm(centre-pose[:3, 3])
        if not 2.5 < d < 40 or ((corners-pose[:3, 3]) @ pose[:3, 2]).min() < 1.5:
            continue
        uv, _ = project(np.vstack([corners, centre]), pose, view)
        lo, hi = uv.min(axis=0), uv.max(axis=0)
        if (uv[-1] < 40).any() or (uv[-1] > [1880, 1160]).any():
            continue
        inside = np.prod(np.minimum(hi, [1915, 1195])-np.maximum(lo, 4))/max(np.prod(hi-lo), 1)
        if inside < .75 or max(hi-lo) < 22:
            continue
        options.append((min(max(hi-lo), 500)*inside, k, d, lo, hi, np.arctan2(*(pose[:2, 3]-centre[:2]))))
    options.sort(key=lambda o: -o[0])
    chosen, bearings = [], []
    for o in options[:60]:
        if len(chosen) >= most:
            break
        # Spread the viewing directions: at most three photographs per 20 degrees.
        if sum(abs((o[5]-b+np.pi) % (2*np.pi)-np.pi) < np.radians(10) for b in bearings) >= 3:
            continue
        view = views[o[1]]
        pose, d = np.array(view['pose']), o[2]
        focal = lens(view)[0][0, 0]
        lo, hi = np.maximum(o[3], 0), np.minimum(o[4], [1919, 1199])
        scale = min(1., 340/max(hi-lo))
        reach = int(np.clip(np.ceil(REACH*focal/d*scale), 6, 60))
        margin = reach+4
        x0, y0 = lo-margin/scale
        w, h = (np.ceil((hi-lo)*scale)+2*margin).astype(int)
        box = (x0, y0, w, h)
        path, hood, _ = view_files(view)
        img = draw(unit['xyz'], unit['paint'], pose, view, box, scale)
        # Keep the edges the scene itself shows: nothing modelled stands in front.
        grid = np.stack(np.meshgrid(np.arange(w)/scale+x0, np.arange(h)/scale+y0), axis=2).astype('f')
        ids = cv2.remap(labels(asm_folder, view), grid, None, cv2.INTER_NEAREST, borderValue=0)
        seen = cv2.dilate((ids == unit['index']+1).astype('u1'), np.ones((5, 5), 'u1')) > 0
        drawn = img > 0
        if drawn.sum() < 40 or (seen & drawn).sum() < .6*drawn.sum():
            continue
        # Whatever hides part of the object also hides the edges of a moved or turned copy.
        cover, times = np.unique(ids[drawn & ~seen], return_counts=True)
        cover = cover[times > 12]
        clear = cv2.dilate(np.isin(ids, cover[cover > 0]).astype('u1'), np.ones((3, 3), 'u1')) == 0
        photo = cv2.imread(str(path))
        small = photo if scale > .7 else cv2.GaussianBlur(photo, (0, 0), .4/scale)
        crop = cv2.remap(small, grid, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        lab = cv2.cvtColor(crop.astype('f')/255, cv2.COLOR_BGR2Lab)
        shade = cv2.remap(hood, grid, None, cv2.INTER_NEAREST, borderValue=255)
        cos2, sin2 = response(lab)
        cos2[shade != 0] = sin2[shade != 0] = 0
        odds = likeness(lab, img, clear & (shade == 0))
        chosen.append(dict(view=view, pose=pose, box=box, scale=scale, reach=reach, cos2=cos2, sin2=sin2, odds=odds,
                           clear=clear, group=(view.get('drive', 'fns'), view['g'])))
        bearings.append(o[5])
    return chosen


def maps(shots, points, paint, tone):
    """Agreement with every photograph as a function of the pixel shift.

    Edges count above half of a good match, so a sign turned until only its post shows
    loses the evidence of its missing outline. The drawn area earns the log odds of the
    pixels it covers. Both are relative to the object as modelled.
    """
    out = []
    for s in shots:
        img = draw(points, paint, s['pose'], s['view'], s['box'], s['scale'])
        edge, c, d = outline(img, tone)
        edge &= s['clear']
        area = (img > 0) & s['clear']
        r = s['reach']
        s.setdefault('count', max(int(edge.sum()), 1))
        s.setdefault('area', max(int(area.sum()), 1))
        if edge.sum() < 25:
            out.append(None)
            continue
        inner = slice(r, -r)
        kc, kd = (np.where(edge, x, 0)[inner, inner].astype('f') for x in (c, d))
        lines = cv2.matchTemplate(s['cos2'], kc, cv2.TM_CCORR)+cv2.matchTemplate(s['sin2'], kd, cv2.TM_CCORR)
        cover = cv2.matchTemplate(s['odds'], area[inner, inner].astype('f'), cv2.TM_CCORR)
        out.append((lines-.08*edge.sum())/s['count']+.12*cover/s['area'])
    return out


def joint(shots, surfaces, anchor, offsets, base=(0, 0, 0)):
    """Mean agreement over the photographs for each 3-D offset."""
    total, weight = np.zeros(len(offsets)), 0
    start = anchor+np.asarray(base)
    for s, surface in zip(shots, surfaces):
        if surface is None:
            continue
        uv, _ = project(np.vstack([start, anchor+offsets]), s['pose'], s['view'])
        q = ((uv[1:]-uv[0])*s['scale']+s['reach']).astype('f')
        total += cv2.remap(surface, q[:, None, 0], q[:, None, 1], cv2.INTER_LINEAR, borderValue=-.2)[:, 0]
        weight += 1
    return total/max(weight, 1)


def grid(half, step, tall, rise):
    x = np.arange(-round(half/step), round(half/step)+1)*step
    z = np.arange(-round(tall/rise), round(tall/rise)+1)*rise
    return np.stack(np.meshgrid(x, x, z, indexing='ij'), axis=3).reshape(-1, 3)


WIDE, MID, FINE = grid(REACH, .05, .3, .06), grid(.06, .02, .06, .02), grid(.015, .005, .02, .01)
NEARBY = grid(.2, .04, .06, .03)


def shift(shots, surfaces, anchor):
    if not any(s is not None for s in surfaces):
        return np.zeros(3), np.nan, np.nan
    first = joint(shots, surfaces, anchor, WIDE)
    best = WIDE[first.argmax()]
    away = np.linalg.norm(WIDE[:, :2]-best[:2], axis=1) > .15
    rival = first[away].max()
    for step in (MID, FINE):
        s = joint(shots, surfaces, anchor, best+step)
        best = best+step[s.argmax()]
    return best, float(s.max()), float(rival)


def top(unit, points, offset):
    """The head of a tall lamp, whose arm is only a few pixels beside the whole pole."""
    use = unit['xyz'][:, 2] > unit['xyz'][:, 2].max()-1.1
    part = unit['xyz'][use]
    pick = np.random.default_rng(1).choice(len(part), 16000)
    return dict(unit, xyz=part[pick], paint=unit['paint'][use][pick], centre=(part.min(axis=0)+part.max(axis=0))/2), points[use][pick]


def fit(job):
    unit, truth = SHARED['items'][job], SHARED['truth'][job]
    views, asm_folder, tone = SHARED['views'], SHARED['asm'], SHARED['tone']
    shots = prepare(unit, views, asm_folder, tone)
    row = dict(unit=unit['unit'], assembly=unit['name'], family=unit['family'], group=unit['group'],
               x=round(float(unit['centre'][0]), 2), y=round(float(unit['centre'][1]), 2),
               views=len(shots), instants=len({s['group'] for s in shots}))
    if len(shots) < 2:
        return row
    angle, offset = truth if truth is not None else (0., np.zeros(3))
    points = turned(unit, angle, offset)
    anchor = unit['centre']+offset
    rows = maps(shots, points, unit['paint'], tone)
    best, score, rival = shift(shots, rows, anchor)
    turn, lead, split = 0., np.nan, np.nan
    facing = unit['facing']
    order = sorted({s['group'] for s in shots})
    half = np.array([order.index(s['group']) % 2 for s in shots])
    whole = (unit, shots, points, anchor, order, half, best)
    if facing and unit['family'] == 'lamp':
        unit, points = top(unit, points, offset)
        shots = prepare(unit, views, asm_folder, tone)
        anchor = unit['centre']+offset
        order = sorted({s['group'] for s in shots})
        half = np.array([order.index(s['group']) % 2 for s in shots])
        facing = len(shots) >= 2
    if facing:
        start = best

        def at(theta, sets):
            """Best agreement at one turn, with the shift free to follow, for each set of photographs."""
            moved = turned(dict(unit, xyz=points, origin=unit['origin']+offset), theta, start)
            surfaces = maps(shots, moved, unit['paint'], tone)
            found = []
            for use in sets:
                pick = np.flatnonzero(use)
                s = joint([shots[i] for i in pick], [surfaces[i] for i in pick], anchor+start, NEARBY)
                found.append((s.max(), start+NEARBY[s.argmax()]))
            return found
        sets = [np.ones(len(shots), bool)]
        if len(order) >= 4:
            sets += [half == 0, half == 1]
        angles = list(np.arange(-40, 41, 5.))
        curves = [at(a, sets) for a in angles]
        for width in (2., 1.):   # refine around the best turn of each set
            wanted = {float(np.clip(angles[int(np.argmax([c[i][0] for c in curves]))]+s*width, -44, 44))
                      for i in range(len(sets)) for s in (-1, 1)}
            for a in sorted(wanted-set(angles)):
                angles.append(a)
                curves.append(at(a, sets))
        value = np.array([[c[i][0] for i in range(len(sets))] for c in curves])
        k = value.argmax(axis=0)
        bearing = np.array(angles)
        turn, best = bearing[k[0]], curves[k[0]][0][1]
        lead = value[k[0], 0]-value[np.abs(bearing-turn) > 9, 0].max()
        if len(sets) == 3:
            split = abs(bearing[k[1]]-bearing[k[2]])
    if unit is not whole[0]:   # keep the position of the whole pole
        unit, shots, points, anchor, order, half, best = whole
    # The same shift fit on each half of the instants.
    halves = []
    if len(order) >= 4:
        moved = turned(dict(unit, xyz=points, origin=unit['origin']+offset), turn) if facing else points
        surfaces = maps(shots, moved, unit['paint'], tone)
        for h in (0, 1):
            keep = np.flatnonzero(half == h)
            halves.append(shift([shots[i] for i in keep], [surfaces[i] for i in keep], anchor)[0])
    row.update(dx=best[0], dy=best[1], dz=best[2], score=score, rival=rival, turn=turn if facing else np.nan,
               turn_lead=lead, turn_gap=split, edge_of_range=bool(np.abs(best[:2]).max() > REACH-.04 or abs(turn) > 38))
    if unit['axis'] is not None:
        across = np.array([-unit['axis'][1], unit['axis'][0]])
        row.update(across=float(best[:2] @ across), axis_x=float(unit['axis'][0]), axis_y=float(unit['axis'][1]), horizontal=abs(float(best[:2] @ across)))
        if halves:
            row['half_gap'] = abs(float((halves[0]-halves[1])[:2] @ across))
    else:
        row['horizontal'] = float(np.hypot(*best[:2]))
        if halves:
            row['half_gap'] = float(np.hypot(*(halves[0]-halves[1])[:2]))
    if truth is not None:
        row.update(true_dx=-offset[0], true_dy=-offset[1], true_dz=-offset[2], true_turn=-angle)
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--passes', type=Path, required=True, help='Folder with asm/ and material/')
    ap.add_argument('--triangles', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--jitter', type=int, help='Test: move and turn every object by known amounts, with this seed')
    ap.add_argument('--only', nargs='*', help='Families to measure')
    ap.add_argument('--jobs', type=int, default=28)
    opts = ap.parse_args()
    cv2.setNumThreads(1)   # before the fork: OpenCV's own threads would deadlock the workers
    views = load(opts.passes/'asm/rendered.json')
    prepare_grids(views)
    items, names, asm = units(opts.triangles)
    table = load(opts.passes/'asm/assemblies.json')
    where = {n: i for i, n in enumerate(table) if n}
    items = [u for u in items if u['name'] in where and (not opts.only or u['family'] in opts.only)]
    for u in items:
        u['index'] = where[u['name']]-1
    # Grey tone and tint per material; the empty background is unlike all of them.
    materials = {r['name']: r['base'] for r in load(opts.passes/'material/materials.json') if r}
    rgb = np.array([[0, 0, 0]]+[materials.get(n) or [.05, .05, .05] for n in names[1:]], 'f')
    code = np.where(rgb <= .0031308, 12.92*rgb, 1.055*np.maximum(rgb, 1e-9)**(1/2.4)-.055).astype('f')
    tone = cv2.cvtColor(code[None], cv2.COLOR_RGB2Lab)[0]
    tone[0] = [-120, 0, 0]
    truth = [None]*len(items)
    if opts.jitter is not None:
        rng = np.random.default_rng(opts.jitter)
        truth = [(float(rng.uniform(-15, 15)) if u['facing'] else 0.,
                  np.r_[rng.uniform(-.25, .25, 2), rng.uniform(-.1, .1)]) for u in items]
    SHARED.update(items=items, truth=truth, views=views, asm=opts.passes/'asm', tone=tone)
    with ProcessPoolExecutor(opts.jobs, mp_context=get_context('fork')) as pool:
        rows = list(pool.map(fit, range(len(items)), chunksize=2))
    rows.sort(key=lambda r: r['unit'])
    opts.output.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    name = 'objects.csv' if opts.jitter is None else f'objects_jitter{opts.jitter}.csv'
    with (opts.output/name).open('w', newline='') as file:
        writer = csv.DictWriter(file, fields)
        writer.writeheader()
        writer.writerows([{k: round(float(x), 4) if isinstance(x, (float, np.floating)) else x for k, x in r.items()} for r in rows])
    print(len(rows), 'units,', sum('score' in r for r in rows), 'fitted')


if __name__ == '__main__':
    main()
