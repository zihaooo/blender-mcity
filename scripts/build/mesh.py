"""Triangulate once so pavement and paint share exactly the same slope breaks. Writes work/site.npz and work/foundations.npy."""
import argparse
from pathlib import Path

import numpy as np
import shapely as sh
from scipy.spatial import cKDTree
import triangle
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from mcity import BACKBONE, WORK
from mcity.ground import corrections, surface
from mcity.layout import LAYOUT, SITE, surfaces, paint, perimeter
from components.roads.sidewalk.layout import path_scale, ramp_folds, ramp_scale, verify_crossings
from components.roads.surface import rumble
from components.roads.surface.layout import crests, curb_scale, rolled_rings, slab_folds


LAWN = 1.


def triangulate(shapes, network, extra=(), fine=None):
    """Triangles that follow the outlines of the shapes and the lines in extra. Lines among the shapes would count with their end points only."""
    assert all(s.geom_type in ('Polygon', 'MultiPolygon', 'GeometryCollection') for s in shapes)
    # Node intersections before adding interior samples. Round controls to
    # centimetres to avoid almost-coincident features at clipped joins.
    lines = sh.union_all([*(s.boundary for s in shapes), *extra], grid_size=.01)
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
    data = triangle.triangulate(dict(vertices=np.vstack((nodes, grid)), segments=edges), 'pQn')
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


def components(labels, neighbors):
    # Triangle neighbours are indexed opposite each vertex.
    row, col = np.nonzero(neighbors >= 0)
    other = neighbors[row, col]
    same = labels[row] == labels[other]
    graph = coo_matrix((np.ones(same.sum()), (row[same], other[same])), shape=(len(labels),)*2)
    return connected_components(graph, directed=False)[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=WORK, help='folder for site.npz and foundations.npy')
    folder = parser.parse_args().output
    base = {'grass': SITE, **surfaces()}
    verify_crossings(base, perimeter)
    markings = paint(base)
    exact = base
    base = {k: sh.set_precision(v, .01) for k, v in base.items()}
    markings = {k: sh.set_precision(v, .01) for k, v in markings.items()}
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
    crest = crests()
    xy, tri, neighbors = triangulate([*base.values(), *markings.values(), sh.box(*LAYOUT['grate']),
                                      rumble.constraints(), *rolled_rings().geoms], base['segment'],
                                     [crest.intersection(base['curb']), *slab_folds(), *ramp_folds()], corrections())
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
    # Fine regular height samples for scripted asset foundations in Blender.
    x, y = np.meshgrid(np.arange(-75,201,.25), np.arange(-48,380,.25))
    np.save(folder/'foundations.npy', ground(np.stack([x,y], axis=-1)).astype('f'))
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
    xyz = np.c_[xy, h]
    # Curb and walk tops as measured above the gutter joint (median 11 to 12 cm).
    # Warning plates lie flush with the concrete around them.
    nominal = {'curb':.115, 'curb_drop':.115, 'curb_path':.024, 'sidewalk_cut':.024, 'sidewalk_pad':.115,
               'sidewalk_tactile':.024, 'sidewalk_refuge':.017,
               'sidewalk_warning':.008, 'sidewalk':.115, 'island':.10}
    delta = np.array([nominal.get(k, 0.) for k in names])[ids]
    ramp, path, tall = ramp_scale(xy), path_scale(xy, perimeter), curb_scale(xy, sh.union_all([v for k, v in base.items() if k.startswith('sidewalk')]))
    # The face slopes from a low lip at the gutter up to the crest line. Narrow curbs keep an upright face.
    curb = np.unique(tri[ids == names.index('curb')])
    foot = np.intersect1d(curb, np.unique(tri[(ids != names.index('curb')) & (delta == 0) & (ids != names.index('grass')) & (ids != names.index('gravel'))]))
    foot = foot[sh.distance(sh.points(xy[foot]), crest) > .025]
    ramp[foot] = np.minimum(ramp[foot], .12)
    # Grade the adjacent lawn into the walk. A vertex touching road or
    # gravel must keep the original pavement elevation and paint offset.
    rim = np.full(len(xy), np.inf)
    walking = np.flatnonzero((ids != names.index('grass')) & (delta > 0))
    np.minimum.at(rim, tri[walking], delta[walking,None])
    rim[~np.isfinite(rim)] = 0.
    rim[tri[(ids != names.index('grass')) & (delta == 0)]] = 0.
    # Lawn lies level with the top of the curb or walk behind it (3 cm above it at 0.5 m in the scans).
    # The lift fades out over LAWN metres, and towards road and gravel, which keep their own height.
    rim *= .97*ramp*np.where(rim < .05, path, tall)
    raised = np.flatnonzero(rim > 0.)
    low = np.unique(tri[(ids != names.index('grass')) & (delta == 0)])
    lawn = np.setdiff1d(np.unique(tri[ids == names.index('grass')]), np.unique(tri[ids != names.index('grass')]))
    away, nearest = cKDTree(xy[raised]).query(xy[lawn])
    street = cKDTree(xy[low]).query(xy[lawn])[0]
    rim[lawn] = rim[raised[nearest]]*np.clip(1-away/LAWN, 0, 1)*np.clip(street/LAWN, 0, 1)
    road = (ids > 0) & (delta == 0) & (ids != names.index('gravel'))
    # Clipping to whole road triangles also handles sub-centimetre rounding at curbs.
    paint_ids[~road] = -1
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
    print('Surface components', groups.max()+1, 'walls', len(i))
    from pvlib.solarposition import get_solarposition
    import pandas as pd
    time = pd.DatetimeIndex(['2026-07-02 15:11:09+00:00'])
    angles = get_solarposition(time, 42.29945165, -83.69891266, altitude=267.33)
    sun = angles[['azimuth', 'elevation']].to_numpy()[0]
    print('Mid-drive sun azimuth and elevation', sun)
    np.savez(folder/'site.npz', xyz=xyz, tri=tri, ids=ids, names=names, groups=groups,
             delta=delta, ramp=ramp, path=path, tall=tall, rim=rim, walls=walls, paint_ids=paint_ids, paint_names=list(markings), sun=sun)


if __name__ == '__main__':
    main()
