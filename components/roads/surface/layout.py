"""Roads / surface. Dimensions in metres."""



import json
import numpy as np
from scipy.interpolate import CubicSpline
import shapely as sh

from mcity import ROOT
from components.roads.sidewalk.layout import crossings

LAYOUT = json.loads((ROOT / 'layout/roads.json').read_text())
SITE = sh.box(-73, -74, 225, 400)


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


def surfaces():
    blocks = {name: perimeter(spans) for name,spans in EDGES['blocks'].items()}
    outer = perimeter(EDGES['outer'])
    pavement = outer.difference(sh.union_all(list(blocks.values())))
    # The eastern return is a gravel track. Keep a short concrete apron
    # at the highway and use the surveyed radius of the outside loop.
    access = pavement.intersection(sh.Polygon([(133.0,93.2),(133.03,99.55),(132.34,100.8),
        (131.2,106),(131.2,151.8),(157.5,151.8),(160.51,150.96),
        (161.79,149.78),(167.93,150.98),(177,101)]))
    pavement = pavement.difference(access)
    # Paved service aprons adjoining the office ramp and garage door.
    yard = sh.Polygon([(-51,200),(-51,206),(-40,206),(-40,216),(-25.75,221),
                       (-24.95,218.3),(-25.37,215.24),(-25.58,215.04),(-25.44,202),(-26,200)])
    pavement = pavement.union(yard)
    north, south = (LAYOUT['roundabouts'][side] for side in ('north', 'south'))
    highway = sh.Polygon([(108,279),(132,279),(131,75),(127,10),(121,-15),
                          (109,-15),(109,65)])
    layers = {'segment':pavement,'highway':highway.intersection(pavement)}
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
    layers['segment_driveway'] = sh.Polygon([(-26.35,215.74),(-25.65,215.32),(-12.66,215.1),
                                             (-10.28,218.97),(-26.32,219.5)]).intersection(pavement)
    layers['bridge'] = sh.box(*LAYOUT['bridge']).intersection(pavement)
    layers['crossing'] = sh.Polygon([(-25,132.3),(-25,136),(-11,133.8),(-11,130.1)]).intersection(pavement)
    # Pale concrete lane on the west side of the high-speed straight.
    layers['highway_concrete'] = sh.Polygon([(109,10),(116.4,10),(118.7,280),(109,280)]).intersection(pavement)
    for which, item in [('north',north),('south',south)]:
        layers['roundabout_'+which] = disk(item['centre'],item['edge']).intersection(pavement)
    layers['roundabout_apron'] = disk(south['centre'], south['apron'])
    layers['roundabout_blue'] = disk(south['centre'], south['blue'])
    islands = [rounded(p,r) for p,r in zip(LAYOUT['medians'][:6],(.42,1.36,1.25,1.65,.90,.7))]
    # The 1.2 m western neck cannot survive the 1.36 m eastern return
    # radius. Join the two radii along the straight part of the taper.
    west = sh.box(-20,150,60,180)
    islands[1] = islands[1].difference(west).union(
        rounded(LAYOUT['medians'][1],.52).intersection(west)).simplify(.001)
    medians = sh.union_all(islands+[disk(north['centre'], north['grass']),perimeter(EDGES['refuge'])])
    strips = []
    for name, points in LAYOUT['walks'].items():
        area = sh.Polygon(points)
        if name in LAYOUT['walk_cutouts']:
            area = area.difference(rounded(LAYOUT['walk_cutouts'][name],1.5))
        strips.append(area.intersection(blocks[name]))
    # Raised walks follow the same junction radii as the driving surface.
    walk = sh.union_all(strips)
    curb = medians.boundary.buffer(.105)
    for name in ['upper_town','main_block','west_north','west_field','west_split']:
        curb = curb.union(blocks[name].boundary.buffer(.09))
    # The rail approach and south bend have gravel shoulders. The walk
    # beside the western facade ends at the grass, along with its curb.
    west = blocks['west_block'].boundary.intersection(sh.union_all([
        sh.box(-10.1,106,17,149), sh.box(-5.91,148,17,155)]))
    # g01437/1 and g05194/1 show the lane-closure stand on stone.
    # The concrete return starts at the north end of this shoulder.
    west_straight = sh.box(-25,10,-20.94,42)
    west_shoulder = sh.box(-25,-12,-12,12).union(west_straight)
    outer_west = blocks['outer_west'].boundary.difference(west_shoulder)
    curb = curb.union(west.buffer(.09)).union(outer_west.buffer(.09))
    # The west side of the pedestrian crossing has a painted shoulder.
    south = blocks['south_block'].boundary.difference(sh.box(56,50,78,76.3))
    curb = curb.union(south.buffer(.09))
    # On the splitter the outer surveyed line is the asphalt joint. Inset
    # the riser by one gutter width, including around the nose.
    split = blocks['east_split'].buffer(-.24)
    curb = curb.union(split.boundary.buffer(.09))
    # Separate the gravel from the paved pad and the continuous grass verge.
    # Curb ends where the shoulder turns to gravel north of the splitter.
    gate = blocks['south_gate']
    kerb = gate.boundary.intersection(sh.Polygon([(-13,-32),(-13,20),(58,49),
                (60,42),(40,18),(29,10),(7,-4),(12,-32)]))
    curb = curb.union(kerb.buffer(.09))
    gutter = kerb.buffer(.36,cap_style='flat').intersection(pavement)
    # North crossing at the two drums. The curb returns on either side
    # of the dropped landing, with the pan continuing across its toe.
    north_walk = blocks['north_west'].boundary.intersection(sh.box(54,212,70,222))
    curb = curb.union(north_walk.buffer(.085,cap_style='flat'))
    gutter = gutter.union(north_walk.buffer(.46,cap_style='flat').intersection(pavement))
    gutter = gutter.union(blocks['east_split'].buffer(.09).difference(split))
    for key in ('main_block','upper_town'):
        gutter = gutter.union(blocks[key].buffer(.36).intersection(pavement))
    circular = blocks['west_field'].union(blocks['south_block'])
    gutter = gutter.union(circular.buffer(.36).intersection(pavement).intersection(sh.box(-11,50,54,79)))
    gutter = gutter.union(west.buffer(.36).intersection(pavement))
    gutter = gutter.union(medians.intersection(sh.box(16,56,29,73)).buffer(.34))
    gutter = gutter.union(medians.intersection(sh.box(61,161,75,168)).buffer(.34))
    # The western splitter and the inside curve share a concrete pan.
    for name in ('west_split','outer_west','west_field'):
        rim = blocks[name].boundary.intersection(sh.box(-23.32,37,3,57.5))
        if name=='outer_west':
            rim = rim.difference(west_shoulder)
        gutter = gutter.union(rim.buffer(.39).intersection(pavement))
    layers['curb_gutter'] = gutter
    layers['segment_concrete'] = sh.box(28.2,95,73.5,108.5).intersection(pavement)
    layers['gravel'] = perimeter(EDGES['gravel']).intersection(gate).union(access)
    # West highway verge, east side of the bridge approach and uncurbed
    # western bend. Keep the pull-off and the driveway mouths open.
    for name, bounds, width in [
            ('south_gate',(107,114,111,154),.62), ('south_gate',(85,114,86.98,146),.39),
            ('outer_west',(-25,-9,-19.7,12),1.21), ('west_block',(-20,114,-13,127),.79)]:
        block = blocks[name]
        strip = block.boundary.intersection(sh.box(*bounds)).buffer(width)
        layers['gravel'] = layers['gravel'].union(strip.intersection(block))
    verge = blocks['outer_west']
    strip = verge.boundary.intersection(west_straight).buffer(1.21,cap_style='flat')
    layers['gravel'] = layers['gravel'].union(strip.intersection(verge))
    # The entry flares into a broad stone verge below the western W-beam.
    # Trim to the actual asphalt curve, including the radius at the gate.
    entrance = sh.Polygon(EDGES['gate_gravel'])
    layers['gravel'] = layers['gravel'].union(entrance.difference(outer))
    outlet = outer.boundary.intersection(sh.box(-24.4,-37.4,-6.7,-30.6))
    layers['gravel'] = layers['gravel'].union(outlet.buffer(.68).difference(outer))
    # The light apron at the foot of the rail approach is flush with the asphalt.
    layers['segment_paver'] = sh.Polygon([(-16.95,114.65),(-17.62,108.21),
        (-10.08,108.1),(-10.08,112.1),(-15.66,115.45)]).intersection(pavement)
    layers['segment_apron'] = pavement.intersection(sh.Polygon(
        [(130.19,101.24),(133.25,99.26),(133.1,94.8),(131.17,93.94)]))
    layers['gravel'] = layers['gravel'].union(sh.Polygon([
        (60.65,42.67),(64.32,44.02),(68.82,46.53),(75.2,50.77),(78.16,52.63),
        (76.14,54.8),(72.12,50.58),(64.16,45.95)]).intersection(gate))
    for key in ('bypass_north','bypass_south'):
        verge = blocks[key]
        layers['gravel'] = layers['gravel'].union(verge.difference(verge.buffer(-.46)))
    loop = blocks['north_loop']
    shoulder = loop.boundary.intersection(sh.box(83,204,109.5,290))
    layers['gravel'] = layers['gravel'].union(shoulder.buffer(.66).intersection(loop))
    # Cut tyres at the western highway edge stand on the stone strip.
    pad_edge = loop.boundary.intersection(sh.box(110,175,112,312))
    layers['gravel'] = layers['gravel'].union(pad_edge.buffer(.74).intersection(loop))
    layers['gravel'] = layers['gravel'].union(sh.Polygon(LAYOUT['east_repair']))
    # A light stone verge follows the outer ramp stripe and the tunnel walls.
    ramp = outer.boundary.intersection(sh.box(132.8,192,177,284))
    layers['gravel'] = layers['gravel'].union(ramp.buffer(.84).difference(outer))
    # Shoulders on both sides of the south ramp. Keep the white lines
    # on pavement through the approach to the merge.
    outer_road = outer.boundary.intersection(sh.box(130,20,141,91))
    inner_road = blocks['south_ramp'].boundary.intersection(sh.box(128.8,26,136,65))
    layers['gravel'] = layers['gravel'].union(outer_road.buffer(1.05).difference(outer))
    layers['gravel'] = layers['gravel'].union(inner_road.buffer(.61).intersection(blocks['south_ramp']))
    # At the merge the ramp stripe follows the tapered stone strip
    # well beyond the attenuator. The concrete footing ends before drum 9.
    gore = blocks['south_ramp']
    stone = gore.intersection(sh.box(125,60.94,131,78))
    west_lip = gore.boundary.intersection(sh.box(124,36,127,61.45))
    layers['gravel'] = layers['gravel'].union(stone).union(west_lip.buffer(.54).intersection(gore))
    layers['segment_paver'] = layers['segment_paver'].union(
        sh.Polygon(LAYOUT['attenuator_slab']).intersection(pavement))
    tunnel = sh.LineString([(-26.02,67.54),(-23.89,85.93)]).buffer(4.4,cap_style='flat')
    layers['gravel'] = layers['gravel'].union(tunnel.difference(pavement))
    layers['sidewalk'] = walk
    layers['island'] = medians
    walks = sh.union_all([sh.Polygon(verts) for verts in LAYOUT['crossing_walks']]).difference(pavement)
    layers['sidewalk_refuge'] = walks
    layers['sidewalk_warning'] = sh.Polygon(LAYOUT['crossing_tactile']).intersection(walks)
    layers['sidewalk_cut'] = perimeter(EDGES['refuge']).buffer(.105).intersection(
        sh.Polygon([(76.44,60.93),(73.94,58.08),(71.32,60.08),(73.7,62.84)]))
    # Tactile warning panel and lowered return at the refuge.
    refuge = layers['sidewalk_cut']
    layers['sidewalk_tactile'] = sh.Polygon([(74.94,60.87),(73.68,59.16),
          (73.24,59.47),(74.52,61.25)]).intersection(refuge)
    layers['sidewalk_pad'] = sh.Polygon()
    for x,y in [(30.3,112.28),(30.52,149.72)]:
        patch = sh.box(x-.3,y-.65,x+.3,y+.65)
        layers['sidewalk_pad'] = layers['sidewalk_pad'].union(patch.intersection(walk))
    layers['curb'] = curb.difference(refuge.buffer(.035))
    crossings(layers, blocks, perimeter)
    return layers
