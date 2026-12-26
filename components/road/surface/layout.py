"""Roads / surface. Dimensions in metres."""



import json
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
import shapely as sh
from shapely.ops import substring

from mcity import ROOT
from mcity.ground import cover_spots, share as spot_share
from components.road.sidewalk.layout import PLAN, crossings
from components.road.surface.edges import DATA, STEP, TOP, knots, levels, lowered, stations, thin, trace
from components.terrain.ground.beds import layers as loose_ground

LAYOUT = json.loads((ROOT / 'layout/roads.json').read_text())
SITE = sh.box(-73, -74, 225, 400)
CURB = .115    # standard height of a curb top above the gutter joint
WALK = 1.       # length over which a walk goes from the measured height of the curb to its own


def curve(points):
    xy = np.array(points)
    distance = np.r_[0., np.linalg.norm(np.diff(xy, axis=0), axis=1).cumsum()]
    spline = CubicSpline(distance, xy, bc_type="natural")
    return sh.LineString(spline(np.linspace(0, distance[-1], int(distance[-1]/.45)+2))).simplify(.008)


def rounded(points, radius):
    return sh.Polygon(points).buffer(-radius).buffer(radius)


def disk(centre, radius):
    return sh.Point(centre).buffer(radius, quad_segs=80)


def rim(centre, radius, offsets):
    """A circle whose edge was measured further out in places: [degrees from east, metres] knots, smooth all the way round."""
    angle = np.arange(0, 360, 360/320)
    reach = radius+knots(offsets, angle, 360)
    angle = np.radians(angle)
    return sh.Polygon(np.array(centre)+reach[:, None]*np.c_[np.cos(angle), np.sin(angle)])


EDGES = json.loads((ROOT / 'layout/edges.json').read_text())


def drawn(spans, step=.3):
    """Points along surveyed straight, quadratic and cubic segments in MAP coordinates."""
    points = [np.asarray(spans[0], dtype=float)]
    for span in spans[1:]:
        controls = np.array(span).reshape(-1, 2)
        if len(controls) == 1:
            points.append(controls[0])
            continue
        poly = np.vstack([points[-1], controls])
        length = np.linalg.norm(np.diff(poly, axis=0), axis=1).sum()
        t = np.linspace(0, 1, int(length/step)+6)[1:, None, None]
        # De Casteljau interpolation. Include each shared endpoint once.
        while poly.shape[-2] > 1:
            poly = (1-t)*poly[..., :-1, :] + t*poly[..., 1:, :]
        points.extend(poly[:,0])
    return np.array(points)


def perimeter(spans, step=.3, tolerance=.008):
    """The area within surveyed segments, drawn within the tolerance."""
    region = sh.Polygon(drawn(spans, step)).simplify(tolerance)
    if not region.is_valid:
        raise ValueError(sh.is_valid_reason(region))
    return region


def fine(spans):
    """The same outline drawn finely, for the curbs that follow it; thin() chooses the points that the mesh needs.
    It begins where the coarse one begins, because road_edges.json counts its stations from there."""
    line = perimeter(spans, step=.05, tolerance=.0002).exterior
    start = line.project(sh.Point(perimeter(spans).exterior.coords[0]))
    parts = substring(line, start, line.length), substring(line, 0, start)
    return sh.Polygon(np.vstack([sh.get_coordinates(p) for p in parts]))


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
    lines = {name: fine(spans) for name, spans in EDGES['blocks'].items()}
    north, south = (LAYOUT['roundabouts'][side] for side in ('north', 'south'))
    islands = [rounded(p, r) for p, r in zip(LAYOUT['medians'][:6], MEDIAN_RADII)]
    # The 1.2 m western neck cannot survive the 1.36 m eastern return
    # radius. Join the two radii along the straight part of the taper.
    west = sh.box(-20, 150, 60, 180)
    islands[1] = islands[1].difference(west).union(
        rounded(LAYOUT['medians'][1], .52).intersection(west)).simplify(.001)
    lines.update({f'median_{k}': area for k, area in enumerate(islands)})
    lines['north_disk'] = disk(north['centre'], north['grass'])
    lines['refuge'] = fine(EDGES['refuge'])
    lines = {name: sh.geometry.polygon.orient(area, 1.).exterior for name, area in lines.items()}
    lines['outer'] = sh.geometry.polygon.orient(fine(EDGES['outer']), -1.).exterior
    return lines


def curb_returns():
    """Curbs that turn away from the street and run down. "foot" is the line where the face meets the ground in front, "back" the rear edge
    of the top. Both go on from the street curb at the station "from". Every return is an area with the lines of its section, like a traced curb."""
    lines, found = outlines(), {}
    for name, item in DATA['returns'].items():
        outline = lines[item['ring']]
        s, ring, away = stations(outline)
        k = int(round(item['from']/STEP)) % len(s)
        across = sh.LineString([ring[k]-away[k], ring[k]+2*away[k]])
        starts = sh.get_coordinates(across.intersection(sh.boundary(trace(item['ring'], outline)['curb'])))
        if len(starts) != 2:
            raise ValueError(f"{name}: there is no curb on {item['ring']} at station {item['from']}")
        starts = starts[np.argsort((starts-ring[k]) @ away[k])]
        line, rear = (sh.LineString(drawn([start, *item[side]], step=STEP)) for start, side in zip(starts, ('foot', 'back')))
        at = np.linspace(0, 1, int(line.length/STEP)+1)
        foot, back = (sh.get_coordinates(sh.line_interpolate_point(side, at, normalized=True)) for side in (line, rear))
        width = np.linalg.norm(back-foot, axis=1)
        curves = [*(foot+(back-foot)*(d/width)[:, None] for d in levels({}, at, width, stretch=np.inf)), back]
        keep = np.union1d(thin(curves), [0, len(at)-1])
        # The casting begins a little inside the street curb, so that no slit is left between them.
        curves = [np.vstack([c[0]+foot[0]-foot[1], c[keep]]) for c in curves]
        area = sh.Polygon(np.vstack([curves[0], curves[-1][::-1]]))
        if not area.is_valid:
            raise ValueError(f'{name}: the casting crosses itself: {sh.is_valid_reason(area)}')
        height = knots(DATA['rings'][item['ring']].get('height', [[0, CURB]]), s, outline.length)[k]
        found[name] = dict(curb=area, foot=line, height=height, run=item['run'], end=item.get('end'), ramp=item.get('ramp'),
                           pan=perimeter(item['pan']) if 'pan' in item else sh.Polygon(),
                           lines=[(sh.LineString(c), share) for c, share in zip(curves, (*DATA['section']['levels'], 1))])
    return found


def openings():
    """Area of every ramp: its walk and the curbs that turn into it."""
    returns = curb_returns().values()
    return {name: sh.union_all([perimeter(item['walk']), *(r['curb'] for r in returns if r['ramp'] == name)])
            for name, item in PLAN['ramps'].items()}


def rolled_rings():
    """Circles where the rolled curb of the roundabout changes slope, as mesh constraints."""
    south = LAYOUT['roundabouts']['south']
    return sh.MultiPolygon([disk(south['centre'], r) for r, _ in south['profile']])


def slab_folds():
    """Fold lines of the concrete hump on the south-east pad, of the steps in the ground and of the curb ends, as mesh constraints.
    A step is given by its upper edge, with the low ground on the left; its foot lies 0.2 m beside it on the 0.25 m height grid."""
    foot, top = LAYOUT['test_slab'], LAYOUT['test_slab_top']['corners']
    steps = [sh.LineString(line) for line in LAYOUT['ground_steps'].values()]
    ends = [fold for name, line in outlines().items() for fold in trace(name, line)['folds']]
    return [sh.LinearRing(top), *(sh.LineString(pair) for pair in zip(foot, top)), *steps, *(line.offset_curve(.2) for line in steps), *ends]


def curb_scale(xy, walks):
    """Vertex factors of the curbs with a measured height. On a median the whole top follows the curb. A walk behind a curb that was measured
    at its joints (fitted/curb_section.json) meets it at its height and has its own again after WALK metres; behind the others the curb keeps
    the standard height."""
    factor = np.ones(len(xy))
    paved = np.flatnonzero(sh.contains_xy(walks, *xy.T))
    for name, line in outlines().items():
        item = DATA['rings'].get(name, {})
        if 'height' in item or 'ends' in item:
            s, ring, _ = stations(line)
            edge = trace(name, line)
            whole = name.startswith('median') or name == 'refuge'
            tall = knots(item.get('height', [[0, CURB]]), s, line.length)
            if not whole and 'fall' not in item:
                tall = gaussian_filter1d(np.where(sh.contains_xy(walks, *edge['behind'].T), CURB, tall), .3/STEP, mode='wrap')
            tall = lowered(item.get('ends', []), s, tall)
            mine = sh.contains_xy((edge['area'] if whole else edge['curb']).buffer(.02), *xy.T)
            factor[mine] = tall[cKDTree(ring).query(xy[mine])[1]]/CURB
            if not whole and 'fall' in item:
                near = paved[~mine[paved]]
                near = near[np.isfinite(cKDTree(edge['back']).query(xy[near], distance_upper_bound=WALK+TOP)[0])]
                share = np.clip(1-sh.distance(edge['curb'], sh.points(xy[near]))/WALK, 0, 1)
                factor[near] = 1+(tall[cKDTree(ring).query(xy[near])[1]]/CURB-1)*share
    return factor


def measured(full):
    """The rings whose curb was measured at its joints (fitted/curb_section.json), with the share of that section at every station: 1 along the
    street, less where the curb goes down to a ramp or path, 0 at a free end. full: function that gives the share of the full height at a point."""
    for name, line in outlines().items():
        item = DATA['rings'].get(name, {})
        if 'fall' in item:
            edge, (s, _, _) = trace(name, line), stations(line)
            share = full(edge['behind'])*edge['raised']
            if not edge['raised'].all():
                flat = s[~edge['raised']]
                share *= np.clip(cKDTree(np.r_[flat-line.length, flat, flat+line.length][:, None]).query(s[:, None])[0]/WALK, 0, 1)
            yield name, item, s, edge, share


def level_curbs(xy, ground, full, still):
    """What to add to the ground at every point so that gutter and curb are level across the street, at the height of the gutter's joint with
    the road. Behind the curb it runs out over WALK metres. still: points of roads and gravel, which stay."""
    rise = np.zeros(len(xy))
    for _, _, s, edge, share in measured(full):
        joint, back, away = edge['line'], edge['back'], edge['away']
        at_joint = ground(joint)
        step = share*(at_joint-ground(back))
        on = sh.contains_xy(edge['gutter'].union(edge['curb']).buffer(.003), *xy.T)
        k = cKDTree(joint[edge['raised']]).query(xy[on])[1]
        k = np.flatnonzero(edge['raised'])[k]
        rise[on] = share[k]*(at_joint[k]-ground(xy[on]))
        near, k = cKDTree(back).query(xy, distance_upper_bound=WALK)
        there = np.flatnonzero(np.isfinite(near) & ~on & ~still)
        there = there[((xy[there]-back[k[there]])*away[k[there]]).sum(1) > 0]
        rise[there] = step[k[there]]*(1-near[there]/WALK)
    for spot in cover_spots():                                 # beside a cover the height is measured as it is
        rise *= 1-spot_share(spot, xy)
    return rise


def curb_lines():
    """Lines along the curbs between foot and back, where their section bends, as mesh constraints."""
    returns = curb_returns().values()
    street = sh.union_all([shape for name, line in outlines().items() for shape, _ in trace(name, line)['lines'][1:-1]])
    return sh.union_all([street.difference(sh.union_all([r['curb'] for r in returns])), *(shape for r in returns for shape, _ in r['lines'][1:-1])])


def curb_share(xy, snap=.003):
    """Share of the full height at every point on a curb: 0 at the foot, 1 at the back, and in between from the two nearest lines.
    A point on a line has exactly its share; snap allows for the rounding of the mesh points. Points elsewhere have 1."""
    share = np.ones(len(xy))
    for edge in [*(trace(name, line) for name, line in outlines().items()), *curb_returns().values()]:
        if edge['curb'].is_empty:
            continue
        mine = np.flatnonzero(sh.contains_xy(edge['curb'].buffer(snap), *xy.T))
        points = sh.points(xy[mine])
        for shape, _ in edge['lines']:
            sh.prepare(shape)
        away = np.array([sh.distance(shape, points) for shape, _ in edge['lines']])
        level = np.array([value for _, value in edge['lines']])
        first, second = np.argsort(away, axis=0, kind='stable')[:2]
        near, far = np.take_along_axis(away, np.stack([first, second]), 0)
        near = np.where(near < snap, 0, near)
        share[mine] = level[first]+(level[second]-level[first])*near/np.maximum(near+far, 1e-9)
    return share


def sunk(xy, share, full, snap=.003):
    """How far every point of gutter and curb lies below its usual height, because the gutter falls to the foot of the curb and more so at the
    inlets: nothing at the joint and at the top of the curb, the measured depth at the foot. share: see curb_share(); full: see measured()."""
    depth, falls = np.zeros(len(xy)), {name: part for name, _, _, _, part in measured(full)}
    for name, line in outlines().items():
        item = DATA['rings'].get(name, {})
        runs = [run['depth'] for run in item.get('sunk', [])]
        if not runs and 'fall' not in item:
            continue
        edge = trace(name, line)
        s, ring, _ = stations(line)
        mine = np.flatnonzero(sh.contains_xy(edge['gutter'].union(edge['curb']).buffer(snap), *xy.T))
        at = s[cKDTree(ring).query(xy[mine])[1]]
        points = sh.points(xy[mine])
        joint, foot = (sh.distance(sh.boundary(edge[k]), points) for k in ('joint', 'area'))
        inside = sh.contains_xy(edge['curb'].buffer(snap), *xy[mine].T)
        part = np.where(inside, 1-share[mine], joint/np.maximum(joint+foot, 1e-9))
        if 'fall' in item:
            depth[mine] = part*(knots(item['fall'], s)*falls[name])[cKDTree(ring).query(xy[mine])[1]]
        for run in runs:
            here = (at >= run[0][0]) & (at <= run[-1][0])
            depth[mine[here]] = np.maximum(depth[mine[here]], part[here]*knots(run, at[here]))
    return depth


def return_scale(xy, ramp, share, snap=.003):
    """Points on the curb returns and their height factors. The top has the height of the street curb. Over the length "run" it goes
    down evenly to the walk that climbs beside it, or in open ground to the height "end" above the foot."""
    points, factors = [np.zeros(0, int)], [np.zeros(0)]
    for item in curb_returns().values():
        mine = np.flatnonzero(sh.contains_xy(item['curb'].buffer(snap), *xy.T))
        foot = item['foot']
        ground = ramp[mine] if item['ramp'] else np.zeros(len(mine))
        end = item['end']/CURB if item['end'] is not None else ground[cKDTree(xy[mine]).query(foot.coords[-1])[1]]
        left = foot.length-sh.line_locate_point(foot, sh.points(xy[mine]))
        top = end+(item['height']/CURB-end)*np.clip(left/item['run'], 0, 1)
        points.append(mine)
        factors.append(ground+share[mine]*(top-ground))
    return np.concatenate(points), np.concatenate(factors)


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
    layers['bridge'] = sh.Polygon(LAYOUT['bridge']).intersection(pavement)
    layers['crossing'] = sh.Polygon([(-25,132.3),(-25,136),(-11,133.8),(-11,130.1)]).intersection(pavement)
    for which, item in [('north',north),('south',south)]:
        layers['roundabout_'+which] = disk(item['centre'],item['edge']).intersection(pavement)
    layers['roundabout_apron'] = rim(south['centre'], south['apron'], south['apron_edge'])
    layers['roundabout_blue'] = disk(south['centre'], south['blue'])
    # Flush concrete in the roadway: lanes, aprons and footings.
    for name, group in LAYOUT['concrete'].items():
        layers[name] = sh.union_all([sh.Polygon(p) for p in group.values()]).intersection(pavement)
    rolled = disk(south['centre'], south['ring']).difference(layers['roundabout_blue'])
    # Between an island and a slab beside it the gutter fills the corners.
    fills = [sh.Polygon(f['area']) for k in islands for f in DATA['rings'][k].get('fill', [])]
    layers['curb_gutter'] = sh.union_all([v['gutter'] for v in edges.values()]+[rolled, sh.union_all(fills).difference(medians)])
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
    layers['sidewalk_cut'] = refuge.intersection(perimeter(PLAN['refuge']['walk']))
    # Tactile warning panels on both sides of the refuge.
    cut = layers['sidewalk_cut']
    layers['sidewalk_tactile'] = sh.MultiPolygon([sh.Polygon(p) for p in LAYOUT['refuge_tactile']]).intersection(cut)
    layers['sidewalk_pad'] = sh.Polygon()
    # The narrow tail of a median is solid concrete, without a strip of grass.
    lawns = [v['area'].difference(v['curb']) for v in islands.values()]
    solid = [g.difference(g.buffer(-.13).buffer(.14)) for g in lawns]
    layers['curb'] = sh.union_all([v['curb'] for v in edges.values()]+solid).difference(cut)
    crossings(layers, blocks, edges, perimeter, openings())
    # The curbs that turn away from the street. The pan of such a casting takes the place of a free end of the street curb.
    returns = curb_returns().values()
    turned = sh.union_all([r['curb'] for r in returns])
    pans = sh.union_all([r['pan'] for r in returns]).difference(sh.union_all([pavement, turned]))
    layers['curb_gutter'] = layers['curb_gutter'].union(pans)
    layers['gravel'] = layers['gravel'].difference(sh.union_all([turned, pans]))
    layers['sidewalk'] = layers['sidewalk'].difference(turned)
    layers['curb'] = layers['curb'].difference(pans).union(turned)
    layers |= loose_ground(sh.union_all(list(layers.values())))
    return {name: areas(shape) for name, shape in layers.items()}
