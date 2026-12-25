"""Where the edge of the asphalt along concrete, gutters, gravel and lawns holds no sealer in July. Weeds, their shade and the edge itself are dark on the grey maps of
pavement_maps.py and look like sealer there; the colour photos tell them apart. Run it before pavement_sealer.py; it depends on the outlines of the surfaces only."""
import argparse
import json
import sys
import warnings
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT), str(ROOT/'scripts/measure')]

import cv2
import numpy as np
import shapely as sh
from scipy import ndimage
from scipy.spatial import cKDTree

import pavement_cracks as traced
from edge_ortho import hoods, july_views, project
from mcity.ground import surface

STEP, FAR, PHOTOS = .1, 9., 5                    # distance of the measured places along an edge, reach of the photos, metres; the nearest photos that are used
ACROSS = np.arange(-.12, .3601, .01)             # where the light is read, metres from the edge into the asphalt
ALONG = np.array([-.04, -.02, 0, .02, .04])      # mean along the edge
NEAR, BARE = (-.04, .11), .16                    # where the sealer of the edge would lie; asphalt that is the measure for dark
DARK, GREEN = .65, .05                           # sealer is darker than this share of the asphalt; plants are greener than the asphalt by this share of their light
LEAST, CROSSING = .015, .025                     # an edge with sealer is dark over more than this; a line of sealer that crosses the edge
SHORT = 3                                        # fewer places in a row than this say nothing


def edges(asphalt):
    """Places on the edges of the asphalt, the direction into it, and the number of the ring."""
    out = []
    for q in sh.get_parts(asphalt):
        for ring in (q.exterior, *q.interiors):
            n = int(ring.length/STEP)
            if n < 8:
                continue
            s = np.arange(n)*ring.length/n
            p, a, b = (sh.get_coordinates(sh.line_interpolate_point(ring, (s+d) % ring.length)) for d in (0, .05, -.05))
            t = (a-b)/np.maximum(np.linalg.norm(a-b, axis=1), 1e-9)[:, None]
            normal = np.c_[-t[:, 1], t[:, 0]]
            normal[~sh.contains_xy(q, *(p+.04*normal).T)] *= -1
            out.append((p, normal, np.full(n, len(out))))
    return [np.concatenate(q) for q in zip(*out)]


def profiles(places, normal, jobs):
    """Colour across the edge, linear: places, photos, ACROSS, (red, green, blue). nan: not seen."""
    height = surface()(places)
    views, lens = july_views(.8)
    hood = hoods(views)
    tree, best = cKDTree(places), defaultdict(list)
    for k, v in enumerate(views):
        pose = np.array(v['pose'])
        near = np.array(tree.query_ball_point(pose[:2, 3], FAR), int)
        if not len(near):
            continue
        uv, z = project(np.c_[places[near], height[near]], pose, *lens[v['cam']])
        good = (z > 1) & (uv > 8).all(1) & (uv < [1912, 1192]).all(1)
        if hood[v['cam']] is not None:
            u = uv[good].astype(int)
            good[good] = hood[v['cam']][u[:, 1], u[:, 0]] == 0
        for i, d in zip(near[good], np.linalg.norm(places[near[good]]-pose[:2, 3], axis=1)):
            best[i].append((d, k))
    todo = defaultdict(list)
    for i, found in best.items():
        for slot, (_, k) in enumerate(sorted(found)[:PHOTOS]):
            todo[k].append((i, slot))
    level = np.arange(256)/255
    level = np.where(level <= .04045, level/12.92, ((level+.055)/1.055)**2.4).astype('f')
    tangent = np.c_[-normal[:, 1], normal[:, 0]]

    def read(item):
        k, rows = item
        i, slot = np.array(rows).T
        at = places[i][:, None, None]+normal[i][:, None, None]*ACROSS[None, :, None, None]+tangent[i][:, None, None]*ALONG[None, None, :, None]
        xyz = np.concatenate([at, np.broadcast_to(height[i][:, None, None, None], (*at.shape[:3], 1))], 3)
        uv, _ = project(xyz.reshape(-1, 3), np.array(views[k]['pose']), *lens[views[k]['cam']])
        uv = uv.astype('f').reshape(len(i), -1, 2)
        photo = level[cv2.imread(views[k]['file'])]
        return i, slot, cv2.remap(photo, uv[..., 0], uv[..., 1], cv2.INTER_LINEAR).reshape(*at.shape[:3], 3).mean(2)[..., ::-1]
    out = np.full((len(places), PHOTOS, len(ACROSS), 3), np.nan, 'f')
    with ThreadPoolExecutor(jobs) as pool:
        for i, slot, colour in pool.map(read, todo.items()):
            out[i, slot] = colour
    print(len(places), 'places,', len(todo), 'photos', flush=True)
    return out


def dark_width(colour):
    """Width of what is dark and not green at the edge, metres; nan: not seen."""
    out = np.full(len(colour), np.nan)
    bare, near = ACROSS > BARE, (ACROSS > NEAR[0]) & (ACROSS < NEAR[1])
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        for i in range(0, len(colour), 2000):
            c = colour[i:i+2000]
            light = c @ np.array([.21, .72, .07], 'f')
            green = (2*c[..., 1]-c[..., 0]-c[..., 2])/(c.sum(-1)+1e-6)
            light = np.nanmedian(light/np.nanpercentile(light[..., bare], 60, axis=2)[..., None], 1)
            green = np.nanmedian(green-np.nanmedian(green[..., bare], 2)[..., None], 1)
            width = ((light < DARK) & (green < GREEN) & near).sum(1)*.01
            out[i:i+2000] = np.where(np.isnan(light).all(1), np.nan, width)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--jobs', type=int, default=3)
    ap.add_argument('--output', type=Path, default=ROOT/'layout/fitted/pavement_seams.json')
    opts = ap.parse_args()
    road, concrete, _ = traced.ground()
    places, normal, ring = edges(road.difference(concrete))
    cv2.setNumThreads(1)
    width = dark_width(profiles(places, normal, opts.jobs))
    lines = []
    for r in np.unique(ring):
        here = np.flatnonzero(ring == r)
        smooth = ndimage.median_filter(np.nan_to_num(width[here], nan=1), 5, mode='wrap')
        bare = (smooth < LEAST) & ~(width[here] > CROSSING) & ~np.isnan(width[here])
        for u, v, flag in traced.spans(bare):
            if flag and v-u >= SHORT:
                lines.append(traced.fewer(places[here[u:v]], .005).round(3).tolist())
    dump = lambda q: json.dumps(q, separators=(',', ':'))
    opts.output.write_text(dump({'frame': 'MAP metres. lines: stretches of the edge of the asphalt without sealer', 'source': 'scripts/measure/pavement_seams.py from the July photos'})[:-1]
                           + ',\n"lines": [\n'+',\n'.join(map(dump, lines))+']}\n')
    print(f'{len(lines)} stretches without sealer, {sum(sh.LineString(q).length for q in lines):.0f} of {len(places)*STEP:.0f} m; not seen {np.isnan(width).sum()*STEP:.0f} m')


if __name__ == '__main__':
    main()
