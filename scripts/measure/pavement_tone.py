"""How much lighter or darker each spot of the pavement is than the average of its material, from the photos of both drives.

Writes layout/fitted/pavement_tone.jpg (10 cm a pixel, north up, factor on the linear base colour = value/128) and pavement_tone.json.
Steps, in this order; everything in between stands in work/tone:

    ground                               material, height and paint of every cell, from work/site.npz
    choose  --drive fns|n24|held         closest photos of every block of 40 cm
    observe --drive fns|n24|held         linear colour of every cell in these photos; --part 0 10 reads the first tenth (1 to 2 minutes)
    fields  --drive fns|n24              exposure, vignetting and gloss of all photos, solved together with one tone per block
    tones   --drive fns|n24              tone of every cell without them, from the photos that agree
    picture                              joins the drives, takes out shade, cracks, paint and covers, and writes the picture. The parts in
                                         layout/pavement_light_areas.json have a tone of their own; how much lighter each is than the rest of
                                         its material stands only in the .json ('level'), because a step would be blurred in the picture:
                                         components/road/surface/look.py puts it back inside the exact outline
    check   --material asphalt           compares it with the held-out July photos (drive "held"), which no other step reads

fns is July, n24 November; use --gap 1 for July and 1.2 for November; held takes every held-out instant.
"""
import os
for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'          # one thread per process, before numpy is loaded
import argparse
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
import sys

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT), str(ROOT/'scripts/measure')]

WORK, FITTED = ROOT/'work/tone', ROOT/'layout/fitted'
X0, Y0, WIDE, HIGH = -52., -42., 250., 410.      # metres; the picture covers this box
CELL, BLOCK = .1, 4                               # a block is 4 x 4 cells
ROWS, COLS = round(HIGH/CELL), round(WIDE/CELL)
TERRAIN = ('grass', 'island')
CODE = np.arange(256)/255
LINEAR = np.where(CODE <= .04045, CODE/12.92, ((CODE+.055)/1.055)**2.4).astype('f4')
GREY = (.15, .55, .30)                             # weights of blue, green and red
MATERIALS = ('asphalt', 'lane', 'concrete', 'curb', 'gravel', 'blue', 'tactile')
COLOURS = (*MATERIALS, 'pad')                      # every colour of the scene keeps its average; pads are asphalt with a colour of their own
SUN = {'fns': np.radians((53.8, 110.4)), 'n24': np.radians((19.3, 214.5))}   # height, direction
TILT = .6                                         # how much of the sun's angle a slab of concrete shows; rough asphalt shows none
LIMIT = dict(concrete=.3, curb=.25, gravel=0)      # largest difference from the average, logarithm; .5 for the others. Gravel is grown
                                                  # over: photos show a quarter of it, in islands, so it is left even
GUTTER = 1.03                                      # tone of the gutters against the middle walk (1.01 in the picture, where the mean of all concrete is 1). The maps read
                                                   # strips of three cells too light, so this comes from pairs in single July photos: gutter / curb top is
                                                   # 1.03, 1.00, 1.01 (R, G, B, 192 places), here .99, 1.00, 1.04 with the curb colour 9e9586
S = {}


def material(label):
    """Material of a kind of ground, as components/road/surface/model.py gives it."""
    if label in TERRAIN or label == 'bridge':                            # the deck of the bridge is an open grate
        return ''
    if label in ('segment_concrete', 'highway_concrete'):
        return 'lane'
    if label in ('gravel', 'roundabout_blue'):
        return label.split('_')[-1]
    if label.startswith('curb') and label != 'curb_gutter':
        return 'curb'
    if label in ('sidewalk_warning', 'sidewalk_pad', 'sidewalk_tactile'):
        return 'tactile'
    if label in ('segment_driveway', 'pad_concrete', 'segment_paver', 'curb_gutter', 'segment_apron', 'roundabout_apron') or label.startswith('sidewalk'):
        return 'concrete'
    return 'asphalt'


def kinds():
    """Number of the material of every kind of ground; the last one stands for cells without pavement."""
    names = np.load(WORK/'ground.npz')['names'].astype(str)
    return np.array([MATERIALS.index(material(n)) if material(n) else -1 for n in names]+[-1])


def ground():
    """Kind of ground, height and paint of every cell. Row 0 is south here; only the finished picture is turned."""
    from ground_height import drawn
    site = np.load(ROOT/'work/site.npz', allow_pickle=True)
    corners = ((site['xyz'][site['tri']][:, :, :2]-[X0, Y0])/CELL*256-128).round().astype(np.int32)
    kind, paint = np.full((ROWS, COLS), -1, np.int16), np.zeros((ROWS, COLS), np.uint8)
    paved = ~np.isin(site['names'][site['ids']].astype(str), TERRAIN)
    for c, k, p in zip(corners[paved], site['ids'][paved], site['paint_ids'][paved]):
        cv2.fillConvexPoly(kind, c, int(k), shift=8)
        if p >= 0:
            cv2.fillConvexPoly(paint, c, int(p)+1, shift=8)
    names = site['names'].astype(str)
    keep = cv2.dilate((kind >= 0).astype('u1'), np.ones((3, 3), 'u1')) > 0
    iy, ix = np.nonzero(keep)
    z = np.full(kind.shape, np.nan, 'f4')
    z[iy, ix] = drawn(np.c_[X0+(ix+.5)*CELL, Y0+(iy+.5)*CELL])
    WORK.mkdir(parents=True, exist_ok=True)
    np.savez(WORK/'ground.npz', kind=kind, paint=paint, z=z, names=names)
    for m in sorted({material(n) for n in names}):
        print(m or 'terrain', round(float(np.isin(kind, [i for i, n in enumerate(names) if material(n) == m]).sum()*CELL**2)), 'm2')


def seen(view, xyz):
    """Pixel, and whether it lies in the photo and off the hood."""
    from edge_ortho import project
    uv, depth = project(xyz, view['pose'], *S['lens'][view['cam']])
    ok = (uv[:, 0] > 6) & (uv[:, 0] < 1913) & (uv[:, 1] > 6) & (uv[:, 1] < 1193) & (depth > .5)
    hood = S['hood'][view['cam']]
    if hood is not None:
        i = np.flatnonzero(ok)
        ok[i] = hood[np.rint(uv[i, 1]).astype(int), np.rint(uv[i, 0]).astype(int)] == 0
    return uv, ok


def blocks_of(i):
    """Blocks of ground that this photo shows, and how far away."""
    view = S['views'][i]
    d = S['at'][:, :2]-view['pose'][:2, 3]
    r = np.hypot(*d.T)
    axis = view['pose'][:2, 2]
    k = np.flatnonzero((r < S['reach']) & (d @ axis > np.maximum(1.2, .5*r)))
    _, ok = seen(view, S['at'][k])
    return k[ok].astype('i4'), r[k[ok]].astype('f4')


def choose(pool, count, per_pass=6, total=36):
    """For every block the closest photos of each time the car passed."""
    got = list(pool.map(blocks_of, range(count), chunksize=64))
    view = np.concatenate([np.full(len(k), i, 'i4') for i, (k, _) in enumerate(got)])
    block, far = np.concatenate([k for k, _ in got]), np.concatenate([r for _, r in got])
    instant = np.array([v['order'] for v in S['views']])[view]
    o = np.lexsort((instant, block))
    view, block, far, instant = view[o], block[o], far[o], instant[o]
    new = np.r_[True, (np.diff(block) != 0) | (np.diff(instant) > 15)]
    lap = np.cumsum(new)
    for by_lap, most in ((True, per_pass), (False, total)):
        key = lap if by_lap else block
        o = np.lexsort((far, key))
        view, block, far, lap, key = (a[o] for a in (view, block, far, lap, key))
        start = np.r_[True, np.diff(key) != 0]
        rank = np.arange(len(key))-np.maximum.accumulate(np.where(start, np.arange(len(key)), 0))
        keep = (rank < most) & ((far < 12) | (rank < 3))
        view, block, far, lap = (a[keep] for a in (view, block, far, lap))
    o = np.lexsort((block, view))
    return view[o], block[o], far[o]


def read(job):
    """Mean linear colour of the 16 cells in every chosen block of one photo."""
    i, blocks = job
    cv2.setNumThreads(1)
    view = S['views'][i]
    photo = cv2.imread(view['file'])
    if photo is None:
        raise OSError(f"cannot read {view['file']}")
    clipped = (photo.max(2) > 250).astype('u1')
    light = LINEAR[photo]
    light[cv2.dilate(clipped, np.ones((3, 3), 'u1')) > 0] = np.nan
    half = cv2.resize(light, (960, 600), interpolation=cv2.INTER_AREA)
    n, sub = BLOCK, S['sub']
    q = (np.arange(n*sub)+.5)/(n*sub)-.5
    oy, ox = (o.ravel()*n*CELL for o in np.meshgrid(q, q, indexing='ij'))
    x, y = (S['at'][blocks, 0, None]+ox).ravel(), (S['at'][blocks, 1, None]+oy).ravel()
    z = cv2.remap(S['z'], np.float32((x-X0)/CELL-.5).reshape(len(blocks), -1), np.float32((y-Y0)/CELL-.5).reshape(len(blocks), -1), cv2.INTER_LINEAR).ravel()
    uv, ok = seen(view, np.c_[x, y, z])
    uv = np.float32((uv+.5)/2-.5).reshape(len(blocks), -1, 2)
    got = cv2.remap(half, uv, None, cv2.INTER_LINEAR, borderValue=(np.nan,)*3)
    got[~ok.reshape(len(blocks), -1)] = np.nan
    got = got.reshape(len(blocks), n, sub, n, sub, 3).mean((2, 4)).reshape(len(blocks), n*n, 3)
    return i, blocks, (got*1000).astype('f2')


def held_views(lens):
    """July photos of the instants that no measurement reads; they test the result."""
    from edge_ortho import july_views
    from mcity import BACKBONE, DRIVE
    import csv
    some, _ = july_views(0.)
    front = some[0]['pose']
    rig = {v['cam']: np.linalg.solve(front, v['pose']) for v in some[:len(lens)]}
    with np.load(BACKBONE/'sfm_full.npz') as f, (DRIVE/'index/frames.csv').open() as rows:
        for g, row in enumerate(csv.DictReader(rows)):
            if (g+2) % 10 == 0:
                base = DRIVE/'chunks'/row['chunk']/'processed/native/000'
                for cam, m in rig.items():
                    yield dict(cam=cam, pose=f['world_from_cam0'][g] @ m, file=str(base/f"images/{int(row['t']):03d}_{cam}.png"),
                               hood=str(base/f'ego_masks/{cam}.png'))


def prepare(opts):
    """Photos, lenses and the blocks of ground, for the two steps that look at photos."""
    from edge_ortho import hoods, july_views, november_views
    views, lens = (november_views if opts.drive == 'n24' else july_views)(opts.gap)
    if opts.drive == 'held':
        views = list(held_views(lens))
    order, last = -1, None
    for v in views:                                 # photos of one instant follow each other
        if last is None or v['cam'] <= last:
            order += 1
        v['order'], last = order, v['cam']
    g = np.load(WORK/'ground.npz')
    some = (g['kind'] >= 0).reshape(ROWS//BLOCK, BLOCK, COLS//BLOCK, BLOCK).any((1, 3))
    by, bx = np.nonzero(some)
    known = np.isfinite(g['z'])
    mean = lambda a: cv2.boxFilter(a.astype('f4'), -1, (9, 9), normalize=False)
    z = np.where(known, g['z'], mean(np.where(known, g['z'], 0))/np.maximum(mean(known), 1)).astype('f4')
    at = np.c_[X0+(bx+.5)*BLOCK*CELL, Y0+(by+.5)*BLOCK*CELL, z[by*BLOCK+2, bx*BLOCK+2]]
    S.update(views=views, lens=lens, hood=hoods(views), at=at, reach=opts.reach, z=z, sub=5)
    (WORK/opts.drive).mkdir(exist_ok=True)
    return by, bx, ProcessPoolExecutor(opts.jobs, mp_context=get_context('fork'))


def choice(opts):
    by, bx, pool = prepare(opts)
    views = S['views']
    view, block, far = choose(pool, len(views))
    np.savez(WORK/opts.drive/'chosen.npz', view=view, block=block, far=far, by=by, bx=bx, **{k: [v[k] for v in views] for k in ('cam', 'pose', 'order')},
             photo=[v['file'] for v in views])
    print(len(np.unique(view)), 'of', len(views), 'photos,', len(view), 'blocks to read; photos per block (5, 25, 50, 75, 95 %):',
          np.percentile(np.bincount(block, minlength=len(by)), [5, 25, 50, 75, 95]))


def observe(opts):
    _, _, pool = prepare(opts)
    c = np.load(WORK/opts.drive/'chosen.npz')
    used, first = np.unique(c['view'], return_index=True)
    jobs = list(zip(used, np.split(c['block'], first[1:])))
    a, b = (len(jobs)*(opts.part[0]+k)//opts.part[1] for k in (0, 1))
    got = list(pool.map(read, jobs[a:b], chunksize=8))
    np.savez(WORK/opts.drive/f'part_{opts.part[0]:02}.npz', view=np.concatenate([np.full(len(k), i, 'i4') for i, k, _ in got]),
             block=np.concatenate([k for _, k, _ in got]).astype('i4'), light=np.concatenate([v for _, _, v in got]))
    print('part', *opts.part, 'photos', b-a)


def observations(drive):
    """Everything that was read of one drive: photo, block and the colour of the 16 cells."""
    parts = [np.load(f) for f in sorted((WORK/drive).glob('part_*.npz'))]
    return [np.concatenate([p[k] for p in parts]) for k in ('view', 'block', 'light')]


def shape(drive, c, view, block, at, cover):
    """What a photo adds to the logarithm of the brightness besides its exposure: columns for each photo, each camera and each
    material. The first follow the ground beside the car, the second the place in the photo, the third the way light is reflected."""
    from edge_ortho import project
    from mcity import n24
    from mcity.camera import calibration
    lens = n24.calibration if drive == 'n24' else calibration
    own, lensed, shine = np.zeros((len(view), 6), 'f4'), np.zeros((len(view), 9), 'f4'), np.zeros((len(view), 9), 'f4')
    sun = SUN['n24' if drive == 'n24' else 'fns']
    to_sun = np.array([np.sin(sun[1])*np.cos(sun[0]), np.cos(sun[1])*np.cos(sun[0]), np.sin(sun[0])])
    first = np.searchsorted(view, np.arange(len(c['cam'])+1))
    for v in np.unique(view):
        i = slice(first[v], first[v+1])
        pose, xyz = c['pose'][v], at[block[i]]
        uv, _ = project(xyz, pose, *lens(int(c['cam'][v])))
        u, w = (uv[:, 0]-960)/960, (uv[:, 1]-600)/960
        r2 = u*u+w*w
        lensed[i] = np.stack([u, w, u*u, w*w, u*w, r2*r2, u*r2, w*r2, r2**3], 1)
        d = pose[:3, 3]-xyz
        axis = pose[:2, 2]/np.linalg.norm(pose[:2, 2])
        ahead, side = -(d[:, :2] @ axis)/6-1, (d[:, 0]*axis[1]-d[:, 1]*axis[0])/6
        own[i] = np.stack([np.ones(len(d)), .1*ahead, .1*side, .05*ahead**2, .05*side**2, .05*ahead*side], 1)
        d /= np.linalg.norm(d, axis=1)[:, None]
        up, toward = d[:, 2], (d[:, :2] @ to_sun[:2])/np.cos(sun[0])
        phase = d @ to_sun
        shine[i] = np.stack([up, toward, up*up, toward*up, toward**2, phase**2, toward**3, phase**4, phase**3], 1)
    return own, lensed, shine


def fields(drive, opts):
    """Exposure and uneven light of every photo, solved together with one tone per block; shadows lose their vote."""
    from scipy.sparse import csr_matrix
    c, g = np.load(WORK/drive/'chosen.npz'), np.load(WORK/'ground.npz')
    view, block, light = observations(drive)
    cell = lambda a: a.reshape(ROWS//BLOCK, BLOCK, COLS//BLOCK, BLOCK).transpose(0, 2, 1, 3)[c['by'], c['bx']].reshape(len(c['by']), -1)
    cover = kinds()[g['kind']]
    paint = cv2.dilate((g['paint'] > 0).astype('u1'), np.ones((3, 3), 'u1')) > 0
    edge = np.zeros(cover.shape, bool)
    for k in range(len(MATERIALS)):
        m = (cover == k).astype('u1')
        edge |= (m > 0) & (cv2.erode(m, np.ones((3, 3), 'u1')) == 0)
    good, cover = cell((cover >= 0) & ~paint & ~edge), cell(cover)
    main = np.array([np.bincount(r[k], minlength=len(MATERIALS)).argmax() if k.any() else -1 for r, k in zip(cover, good)])
    good &= cover == main[:, None]
    count = good.sum(1)
    z = np.where(np.isfinite(g['z']), g['z'], 0)
    at = np.c_[X0+(c['bx']+.5)*BLOCK*CELL, Y0+(c['by']+.5)*BLOCK*CELL, z[c['by']*BLOCK+2, c['bx']*BLOCK+2]]
    keep = np.flatnonzero(count[block] >= 5)
    value = np.log(np.maximum(light[keep] @ np.array(GREY, 'f4'), .5))
    ok = good[block[keep]]
    seen_ = ok & np.isfinite(value)
    full = seen_.sum(1) >= .95*ok.sum(1)
    y = np.where(seen_, value, 0).sum(1)/np.maximum(seen_.sum(1), 1)
    keep, y = keep[full], y[full].astype('f4')
    del light, value
    view, block = view[keep], block[keep]
    far = np.hypot(*(at[block, :2]-c['pose'][view, :2, 3]).T)
    own, lensed, shine = shape(drive, c, view, block, at, main)
    n, cams, V = len(y), int(c['cam'].max())+1, len(c['cam'])
    grey = main[block]
    cols = np.concatenate([view[:, None]*6+np.arange(6), V*6+c['cam'][view][:, None]*9+np.arange(9),
                           V*6+cams*9+grey[:, None]*10+np.arange(10)], 1).astype('i4')
    size = V*6+cams*9+len(MATERIALS)*10
    A = csr_matrix((np.concatenate([own, lensed, shine, np.ones((n, 1), 'f4')], 1).ravel(), cols.ravel(), np.arange(n+1)*cols.shape[1]), (n, size))
    ridge = np.r_[np.tile([1e-3]+[1/opts.free**2]*5, V), np.full(cams*9, 1.), np.tile([1.]*9+[1e-3], len(MATERIALS))]
    base = 1/(.05**2*(1+(far/7)**2))
    B = len(at)
    print(n, 'values of', len(np.unique(view)), 'photos', flush=True)
    # start: every photo has the brightness of its own asphalt or concrete
    typical = np.array([np.median(y[grey == k]) if (grey == k).any() else 0 for k in range(len(MATERIALS))])
    p = np.zeros(size)
    p[V*6+cams*9+9::10] = typical
    order = np.argsort(view, kind='stable')
    for v, i in zip(*(lambda u, f: (u, np.split(order, f[1:])))(*np.unique(view[order], return_index=True))):
        p[v*6] = np.median(y[i]-typical[grey[i]])
    by_block = np.argsort(block, kind='stable')
    ends = np.searchsorted(block[by_block], np.arange(B+1))
    for turn in range(opts.turns):
        r = y-A @ p
        t = lit(r, block, by_block, ends, base, B)
        e = r-t[block]
        w = base*np.where(np.abs(e) < 3*opts.scatter, (1-(e/(3*opts.scatter))**2)**2, 0)
        lam = opts.pull/.12**2
        mass = np.bincount(block, w, B)+lam
        Aw = A.multiply(w[:, None]).tocsr()

        def normal(q):
            f = A @ q
            return Aw.T @ (f-(np.bincount(block, w*f, B)/mass)[block])+ridge*q
        rhs = Aw.T @ (y-(np.bincount(block, w*y, B)/mass)[block])
        diag = np.asarray(Aw.multiply(A).sum(0)).ravel()+ridge
        p, steps = descend(normal, rhs, p, diag, opts.steps)
        r = y-A @ p
        t = np.bincount(block, w*r, B)/mass
        e = r-t[block]
        some = w > .2*base
        print('turn', turn, steps, 'steps; used', round(float((w > 0).mean()), 3), 'scatter', round(float(1.48*np.median(np.abs(e[some]))), 4),
              'tone sd', round(float(t[(mass > lam*2) & (main == 0)].std()), 4), flush=True)
    np.savez(WORK/drive/'fields.npz', p=p, main=main, good=good, tone=t, mass=mass, at=at)


def lit(r, block, by_block, ends, base, B):
    """Brightest level that at least two and a quarter of the photos agree on, for every block."""
    out = np.zeros(B)
    q = r[by_block]
    for b in np.unique(block):
        v = np.sort(q[ends[b]:ends[b+1]])
        out[b] = v[-1] if len(v) < 3 else 0
        if len(v) >= 3:
            k = max(2, len(v)//4)
            gap = v[k:]-v[:-k]
            i = np.flatnonzero(gap < .12)
            i = i[-1] if len(i) else gap.argmin()
            low = np.searchsorted(v, v[i+k]-.15)
            out[b] = np.median(v[low:i+k+1])
    return out


def descend(normal, rhs, x, diag, steps):
    """Conjugate gradients with the diagonal as a guide."""
    r = rhs-normal(x)
    z = r/diag
    d, rz = z.copy(), r @ z
    start = rz
    for n in range(steps):
        q = normal(d)
        a = rz/(d @ q)
        x = x+a*d
        r -= a*q
        z = r/diag
        rz, old = r @ z, rz
        if rz < 1e-7*start:
            break
        d = z+rz/old*d
    return x, n+1


def tones(drive, opts):
    """Tone and tint of every cell: the photos less their fields, averaged over those that show the cell in the sun."""
    c, f, g = np.load(WORK/drive/'chosen.npz'), np.load(WORK/drive/'fields.npz'), np.load(WORK/'ground.npz')
    view, block, light = observations(drive)
    p, main, at = f['p'], f['main'], f['at']
    V, cams = len(c['cam']), int(c['cam'].max())+1
    use = np.flatnonzero((main[block] >= 0) & (f['mass'][block] > 0))
    view, block, light = view[use], block[use], light[use]
    grid = np.array([(-.5, -.5), (.5, -.5), (-.5, .5), (.5, .5)])*BLOCK*CELL
    q = (np.arange(BLOCK)+.5)/BLOCK
    right, up = np.tile(q, BLOCK), np.repeat(q, BLOCK)
    mix = np.stack([(1-right)*(1-up), right*(1-up), (1-right)*up, right*up])
    value = np.log(np.maximum(light @ np.array(GREY, 'f4'), .5)).astype('f4')
    blue, green, red = (np.log(np.maximum(light[:, :, i], .5)).astype('f4') for i in range(3))
    tint, leaf = blue-red, green-(blue+red)/2
    del light, blue, green, red
    kind = kinds()[g['kind']].reshape(ROWS//BLOCK, BLOCK, COLS//BLOCK, BLOCK).transpose(0, 2, 1, 3)[c['by'], c['bx']].reshape(-1, BLOCK**2)
    kind = np.maximum(kind, 0)[block]
    gloss = p[V*6+cams*9:].reshape(-1, 10)
    value -= gloss[kind, 9].astype('f4')
    for k, step in enumerate(grid):
        moved = at+np.r_[step, 0]
        own, lensed, shine = shape(drive, c, view, block, moved, main)
        add = (own*p[view[:, None]*6+np.arange(6)]).sum(1)+(lensed*p[V*6+c['cam'][view][:, None]*9+np.arange(9)]).sum(1)
        add = add[:, None]+np.take_along_axis(shine @ gloss[:, :9].T, kind, 1)
        value -= (add*mix[k]).astype('f4')
    far = np.hypot(*(at[block, :2]-c['pose'][view, :2, 3]).T)
    held = np.isfinite(value) & f['good'][block]
    e = np.where(held.any(1), np.where(held, value, 0).sum(1)/np.maximum(held.sum(1), 1), 9)-f['tone'][block]
    lit_ = np.abs(e) < 2*opts.scatter                                    # colours are told from the sunlit pavement of the same photo
    for shade in (tint, leaf):
        middle = shade.mean(1)
        order = np.lexsort((middle, view))
        order = order[lit_[order] & np.isfinite(middle[order])]
        seen_, first, count = np.unique(view[order], return_index=True, return_counts=True)
        usual = np.full(V, np.nan, 'f4')
        usual[seen_] = middle[order][first+count//2]
        shade -= usual[view][:, None]
    order = np.argsort(block, kind='stable')
    view, block, value, tint, leaf, far, e = (a[order] for a in (view, block, value, tint, leaf, far, e))
    weight = (1/(1+(far/5)**2)*np.where(np.abs(e) < 4*opts.scatter, (1-(e/(4*opts.scatter))**2)**2, 1e-6)).astype('f4')
    used, first, count = np.unique(block, return_index=True, return_counts=True)
    out = {k: np.full((ROWS, COLS), np.nan, 'f4') for k in ('tone', 'tint', 'leaf', 'spread', 'votes', 'far')}
    for part in np.array_split(np.arange(len(used)), 60):
        i = slice(first[part[0]], first[part[-1]]+count[part[-1]])
        at_, n = first[part]-first[part[0]], count[part]
        v, t, h = value[i], np.nan_to_num(tint[i]), np.nan_to_num(leaf[i])
        w = np.where(np.isfinite(v), weight[i][:, None], 0)
        r = far[i][:, None]
        v = np.nan_to_num(v)
        now = w
        for _ in range(4):
            mass = np.add.reduceat(now, at_)
            m = np.add.reduceat(now*v, at_)/np.maximum(mass, 1e-20)
            d = (v-np.repeat(m, n, 0))/.15
            now = w*np.where(np.abs(d) < 1, (1-d*d)**2, 1e-6)
        mass = np.maximum(np.add.reduceat(now, at_), 1e-20)
        m = np.add.reduceat(now*v, at_)/mass
        sd = np.sqrt(np.add.reduceat(now*(v-np.repeat(m, n, 0))**2, at_)/mass)
        t, h = (np.add.reduceat(now*k, at_)/mass for k in (t, h))
        y, x = c['by'][used[part]], c['bx'][used[part]]
        for k, a in (('tone', m), ('tint', t), ('leaf', h), ('spread', sd), ('far', np.add.reduceat(now*r, at_)/mass), ('votes', np.add.reduceat((now > .3*w) & (w > 1e-3), at_, dtype='f4'))):
            a = np.where(mass > 1e-4, a, np.nan)
            for j in range(BLOCK**2):
                out[k][y*BLOCK+j//BLOCK, x*BLOCK+j % BLOCK] = a[:, j]
    np.savez(WORK/drive/'tones.npz', **out)
    print(drive, 'cells', int(np.isfinite(out['tone']).sum()))


def blur(a, some, width):
    """Mean of the cells in `some` around every cell, and their share; `width` is the sigma in cells. Wide ones are made coarsely."""
    step = max(1, int(width/3))
    size = (a.shape[1]//step, a.shape[0]//step)

    def soft(q):
        q = q.astype('f4')
        if step == 1:
            return cv2.GaussianBlur(q, (0, 0), width)
        q = cv2.GaussianBlur(cv2.resize(q, size, interpolation=cv2.INTER_AREA), (0, 0), width/step)
        return cv2.resize(q, a.shape[::-1], interpolation=cv2.INTER_LINEAR)
    mass = soft(some)
    return soft(np.where(some, a, 0))/np.maximum(mass, 1e-6), mass


def fill(a, known, wanted):
    """Values for the wanted cells from the known ones near by, the closest ring first."""
    out, todo = np.where(known, a, 0).astype('f4'), wanted & ~known
    for width in (1, 2, 4, 8, 16, 32):
        if not todo.any():
            break
        near, mass = blur(a, known, width)
        done = todo & (mass > .05)
        out[done] = near[done]
        todo &= ~done
    return out, wanted & ~todo


def thin(d, known, step, longest):
    """Long narrow marks that differ from the ground beside them by more than `step`: sealed cracks, shadows of wires, remains of paint."""
    mark = (known & (np.sign(step)*d > abs(step))).astype('u1')
    number, label, box, _ = cv2.connectedComponentsWithStats(mark, connectivity=8)
    size = np.hypot(box[:, 2], box[:, 3])
    use = (size >= longest) & (box[:, 4] < .4*size**2) & (box[:, 4] < np.maximum(5*size, .45*size**1.6))
    use[0] = False
    return use[label]


def picture(opts):
    """Join both drives, take out what is not tone, and write the picture and its numbers."""
    import json
    g = np.load(WORK/'ground.npz')
    cover = kinds()[g['kind']]
    drives = [dict(np.load(WORK/d/'tones.npz')) for d in ('fns', 'n24')]
    smooth = np.isin(cover, [MATERIALS.index(m) for m in ('concrete', 'curb')])
    for d, sun in zip(drives, SUN.values()):
        d['tone'] -= np.where(smooth, TILT*slope(g['z'], sun), 0)
    marks = cv2.dilate((g['paint'] > 0).astype('u1'), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    for x, y, r in lids(opts.covers):
        cv2.circle(marks, (int((x-X0)/CELL), int((y-Y0)/CELL)), int(np.ceil(r/CELL))+1, 1, -1)
    for outline in (tunnel(), *fronts()):
        cv2.fillPoly(marks, [np.int32((outline-[X0, Y0])/CELL)], 1)
    parts = areas(cover, g['kind'], g['names'].astype(str))
    levels = {row['name']: row['level'] for row in json.loads((ROOT/'layout/pavement_light_areas.json').read_text())['areas'] if 'level' in row}
    S.update(clean=marks == 0, drives=drives, share=[(cover == k)*(1-sum(q for _, m, q, _ in parts if m == k)) for k in range(len(MATERIALS))]+[q for _, _, q, _ in parts],
             most=[LIMIT.get(m, .5) for m in MATERIALS]+[LIMIT.get(MATERIALS[m], .5) for _, m, _, _ in parts], only=[None]*len(MATERIALS)+[d for *_, d in parts],
             walks=[m == 'concrete' for m in MATERIALS]+[MATERIALS[m] == 'concrete' for _, m, _, _ in parts])
    whole, step, numbers, steps = np.full(cover.shape, 1, 'f4'), np.ones(cover.shape, 'f4'), {}, {}
    with ProcessPoolExecutor(opts.jobs, mp_context=get_context('fork')) as pool:
        got = list(pool.map(one_surface, range(len(S['share'])), [opts.mark]*len(S['share'])))
    for k, name in enumerate(MATERIALS):
        usual, own, row = got[k]
        factor = S['share'][k]*np.exp(own)
        for (part, m, share, _), (level, own, _) in zip(parts, got[len(MATERIALS):]):
            if m == k:
                if part in levels:                                       # read by hand under leaf shadow: even, or the shadow is printed on the ground
                    level, own = usual+np.log(levels[part]), np.zeros_like(own)
                elif part == 'gutter':
                    level = usual+np.log(GUTTER)-np.average(own, weights=share)
                if part == 'gutter':                                      # a kind of ground, not an outline: its step stays in the picture
                    own = own+level-usual
                else:
                    steps[part] = float(np.exp(level-usual))
                    step += share*(steps[part]-1)
                factor += share*np.exp(own)
        whole[cover == k] = factor[cover == k]
        numbers[name] = row
    pads = [n.startswith('pad') and material(n) == 'asphalt' or n == 'crossing' for n in g['names'].astype(str)]
    colour = np.where(np.isin(g['kind'], np.flatnonzero(pads)), COLOURS.index('pad'), cover)
    numbers['pad'] = dict(area_m2=round(float((colour == COLOURS.index('pad')).sum()*CELL**2), 1),
                          against_asphalt=round(float(whole[colour == COLOURS.index('pad')].mean()/(whole*step)[colour == 0].mean()), 4))
    for k in range(len(COLOURS)):
        whole[colour == k] = level_out(whole[colour == k], step[colour == k])
    write(whole, step, colour, numbers, parts, steps, opts.quality)


def areas(cover, kind, names):
    """Parts with a lightness of their own: name, number of the material, the share of every cell that they cover, and the drive to use
    where the ground changed between the two."""
    import json
    out = []
    for row in json.loads((ROOT/'layout/pavement_light_areas.json').read_text())['areas']:
        at = (np.array(row['outline'])-[X0, Y0])/CELL
        low, high = np.floor(at.min(0)).astype(int), np.ceil(at.max(0)).astype(int)
        fine = np.zeros((high-low)[::-1]*8, 'u1')
        cv2.fillPoly(fine, [np.int32(np.rint(((at-low)*8-.5)*256))], 255, shift=8)
        k, share = MATERIALS.index(row['material']), np.zeros(cover.shape, 'f4')
        share[low[1]:high[1], low[0]:high[0]] = cv2.resize(fine, None, fx=1/8, fy=1/8, interpolation=cv2.INTER_AREA)/255
        share[cover != k] = 0
        if not share.any():
            raise ValueError(f"{row['name']} of pavement_light_areas.json lies on no {MATERIALS[k]}")
        if row.get('drive', 'fns') not in ('fns', 'n24'):
            raise ValueError(f"{row['name']} of pavement_light_areas.json: drive must be fns or n24")
        out.append((row['name'], k, share, row.get('drive')))
    # Gutters are concrete too, but strips of three cells beside the walks: together with these, a lighter gutter would pass for remains of paint.
    share = (np.isin(kind, np.flatnonzero(names == 'curb_gutter'))).astype('f4')
    out.append(('gutter', MATERIALS.index('concrete'), share*(1-sum((q for _, k, q, _ in out if MATERIALS[k] == 'concrete'), np.zeros(cover.shape, 'f4'))), None))
    return out


def level_out(factor, step):
    """Mean 1 together with the steps of the parts. Cells that no photo shows stay even: they have exactly 1."""
    seen_ = factor != 1
    for _ in range(5):
        factor[seen_] /= (factor*step).mean()
        factor = np.minimum(factor, 254/128)
    return factor


def one_surface(k, mark):
    """Usual tone of one material or part, how far every cell of it is from that, and what it was made from. Nothing crosses its border."""
    cv2.setNumThreads(1)
    share, drives, most = S['share'][k], S['drives'], S['most'][k]
    mine, core = share > 0, share > .999
    inner = cv2.erode(core.astype('u1'), np.ones((3, 3), 'u1')) > 0
    if inner.sum() < .3*mine.sum():                                      # curbs are narrower than three cells
        inner = core
    if S['only'][k]:
        drives = [drives[('fns', 'n24').index(S['only'][k])]]
        t, known, stain, used = single(drives[0], inner & S['clean'])
    else:
        t, known, used = join(*drives, inner & S['clean'], S['walks'][k])
        stain = np.zeros(known.shape, bool)
    t, known = calm(t, known, stain, drives, mark)
    near = cv2.distanceTransform((~known).astype('u1'), cv2.DIST_L2, 5)*CELL
    usual = float(np.median(t[known]))
    full, got = fill(t-usual, known, mine & (near < 2))
    trust = np.clip(2*blur(known, inner, 15)[0], 0, 1)*np.clip(2-near, 0, 1)        # few seen cells tell little; ends 1 to 2 m from the last one
    own = np.where(got, full*trust, 0)
    if S['walks'][k]:                                                    # one walk is of one age: where it is not seen it has the tone of its other slabs
        wide, _ = blur(t-usual, known, 60)
        own += wide*np.clip(4*blur(known, inner, 60)[0], 0, 1)*(1-np.where(got, trust, 0))
    own = np.clip(own, -most, most).astype('f4')
    row = dict(area_m2=round(float(share.sum()*CELL**2), 1), not_seen=round(1-float((mine & (near < 1)).sum()/mine.sum()), 4), limit=most, **used)
    return usual, own, row


def slope(z, sun):
    """Logarithm of the sunlight on every cell against level ground: a slope towards the sun is brighter without being lighter."""
    known = np.isfinite(z)
    z, _ = blur(np.where(known, z, 0), known, 4)
    north, east = np.gradient(z, CELL)
    height, way = sun
    lit_ = (np.sin(height)-np.cos(height)*(east*np.sin(way)+north*np.cos(way)))/np.sqrt(1+east**2+north**2)/np.sin(height)
    return np.where(known, np.log(np.clip(lit_, .3, 3)), 0)


def calm(t, known, stain, drives, mark):
    """Without cracks, thin shadows, remains of paint and things that stand on the ground; the noise of rarely seen cells damped.
    Cells in `stain` are known to be the ground itself."""
    even = np.where(known, t, around(t, known, 6))                       # a median keeps the step between two lanes
    middle = cv2.medianBlur(np.rint(np.clip(even*200+128, 0, 255)).astype('u1'), 15)
    d = np.where(known, t-(middle-128.)/200, 0)
    flat, five = d.astype('f4'), np.ones((5, 5), 'u1')
    small = (cv2.morphologyEx(flat, cv2.MORPH_CLOSE, five)-flat > .18) | (flat-cv2.morphologyEx(flat, cv2.MORPH_OPEN, five) > .2)
    lost = small | thin(d, known, -mark, 6) | thin(d, known, mark, 6)
    known = known & ~((cv2.dilate((lost & ~stain).astype('u1'), np.ones((3, 3), 'u1')) > 0) & ~stain)
    noise = np.min([np.where(np.isfinite(q['spread']) & (q['votes'] > 1), q['spread']/np.sqrt(np.maximum(q['votes'], 1)), 9) for q in drives], 0)
    usual, _ = blur(t, known, 1.5)
    trust = .03**2/(.03**2+np.minimum(noise, 1)**2)
    return np.where(known, usual+(t-usual)*trust, 0), known


def tunnel():
    """Outline of the roof of the tunnel: no sun and no even light below it."""
    import json
    a, b = np.array(json.loads((ROOT/'layout/placements/site.json').read_text())['tunnel'])
    along = (b-a)/np.linalg.norm(b-a)
    side = np.array([-along[1], along[0]])*4.7
    a, b = a-along, b+along
    return np.array([a-side, b-side, b+side, a+side])


def fronts(before=.3, behind=3.):
    """The ground at and behind the building fronts, in metres from each: no camera sees it, and the foot of a light wall would pass for it."""
    import json
    for a, b, _, style in json.loads((ROOT/'layout/placements/site.json').read_text())['facades']:
        a, b = np.array((b, a) if style == 'historic' else (a, b))       # as components/structure/town_front/model.py: the front is on the right
        along = (b-a)/np.linalg.norm(b-a)
        side = np.array([along[1], -along[0]])
        yield np.array([a+before*side, b+before*side, b-behind*side, a-behind*side])


def write(whole, step, colour, numbers, parts, steps, quality):
    """The picture, north up, and what it measures again after it was saved, together with the steps of the parts. Saving mixes
    neighbours, so narrow curbs drift: every colour is brought back to its average."""
    import json
    from scipy.ndimage import distance_transform_edt
    paved = colour >= 0
    rim = cv2.dilate(paved.astype('u1'), np.ones((9, 9), 'u1')) > 0      # beside the pavement the nearest cell goes on
    beside = tuple(q[rim] for q in distance_transform_edt(~paved, return_distances=False, return_indices=True))
    path = FITTED/'pavement_tone.jpg'
    FITTED.mkdir(exist_ok=True)
    whole = np.where(paved, whole, 1).astype('f4')
    for _ in range(4):
        code = np.full(whole.shape, 128, 'f4')
        code[rim] = whole[beside]*128
        if not cv2.imwrite(str(path), np.clip(np.rint(code), 1, 255).astype('u1')[::-1], [cv2.IMWRITE_JPEG_QUALITY, quality]):
            raise OSError(f'cannot write {path}')
        back = cv2.imread(str(path), 0)[::-1]/128*step
        for k in range(len(COLOURS)):
            whole[colour == k] /= back[colour == k].mean()
    for k, name in enumerate(COLOURS):
        q = back[colour == k]
        low, high = np.percentile(q, [1, 99])
        numbers[name].update(mean=round(float(q.mean()), 4), sd=round(float(q.std()), 4), darkest_percent=round(float(low), 3), lightest_percent=round(float(high), 3))
        if abs(q.mean()-1) > .005:
            raise ValueError(f'{name}: mean of the picture is {q.mean():.4f}, not 1')
    light = {name: dict(material=MATERIALS[k], area_m2=round(float(share.sum()*CELL**2), 1), mean=round(float(back[share > .999].mean()), 4), sd=round(float(back[share > .999].std()), 4),
                        **({'level': round(steps[name], 4)} if name in steps else {}))
             for name, k, share, _ in parts}
    path.with_suffix('.json').write_text(json.dumps(dict(corner=[X0, Y0], size=[WIDE, HIGH], materials=numbers, areas=light), indent=1)+'\n')
    print(json.dumps(numbers | light, indent=1), round(path.stat().st_size/1e6, 2), 'MB')


def lids(path):
    """Covers and grates, which are objects of their own: middle and radius."""
    import json
    return [(*row['at'][:2], max(row['size'])/2) for row in json.loads(path.read_text())['covers']]


def around(a, known, width):
    """Usual value near every cell, without the cells that differ from it. Where none is near, it goes over smoothly to the wide
    neighbourhood and then to the median."""
    some = known.copy()
    for _ in range(4):
        near, mass = blur(a, some, width)
        wide, more = blur(a, some, 5*width)
        wide = (more*wide+.01*np.median(a[some]))/(more+.01)
        near = (mass*near+.03*wide)/(mass+.03)
        some = known & (np.abs(a-near) < .12)
    return near


def shaded(d, known):
    """Cells of one drive that are dark and blue: only the sky lights them. Sealer, oil and iron are dark but not blue.
    Weeds are green. Wide places that are much too dark are things on the ground or deep shade."""
    tone, tint, leaf = (np.where(known, d[k], 0) for k in ('tone', 'tint', 'leaf'))
    dark, blue, green = (blur(a-around(a, known, 20), known, .8)[0] for a in (tone, tint, leaf))
    stone = np.percentile(leaf[known], 25)
    core = known & (dark < -.1) & (blue > .03-.12*dark)
    core |= known & ((green > .05) | (blur(leaf, known, .8)[0]-stone > .07))
    deep = known & (tone-np.median(tone[known]) < -.45)
    core |= deep & (cv2.morphologyEx((deep | ~known).astype('u1'), cv2.MORPH_OPEN, np.ones((5, 5), 'u1')) > 0)
    number, label, box, _ = cv2.connectedComponentsWithStats(core.astype('u1'), connectivity=8)
    big = box[:, 4] >= 6
    big[0] = False
    return known & (cv2.dilate(big[label].astype('u1'), np.ones((5, 5), 'u1')) > 0)


def outvoted(d, known):
    """Cells that are much lighter than the ground around them and were read from further away: under trees the exposure of distant
    photos goes wrong, and where they are many they outvote the near ones."""
    tone, far = (np.where(known, d[k], 0) for k in ('tone', 'far'))
    light = tone-around(tone, known, 20)
    return known & (light > .2) & (far > blur(far, known & (np.abs(light) < .12), 20)[0]+1.5)


def flat_view(away, both, far, other):
    """How much lighter one drive sees the ground from every metre of distance than the other drive sees it from near by."""
    steps = np.rint(np.nan_to_num(far, nan=0)).astype(int)
    near = both & (np.nan_to_num(other, nan=99) < 9)
    metres, bias = [8], [0.]
    if (near & (steps <= 8)).sum() > 500:
        usual = np.median(away[near & (steps <= 8)])
        for m in range(9, 19):
            some = near & (steps == m)
            if some.sum() > 500:
                metres.append(m)
                bias.append(float(np.median(away[some])-usual))
    return np.interp(np.nan_to_num(far, nan=0), metres, bias).astype('f4')


def single(d, clean):
    """Tone from one drive alone. Without a second drive the colour tells a stain, which is brown, from shade, which is blue."""
    good = clean & np.isfinite(d['tone']) & (d['votes'] >= 2)
    tint = np.where(good, d['tint'], 0)
    stain = good & (blur(tint-np.median(tint[good]), good, .8)[0] < -.08)
    _, label, box, _ = cv2.connectedComponentsWithStats(stain.astype('u1'), connectivity=8)
    wide = box[:, 4]*CELL**2 > 1                                         # a smaller one can be a single misread block
    wide[0] = False
    stain = good & (cv2.dilate(wide[label].astype('u1'), np.ones((3, 3), 'u1')) > 0)
    dim = shaded(d, good & ~stain)
    known = good & ~dim & (blur(dim, good, 10)[0] < .3)
    share = lambda q: round(float(q.sum()/max(clean.sum(), 1)), 3)
    return np.where(known, d['tone'], 0), known, stain, dict(used=share(known), in_shade=share(dim), stain=share(stain))


def ground_itself(a, b, good, dim, drives):
    """Cells as dark or light in one drive as in the other. The sun stood 104 degrees further round and 35 degrees lower in November, so this is no
    shade but the ground. Green cells and very dark ones, which can be in the shade in both, stay out."""
    both = good[0] & good[1]
    away = a-b-np.median((a-b)[both & ~dim[0] & ~dim[1]])
    same = both & (np.abs(blur(np.where(both, away, 0), both, 1)[0]) < .1) & (np.abs(away) < .15)
    for t, d, ok in zip((a, b), drives, good):
        leaf = np.where(ok, d['leaf'], 0)
        same &= (t-np.median(t[ok]) > -.6) & (blur(leaf, ok, .8)[0]-np.percentile(leaf[ok], 25) <= .1)
    return cv2.morphologyEx(same.astype('u1'), cv2.MORPH_OPEN, np.ones((5, 5), 'u1')) > 0


def join(july, november, clean, walks=False):
    """One tone from both drives. July counts; November fills what July did not see in the sun and tells which dark places are shade.
    `walks`: single walks differ much in lightness, so equal readings of both drives count although their surroundings are lighter."""
    drives = (july, november)
    good = [clean & np.isfinite(d['tone']) & (d['votes'] >= 2) for d in drives]
    dim = [shaded(d, ok) | outvoted(d, ok) for d, ok in zip(drives, good)]
    a, b = (np.where(ok, d['tone'], 0) for d, ok in zip(drives, good))
    if walks:
        ground = ground_itself(a, b, good, dim, drives)
        dim = [q & ~ground for q in dim]
    both = good[0] & good[1] & ~dim[0] & ~dim[1]
    between = [blur(q, ok, 30)[0] > .2 for q, ok in zip(dim, good)]      # between patches of shade the exposure of a photo is unsure
    patchy = between[0] | between[1]
    away = np.where(both, a-b, 0)
    for one, other, sign, t in ((july, november, 1, a), (november, july, -1, b)):
        t -= np.where(t != 0, flat_view(sign*away, both, one['far'], other['far']), 0)
    away, close = np.where(both, a-b, 0), blur(np.where(both, a-b, 0), both, 1)[0]
    # far apart: a guardrail, a trailer or wrong exposure under trees. July counts unless its neighbourhood is clearly further from the usual
    # tone than that of November; where they are very far apart, a drive far from the usual tone never counts
    gap = np.abs(close-np.median(away[both]))
    apart = both & (gap > np.where(patchy, .15, .25))
    off = [np.abs(blur(t, apart, 5)[0]-np.median(t[both])) for t in (a, b)]
    worse = off[0] > off[1]+.1
    slow = around(away, both & ~apart & ~patchy, 20)
    for i, sign in ((0, -1), (1, 1)):                                    # a little darker in one drive only: shade there, or
        differ = np.where(between[0] != between[1], between[i] & (np.abs(close-slow) > .08), sign*(close-slow) > .08)      # wrong exposure in the patchy one
        some = (both & ~apart & differ) | (apart & ((worse == (i == 0)) | ((off[i] > .2) & (gap > .25))))
        some = cv2.morphologyEx(some.astype('u1'), cv2.MORPH_OPEN, np.ones((3, 3), 'u1'))
        dim[i] |= (cv2.dilate(some, np.ones((5, 5), 'u1')) > 0) & good[i]
    # where shade and sun change from step to step, as below bare trees, the whole neighbourhood is left out
    use = [ok & ~q & (blur(q, ok, 10)[0] < .3) for ok, q in zip(good, dim)]
    if walks:                                                            # low sun off a white wall: where the drives disagree by 12 % close by, November alone proves nothing
        gap, near = blur(np.where(both, np.abs(away-np.median(away[both])), 0), both, 20)
        use[1] &= use[0] | (gap < .12) | (near < .02)
    # each drive fades out over 2 m where it ends, so that no step is left; from afar the ground is blurred, beyond 14 m it does not count
    weight = [np.clip(2*blur(u, clean, 12)[0]-1, .01, 1)*np.clip((14-np.nan_to_num(d['far'], nan=99))/5, 0, 1)*u for u, d in zip(use, drives)]
    weight[1] *= .25
    mass = weight[0]+weight[1]
    known = mass > 0
    t = np.where(known, (weight[0]*a+weight[1]*(b+slow))/np.maximum(mass, 1e-6), 0)
    n = max(int(clean.sum()), 1)
    share = lambda q: round(float(q.sum()/n), 3)
    return t, known, dict(from_july=share(use[0]), only_november=share(use[1] & ~use[0]), july_left_out=share(dim[0]))


def check(opts):
    """Does the picture say what photos show that no step has read? One number per photo and size of the spots: the slope of the
    photo against the picture (1 = true contrast) and their correlation, on the sunlit clean pavement within ten metres."""
    import json
    c, g = np.load(WORK/'held/chosen.npz'), np.load(WORK/'ground.npz')
    view, block, light = observations('held')
    cover = kinds()[g['kind']]
    clean = cv2.erode(((cover == MATERIALS.index(opts.material)) & (g['paint'] == 0)).astype('u1'), np.ones((3, 3), 'u1')) > 0
    level = json.loads((FITTED/'pavement_tone.json').read_text())['areas']
    step = 1+sum(share*(level[part]['level']-1) for part, _, share, _ in areas(cover, g['kind'], g['names'].astype(str)) if 'level' in level[part])
    tone = np.log(np.maximum(cv2.imread(str(FITTED/'pavement_tone.jpg'), 0)[::-1], 1)/128*step)
    value = np.log(np.maximum(light @ np.array(GREY, 'f4'), .5))
    x = X0+(c['bx']+.5)*BLOCK*CELL
    y = Y0+(c['by']+.5)*BLOCK*CELL
    rows = []
    for v, i in zip(*(lambda u, f: (u, np.split(np.arange(len(view)), f[1:])))(*np.unique(view, return_index=True))):
        i = i[np.hypot(x[block[i]]-c['pose'][v][0, 3], y[block[i]]-c['pose'][v][1, 3]) < 10]
        iy = (c['by'][block[i]][:, None]*BLOCK+np.arange(16)//BLOCK).ravel()
        ix = (c['bx'][block[i]][:, None]*BLOCK+np.arange(16) % BLOCK).ravel()
        q = value[i].ravel()
        ok = clean[iy, ix] & np.isfinite(q)
        if ok.sum() < 2000:
            continue
        iy, ix, q, t = iy[ok], ix[ok], q[ok], tone[iy[ok], ix[ok]]
        u, w = (ix-ix.mean())/50, (iy-iy.mean())/50
        F = np.stack([np.ones(len(u)), u, w, u*u, u*w, w*w, u**3, u*u*w, u*w*w, w**3], 1)
        sun = np.ones(len(q), bool)
        for _ in range(6):                                                # photo less a smooth field, without shadows, cracks and covers
            k = np.linalg.lstsq(F[sun], (q-t)[sun], rcond=None)[0]
            e = q-t-F @ k
            sun = np.abs(e) < .15
        if sun.mean() < .6:
            continue
        flat = lambda a: a-F @ np.linalg.lstsq(F[sun], a[sun], rcond=None)[0]
        a, b = flat(q), flat(t)
        row = [v, x[block[i]].mean(), y[block[i]].mean()]
        for size in (1, 4, 16):
            key = (iy//size)*10000+ix//size
            _, key = np.unique(key[sun], return_inverse=True)
            n = np.bincount(key)
            full = n >= .6*size**2
            p, r = (np.bincount(key, m[sun])[full]/n[full] for m in (a, b))
            row += [p @ r/max(r @ r, 1e-9), np.corrcoef(p, r)[0, 1] if len(p) > 9 and r.std() > 0 else np.nan, p.std(), r.std()]
        rows.append(row)
    rows = np.array(rows)
    print(opts.material, len(rows), 'photos; median of slope, correlation, contrast of the photo, contrast of the picture')
    for j, size in enumerate(('10 cm', '40 cm', '1.6 m')):
        print(size, np.nanmedian(rows[:, 3+4*j:7+4*j], 0).round(3), 'slope 10 to 90 %', np.nanpercentile(rows[:, 3+4*j], [10, 90]).round(2))


def main():
    cv2.setNumThreads(1)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='step', required=True)
    sub.add_parser('ground')
    for step in ('choose', 'observe'):
        p = sub.add_parser(step)
        p.add_argument('--drive', choices=('fns', 'n24', 'held'), required=True)
        p.add_argument('--gap', type=float, default=1., help='least travel between two instants, metres; ignored for held')
        p.add_argument('--reach', type=float, default=18.)
        p.add_argument('--part', type=int, nargs=2, default=(0, 1), help='number of the part, number of parts')
        p.add_argument('--jobs', type=int, default=3)
    p = sub.add_parser('fields')
    p.add_argument('--drive', choices=('fns', 'n24'), required=True)
    p.add_argument('--free', type=float, default=.5, help='freedom of the uneven light of a single photo')
    p.add_argument('--scatter', type=float, default=.05, help='expected difference between photos')
    p.add_argument('--pull', type=float, default=.01, help='how firmly the tone is held at the average of its material')
    p.add_argument('--turns', type=int, default=5)
    p.add_argument('--steps', type=int, default=40)
    p = sub.add_parser('tones')
    p.add_argument('--drive', choices=('fns', 'n24'), required=True)
    p.add_argument('--scatter', type=float, default=.05)
    p = sub.add_parser('picture')
    p.add_argument('--covers', type=Path, default=ROOT/'layout/placements/covers.json')
    p.add_argument('--mark', type=float, default=.09, help='a narrow mark that differs by more is a crack, a shadow or paint')
    p.add_argument('--quality', type=int, default=92)
    p.add_argument('--jobs', type=int, default=3)
    p = sub.add_parser('check')
    p.add_argument('--material', choices=MATERIALS, default='asphalt')
    opts = ap.parse_args()
    {'ground': lambda o: ground(), 'choose': choice, 'observe': observe, 'fields': lambda o: fields(o.drive, o),
     'tones': lambda o: tones(o.drive, o),
     'picture': picture, 'check': check}[opts.step](opts)


if __name__ == '__main__':
    main()
