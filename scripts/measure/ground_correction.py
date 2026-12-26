"""Corrections of the ground beside the road, fitted to the readings of ground_height.py.

The fits behind terrain_grade.json and road_grade.json drop readings where the ground is steep or
narrow: banks, ditches and the strip of lawn between a walk and its curb. This adds what they miss
on a 0.25 m grid. Asphalt and curbs keep their height. Walks are fitted on their own, so that a
lawn can rise from the edge of a walk that stays flat. Only ground within 4.5 m of an error changes.

.venv/bin/python scripts/measure/ground_correction.py READINGS.json [...]          writes layout/fitted/ground_corrections.json
.venv/bin/python scripts/measure/ground_correction.py READINGS.json --check         held-out error only, nothing written
.venv/bin/python scripts/measure/ground_correction.py READINGS.json --paving X0 Y0 X1 Y1     one box of pavement, everything else stays

Readings of a corrected mesh can be added to the earlier ones; each knows the correction it was taken with.
Single heights read by hand and places to leave out are in layout/ground_heights.json.
The readings are compared with the mesh in work/, which holds the present corrections. A new fit of the whole site therefore moves
places with few or contradicting readings by some centimetres, though the errors stay the same. After a small change use --only,
and --lawn-only if walks and gravel are right.
Run scripts/build/mesh.py before and afterwards. Refit terrain_grade.json or road_grade.json only with an empty file here.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import shapely as sh
from scipy import sparse
from scipy.interpolate import RegularGridInterpolator
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

from components.road.surface.layout import LAYOUT, surfaces
from ground_height import drawn, error
from mcity import BACKBONE, ROOT, n24
from mcity.ground import corrections, surface

STEP, X, Y = .25, (-60, 200), (-55, 375)
ROAD = ('segment', 'highway', 'pad_', 'intersection', 'roundabout', 'crossing', 'bridge')
WRONG, NEAR = .04, 4.5
ROUGH = .02     # the same on pavement that was found to be wrong; a box may name its own limit as sixth value
PAVING = 15.    # pavement bends this much less than soil
BLADES = .025   # photos of a small dense lawn agree on its blades, this much above the soil (footings of two poles)


def combine(files, layers, things):
    """Height errors by place, without the ground under tall plants, which no photo shows. A reading of one drive alone may show a rail, weeds or a shadow: it needs support
    from a reading of both drives within 1.5 m, or from the lowest reconstruction points within 0.7 m.
    things: places of the objects that stand on the ground."""
    rows = [(*r[:2], *e, r[3]-r[10], e[0]-r[10]) for f in files for r in json.loads(f.read_text()) if (e := error(r))]
    p = np.array(rows)
    # The readings are heights. Compare them with the ground as it is drawn today: a curb or walk may have got another lift.
    now = drawn(p[:, :2])-corrections()(p[:, 1::-1])
    p = np.c_[p[:, :2], p[:, 2]+p[:, 4]-now, p[:, 3], now, p[:, 5]][np.isfinite(now)]
    stands = json.loads((ROOT/'layout/placements/tall_grass.json').read_text())['stands']
    plants = sh.union_all([sh.make_valid(sh.Polygon(s['outline'])) for s in stands if 'outline' in s])
    bare = sh.union_all([s for k, s in layers.items() if k.startswith(('gravel', 'sidewalk'))])
    p = p[~sh.contains_xy(plants.difference(bare), *p[:, :2].T)]
    sure = p[:, 3] < .02
    tree = cKDTree(p[sure, :2])
    d, k = tree.query(p[:, :2], k=4, distance_upper_bound=1.5)
    beside = np.r_[p[sure, 2], np.nan][np.minimum(k, sure.sum())]
    agree = (np.abs(beside-p[:, 2:3]) < .05).any(1)
    # Ground that only one drive passed: several readings around it must tell the same.
    d, k = cKDTree(p[~sure, :2]).query(p[:, :2], k=9, distance_upper_bound=2.3)
    beside = np.r_[p[~sure, 2], np.nan][np.minimum(k, (~sure).sum())]
    agree |= (np.abs(beside-p[:, 2:3]) < .06).sum(1) >= 5     # the first one is the reading itself
    cloud = np.r_[np.load(BACKBONE/'sfm_backbone.npz')['xyz'],
                  n24.transform(np.load(n24.SFM/'sfm_backbone.npz')['xyz'], n24.july_from_n24())]
    # Heights above the same surface as the readings: on a bank the points around a reading lie at other heights.
    cloud = cloud[sh.contains_xy(sh.MultiPoint(p[:, :2]).envelope.buffer(3), *cloud[:, :2].T)]
    cloud[:, 2] -= drawn(cloud[:, :2])-corrections()(cloud[:, 1::-1])
    cloud = cloud[np.isfinite(cloud[:, 2])]
    points = cKDTree(cloud[:, :2])
    # What lies clearly above the lowest reconstruction points is a rail, a wall, a vehicle or a shrub. Without
    # such points a rise needs both drives, and never beside a fence or a rail.
    placed = [json.loads((ROOT/'layout/placements'/f'{n}.json').read_text()) for n in ('site', 'fences')]
    lines = placed[0]['guardrails']+placed[0]['barriers']+[[q[:2] for q in v['posts']] for v in placed[1].values() if isinstance(v, dict) and 'posts' in v]
    upright = sh.union_all([sh.LineString(q) for q in lines]).buffer(1.)
    beside = sh.contains_xy(upright, *p[:, :2].T)
    false = np.zeros(len(p), bool)
    for i in np.flatnonzero(p[:, 5] > .06):
        false[i] = beside[i] or not sure[i]
        for reach, more in ((.7, .08), (2.5, .12)):
            dz = cloud[points.query_ball_point(p[i, :2], reach), 2]
            dz = dz[abs(dz) < 1.2]
            if len(dz) >= 6:
                false[i] = p[i, 2] > np.percentile(dz, 15)+more
                break
    # The points on a lawn scatter by more than that. Where both drives read the same height at three places close together,
    # away from everything that stands on the ground, it is the lawn itself. Strips beside curbs lay 5 to 10 cm too low without this.
    clear = ~sh.contains_xy(upright.buffer(.5), *p[:, :2].T) & (cKDTree(things).query(p[:, :2])[0] > 1.5)
    both, back = cKDTree(p[sure, :2]), 0
    for i in np.flatnonzero(false & sure & clear):
        near = p[sure][both.query_ball_point(p[i, :2], 2.3)]
        near = near[(np.hypot(*(near[:, :2]-p[i, :2]).T) > .3) & (abs(near[:, 2]-p[i, 2]) < .05)]
        if len(np.unique(near[:, :2].round(1), axis=0)) >= 2:
            false[i] = False
            back += 1
    print(f'{false.sum()} readings stand above the ground; {back} raised ones of both drives kept as lawn')
    for i in np.flatnonzero(~sure & ~agree):
        dz = cloud[points.query_ball_point(p[i, :2], .7), 2]
        dz = dz[abs(dz) < .7]
        agree[i] = len(dz) >= 5 and abs(np.percentile(dz, 25)-p[i, 2]) < .06
    print(f'{sure.sum()} readings of both drives, {(~sure & agree).sum()} supported and {(~sure & ~agree).sum()} unsupported readings of one drive')
    return p[(sure | agree) & ~false, :4]


def anchors(rows, ground):
    """Heights read by hand, as errors of the ground without corrections. The mesh must hold the present corrections."""
    p = np.array([row[:3] for row in rows])
    return np.c_[p[:, :2], p[:, 2]-ground(p[:, :2])+corrections()(p[:, 1::-1]), np.full(len(p), .007)]


def fence_feet():
    """Ground at the fence posts, as rows like those of combine: the measured top rail minus the height of its fence, which is
    constant within a few centimetres. Where a fence stands on a bank or behind a screen the photos read the fabric instead."""
    rows = []
    for v in json.loads((ROOT/'layout/placements/fences.json').read_text()).values():
        if isinstance(v, dict) and 'posts' in v:
            p = np.array([q[:3] for q in v['posts']], float)
            now = drawn(p[:, :2])
            seen = np.isfinite(now)
            p, now = p[seen], now[seen]
            foot = p[:, 2]-np.median(p[:, 2]-now)
            rows.append(np.c_[p[:, :2], foot-now+corrections()(p[:, 1::-1]), np.full(len(p), .035)])
    return np.concatenate(rows)


def off_fence(p, feet):
    """Readings within 1.2 m of a post that contradict its foot by more than a bank could explain."""
    d, k = cKDTree(feet[:, :2]).query(p[:, :2])
    return (d < 1.2) & (abs(p[:, 2]-feet[k, 2]) > .07+.05*d)


def weights(p, shape):
    u, v = (p[:, 0]-X[0])/STEP, (p[:, 1]-Y[0])/STEP
    i, j = u.astype(int), v.astype(int)
    a, b = u-i, v-j
    col = (j*shape[1]+i)[:, None]+[0, 1, shape[1], shape[1]+1]
    w = np.c_[(1-a)*(1-b), a*(1-b), b*(1-a), a*b]
    return sparse.csr_matrix((w.ravel(), col.ravel(), np.arange(len(p)+1)*4), (len(p), shape[0]*shape[1]))


def stiffness(heading, across, along, firm):
    """Bending energy of a height grid, weighted along and across the direction of the road beside each node.
    firm: factor of each node; pavement bends less than soil."""
    ny, nx, _ = heading.shape
    def ends(d):  # square operators, no bending at the border of the grid
        return sparse.vstack([sparse.csr_matrix((1, d.shape[1])), d, sparse.csr_matrix((1, d.shape[1]))])
    second = lambda k: ends(sparse.diags([1., -2., 1.], [0, 1, 2], shape=(k-2, k)))
    slope = lambda k: ends(sparse.diags([-.5, .5], [0, 2], shape=(k-2, k)))
    xx, yy = sparse.kron(sparse.eye(ny), second(nx)), sparse.kron(second(ny), sparse.eye(nx))
    xy = sparse.kron(slope(ny), slope(nx))
    u, v = (sparse.diags(heading[..., k].ravel()) for k in (0, 1))
    uu = u@u@xx+2*u@v@xy+v@v@yy
    vv = v@v@xx-2*u@v@xy+u@u@yy
    uv = u@v@(yy-xx)+(u@u-v@v)@xy
    k = sparse.diags(firm.ravel())
    return ((along*uu.T@k@uu+across*vv.T@k@vv+2*(along*across)**.5*uv.T@k@uv)/STEP**2).tocsr()


def fit(p, free, known, base, stiff, fade):
    """Correction on the free nodes that makes the corrected ground smooth, and fades to zero away from readings.
    The other nodes keep their known value. Isolated outliers lose their weight."""
    ny, nx = free.shape
    reg = (stiff+fade*STEP**2*sparse.eye(nx*ny)).tocsr()
    a = weights(p, free.shape)
    inside = np.flatnonzero(free)
    touched = a[:, inside].getnnz(1) > 0
    a, z, sigma = a[touched], p[touched, 2], p[touched, 3]
    rest = known.ravel().copy()
    rest[inside] = 0.
    b, target = a[:, inside], z-a @ rest
    pull = -(reg[inside] @ rest)-stiff[inside] @ base.ravel()
    reg = reg[inside][:, inside]
    w = sigma**-2.
    for _ in range(7):
        f = spsolve((reg+b.T @ sparse.diags(w) @ b).tocsc(), pull+b.T @ (w*target))
        w = sigma**-2./(1+((b @ f-target)/np.maximum(sigma, .02)/2.5)**2)
    rest[inside] = f
    return rest.reshape(free.shape)


def field(p, solid, walk, grid, base, stiff, fade, limit, feet, kept=None):
    """Walks first, then the ground beside them, which meets the walks at their corrected height.
    The feet of the fences help where something is to be corrected; alone they correct nothing.
    limit: smallest error at each of the points that is corrected.
    kept: present corrections, when only the ground beside the walks is to change."""
    on = sh.contains_xy(walk, *p[:, :2].T)
    out = np.zeros(solid.shape)
    paved = sh.contains_xy(walk.buffer(.15 if kept is None else STEP*2**.5), *grid)    # to keep them, no cell with a free corner may touch them
    if kept is not None:
        out = np.where(paved & ~solid, kept, 0.)
    for mine, area in ((on, sh.contains_xy(walk.buffer(.8), *grid)), (~on, ~paved)):
        if mine is on and kept is not None:
            continue
        q = p[mine]
        wrong = cKDTree(q[abs(q[:, 2]) > limit(q), :2])
        near = wrong.query(np.stack(grid, -1).reshape(-1, 2), distance_upper_bound=NEAR)[0].reshape(solid.shape) < NEAR
        new = fit(q if mine is on else np.r_[q, feet], area & near & ~solid, out, base, stiff, fade)
        out = np.where(paved & ~solid, new, 0.) if mine is on else new
    return out


def paving_only(opts):
    """New height of single boxes of pavement, from readings of the present mesh. The ground outside the boxes does not move."""
    hand = json.loads((ROOT/'layout/ground_heights.json').read_text())
    x, y = (np.arange(a, b+STEP/2, STEP) for a, b in (X, Y))
    full = corrections()(np.stack(np.meshgrid(x, y), -1)[..., ::-1])
    p = np.array([(*r[:2], r[3]-r[10]+e[0], e[1]) for f in opts.readings for r in json.loads(f.read_text()) if (e := error(r))]).reshape(-1, 4)
    p[:, 2] -= drawn(p[:, :2])                        # the readings are heights: they may come from an earlier mesh
    p = np.r_[p[np.isfinite(p[:, 2])], [(*h[:2], h[2]-drawn(np.array([h[:2]], float))[0], .007) for h in hand['heights'] if any(b[0] <= h[0] <= b[2] and b[1] <= h[1] <= b[3] for b in opts.paving)] or np.empty((0, 4))]
    poses = np.load(BACKBONE/'sfm_full.npz')['world_from_cam0']
    before = full.copy()
    for box in opts.paving:
        if not any(sh.box(*b[:4]).buffer(.01).contains(sh.box(*box)) for b in hand['pavement']):
            raise SystemExit(f'{box}: name this place in `pavement` of layout/ground_heights.json first')
        i, j = (slice(int((a-2.5-g[0])/STEP), int((b+2.5-g[0])/STEP)+1) for a, b, g in ((box[0], box[2], X), (box[1], box[3], Y)))
        gx, gy = np.meshgrid(x[i], y[j])
        free = (gx > box[0]) & (gx < box[2]) & (gy > box[1]) & (gy < box[3])
        way = poses[cKDTree(poses[:, :2, 3]).query(np.c_[gx.ravel(), gy.ravel()])[1], :2, 2]
        way = (way/np.linalg.norm(way, axis=1)[:, None]).reshape(*gx.shape, 2)
        stiff = stiffness(way, opts.across, opts.along, np.full(gx.shape, PAVING))
        q = p[(p[:, 0] > box[0]) & (p[:, 0] < box[2]) & (p[:, 1] > box[1]) & (p[:, 1] < box[3])].copy()
        q[:, 0] -= x[i][0]-X[0]
        q[:, 1] -= y[j][0]-Y[0]
        move = fit(q, free, np.zeros(gx.shape), np.zeros(gx.shape), stiff, opts.fade)
        full[j, i] += move
        left = q[:, 2]-weights(q, gx.shape)@move.ravel()
        print(f'{box}: {len(q)} readings, off by {100*np.median(abs(q[:, 2])):.1f} cm before and {100*np.median(abs(left)):.1f} cm after (90 %: {100*np.percentile(abs(q[:, 2]), 90):.1f} and '
              f'{100*np.percentile(abs(left), 90):.1f}); moved by {1000*move.min():+.0f} to {1000*move.max():+.0f} mm')
    write(opts.output, full, x, y)


def write(path, field, x, y):
    mm = np.rint(field*1000).astype(int)
    rows = []
    for j in np.flatnonzero(mm.any(1)):
        used = np.flatnonzero(mm[j])
        for run in np.split(used, np.flatnonzero(np.diff(used) > 4)+1):
            rows.append([float(x[run[0]]), float(y[j]), mm[j, run[0]:run[-1]+1].tolist()])
    path.write_text('{"step": %g, "x": %s, "y": %s, "rows": [\n' % (STEP, json.dumps(X), json.dumps(Y))
                    + ',\n'.join(json.dumps(r, separators=(',', ':')) for r in rows)+'\n]}\n')
    return mm


def even_curbs(out, gx, gy):
    """The ground runs straight under the cast curb of a roundabout. Readings on its faces give a wave of some centimetres there, which the curb itself,
    with one cross-section all around ("profile" in roads.json), cannot have."""
    out = out.copy()
    at = RegularGridInterpolator((gy[:, 0], gx[0]), out)
    for ring in LAYOUT['roundabouts'].values():
        if 'profile' not in ring:
            continue
        (cx, cy), inner, outer = ring['centre'], ring['profile'][0][0]+1.9, ring['ring']+.5
        r = np.hypot(gx-cx, gy-cy)
        on = (r > inner) & (r < outer)
        turn, t = np.arctan2(gy-cy, gx-cx)[on], (r[on]-inner)/(outer-inner)
        a, b = (at(np.c_[cy+q*np.sin(turn), cx+q*np.cos(turn)]) for q in (inner, outer))
        out[on] = a+(b-a)*t
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('readings', type=Path, nargs='*', help='none: --paving uses only the heights read by hand')
    ap.add_argument('--objects', type=Path, help='[name, x, y, ...] of everything that stands on the ground: no readings within 0.8 m')
    ap.add_argument('--output', type=Path, default=ROOT/'layout/fitted/ground_corrections.json')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--only', type=float, nargs=4, action='append', metavar=('X0', 'Y0', 'X1', 'Y1'),
                    help='take the new fit in this box only, fading out within 2 m; keep the rest. Can be given several times')
    ap.add_argument('--lawn-only', action='store_true', help='walks and gravel stay at their present height')
    ap.add_argument('--across', type=float, default=15., help='stiffness across the road')
    ap.add_argument('--along', type=float, default=300., help='stiffness along the road')
    ap.add_argument('--fade', type=float, default=6., help='pull to zero away from readings')
    ap.add_argument('--paving', type=float, nargs=4, action='append', metavar=('X0', 'Y0', 'X1', 'Y1'),
                    help='fit only the ground inside this box, which lies in a box of `pavement`; everything else keeps its height. Seconds instead of minutes')
    ap.add_argument('--curbs', action='store_true', help='only take the wave under the cast curbs of the roundabouts out of the present file')
    opts = ap.parse_args()
    if opts.paving:
        return paving_only(opts)
    x, y = (np.arange(a, b+STEP/2, STEP) for a, b in (X, Y))
    if opts.curbs:
        gx, gy = np.meshgrid(x, y)
        now = corrections()(np.stack([gy, gx], -1))
        new = even_curbs(now, gx, gy)
        write(opts.output, new, x, y)
        return print(f'curbs of roundabouts: {(abs(new-now) > .005).sum()*STEP**2:.0f} m² changed by more than 5 mm, from {(new-now).min()*100:.1f} to {(new-now).max()*100:.1f} cm')
    layers = {k: s for k, s in surfaces().items() if not s.is_empty}
    # No cell with a free corner may touch the road; curbs may take part of a cell.
    solid = sh.union_all([s.buffer(margin) for names, margin in ((ROAD, STEP*2**.5), ('curb', .3))
                          for k, s in layers.items() if k.startswith(names) and k != 'crossing'])
    sh.prepare(solid)
    gx, gy = np.meshgrid(x, y)
    solid = sh.contains_xy(solid, gx, gy)
    paving = solid.copy()
    hand = json.loads((ROOT/'layout/ground_heights.json').read_text())
    # The lawn of a median lies inside the outline of the road.
    lawn = layers['island'].difference(sh.union_all([s for k, s in layers.items() if k.startswith(('curb', 'sidewalk'))]))
    solid &= ~sh.contains_xy(lawn.buffer(-.18), gx, gy)
    for box in hand['pavement']:  # the road itself is wrong here
        solid &= ~sh.contains_xy(sh.box(*box[:4]), gx, gy)
    at = np.stack([gx, gy], -1)
    base = surface(hump=False, covers=False)(at)-corrections()(at[..., ::-1])   # the fit must not round off the slab or the spots at covers
    poses = np.load(BACKBONE/'sfm_full.npz')['world_from_cam0']
    heading = poses[cKDTree(poses[:, :2, 3]).query(at.reshape(-1, 2))[1], :2, 2]
    heading = (heading/np.linalg.norm(heading, axis=1)[:, None]).reshape(*solid.shape, 2)
    # The ground breaks at a step: nothing resists bending there.
    steps = sh.union_all([sh.LineString(line) for line in LAYOUT['ground_steps'].values()]).buffer(STEP*.98)
    firm = np.where(sh.contains_xy(steps, gx, gy), 1e-3, np.where(paving, PAVING, 1.))
    stiff = stiffness(heading, opts.across, opts.along, firm)
    walk = sh.union_all([s for k, s in layers.items() if k.startswith(('sidewalk', 'gravel') if opts.lawn_only else 'sidewalk')])
    sh.prepare(walk)
    limit = lambda p: np.min([np.where(sh.contains_xy(sh.box(*b[:4]), *p[:, :2].T), b[5] if len(b) > 5 else ROUGH, WRONG)
                              for b in hand['pavement']], axis=0)
    single = np.r_[anchors(hand['heights'], drawn), anchors(hand['bare'], surface())]
    things = np.array([o[1:3] for o in json.loads(opts.objects.read_text())] if opts.objects else np.empty((0, 2)), float)
    p = combine(opts.readings, layers, things)
    p[sh.contains_xy(lawn, *p[:, :2].T), 2] -= BLADES
    p = p[~np.any([sh.contains_xy(sh.box(*b[:4]), *p[:, :2].T) for b in hand['ignore']], axis=0)]
    p = p[~sh.contains_xy(sh.Polygon(LAYOUT['test_slab']).buffer(.5), *p[:, :2].T)]    # its shape is measured by itself
    feet = fence_feet()
    feet = feet[(feet[:, 0] > X[0]) & (feet[:, 0] < X[1]-1) & (feet[:, 1] > Y[0]) & (feet[:, 1] < Y[1]-1)]
    p = p[~off_fence(p, feet)]
    if opts.objects:  # A footing or a cabinet is not the ground.
        p = p[cKDTree(things).query(p[:, :2])[0] > .8]
    p = p[(p[:, 0] > X[0]) & (p[:, 0] < X[1]-1) & (p[:, 1] > Y[0]) & (p[:, 1] < Y[1]-1)]
    if opts.check:
        fold = np.random.default_rng(0).integers(0, 5, len(p))
        held = [weights(p[fold == k], solid.shape) @ field(p[fold != k], solid, walk, (gx, gy), base, stiff, opts.fade, limit, feet).ravel() for k in range(5)]
        e = np.concatenate([p[fold == k, 2]-h for k, h in enumerate(held)])
        wrong = abs(p[:, 2]) > .05
        order = np.concatenate([np.flatnonzero(fold == k) for k in range(5)])
        print(f'across {opts.across:g} along {opts.along:g} fade {opts.fade:g}: held-out error median {np.median(abs(e))*100:.2f} cm, 90 % {np.percentile(abs(e), 90)*100:.1f} cm;'
              f' where the ground is off by more than 5 cm: {np.median(abs(e[wrong[order]]))*100:.1f} cm, before {np.median(abs(p[wrong, 2]))*100:.1f} cm')
        return
    p = np.r_[p, single]
    out = field(p, solid, walk, (gx, gy), base, stiff, opts.fade, limit, feet, corrections()(at[..., ::-1]) if opts.lawn_only else None)
    if opts.only:
        away = np.full(gx.shape, np.inf)
        for x0, y0, x1, y1 in opts.only:
            away = np.minimum(away, np.hypot(np.clip(np.maximum(x0-gx, gx-x1), 0, None), np.clip(np.maximum(y0-gy, gy-y1), 0, None)))
        share = .5+.5*np.cos(np.pi*np.clip(away/2, 0, 1))
        out = share*out+(1-share)*corrections()(at[..., ::-1])
    mm = write(opts.output, even_curbs(out, gx, gy), x, y)
    print(f'{len(p)} readings; corrected {(abs(mm) > 10).sum()*STEP**2:.0f} m² by more than 1 cm, {(abs(mm) > 50).sum()*STEP**2:.0f} m² by more than 5 cm, '
          f'from {mm.min()/10:.0f} to {mm.max()/10:.0f} cm')


if __name__ == '__main__':
    main()
