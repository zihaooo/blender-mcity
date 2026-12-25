"""Milled grooves across the west concrete shoulder of the highway. Measures: rumble_strip in layout/roads.json. Dimensions in metres.

Every slab has its own row of grooves behind its joint, so the joints of layout/fitted/pavement_joints.json give the places."""
import json

import numpy as np
import shapely as sh

from mcity import ROOT
from components.roads.surface.layout import LAYOUT

PLAN = LAYOUT['rumble_strip']
SLOPE = (PLAN['width']-PLAN['bottom'])/2        # from the rim of a groove to its flat bottom


def centre(y):
    """Easting of the middle of the strip."""
    return np.interp(y, *zip(*PLAN['middle']))


def joints():
    """Northings at which the joints between the slabs cross the strip."""
    rows = json.loads((ROOT/'layout/fitted/pavement_joints.json').read_text())['joints']
    lines = sh.linestrings([r['line'] for r in rows if r['name'] == PLAN['joints'] and len(r['line']) == 2])
    cut = sh.intersection(lines, sh.LineString([(x, y) for y, x in PLAN['middle']]))
    return np.sort(sh.get_y(cut[sh.get_type_id(cut) == 0]))


def grooves():
    """Northing of the middle and half length of every groove, from south to north."""
    y = (joints()[:, None]+PLAN['first']+np.arange(PLAN['count'])*PLAN['pitch']).ravel()
    rows = [np.c_[part, np.full(len(part), s['length']/2)] for s in PLAN['stretches'] for part in [y[(y > s['from']) & (y < s['to'])]]]
    return np.concatenate(rows).T


def constraints():
    """Rim and bottom of every groove as closed outlines for the triangles of the ground."""
    y, half = grooves()
    x = centre(y)
    return sh.MultiPolygon([sh.box(a-h+s, b-w+s, a+h-s, b+w-s) for a, b, h in zip(x, y, half) for w in [PLAN['width']/2] for s in (0, SLOPE)])


def mill(xy, z):
    """Lowers the bottom of every groove. xy: all corners of the ground mesh, z: their heights, changed in place."""
    x, y = xy.T
    middle, half = grooves()
    near = np.searchsorted((middle[1:]+middle[:-1])/2, y)
    bottom = (np.abs(y-middle[near]) < PLAN['bottom']/2+.01) & (np.abs(x-centre(middle[near])) < half[near]-SLOPE+.01)
    z[bottom] -= PLAN['depth']
    assert np.bincount(near[bottom], minlength=len(middle)).min() >= 4      # more where an outline crosses a groove
