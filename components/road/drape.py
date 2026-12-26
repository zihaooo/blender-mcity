"""Lay flat outlines exactly on the ground mesh: every triangle is cut at the edges of the ground triangles, so nothing sinks in or floats.

Needs shapely, so it runs in the project Python, not in Blender: scripts/build/road_details.py calls it and Blender loads the result."""
import functools

import numpy as np
import shapely as sh

from mcity import ROOT
from components.road.lifts import PAINT, SINK
from components.road.sidewalk.profile import height

PAVED = ('segment', 'pad', 'intersection', 'roundabout', 'highway', 'crossing', 'sidewalk', 'curb')


@functools.lru_cache(4)
def ground(kinds=PAVED):
    """Corners (n, 3, 3) of the ground triangles whose surface name begins with one of kinds, at their real height, and a search tree."""
    s = np.load(ROOT/'work/site.npz')
    names = s['names'].astype(str)
    keep = np.isin(s['ids'], [i for i, n in enumerate(names) if n.startswith(kinds)])
    tri = s['tri'][keep]
    data = {k: s[k] for k in ('ramp', 'rim', 'tall') if k in s}
    corners = s['xyz'][tri].astype(float)
    corners[:, :, 2] += height(data, np.repeat(s['delta'][keep][:, None], 3, 1), tri)
    return corners, sh.STRtree(sh.polygons(corners[:, :, :2])), names[s['ids'][keep]]


@functools.lru_cache(4)
def painted(kinds=PAVED):
    """Which of these ground triangles carry a marking. The mesh follows the outlines of all markings."""
    with np.load(ROOT/'work/site.npz') as s:
        return s['paint_ids'][np.isin(s['ids'], [i for i, n in enumerate(s['names'].astype(str)) if n.startswith(kinds)])] >= 0


def flat(shape):
    """Triangles (n, 3, 2) of a shapely polygon."""
    parts = [t for p in sh.get_parts(shape) if p.geom_type == 'Polygon' for t in sh.get_parts(sh.constrained_delaunay_triangles(p))]
    return np.array([np.asarray(t.exterior.coords)[:3] for t in parts]).reshape(-1, 3, 2)


def outside(triangles, values, holes):
    """The parts of triangles (n, 3, 2) that lie outside holes, a shapely shape, with their values (n, 3, k)."""
    hit = sh.intersects(sh.polygons(triangles), holes)
    new, old = [triangles[~hit]], [values[~hit]]
    for t, v in zip(triangles[hit], values[hit]):
        rest = flat(sh.Polygon(t).difference(holes))
        w = np.linalg.solve((t[1:]-t[0]).T, (rest-t[0]).reshape(-1, 2).T).T.reshape(-1, 3, 2)
        new.append(rest)
        old.append((1-w.sum(2, keepdims=True))*v[0]+w @ v[1:])
    return np.concatenate(new), np.concatenate(old)


def drape(triangles, lift, values=None, kinds=PAVED):
    """triangles (n, 3, 2) in MAP metres, values (n, 3, k) at their corners (for example uv). Returns corner points (m, 3, 3) of the
    pieces on the ground, their values (m, 3, k), and which triangle each piece came from. What lies beside the ground is left out. A sheet
    that belongs above the paint lies lower where there is none, see lifts.py."""
    corners, tree, _ = ground(kinds)
    triangles = np.asarray(triangles, float)
    values = np.zeros((len(triangles), 3, 0)) if values is None else np.asarray(values, float)
    shapes = sh.polygons(triangles)
    a, b = tree.query(shapes, predicate='intersects')
    cut = sh.intersection(shapes[a], sh.polygons(corners[b][:, :, :2]))
    good = (sh.get_type_id(cut) == 3) & (sh.area(cut) > 1e-8)
    cut, a, b = cut[good], a[good], b[good]
    xy, piece = sh.get_coordinates(sh.get_exterior_ring(cut), return_index=True)
    first = np.r_[0, np.flatnonzero(np.diff(piece))+1]
    count = np.diff(np.r_[first, len(piece)])-1                    # the last point repeats the first
    fan = [(first[i], first[i]+k, first[i]+k+1, i) for i in range(len(first)) for k in range(1, count[i]-1)]     # the pieces are convex
    if not fan:
        return np.zeros((0, 3, 3)), np.zeros((0, 3, values.shape[2])), np.zeros(0, int)
    fan = np.array(fan)
    i = fan[:, 3]
    points = xy[fan[:, :3]]

    def weights(t):                                                # of the three corners of t (m, 3, 2) at points
        d = t[:, 1:]-t[:, :1]
        w = np.linalg.solve(np.swapaxes(d, 1, 2)[:, None].repeat(3, 1), (points-t[:, :1])[..., None])[..., 0]
        return np.concatenate([1-w.sum(2, keepdims=True), w], 2)
    z = np.einsum('mpc,mc->mp', weights(corners[b[i]][:, :, :2]), corners[b[i]][:, :, 2])
    z += lift-SINK*(lift > PAINT)*~painted(kinds)[b[i]][:, None]
    out = np.concatenate([points, z[..., None]], 2)
    e = points[:, 1:]-points[:, :1]
    keep = np.abs(e[:, 0, 0]*e[:, 1, 1]-e[:, 0, 1]*e[:, 1, 0]) > 2e-6     # smaller than 1 mm2: rounding could take their area away
    turn = (e[:, 0, 0]*e[:, 1, 1]-e[:, 0, 1]*e[:, 1, 0]) < 0
    v = np.einsum('mpc,mck->mpk', weights(triangles[a[i]]), values[a[i]])
    out[turn], v[turn] = out[turn][:, ::-1], v[turn][:, ::-1]
    return out[keep], v[keep], a[i][keep]
