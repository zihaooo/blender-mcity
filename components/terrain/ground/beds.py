"""Terrains / ground beds: mulch around trees and bare earth in the lawn. Metres.

layout/ground_beds.json holds every bed as eight distances from a centre, one each 45 degrees from east against the clock.
Other shapes are a list of points [x, y]. A smooth closed curve runs through both. A bed with "bare_earth" and "mulch" has a rim of bare earth."""
from functools import lru_cache
import json

import numpy as np
from scipy.interpolate import CubicSpline
import shapely as sh

from mcity import ROOT

KINDS = 'bare_earth', 'mulch'     # the later one lies on top
STEP = 5.                   # degrees between the points of an outline
DENSE = .12                 # metres between the points of an outline given by points
FOOT = .35                  # width over which a mound rises from its edge, where the bed gives no "foot"


def curve(centre, distances):
    """Smooth closed outline through distances from the centre, or through points."""
    if np.ndim(distances) == 2:
        p = np.array([*distances, distances[0]], float)
        along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        return sh.Polygon(CubicSpline(along, p, bc_type='periodic')(np.arange(0, along[-1]-DENSE/2, DENSE)))
    turn = np.radians(np.linspace(0, 360, len(distances)+1))
    way = np.radians(np.arange(0, 360, STEP))
    away = CubicSpline(turn, np.r_[distances, distances[0]], bc_type='periodic')(way)
    return sh.Polygon(np.add(centre, away[:, None]*np.c_[np.cos(way), np.sin(way)]))


@lru_cache(None)
def beds():
    """Name, outline of each kind, and rise and foot of the mulch of every bed."""
    found = []
    for item in json.loads((ROOT/'layout/ground_beds.json').read_text())['beds']:
        shapes = {kind: curve(item.get('centre'), item[kind]) for kind in KINDS if kind in item}
        found.append((item['name'], shapes, (item.get('rise', 0.), item.get('foot', FOOT))))
    return found


def layers(taken):
    """Area of each kind of loose ground. Everything in "taken" (paving, curbs, stone) goes before it."""
    whole = {kind: sh.union_all([s[kind] for _, s, _ in beds() if kind in s]) for kind in KINDS}
    return {'bare_earth': whole['bare_earth'].difference(whole['mulch']).difference(taken), 'mulch': whole['mulch'].difference(taken)}


def mounds(area):
    """Outline, rise and foot of the heaps of mulch. The bare earth round them is level with the lawn. area: what the paving leaves of the mulch,
    so that a heap also runs down to a slab that cuts into it."""
    return [(sh.intersection(shapes['mulch'], area), top, foot) for _, shapes, (top, foot) in beds() if top]


def folds(area):
    """Lines inside the mounds, so that the mesh follows their shape."""
    return [shape.buffer(-foot*part).boundary for shape, _, foot in mounds(area) for part in ((.5, 1.) if foot < .6 else (.15, .35, .6, .9))]


def rise(xy, area):
    """Height of the mounds above the lawn around them."""
    h = np.zeros(len(xy))
    for shape, top, foot in mounds(area):
        mine = np.flatnonzero(sh.contains_xy(shape, *np.transpose(xy)))
        if len(mine):
            share = np.clip(sh.distance(shape.boundary, sh.points(xy[mine]))/foot, 0, 1)
            h[mine] = np.maximum(h[mine], top*share*(2-share))
    return h
