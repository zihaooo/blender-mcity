"""Smooth height correction of the paving, on top of road_grade.json. Writes layout/fitted/paving_grade.json.

.venv/bin/python scripts/measure/paving_grade.py --texture work/tex/r_*.json --lines work/solve_july.json --edges work/july_edge.json work/july_joint.json --mesh work/before/site.npz [--check]

The July drive defines the map, and only July counts here: heights at which the texture of the road agrees between the photos
(scripts/measure/ground_height.py --points), heights at which the painted lines fall together from several directions (paint_solve.py --drive fns)
and, as an independent witness, the height of the front camera above the road, passage by passage. The November drive lies up to 25 mm higher or
lower than July, and how it lies beside July is not known well enough to use it.
A Gaussian process separates the smooth error of the road from bumps and false readings of one spot, so the road gets no waves. Only clear areas are
corrected: they reach --least somewhere, and the texture, the camera of a passage, the lines and the road edges all agree. The burden of proof is on
the change: where one of them is missing, unclear or against it, the road stays as it is and the area is listed. The edges are a test only
(edge_place.py KIND --drive fns on the same ground); the fit never sees them. In a box of POSES the July poses themselves jump; nothing is corrected there.
All readings are relative to --mesh, the ground on which they were taken; keep a copy of it, since the next mesh contains the correction.
--check hides one kind of reading and tells how much of it the other explains, and how much the correction calms the height of the camera.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import shapely as sh
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import binary_dilation, gaussian_filter, label
from scipy.spatial import cKDTree

from components.road.surface.layout import surfaces
from mcity import BACKBONE, ROOT

X, Y = (-60, 200), (-50, 372)
REAL, FADE = .009, 15.          # smooth height error of the present road against July, metres, and the distance over which it fades
SPOT, NEXT = .009, 1.3          # bumps and false readings of one spot
POSES = [(34, 148, 66, 180), (129.5, 57.5, 133.5, 76)]    # g 4981 to 4999 and g 1745 to 1760: the camera rises 8 and 10 cm above a road that is even in November
TEXTURE, PAINT = .0125, .005    # noise of one reading of the texture; of a piece of a line, on top of its own uncertainty
CLEAR = .13                     # smallest agreement of the photos of one drive
RIM = 1.5                       # width beside the paving over which the correction runs out, metres
FAR = 2.5                       # no correction farther than this from a reading


def readings(texture, lines):
    """x, y, height error, its uncertainty, source (0 texture, 1 lines), all of July. ground_height.py writes November first, then July."""
    out = [(*r[:2], r[7], TEXTURE, 0) for f in texture for r in json.loads(f.read_text()) if r[7] is not None and r[8] > CLEAR and abs(r[7]) < .08]
    out += [(*a['xy'], a['up'], np.hypot(a['sure'][1], PAINT), 1) for f in lines for a in json.loads(f.read_text()) if a['sure'][1] < .011 and a['photos'] > 25 and abs(a['up']) < .08]
    out = np.array(out)
    for x0, y0, x1, y1 in POSES:
        out = out[~((out[:, 0] > x0) & (out[:, 0] < x1) & (out[:, 1] > y0) & (out[:, 1] < y1))]
    return out


def kernel(d, size, fade):
    d = d/(fade/1.7)                    # Matern 3/2: smooth like a graded surface
    return size**2*(1+d)*np.exp(-d)


def estimate(p, at, tile=20., reach=10.):
    """Height error at the places `at` and its uncertainty."""
    mean, sigma = np.zeros(len(at)), np.full(len(at), REAL)
    tree = cKDTree(p[:, :2])
    for key in np.unique(np.floor(at/tile), axis=0):
        here = np.flatnonzero((np.floor(at/tile) == key).all(1))
        low, high = at[here].min(0)-reach, at[here].max(0)+reach
        q = p[(p[:, :2] >= low).all(1) & (p[:, :2] <= high).all(1)]
        if len(q) < 3:
            continue
        d = np.linalg.norm(q[:, None, :2]-q[None, :, :2], axis=2)
        k = kernel(d, REAL, FADE)+kernel(d, SPOT, NEXT)
        cross = kernel(np.linalg.norm(at[here][:, None]-q[None, :, :2], axis=2), REAL, FADE)
        w = np.ones(len(q))
        for _ in range(6):              # a reading far from its neighbours' estimate loses its weight
            noise = q[:, 3]**2/w
            inverse = np.linalg.inv(k+np.diag(noise))
            left = noise*(inverse@q[:, 2])          # reading minus estimate
            w = np.maximum(1/(1+(left/(2*q[:, 3]))**2)**2, 1e-3)
        mean[here] = cross@(inverse@q[:, 2])
        sigma[here] = np.sqrt(np.maximum(REAL**2-np.einsum('ij,jk,ik->i', cross, inverse, cross), 0))
    return mean, sigma, tree


def explained(p, hidden, label):
    """How much of hidden readings the others explain."""
    seen, test = p[~hidden], p[hidden]
    test = test[cKDTree(seen[:, :2]).query(test[:, :2])[0] < 1.5]
    guess, sigma, _ = estimate(seen, test[:, :2])
    real = np.clip(test[:, 2], -.05, .05)
    slope = (guess*real).sum()/(guess**2).sum()
    big = abs(guess) > .006
    print(f'{label}: {len(test)} hidden readings; mean square {1e4*np.mean(real**2):.2f} cm², after the correction {1e4*np.mean((real-guess)**2):.2f}; they ask for {slope:.2f} of it. '
          f'Where it moves the road by more than 0.6 cm ({big.sum()}): {1e4*np.mean(real[big]**2):.2f} -> {1e4*np.mean((real-guess)[big]**2):.2f} cm², {slope if not big.any() else (guess*real)[big].sum()/(guess**2)[big].sum():.2f} of it')


def above(mesh, c):
    """Height of camera positions above the mesh, minus its middle."""
    import edge_place
    edge_place.WORK = mesh.parent
    if mesh.name != 'site.npz':
        raise SystemExit('the file must be named site.npz')
    h = c[:, 2]-edge_place.Top()(c[:, :2])
    return h-np.nanmedian(h)


def clear_areas(field, x, y, p, edges, least, mesh):
    """Zero outside the clear areas, with a smooth border; and the list of all areas above 5 mm."""
    c = np.load(BACKBONE/'sfm_full.npz')['world_from_cam0'][:, :3, 3]
    height = above(mesh, c)
    keep, areas = np.zeros(field.shape), []
    names, count = label(abs(field) > .005)
    for n in range(1, count+1):
        here = names == n
        j, i = np.nonzero(here)
        k = abs(field[here]).argmax()
        sign = np.sign(field[here][k])
        core = cKDTree(np.c_[x[i], y[j]][abs(field[here]) > .6*abs(field[here][k])])
        inside = np.flatnonzero((core.query(c[:, :2])[0] < 2.5) & np.isfinite(height))
        runs = [r for r in np.split(inside, np.flatnonzero(np.diff(inside) > 50)+1) if len(r) > 4]
        track = [1000*float(np.median(height[r])) for r in runs]
        says = [sign*p[(p[:, 4] == source)][core.query(p[p[:, 4] == source, :2])[0] < 1.5, 2] for source in range(2)]
        ground, paint = ((q > 0).mean() if len(q) > 5 else None for q in says)
        support = sum(sign*t > 3 for t in track)
        area = np.where(binary_dilation(here, iterations=3), field, 0)
        part, wide, samples, stretches = asked(edges, area, x, y, (x[i].min(), x[i].max(), y[j].min(), y[j].max()))
        firm = samples >= 12 and stretches >= 3
        missing = [('texture', ground is None or ground <= .6), ('camera', support == 0 or any(sign*t < -5 for t in track)), ('lines', (paint or 0) <= .8),
                   ('edges are against it' if firm and part+wide < .3 else 'edges', not firm or part-wide <= .3)]
        why = 'below the limit' if abs(field[here][k]) < least else ('not proven by: '+', '.join(n for n, m in missing if m)) if any(m for _, m in missing) else ''
        words = [f'{name} {100*v:.0f} % of {len(q)}' for name, v, q in zip(('texture', 'lines'), (ground, paint), says) if v is not None]
        areas.append(dict(most=float(1000*field[here][k]), at=[int(x[i][k]), int(y[j][k])], area=int(here.sum()), x=[int(x[i].min()), int(x[i].max())], y=[int(y[j].min()), int(y[j].max())],
                          track=np.round(track).tolist(), says=', '.join(words), edges=f'{part:.2f} +- {wide:.2f} of it, {samples} samples in {stretches} stretches' if stretches > 2 else f'{samples} samples, no test', kept=not why, why=why))
        if not why:
            keep = np.maximum(keep, gaussian_filter(binary_dilation(here, iterations=2).astype(float), 1.2))
    return field*np.clip(keep, 0, 1), sorted(areas, key=lambda a: (not a['kept'], -abs(a['most'])))


def asked(edges, field, x, y, box):
    """How much of the change the road edges ask for, with its error from leaving out stretches of 8 m; samples and stretches."""
    q = edges[(edges[:, 0] >= box[0]-1) & (edges[:, 0] <= box[1]+1) & (edges[:, 1] >= box[2]-1) & (edges[:, 1] <= box[3]+1)]
    move = RegularGridInterpolator((y, x), field, bounds_error=False, fill_value=0)(q[:, 1::-1])
    q, move = q[abs(move) >= .006], move[abs(move) >= .006]
    if not len(q):
        return 0., 9., 0, 0
    part = np.unique((q[:, :2]//8).astype(int), axis=0, return_inverse=True)[1].reshape(-1)

    def share(k):
        a, z, w = move[k], q[k, 2], 1.
        for _ in range(20):
            v = (w*z*a).sum()/(w*a*a).sum()
            w = 1/(1+((z-v*a)/.020)**2)**2
        return v
    count = part.max()+1
    each = np.array([share(part != n) for n in range(count)]) if count > 2 else np.zeros(1)
    return share(np.ones(len(q), bool)), np.sqrt((count-1)*each.var()) if count > 2 else 9., len(q), count


def beside(at, near):
    """1 on the paving, falling to 0 within RIM beside it: lawns and the feet of lamps were measured by themselves."""
    solid = sh.union_all([s for k, s in surfaces().items() if not k.startswith(('gravel', 'island', 'crossing')) and not s.is_empty])
    sh.prepare(solid)
    out = np.zeros(len(at))
    t = np.clip(1-sh.distance(solid, sh.points(at[near]))/RIM, 0, 1)
    out[near] = t*t*(3-2*t)
    return out


def cameras(p, mesh):
    """The height of the July front camera above the road, which no reading uses: it scatters less when the road is right."""
    c = np.load(BACKBONE/'sfm_full.npz')['world_from_cam0'][::4, :3, 3]
    h = above(mesh, c)
    keep = np.isfinite(h) & (cKDTree(p[:, :2]).query(c[:, :2])[0] < 1.5)
    for x0, y0, x1, y1 in POSES:
        keep &= ~((c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1))
    c, h = c[keep], h[keep]-np.median(h[keep])
    guess = estimate(p, c[:, :2])[0]
    big = abs(guess) > .006
    after = h-guess-np.median(h-guess)
    print(f'camera height above the road at {len(c)} places: scatter {1000*h.std():.1f} mm, after the correction {1000*after.std():.1f} mm; where it moves the road by more than 6 mm ({big.sum()}): '
          f'{1000*np.sqrt(np.mean(h[big]**2)):.1f} -> {1000*np.sqrt(np.mean(after[big]**2)):.1f} mm, it asks for {(guess*h)[big].sum()/(guess**2)[big].sum():.2f} of it')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--texture', type=Path, nargs='*', default=[])
    ap.add_argument('--lines', type=Path, nargs='*', default=[])
    ap.add_argument('--mesh', type=Path, default=ROOT/'work/site.npz', help='the ground on which the readings were taken, a file site.npz')
    ap.add_argument('--least', type=float, default=.010, help='an area must reach this somewhere, metres')
    ap.add_argument('--edges', type=Path, nargs='*', default=[], help='road edges in July photos from edge_place.py, only for the test of the areas')
    ap.add_argument('--areas', type=Path, help='write the list of areas, kept and left out')
    ap.add_argument('--calm', type=float, default=1.2, help='smoothing of the result, metres')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--output', type=Path, default=ROOT/'layout/fitted/paving_grade.json')
    opts = ap.parse_args()
    p = readings(opts.texture, opts.lines)
    print(f'{(p[:, 4] == 0).sum()} readings of the texture and {(p[:, 4] == 1).sum()} pieces of lines, all of July')
    if opts.check:
        explained(p, p[:, 4] == 1, 'texture -> lines')
        explained(p, p[:, 4] == 0, 'lines -> texture')
        cameras(p, opts.mesh)
        return
    x, y = (np.arange(a, b+1) for a, b in (X, Y))
    at = np.stack(np.meshgrid(x, y), -1).reshape(-1, 2).astype(float)
    far = cKDTree(p[:, :2]).query(at)[0]
    near = far < FAR+2
    mean = np.zeros(len(at))
    mean[near] = estimate(p, at[near])[0]
    share = np.clip((FAR+1.5-far)/1.5, 0, 1)*beside(at, near)
    field = gaussian_filter((mean*share*share*(3-2*share)).reshape(len(y), len(x)), opts.calm)
    field *= beside(at, near).reshape(field.shape) > 0              # the smoothing must not carry it farther out
    edges = np.array([(*xy, z) for f in opts.edges for e in json.loads(f.read_text()) for xy, z, q, st, wide in zip(e['xy'], e['dz'], e['q'], e['st'], e['slopes'])
                      if q > .35 and st < .1 and wide > 2]).reshape(-1, 3)
    field, areas = clear_areas(field, x, y, p, edges, opts.least, opts.mesh)
    for a in areas:
        print(f"{'kept' if a['kept'] else 'left'} {a['most']:+4.0f} mm at ({a['at'][0]}, {a['at'][1]}), {a['area']:5.0f} m2 above 5 mm, x {a['x']}, y {a['y']}; camera of each July passage {a['track']} mm; agree: {a['says']}; edges ask for {a['edges']}. {a['why']}")
    if opts.areas:
        opts.areas.write_text(json.dumps(areas))
    old = json.loads(opts.output.read_text())['rows'] if opts.output.exists() else []
    for x0, y0, mm in old:                              # the readings were taken on a mesh that already contains it
        field[y0-Y[0], x0-X[0]:x0-X[0]+len(mm)] += np.array(mm)*.001
    mm = np.rint(field*1000).astype(int)
    rows = []
    for j in np.flatnonzero(mm.any(1)):
        used = np.flatnonzero(mm[j])
        for run in np.split(used, np.flatnonzero(np.diff(used) > 3)+1):
            rows.append([int(x[run[0]]), int(y[j]), mm[j, run[0]:run[-1]+1].tolist()])
    opts.output.write_text(json.dumps(dict(frame='MAP metres. Second correction of the paving in millimetres on a 1 m grid, on top of road_grade.json: x of the first value, y, values eastward. '
                                           'Written by scripts/measure/paving_grade.py.', x=X, y=Y))[:-1]+', "rows": [\n '
                           + ',\n '.join(json.dumps(r, separators=(',', ':')) for r in rows)+'\n]}\n')
    a = abs(mm)
    print(f'corrected {(a > 5).sum()} m² by more than 5 mm, {(a > 10).sum()} m² by more than 10 mm, {(a > 20).sum()} m² by more than 20 mm; from {mm.min()} to {mm.max()} mm')


if __name__ == '__main__':
    main()
