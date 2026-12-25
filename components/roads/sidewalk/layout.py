"""Surveyed paths, curb openings and pedestrian landing profiles."""
import json
import numpy as np
import shapely as sh
import shapely.ops
from scipy.ndimage import gaussian_filter1d
from mcity import ROOT

PLAN = json.loads((ROOT/'layout/pedestrian.json').read_text())

FOOT = .08       # share of the climb that is left as a lip at the gutter
FLUSH = .02      # the same where the heights of the plate are measured
CLIMB = .115     # climb of a ramp, gutter to walk
PATH = .024      # standard height of the low paths through medians, their plates included


def panel(x, y, angle, width, depth):
    a = np.radians(angle)
    u = np.array([np.cos(a), np.sin(a)]) * width/2
    v = np.array([-np.sin(a), np.cos(a)]) * depth/2
    return sh.Polygon([x, y] + np.array([-u-v, u-v, u+v, -u+v]))


def warning(item):
    """Warning surface of a ramp: a rectangle, or the measured outline of cut or curved plates."""
    if 'outline' in item:
        return sh.Polygon(item['outline'])
    return panel(*item['panel']) if 'panel' in item else None


def dropped(ramp, area, pad, reach=1.2, step=.05):
    """The curb runs on across a ramp, flush with the gutter. Its back joint is the front of the warning surface."""
    bands = []
    for line in sh.get_parts(sh.line_merge(area.boundary.intersection(ramp.buffer(.02)))):
        if line.length < 4*step:
            continue
        s = np.linspace(0, line.length, int(line.length/step)+1)
        xy = sh.get_coordinates(sh.line_interpolate_point(line, s))
        t = sh.get_coordinates(sh.line_interpolate_point(line, np.minimum(s+.15, line.length)))
        t -= sh.get_coordinates(sh.line_interpolate_point(line, np.maximum(s-.15, 0)))
        n = np.c_[-t[:, 1], t[:, 0]]/np.linalg.norm(t, axis=1)[:, None]
        if sh.contains_xy(area, *(xy+.05*n).T).mean() < .5:
            n = -n
        rays = sh.linestrings(np.stack([xy, xy+reach*n], axis=1))
        width = sh.distance(sh.points(xy), sh.intersection(rays, pad))
        hit = np.flatnonzero(np.isfinite(width))
        if not len(hit):
            continue
        # Rays that meet the side of a plate say nothing about its front.
        front = hit[np.abs(np.gradient(width[hit])) < .5*step] if len(hit) > 2 else hit
        hit = front if len(front) else hit
        # Beside the plates the joint keeps the distance it has at their corners.
        width = np.maximum(gaussian_filter1d(np.interp(s, s[hit], width[hit]), 2), .03)+.015
        bands.append(sh.make_valid(sh.Polygon(np.r_[xy-.02*n, (xy+width[:, None]*n)[::-1]])))
    # Close the slits that sampling leaves beside the plates.
    joined = sh.union_all([*bands, pad]).buffer(.04, join_style='mitre').buffer(-.04, join_style='mitre')
    return joined.intersection(ramp).difference(pad)


def crossings(layers, blocks, edges, perimeter):
    """The ramp goes across the full riser. The gutter stays at street level."""
    walk = layers['sidewalk']
    pads = [layers['sidewalk_pad']]
    cuts = [layers['sidewalk_cut']]
    warnings = [layers['sidewalk_tactile']]
    openings, sills, flush = [], [], []
    for item in PLAN['ramps'].values():
        # Flush ramps also cover the gutter pan.
        bounds = edges[item['block']]['joint'] if item.get('flush') else blocks[item['block']]
        pad = warning(item)
        opening = perimeter(item['walk'])
        if pad is not None:  # The plate never sticks out of its landing.
            opening = opening.union(pad.buffer(.02, join_style='mitre'))
        openings.append(opening)
        ramp = opening.intersection(bounds)
        walk = walk.union(ramp)
        if pad is not None:
            pads.append(pad.intersection(ramp))
            if not item.get('flush'):
                sills.append(dropped(ramp, bounds, pads[-1]))
        elif item.get('band'):  # The casting keeps its width where the curb is only dropped.
            sills.append(layers['curb'].intersection(opening))
    # A path through a median also opens its gutter pan.
    medians = sh.union_all([v['joint'] for k, v in edges.items() if k.startswith('median') or k == 'refuge'])
    for name, item in PLAN['cut_throughs'].items():
        opening = sh.union_all([perimeter(item['walk']), *(panel(*spec).buffer(.02, join_style='mitre') for spec in item['panels'])])
        cut = opening.intersection(medians)
        if name in ('boulevard','west_median','east_median'):
            # Raised returns run down the sides of the path only.
            sides = opening.buffer(.16).difference(opening).intersection(layers['island'])
            layers['curb'] = layers['curb'].union(sides)
        openings.append(opening)
        plates = [panel(*spec).intersection(cut) for spec in item['panels']]
        warnings += plates
        if name in ('boulevard','roundabout'):
            # The gutter and the flush curb go on across both ends of the path.
            owner = max((v for k, v in edges.items() if k.startswith('median')), key=lambda v: v['joint'].intersection(opening).area)
            cut = opening.intersection(owner['area'])
            flush += [dropped(cut, owner['area'], plate).intersection(plate.buffer(1.2)) for plate in plates]
        cuts.append(cut)
    layers['sidewalk'] = walk
    layers['sidewalk_pad'] = sh.union_all(pads)
    layers['sidewalk_cut'] = sh.union_all(cuts)
    layers['sidewalk_tactile'] = sh.union_all(warnings)
    layers['curb'] = layers['curb'].difference(sh.union_all(openings))
    others = sh.union_all([layers['sidewalk_pad'], layers['sidewalk_tactile'], layers['curb']])
    layers['curb_drop'] = sh.union_all(sills).difference(others)
    layers['curb_path'] = sh.union_all(flush).difference(sh.union_all([others, layers['curb_drop']]))


def incline(run, plate, lift, toe, back):
    """Share of the climb along a ramp whose warning plate has measured heights at its front and back edge."""
    line = sh.LineString([toe, back])
    ends = sorted(line.project(sh.points(sh.get_coordinates(line.intersection(plate))))/line.length)
    return np.interp(run, [0, ends[0], ends[-1], 1], [0, lift[0]/CLIMB, lift[1]/CLIMB, 1])


def ramp_folds():
    """Lines across the curb where a measured short flare begins and ends, as mesh constraints."""
    lines = []
    for ramp in PLAN['ramps'].values():
        if 'flare' in ramp:
            toe, back = np.reshape(ramp['axis'], (2, 2))
            u = (back-toe)/np.linalg.norm(back-toe)
            start, width = ramp['flare']
            lines += [sh.LineString(toe+side*across*np.array([-u[1], u[0]])+np.array([[-.25], [.6]])*u)
                      for side in (-1, 1) for across in (start, start+width/2, start+width)]
    return lines


def ramp_scale(xy):
    """Shared vertex factors for walk, curb, vertical returns and warning panels."""
    factor = np.ones(len(xy))
    for ramp in PLAN['ramps'].values():
        axes = np.reshape(ramp['axis'], (-1, 2, 2))
        lifts = ramp.get('lift') or [None]*len(axes)
        if len(axes) == 1 and lifts[0] is not None:
            lifts = [lifts]
        foot = FOOT if 'lift' not in ramp else FLUSH
        climbs, sides, weights = [], [], []
        for (toe, back), lift in zip(axes, lifts, strict=True):
            axis = back-toe
            length = np.linalg.norm(axis)
            u = axis/length
            d = xy-toe
            run = (d @ u)/length
            across = np.abs(d @ [-u[1], u[0]])
            climb = np.clip((run-.14)/.86, 0., 1.) if lift is None else incline(run, warning(ramp), lift, toe, back)
            # The riser returns to full height at the two flared sides.
            start, width = ramp.get('flare', (.97, .62))
            side = (across-start)/width
            far = (np.sum(d*d, axis=1) >= 16) | (run < -.55)
            climbs.append(np.where(far, 1., climb))
            sides.append(np.where(far, 1., side))
            weights.append(np.where(far, 0., np.exp(-(across/.4)**2)))
        if 'lift' in ramp:  # Plates in a curve differ in height: blend from one to the next.
            weights = np.array(weights)+1e-12
            slope = np.maximum((weights*climbs).sum(0)/weights.sum(0), np.min(sides, axis=0))
        else:
            slope = np.min(np.maximum(climbs, sides), axis=0)
        factor = np.minimum(factor, foot+(1-foot)*np.clip(slope, 0., 1.))
    return factor


def path_scale(xy, perimeter):
    """Factors of the low paths through medians. The curbs beside a path keep their own height."""
    factor = np.ones(len(xy))
    for path in [*PLAN['cut_throughs'].values(), PLAN['refuge']]:
        inside = np.flatnonzero(sh.contains_xy(perimeter(path['walk']).buffer(.02), *xy.T))
        plates = np.array(path['panels'], float)
        if len(plates) == 1:
            factor[inside] = np.mean(path['lift'][0])/PATH
            continue
        # From each street over its plate to the middle of the path.
        half = np.linalg.norm(plates[1, :2]-plates[0, :2])/2
        runs = []
        for k, (x, y, angle, _, depth) in enumerate(plates):
            v = np.array([-np.sin(np.radians(angle)), np.cos(np.radians(angle))])
            v *= np.sign(v @ (plates[1-k, :2]-plates[k, :2]))
            runs.append((xy[inside]-[x, y]) @ v+depth/2)
        rise = [np.interp(run, [-.2, 0, plate[4], half+plate[4]/2], [.003, *lift, path['middle']])
                for run, plate, lift in zip(runs, plates, path['lift'])]
        factor[inside] = np.where(runs[0] < runs[1], *rise)/PATH
    return factor


def verify_crossings(layers, perimeter):
    for name, item in PLAN['ramps'].items():
        for path in sh.linestrings(np.reshape(item['axis'], (-1, 2, 2))):
            assert path.intersection(layers['curb']).is_empty, name
            assert path.intersection(layers['sidewalk']).length > 1.1, name
        patch = warning(item)
        if patch is not None:
            assert patch.difference(layers['sidewalk_pad']).area < (.001 if 'panel' in item else .03), name
    for name, item in PLAN['cut_throughs'].items():
        area = perimeter(item['walk'])
        assert area.intersection(layers['curb']).area < .001, name
        for spec in item['panels']:
            assert panel(*spec).difference(layers['sidewalk_tactile']).area < .06, name  # cut at the asphalt
    for foot in sh.get_parts(layers['sidewalk_refuge']):
        seam = foot.boundary.intersection(layers['segment'].boundary.buffer(.001))
        assert seam.length >= 1.4, foot.bounds
