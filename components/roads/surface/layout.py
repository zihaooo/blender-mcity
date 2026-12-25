"""Roads / surface. Dimensions in metres."""



import json
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
import shapely as sh

from mcity import ROOT
from components.roads.sidewalk.layout import crossings
from components.roads.surface.edges import DATA, STEP, knots, stations, trace

LAYOUT = json.loads((ROOT / 'layout/roads.json').read_text())
SITE = sh.box(-73, -74, 225, 400)
CURB = .115    # standard height of a curb top above the gutter joint


def curve(points):
    xy = np.array(points)
    distance = np.r_[0., np.linalg.norm(np.diff(xy, axis=0), axis=1).cumsum()]
    spline = CubicSpline(distance, xy, bc_type="natural")
    return sh.LineString(spline(np.linspace(0, distance[-1], int(distance[-1]/.45)+2))).simplify(.008)


def rounded(points, radius):
    return sh.Polygon(points).buffer(-radius).buffer(radius)


def disk(centre, radius):
    return sh.Point(centre).buffer(radius, quad_segs=80)


EDGES = json.loads((ROOT / 'layout/edges.json').read_text())


def perimeter(spans):
    """Surveyed straight, quadratic and cubic segments in MAP coordinates."""
    points = [np.asarray(spans[0], dtype=float)]
    for span in spans[1:]:
        controls = np.array(span).reshape(-1, 2)
        if len(controls) == 1:
            points.append(controls[0])
            continue
        poly = np.vstack([points[-1], controls])
        length = np.linalg.norm(np.diff(poly, axis=0), axis=1).sum()
        t = np.linspace(0, 1, int(length/.3)+6)[1:, None, None]
        # De Casteljau interpolation. Include each shared endpoint once.
        while poly.shape[-2] > 1:
            poly = (1-t)*poly[..., :-1, :] + t*poly[..., 1:, :]
        points.extend(poly[:,0])
    region = sh.Polygon(points).simplify(.008)
    if not region.is_valid:
        raise ValueError(sh.is_valid_reason(region))
    return region


def walk(item):
    """A paved area from its outline, or a path from its two measured sides."""
    if 'outline' in item:
        return perimeter(item['outline'])
    left, right = (sh.get_coordinates(curve(item[side])) for side in ('left', 'right'))
    area = sh.Polygon(np.vstack([left, right[::-1]]))
    if not area.is_valid:
        raise ValueError(sh.is_valid_reason(area))
    return area


def eased(region, reach=.5, rounds=3):
    """Cut the corners of a traced area so that its outline reads as one curve."""
    xy = sh.get_coordinates(region.exterior)[:-1]
    for _ in range(rounds):
        after = np.roll(xy, -1, axis=0)
        step = after-xy
        length = np.linalg.norm(step, axis=1, keepdims=True)
        cut = step*np.minimum(.25, reach/np.maximum(length, 1e-9))
        xy = np.stack([xy+cut, after-cut], axis=1).reshape(-1, 2)
        reach /= 2
    return sh.Polygon(xy).simplify(.008)


def areas(shape):
    """Drop the points and lines that clipping can leave."""
    return sh.union_all([p for p in sh.get_parts(sh.get_parts(shape)) if p.geom_type in ('Polygon', 'MultiPolygon')])


MEDIAN_RADII = (.42, 1.36, 1.25, 1.65, .90, .7)


def outlines():
    """Design outlines as closed lines with the unpaved side on their left."""
    lines = {name: perimeter(spans) for name, spans in EDGES['blocks'].items()}
    north, south = (LAYOUT['roundabouts'][side] for side in ('north', 'south'))
    islands = [rounded(p, r) for p, r in zip(LAYOUT['medians'][:6], MEDIAN_RADII)]
    # The 1.2 m western neck cannot survive the 1.36 m eastern return
    # radius. Join the two radii along the straight part of the taper.
    west = sh.box(-20, 150, 60, 180)
    islands[1] = islands[1].difference(west).union(
        rounded(LAYOUT['medians'][1], .52).intersection(west)).simplify(.001)
    lines.update({f'median_{k}': area for k, area in enumerate(islands)})
    lines['north_disk'] = disk(north['centre'], north['grass'])
    lines['refuge'] = perimeter(EDGES['refuge'])
    lines = {name: sh.geometry.polygon.orient(area, 1.).exterior for name, area in lines.items()}
    lines['outer'] = sh.geometry.polygon.orient(perimeter(EDGES['outer']), -1.).exterior
    return lines


def rolled_rings():
    """Circles where the rolled curb of the roundabout changes slope, as mesh constraints."""
    south = LAYOUT['roundabouts']['south']
    return sh.MultiPolygon([disk(south['centre'], r) for r, _ in south['profile']])


def slab_folds():
    """Fold lines of the concrete hump on the south-east pad and of the steps in the ground, as mesh constraints.
    A step is given by its upper edge, with the low ground on the left; its foot lies 0.2 m beside it on the 0.25 m height grid."""
    foot, top = LAYOUT['test_slab'], LAYOUT['test_slab_top']['corners']
    steps = [sh.LineString(line) for line in LAYOUT['ground_steps'].values()]
    return [sh.LinearRing(top), *(sh.LineString(pair) for pair in zip(foot, top)), *steps, *(line.offset_curve(.2) for line in steps)]


def curb_scale(xy, walks):
    """Vertex factors of the curbs with a measured height. On a median the whole top follows the curb."""
    factor = np.ones(len(xy))
    for name, line in outlines().items():
        item = DATA['rings'].get(name, {})
        if 'height' in item:
            s, ring, _ = stations(line)
            edge = trace(name, line)
            whole = name.startswith('median') or name == 'refuge'
            tall = knots(item['height'], s)
            if not whole:
                tall = gaussian_filter1d(np.where(sh.contains_xy(walks, *edge['behind'].T), CURB, tall), .3/STEP, mode='wrap')
            mine = sh.contains_xy((edge['area'] if whole else edge['curb']).buffer(.02), *xy.T)
            factor[mine] = tall[cKDTree(ring).query(xy[mine])[1]]/CURB
    return factor


def crests():
    """Lines where the sloped face of the curbs meets their flat top."""
    lines = [sh.boundary(v['crest']) for v in (trace(name, line) for name, line in outlines().items()) if not v['crest'].is_empty]
    return sh.union_all(lines)


def surfaces():
    edges = {name: trace(name, line) for name, line in outlines().items()}
    outer = edges['outer']['area']
    islands = {k: v for k, v in edges.items() if k.startswith('median') or k == 'refuge'}
    blocks = {k: v['area'] for k, v in edges.items() if k not in islands and k != 'outer'}
    medians = sh.union_all([v['area'] for v in islands.values()])
    pavement = outer.difference(sh.union_all(list(blocks.values())))
    # The eastern return is a gravel track. Keep a short concrete apron
    # at the highway and use the surveyed radius of the outside loop.
    access = pavement.intersection(sh.Polygon(LAYOUT['gravel_track']))
    pavement = pavement.difference(access)
    # Paved service aprons adjoining the office ramp and garage door.
    yard = sh.Polygon(LAYOUT['yard'])
    stubs = sh.union_all([sh.Polygon(p) for p in LAYOUT['paved_stubs'].values()])
    pavement = sh.union_all([pavement, yard, stubs])
    # Stone in gores and repairs, cut out of the asphalt. A casting set in it stays.
    footings = sh.union_all([sh.Polygon(p) for p in LAYOUT['concrete']['segment_paver'].values()])
    pavement = sh.union_all([pavement, footings])
    patches = sh.union_all([sh.Polygon(p) for p in LAYOUT['gravel_patches'].values()]).difference(footings)
    # Grass that has grown over the measured edge.
    grown = sh.union_all([sh.Polygon(p) for p in LAYOUT['grass_patches'].values()])
    pavement = pavement.difference(patches).difference(grown)
    north, south = (LAYOUT['roundabouts'][side] for side in ('north', 'south'))
    highway = sh.Polygon([(108,279),(132,279),(131,75),(127,10),(121,-15),
                          (109,-15),(109,65)])
    layers = {'segment': pavement, 'highway': highway.intersection(pavement)}
    pads = {'northeast':sh.box(110.1,277.7,195,350),
            'southeast':sh.Polygon([(49.5,-11),(48,28),(74,50),(110,50),(110,-9)]),
            'west_apron':sh.box(-53,183,-25.4,204)}
    for side, pad in pads.items():
        layers['pad_' + side] = pad.intersection(pavement)
    # Flush concrete test slab inside the southeastern asphalt pad.
    layers['pad_concrete'] = sh.Polygon(LAYOUT['test_slab']).intersection(layers['pad_southeast'])
    for idx, (x,y,dx,dy) in enumerate(LAYOUT['intersections']):
        layers[f'intersection_{idx:02}'] = sh.box(x-dx,y-dy,x+dx,y+dy).intersection(pavement)
    layers['pad_office'] = yard
    layers['bridge'] = sh.box(*LAYOUT['bridge']).intersection(pavement)
    layers['crossing'] = sh.Polygon([(-25,132.3),(-25,136),(-11,133.8),(-11,130.1)]).intersection(pavement)
    for which, item in [('north',north),('south',south)]:
        layers['roundabout_'+which] = disk(item['centre'],item['edge']).intersection(pavement)
    layers['roundabout_apron'] = disk(south['centre'], south['apron'])
    layers['roundabout_blue'] = disk(south['centre'], south['blue'])
    # Flush concrete in the roadway: lanes, aprons and footings.
    for name, group in LAYOUT['concrete'].items():
        layers[name] = sh.union_all([sh.Polygon(p) for p in group.values()]).intersection(pavement)
    rolled = disk(south['centre'], south['ring']).difference(layers['roundabout_blue'])
    layers['curb_gutter'] = sh.union_all([v['gutter'] for v in edges.values()]+[rolled])
    gravel = [v['gravel'].intersection(v['area']) for k, v in edges.items() if k != 'outer']
    gravel += [edges['outer']['gravel'].difference(outer)]
    # A shoulder stops at a paved stub that crosses it.
    gravel = [sh.union_all(gravel).difference(stubs), access, patches]
    # Stone areas wider than a shoulder, beside the road.
    beds = [eased(perimeter(p)) for p in LAYOUT['gravel_beds'].values()]
    stone = sh.union_all(gravel+[sh.union_all(beds).difference(pavement)])
    # Fill the slits left where a bed meets a shoulder.
    slits = stone.buffer(.25).buffer(-.25).difference(sh.union_all([stone, pavement]))
    slits = slits.buffer(-.03).buffer(.04).difference(pavement)
    layers['gravel'] = sh.union_all([stone, slits])
    layers['sidewalk'] = sh.union_all([walk(item).intersection(blocks[item['block']]) for item in LAYOUT['walks'].values()])
    layers['island'] = medians
    walks = sh.union_all([sh.Polygon(verts) for verts in LAYOUT['crossing_walks']]).difference(pavement)
    layers['sidewalk_refuge'] = walks
    layers['sidewalk_warning'] = sh.Polygon(LAYOUT['crossing_tactile']).intersection(walks)
    refuge = edges['refuge']['area']
    layers['sidewalk_cut'] = refuge.intersection(
        sh.Polygon([(76.3,60.08),(74.74,58.08),(71.22,60.86),(72.91,62.62)]))
    # Tactile warning panels on both sides of the refuge.
    cut = layers['sidewalk_cut']
    layers['sidewalk_tactile'] = sh.MultiPolygon([sh.Polygon(p) for p in LAYOUT['refuge_tactile']]).intersection(cut)
    layers['sidewalk_pad'] = sh.Polygon()
    # A raised curb also separates the cut-through from the grass on its two sides.
    beside = cut.buffer(.15, join_style='mitre').intersection(refuge).difference(cut)
    # The narrow tail of a median is solid concrete, without a strip of grass.
    lawns = [v['area'].difference(v['curb']) for v in islands.values()]
    solid = [g.difference(g.buffer(-.13).buffer(.14)) for g in lawns]
    layers['curb'] = sh.union_all([v['curb'] for v in edges.values()]+solid).difference(cut.buffer(.035)).union(beside)
    crossings(layers, blocks, edges, perimeter)
    return {name: areas(shape) for name, shape in layers.items()}
