"""Brightness of the level surfaces against the July photographs. For information only: it enters no score.

The colour check compares hue and saturation at equal luminance, so it cannot see a surface that is
too bright or too dark. Here every sunlit, level patch of a surface is divided by sunlit asphalt
within REACH pixels of it in the same photograph, in linear light. The model gets the same treatment
in renders of the same views, at the same pixels. Where there are too few such pairs, the ratio is
estimated from the two base colours and GLOSS, the light that every matt surface adds in the render.

The asphalt of the model may be wrong itself. Therefore the table repeats the comparison with the
concrete lane (`lane`) as reference, among patches with equally bright asphalt and the same angle
between view and sun. This also keeps the tone curve of the cameras out. A surface is marked when
photo and model differ by more than LIMIT against both references, and named 'unclear' when only one
of them says so. The median counts overexposed patches as brighter than all others.

The photographs get darker towards their edges: at six tenths of the half diagonal only .69 to .82 of
the light is left, depending on the camera. FALLOFF takes that out. It was measured on 86,000 blocks
of sunlit asphalt in the 675 July photographs, comparing only blocks in one row of one photograph.

Only photographs with a high sun can be used: at 19 degrees (24 November) the ratio of concrete to
asphalt changes from 1.05 to 2.0 with the direction of the view.

Inputs: the material, sun and assembly passes of one sample, the normal pass, and stills of the scene.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path

import cv2
import numpy as np

from material_check import CODES, KERNEL, LINEAR, UNSCORED, XYZ, homogeneous, load
from mcity.camera import render_to_photo, view_camera, view_files
from mcity.classes import family, having
from mcity.passes import labels
from mcity.review import stem

LIMIT, REACH, GLOSS = 1.3, 225, .035
PHOTOS, PAIRS = 5, 5    # least number of photographs for a line, and of pairs for the ratio of the render
SUN = 110               # compass bearing of the July sun, degrees
FALLOFF = {0: (-.498, -.464), 1: (-.943, -.199), 2: (-.767, -.401), 3: (-.801, -.342), 5: (-.502, -.141)}   # per camera: exp(a r² + b r⁴)


def bright(image):
    return LINEAR[image][:, :, ::-1] @ XYZ[1]


def falloff(cam, shape):
    """Share of the light that the lens of a July camera leaves at each pixel; r = 1 in the corners."""
    y, x = np.indices(shape, dtype='f')
    r2 = ((x-shape[1]/2)**2+(y-shape[0]/2)**2)/((shape[1]/2)**2+(shape[0]/2)**2)
    a, b = FALLOFF[cam]
    return np.exp(a*r2+b*r2**2)


def near(value, mask):
    size = 2*REACH+1
    total, count = (cv2.boxFilter(np.where(mask, v, 0).astype('f'), -1, (size, size), normalize=False, borderType=cv2.BORDER_CONSTANT)
                    for v in (value, np.ones_like(value)))
    return np.where(count > 2500, total/np.maximum(count, 1), np.nan)


def observe(job):
    """Rows of one photograph: assembly, material, share overexposed, ratio, asphalt, ratio of photo and render at the same pixels."""
    opts, table, ground, view = job
    cv2.setNumThreads(1)
    name = stem(view)+'.png'
    path, hood, _ = view_files(view)
    photo, mat, asm = cv2.imread(str(path)), labels(opts.passes/'material', view), labels(opts.passes/'asm', view)
    grid = view['cam'], view_camera(view)
    sun = render_to_photo(cv2.imread(str(next(d/name for d in opts.sun if (d/name).exists()))), *grid)[:, :, 0]
    up = render_to_photo(cv2.imread(str(opts.normal/name)), *grid).astype('f')[:, :, 0]/127.5-1
    asphalt = (mat == table.index('asphalt')) & np.isin(asm, ground) & (up > .97)
    if (asphalt & (sun > 0)).sum() < 3000:
        return []
    level = np.median(sun[asphalt & (sun > 0)])
    ok = homogeneous(mat, KERNEL) & homogeneous(asm) & (hood == 0) & (cv2.erode(sun, KERNEL) > .4*level) & (up > .95)
    images = [photo]
    for d in opts.renders:
        if (d/name).exists():
            still = cv2.imread(str(d/name))
            images.append(still if still.shape == photo.shape else render_to_photo(still, *grid))
            break
    light = [bright(i) for i in images]
    light[0] = light[0]/falloff(view['cam'], photo.shape[:2])
    clipped = [cv2.dilate((i.max(2) >= 250).astype('u1'), np.ones((3, 3), 'u1')) for i in images]
    beside = []
    for value in light:
        top = np.percentile(value[asphalt & ok], 70) if (asphalt & ok).any() else 0
        beside.append(near(value, asphalt & ok & (value > .65*top) & (value < 1.5*top)))
    y, x = np.nonzero(ok & np.isfinite(beside[0]))
    if not len(y):
        return []
    key = asm[y, x].astype(np.int64)*CODES+mat[y, x]
    order = np.argsort(key, kind='stable')
    rows = []
    for g in np.split(order, np.flatnonzero(np.diff(key[order]))+1):
        if len(g) < 150:
            continue
        at = y[g], x[g]
        ratio = [v[at]/b[at] for v, b in zip(light, beside)]
        lit = [r > .5*np.nanpercentile(r, 80) for r in ratio]       # not in a shadow that the model does not have
        pair = np.nan, np.nan
        if len(ratio) > 1:
            both = lit[0] & lit[1] & np.isfinite(ratio[1])
            if both.sum() >= 100 and clipped[1][at].mean() < .02:
                pair = np.median(ratio[0][both]), np.median(ratio[1][both])
        rows.append((key[g[0]]//CODES, key[g[0]] % CODES, clipped[0][at].mean(), np.median(ratio[0][lit[0]]), np.median(beside[0][at]), *pair))
    return rows


def against_lane(value, cell, use, lane):
    """Ratio of two groups of patches, taken within cells of equal asphalt and view direction."""
    parts, weights = [], []
    for c in np.intersect1d(cell[use], cell[lane]):
        a, b = value[use & (cell == c)], value[lane & (cell == c)]
        if len(a) >= 3 and len(b) >= 3:
            parts.append(np.median(a)/np.median(b))
            weights.append(min(len(a), len(b)))
    return np.average(parts, weights=weights) if parts else np.nan


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--passes', type=Path, required=True, help='Folder with material/ and asm/')
    ap.add_argument('--normal', type=Path, required=True)
    ap.add_argument('--sun', type=Path, nargs='+', required=True, help='Folders with the sun pass; views without one are left out')
    ap.add_argument('--renders', type=Path, nargs='*', default=[], help='Folders with stills of the same scene from these views')
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--jobs', type=int, default=5)
    opts = ap.parse_args()
    rows = load(opts.passes/'material/materials.json')
    table, names = [r['name'] if r else '' for r in rows], load(opts.passes/'asm/assemblies.json')
    base = np.array([np.dot(r['base'], XYZ[1]) if r and r['base'] else np.nan for r in rows])
    road = [i for i, n in enumerate(names) if n and family(n) in ('segment', 'intersection', 'highway', 'roundabout')]
    views = [v for v in load(opts.passes/'material/rendered.json')
             if v.get('drive', 'fns') == 'fns' and any((d/(stem(v)+'.png')).exists() for d in opts.sun)]
    with ProcessPoolExecutor(opts.jobs) as pool:
        found = list(pool.map(observe, [(opts, table, road, v) for v in views], chunksize=4))
    data = np.array([(k, *r) for k, part in enumerate(found) for r in part])
    opts.output.mkdir(parents=True, exist_ok=True)
    np.save(opts.output/'patches.npy', data)
    view, asm, mat = data[:, :3].astype(int).T
    share, ratio, asphalt, photo, still = data[:, 3:].T
    clear, instant = share < .02, np.array([v['g'] for v in views])[view]
    seen = np.where(clear, ratio, np.inf)
    look = np.array([np.degrees(np.arctan2(v['pose'][0][2], v['pose'][1][2])) for v in views])[view]
    code = 255*(1.055*asphalt**(1/2.4)-.055)
    cell = code//10*4+np.digitize(np.abs((look-SUN+180) % 360-180), [60, 120])
    lane = (mat == table.index('lane')) & clear
    paved = np.isin(asm, [i for i, n in enumerate(names) if n and family(n) in having('ground')])
    rng, groups = np.random.default_rng(0), []
    for m in np.unique(mat):
        if table[m] in UNSCORED or table[m] == 'asphalt':
            continue
        use = mat == m
        # One colour can lie on paving and on objects: a walk is not a footing.
        parts = [(table[m]+part, m, use & where) for part, where in ((' (paving)', paved), (' (objects)', ~paved))
                 if len(np.unique(view[use & where & clear])) >= PHOTOS]
        groups += parts if len(parts) == 2 else [(table[m], m, use)]
    out = []
    for name, m, use in groups:
        photos = len(np.unique(view[use & clear]))
        if photos < PHOTOS:
            continue
        middle = np.median(seen[use])
        shots = [seen[use & (instant == g)] for g in np.unique(instant[use])]
        draws = [np.median(np.concatenate([shots[i] for i in rng.integers(len(shots), size=len(shots))])) for _ in range(500)]
        low, high = np.sort(draws)[[12, 487]]
        pair = use & clear & np.isfinite(still)
        pairs = len(np.unique(view[pair]))
        guess = (base[m]+GLOSS)/(base[table.index('asphalt')]+GLOSS)
        model = np.median(still[pair]) if pairs >= PAIRS else guess
        times = np.median(still[pair]/photo[pair]) if pairs >= PAIRS else model/middle if np.isfinite(middle) else np.nan
        out.append(dict(surface=name, photos=photos, objects=len(np.unique(asm[use & clear])), overexposed=round(float((~clear[use]).mean()), 2),
                        photo=round(float(middle), 2), low=round(float(low), 2), high=round(float(high), 2), model=round(float(model), 2), pairs=pairs,
                        source='render' if pairs >= PAIRS else 'colour', times=times, lane=against_lane(ratio, cell, use & clear, lane)))
    control = next(r for r in out if r['surface'] == 'lane')
    for r in out:
        r['times_lane'] = r['model']/control['model']/r['lane'] if np.isfinite(r['lane']) else np.nan
        both = [r['times'], r['times_lane']]
        way = [0 if not np.isfinite(t) else 1 if t > LIMIT else -1 if t < 1/LIMIT else 0 for t in both]
        r['mark'] = 'overexposed' if not np.isfinite(r['photo']) else {2: 'too bright', -2: 'too dark'}.get(sum(way), 'unclear' if any(way) else '')
        for k in ('times', 'lane', 'times_lane'):
            r[k] = round(float(r[k]), 2) if np.isfinite(r[k]) else ''
    out.sort(key=lambda r: (r['surface'] != 'lane', -r['photos']))
    with (opts.output/'brightness.csv').open('w', newline='') as file:
        writer = csv.DictWriter(file, list(out[0]))
        writer.writeheader()
        writer.writerows(out)
    marked = [r['surface'] for r in out if r['mark'].startswith('too')]
    span = lambda r: f"{r['photo']} ({r['low']} to {r['high'] if np.isfinite(r['high']) else 'overexposed'})" if np.isfinite(r['photo']) else 'overexposed'
    text = ['# Brightness of level surfaces, for information only', '',
            f'{len(views)} July photographs, {int(np.isfinite(still).sum())} patches with a render of the same view. Sunlit asphalt beside the surface = 1.', '',
            f'Marked: photo and model differ by more than {LIMIT} times against asphalt and against the concrete lane. Unclear: against one of them only, or the lane cannot be compared. '
            'Overexposed: more than half of the patches are too bright for the camera.', '',
            '| Surface | Photos | Overexposed patches | Photo (95%) | Model | Render pairs | Model / photo | Photo, lane = 1 | Model / photo against the lane | Mark |', '|'+'---|'*10]
    for r in out:
        text.append(f"| {r['surface']}{' (control)' if r['surface'] == 'lane' else ''} | {r['photos']} | {r['overexposed']:.0%} | {span(r)} | "
                    f"{r['model']}{'' if r['source'] == 'render' else ' *'} | {r['pairs']} | {r['times']} | {r['lane']} | {r['times_lane']} | {r['mark']} |")
    text += ['', f'\\* estimated from the base colours, because fewer than {PAIRS} photographs have a render of the same view.', '',
             f"{len(marked)} of {len(out)} surfaces are marked: {', '.join(marked) or 'none'}."]
    (opts.output/'brightness.md').write_text('\n'.join(text)+'\n')
    print('\n'.join(text))


if __name__ == '__main__':
    main()
