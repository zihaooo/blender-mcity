"""Height of the ground beside the road, measured where photos taken from many places agree.

A patch of 1.6 x 0.4 m, long side along the drive, is projected into the photos at trial heights.
At the true height all photos show the same texture. The mean along the drive is taken out of every
row of the patch, so lines that run with the road cannot match at a wrong height. Each drive is
measured on its own; readings are heights above the surface as the present mesh draws it.

.venv/bin/python scripts/measure/ground_height.py --output work/ground_height.json            whole site
.venv/bin/python scripts/measure/ground_height.py --output F.json --edge 0.5                  on the pavement, 0.5 m inside its edge
.venv/bin/python scripts/measure/ground_height.py --output F.json --box -42 4 -33 60          one area
.venv/bin/python scripts/measure/ground_height.py --output F.json --points P.json             listed [x, y]
.venv/bin/python scripts/measure/ground_height.py --output F.json --refine work/ground_height.json    four times denser around errors

Output: rows [x, y, surface, drawn height, November dz, sharpness, photos, July dz, sharpness, photos, correction],
the last being the value of layout/fitted/ground_corrections.json in the mesh that was measured. Build the mesh first.
A reading counts when its sharpness is above 0.13 and it is not at the end of the trial range.
"""
import argparse
import json
import time
from collections import defaultdict
from multiprocessing import get_context
from pathlib import Path

import cv2
import matplotlib.tri as mt
import numpy as np
import shapely as sh
from scipy.spatial import cKDTree

import edge_ortho
from components.roads.sidewalk.profile import height
from components.roads.surface.layout import surfaces
from mcity import BACKBONE, WORK
from mcity.ground import corrections

ALONG, ACROSS = np.arange(-.8, .801, .025), np.arange(-.2, .201, .025)
TRIAL = np.arange(-.5, .501, .0125)
RADIUS, PHOTOS, TILE = 20, 36, 6
PAVED = ('segment', 'highway', 'pad_', 'intersection', 'roundabout', 'crossing', 'bridge', 'curb')
V = {}


def drawn(points):
    """Height of the drawn ground mesh, lifts included."""
    site = np.load(WORK/'site.npz')
    xy, tri = site['xyz'][:, :2], site['tri']
    data = {k: site[k] for k in ('ramp', 'path', 'tall', 'rim') if k in site}
    lift = site['delta'][:, None]*np.ones(3)
    top = site['xyz'][tri, 2]+height(data, lift, tri)
    centre = xy[tri].mean(1)
    out = np.full(len(points), np.nan)
    cell = np.floor(points/20).astype(int)
    for c in np.unique(cell, axis=0):
        mine = np.flatnonzero((cell == c).all(1))
        near = np.flatnonzero(np.abs(centre-(c+.5)*20).max(1) < 16)
        used, index = np.unique(tri[near], return_inverse=True)
        mesh = mt.Triangulation(*xy[used].T, index.reshape(-1, 3))
        face = mesh.get_trifinder()(*points[mine].T)
        ok = face >= 0
        a, b, d = (xy[tri[near[face[ok]], k]] for k in range(3))
        p = points[mine[ok]]
        cross = lambda s, t: s[:, 0]*t[:, 1]-s[:, 1]*t[:, 0]
        w = np.stack([cross(b-p, d-p), cross(d-p, a-p), cross(a-p, b-p)], 1)/cross(b-a, d-a)[:, None]
        out[mine[ok]] = (w*top[near[face[ok]]]).sum(1)
    return out


def sample(im, v, lens, points, z, along, across):
    """Grey patch at every trial height, each row freed from its mean, or None when it leaves the photo."""
    flat = (points+ACROSS[:, None, None]*across+ALONG[None, :, None]*along).reshape(-1, 2)
    shape = len(ACROSS), len(ALONG)
    rows = []
    for dz in TRIAL:
        uv, depth = edge_ortho.project(np.c_[flat, np.full(len(flat), z+dz)], v['pose'], *lens[v['cam']])
        if depth.min() < .5 or uv.min() < 3 or uv[:, 0].max() > 1915 or uv[:, 1].max() > 1195:
            return None
        uv = uv.astype('f').reshape(*shape, 2)
        p = cv2.remap(im, uv[..., 0], uv[..., 1], cv2.INTER_LINEAR).astype('f')
        p -= cv2.GaussianBlur(p, (0, 0), 6, sigmaY=.01)
        p -= p.mean(1, keepdims=True)
        s = p.std(1, keepdims=True)
        p /= np.maximum(s, .35*s.max()+1e-3)
        rows.append(((p-p.mean())/(p.std()+.05)).ravel())
    return np.stack(rows)


def agreement(stack):
    """Trial height with the best agreement between the photos, and how far it stands out."""
    if len(stack) < 4:
        return [None, 0., len(stack)]
    t = np.stack(stack, 1)
    c = np.einsum('zip,zjp->zij', t, t, optimize=True)/t.shape[2]
    a, b = np.triu_indices(t.shape[1], 1)
    best = np.sort(c[:, a, b], 1)[:, -max(3, int(len(a)*.4)):].mean(1)
    k = best.argmax()
    return [round(float(TRIAL[k]), 4), round(float(best[k]-np.median(best)), 3), t.shape[1]]


def tile(job):
    cv2.setNumThreads(1)
    points, z, along = job
    out = [[] for _ in points]
    for drive in ('november', 'july'):
        views, lens, at, axis = V[drive]
        wanted = defaultdict(list)
        for i, q in enumerate(points):
            d = q-at[:, :2]
            r = (d**2).sum(1)
            ahead = np.flatnonzero((r < RADIUS**2) & ((d*axis).sum(1) > 1))
            ahead = ahead[np.argsort(r[ahead])]
            sector = np.round(np.degrees(np.arctan2(d[ahead, 1], d[ahead, 0]))/6)
            pick = [k for s in np.unique(sector) for k in ahead[sector == s][:3]]
            for k in sorted(pick, key=lambda k: r[k])[:PHOTOS]:
                wanted[k].append(i)
        stacks = [[] for _ in points]
        for k in sorted(wanted):
            im = cv2.GaussianBlur(cv2.imread(views[k]['file'], 0), (3, 3), 0)
            for i in wanted[k]:
                u = along[i]
                got = sample(im, views[k], lens, points[i], z[i], u, np.array([u[1], -u[0]]))
                if got is not None:
                    stacks[i].append(got)
        for i, s in enumerate(stacks):
            out[i] += agreement(s)
    return out


def lattice(box, reach, track, solid):
    """Points off the pavement, one per 3 m², so that every metre across the road is covered."""
    x, y = np.meshgrid(np.arange(np.ceil(box[0]), box[2]+.1), np.arange(np.ceil(box[1]), box[3]+.1))
    use = ((x+2*y) % 3 == 0)
    q = np.c_[x[use], y[use]]
    q = q[track.query(q)[0] < reach]
    return q[~sh.contains_xy(solid.buffer(.15), *q.T)]


def edge(shape, inside, track, reach, step=2.):
    """Points on the pavement along its edge."""
    q = np.concatenate([[r.interpolate(t).coords[0] for t in np.arange(0, r.length, step)]
                        for p in sh.get_parts(shape.buffer(-inside)) for r in (p.exterior, *p.interiors) if r.length > 6])
    return q[track.query(q)[0] < reach]


def error(row):
    """Height error of one place against the ground without corrections, and its uncertainty.
    The mean of both drives where they agree within 4 cm, else a single sharp reading."""
    a, b = (v if v is not None and g > .13 and abs(v) < .48 else None for v, g in ((row[4], row[5]), (row[7], row[8])))
    if a is not None and b is not None:
        return ((a+b)/2+row[10], .015) if abs(a-b) <= .04 else None
    if a is None and b is None:
        return None
    return (a+row[10], .03 if row[5] > .2 else .05) if b is None else (b+row[10], .03 if row[8] > .2 else .05)


def around(rows, solid, limit=.05, reach=1.6):
    """Places every 0.75 m² around readings that are off, without the places read already."""
    seen = np.array([r[:2] for r in rows])
    wrong = np.array([r[:2] for r in rows if (e := error(r)) and abs(e[0]-r[10]) > limit])
    k = np.arange(-4, 5)
    q = np.round(np.concatenate([wrong*2+[i, j] for i in k for j in k]))
    q = np.unique(q[(q[:, 0]+2*q[:, 1]) % 3 == 0], axis=0)/2
    q = q[(cKDTree(wrong).query(q)[0] < reach) & (cKDTree(seen).query(q)[0] > .3)]
    return q[~sh.contains_xy(solid.buffer(.1), *q.T)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--box', type=float, nargs=4, default=(-72, -60, 204, 384), help='x0 y0 x1 y1')
    ap.add_argument('--points', type=Path, help='JSON list of [x, y], in place of the lattice')
    ap.add_argument('--edge', type=float, help='on the pavement, this far inside its edge, metres')
    ap.add_argument('--refine', type=Path, nargs='+', help='earlier output: read more places around its errors')
    ap.add_argument('--reach', type=float, default=9, help='largest distance from the July drive, metres')
    ap.add_argument('--jobs', type=int, default=16)
    opts = ap.parse_args()
    poses = np.load(BACKBONE/'sfm_full.npz')['world_from_cam0']
    track, heading = cKDTree(poses[:, :2, 3]), poses[:, :2, 2]
    layers = {k: s for k, s in surfaces().items() if not s.is_empty}
    solid = sh.union_all([s for k, s in layers.items() if k.startswith(PAVED)])
    if opts.points:
        q = np.array(json.loads(opts.points.read_text()), float)
    elif opts.edge:
        road = sh.union_all([s for k, s in layers.items() if k.startswith(PAVED) and not k.startswith(('curb', 'crossing'))])
        q = edge(road, opts.edge, track, opts.reach)
    elif opts.refine:
        q = around([r for f in opts.refine for r in json.loads(f.read_text())], solid)
    else:
        q = lattice(opts.box, opts.reach, track, solid)
    kind = np.full(len(q), 'grass', dtype=object)
    for name, shape in layers.items():
        kind[sh.contains_xy(shape, *q.T)] = name
    z, now = drawn(q), corrections()(q[:, ::-1])
    q, kind, now, z = (a[np.isfinite(z)] for a in (q, kind, now, z))
    u = heading[track.query(q)[1]]
    u /= np.linalg.norm(u, axis=1)[:, None]
    for drive, load in (('november', edge_ortho.november_views), ('july', edge_ortho.july_views)):
        views, lens = load(.7)
        V[drive] = views, lens, np.array([v['pose'][:3, 3] for v in views]), np.array([v['pose'][:2, 2] for v in views])
    cell = np.floor(q/TILE).astype(int)
    tiles = [np.flatnonzero((cell == c).all(1)) for c in np.unique(cell, axis=0)]
    np.random.default_rng(0).shuffle(tiles)
    print(len(q), 'points in', len(tiles), 'tiles', flush=True)
    start, rows = time.time(), []
    with get_context('fork').Pool(opts.jobs) as pool:
        for n, (mine, got) in enumerate(zip(tiles, pool.imap(tile, [(q[t], z[t], u[t]) for t in tiles])), 1):
            rows += [[*map(float, q[i]), kind[i], round(float(z[i]), 4), *r, round(float(now[i]), 4)] for i, r in zip(mine, got)]
            if n % 100 == 0:
                print(f'{n} tiles, {len(rows)} points, {time.time()-start:.0f} s', flush=True)
        pool.close()
        pool.join()
    opts.output.write_text('[\n'+',\n'.join(map(json.dumps, rows))+'\n]\n')
    print(f'{len(rows)} points in {time.time()-start:.0f} s')


if __name__ == '__main__':
    main()
