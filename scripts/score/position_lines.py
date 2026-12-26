"""Measure how far road edges, curbs and painted markings are from the photographs.

Every boundary in the scene's ground mesh is sampled each half metre. Around a sample
a two-metre line runs across the boundary on the ground. Along that line each camera
gives two profiles from the same pixels: the photograph, and the model's materials
painted with the colours those materials have in that photograph, separately for
each direction a face can point (a curb's face is not as bright as its top). The shift that
aligns the two is the position error across the boundary, in metres on the ground.
Curves are averaged over the cameras and a metre along the boundary.

Shifts are positive away from the road (surfaces). For markings they are positive into the
paint, at a hole in the paint out of it; the score uses only their size.
Search range is +-1 m. A larger error is reported as unmatched, never as a number.

Inputs: scripts/score/material_pass.py --kind material and --kind normal, render.py
--assembly-pass, and the world triangles of the same scene.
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
from numpy.lib.stride_tricks import sliding_window_view
from scipy.spatial import cKDTree
import shapely as sh

from mcity.camera import view_camera, view_files, warp_grid
from mcity.ground import surface
from mcity.classes import family, having
from mcity.review import stem

GROUND = sorted(having('ground'))   # a list: np.isin finds nothing in a set
# From the road outwards. Every surface has its own place, so that no edge between two of them is dropped.
# 'gutter' is the concrete that belongs to a curb; zinc and iron are the steel deck of the bridge.
RANK = {name: k for k, name in enumerate(('asphalt', 'pad', 'lane', 'blue', 'concrete', 'gutter', 'curb', 'tactile', 'zinc', 'iron', 'gravel', 'grass'))}
TOUCH = .001                        # metres; surfaces this close meet
STEP = .025                         # metres between profile samples
FINE = .04                          # metres between the samples that give the distance at a ruler point
CORE, REACH = 20, 40                # template +-0.5 m, search +-1 m
T = np.arange(-CORE-REACH, CORE+REACH+1)*STEP
ALONG = np.array([-.4, -.2, 0, .2, .4])   # parallel profiles, averaged to quiet the texture
NEAR, FAR = 2.5, 20.


LENS, GRID = {}, {}
SHARED = {}   # filled before the workers are forked, so nothing large is copied to them


def lens(view):
    """Calibration of a view's camera, read once."""
    key = (view.get('drive', 'fns'), view['cam'])
    if key not in LENS:
        LENS[key] = view_camera(view)(view['cam'])
    return LENS[key]


def prepare_grids(views):
    """Fill the lens grids before the workers start, so that they share them."""
    for view in views:
        key = (view.get('drive', 'fns'), view['cam'])
        if key not in GRID:
            GRID[key] = warp_grid(view['cam'], view_camera(view))
            lens(view)


def native(path, view):
    """A label render on the photo's own pixel grid."""
    img = cv2.imread(str(path/(stem(view)+'.png')))
    if img is None or tuple(img.shape[1::-1]) != tuple(view['pinhole'][:2]):
        raise ValueError(f'{path} {stem(view)}')
    return cv2.remap(img, GRID[view.get('drive', 'fns'), view['cam']], None, cv2.INTER_NEAREST)


def labels(path, view):
    """Numeric labels, coded as in assembly_audit.labels."""
    b, g, r = cv2.split(native(path, view))
    return (r//17).astype('uint16')+16*(g//17)+256*(b.astype('uint16')//17)


def project(xyz, pose, view):
    """mcity.camera.project without its derivatives, about ten times faster."""
    k, d = lens(view)
    p = (xyz-pose[:3, 3]) @ pose[:3, :3]
    z = p[:, 2]
    safe = np.where(np.abs(z) < 1e-6, 1e-6, z)
    x, y = p[:, 0]/safe, p[:, 1]/safe
    k1, k2, p1, p2, k3 = [*d, 0][:5]
    xy, r = x*y, x*x+y*y
    radial = 1+r*(k1+r*(k2+r*k3))
    u = x*radial+2*p1*xy+p2*(r+2*x*x)
    v = y*radial+p1*(r+2*y*y)+2*p2*xy
    return np.stack([u*k[0, 0]+k[0, 2], v*k[1, 1]+k[1, 2]], axis=1), z


def load(path):
    return json.loads(Path(path).read_text())


def kind(p, q, fams):
    """Name the boundary between two ground materials."""
    pair = {p, q}
    road = {'asphalt', 'pad', 'lane', 'blue'}
    if 'tactile' in pair and not pair & road:
        return 'tactile panel'
    if 'curb' in fams:
        return 'curb'
    if 'tactile' in pair:
        return 'tactile panel'
    if pair & road and 'grass' in pair:
        return 'road | grass'
    if pair & road and 'gravel' in pair:
        return 'road | gravel'
    if pair == {'concrete', 'grass'}:
        return 'walk | grass'
    if pair == {'grass', 'gravel'}:
        return 'grass | gravel'
    return 'pavement change'


def cut_open(points, edge, side):
    """Cut the edges of only one triangle at the corners of other surfaces that lie on them.

    Two surfaces can meet without common corner points: a long edge on one side, several short ones on the other.
    Once the long edge is cut, its pieces and the short edges are the same edges. The tolerance is that of the weld.
    """
    _, back, count = np.unique(edge, axis=0, return_inverse=True, return_counts=True)
    lone = count[back.ravel()] == 1
    ids = np.unique(edge[lone])
    # The weld rounds, so two copies of a corner can fall on either side of a rounding step.
    same = np.arange(len(points))
    for i, j in ids[cKDTree(points[ids]).query_pairs(TOUCH, output_type='ndarray')]:
        same[same == same[j]] = same[i]
    whole, own = same[edge[lone]], side[lone]
    keep = whole[:, 0] != whole[:, 1]
    whole, own, ids = whole[keep], own[keep], np.unique(whole[keep])
    a, b = points[whole[:, 0]], points[whole[:, 1]]
    c, k = sh.STRtree(sh.linestrings(np.stack([a, b], axis=1)[:, :, :2])).query(sh.points(points[ids][:, :2]), predicate='dwithin', distance=TOUCH)
    d, x = b[k]-a[k], points[ids[c]]-a[k]
    f = (x*d).sum(axis=1)/(d*d).sum(axis=1)
    on = (np.linalg.norm(x-f[:, None]*d, axis=1) <= TOUCH) & (ids[c] != whole[k, 0]) & (ids[c] != whole[k, 1]) & (f > 0) & (f < 1)
    cuts = {}
    for q, g, n in zip(k[on], f[on], ids[c[on]]):
        cuts.setdefault(q, []).append((g, n))
    pieces, owners = [], []
    for q, (u, w) in enumerate(whole):
        chain = [u, *(n for _, n in sorted(cuts.get(q, []))), w]
        pieces += zip(chain[:-1], chain[1:])
        owners += [own[q]]*(len(chain)-1)
    return np.vstack([edge[~lone], np.array(pieces, edge.dtype).reshape(-1, 2)]), np.r_[side[~lone], np.array(owners, side.dtype)]


def outward(points, tri, edge, low, high):
    """Unit normals in plan from the surface low to the surface high, for the edges they share.

    An upright face has no width in plan, so the side comes from how far both triangles reach from the edge.
    """
    a, b = points[edge[:, 0], :2], points[edge[:, 1], :2]
    d = b-a
    n = np.c_[-d[:, 1], d[:, 0]]/np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    reach = [((points[tri[k]][:, :, :2]-a[:, None])*n[:, None]).sum(axis=2) for k in (low, high)]
    low, high = (r[np.arange(len(r)), np.abs(r).argmax(axis=1)] for r in reach)
    return n*np.where(high < low, -1, 1)[:, None]


def boundaries(path, step):
    """Sample points, unit normals and kinds on the surface boundaries and paint outlines."""
    with np.load(path) as f:
        v, t, m, a, names, asm = (f[k] for k in ('v', 't', 'm', 'a', 'names', 'asm'))
    fam = np.array([family(s) for s in asm])
    use = np.isin(fam, GROUND)[a]
    t, m, a = t[use], m[use], a[use]
    names = np.append(np.where(names == 'walk_concrete', 'concrete', names), 'gutter')     # walks, gutters and slabs have a colour of their own
    m = np.where((names[m] == 'concrete') & (fam[a] == 'curb'), len(names)-1, m)
    names = np.where(np.isin(names, ('yellow_bright', 'yellow_deep', 'yellow_pale')), 'yellow', names)     # four tones of one paint
    names = np.where(names == 'riprap', 'gravel', np.where(np.isin(names, ('mulch', 'bare_earth')), 'grass', names))     # stones of a ditch; loose ground
    names = np.where(names == 'grating_zinc', 'zinc', names)     # the bars of the bridge deck
    rank = np.array([RANK.get(n, -1) for n in names])
    rows = dict(xyz=[], normal=[], kind=[], owner=[], length=[], end=[], axis=[])

    def add(p, q, normal, what, owner, end=False, axis=(0, 0)):
        size = float(np.linalg.norm(q-p))
        n = max(1, int(round(size/step)))
        for f in (np.arange(n)+.5)/n:
            rows['xyz'].append(p+(q-p)*f)
            rows['normal'].append(normal)
            rows['kind'].append(what)
            rows['owner'].append(owner)
            rows['length'].append(size/n)
            rows['end'].append(end)
            rows['axis'].append(axis)

    # Surfaces: mesh edges whose two sides have different materials. Chain short edges.
    solid = rank[m] >= 0
    ts, ms, own = t[solid], m[solid], a[solid]
    key, first, weld = np.unique(np.round(v[ts.ravel()]*1000).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    points = np.full((len(key), 3), np.inf)
    np.minimum.at(points, weld.ravel(), v[ts.ravel()])   # copies of a corner differ by less than the weld
    tri = weld.reshape(-1, 3)
    edge = np.vstack([tri[:, [i, (i+1) % 3]] for i in range(3)])
    side = np.tile(np.arange(len(tri)), 3)
    edge.sort(axis=1)
    edge, side = cut_open(points, edge, side)
    edge.sort(axis=1)
    # Where more than two faces meet, their order comes from material, object and place, not from the list.
    middle = np.round(points[tri[side]].mean(axis=1), 4)
    order = np.lexsort((*middle.T, own[side], rank[ms[side]], *edge.T))
    edge, side = edge[order], side[order]
    i = np.flatnonzero((np.diff(edge, axis=0) == 0).all(axis=1))
    i = i[rank[ms[side[i]]] != rank[ms[side[i+1]]]]
    groups = {}
    for k in i:
        p, q = side[k], side[k+1]
        if rank[ms[p]] > rank[ms[q]]:
            p, q = q, p
        what = kind(names[ms[p]], names[ms[q]], {fam[own[p]], fam[own[q]]})
        label = f'{names[ms[p]]}|{names[ms[q]]}'
        owner = asm[own[q]] if fam[own[q]] == 'curb' else asm[own[p]]
        groups.setdefault((what, label, str(owner)), []).append((edge[k], p, q))
    for (what, label, owner), items in groups.items():
        ends = np.array([e for e, _, _ in items])
        lines = sh.linestrings(points[ends][:, :, :2])
        merged = sh.line_merge(sh.multilinestrings(lines))
        flat = sh.STRtree(lines)
        away = outward(points, tri, ends, *np.array([(p, q) for _, p, q in items]).T)
        for line in sh.get_parts(merged):
            size = line.length
            if size < .3:
                continue
            n = max(1, int(round(size/step)))
            at = (np.arange(n)+.5)*size/n
            xy = sh.get_coordinates(sh.line_interpolate_point(line, at))
            back, fore = (sh.get_coordinates(sh.line_interpolate_point(line, np.clip(at+d, 0, size))) for d in (-.15, .15))
            tangent = fore-back
            tangent /= np.maximum(np.linalg.norm(tangent, axis=1), 1e-9)[:, None]
            for j in range(n):
                rows['kind'].append(what)
                rows['owner'].append(owner+' '+label)
                rows['length'].append(size/n)
                rows['end'].append(False)
                rows['axis'].append((0, 0))
                rows['normal'].append((-tangent[j, 1], tangent[j, 0]))
                rows['xyz'].append((*xy[j], np.nan))
            # Height and outward side come from the original edge the sample lies on.
            for j, near in enumerate(flat.nearest(sh.points(xy))):
                pa, pb = points[ends[near]]
                d = pb[:2]-pa[:2]
                f = np.clip(((xy[j]-pa[:2]) @ d)/max(d @ d, 1e-9), 0, 1)
                r = len(rows['xyz'])-n+j
                rows['xyz'][r] = (*xy[j], pa[2]+f*(pb[2]-pa[2]))
                if away[near] @ rows['normal'][r] < 0:
                    rows['normal'][r] = (-rows['normal'][r][0], -rows['normal'][r][1])

    # Paint: outlines of the union of the paint triangles, one polygon per marking.
    for name in ('white', 'yellow', 'logo'):
        k = np.flatnonzero(names[m] == name)
        tri = v[t[k]]
        u, w = tri[:, 1, :2]-tri[:, 0, :2], tri[:, 2, :2]-tri[:, 0, :2]
        size = np.abs(u[:, 0]*w[:, 1]-u[:, 1]*w[:, 0])
        k, tri = k[size > 1e-8], tri[size > 1e-8]
        # Where two road pieces share a marking, a corner belongs to both: the first of them is always the one named.
        corner, owners = tri.reshape(-1, 3), a[k].repeat(3)
        order = np.argsort(owners, kind='stable')
        order = order[np.unique(np.round(corner[order], 4), axis=0, return_index=True)[1]]
        height, z, owners = cKDTree(corner[order, :2]), corner[order, 2], owners[order]
        # In normal form the outline of a marking always starts at the same corner; the markings are numbered by place.
        shape = sh.normalize(sh.union_all(sh.buffer(sh.polygons(tri[:, :, :2]), .002)))
        for number, poly in enumerate(sorted(sh.get_parts(shape), key=lambda g: np.round(g.bounds, 3).tolist())):
            poly = poly.simplify(.01)
            if poly.area < .02:
                continue
            box = sh.get_coordinates(sh.minimum_rotated_rectangle(poly))
            s0, s1 = box[1]-box[0], box[2]-box[1]
            if np.linalg.norm(s0) < np.linalg.norm(s1):
                s0, s1 = s1, s0
            long, wide = np.linalg.norm(s0), np.linalg.norm(s1)
            axis = s0/max(long, 1e-9)
            straight = poly.area > .8*long*wide
            what = 'marking'
            for ring in [poly.exterior, *poly.interiors]:
                xy = np.asarray(ring.coords)
                ccw = ring.is_ccw
                for p, q in zip(xy[:-1], xy[1:]):
                    d = q-p
                    span = np.linalg.norm(d)
                    if span < .07:
                        continue
                    n = np.array([d[1], -d[0]])/span*(1 if ccw else -1)*(1 if ring is poly.exterior else -1)
                    end = bool(straight and long > 1 and long > 2.5*wide and abs(n @ axis) > .9)
                    near = height.query(np.array([p, q]))[1]
                    add(np.array([*p, z[near[0]]]), np.array([*q, z[near[1]]]), tuple(n), what,
                        f'{asm[owners[near[0]]]} {name} {number}', end, tuple(axis))
    out = {k: np.array(x) for k, x in rows.items()}
    return out, names, asm


def facing(folder, view):
    """0 for a level surface, 1 to 8 for the compass sector a steep one faces."""
    img = native(folder/'normal', view).astype('f')/127.5-1
    sector = np.floor(np.degrees(np.arctan2(img[:, :, 1], img[:, :, 2])) % 360/45).astype(int) % 8+1
    return np.where(img[:, :, 0] > .7, 0, sector)


def view_curves(job):
    """Alignment curves of all samples one photograph can see."""
    view = job
    folder, xyz, normal, dz, slide, wide, asm = (SHARED[k] for k in ('folder', 'xyz', 'normal', 'dz', 'slide', 'wide', 'asm'))
    pose = np.array(view['pose'])
    d = np.linalg.norm(xyz-pose[:3, 3], axis=1)
    near = np.flatnonzero((d > NEAR) & (d < FAR) & ((xyz-pose[:3, 3]) @ pose[:3, 2] > 1.5))
    if not len(near):
        return None
    across, side = normal[near], np.c_[-normal[near, 1], normal[near, 0]]
    # sample, parallel profile, position across the boundary
    flat = (across[:, None, None]*T[None, None, :, None] +
            side[:, None, None]*(ALONG[None, :, None, None]*wide[near, None, None, None]))
    line = xyz[near, None, None]+np.concatenate(
        [flat, np.broadcast_to(dz[near, None, :, None], (*flat.shape[:3], 1))], axis=3)

    def pixels(points):
        uv, z = project(points.reshape(-1, 3), pose, view)
        uv = uv.reshape(*points.shape[:3], 2)
        ok = ((uv > 6) & (uv < [1913, 1193])).all(axis=(1, 2, 3)) & (z.reshape(points.shape[:3]) > 1).all(axis=(1, 2))
        return uv, ok
    model_uv, ok = pixels(line)
    span = np.linalg.norm(model_uv[:, 2, -1]-model_uv[:, 2, 0], axis=1)/(T[-1]-T[0])
    ok &= span > 20   # five centimetres per pixel at worst
    photo_uv = model_uv
    if np.abs(slide[near]).max() > 0:
        photo_uv, good = pixels(line+np.c_[slide[near], np.zeros(len(near))][:, None, None])
        ok &= good
    near, model_uv, photo_uv, span = near[ok], model_uv[ok], photo_uv[ok], span[ok]
    if not len(near):
        return None
    path, hood, _ = view_files(view)
    photo = cv2.cvtColor(cv2.GaussianBlur(cv2.imread(str(path)), (3, 3), 0).astype('f')/255, cv2.COLOR_BGR2Lab)
    photo[:, :, 1:] *= 2
    mat, own = labels(folder/'material', view).astype(int), labels(folder/'asm', view)
    onground = np.isin([family(s) for s in asm], GROUND)[own]
    code = np.where(onground & (hood == 0) & (mat > 0), mat+1024*facing(folder, view), 0)
    inside = cv2.erode((code > 0).astype('u1'), np.ones((3, 3), 'u1')) > 0
    pick = np.flatnonzero(inside.ravel())[::5]
    c, values = code.ravel()[pick], photo.reshape(-1, 3)[pick]
    order = np.argsort(c, kind='stable')
    c, values = c[order], values[order]
    cuts = np.flatnonzero(np.diff(c))+1
    table = np.full((1024*9, 3), np.nan, 'f')
    for g, block in zip(np.split(c, cuts), np.split(values, cuts)):
        if len(g) >= 25:
            table[g[0]] = np.median(block, axis=0)
    # A face seen in too few pixels takes the colour of the level surface.
    level = table[:1024]
    for f in range(1, 9):
        part = table[1024*f:1024*f+1024]
        gap = np.isnan(part[:, 0])
        part[gap] = level[gap]
    mx, my = np.rint(model_uv).astype(int).transpose(3, 0, 1, 2)
    seen_code = code[my, mx][:, :, REACH:-REACH]
    expected = table[seen_code].mean(axis=1)
    clear = (seen_code > 0).all(axis=(1, 2)) & np.isfinite(expected).all(axis=(1, 2))
    hx, hy = np.rint(photo_uv).astype(int).transpose(3, 0, 1, 2)
    clear &= (hood[hy, hx] == 0).all(axis=(1, 2))
    near, expected, span, photo_uv = near[clear], expected[clear], span[clear], photo_uv[clear]
    if not len(near):
        return None
    shape = photo_uv.shape
    seen = cv2.remap(photo, photo_uv.reshape(shape[0]*shape[1], shape[2], 2).astype('f'), None, cv2.INTER_LINEAR)
    seen = seen.reshape(*shape[:3], 3).mean(axis=1)
    e = expected-expected.mean(axis=1, keepdims=True)
    power = (e**2).sum(axis=(1, 2))
    n = 2*CORE+1
    contrast = np.sqrt(power/n)
    w = sliding_window_view(seen, n, axis=1)            # sample, shift, channel, position
    cross = np.einsum('nskt,ntk->ns', w, e, optimize=True)
    total = np.pad(np.cumsum(seen, axis=1, dtype='d'), ((0, 0), (1, 0), (0, 0)))
    square = np.pad(np.cumsum(seen.astype('d')**2, axis=1), ((0, 0), (1, 0), (0, 0)))
    spread = ((square[:, n:]-square[:, :-n])-(total[:, n:]-total[:, :-n])**2/n).sum(axis=2)
    score = cross/np.sqrt(np.maximum(power[:, None]*spread, 1e-6))
    keep = contrast > 1.5
    return near[keep], score[keep].astype('f'), span[keep].astype('f'), contrast[keep].astype('f')


def peak(curve):
    """Best shift with a parabola through the maximum, its score, and the best rival score."""
    k = curve.argmax(axis=1)
    row = np.arange(len(curve))
    inner = np.clip(k, 1, curve.shape[1]-2)
    a, b, c = curve[row, inner-1], curve[row, inner], curve[row, inner+1]
    bend = a-2*b+c
    delta = np.where((k == inner) & (bend < -1e-9), .5*(a-c)/np.where(bend < -1e-9, bend, -1), 0)
    away = np.abs(np.arange(curve.shape[1])[None]-k[:, None]) > 6
    local = np.zeros_like(curve, bool)
    local[:, 1:-1] = (curve[:, 1:-1] >= curve[:, :-2]) & (curve[:, 1:-1] >= curve[:, 2:])
    local[:, [0, -1]] = True
    rival = np.where(away & local, curve, -1).max(axis=1)
    return (k+np.clip(delta, -1, 1)-REACH)*STEP, curve[row, k], rival, k != inner


def pool(views, data, folder, asm, slide, jobs):
    height = surface()
    xy = data['xyz'][:, None, :2]+data['normal'][:, None]*T[:, None]
    dz = height(xy)-height(data['xyz'][:, :2])[:, None]
    wide = np.where(data['end'], .1, 1.)   # stripe ends are narrow
    SHARED.update(folder=folder, xyz=data['xyz'], normal=data['normal'], dz=dz, slide=slide, wide=wide, asm=asm)
    with ProcessPoolExecutor(jobs, mp_context=get_context('fork')) as ex:
        found = list(ex.map(view_curves, views, chunksize=6))
    index, score, weight, camera = [], [], [], []
    for k, f in enumerate(found):
        if f is not None:
            index.append(f[0])
            score.append(f[1])
            weight.append(np.minimum(f[2], 100)/100*np.minimum(f[3], 10)/10)
            camera.append(np.full(len(f[0]), k))
    return tuple(np.concatenate(x) for x in (index, score, weight, camera))


def average(n, index, score, weight, neighbours):
    """Weighted mean curve per sample, pooled over the samples next to it."""
    total = np.zeros((n, score.shape[1]))
    np.add.at(total, index, score*weight[:, None])
    mass = np.bincount(index, weight, minlength=n)
    i, j = neighbours
    smooth = np.zeros_like(total)
    np.add.at(smooth, i, total[j])
    heavy = np.bincount(i, mass[j], minlength=n)
    return smooth/np.maximum(heavy, 1e-9)[:, None], heavy > 0


def link(data, reach=1.01):
    """Pairs of samples of the same line that lie within a metre along it."""
    xy = data['xyz'][:, :2]
    pairs = cKDTree(xy).query_pairs(reach, output_type='ndarray')
    i, j = pairs.T
    same = ((data['owner'][i] == data['owner'][j]) & (data['end'][i] == data['end'][j]) &
            ((data['normal'][i]*data['normal'][j]).sum(axis=1) > .97) &
            (np.abs(((xy[i]-xy[j])*data['normal'][i]).sum(axis=1)) < .06) & ~data['end'][i])
    i, j = i[same], j[same]
    own = np.arange(len(xy))
    return np.r_[own, i, j], np.r_[own, j, i]


def measure(opts, views, data, asm, passes):
    n = len(data['xyz'])
    pairs = link(data)
    slide = np.zeros((n, 2))
    index, score, weight, camera = pool(views, data, passes, asm, slide, opts.jobs)
    curve, seen = average(n, index, score, weight, pairs)
    shift, top, rival, edge = peak(curve)
    # Stripe ends: follow the sideways error of the same stripe first, then measure along it.
    ends = np.flatnonzero(data['end'])
    if len(ends):
        good = seen & (top > opts.accept) & ~edge & ~data['end']
        moved = {}
        for k in np.flatnonzero(good & (data['kind'] == 'marking')):
            moved.setdefault(data['owner'][k], []).append((shift[k]*data['normal'][k]))
        for k in ends:
            if data['owner'][k] in moved:
                slide[k] = np.median(moved[data['owner'][k]], axis=0)
        part = {q: x[ends] for q, x in data.items()}
        i2, s2, w2, c2 = pool(views, part, passes, asm, slide[ends], opts.jobs)
        keep = ~data['end'][index]
        index, score, weight, camera = (np.concatenate(x) for x in (
            (index[keep], ends[i2]), (score[keep], s2), (weight[keep], w2), (camera[keep], c2)))
        curve, seen = average(n, index, score, weight, pairs)
        shift, top, rival, edge = peak(curve)
    # Two independent halves of the instants give the repeatability.
    group = np.array([v['g'] for v in views])[camera]
    half = np.unique(group, return_inverse=True)[1] % 2
    parts = []
    for h in (0, 1):
        k = half == h
        c, ok = average(n, index[k], score[k], weight[k], pairs)
        s, p, _, _ = peak(c)
        parts.append((np.where(ok, s, np.nan), np.where(ok, p, np.nan)))
    count = np.bincount(np.unique(np.c_[index, camera], axis=0)[:, 0], minlength=n)
    with np.errstate(invalid='ignore'):
        repeat = np.abs(parts[0][0]-parts[1][0]) <= opts.agree
    matched = seen & (top > opts.accept) & ~edge & (top-rival > opts.margin) & repeat
    return dict(shift=shift, score=top, rival=rival, views=count, seen=seen, matched=matched,
                half0=parts[0][0], half1=parts[1][0])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--passes', type=Path, required=True, help='Folder with material/ and asm/')
    ap.add_argument('--triangles', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--moved', type=float, nargs=2, metavar=('X', 'Y'),
                    help='Test: the passes show the scene moved by this much, in metres')
    ap.add_argument('--views', type=Path, help='Use only the instants in this camera list')
    ap.add_argument('--drive', choices=('both', 'fns', 'n24'), default='both')
    ap.add_argument('--step', type=float, default=.5)
    ap.add_argument('--accept', type=float, default=.6, help='Least mean correlation of a match')
    ap.add_argument('--margin', type=float, default=.1, help='Least lead over the best rival shift')
    ap.add_argument('--agree', type=float, default=.1, help='Largest gap between the two halves of the instants, in metres')
    ap.add_argument('--jobs', type=int, default=24)
    opts = ap.parse_args()
    cv2.setNumThreads(1)
    views = load(opts.passes/'material/rendered.json')
    assert views == load(opts.passes/'asm/rendered.json')
    asm_table = load(opts.passes/'asm/assemblies.json')
    if opts.drive != 'both':
        views = [v for v in views if v.get('drive', 'fns') == opts.drive]
    prepare_grids(views)
    opts.output.mkdir(parents=True, exist_ok=True)
    fine, _, _ = boundaries(opts.triangles, FINE)
    ground = fine['kind'] != 'marking'
    np.savez(opts.output/'edges_fine.npz', **{k: fine[k][ground] for k in ('xyz', 'normal', 'kind', 'owner')})
    data, _, _ = boundaries(opts.triangles, opts.step)
    if opts.moved:
        for v in views:
            for k in (0, 1):
                v['pose'][k][3] += opts.moved[k]
        data['xyz'][:, :2] += opts.moved
    if opts.views:
        keep = {(v.get('drive', 'fns'), v['g']) for v in load(opts.views)}
        views = [v for v in views if (v.get('drive', 'fns'), v['g']) in keep]
    result = measure(opts, views, data, asm_table, opts.passes)
    opts.output.mkdir(parents=True, exist_ok=True)
    np.savez(opts.output/f'lines_{opts.drive}.npz', **data, **result)
    print(len(views), 'views', len(data['xyz']), 'samples')
    print('kind, metres, seen m, matched m, median cm, p90 cm, within 10 cm, signed cm, half-to-half cm')
    label = np.where(data['end'], 'marking end', data['kind'])
    for k in sorted(set(label)):
        use = label == k
        w = data['length']
        ok = use & result['matched']
        if not ok.any():
            print(k, round(w[use].sum()), round(w[use & result['seen']].sum()), 0)
            continue
        s = result['shift'][ok]*100
        both = np.abs(result['half0'][ok]-result['half1'][ok])*100
        print(k, round(w[use].sum()), round(w[use & result['seen']].sum()), round(w[ok].sum()),
              round(np.median(abs(s)), 1), round(np.percentile(abs(s), 90), 1), round((abs(s) <= 10).mean(), 3),
              round(np.median(s), 1), round(np.nanmedian(both), 1), sep=', ')


if __name__ == '__main__':
    main()
