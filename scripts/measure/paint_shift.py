"""Is a marking in the wrong place, or is the ground below it at the wrong height? Measured in all photographs. It changes no layout file.

PYTHONPATH=src:. .venv/bin/python scripts/measure/paint_shift.py --box 18 130 26 150 --output work/paint_shift.json

Photo and model are both split into paint and pavement, on a strip across each painted line, at the height of the model. The threshold
lies between the paint and the pavement right beside it. The shift that leaves the least difference counts. Paint that looks too wide in
a bright photo is so on both sides and does no harm. Each photo asks for a move of the line on the ground:

    move = shift of the marking + height error x (distance / height of the camera), away from the camera

A misplaced marking asks for the same move on the map in every photo. A wrong height asks for a move towards each camera (ground too
high) or away from each camera (ground too low), so photos from opposite sides disagree. Both are solved together. A photo pose can be
off by a centimetre or two, so all photos of one passage share one error, and one passage alone is no proof.
"""
import argparse
from collections import defaultdict
import json
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np
import shapely as sh

import edge_ortho
from edge_place import Top
from components.road.marking.model import strokes

STEP = .5                                # metres between the strips along a line
ALONG = np.linspace(-.2, .2, 9)          # the parallel profiles whose median counts
FINE = .005                              # metres between the points of a profile
REACH = .50                              # metres looked at on each side of the paint
SLIP = 50                                # largest shift that is tried, in steps of FINE
FAR, COARSE = 16., .035                  # farthest photo, and the coarsest pixel across the line, in metres
V = {}


def load_views(gap, box):
    middle, wide = np.array([(box[0]+box[2])/2, (box[1]+box[3])/2]), np.hypot(box[2]-box[0], box[3]-box[1])/2+FAR
    for drive, load in (('fns', edge_ortho.july_views), ('n24', edge_ortho.november_views)):
        views, lens = load(gap)
        hood = edge_ortho.hoods(views)
        views = [v for v in views if np.linalg.norm(v['pose'][:2, 3]-middle) < wide]
        V[drive] = views, lens, hood


def moment(file):
    """A number that grows with time within one drive: ten a second in July."""
    import re
    found = re.search(r'fns_(\d+)_\d+/.*/(\d+)_\d\.png', file)
    return int(found[1])*10+int(found[2]) if found else int(re.findall(r'\d{12,}', file)[-1])/1e8 if re.findall(r'\d{12,}', file) else int(re.findall(r'\d+', Path(file).stem)[0])


def lines(box, only=()):
    """(name, colour, width, points, direction along, where along) of each painted line inside the box."""
    area = sh.box(*box)
    for name, colour, line, width, shape in strokes():
        if name.startswith(('stencils', 'blue_stencils', 'logo', 'black')) or width > .75 or not shape.intersects(area) or (only and not name.startswith(tuple(only))):
            continue
        length = line.length
        s = np.arange(.25, length-.2, STEP) if length > .8 else np.array([length/2])
        at = lambda t: sh.get_coordinates(sh.line_interpolate_point(line, np.clip(t, 0, length)))
        p, along = at(s), at(s+.15)-at(s-.15)
        along /= np.linalg.norm(along, axis=1)[:, None]
        ok = sh.contains_xy(area, *p.T) & sh.contains_xy(shape.buffer(.01), *p.T)
        if ok.any():
            yield name, colour, width, p[ok], along[ok], s[ok]


def compare(y, x, model, size):
    """Photo and model in black and white: (shift that leaves the least difference, that difference, difference at no shift, contrast) or None."""
    dark, ink = np.quantile(y[model < .5], .4), model > .5
    noise = 1.48*np.median(np.abs(y[model < .5]-dark))
    near = np.convolve(ink, np.ones(2*int(.12/FINE)+1), 'same') > 0
    light = np.quantile(y[near], 1-.45*ink.sum()/near.sum())
    if light-dark < max(7., 3.5*noise):
        return None
    photo = np.clip(2*(y-dark)/(light-dark)-.5, 0, 1)
    soft = cv2.GaussianBlur(ink.astype('f')[None], (0, 0), max(1., .5*size/FINE))[0]
    inner = slice(SLIP, len(x)-SLIP)
    miss = np.array([np.abs(photo[inner]-soft[SLIP-k:len(x)-SLIP-k]).sum() for k in range(-SLIP, SLIP+1)])*FINE
    k = int(miss.argmin())
    if not 2 < k < 2*SLIP-2 or miss[k] > .55*ink.sum()*FINE:
        return None
    bend = miss[k-2]+miss[k+2]-2*miss[k]
    return (k-SLIP+np.clip((miss[k-2]-miss[k+2])/max(bend, 1e-9), -1, 1))*FINE, miss[k], miss[SLIP], (light-dark)/max(dark, 1)


def photo(job):
    drive, i, places = job
    cv2.setNumThreads(1)
    views, lens, hoods = V[drive]
    v, image, found = views[i], None, []
    c, hood = v['pose'][:3, 3], hoods[v['cam']]
    for n, q, along, model, z, yellow in places:
        away = (q-c[:2])/(c[2]-z)
        out = np.array([-along[1], along[0]])
        x = (np.arange(len(model))-len(model)//2)*FINE
        p = q+x[:, None, None]*out+ALONG[None, :, None]*along
        uv, deep = edge_ortho.project(np.c_[p.reshape(-1, 2), np.full(p[..., 0].size, z)], v['pose'], *lens[v['cam']])
        uv, deep = uv.reshape(*p.shape).astype('f'), deep.reshape(p.shape[:2])
        if not ((uv > 3) & (uv < [1915, 1195])).all() or (deep < .8).any():
            continue
        if hood is not None and np.asarray(hood)[uv[..., 1].astype(int), uv[..., 0].astype(int)].any():
            continue
        size = FINE*len(x)/max(np.linalg.norm(uv[-1, 4]-uv[0, 4]), 1e-6)
        if size > COARSE:
            continue
        if image is None:
            image = cv2.imread(str(v['file']))
            if image is None:
                return found
        colour = cv2.remap(image, uv[..., 0], uv[..., 1], cv2.INTER_LINEAR).astype('f') @ np.array([-.7, .6, .7] if yellow else [.1, .45, .45], 'f')
        r = compare(np.median(colour, 1), x, model, size)
        if r:
            found.append((n, *map(float, r), float(size), *map(float, away), drive, v['cam'], moment(str(v['file'])), str(v['file'])))
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--box', type=float, nargs=4, required=True)
    ap.add_argument('--lines', nargs='*', default=[], help='only names that start with these, such as yellow/12')
    ap.add_argument('--gap', type=float, default=.5, help='least travel between two used instants, metres')
    ap.add_argument('--processes', type=int, default=8)
    ap.add_argument('--move', type=float, default=0., help='test: the model is moved this far across each line, metres')
    ap.add_argument('--lift', type=float, default=0., help='test: the model is lifted by this height, metres')
    ap.add_argument('--output', type=Path, required=True)
    opts = ap.parse_args()
    top, places, about = Top(), [], []
    all_paint = sh.union_all([shape for name, _, _, _, shape in strokes() if not name.startswith('black') and shape.intersects(sh.box(*opts.box).buffer(1))])
    sh.prepare(all_paint)
    for name, colour, width, p, along, s in lines(opts.box, opts.lines):
        z = top(p)
        for j in np.flatnonzero(np.isfinite(z)):
            x = (np.arange(2*int((width/2+REACH)/FINE)+1)-int((width/2+REACH)/FINE))*FINE
            model = sh.contains_xy(all_paint, *(p[j]+x[:, None]*[-along[j][1], along[j][0]]).T).astype('f')
            if .03 < model.sum()*FINE < .6*FINE*len(x):
                about.append([name, float(s[j]), *p[j].round(4).tolist(), *along[j].round(5).tolist(), float(z[j]), width])
                places.append((len(places), p[j]+opts.move*np.array([-along[j][1], along[j][0]]), along[j], model, float(z[j])+opts.lift, 'yellow' in colour))
    print(len(places), 'strips on', len({a[0] for a in about}), 'lines', flush=True)
    load_views(opts.gap, opts.box)
    xy = np.array([p[1] for p in places])
    jobs = []
    for drive, (views, _, _) in V.items():
        for i, v in enumerate(views):
            d = xy-v['pose'][:2, 3]
            near = np.flatnonzero((np.linalg.norm(d, axis=1) < FAR) & (d @ v['pose'][:2, 2] > 0))
            if len(near):
                jobs.append((drive, i, [places[k] for k in near]))
    print(len(jobs), 'photos', flush=True)
    with get_context('fork').Pool(opts.processes) as pool:
        rows = [r for part in pool.imap_unordered(photo, jobs, chunksize=4) for r in part]
        pool.close()
        pool.join()
    opts.output.write_text(json.dumps(dict(places=about, rows=rows)))
    print(len(rows), 'readings in', opts.output)


if __name__ == '__main__':
    main()
