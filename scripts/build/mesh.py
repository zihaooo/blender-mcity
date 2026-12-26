"""Triangulate once so pavement and paint share exactly the same slope breaks. Writes site.npz, foundations.npy and feet.npy in work/."""
import argparse
from pathlib import Path

import numpy as np
import shapely as sh
from scipy.spatial import cKDTree
import triangle
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from mcity import BACKBONE, WORK
from mcity.ground import corrections, cover_spots, reach, share, surface
from mcity.layout import LAYOUT, SITE, surfaces, paint, perimeter
from components.road.sidewalk.layout import path_scale, ramp_folds, ramp_scale, verify_crossings
from components.road.sidewalk.profile import height as surface_height
from components.road.surface import rumble
from components.road.surface.layout import CURB, curb_lines, curb_scale, curb_share, level_curbs, openings, return_scale, rolled_rings, slab_folds, sunk
from components.terrain.ground import beds


LAWN = 1.
GRID = .002   # points are rounded to this; 1 cm would bend the short chords of tight arcs by up to 15 degrees


def round_covers(data, segments):
    """Adds points around the covers that lie in a dip. All triangles outside these circles stay as they are."""
    xy, spots = data['vertices'], cover_spots()
    if not len(spots):
        return data
    tri = data['triangles']
    edges = np.unique(np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), axis=1), axis=0)
    around = np.linspace(0, 2*np.pi, 48, endpoint=False)
    circles = sh.union_all([sh.Polygon(s[1:3]+np.c_[np.cos(around), np.sin(around)]*reach(s, around)[1][:, None]) for s in spots])
    sh.prepare(circles)
    firm = np.unique(np.r_[np.sort(segments, axis=1), edges[~sh.intersects(circles, sh.linestrings(xy[edges]))]], axis=0)
    turn = np.linspace(0, 2*np.pi, 12, endpoint=False)
    way = np.c_[np.cos(turn), np.sin(turn)]
    rings = [s[1:3]+way*r[:, None] for s in spots for inner, outer in [reach(s, turn)] for r in (inner, (inner+outer)/2, outer-.02)]
    new = np.concatenate(rings)
    close = sh.STRtree(sh.linestrings(xy[firm])).query(sh.points(new), predicate='dwithin', distance=.06)[0]
    new = np.delete(new, np.unique(close), axis=0)
    # Free samples inside the circles would come too close to the new points.
    used = np.zeros(len(xy), bool)
    used[firm] = True
    used |= ~sh.contains_xy(circles, *xy.T)
    number = np.cumsum(used)-1
    return triangle.triangulate(dict(vertices=np.r_[xy[used], new], segments=number[firm]), 'pQn')


def triangulate(shapes, network, extra=(), fine=None):
    """Triangles that follow the outlines of the shapes and the lines in extra. Lines among the shapes would count with their end points only."""
    assert all(s.geom_type in ('Polygon', 'MultiPolygon', 'GeometryCollection') for s in shapes)
    # Node intersections before adding interior samples. Round controls to
    # the grid to avoid almost-coincident features at clipped joins.
    lines = sh.union_all([*(s.boundary for s in shapes), *extra], grid_size=GRID)
    coords, part = sh.get_coordinates(sh.get_parts(sh.segmentize(lines, 1.0)), return_index=True)
    nodes, index = np.unique(coords, axis=0, return_inverse=True)
    edges = np.c_[index[:-1], index[1:]][np.diff(part) == 0]
    x, y = np.meshgrid(np.arange(-72, 225), np.arange(-73, 400))
    close = sh.contains_xy(network.buffer(2), x, y)
    use = close | ((x % 3 == 0) & (y % 3 == 0))
    grid = np.c_[x[use], y[use]].astype(float)
    if fine is not None:  # Banks, ditches and narrow lawns follow their correction every half metre.
        x, y = np.meshgrid(np.arange(-72, 225, .5), np.arange(-73, 400, .5))
        size = abs(fine(np.stack([y, x], -1)))
        whole = (x % 1 == 0) & (y % 1 == 0)
        grid = np.unique(np.r_[grid, np.stack([x, y], -1)[(size > .04) | (whole & (size > .01))]], axis=0)
    grid = grid[~sh.contains_xy(lines.buffer(.25, quad_segs=2), *grid.T)]
    grid[:, 0] += 1e-6*grid[:, 1]   # a square has two equal diagonals; the slight shear picks one, whatever else changes
    data = triangle.triangulate(dict(vertices=np.vstack((nodes, grid)), segments=edges), 'pQn')
    data = round_covers(data, data['segments'])
    xy, tri = data['vertices'], data['triangles']
    ab, ac = (xy[tri[:, i]] - xy[tri[:, 0]] for i in (1, 2))
    area = (ab[:, 0]*ac[:, 1]-ab[:, 1]*ac[:, 0])/2
    assert np.all(area > 0) and abs(area.sum() - SITE.area) < .01
    print(f'{len(tri)} triangles, footprint {area.sum():.2f} m², minimum area {area.min():.3g}')
    return xy, tri, data['neighbors']


def labels(layers, centres, initial):
    ids = np.full(len(centres), initial, dtype=int)
    for i, shape in enumerate(layers.values()):
        ids[sh.contains_xy(shape, *centres.T)] = i
    return ids


def flip_slivers(xyz, tri, neighbors, same, z, thin=.004, steep=.005):
    """Turns the long side of triangles that are thinner than `thin` in the plan but whose tip lies `steep` or more off that side in
    height: they stand upright on a curb end and show as a dark slit. Both triangles at the side must be of the same surface.
    z: height of each corner of `tri`. Changes tri and neighbors in place and returns the number of turned sides."""
    p, turned = xyz[:, :2], 0
    cross = lambda a, b, c: (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

    def steepness(corners, height):
        a, b, c = (np.r_[p[v], height[v]] for v in corners)
        normal = np.cross(b-a, c-a)
        return np.linalg.norm(normal[:2])/max(normal[2], 1e-12)

    ends = p[tri]
    sides = ends[:, [2, 0, 1]]-ends[:, [1, 2, 0]]
    length = np.linalg.norm(sides, axis=2)
    area = np.abs(sides[:, 0, 0]*sides[:, 1, 1]-sides[:, 0, 1]*sides[:, 1, 0])
    for i in np.flatnonzero(area < thin*length.max(1)):
        k = int(np.linalg.norm(p[np.roll(tri[i], -2)]-p[np.roll(tri[i], -1)], axis=1).argmax())
        n = neighbors[i, k]
        if n < 0 or not same(i, n):
            continue
        (c, a, b), m = np.roll(tri[i], -k), int(np.flatnonzero(~np.isin(tri[n], tri[i]))[0])
        d, share = tri[n, m], np.dot(p[c]-p[a], p[b]-p[a])/np.sum((p[b]-p[a])**2)
        height = dict(zip(tri[i], z[i]))
        tip = abs(height[c]-(1-share)*height[a]-share*height[b])
        if tip < steep or tip < area[i]/length[i].max() or cross(p[c], p[a], p[d]) <= 1e-9 or cross(p[c], p[d], p[b]) <= 1e-9:
            continue
        height[d] = z[n, m]
        # Only where the steeper one of the two becomes less steep.
        if max(steepness((c, a, d), height), steepness((c, d, b), height)) >= max(steepness((c, a, b), height), steepness((a, d, b), height)):
            continue
        beside = {frozenset((c, a)): neighbors[i, (k+2)%3], frozenset((b, c)): neighbors[i, (k+1)%3]}
        for j in range(3):
            beside[frozenset((tri[n, (j+1)%3], tri[n, (j+2)%3]))] = neighbors[n, j]
        for t, corners, other in ((i, (c, a, d), n), (n, (c, d, b), i)):
            tri[t], z[t] = corners, [height[v] for v in corners]
            for j in range(3):
                edge = frozenset((corners[(j+1)%3], corners[(j+2)%3]))
                neighbors[t, j] = other if edge == {c, d} else beside[edge]
                q = neighbors[t, j]
                if q >= 0 and q != other:
                    neighbors[q, int(np.flatnonzero(~np.isin(tri[q], list(edge)))[0])] = t
        turned += 1
    return turned


def components(labels, neighbors):
    # Triangle neighbours are indexed opposite each vertex.
    row, col = np.nonzero(neighbors >= 0)
    other = neighbors[row, col]
    same = labels[row] == labels[other]
    graph = coo_matrix((np.ones(same.sum()), (row[same], other[same])), shape=(len(labels),)*2)
    return connected_components(graph, directed=False)[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=WORK, help='folder for the three files')
    folder = parser.parse_args().output
    base = {'grass': SITE, **surfaces()}
    verify_crossings(base, perimeter)
    markings = paint(base)
    exact = base
    base = {k: sh.set_precision(v, GRID) for k, v in base.items()}
    markings = {k: sh.set_precision(v, GRID) for k, v in markings.items()}
    track = np.load(BACKBONE / 'sfm_full.npz')['world_from_cam0'][:, :2, 3]
    ok = sh.contains_xy(base['segment'], *track.T)
    for name in ('island', 'sidewalk', 'curb'):
        ok &= ~sh.contains_xy(base[name], *track.T)
    assert ok.all(), np.flatnonzero(~ok)
    print('All', len(track), 'drive positions on pavement')
    # The November route also uses the unpaved eastern return. A verge
    # alongside a road must never count as the vehicle path.
    from mcity import n24
    if (n24.SFM/'sfm_full.npz').exists():
        g, poses = n24.poses(False)
        x, y = poses[:, :2, 3].T
        asphalt = sh.contains_xy(base['segment'], x, y)
        access = sh.contains_xy(base['gravel'], x, y) & (x > 132) & (y > 93) & (y < 153)
        valid = (asphalt | access) & ~sh.contains_xy(sh.union_all(
            [base[k] for k in ('curb', 'island', 'sidewalk')]), x, y)
        assert valid.all(), g[~valid]
        print('N24', asphalt.sum(), 'paved and', (~asphalt & access).sum(), 'gravel')
    concrete = sh.union_all([v for k, v in base.items() if k == 'curb' or k.startswith('sidewalk')])
    xy, tri, neighbors = triangulate([*base.values(), *markings.values(), sh.Polygon(LAYOUT['grate']),
                                      rumble.constraints(), *rolled_rings().geoms], base['segment'],
                                     [curb_lines().intersection(base['curb']), *slab_folds(),
                                      *ramp_folds(openings(), perimeter, concrete), *beds.folds(base['mulch'])], corrections())
    centres = xy[tri].mean(axis=1)
    ids = labels(base, centres, 0)
    # Rounding every layer by itself leaves slits between neighbours, which would turn into slivers of grass.
    lost = np.flatnonzero(ids == 0)
    ids[lost] = labels(exact, centres[lost], 0)
    print('Slits closed', (ids[lost] > 0).sum())
    paint_ids = labels(markings, centres, -1)
    names = list(base)
    ground = surface()
    h = ground(xy)
    # Height samples on a regular grid. An object keeps its height where the ground falls or rises to a cover beside its foot: its top was
    # measured in photos. So objects stand on feet.npy, plants on foundations.npy. Only what stands on a cover itself takes the height of the cover.
    grid = np.stack(np.meshgrid(np.arange(-75,201,.25), np.arange(-48,380,.25)), axis=-1)
    height = ground(grid)
    on = np.any([np.hypot(*np.moveaxis(grid-s[1:3], -1, 0)) < s[3]+.15 for s in cover_spots()], axis=0)
    np.save(folder/'foundations.npy', height.astype('f'))
    np.save(folder/'feet.npy', np.where(on, height, surface(covers=False)(grid)).astype('f'))
    # An almost collinear constraint can amplify a sub-mm curvature
    # difference into a steep sliver. Interpolate the middle knot on the
    # long edge, without changing the xy footprint or opening any seams.
    corners = xy[tri]
    edges = np.roll(corners,1,axis=1)-np.roll(corners,2,axis=1)
    longest = np.linalg.norm(edges,axis=2).argmax(axis=1)
    a,b,c = (tri[np.arange(len(tri)),(longest+k)%3] for k in (0,1,2))
    d = xy[c]-xy[b]
    t = ((xy[a]-xy[b])*d).sum(axis=1)/(d*d).sum(axis=1)
    skinny = np.linalg.norm(xy[a]-xy[b]-d*t[:,None],axis=1)<.006
    h[a[skinny]] = (h[b]*(1-t)+h[c]*t)[skinny]
    rumble.mill(xy, h)
    h += beds.rise(xy, base['mulch'])
    xyz = np.c_[xy, h]
    # Curb and walk tops as measured above the gutter joint (median 11 to 12 cm).
    # Warning plates lie flush with the concrete around them, and so does the lawn of the medians.
    nominal = {'curb':.115, 'curb_drop':.115, 'curb_path':.115, 'sidewalk_cut':.115, 'sidewalk_pad':.115,
               'sidewalk_tactile':.115, 'sidewalk_refuge':.017,
               'sidewalk_warning':.008, 'sidewalk':.115, 'island':.115}
    delta = np.array([nominal.get(k, 0.) for k in names])[ids]
    tall = curb_scale(xy, sh.union_all([v for k, v in base.items() if k.startswith('sidewalk')]))
    ways = openings()
    ramp = np.minimum(ramp_scale(xy, ways), path_scale(xy, perimeter, CURB*tall))
    # A curb that was measured at its joints stands on level ground, and all its heights count from the joint with the road.
    full = lambda q: np.minimum(ramp_scale(q, ways), path_scale(q, perimeter, np.full(len(q), CURB)))
    firm = np.zeros(len(xy), bool)
    firm[tri[~np.isin(ids, [names.index(k) for k in ('grass', *beds.KINDS)]) & (delta == 0)]] = True
    xyz[:, 2] += level_curbs(xy, ground, full, firm)
    h = xyz[:, 2]
    # Across a curb the height follows its measured section, from nothing at the foot. A curb that is dropped at a ramp starts at nothing too.
    level = curb_share(xy)
    turned, factors = return_scale(xy, ramp, level)
    curb, drop = (np.unique(tri[ids == names.index(k)]) for k in ('curb', 'curb_drop'))
    ramp[curb] *= level[curb]
    ramp[drop[level[drop] == 0]] = 0
    ramp[turned], tall[turned] = factors, 1
    # The walk across the road lies a little higher than the asphalt, but not everywhere.
    for x, y, near in LAYOUT['crossing_walks_level']:
        ramp[np.intersect1d(tri[ids == names.index('sidewalk_refuge')], np.flatnonzero(np.hypot(*(xy-(x, y)).T) < near))] = 0
    # The loose ground of a bed follows the lawn around it.
    green = np.isin(ids, [names.index(k) for k in ('grass', *beds.KINDS)])
    # Grade the adjacent lawn into the walk. A vertex touching road or
    # gravel must keep the original pavement elevation and paint offset.
    rim = np.full(len(xy), np.inf)
    walking = np.flatnonzero(~green & (delta > 0))
    np.minimum.at(rim, tri[walking], delta[walking,None])
    rim[~np.isfinite(rim)] = 0.
    rim[tri[~green & (delta == 0)]] = 0.
    # Lawn lies level with the top of the curb or walk behind it (3 cm above it at 0.5 m in the scans).
    # The lift fades out over LAWN metres, and towards road and gravel, which keep their own height.
    rim *= .97*ramp*np.where(rim < .05, 1, tall)
    low = np.unique(tri[~green & (delta == 0)])
    turf, paved = np.unique(tri[green]), np.unique(tri[~green])
    lawn = np.setdiff1d(turf, paved)
    raised = np.intersect1d(turf, paved)
    raised = raised[rim[raised] > 0]
    away, nearest = cKDTree(xy[raised]).query(xy[lawn])
    street = cKDTree(xy[low]).query(xy[lawn])[0]
    rim[lawn] = rim[raised[nearest]]*np.clip(1-away/LAWN, 0, 1)*np.clip(street/LAWN, 0, 1)
    # The height beside a cover is measured as it is.
    for spot in cover_spots():
        rim[lawn] *= 1-share(spot, xy[lawn])
    # The gutter falls to the foot of the curb, and more so at the inlets.
    hollow = sunk(xy, level, full)
    rim -= hollow
    ramp -= hollow/(nominal['curb']*tall)
    road = ~green & (delta == 0) & (ids != names.index('gravel'))
    # Clipping to whole road triangles also handles sub-centimetre rounding at curbs.
    paint_ids[~road] = -1
    rise = surface_height(dict(ramp=ramp, rim=rim, tall=tall), np.repeat(delta[:, None], 3, 1), tri)
    print('Upright slivers turned', flip_slivers(xyz, tri, neighbors, lambda i, n: ids[i] == ids[n] and delta[i] == delta[n] and paint_ids[i] == paint_ids[n],
                                                  xyz[tri, 2]+rise))
    normals = np.cross(xyz[tri[:, 1]]-xyz[tri[:, 0]], xyz[tri[:, 2]]-xyz[tri[:, 0]])
    slope = np.linalg.norm(normals[:, :2], axis=1)/normals[:, 2]
    print('Road grade magnitude P50/P95/max', np.percentile(slope[road], [50,95,100]))
    print('Road height range', np.ptp(h[tri[road]]))
    print('Paint triangles', (paint_ids >= 0).sum())
    # Vertical returns close all raised edges, including the inside of curbs.
    i, j = np.nonzero((neighbors >= 0) & (delta[:, None] > delta[neighbors]))
    a = tri[i, (j+1)%3]
    b = tri[i, (j+2)%3]
    walls = np.c_[i, a, b, delta[neighbors[i, j]]]
    above, below = (surface_height(dict(ramp=ramp, rim=rim, tall=tall), z[:, None], walls[:, 1:3].astype(int)) for z in (delta[i], walls[:, 3]))
    walls = walls[(above-below).max(1) > 1e-5]                  # none along the foot of a curb, where both sides have the same height
    groups = components(ids, neighbors)
    # Collapse cutoffs smaller than 0.1 m² at coincident pavement boundaries into
    # the largest connected paved neighbour, keeping the triangulation intact.
    areas = np.bincount(groups, weights=normals[:, 2]/2)
    for group in np.unique(groups[(ids == names.index('segment')) & (areas[groups] < .1)]):
        mask = groups == group
        adj = neighbors[mask].ravel()
        adj = adj[(adj >= 0) & road[adj] & ~mask[adj]]
        if len(adj):
            ids[mask] = ids[adj[areas[groups[adj]].argmax()]]
    groups = components(ids, neighbors)
    # Independent road pieces on either side of intersections stay movable.
    # Group small paint strokes together by function and parent road.
    print('Surface components', groups.max()+1, 'walls', len(walls))
    from pvlib.solarposition import get_solarposition
    import pandas as pd
    time = pd.DatetimeIndex(['2026-07-02 15:11:09+00:00'])
    angles = get_solarposition(time, 42.29945165, -83.69891266, altitude=267.33)
    sun = angles[['azimuth', 'elevation']].to_numpy()[0]
    print('Mid-drive sun azimuth and elevation', sun)
    np.savez(folder/'site.npz', xyz=xyz, tri=tri, ids=ids, names=names, groups=groups,
             delta=delta, ramp=ramp, tall=tall, rim=rim, walls=walls, paint_ids=paint_ids, paint_names=list(markings), sun=sun)


if __name__ == '__main__':
    main()
