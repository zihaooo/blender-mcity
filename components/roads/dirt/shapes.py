"""Roads / dirt. The outlines of layout/pavement_dirt.json as triangles on the ground. Dimensions in metres."""
import json

import numpy as np
import shapely as sh

from mcity import ROOT
from components.roads.cover.shapes import outlines
from components.roads.drape import PAVED, drape, flat, outside
from components.roads.lifts import STAIN
from components.roads.surface.rumble import centre

PLAN = ROOT/'layout/pavement_dirt.json'
SIDES = {'N': ((-1, 1), (1, 1)), 'E': ((1, 1), (1, -1)), 'S': ((1, -1), (-1, -1)), 'W': ((-1, -1), (-1, 1))}


def marks():
    """Number and settings of each mark, completed from its kind. The number is its place in the list, also when others are left out."""
    plan = json.loads(PLAN.read_text())
    for number, mark in enumerate(plan['marks']):
        if plan['show_temporary'] or not mark.get('temporary'):
            yield number, plan['kinds'][mark['kind']] | mark


def turned(points, turn, centre):
    c, s = np.cos(np.radians(turn)), np.sin(np.radians(turn))
    return np.asarray(points, float) @ [[c, s], [-s, c]]+centre


def area(mark):
    """The shape of a mark, where it is half faded."""
    if 'outline' in mark:
        return sh.Polygon(mark['outline'])
    if 'centre' in mark:
        a = np.linspace(0, 2*np.pi, 33)[:-1]
        return sh.Polygon(turned(np.c_[np.cos(a), np.sin(a)]*np.array(mark['size'])/2, mark['turn'], mark['centre']))
    if 'dots' in mark:
        return sh.union_all([sh.Point(x, y).buffer(r, quad_segs=4) for x, y, r in mark['dots']])
    if 'square' in mark:
        half = mark['side']/2
        return sh.union_all([sh.LineString(turned(np.array(SIDES[k])*half, mark['turn'], mark['square'])).buffer(mark['width']/2, cap_style='square')
                             for k in mark['sides']])
    if 'ring' in mark:
        x, y, radius = mark['ring']
        return sh.Point(x, y).buffer(radius, quad_segs=90).boundary.buffer(mark['width']/2)
    return sh.LineString(mark['line']).buffer(mark['width']/2, cap_style='flat')


def faded(shape, soft):
    """Triangles of a shape and at each corner the way from its rim, 0 to soft."""
    triangles, depth = [], []
    for part in sh.get_parts(shape):
        room = sh.maximum_inscribed_circle(part).length
        inner = part.buffer(-min(soft/2, .8*room), join_style='mitre')
        outer = part.buffer(soft/2, quad_segs=3)
        for piece, core in ((inner, True), (outer.difference(inner), False)):
            t = flat(piece)
            triangles.append(t)
            depth.append(np.full(t.shape[:2], soft) if core else np.where(sh.distance(inner, sh.points(t)) < 1e-6, soft, 0.))
    return np.concatenate(triangles), np.concatenate(depth)


def heaped(mark, number):
    """The same for a heap, in rings: also the height of each corner. A round back with lumps."""
    turns, rings = np.arange(36)/36*2*np.pi, np.linspace(0, 1, 13)
    lumps = np.random.default_rng(number).normal(size=(len(rings), len(turns)))
    lumps = (lumps+np.roll(lumps, 1, 1)+np.roll(lumps, -1, 1))/2
    lumps = lumps.clip(-1, 1)
    lumps[:2] = 0                                               # the ring in the middle is a point
    half = np.array(mark['size'])/2
    at = turned(np.stack([np.cos(turns), np.sin(turns)], 1)[None]*rings[:, None, None]*(half+mark['soft']/2), mark['turn'], mark['centre'])
    height = mark['height']*(1-rings**2)[:, None]*(1+.1*lumps)
    depth = np.broadcast_to(((1-rings)*half.min()).clip(0, mark['soft'])[:, None], height.shape)
    corner = np.concatenate([at, depth[..., None], height[..., None]], 2)
    a, b = corner[:-1], corner[1:]
    c, d = np.roll(a, -1, 1), np.roll(b, -1, 1)
    t = np.concatenate([np.stack([b, d, c], 2).reshape(-1, 3, 4), np.stack([b, c, a], 2)[1:].reshape(-1, 3, 4)])
    return t[:, :, :2], t[:, :, 2], t[:, :, 3]


def grooves(mark):
    """The same for the dirt in the rumble strip: one sheet over all its slabs. depth follows the share of dirt that scripts/measure/groove_dirt.py
    read in each groove and on each ridge: much dirt covers a place, little dirt lies there in patches."""
    read = json.loads((ROOT/'layout/fitted'/mark['read']).read_text())
    at = np.array(read['places'])
    y = (at[:, :1]+at[:, 1:2]*(-1, 1)).ravel()
    across = at[:, 2].repeat(2)[:, None]*[read['across'][0]-.15, *read['across'], 1]       # clean at both sides
    share = np.pad(at[:, 3:].repeat(2, 0), ((0, 0), (1, 1)))
    corner = np.stack([centre(y)[:, None]+across, np.repeat(y[:, None], across.shape[1], 1), np.where(share > 0, .1+.75*share, -.1)*mark['soft']], 2)
    a, b, c, d = corner[:-1, :-1], corner[:-1, 1:], corner[1:, 1:], corner[1:, :-1]
    t = np.concatenate([np.stack([a, b, c], 2), np.stack([a, c, d], 2)]).reshape(-1, 3, 3)
    t = t[(t[:, :, 2].max(1) > 0) & (np.ptp(t[:, :, 1], 1) < 1)]                          # not across the bridge
    return t[:, :, :2], t[:, :, 2]


def sheets():
    """Yields (number, material, points (n, 3, 3), uv (n, 3, 2)) for scripts/build/road_details.py. uv: MAP x, and metres from the rim."""
    covers = outlines(.005)
    for number, mark in marks():
        if 'height' in mark:
            triangles, depth, height = heaped(mark, number)
        else:
            triangles, depth = grooves(mark) if 'read' in mark else faded(area(mark), mark['soft'])
            height = np.zeros_like(depth)
        triangles, values = outside(triangles, np.stack([triangles[:, :, 0], depth, height], 2), covers)
        points, values, _ = drape(triangles, STAIN, values, PAVED+('gravel',)*mark.get('on_gravel', False))
        if not len(points):
            raise ValueError(f"mark {number} of {PLAN.name} ({mark['name']}) does not lie on pavement")
        a, b, c = points.round(5).swapaxes(0, 1)                    # as they are stored: a cut can leave a line
        full = np.linalg.norm(np.cross(b-a, c-a), axis=1) > 0
        points, values = points[full], values[full]
        points[:, :, 2] += values[:, :, 2]
        yield number, mark['material'], points, values[:, :, :2]
