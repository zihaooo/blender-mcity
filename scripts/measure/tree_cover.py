"""Fits the woodland beyond the fence to the open sky of the July photographs, all plants at once.

A plant is judged together with everything that stands before and behind it, so a tree is only made larger, moved, planted or taken
out if the whole row then agrees better with the photographs. Every plant is a cloud of leaf points; every view holds, for each cell
of 8 x 8 pixels, the layers of leaves of all plants (tree_cover.c). The cost counts the pixels in which the light let through
and the open sky of the photograph disagree. Far buildings and the water tower count as open where the photograph shows them.

Needs a scene of the present layout and the three runs of tree_cover_pass.py. Then:
    cells                   photo sky of every view, into work/tree_cover/
    fit --steps ... --write new rows; with --write into layout/fitted/woodland.json, and the colours of plant_tint.json go with their plants
    check                   compares the present rows with those of --against, on views that no fit uses

Steps of a fit, in any order:
    sweep       size, place, turn, shape and density of every plant
    drop        takes plants out that cover more open sky than they close gaps
    add         plants trees where they still close a gap
    clear       pushes plants away from the fence until no leaf below its top reaches through
    layers=N    cost of every layer of leaves before clear sky. A gap that ten trees cover opens only with a high cost; end with a low one.
v29 was made with: sweep drop add sweep drop add sweep, layers=3 sweep drop sweep drop, layers=.4 add sweep drop, layers=.05 sweep drop add sweep drop,
clear.

Landmarks and limbs are measured by hand. Their new sizes are printed, not written. One sweep takes two minutes on 8 threads.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import ctypes as ct
from functools import partial
import json
import mmap
import multiprocessing as mp
from pathlib import Path
import random
import subprocess
import time

import cv2
import numpy as np
import shapely as sh

from mcity import BACKBONE, FITTED, ROOT, WORK
from mcity.camera import calibration, pinhole
from mcity.plan import PATHS, PLACED, plant_tint, read, vegetation, write_tint, write_woodland
from components.vegetation.tree.kinds import SPECIES, seen_near
from tree_heights import clear

OUT, LIMBS = WORK/'tree_cover', PLACED/'limbs'
CELL = 8
KAPPA = .9              # layers per leaf area before the camera, from pictures of the scene
FAR = 500.              # metres to the farthest plant that a view counts
SHAPE, SLIM = .4, .15   # no tree gets much wider or slimmer than its kind: largest change of width by height, as a logarithm; SLIM for conifers
SINGLE = 'crabapple', 'yard_pear', 'linden', 'scots_pine', 'olive_tall', 'spruce_open'      # landmarks of these kinds were measured one by one
SIZES = [('far_thicket', 5.5, 5.2), ('far_thicket', 8., 6.8), ('far_ash', 11., 7.6), ('far_oak', 15., 9.2), ('far_ash', 19., 11.), ('far_oak', 24., 13.5)]
F, U = ct.POINTER(ct.c_float), ct.POINTER(ct.c_uint8)


# ---------------------------------------------------------------- photo sky

def cells(view):
    """Share of open sky and weight of every cell of one view, on the padded pinhole grid."""
    g, cam = view['g'], view['cam']
    w, h, f = pinhole(cam)
    k, d = calibration(cam)
    maps = cv2.initUndistortRectifyMap(k, d, None, np.array([[f, 0, (w-1)/2], [0, f, (h-1)/2], [0, 0, 1]]), (w, h), cv2.CV_32FC1)

    def flat(image, how=cv2.INTER_LINEAR):
        return cv2.remap(image, *maps, how, borderMode=cv2.BORDER_CONSTANT, borderValue=0)

    path = (BACKBONE/f'images/cam{cam}/{g:05}.png').resolve()
    base, bare = path.parents[1], cv2.imread(str(OUT/f'bare/g{g:05}_cam{cam}.png'))
    hood, sky, moving = (cv2.imread(str(base/p), 0) for p in (f'ego_masks/{cam}.png', f'sky_masks/{path.name}', f'semantic_dynamic_masks/all/{path.name}'))
    if sky is None:
        return None
    if bare is None:
        raise FileNotFoundError(f'g{g:05}_cam{cam}: run tree_cover_pass.py --render first')
    ok = flat(((hood == 0)*255).astype('u1'), cv2.INTER_NEAREST) > 0
    if moving is not None:
        ok &= cv2.dilate(flat(moving, cv2.INTER_NEAREST), np.ones((9, 9), 'u1')) < 128
    photo, mask = flat(cv2.imread(str(path))).astype('f'), flat(sky) > 127
    # Sky between leaves, which the mask leaves out: nearly as bright as the sky close by, and not greener than blue.
    light, a = photo @ np.float32([.07, .72, .21]), mask.astype('f')
    small = [cv2.GaussianBlur(cv2.resize(x, (w//CELL, h//CELL), interpolation=cv2.INTER_AREA), (0, 0), 12) for x in (light*a, a)]
    near, some = cv2.resize(small[0]/np.maximum(small[1], 1e-4), (w, h)), cv2.resize(small[1], (w, h)) > .002
    open_ = mask | (some & (light > .72*near) & (photo[..., 0] > .97*photo[..., 1]))
    bare = cv2.resize(bare, (w, h), interpolation=cv2.INTER_NEAREST)
    green = (2*photo[..., 1]-photo[..., 0]-photo[..., 2] > .03*photo.sum(2)) & (photo[..., 1] > photo[..., 0]*1.02)
    open_ = np.where(bare[..., 1] > 127, ~green, open_)
    ok &= cv2.dilate((bare[..., 2] > 127).astype('u1'), np.ones((5, 5), 'u1')) == 0

    def share(x):
        return cv2.resize(x.astype('f'), (w//CELL, h//CELL), interpolation=cv2.INTER_AREA)
    weight = share(ok)
    return (share(ok & open_)/np.maximum(weight, 1e-3)*255+.5).astype('u1'), (weight*255+.5).astype('u1')


def write_cells(jobs):
    cv2.setNumThreads(1)
    views = [v for v in read(FITTED/'survey_views.json') if (v['g']+2) % 10]
    with ProcessPoolExecutor(jobs) as pool:
        found = [(v, r) for v, r in zip(views, pool.map(cells, views, chunksize=8)) if r]
    rows, off = [], 0
    for v, (sky, _) in found:
        w, h, f = pinhole(v['cam'])
        pose = np.array(v['pose'], 'f')
        rows.append((*pose[:3, :3].ravel(), *pose[:3, 3], f, w/2, h/2, w//CELL, h//CELL, off))
        off += sky.size
    np.savez(OUT/'views.npz', meta=np.array(rows), g=[v['g'] for v, _ in found], cam=[v['cam'] for v, _ in found])
    for i, name in enumerate(('sky', 'weight')):
        np.save(OUT/f'{name}.npy', np.concatenate([r[i].ravel() for _, r in found]))
    print(f'{len(found)} views, {off/1e6:.1f} million cells')


def share_of_views(check):
    """Every third stretch of 20 instants is kept for the check."""
    g = sorted({v['g'] for v in read(FITTED/'survey_views.json')})
    return {x for i, x in enumerate(g) if (i//20 % 3 == 2) == check}


# ---------------------------------------------------------------- plants and views

class View(ct.Structure):
    _fields_ = [('R', ct.c_float*9), ('C', ct.c_float*3), ('f', ct.c_float), ('cx', ct.c_float), ('cy', ct.c_float),
                ('w', ct.c_int32), ('h', ct.c_int32), ('off', ct.c_int64)]


def kernel():
    source, library = Path(__file__).with_suffix('.c'), OUT/'tree_cover.so'
    if not library.exists() or library.stat().st_mtime < source.stat().st_mtime:
        subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-shared', '-fPIC', '-o', library, source, '-lm'], check=True)
    k = ct.CDLL(str(library))
    k.eval.restype = k.own.restype = ct.c_double
    k.init.argtypes = [ct.POINTER(View), ct.c_int, F, U, U, ct.c_float]
    k.begin.argtypes = [F, ct.c_int]+[ct.c_float]*7+[ct.c_int]
    k.eval.argtypes = k.commit.argtypes = [F, ct.c_int, ct.c_float]
    k.own.argtypes = [ct.POINTER(ct.c_double)]
    k.set_box.argtypes = k.set_layer.argtypes = [ct.c_float]
    return k


class World:
    """The cells of the views and the layers of leaves before them. A plant is a name with [group, row, key of its traced shape or None]."""

    def __init__(self, use):
        self.k, z, self.grid, self.paths = kernel(), np.load(OUT/'views.npz'), np.load(WORK/'foundations.npy'), np.array(read(PATHS)['places'])
        meta, keep = z['meta'], np.flatnonzero(np.isin(z['g'], list(use)))
        self.name = [f"g{z['g'][i]:05}_cam{z['cam'][i]}" for i in keep]
        size = (meta[:, 15]*meta[:, 16]).astype(int)
        self.off = np.r_[0, np.cumsum(size[keep])]
        self.sky, self.weight = (np.concatenate([a[int(meta[i, 17]):int(meta[i, 17])+size[i]] for i in keep])
                                 for a in (np.load(OUT/f'{n}.npy', mmap_mode='r') for n in ('sky', 'weight')))
        self.views = (View*len(keep))(*[View((ct.c_float*9)(*m[:9]), (ct.c_float*3)(*m[9:12]), m[12], m[13], m[14], int(m[15]), int(m[16]), int(o))
                                        for m, o in zip(meta[keep], self.off)])
        self.shared = mmap.mmap(-1, int(self.off[-1])*4)           # the processes of a pool write into the same layers
        self.layers = np.frombuffer(self.shared, 'f4')
        leaves = np.load(OUT/'leaves.npz')
        self.leaves, self.area = {n: leaves[n].astype('f4') for n in leaves.files}, read(OUT/'leaves.json')
        self.k.init(self.views, len(keep), *(a.ctypes.data_as(t) for a, t in ((self.layers, F), (self.sky, U), (self.weight, U))), KAPPA)

    def ground(self, x, y):
        u, v = (float(np.clip((a+o)*4, 0, n-1.001)) for a, o, n in ((x, 75, self.grid.shape[1]), (y, 48, self.grid.shape[0])))
        i, j, a, b = int(u), int(v), u % 1, v % 1
        return float((1-b)*((1-a)*self.grid[j, i]+a*self.grid[j, i+1])+b*((1-a)*self.grid[j+1, i]+a*self.grid[j+1, i+1]))

    def shape(self, row, key):
        """The shape a row gets in the scene. A shape that no plant of the measured scene has is replaced by the plain or the near one."""
        near = seen_near(row, self.paths)[0]
        for name in (key, f'{near}_{row[1]}', f'{row[0]}_{row[1]}', f'{row[0]}_near_{row[1]}'):
            if name in self.leaves:
                return name
        return None

    def points(self, row, key):
        name = self.shape(row, key)
        kind, _, x, y, height, width, yaw = row
        s, q = SPECIES[kind], self.leaves[name]
        a, b, c, d = width/s['width'], height/s['height'], np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
        p = np.empty_like(q)
        p[:, 0], p[:, 1], p[:, 2] = a*(c*q[:, 0]-d*q[:, 1])+x, a*(d*q[:, 0]+c*q[:, 1])+y, b*q[:, 2]+self.ground(x, y)
        self.k.set_box(float(np.clip((5.6*height*width/len(p))**.5, .2, .55)))
        return p, float(self.area[name]*(a**4*b**2)**(1/3))

    def begin(self, row, key=None, empty=False, most=250, near=3.):
        """Starts work on a plant. empty: it does not stand yet; most: views judged, -1 for all."""
        self.now = row, key, empty
        p, area = self.points(row, key)
        height, width = row[4:6]
        return self.k.begin(p.ctypes.data_as(F), len(p), 0. if empty else area, *row[2:4], self.ground(*row[2:4])+height/2,
                            1.3*float(np.hypot(height/2, width/2))+1, FAR, near, most)

    def cost(self, row, key=None):
        p, area = self.points(row, key)
        return self.k.eval(p.ctypes.data_as(F), len(p), area)

    def own(self):
        pixels = ct.c_double()
        return self.k.own(ct.byref(pixels)), pixels.value

    def commit(self, row, key=None):
        """Takes the present plant out and puts this row in (None: nothing), each in every view that sees it."""
        old, old_key, empty = self.now
        nothing = np.zeros(3, 'f4').ctypes.data_as(F)
        if not empty:
            self.begin(old, old_key, most=-1, near=.5)
            self.k.commit(nothing, 0, 0.)
        if row is None:
            self.now = old, old_key, True
            return
        self.begin(row, key, empty=True, most=-1, near=.5)
        p, area = self.points(row, key)
        self.k.commit(p.ctypes.data_as(F), len(p), area)
        self.now = row, key, False

    def errors(self):
        """Pixels of open sky that plants cover, and pixels of missing plants, for every view."""
        found = np.empty((len(self.name), 2))
        for i, (a, b) in enumerate(zip(self.off, self.off[1:])):
            e = (self.sky[a:b]/255-np.exp(-self.layers[a:b]))*self.weight[a:b]/255*CELL**2
            found[i] = e[e > 0].sum(), -e[e < 0].sum()
        return found

    def fill(self, plants, jobs):
        """All plants summed anew. Returns the largest difference to the running sum."""
        old = self.layers.copy()
        self.layers[:] = 0
        run(self, put, list(plants.values()), jobs)
        return float(np.abs(old-self.layers).max())


def call(task, job):
    return task(WORLD, job)


def run(world, task, jobs, processes):
    global WORLD
    WORLD = world
    with mp.get_context('fork').Pool(processes) as pool:
        return list(pool.imap_unordered(partial(call, task), jobs))


def put(world, plant):
    _, row, key = plant
    world.begin(row, key, empty=True)
    world.commit(row, key)


def named(plan):
    traced = {f.stem for f in LIMBS.glob('*.json')}
    out, first = {}, 1
    for group, rows, stem in (('landmark', plan['landmarks'], 'tree_line'), ('outside', plan['outside'], 'tree_line'),
                              ('inside', plan['inside'], 'tree'), ('shrub', plan['shrubs'], 'shrub')):
        first = 1+len(plan['landmarks']) if group == 'outside' else 1
        for i, row in enumerate(rows, first):
            name = f'{stem}_{i:03d}'
            out[name] = [group, list(row), f'{name}_{row[1]}' if name in traced else None]
    return out


# ---------------------------------------------------------------- where a plant may stand

class Places:
    def __init__(self, plan):
        self.site, self.bare, self.houses = sh.Polygon(plan['site_outline']), [sh.Polygon(b) for b in plan['bare']], []
        for name, b in read(PLACED/'far_buildings.json').items():
            if not isinstance(b, dict) or 'at' not in b:
                continue
            c, s = np.cos(b['yaw']), np.sin(b['yaw'])
            for x0, x1, y0, y1 in self.outlines(name, b):
                self.houses.append(sh.Polygon([(b['at'][0]+c*x-s*y, b['at'][1]+s*x+c*y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]))

    @staticmethod
    def outlines(name, b):
        if name == 'brick':
            roof = b['east_roof']
            return [(*b['blocks'][0]['ends'], 0, 11.55), (*b['blocks'][1]['ends'], 17.3, 29), (roof[0], roof[0]+4, roof[4], roof[5])]
        if name == 'office':
            return [(0, b['roof'][0], 0, b['roof'][1])]
        if name == 'laboratory':
            return [tuple(b['block'][:4])]
        if name == 'steel_hall':
            return [(0, b['length'], -b['width'], 0)]
        return [tuple(q[1:5]) for q in b['parts']]

    def through(self, world, row, key):
        """Share of the leaves below the top of the fence that stand on the road side of it."""
        if self.site.exterior.distance(sh.Point(row[2:4])) > .8*row[5]:
            return 0.
        p = world.points(row, key)[0][::2]
        return float(((p[:, 2] < world.ground(*row[2:4])+2.6) & sh.contains_xy(self.site, p[:, 0], p[:, 1])).mean())

    def allowed(self, world, row, old=None, key=None):
        """Not in the site, on bare ground, in a house or through the fence, unless the plant stood there already."""
        at, was = sh.Point(row[2:4]), old and sh.Point(old[2:4])
        if self.site.contains(at) and not (old and self.site.contains(was)):
            return False
        if any(b.contains(at) for b in self.bare) and not (old and any(b.contains(was) for b in self.bare)):
            return False
        if any(h.distance(at) < .32*row[5] and not (old and h.distance(was) <= h.distance(at)) for h in self.houses):
            return False
        if clear([row]) != [row] and not (old and clear([old]) != [old]):
            return False
        through = self.through(world, row, key)
        return through <= .0005 or bool(old and through <= self.through(world, old, key))


# ---------------------------------------------------------------- steps

def improve(world, job):
    """The best size, place, turn, shape and density of one plant. A change from its first row costs a little, so nothing moves without a reason."""
    name, (group, row, key), first, places, o = job
    if world.begin(row, key) < 3:
        return name, None, 0.
    pixels = world.own()[1]
    if pixels < 600:
        return name, None, 0.
    s = SPECIES[row[0]]

    def slim(r):
        return abs(np.log(r[5]/r[4]*s['height']/s['width']))
    seen, most, crossing = {}, max(SLIM if row[0].startswith(('spruce', 'scots')) else SHAPE, slim(first)), max(.0005, places.through(world, first, key))

    def value(r):
        k = (r[0], *np.round(r[1:], 3))
        if k not in seen:
            seen[k] = world.cost(r, key)+.012*pixels*(abs(np.log(r[4]/first[4]))+abs(np.log(r[5]/first[5]))+.5*np.hypot(r[2]-first[2], r[3]-first[3])/first[5])
            seen[k] += 30*pixels*max(0., places.through(world, r, key)-crossing)          # leaves on the road side of the fence
        return seen[k]
    now, starts = value(row), [list(row)]
    best, top = now, list(row)
    if key is None:
        seeds = sorted({int(n.rsplit('_', 1)[1]) for n in world.leaves if n.rsplit('_', 1)[0] in (row[0], row[0]+'_near')})
        turned = sorted((value([row[0], q, *row[2:6], (row[6]+a) % 360]), q, (row[6]+a) % 360) for q in seeds for a in range(0, 360, 45))
        starts += [[row[0], q, *row[2:6], a] for _, q, a in turned[:2]]
        if seen_near(row, world.paths)[0] == row[0]:                   # the same tree with fewer and smaller leaves
            starts += [[row[0]+'_near', *r[1:]] for r in starts if f'{r[0]}_near_{r[1]}' in world.leaves]
    for here in starts:
        at, step = value(here), .12
        while step > .02:
            better, m = False, step*4
            tries = [(step, 0, 0, 0), (-step, 0, 0, 0), (0, step, 0, 0), (0, -step, 0, 0), (step, step, 0, 0), (-step, -step, 0, 0)]
            tries += [] if key else [(0, 0, m, 0), (0, 0, -m, 0), (0, 0, 0, m), (0, 0, 0, -m)]
            for a, b, c, d in tries:
                r = [*here[:2], here[2]+c, here[3]+d, here[4]*(1+a), here[5]*(1+b), here[6]]
                if not (o['low']*first[4] <= r[4] <= o['high']*first[4] and o['low']*first[5] <= r[5] <= o['high']*first[5]):
                    continue
                if np.hypot(r[2]-first[2], r[3]-first[3]) > o['move'] or slim(r) > most+1e-6:
                    continue
                v = value(r)
                if v < at-1e-6 and places.allowed(world, r, row, key):
                    here, at, better = r, v, True
            if not better:
                step /= 2
        if at < best:
            best, top = at, here
    if now-best <= max(o['gain'], .002*pixels):
        return name, None, 0.
    top = [top[0], int(top[1]), *(round(float(q), 2) for q in top[2:6]), int(round(top[6])) % 360]
    world.commit(top, key)
    return name, top, now-best


def drop(world, job):
    name, (_, row, key) = job
    if world.begin(row, key) < 3:
        return name, 0.
    gain, pixels = world.own()
    if gain < -max(1500, .004*pixels):
        world.commit(None)
        return name, -gain
    return name, 0.


def scan(world, job):
    """The best new tree at one spot."""
    x, y, places = job
    best = 0., None
    if world.begin(['far_oak', 1, x, y, 24., 13.5, 0], empty=True, most=150) < 6:
        return best
    for kind, height, width in SIZES:
        row = [kind, 1+int(abs(x*7+y*3)) % 2, x, y, height, width, int(abs(x*31+y*17)) % 360]
        if places.allowed(world, row):
            best = min(best, (world.cost(row), row))
    return best


def plant(world, job):
    """Plants a tree where it still closes a gap, and fits it. Most of a far tree is hidden by nearer ones."""
    row, places, least = job
    if world.begin(row, empty=True, most=150) < 6 or world.cost(row) > -least/8:
        return None
    world.commit(row)
    row = improve(world, ('new', ['outside', row, None], row, places, dict(low=.6, high=1.5, move=4., gain=1)))[1] or row
    world.begin(row)
    gain, pixels = world.own()
    if gain < max(least, .006*pixels):
        world.commit(None)
        return None
    return job[0], row, gain


def clear_fence(world, job):
    """Moves a plant away from the fence, at most .9 m, until all its leaves below the top of the fence stay outside."""
    name, (group, row, key), places = job
    new, side = list(row), places.site.buffer(.1)
    if places.site.exterior.distance(sh.Point(row[2:4])) > .8*row[5] or places.site.contains(sh.Point(row[2:4])):
        return name, None, 0.
    for _ in range(8):
        p = world.points(new, key)[0]
        p = p[(p[:, 2] < world.ground(*new[2:4])+2.6) & sh.contains_xy(side, p[:, 0], p[:, 1])]
        if not len(p):
            break
        at = sh.Point(new[2:4])
        foot = side.exterior.interpolate(side.exterior.project(at))
        away = np.array([at.x-foot.x, at.y-foot.y])*(-1 if side.contains(at) else 1)
        step = away/max(np.hypot(*away), 1e-6)*(sh.distance(side.exterior, sh.points(p[:, :2])).max()+.02)
        new[2:4] = [round(float(a+b), 2) for a, b in zip(new[2:4], step)]
    moved = float(np.hypot(new[2]-row[2], new[3]-row[3]))
    if len(p) or moved > .9 or not places.allowed(world, new, row, key):
        print(f'  {name} still reaches through the fence: {len(p)} points after {moved:.2f} m')
        return name, None, 0.
    return name, new if moved else None, 0.


def fit(world, plants, plan, opts):
    """Returns the plants after all steps."""
    places, first, t = Places(plan), {n: p[1] for n, p in plants.items()}, time.time()
    limits = dict(low=opts.low, high=opts.high, move=opts.move, gain=600)
    tight = dict(low=max(opts.low, .8), high=min(opts.high, 1.3), move=min(opts.move, 1.5), gain=600)      # landmarks were measured by hand
    outlined = {f.stem for f in LIMBS.glob('*.json') if 'outline' in read(f)}         # their crown is read from photographs
    for step in opts.steps:
        if step.startswith('layers='):
            world.k.set_layer(float(step[7:]))
            continue
        if step == 'sweep':
            jobs = [(n, p, first[n], places, tight if p[0] == 'landmark' else limits) for n, p in plants.items()
                    if p[0] == 'outside' or p[0] == 'landmark' and n not in outlined and p[1][0] not in SINGLE]
            random.Random(1).shuffle(jobs)
            found = [q for q in run(world, improve, jobs, opts.jobs) if q[1]]
            for n, row, _ in found:
                plants[n] = [plants[n][0], row, plants[n][2]]
        elif step == 'drop':
            found = [q for q in run(world, drop, [(n, p) for n, p in plants.items() if p[0] == 'outside'], opts.jobs) if q[1]]
            for n, _ in found:
                del plants[n]
        elif step == 'clear':
            found = [q for q in run(world, clear_fence, [(n, p, places) for n, p in plants.items() if p[0] == 'outside'], opts.jobs) if q[1]]
            for n, row, _ in found:
                plants[n] = [plants[n][0], row, plants[n][2]]
            world.fill(plants, opts.jobs)           # this step does not keep the running sum
        elif step == 'add':
            x0, y0, x1, y1 = places.site.bounds
            spots = [(float(x), float(y), places) for x in np.arange(x0-opts.reach, x1+opts.reach, opts.grid)
                     for y in np.arange(y0-opts.reach, y1+opts.reach, opts.grid) if 1.5 < places.site.distance(sh.Point(x, y)) < opts.reach]
            if opts.area:
                spots = [q for q in spots if opts.area[0] <= q[0] <= opts.area[2] and opts.area[1] <= q[1] <= opts.area[3]]
            spots = sorted(q for q in run(world, scan, spots, opts.jobs) if q[0] < -opts.least/8)
            found = [q for q in run(world, plant, [(row, places, opts.least) for _, row in spots], opts.jobs) if q]
            for start, row, _ in found:
                n = f'new_{len(first)+1:04d}'
                plants[n], first[n] = ['outside', row, None], start
        else:
            raise ValueError(f'unknown step {step}')
        off = world.fill(plants, opts.jobs)
        cover, missing = world.errors().sum(0)/1e6
        print(f'{step:6s} {len(found):4d} plants, gain {sum(q[-1] for q in found)/1e6:.2f} | sky covered {cover:.2f}, plants missing {missing:.2f} million pixels'
              f' | running sum off by {off:.4f} | {time.time()-t:.0f} s', flush=True)
        if off > .1:
            raise RuntimeError('the running sum of the layers does not agree with the plants')
    return plants


def write(before, plants):
    """The rows of the woodland, and the measured colours, which follow their plants. Prints what has to be entered by hand."""
    order = sorted((n for n, p in plants.items() if p[0] == 'outside'), key=lambda n: (n.startswith('new'), int(n.rsplit('_', 1)[1])))
    write_woodland([plants[n][1] for n in order])
    tint, rows = plant_tint(), []
    leaf = {n: SPECIES[p[1][0]].get('foliage') for n, p in before.items()}
    for r in tint['plants']:
        near = min(((np.hypot(p[1][2]-r[1], p[1][3]-r[2]), n) for n, p in before.items() if leaf[n] == r[0]), default=(9., None))
        if near[0] >= 1:
            rows.append(r)
        elif near[1] in plants:
            old, new = before[near[1]][1], plants[near[1]][1]
            rows.append(r if old[2:4] == new[2:4] else [r[0], *new[2:4], *r[3:]])
    write_tint(tint['spread'], rows)
    print(f'{len(order)} rows of woodland and {len(rows)} colours written. Empty "corrections" in vegetation.json: they are in these rows now.')
    for n, p in plants.items():
        if p[0] == 'landmark' and p[1] != before[n][1]:
            print(f'  {n}: {json.dumps(before[n][1])} -> {json.dumps(p[1])}')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('do', choices=('cells', 'fit', 'check'))
    parser.add_argument('--steps', nargs='+', default=['sweep', 'drop'])
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--against', type=Path, help='another layout folder')
    parser.add_argument('--low', type=float, default=.35, help='smallest size against the present one')
    parser.add_argument('--high', type=float, default=1.6)
    parser.add_argument('--move', type=float, default=3., help='metres')
    parser.add_argument('--least', type=float, default=9000, help='pixels a new tree has to gain')
    parser.add_argument('--grid', type=float, default=8., help='metres between the spots for new trees')
    parser.add_argument('--reach', type=float, default=165., help='metres from the fence')
    parser.add_argument('--area', type=float, nargs=4, metavar=('X0', 'Y0', 'X1', 'Y1'), help='new trees only here')
    parser.add_argument('--jobs', type=int, default=8)
    opts = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if opts.do == 'cells':
        write_cells(opts.jobs)
        return
    plan, world = vegetation(), World(share_of_views(opts.do == 'check'))
    plants = {n: p for n, p in named(plan).items() if world.shape(p[1], p[2])}
    lost = [n for n, p in named(plan).items() if p[0] == 'outside' and n not in plants]
    if lost and opts.write:
        raise SystemExit(f'No leaf points for {lost[:9]}: run tree_cover_pass.py --points on a scene of the present layout')
    world.fill(plants, opts.jobs)
    now = world.errors()
    print(f'{len(world.name)} views, {len(plants)} plants: sky covered {now.sum(0)[0]/1e6:.2f}, plants missing {now.sum(0)[1]/1e6:.2f} million pixels')
    if opts.do == 'fit':
        new = fit(world, dict(plants), plan, opts)
        if opts.write:
            write(plants, new)
    elif opts.against:
        other = {n: p for n, p in named(vegetation(opts.against/'fitted/woodland.json', opts.against/'placements/vegetation.json')).items() if world.shape(p[1], p[2])}
        world.fill(other, opts.jobs)
        old, new = world.errors().sum(1), now.sum(1)
        print(f'against {opts.against}: {100*(new.sum()/old.sum()-1):+.1f} %, better in {100*(new < old-500).mean():.0f} %, worse in {100*(new > old+500).mean():.0f} % of the views')


if __name__ == '__main__':
    main()
