"""Height of the broken stone at the south drain, from pairs of photos of one pass. Writes layout/fitted/riprap_top.json.

.venv/bin/python scripts/measure/riprap_top.py [--output FILE] [--threads N]

Two photos of one camera, 0.8 to 2.2 m apart across the view, are turned so that equal points lie in the same row, and matched densely. Every
pass gives points; each cell of 5 cm counts them in steps of 2 cm, at most 40 per pass and step, and takes the height with most votes. July
decides. November fills what July does not see, and the ground behind the bank, where July reads the cloth of the fence. The map lies in the
frame of layout/riprap.json: rows across the ditch towards the fence, columns from behind the pipe to the road. About 12 minutes with two threads.
"""
import argparse
import json
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import generic_filter

from edge_ortho import july_views, november_views, project
from mcity import ROOT

PLAN = json.loads((ROOT/'layout/riprap.json').read_text())
CELL, STEP, LOW, HIGH = .05, .02, -2.95, -1.8
FOCAL, NEAR, FAR = 1500., 6.5, 24.
ALONG, ACROSS = PLAN['map']['along'], PLAN['map']['across']


def pairs(rows):
    """Photos of one camera that follow each other, with the ditch across the view."""
    middle = np.array(PLAN['middle'])
    last = {}
    for v in rows:
        centre = v['pose'][:3, 3]
        look = middle-centre
        far = np.linalg.norm(look)
        if far > 17 or far < 6 or v['cam'] in (0, 5):
            continue
        for w in last.get(v['cam'], []):
            base = centre-w['pose'][:3, 3]
            across = np.linalg.norm(np.cross(base, look/far))
            if .8 < across < 2.2 and across > .45*np.linalg.norm(base):
                yield w, v
        last[v['cam']] = [*last.get(v['cam'], []), v][-6:]


def points(first, second, lens):
    """MAP points where two photos agree."""
    k = lens[first['cam']]
    base = second['pose'][:3, 3]-first['pose'][:3, 3]
    if base @ first['pose'][:3, 0] < 0:
        first, second, base = second, first, -base
    x = base/np.linalg.norm(base)
    z = np.array(PLAN['middle'])-first['pose'][:3, 3]
    z -= (z @ x)*x
    z /= np.linalg.norm(z)
    axes = np.stack([x, np.cross(z, x), z])
    corner = np.array([place(s, d) for s in ALONG for d in ACROSS])
    corner = np.concatenate([np.c_[corner, np.full(4, h)] for h in (LOW, HIGH)])-first['pose'][:3, 3]
    c = corner @ axes.T
    c = c[c[:, 2] > 1]
    u, v = (FOCAL*c[:, i]/c[:, 2] for i in (0, 1))
    left, top = max(u.min(), -1500), max(v.min(), -700)
    size = int(min(u.max(), 1500)-left), int(min(v.max(), 900)-top)
    if min(size) < 60:
        return np.zeros((0, 3))
    ray = np.stack([*np.meshgrid((np.arange(size[0])+left)/FOCAL, (np.arange(size[1])+top)/FOCAL), np.ones(size[::-1])], -1)
    grey = []
    for view in (first, second):
        uv, depth = project(view['pose'][:3, 3]+(ray.reshape(-1, 3) @ axes)*10, view['pose'], *k)
        uv[depth <= .1] = -1e4
        uv = uv.reshape(*size[::-1], 2).astype('f')
        image = cv2.remap(cv2.imread(view['file']), uv[..., 0], uv[..., 1], cv2.INTER_CUBIC)
        grey.append(cv2.createCLAHE(3., (8, 8)).apply(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)))
        if view is first:
            seen = ((uv > 5) & (uv < [1915, 1195])).all(-1)
    reach = FOCAL*np.linalg.norm(base)
    low, count = int(reach/FAR), int(np.ceil((reach/NEAR-int(reach/FAR))/16)*16)
    pad = low+count
    grey = [cv2.copyMakeBorder(g, 0, 0, pad, 0, cv2.BORDER_CONSTANT) for g in grey]
    match = cv2.StereoSGBM_create(low, count, 5, 8*25, 32*25, 1, 63, 8, 80, 2, cv2.STEREO_SGBM_MODE_SGBM_3WAY)
    shift = match.compute(*grey)[:, pad:]/16.
    good = (shift > low) & seen
    return first['pose'][:3, 3]+(ray[good]*(reach/shift[good])[:, None]) @ axes


def frame():
    along = np.array(PLAN['along'])/np.linalg.norm(PLAN['along'])
    return np.array(PLAN['origin']), along, np.array([along[1], -along[0]])


def place(s, d):
    origin, along, across = frame()
    return origin+s*along+d*across


def passes(rows):
    """Photos near the ditch, one list for each camera and each time the car came by."""
    found, last = {}, {}
    for i, v in enumerate(rows):
        if np.linalg.norm(v['pose'][:3, 3]-PLAN['middle']) < 17:
            run = found.setdefault(v['cam'], [[]])
            if run[-1] and i-last[v['cam']] > 120:              # more than 20 places left out: the car was away
                run.append([])
            run[-1].append(v)
            last[v['cam']] = i
    return [r for runs in found.values() for r in runs if len(r) > 1]


def votes(job):
    """Votes of one pass for every cell and height."""
    rows, lens = job
    cv2.setNumThreads(1)
    shape = [round((b-a)/c) for (a, b), c in ((ACROSS, CELL), (ALONG, CELL), ((LOW, HIGH), STEP))]
    count = np.zeros(shape, 'f')
    origin, along, across = frame()
    for first, second in pairs(rows):
        p = points(first, second, lens)
        at = np.stack([((p[:, :2]-origin) @ across-ACROSS[0])/CELL, ((p[:, :2]-origin) @ along-ALONG[0])/CELL, (p[:, 2]-LOW)/STEP], 1)
        at = at[((at >= 0) & (at < shape)).all(1)].astype(int)
        np.add.at(count, tuple(at.T), 1)
    return np.minimum(count, 40)


def height(count):
    """Height with most votes, without lonely cells."""
    wide = sum(w*np.roll(count, k, 2) for k, w in ((0, 1.), (1, .7), (-1, .7), (2, .3), (-2, .3)))
    top = LOW+STEP*(wide.argmax(2)+.5)
    top[wide.max(2) < 20] = np.nan

    def middle(a):
        return np.median(a[np.isfinite(a)]) if np.isfinite(a).sum() > 7 else np.nan
    return np.where(abs(top-generic_filter(top, middle, size=7)) < .09, top, np.nan)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--output', type=Path, default=ROOT/'layout/fitted/riprap_top.json')
    ap.add_argument('--threads', type=int, default=2)
    opts = ap.parse_args()
    top = {}
    for name, source in (('July', july_views), ('November', november_views)):
        rows, lens = source(.4)
        jobs = [(run, lens) for run in passes(rows)]
        with Pool(opts.threads) as pool:
            top[name] = height(sum(pool.imap_unordered(votes, jobs)))
        print(name, f'{len(jobs)} passes, {np.isfinite(top[name]).mean():.0%} of the map seen', flush=True)
    d = np.arange(ACROSS[0], ACROSS[1]-CELL/2, CELL)+CELL/2
    s = np.arange(ALONG[0], ALONG[1]-CELL/2, CELL)+CELL/2
    behind = d[:, None] > np.interp(s, *np.transpose(PLAN['crest']))
    both = top['November']-top['July']
    print(f'November minus July: median {np.nanmedian(both[~behind])*100:.1f} cm, spread {np.nanpercentile(both[~behind], 84)*50-np.nanpercentile(both[~behind], 16)*50:.1f} cm')
    low, high = PLAN['behind_bank']
    ground = np.where((top['November'] > low) & (top['November'] < high), top['November'], np.nan)
    best = np.where(behind, ground, np.where(np.isfinite(top['July']), top['July'], top['November']))
    # Cells of 10 cm, in millimetres
    h, w = (n//2*2 for n in best.shape)
    four = best[:h, :w].reshape(h//2, 2, w//2, 2).swapaxes(1, 2).reshape(h//2, w//2, 4)
    known = np.isfinite(four).sum(2) > 1
    mm = np.full(known.shape, None)
    mm[known] = np.rint(np.nanmedian(four[known], 1)*1000).astype(int)
    rows = ',\n'.join(json.dumps(r, separators=(',', ':')) for r in mm.tolist())
    opts.output.write_text('{"note": "Written by scripts/measure/riprap_top.py: height of what is seen, mm; null: not seen. Rows across, columns along, '
                           f'see layout/riprap.json", "cell": {CELL*2:g}, "along": {ALONG[0]}, "across": {ACROSS[0]}, "rows": [\n{rows}\n]}}\n')


if __name__ == '__main__':
    main()
