"""Surveyed paths, curb openings and pedestrian landing profiles."""
import json
import numpy as np
import shapely as sh
from mcity import ROOT

PLAN = json.loads((ROOT/'layout/pedestrian.json').read_text())


def panel(x, y, angle, width, depth):
    a = np.radians(angle)
    u = np.array([np.cos(a), np.sin(a)]) * width/2
    v = np.array([-np.sin(a), np.cos(a)]) * depth/2
    return sh.Polygon([x, y] + np.array([-u-v, u-v, u+v, -u+v]))


def crossings(layers, blocks, perimeter):
    """The ramp goes across the full riser. The gutter stays at street level."""
    walk = layers['sidewalk'].union(perimeter(PLAN['upper_walk']))
    pads = [layers['sidewalk_pad']]
    cuts = [layers['sidewalk_cut']]
    warnings = [layers['sidewalk_tactile']]
    openings = []
    for item in PLAN['ramps'].values():
        bounds = blocks[item['block']].buffer(.10)
        opening = perimeter(item['walk'])
        openings.append(opening)
        ramp = opening.intersection(bounds)
        walk = walk.union(ramp)
        if 'panel' in item:
            pads.append(panel(*item['panel']).intersection(ramp))
    medians = layers['island'].buffer(.11)
    for name, item in PLAN['cut_throughs'].items():
        opening = perimeter(item['walk'])
        cut = opening.intersection(medians)
        if name in ('boulevard','west_median','east_median'):
            # Raised returns run down the sides of the path only.
            sides = opening.buffer(.16).difference(opening).intersection(layers['island'])
            layers['curb'] = layers['curb'].union(sides)
        openings.append(opening)
        cuts.append(cut)
        for spec in item['panels']:
            warnings.append(panel(*spec).intersection(cut))
    layers['sidewalk'] = walk
    layers['sidewalk_pad'] = sh.union_all(pads)
    layers['sidewalk_cut'] = sh.union_all(cuts)
    layers['sidewalk_tactile'] = sh.union_all(warnings)
    layers['curb'] = layers['curb'].difference(sh.union_all(openings))


def ramp_scale(xy):
    """Shared vertex factors for walk, curb, vertical returns and warning panels."""
    factor = np.ones(len(xy))
    for ramp in PLAN['ramps'].values():
        toe, back = np.array(ramp['axis']).reshape(2, 2)
        axis = back-toe
        length = np.linalg.norm(axis)
        u = axis/length
        d = xy-toe
        near = np.flatnonzero(np.sum(d*d, axis=1) < 16)
        run = (d[near] @ u)/length
        across = np.abs(d[near] @ [-u[1], u[0]])
        # The riser returns to full height at the two flared sides.
        slope = np.clip(np.maximum((run-.14)/.86, (across-.97)/.62), 0., 1.)
        slope[run < -.55] = 1.
        factor[near] = np.minimum(factor[near], .08 + .92*slope)
    return factor


def verify_crossings(layers, perimeter):
    for name, item in PLAN['ramps'].items():
        path = sh.LineString(np.reshape(item['axis'], (2, 2)))
        assert path.intersection(layers['curb']).is_empty, name
        assert path.intersection(layers['sidewalk']).length > 1.5, name
        if 'panel' in item:
            patch = panel(*item['panel'])
            assert patch.difference(layers['sidewalk_pad']).area < .001, name
    for name, item in PLAN['cut_throughs'].items():
        area = perimeter(item['walk'])
        assert area.intersection(layers['curb']).area < .001, name
        for spec in item['panels']:
            assert panel(*spec).difference(layers['sidewalk_tactile']).area < .001, name
    for foot in sh.get_parts(layers['sidewalk_refuge']):
        seam = foot.boundary.intersection(layers['segment'].boundary.buffer(.001))
        assert seam.length >= 1.4, foot.bounds
