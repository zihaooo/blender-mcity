"""Robust regularised fit to ground features in the drive SfM reconstruction."""
import numpy as np
from scipy import sparse
from scipy.interpolate import RectBivariateSpline, RegularGridInterpolator
from scipy.spatial import cKDTree
import shapely as sh

from . import BACKBONE, FITTED, ROOT, WORK
import json

# Uniform knots, in MAP metres. Fit second differences, including mixed
# differences, so there is no preferred street orientation.
X = np.arange(-80., 231., 2)
Y = np.arange(-80., 411., 2)


def observations(xy):
    u, v = ((xy - [X[0], Y[0]]) / 2).T
    i, j = u.astype(int), v.astype(int)
    assert (i >= 0).all() and (i < len(X)-1).all()
    assert (j >= 0).all() and (j < len(Y)-1).all()
    x, y = u-i, v-j
    w = np.c_[(1-x)*(1-y), x*(1-y), y*(1-x), x*y]
    col = (i+j*len(X))[:, None] + [0, 1, len(X), len(X)+1]
    return sparse.csr_matrix((w.ravel(), col.ravel(), np.arange(len(w)+1)*4),
                             shape=(len(w), len(X)*len(Y)))


def regularizer():
    def diff(n):
        return sparse.diags([-1., 1.], [0, 1], shape=(n-1, n))
    def gram(d):
        return d.T @ d
    nx, ny = len(X), len(Y)
    dx, dy = diff(nx), diff(ny)
    ix, iy = sparse.eye(nx), sparse.eye(ny)
    bend = sparse.kron(iy, gram(diff(nx-1) @ dx)) + sparse.kron(gram(diff(ny-1) @ dy), ix)
    bend += 2 * sparse.kron(gram(dy), gram(dx))
    slope = sparse.kron(iy, gram(dx)) + sparse.kron(gram(dy), ix)
    return bend.tocsr() + .015*slope.tocsr()


def verge():
    """Measured correction beside the pavement, bilinear on a 1 m grid; zero on the pavement."""
    data = json.loads((ROOT/'layout/fitted/terrain_grade.json').read_text())
    x, y = (np.arange(data[k][0], data[k][1]+1) for k in 'xy')
    field = np.zeros((len(y), len(x)))
    for x0, y0, cm in data['rows']:
        field[y0-y[0], x0-x[0]:x0-x[0]+len(cm)] = np.array(cm)*.01
    return RegularGridInterpolator((y, x), field, bounds_error=False, fill_value=0.)


def corrections():
    """What the fits miss on banks, ditches and narrow lawns, bilinear on a 0.25 m grid (scripts/measure/ground_correction.py)."""
    data = json.loads((ROOT/'layout/fitted/ground_corrections.json').read_text())
    x, y = (np.arange(data[k][0], data[k][1]+data['step']/2, data['step']) for k in 'xy')
    field = np.zeros((len(y), len(x)))
    for x0, y0, mm in data['rows']:
        i, j = (round((a-b[0])/data['step']) for a, b in ((x0, x), (y0, y)))
        field[j, i:i+len(mm)] = np.array(mm)*.001
    return RegularGridInterpolator((y, x), field, bounds_error=False, fill_value=0.)


def road_grade():
    """Measured correction under the roads, gravel and walks, a cubic spline on a 1 m grid: the fit of road_grade.py and what paving_grade.py and edge_grade.py add."""
    parts = []
    for name in ('road_grade', 'paving_grade', 'edge_grade'):
        data = json.loads((ROOT/f'layout/fitted/{name}.json').read_text())
        x, y = (np.arange(data[k][0], data[k][1]+1) for k in 'xy')
        field = np.zeros((len(y), len(x)))
        for x0, y0, mm in data['rows']:
            field[y0-y[0], x0-x[0]:x0-x[0]+len(mm)] = np.array(mm)*.001
        parts.append(RectBivariateSpline(y, x, field))
    # RectBivariateSpline repeats its border value outside the grid; the field is zero there.
    return lambda xy: sum(s.ev(xy[..., 1], xy[..., 0]) for s in parts)


def rolled_curb(xy):
    """Rise of the painted roundabout disk over its rolled curb, from [radius, height] in roads.json."""
    south = json.loads((ROOT/'layout/roads.json').read_text())['roundabouts']['south']
    r = np.hypot(xy[..., 0]-south['centre'][0], xy[..., 1]-south['centre'][1])
    return np.interp(r, *np.transpose(south['profile'])) if 'profile' in south else 0.*r


def test_slab(ground):
    """The ground with the concrete hump on the south-east pad: a level top and four even slopes with straight ridges
    between its measured corners."""
    data = json.loads((ROOT/'layout/roads.json').read_text())
    foot, top = np.array(data['test_slab']), np.array(data['test_slab_top']['corners'])
    low, high = ground(foot), data['test_slab_top']['z']

    def side(p, i):
        """Position along the foot and up the slope, both 0 to 1, of points on one side."""
        k = (i+1) % len(foot)
        a, b, c = foot[k]-foot[i], top[i]-foot[i], top[k]-top[i]-foot[k]+foot[i]
        u, v = np.full((2, len(p)), .5)
        for _ in range(12):
            miss = foot[i]+u[:, None]*a+v[:, None]*b+(u*v)[:, None]*c-p
            du, dv = a+v[:, None]*c, b+u[:, None]*c
            det = du[:, 0]*dv[:, 1]-du[:, 1]*dv[:, 0]
            u = u-(miss[:, 0]*dv[:, 1]-miss[:, 1]*dv[:, 0])/det
            v = v-(du[:, 0]*miss[:, 1]-du[:, 1]*miss[:, 0])/det
        return np.clip(u, 0, 1), np.clip(v, 0, 1), k

    def blend(xy):
        xy = np.asarray(xy, float)
        out = np.array(ground(xy), float)
        out[sh.intersects_xy(sh.Polygon(top), xy[..., 0], xy[..., 1])] = high
        for i in range(len(foot)):
            on = sh.intersects_xy(sh.Polygon([foot[i], foot[(i+1) % len(foot)], top[(i+1) % len(foot)], top[i]]), xy[..., 0], xy[..., 1])
            if on.any():
                u, v, k = side(xy[on], i)
                edge = (1-u)*low[i]+u*low[k]
                # The foot follows the waves of the pad, which fade out over the lowest fifth of the slope.
                t = np.clip(v/.2, 0, 1)
                waves = ground(foot[i]+u[:, None]*(foot[k]-foot[i]))-edge
                out[on] = (1-v)*edge+v*high+(1-t*t*(3-2*t))*waves
        return out
    return blend


def hill():
    """Grassy hill beyond the east fence: its height, and its weight, which is zero inside the fence."""
    data = json.loads((ROOT/'layout/hill.json').read_text())
    x, y = (np.arange(data[k][0], data[k][1]+1, data['step']) for k in 'xy')
    height = RectBivariateSpline(y, x, data['z'])
    fence = sh.LineString(data['fence'])
    (x0, y0), (x1, y1) = data['fence'][0], data['fence'][-1]
    beyond = sh.Polygon([*data['fence'], (x[-1]+9, y1), (x[-1]+9, y0)])
    sh.prepare(beyond)

    def blend(xy, base):
        xy, base = np.asarray(xy, float), np.array(base, float)
        near = (xy[..., 0] > x[0]) & (xy[..., 1] > y0) & (xy[..., 1] < y1)
        if near.any():
            q = xy[near]
            t = np.clip((sh.distance(fence, sh.points(q))-.3)/2, 0, 1)*sh.contains_xy(beyond, q)
            t *= np.clip((q[:, 1]-y0)/5, 0, 1)*np.clip((y1-q[:, 1])/8, 0, 1)
            t = t*t*(3-2*t)
            base[near] += t*(height.ev(q[:, 1], q[:, 0])-base[near])
        return base
    return blend


def cover_spots():
    """Places where the ground meets a cover (scripts/measure/cover_ground.py), one row each: number, x, y, radius of the iron, height,
    slope to the east and north, and the outer radius in 16 directions, from east over north."""
    path = ROOT/'layout/fitted/cover_ground.json'
    return np.array(json.loads(path.read_text())['spots'], float) if path.exists() else np.empty((0, 23))


def reach(spot, angle):
    """Radius of the level rim and outer radius of a spot in these directions. Close to paving the rim gets narrow, so that no step arises."""
    iron, outer = spot[3], np.interp(angle, np.arange(16)*np.pi/8, spot[7:], period=2*np.pi)
    return np.minimum(np.clip(outer-.3, iron+.02, iron+.08), outer-.1), outer


def share(spot, xy):
    """1 on the level rim of a spot, 0 from its outer radius on."""
    x, y = xy[..., 0]-spot[1], xy[..., 1]-spot[2]
    away = np.hypot(x, y)
    out = np.zeros(away.shape)
    near = away < spot[7:].max()
    inner, outer = reach(spot, np.arctan2(y[near], x[near]))
    t = np.clip((outer-away[near])/(outer-inner), 0, 1)
    out[near] = t*t*(3-2*t)
    return out


def beside_covers(ground):
    """The ground, level with the covers that lie in grass or gravel."""
    spots = cover_spots()

    def blend(xy):
        xy = np.asarray(xy, float)
        base = np.array(ground(xy), float)
        out = base.copy()
        for spot in spots:
            _, x, y, _, z, east, north = spot[:7]
            out += share(spot, xy)*(z+east*(xy[..., 0]-x)+north*(xy[..., 1]-y)-base)
        return out
    return blend


def surface(include_n24=True, terrain=True, road=True, hump=True, covers=True):
    """Evaluate continuous grade and cross-slope on arbitrary MAP xy arrays. hump: with the concrete slab on the south-east pad.
    covers: level with the covers that lie in grass or gravel."""
    grid = np.load(FITTED / 'ground.npz')['height']
    # At the undriven eastern bend a cluster of elevated SfM features
    # pulls the fitted grade up. Blend the surveyed profiles at the knots.
    profile = json.loads((ROOT/'layout/east_grade.json').read_text())
    east = RectBivariateSpline(profile['y'],profile['x'],profile['z'],s=.012)
    def fade(u):
        t = np.clip(u,0,1)
        return t*t*(3-2*t)
    x,y = np.meshgrid(X,Y)
    weight = fade((x-129)/9)*fade((173-x)/13)*fade((y-106)/10)*fade((156-y)/12)
    grid += weight*(east(Y,X)-grid)
    # Opposing views at g1781 and g1806 constrain the merge shoulder.
    # The grade at the outside white line is higher than the extrapolation
    # from the driven lane. Limit the correction to the shoulder and taper
    # it before the gravel spur, with no new knots along the lane.
    ramp = fade((x-125)/4.3)*fade((133-x)/2.7)
    rise = .074*fade((y-89)/14)+.075*fade((y-104)/11)
    grid += ramp*rise*fade((128-y)/10)
    # The unconstrained fit between the two driven lanes was concave
    # across the town streets. Opposing views of the stencils constrain
    # the crowns. SfM ground returns constrain the fall to the gutters.
    town = json.loads((ROOT/'layout/town_grade.json').read_text())
    for patch in town['crowns']:
        offsets = RectBivariateSpline(patch['y'], patch['x'], patch['dz_cm'])
        grid += offsets(Y,X)*.01
    if include_n24:
        # Service forecourt, measured from the November pavement and sill
        # heights. Blend at the yard perimeter to leave the driven lane intact.
        yard = fade((-x-18)/9)*fade((x+59)/11)*fade((y-180)/10)*fade((233-y)/11)
        profile = json.loads((ROOT/'layout/roads.json').read_text())['yard_grade']
        target = np.interp(y, *np.asarray(profile).T) + .004*(x+29)
        grid += yard*(target-grid)
        # Local changes measured in November, tapered back to the July DTM.
        patches = json.loads((ROOT / "layout/fitted/n24_grade.json").read_text())
        for x0, y0, mm in patches["patches"]:
            i, j = int((x0-X[0])/2), int((y0-Y[0])/2)
            grid[j:j+len(mm), i:i+len(mm[0])] += np.array(mm)*.001
    # Residuals on the two-metre knot grid from SfM ground points and
    # calibrated foot contacts at the east repair and north crossing.
    for x0,y0,offsets in json.loads((ROOT/'layout/roads.json').read_text())['shoulder_grade_mm']:
        i,j = np.searchsorted(X,x0),np.searchsorted(Y,y0)
        assert X[i]==x0 and Y[j]==y0
        grid[j:j+len(offsets),i:i+len(offsets[0])] += np.asarray(offsets)*.001
    spline = RectBivariateSpline(Y, X, grid)
    parts = [lambda xy: spline.ev(xy[..., 1], xy[..., 0])]
    if road:
        parts += [road_grade(), rolled_curb]
    if terrain:
        beside = verge()
        parts.append(lambda xy: beside(xy[..., ::-1]))
    if terrain and road:
        local = corrections()
        parts.append(lambda xy: local(xy[..., ::-1]))
    if not terrain:
        return lambda xy: sum(part(xy) for part in parts)
    rise = hill()
    ground = lambda xy: rise(xy, sum(part(xy) for part in parts))
    if covers and road:
        ground = beside_covers(ground)
    return test_slab(ground) if hump else ground


def fit():
    track = np.load(BACKBONE / "sfm_full.npz")["world_from_cam0"][:, :3, 3]
    points = np.load(BACKBONE / "sfm_backbone.npz")["xyz"]
    points = points[((points > [-76, -76, -9]) & (points < [226, 406, 16])).all(axis=1)]
    dist, k = cKDTree(track[:, :2]).query(points[:, :2])
    # Estimate front camera height using a narrow swath along the tyre path.
    dz = track[k, 2] - points[:, 2]
    camera_height = np.median(dz[(dist < 1.1) & (dz > 1.35) & (dz < 1.85)])
    track[:, 2] -= camera_height
    print(f"Estimated front camera height {camera_height:.3f} m")
    # Balance repeated observations in places where the car stops.
    def cell_weight(p):
        _, index, n = np.unique(np.floor(p[:, :2]).astype(int), axis=0,
                                return_inverse=True, return_counts=True)
        return 1/n[index]
    a, b = observations(track[:, :2]), observations(points[:, :2])
    reg = regularizer()
    w = cell_weight(track)*3
    fixed = a.T @ sparse.diags(w) @ a
    rhs = a.T @ (w * track[:, 2])
    z = sparse.linalg.spsolve(fixed + 8*reg, rhs)
    # Iteratively admit nearby ground tracks. Points on facades, signs and
    # foliage cannot pull the surface upward through sheer feature count.
    for tolerance, stiffness in [(.52, 6), (.32, 3), (.21, 2), (.17, 2)]:
        delta = points[:, 2] - b @ z
        sigma = tolerance + np.minimum(.55, np.maximum(dist - 7, 0)*.036)
        use = (delta > -1.35*sigma) & (delta < sigma)
        weights = cell_weight(points[use]) / (1 + (delta[use]/(.55*sigma[use]))**2)
        take = b[use]
        z = sparse.linalg.spsolve(fixed + stiffness*reg + take.T @ sparse.diags(weights) @ take,
                                   rhs + take.T @ (weights*points[use, 2]))
    height = z.reshape(len(Y), len(X))
    print('Grid range (m)', height.min(), height.max(), 'support', use.sum())
    print('Track residuals P50/P95/max (m)', np.percentile(abs(a@z-track[:, 2]), [50, 95, 100]))
    print('Supported SfM residuals P50/P95 (m)', np.percentile(abs((b@z-points[:, 2])[use]), [50, 95]))
    np.savez(FITTED / 'ground.npz', height=height, support=points[use], camera_height=camera_height)


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True)
    fit()
