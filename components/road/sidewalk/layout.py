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
CLIMB = .115     # climb of a ramp, gutter to walk; also the standard height of the lawn beside a path through a median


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


def lowered(ramp, opening):
    """The part of an opening where the curb lies as low as the ramp: between the two foot lines. Beyond them it keeps its section."""
    if not all(ramp['flare']):
        return opening
    left, right = ramp['flare']
    return opening.intersection(sh.Polygon([*left['foot'], *right['foot'][::-1]]))


def crossings(layers, blocks, edges, perimeter, areas):
    """The ramp goes across the full riser. The gutter stays at street level."""
    walk = layers['sidewalk']
    pads = [layers['sidewalk_pad']]
    cuts = [layers['sidewalk_cut']]
    warnings = [layers['sidewalk_tactile']]
    openings, sills, flush = [], [], []
    for name, item in PLAN['ramps'].items():
        # Flush ramps also cover the gutter pan.
        bounds = edges[item['block']]['joint'] if item.get('flush') else blocks[item['block']]
        pad = warning(item)
        opening = areas[name]
        if pad is not None:  # The plate never sticks out of its landing.
            opening = opening.union(pad.buffer(.02, join_style='mitre'))
        low = lowered(item, opening) if pad is not None and not item.get('flush') else opening
        openings.append(low)
        ramp = opening.intersection(bounds)
        walk = walk.union(ramp.difference(layers['curb'].difference(low)))
        if pad is not None:
            pads.append(pad.intersection(ramp))
            if not item.get('flush'):
                sills.append(dropped(low.intersection(bounds), bounds, pads[-1]))
        elif item.get('band'):  # The casting keeps its width where the curb is only dropped.
            sills.append(layers['curb'].intersection(opening))
    # A path through a median also opens its gutter pan.
    medians = sh.union_all([v['joint'] for k, v in edges.items() if k.startswith('median') or k == 'refuge'])
    for name, item in PLAN['cut_throughs'].items():
        opening = sh.union_all([perimeter(item['walk']), *(panel(*spec).buffer(.02, join_style='mitre') for spec in item['panels'])])
        cut = opening.intersection(medians)
        if name in ('west_median','east_median'):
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


def beside(xy, line, side):
    """Distance from a bent line that leads from the street inwards, negative on its other side. Side 1 is left, -1 right.
    The first and the last piece go on beyond their ends."""
    ends = np.array(line, float)
    ends[[0, -1]] += 99*(ends[[0, -1]]-ends[[1, -2]])
    a, d = ends[:-1, None], np.diff(ends, axis=0)[:, None]
    along = np.clip(((xy-a)*d).sum(-1)/(d*d).sum(-1), 0, 1)
    across = side*(d[..., 0]*(xy-a)[..., 1]-d[..., 1]*(xy-a)[..., 0])/np.linalg.norm(d, axis=-1)
    away = np.linalg.norm(xy-a-along[..., None]*d, axis=-1)
    # Around a bend both pieces are equally far; the one that is seen more from the side knows on which side the point lies.
    near = np.argmin(away-1e-6*abs(across), axis=0), np.arange(len(xy))
    return np.copysign(away[near], across[near])


def rise(xy, flare, side):
    """Share of the full height beside a ramp: nothing up to the foot line, then evenly more up to the top line."""
    foot, top = (beside(xy, flare[k], side) for k in ('foot', 'top'))
    return np.where(foot <= 0, 0., np.where(top >= 0, 1., foot/np.maximum(foot-top, 1e-9)))


def flared(xy, across, flares, inside):
    """The same for both sides of a ramp; across is positive left of its axis. A side without a flare has a curb return, and there
    everything outside the opening keeps its full height."""
    sides = [np.where(inside, 0., 1.) if flare is None else rise(xy, flare, side) for flare, side in zip(flares, (1, -1))]
    return np.where(across >= 0, *sides)


def ramp_folds(areas, perimeter, concrete):
    """The foot and the top line of every flare, as mesh constraints on the concrete. Lines close to a plate or an outline would only
    make slivers; they begin at the corner of the plate instead."""
    items = [(ramp['flare'], warning(ramp), areas[name]) for name, ramp in PLAN['ramps'].items()]
    items += [(pair, panel(*plate), perimeter(path['walk'])) for path in [*PLAN['cut_throughs'].values(), PLAN['refuge']]
              for pair, plate in zip(path['flare'], path['panels'])]
    lines = []
    for flares, plate, area in items:
        close = sh.union_all([shape for shape in (plate, area.boundary) if shape is not None]).buffer(.04)
        for flare in flares:
            if flare:
                pieces = sh.get_parts([sh.LineString(flare[k]).intersection(concrete).difference(close) for k in ('foot', 'top')])
                pieces = pieces[sh.length(pieces) > .1]
                lines += list(pieces if plate is None else sh.snap(pieces, sh.MultiPoint(sh.get_coordinates(plate)), .06))
    return lines


def ramp_scale(xy, areas):
    """Shared vertex factors for walk, curb, vertical returns and warning panels. The areas are the openings of the ramps by name."""
    factor = np.ones(len(xy))
    for name, ramp in PLAN['ramps'].items():
        inside = sh.contains_xy(areas[name].buffer(.003), *xy.T)
        axes = np.reshape(ramp['axis'], (-1, 2, 2))
        lifts = ramp.get('lift') or [None]*len(axes)
        if len(axes) == 1 and lifts[0] is not None:
            lifts = [lifts]
        foot = ramp.get('lip', FLUSH if 'lift' in ramp else FOOT)
        climbs, weights, beyond = [], [], []
        for (toe, back), lift in zip(axes, lifts, strict=True):
            axis = back-toe
            length = np.linalg.norm(axis)
            u = axis/length
            d = xy-toe
            run = (d @ u)/length
            across = d @ [-u[1], u[0]]
            climb = np.clip((run-.14)/.86, 0., 1.) if lift is None else incline(run, warning(ramp), lift, toe, back)
            far = (np.sum(d*d, axis=1) >= 16) | (run < -.55)
            beyond.append(far)
            climbs.append(np.where(far, 1., climb))
            weights.append(np.where(far, 0., np.exp(-(across/.4)**2)))
        # The curb and the lawn return to full height at the two sides.
        toe, back = axes[len(axes)//2]
        side = flared(xy, (xy-toe) @ [toe[1]-back[1], back[0]-toe[0]], ramp['flare'], inside)
        side = np.where(np.all(beyond, axis=0), 1., side)
        if 'lift' in ramp:  # Plates in a curve differ in height: blend from one to the next.
            weights = np.array(weights)+1e-12
            climb = (weights*climbs).sum(0)/weights.sum(0)
        else:
            climb = np.min(climbs, axis=0)
        factor = np.minimum(factor, foot+(1-foot)*np.clip(np.maximum(climb, side), 0., 1.))
    return factor


def path_scale(xy, perimeter, full):
    """Factors of the low paths through medians, their sloped sides and the curb ends beside them. full is the height of the median's edge
    at every point: the concrete rises to it at the lawn."""
    factor = np.ones(len(xy))
    for path in [*PLAN['cut_throughs'].values(), PLAN['refuge']]:
        inside = sh.contains_xy(perimeter(path['walk']).buffer(.003), *xy.T)
        plates = np.array(path['panels'], float)
        half = np.linalg.norm(plates[-1, :2]-plates[0, :2])/2
        runs, sides = [], []
        for k, ((x, y, angle, _, depth), flares) in enumerate(zip(plates, path['flare'], strict=True)):
            v = np.array([-np.sin(np.radians(angle)), np.cos(np.radians(angle))])
            v *= np.sign(v @ (plates[-1-k, :2]-plates[k, :2])) or 1
            runs.append((xy-[x, y]) @ v+depth/2)
            sides.append(flared(xy, (xy-[x, y]) @ [-v[1], v[0]], flares, inside))
        if len(plates) == 1:  # One plate reaches from street to street.
            run, side = np.minimum(runs[0], plates[0, 4]-runs[0]), sides[0]
            low = np.full(len(xy), np.mean(path['lift'][0]))
        else:  # From each street over its plate to the middle of the path.
            run, side = np.minimum(*runs), np.where(runs[0] < runs[1], *sides)
            level = [np.interp(r, [-.2, 0, plate[4], half+plate[4]/2], [.003, *lift, path['middle']])
                     for r, plate, lift in zip(runs, plates, path['lift'])]
            low = np.where(runs[0] < runs[1], *level)
        # Beside the path the curb ends at the street. Further in lies the lawn.
        ends = ~inside & (np.abs(run) < .8) & (np.linalg.norm(xy-plates[0, :2], axis=1) < 2*half+3)
        side = np.clip(side, 0, 1)
        factor = np.where(inside, side+(1-side)*low/full, np.where(ends, side, factor))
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
