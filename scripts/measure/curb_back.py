"""Rear edge of the curbs, from close photos of one drive: how far the grass, or the joint with the walk, lies behind or before the drawn edge.

.venv/bin/python scripts/measure/curb_back.py OUT.json [--drive n24] [--walk] [--jobs 8]

The photos are laid on the height of the curb top (work/site.npz), so that height must be right first (curb_section.py). Across the drawn edge the share of blue falls
from concrete to grass, in the sun and in the shade alike. A strip of dry grass or soil has nearly the colour of concrete, so the edge itself is where the light falls
halfway from the concrete to the grass, near that step. With --walk, the joint of curb and walk is a thin line, lighter or darker than both sides, that runs along
the curb for a metre. The place is read every 10 cm in every photo within reach. Each passage of the car gives one answer, the median of its photos. OUT: for each ring rows of station, shift in metres (positive: the real edge lies further from the road), passages, range between them.
The width of the curb stands in `curb` of layout/road_edges.json: width and top grow by the shift, so that the face stays."""
import argparse
import json
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import uniform_filter1d

import edge_ortho
from components.road.surface.edges import DATA, stations, trace
from components.road.surface.layout import outlines, surfaces
from edge_place import Top
import shapely as sh

REACH, EVERY = 6.5, 2                                         # farthest camera, m; every second station of 5 cm
ACROSS = np.arange(-.20, .30, .005)
SIDE = 16                                                      # samples on either side of the step that are compared: 8 cm
STEP, GAP = .022, 60                                           # least fall of the share of blue; instants between two passages
DROP = 1.25                                                    # least ratio of the light on concrete and grass
LINE, WITHIN = .035, .12                                       # least contrast of a joint with the walk; how far from the drawn edge it may lie, m


def lines():
    """Station, foot points and directions of all raised curb backs with a lawn behind them, with the height of the curb top."""
    base = surfaces()
    concrete = sh.union_all([v for k, v in base.items() if k.startswith(('curb', 'sidewalk'))])
    walk = sh.union_all([v for k, v in base.items() if k.startswith('sidewalk')])
    paved = sh.union_all([concrete, *(v for k, v in base.items() if k not in ('grass', 'island', 'mulch', 'bare_earth'))])
    out, top = [], Top()
    for name, line in outlines().items():
        if 'curb' not in DATA['rings'].get(name, {}) or OPTS.rings and name not in OPTS.rings:
            continue
        edge = trace(name, line)
        s = stations(line)[0]
        back, away = edge['back'], edge['away']/np.linalg.norm(edge['away'], axis=1)[:, None]
        behind = [sh.contains_xy(walk, *(back+t*away).T) for t in (.1, .3)] if OPTS.walk else [~sh.contains_xy(concrete if name.startswith(('median', 'refuge')) else paved, *(back+.1*away).T)]
        k = np.flatnonzero(edge['raised'] & np.all(behind, axis=0))[::EVERY]
        if len(k):
            z = np.concatenate([top(back[c]-.03*away[c]) for c in np.array_split(k, max(1, len(k)//200))])
            good = np.isfinite(z)
            out.append((name, s[k][good], back[k][good], away[k][good], z[good]))
    return out


def joint(near, light, g, far):
    """Place of the thin line between curb and walk: contrast of 15 mm against both sides, summed over a metre along the curb."""
    even = uniform_filter1d(light, 3, axis=1)
    sides = (np.roll(even, 7, 1)+np.roll(even, -7, 1))/2
    contrast = (even-sides)/np.maximum(sides, 60)
    contrast[light.max(1) > 745] = np.nan
    out = []
    use = np.flatnonzero(abs(ACROSS) <= WITHIN)
    for n, k in enumerate(near):
        same = (abs(near-k) <= 5) & (OWNER[near] == OWNER[k]) & (abs(AT[near]-AT[k]) < .6) & np.isfinite(contrast[:, 0])
        if same.sum() < 7:
            continue
        mean = contrast[same][:, use].mean(0)
        best = int(abs(mean).argmax())
        if abs(mean[best]) > LINE and 0 < best < len(use)-1:
            out.append((int(k), float(ACROSS[use[best]]), g, float(far[n])))
    return out


def read(i):
    view = VIEWS[i]
    eye = view['pose'][:3, 3]
    d = SPOTS-eye[:2]
    near = np.flatnonzero((np.hypot(*d.T) < REACH) & ((d*OUT).sum(1) > .35*np.hypot(*d.T)))      # seen from the street side
    if not len(near):
        return []
    points = SPOTS[near, None]+ACROSS[:, None]*OUT[near, None]
    uv, depth = edge_ortho.project(np.c_[points.reshape(-1, 2), np.repeat(HEIGHT[near], len(ACROSS))], view['pose'], *LENS[view['cam']])
    uv, depth = uv.reshape(len(near), -1, 2), depth.reshape(len(near), -1)
    ok = (depth > .5).all(1) & (uv > 12).all((1, 2)) & (uv < [1908, 1188]).all((1, 2))
    hood = HOODS[view['cam']]
    if hood is not None and ok.any():
        ok[ok] &= ~(hood[uv[ok][..., 1].astype(int), uv[ok][..., 0].astype(int)] > 0).any(1)
    if not ok.any():
        return []
    photo = cv2.imread(str(view['file'])).astype('f')
    band = np.stack([cv2.remap(photo[..., c], uv[ok][..., 0].astype('f'), uv[ok][..., 1].astype('f'), cv2.INTER_LINEAR) for c in range(3)], -1)
    light = band.sum(-1)
    if OPTS.walk:
        return joint(near[ok], light, view.get('g', 2*i), np.hypot(*d[near[ok]].T))
    share = band[..., 0]/np.maximum(light, 1)
    total = np.cumsum(np.pad(share, ((0, 0), (1, 0))), axis=1)
    at = np.arange(SIDE, len(ACROSS)-SIDE)
    fall = (total[:, at]-total[:, at-SIDE]-(total[:, at+SIDE]-total[:, at]))/SIDE
    best = fall.argmax(1)
    pick = np.arange(len(best))
    sharp = (fall[pick, best] > STEP) & (best > 0) & (best < len(at)-1) & (light.min(1) > 40) & (light.max(1) < 740)
    out = []
    even = uniform_filter1d(light, 3, axis=1)
    for k in np.flatnonzero(sharp):
        b = at[best[k]]
        inside, beyond = even[k, max(b-24, 0):b-6], even[k, b+6:b+26]
        if len(inside) < 8 or len(beyond) < 12:
            continue
        bright, dark = np.median(inside), np.median(beyond)
        if bright < DROP*dark:
            continue
        low = even[k] < np.sqrt(bright*dark)
        fell = [j for j in range(max(b-18, 1), min(b+5, len(ACROSS)-4)) if low[j:j+4].all() and not low[j-1]]
        if fell:
            out.append((int(near[ok][k]), float(ACROSS[fell[0]]), view.get('g', 2*i), float(np.hypot(*d[near[ok][k]]))))
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('out', type=Path)
    ap.add_argument('--drive', choices=('fns', 'n24'), default='fns')
    ap.add_argument('--walk', action='store_true', help='the joints with the walks instead of the edges at the grass')
    ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--rings', nargs='*', help='only these street curbs')
    opts = OPTS = ap.parse_args()
    cv2.setNumThreads(1)
    RINGS = lines()
    SPOTS, OUT, HEIGHT = (np.concatenate([r[k] for r in RINGS]) for k in (2, 3, 4))
    OWNER = np.concatenate([[k]*len(r[1]) for k, r in enumerate(RINGS)])
    AT = np.concatenate([r[1] for r in RINGS])
    VIEWS, LENS = edge_ortho.july_views(.3) if opts.drive == 'fns' else edge_ortho.november_views(.3)
    HOODS = edge_ortho.hoods(VIEWS)
    with Pool(opts.jobs) as pool:
        rows = np.array([r for part in pool.imap_unordered(read, range(len(VIEWS)), 40) for r in part])
        pool.close()
        pool.join()
    result = {}
    for k in np.unique(rows[:, 0]).astype(int):
        r = rows[rows[:, 0] == k]
        passage = np.floor(np.cumsum(np.r_[0, np.diff(np.sort(r[:, 2])) > GAP])).astype(int)
        r = r[np.argsort(r[:, 2])]
        answers = [np.median(r[passage == p, 1]) for p in np.unique(passage) if (passage == p).sum() >= 2]
        if answers:
            result.setdefault(RINGS[OWNER[k]][0], []).append([round(float(AT[k]), 2), round(float(np.median(answers)), 4), len(answers), round(float(np.ptp(answers)), 4)])
    opts.out.write_text(json.dumps(result))
    for name, r in result.items():
        r = np.array(r)
        print(name, len(r), 'places, median', f'{100*np.median(r[:, 1]):+.1f} cm, median size {100*np.median(abs(r[:, 1])):.1f}, passages differ by {100*np.median(r[r[:, 2] > 1, 3]) if (r[:, 2] > 1).any() else np.nan:.1f}')
