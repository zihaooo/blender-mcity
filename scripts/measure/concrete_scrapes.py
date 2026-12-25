"""Pale scrapes on the concrete of the town street and on the apron of the southern roundabout, read from close July photos.

Writes one picture for each place, layout/fitted/scrapes_street.jpg and scrapes_apron.jpg, with their places in scrapes.json; read by
components/roads/surface/look.py. 2 cm a pixel, row 0 = north. 128 = as light as the 10 cm around it, else the factor is value/128: the
average brightness of the place stays in pavement_tone.jpg. No light, shade or exposure is in it, because every photo is divided by its
own surroundings. Joints, paint, covers and shade are left even.
"""
import argparse
import json
from multiprocessing import get_context
from pathlib import Path
import sys
import warnings

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT), str(ROOT/'scripts/measure')]
from pavement_tone import GREY, LINEAR, S, seen   # noqa: E402

FITTED = ROOT/'layout/fitted'
CELL, TILE, RIM = .02, 4., .8              # metres; every tile is read with a rim
PLACES = dict(street=((-20., 95.), (96., 15.), ('segment_concrete',)), apron=((2., 18.4), (36.4, 36.4), ('roundabout_apron',)))
REACH, COARSE, PHOTOS = 7.5, .035, 7       # metres; a cell counts where the photo shows more than one pixel on so many metres; best photos
AROUND, SHADE, SHIFT = .25, .8, 4          # metres of the surroundings; darker parts than this share of them are shade; pixels a photo may be moved
GRAIN = .025, .075                         # mean excess over 5 cm at which a scrape begins and where it counts in full: the grain of plain concrete stays below
MOST = .35                                 # the lightest scrape in single photos (99.7 % lie below)
EVEN = .5                                  # metres over which the picture has the mean 1: the brightness of the place is in pavement_tone.jpg


def blur(value, some, metres):
    size = (0, 0), metres/CELL
    mass = cv2.GaussianBlur(some.astype('f4'), *size)
    return cv2.GaussianBlur(np.where(some, value, 0).astype('f4'), *size)/np.maximum(mass, 1e-4), mass


def against(light, some):
    """Light against its surroundings without scrapes and shade, minus 1; nan where too little is known around it."""
    clean = some
    for _ in range(3):
        base, mass = blur(light, clean, AROUND)
        ratio = light/np.maximum(base, 1e-5)
        clean = some & (ratio < 1.06) & (ratio > SHADE)
    # At the edge of a shadow the surroundings are mixed: there nothing is read.
    fine, _ = blur(light, some, .06)
    dark = cv2.dilate((some & (fine < SHADE*base)).astype('u1'), np.ones((25, 25), 'u1')) > 0
    return np.where(some & (mass > .25) & ~dark, ratio-1, np.nan)


def tile(job):
    """Median of the closest photos, moved onto each other, for one tile and its rim."""
    cv2.setNumThreads(1)
    warnings.simplefilter('ignore')
    x0, y0, free, z = job
    n = free.shape[0]
    x, y = np.meshgrid(x0+(np.arange(n)+.5)*CELL, y0+(np.arange(n)+.5)*CELL)
    middle = np.array([x0+n*CELL/2, y0+n*CELL/2])
    points = np.c_[x.ravel(), y.ravel(), z.ravel()]
    got = []
    for view in S['views']:
        d = middle-view['pose'][:2, 3]
        far = np.hypot(*d)
        if far > REACH or d @ view['pose'][:2, 2] < .4*far:
            continue
        uv, ok = seen(view, points)
        uv, ok = uv.reshape(n, n, 2), ok.reshape(n, n) & free
        step = np.minimum(np.linalg.norm(np.gradient(uv, axis=0), axis=2), np.linalg.norm(np.gradient(uv, axis=1), axis=2))/CELL
        ok &= step > 1/COARSE
        if ok.sum() > .15*free.sum():
            got.append((float(np.median(step[ok])*ok.sum()), view, uv, ok))
    layers = []
    for _, view, uv, ok in sorted(got, key=lambda q: -q[0])[:3*PHOTOS]:
        photo = cv2.imread(view['file'])
        light = LINEAR[photo] @ np.array(GREY, 'f4')
        light[cv2.dilate((photo.max(2) > 250).astype('u1'), np.ones((3, 3), 'u1')) > 0] = np.nan
        value = cv2.remap(light, np.float32(uv), None, cv2.INTER_LINEAR, borderValue=np.nan)
        some = ok & np.isfinite(value)
        if some.sum() < .15*free.sum():
            continue
        layers.append(against(np.nan_to_num(value), some))
    if not layers:
        return x0, y0, None, None
    first = np.nan_to_num(layers[0])
    placed = [layers[0]]
    window = cv2.createHanningWindow((n, n), cv2.CV_32F)
    for layer in layers[1:]:
        (dx, dy), sure = cv2.phaseCorrelate(np.float32(first), np.float32(np.nan_to_num(layer)), window)
        if max(abs(dx), abs(dy)) > SHIFT:
            dx = dy = 0.
        placed.append(cv2.warpAffine(np.float32(layer), np.float32([[1, 0, -dx], [0, 1, -dy]]), (n, n), flags=cv2.INTER_LINEAR, borderValue=np.nan))
    stack = np.array(placed)
    order = np.cumsum(np.isfinite(stack), 0)
    stack[order > PHOTOS] = np.nan                                       # the best photos of every cell
    count = np.isfinite(stack).sum(0)
    return x0, y0, np.where(count >= 2, np.nanmedian(stack, 0), np.nan), count


def ground(corner, size, names):
    """Cells of these surfaces free of paint and joints, and the height of the ground."""
    from ground_height import drawn
    wide, high = (round(s/CELL) for s in size)
    site = np.load(ROOT/'work/site.npz', allow_pickle=True)
    draw = lambda image, faces, value=1: [cv2.fillConvexPoly(image, c, value, shift=8) for c in ((faces-corner)/CELL*256-128).round().astype(np.int32)]
    near = lambda faces: ((faces.max(1) > corner) & (faces.min(1) < np.add(corner, size))).all(1)
    faces, label = site['xyz'][site['tri']][:, :, :2], site['names'][site['ids']].astype(str)
    mine, paint, other = (np.zeros((high, wide), 'u1') for _ in range(3))
    here = near(faces)
    draw(mine, faces[here & np.isin(label, names)])
    draw(paint, faces[here & (site['paint_ids'] >= 0)])
    with np.load(ROOT/'work/road_details.npz') as sheets:
        for k in sheets:
            if k.endswith('/points') and k.split('/')[0] in ('joint', 'crack'):
                p = sheets[k][..., :2]
                draw(other, p[near(p)])
    for c in json.loads((ROOT/'work/covers.json').read_text()):
        middle = ((np.array([c['x'], c['y']])-corner)/CELL).round().astype(int)
        cv2.circle(other, tuple(int(q) for q in middle), round((np.hypot(c['length'], c['width'])/2+.05)/CELL), 1, -1)
    grow = lambda image, metres: cv2.dilate(image, np.ones((2*round(metres/CELL)+1,)*2, 'u1')) > 0
    coarse = .5
    gx, gy = np.meshgrid(np.arange(corner[0], corner[0]+size[0]+coarse, coarse), np.arange(corner[1], corner[1]+size[1]+coarse, coarse))
    height = drawn(np.c_[gx.ravel(), gy.ravel()]).reshape(gx.shape)
    known = np.isfinite(height)
    height = np.where(known, height, np.nanmedian(height)).astype('f4')
    x, y = np.meshgrid((np.arange(wide)+.5)*CELL/coarse, (np.arange(high)+.5)*CELL/coarse)
    return (mine > 0) & ~grow(paint, .05) & ~grow(other, .03), cv2.remap(height, np.float32(x), np.float32(y), cv2.INTER_LINEAR)


def measure(name, jobs):
    corner, size, names = PLACES[name]
    free, z = ground(np.array(corner), np.array(size), names)
    n, rim = round(TILE/CELL), round(RIM/CELL)
    wide = [cv2.copyMakeBorder(a, rim, rim+n, rim, rim+n, cv2.BORDER_CONSTANT if k == 0 else cv2.BORDER_REPLICATE) for k, a in enumerate((free.astype('u1'), z))]
    work = []
    for j in range(0, free.shape[0], n):
        for i in range(0, free.shape[1], n):
            part = [a[j:j+n+2*rim, i:i+n+2*rim] for a in wide]
            if part[0].sum() > 200:
                work.append((corner[0]+(i-rim)*CELL, corner[1]+(j-rim)*CELL, part[0] > 0, part[1]))
    value, count = np.full(free.shape, np.nan, 'f4'), np.zeros(free.shape, 'u1')
    with get_context('fork').Pool(jobs) as pool:
        for x0, y0, got, seen_by in pool.imap(tile, work) if jobs > 1 else map(tile, work):
            if got is None:
                continue
            i, j = round((x0-corner[0])/CELL)+rim, round((y0-corner[1])/CELL)+rim
            part = value[j:j+n, i:i+n]
            part[:] = got[rim:rim+part.shape[0], rim:rim+part.shape[1]]
            count[j:j+n, i:i+n] = seen_by[rim:rim+part.shape[0], rim:rim+part.shape[1]]
    np.savez_compressed(ROOT/f'work/scrapes_{name}.npz', value=value, count=count, free=free)
    print(name, len(work), 'tiles;', round(float((free & np.isfinite(value)).sum()/free.sum()), 3), 'of the concrete read', flush=True)


def write(name, quality):
    """Only what is lighter than the grain of the concrete over a few centimetres is kept."""
    corner, size, _ = PLACES[name]
    with np.load(ROOT/f'work/scrapes_{name}.npz') as f:
        value, free = np.nan_to_num(f['value']), f['free']
    free = cv2.erode(free.astype('u1'), np.ones((5, 5), 'u1')) > 0        # paint and joints blur into the cells beside them
    border = np.zeros(free.shape, 'u1')                                  # beside the border of a lighter slab the surroundings are of two kinds
    for row in json.loads((ROOT/'layout/pavement_light_areas.json').read_text())['areas']:
        outline = np.int32(np.rint(((np.array(row['outline'])-corner)/CELL-.5)*256))
        cv2.polylines(border, [outline], True, 1, 2*round(3*AROUND/CELL)+1, shift=8)
    free &= border == 0
    fine, wide = (cv2.GaussianBlur(np.where(free, np.minimum(value, MOST), 0).astype('f4'), (0, 0), s) for s in (.6, 2.5))
    sure = np.clip((wide-GRAIN[0])/(GRAIN[1]-GRAIN[0]), 0, 1)             # soft ends: no outline is drawn
    scrape = np.where(free, np.maximum(fine, 0)*sure, 0)
    mean, mass = blur(scrape, free, EVEN)
    factor = np.where(free, (1+scrape)/(1+mean), 1)
    image = np.clip(np.rint(factor*128), 0, 255).astype('u1')
    image[[0, -1]] = image[:, [0, -1]] = 128
    cv2.imwrite(str(FITTED/f'scrapes_{name}.jpg'), image[::-1], [cv2.IMWRITE_JPEG_QUALITY, quality])
    some = free & (scrape > .05)
    return dict(corner=list(corner), size=list(size), share=round(float(some.sum()/free.sum()), 4), lighter=round(float(scrape[some].mean()), 3), mean=round(float(factor[free].mean()), 4))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--jobs', type=int, default=3)
    ap.add_argument('--quality', type=int, default=90)
    ap.add_argument('--only', choices=list(PLACES), help='read one place and write no picture')
    ap.add_argument('--write', action='store_true', help='only make the pictures again from work/scrapes_*.npz')
    opts = ap.parse_args()
    if not opts.write:
        from edge_ortho import hoods, july_views
        S['views'], S['lens'] = july_views(.35)
        S['hood'] = hoods(S['views'])
        for name in [opts.only] if opts.only else PLACES:
            measure(name, opts.jobs)
    if opts.only:
        return
    out = {name: write(name, opts.quality) for name in PLACES}
    (FITTED/'scrapes.json').write_text(json.dumps(dict(about='Written by scripts/measure/concrete_scrapes.py. corner, size: MAP metres; share: part of the '
                                                       'concrete with scrapes; lighter: their mean excess over the concrete around them', **out), indent=1)+'\n')
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
