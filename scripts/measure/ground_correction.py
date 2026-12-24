"""Corrections of the ground beside the road, fitted to the readings of ground_height.py.

The fits behind terrain_grade.json and road_grade.json drop readings where the ground is steep or
narrow: banks, ditches and the strip of lawn between a walk and its curb. This adds what they miss
on a 0.25 m grid. Asphalt and curbs keep their height. Walks are fitted on their own, so that a
lawn can rise from the edge of a walk that stays flat. Only ground within 4.5 m of an error changes.

.venv/bin/python scripts/measure/ground_correction.py READINGS.json [...]          writes layout/fitted/ground_corrections.json
.venv/bin/python scripts/measure/ground_correction.py READINGS.json --check         held-out error only, nothing written

Readings of a corrected mesh can be added to the earlier ones; each knows the correction it was taken with.
Single heights read by hand and places to leave out are in layout/ground_heights.json.
Run scripts/build/mesh.py afterwards. Refit terrain_grade.json or road_grade.json only with an empty file here.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import shapely as sh
from scipy import sparse
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

from components.roads.surface.layout import surfaces
from ground_height import drawn, error
from mcity import BACKBONE, ROOT, n24
from mcity.ground import corrections, surface

STEP, X, Y = .25, (-60, 200), (-55, 375)
ROAD = ('segment', 'highway', 'pad_', 'intersection', 'roundabout', 'crossing', 'bridge')
WRONG, NEAR = .04, 4.5


def combine(files, layers):
    """Height errors by place, without the ground under tall plants, which no photo shows. A reading of one drive alone may show a rail, weeds or a shadow: it needs support
    from a reading of both drives within 1.5 m, or from the lowest reconstruction points within 0.7 m."""
    rows = [(*r[:2], *e, r[3]-r[10]) for f in files for r in json.loads(f.read_text()) if (e := error(r))]
    p = np.array(rows)
    stands = json.loads((ROOT/'layout/placements/tall_grass.json').read_text())['stands']
    plants = sh.union_all([sh.make_valid(sh.Polygon(s['outline'])) for s in stands if 'outline' in s])
    bare = sh.union_all([s for k, s in layers.items() if k.startswith(('gravel', 'sidewalk'))])
    p = p[~sh.contains_xy(plants.difference(bare), *p[:, :2].T)]
    sure = p[:, 3] < .02
    tree = cKDTree(p[sure, :2])
    d, k = tree.query(p[:, :2], k=4, distance_upper_bound=1.5)
    beside = np.r_[p[sure, 2], np.nan][np.minimum(k, sure.sum())]
    agree = (np.abs(beside-p[:, 2:3]) < .05).any(1)
    cloud = np.r_[np.load(BACKBONE/'sfm_backbone.npz')['xyz'],
                  n24.transform(np.load(n24.SFM/'sfm_backbone.npz')['xyz'], n24.july_from_n24())]
    points = cKDTree(cloud[:, :2])
    for i in np.flatnonzero(~sure & ~agree):
        dz = cloud[points.query_ball_point(p[i, :2], .7), 2]-p[i, 4]
        dz = dz[abs(dz) < .7]
        agree[i] = len(dz) >= 5 and abs(np.percentile(dz, 25)-p[i, 2]) < .06
    print(f'{sure.sum()} readings of both drives, {(~sure & agree).sum()} supported and {(~sure & ~agree).sum()} unsupported readings of one drive')
    return p[sure | agree, :4]


def anchors(rows):
    """Heights read by hand, as errors of the ground without corrections. The mesh must hold the present corrections."""
    p = np.array([row[:3] for row in rows])
    return np.c_[p[:, :2], p[:, 2]-drawn(p[:, :2])+corrections()(p[:, 1::-1]), np.full(len(p), .007)]


def weights(p, shape):
    u, v = (p[:, 0]-X[0])/STEP, (p[:, 1]-Y[0])/STEP
    i, j = u.astype(int), v.astype(int)
    a, b = u-i, v-j
    col = (j*shape[1]+i)[:, None]+[0, 1, shape[1], shape[1]+1]
    w = np.c_[(1-a)*(1-b), a*(1-b), b*(1-a), a*b]
    return sparse.csr_matrix((w.ravel(), col.ravel(), np.arange(len(p)+1)*4), (len(p), shape[0]*shape[1]))


def stiffness(heading, across, along):
    """Bending energy of a height grid, weighted along and across the direction of the road beside each node."""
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
    return ((along*uu.T@uu+across*vv.T@vv+2*(along*across)**.5*uv.T@uv)/STEP**2).tocsr()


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


def field(p, solid, walk, grid, base, stiff, fade):
    """Walks first, then the ground beside them, which meets the walks at their corrected height."""
    on = sh.contains_xy(walk, *p[:, :2].T)
    out = np.zeros(solid.shape)
    paved = sh.contains_xy(walk.buffer(.15), *grid)
    for mine, area in ((on, sh.contains_xy(walk.buffer(.8), *grid)), (~on, ~paved)):
        q = p[mine]
        wrong = cKDTree(q[abs(q[:, 2]) > WRONG, :2])
        near = wrong.query(np.stack(grid, -1).reshape(-1, 2), distance_upper_bound=NEAR)[0].reshape(solid.shape) < NEAR
        new = fit(q, area & near & ~solid, out, base, stiff, fade)
        out = np.where(paved & ~solid, new, 0.) if mine is on else new
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('readings', type=Path, nargs='+')
    ap.add_argument('--objects', type=Path, help='[name, x, y, ...] of everything that stands on the ground: no readings within 0.8 m')
    ap.add_argument('--output', type=Path, default=ROOT/'layout/fitted/ground_corrections.json')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--across', type=float, default=15., help='stiffness across the road')
    ap.add_argument('--along', type=float, default=300., help='stiffness along the road')
    ap.add_argument('--fade', type=float, default=6., help='pull to zero away from readings')
    opts = ap.parse_args()
    x, y = (np.arange(a, b+STEP/2, STEP) for a, b in (X, Y))
    layers = {k: s for k, s in surfaces().items() if not s.is_empty}
    # No cell with a free corner may touch the road; curbs may take part of a cell.
    solid = sh.union_all([s.buffer(margin) for names, margin in ((ROAD, STEP*2**.5), ('curb', .3))
                          for k, s in layers.items() if k.startswith(names) and k != 'crossing'])
    sh.prepare(solid)
    gx, gy = np.meshgrid(x, y)
    solid = sh.contains_xy(solid, gx, gy)
    hand = json.loads((ROOT/'layout/ground_heights.json').read_text())
    for box in hand['pavement']:  # the road itself is wrong here
        solid &= ~sh.contains_xy(sh.box(*box[:4]), gx, gy)
    at = np.stack([gx, gy], -1)
    base = surface()(at)-corrections()(at[..., ::-1])
    poses = np.load(BACKBONE/'sfm_full.npz')['world_from_cam0']
    heading = poses[cKDTree(poses[:, :2, 3]).query(at.reshape(-1, 2))[1], :2, 2]
    heading = (heading/np.linalg.norm(heading, axis=1)[:, None]).reshape(*solid.shape, 2)
    stiff = stiffness(heading, opts.across, opts.along)
    walk = sh.union_all([s for k, s in layers.items() if k.startswith('sidewalk')])
    sh.prepare(walk)
    single = anchors(hand['heights'])
    p = combine(opts.readings, layers)
    p = p[~np.any([sh.contains_xy(sh.box(*b[:4]), *p[:, :2].T) for b in hand['ignore']], axis=0)]
    if opts.objects:  # A footing or a cabinet is not the ground.
        feet = np.array([o[1:3] for o in json.loads(opts.objects.read_text())], float)
        p = p[cKDTree(feet).query(p[:, :2])[0] > .8]
    p = p[(p[:, 0] > X[0]) & (p[:, 0] < X[1]-1) & (p[:, 1] > Y[0]) & (p[:, 1] < Y[1]-1)]
    if opts.check:
        fold = np.random.default_rng(0).integers(0, 5, len(p))
        held = [weights(p[fold == k], solid.shape) @ field(p[fold != k], solid, walk, (gx, gy), base, stiff, opts.fade).ravel() for k in range(5)]
        e = np.concatenate([p[fold == k, 2]-h for k, h in enumerate(held)])
        wrong = abs(p[:, 2]) > .05
        order = np.concatenate([np.flatnonzero(fold == k) for k in range(5)])
        print(f'across {opts.across:g} along {opts.along:g} fade {opts.fade:g}: held-out error median {np.median(abs(e))*100:.2f} cm, 90 % {np.percentile(abs(e), 90)*100:.1f} cm;'
              f' where the ground is off by more than 5 cm: {np.median(abs(e[wrong[order]]))*100:.1f} cm, before {np.median(abs(p[wrong, 2]))*100:.1f} cm')
        return
    p = np.r_[p, single]
    out = field(p, solid, walk, (gx, gy), base, stiff, opts.fade)
    mm = np.rint(out*1000).astype(int)
    rows = []
    for j in np.flatnonzero(mm.any(1)):
        used = np.flatnonzero(mm[j])
        for run in np.split(used, np.flatnonzero(np.diff(used) > 4)+1):
            rows.append([float(x[run[0]]), float(y[j]), mm[j, run[0]:run[-1]+1].tolist()])
    opts.output.write_text('{"step": %g, "x": %s, "y": %s, "rows": [\n' % (STEP, json.dumps(X), json.dumps(Y))
                           + ',\n'.join(json.dumps(r, separators=(',', ':')) for r in rows)+'\n]}\n')
    print(f'{len(p)} readings; corrected {(abs(mm) > 10).sum()*STEP**2:.0f} m² by more than 1 cm, {(abs(mm) > 50).sum()*STEP**2:.0f} m² by more than 5 cm, '
          f'from {mm.min()/10:.0f} to {mm.max()/10:.0f} cm')


if __name__ == '__main__':
    main()
