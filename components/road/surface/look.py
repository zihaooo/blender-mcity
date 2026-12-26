"""Roads / surface. Materials of asphalt and concrete: stones, sand, brushing, scrapes, relief. Settings: layout/surface_look.json.

Every material goes through two shared node groups: 'pavement' makes colour, roughness and relief from a flat colour,
'weather' stands behind it, ready for wet and snow (AGENTS.md, section 7). One Principled BSDF stays at the top of each material.
The average colour stays that of the palette: scripts/build/surface_average.py measures the factor ('level') that takes care of it.
Only the colour of asphalt is raised on top (MATT): with its Diffuse Roughness it then sends back as much light as the colour of the palette on an even surface. The scores read the colour of the palette.
Position is in MAP metres, so no UV is needed. Fine stones fade out with the distance, before a pixel holds many of them.
"""
import hashlib
import inspect
import json

import bpy
import numpy as np

from mcity.blender.nodes import Net, picture
from mcity.blender.parts import ROOT, materials

PLAN = ROOT/'layout/surface_look.json'
AREAS = ROOT/'layout/pavement_light_areas.json'
AVERAGE = ROOT/'layout/fitted/surface_average.json'
JOINTS = ROOT/'layout/pavement_joints.json'
SURFACES = {'concrete': 'walk_concrete'}               # names in the tone picture that are not those of the materials
REMARKS = {'note', 'values', 'estimates', 'contrast', 'seen', 'sure', 'photo', 'invented', 'invented_values'}
CORNER, SIZE, CELL = (-60., -50.), (260., 420.), .2    # the pictures of the zones in MAP metres
# Diffuse Roughness, and the factor on the colour that goes with it. Rough paving sends light back towards the sun: seen against the sun, asphalt is .10
# darker and with the sun behind .20 lighter (natural logarithm) than an even surface, at 2 to 45 degrees above the ground (34 July views). It also gets
# darker on average by this setting; 1.08 keeps its light against walks (11 views) and sealer. Walks show nothing of this. Lane: 10 views, less sure.
MATT = {'asphalt': (.4, 1.08), 'pad': (.4, 1.08), 'lane': (.3, 1.)}
REACH, FADE = .4, .01                                  # they hold the distance to the outline up to REACH; a zone fades out over FADE, both in metres
# Inputs of the group and their defaults. What they mean stands under 'values' in the settings.
INPUTS = dict(tone=1., stone_size=.01, stone=0., stone_hue=0., sand=0., mottle=0., brush=0., streak=0., scrape=1., stamp=0., relief=0., roughness=.9, fade=20.)


def stone_share(small, large, rim):
    """Part of the area that the stones cover: cells with one point each, as in the Voronoi texture of Blender, and a round stone on it."""
    rng, n = np.random.default_rng(0), 160
    points, spots = rng.random((n, n, 2)), rng.random((n, n, 40, 2))
    near = np.full(spots.shape[:3], 9.)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            d = np.roll(points, (-i, -j), (0, 1))[:, :, None]+[i, j]-spots
            near = np.minimum(near, np.hypot(d[..., 0], d[..., 1]))
    radius = small+(large-small)*rng.random(near.shape)
    return float(np.clip((radius-near)/rim, 0, 1).mean())


def group(name, inputs, outputs):
    tree = bpy.data.node_groups.new(name, 'ShaderNodeTree')
    for way, sockets in (('INPUT', inputs), ('OUTPUT', outputs)):
        for key, (kind, value) in sockets.items():
            socket = tree.interface.new_socket(key, in_out=way, socket_type='NodeSocket'+kind)
            if value is not None:
                socket.default_value = value
    net = Net(tree)
    return tree, net, net.new('NodeGroupInput').outputs, net.new('NodeGroupOutput').inputs


def pavement(plan):
    """Flat colour in, colour, roughness and normal of a worn surface out. Every pattern has the average 1, except pressed joints."""
    stones, bricks = plan['stones'], plan['bricks']
    kinds = {'colour': ('Color', (.2, .2, .2, 1)), 'brushed': ('Vector', None), 'streaked': ('Vector', None)}
    tree, net, given, out = group('pavement', kinds | {k: ('Float', v) for k, v in INPUTS.items()},
                                  {'colour': ('Color', None), 'roughness': ('Float', None), 'normal': ('Vector', None)})
    m = net.math

    def noise(scale, detail, rough, place=None):
        """Between -1 and 1, average 0; half of it lies within about 0.3."""
        return m('MULTIPLY_ADD', net.noise(scale, detail, rough, place), 4., -2.)
    far = net.new('ShaderNodeCameraData').outputs['View Distance']
    near = m('DIVIDE', 1., m('MULTIPLY_ADD', m('DIVIDE', far, given['fade']), m('DIVIDE', far, given['fade']), 1.))
    # Stones: one round spot in each cell, with its own size, brightness and tint, in darker bitumen or mortar.
    cells = net.new('ShaderNodeTexVoronoi', voronoi_dimensions='2D')
    net.put(net.p, cells.inputs['Vector'])
    net.put(m('DIVIDE', 1., given['stone_size']), cells.inputs['Scale'])
    pick = net.new('ShaderNodeSeparateColor')
    net.put(cells.outputs['Color'], pick.inputs[0])
    (small, large), rim, gap, dark, light = stones['radius'], stones['rim'], stones['gap'], stones['dark'], stones['light']
    radius = m('MULTIPLY_ADD', pick.outputs[2], large-small, small)
    stone = m('DIVIDE', m('SUBTRACT', radius, cells.outputs['Distance']), rim, clamp=True)
    bright = m('MULTIPLY_ADD', m('POWER', pick.outputs[0], stones['rare']), light-dark, dark-gap)
    average = gap+stone_share(small, large, rim)*(dark+(light-dark)/(stones['rare']+1)-gap)
    grain = m('MULTIPLY', m('MULTIPLY_ADD', m('MULTIPLY', stone, bright), 1/average, gap/average-1), given['stone'])
    sand, lines = noise(plan['sand_per_metre'], 2., .6), noise(1., 2., .6, given['brushed'])
    grain = m('MULTIPLY_ADD', sand, given['sand'], m('MULTIPLY_ADD', lines, given['brush'], grain))
    # Streaks of the broom and of tyres are wide enough to be seen from afar: they do not fade.
    wide = m('MULTIPLY_ADD', noise(1., *plan['streak_sizes'], given['streaked']), given['streak'], m('MULTIPLY_ADD', noise(*plan['spots']), given['mottle'], 1.))
    factor = m('MULTIPLY', m('MULTIPLY_ADD', grain, near, 1.), wide)
    # Bricks pressed into the concrete with a mat, which lies a little differently each time.
    mat = net.new('ShaderNodeVectorMath', operation='SNAP')
    net.put(net.p, mat.inputs[0])
    mat.inputs[1].default_value = (bricks['stamp'],)*3
    slip = net.new('ShaderNodeTexWhiteNoise')
    net.put(mat.outputs[0], slip.inputs['Vector'])
    moved = net.new('ShaderNodeVectorMath', operation='MULTIPLY_ADD')
    net.put(slip.outputs['Color'], moved.inputs[0])
    moved.inputs[1].default_value = (bricks['slip'],)*3
    net.put(net.p, moved.inputs[2])
    turn = net.new('ShaderNodeVectorRotate', rotation_type='Z_AXIS')
    net.put(moved.outputs[0], turn.inputs['Vector'])
    turn.inputs['Angle'].default_value = -np.radians(bricks['turn_deg'])
    brick = net.new('ShaderNodeTexBrick', offset=bricks['offset'])
    net.put(turn.outputs[0], brick.inputs['Vector'])
    for k, v in {'Scale': 1., 'Mortar Size': bricks['joint']*bricks['round']/2, 'Mortar Smooth': 1., 'Brick Width': bricks['brick'][0], 'Row Height': bricks['brick'][1]}.items():
        brick.inputs[k].default_value = v
    joint = m('MULTIPLY', brick.outputs['Fac'], net.ramp(net.noise(bricks['patches_per_metre'], 3.), *bricks['worn']))       # worn flat in places
    pressed = m('MULTIPLY', joint, m('GREATER_THAN', given['stamp'], 0.))
    factor = m('MULTIPLY', factor, m('MULTIPLY_ADD', pressed, -bricks['dirt'], 1.))
    factor = m('MULTIPLY', m('MULTIPLY', factor, given['scrape']), given['tone'])
    hue = m('MULTIPLY', m('MULTIPLY', m('SUBTRACT', pick.outputs[1], .5), stone), m('MULTIPLY', given['stone_hue'], near))
    tint = net.new('ShaderNodeCombineXYZ')
    for i, k in enumerate((1., 0., -1.)):
        net.put(m('MULTIPLY_ADD', hue, k, 1.), tint.inputs[i])
    tinted = net.new('ShaderNodeVectorMath', operation='MULTIPLY')
    net.put(net.scale(given['colour'], factor), tinted.inputs[0])
    net.put(tint.outputs[0], tinted.inputs[1])
    net.put(tinted.outputs[0], out['colour'])
    net.put(given['roughness'], out['roughness'])
    height = m('MULTIPLY', m('MULTIPLY_ADD', sand, .3, m('MULTIPLY_ADD', lines, .3, stone)), m('MULTIPLY', given['relief'], near))
    bump = net.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = bump.inputs['Distance'].default_value = 1.             # the height is in metres
    net.put(m('MULTIPLY_ADD', joint, m('MULTIPLY', given['stamp'], -1.), height), bump.inputs['Height'])
    net.put(bump.outputs[0], out['normal'])
    return tree


def weather():
    """Last step before the shader. wetness and snow are 0 and have no effect yet: this is their place (AGENTS.md, section 7)."""
    passed = {'colour': ('Color', None), 'roughness': ('Float', None), 'normal': ('Vector', None)}
    tree, net, given, out = group('weather', passed | {'wetness': ('Float', 0.), 'snow': ('Float', 0.)}, passed)
    for k in passed:
        net.put(given[k], out[k])
    return tree


def inside(outline, x, y):
    """Distance of the places (x, y) to an outline, positive inside."""
    a, b = np.array(outline, float), np.roll(outline, -1, 0)
    away, within = np.full(np.broadcast(x, y).shape, np.inf), np.zeros(np.broadcast(x, y).shape, bool)
    for p, q in zip(a, b):
        along = np.clip(((x-p[0])*(q[0]-p[0])+(y-p[1])*(q[1]-p[1]))/((q-p) @ (q-p)), 0, 1)
        away = np.minimum(away, np.hypot(p[0]+along*(q[0]-p[0])-x, p[1]+along*(q[1]-p[1])-y))
        if p[1] != q[1]:
            within ^= ((p[1] > y) != (q[1] > y)) & (x < p[0]+(y-p[1])*(q[0]-p[0])/(q[1]-p[1]))
    return np.where(within, away, -away)


def zone_pictures(zones):
    """The zones of one material: three in the channels of one picture, the next three in the next. Each material has pictures of its own,
    because outlines may reach over surfaces of other materials. A picture holds the distance to the outline
    and not the share of a cell, because between two cells a distance is exact: the edge is straight and sharp, however large the cells are."""
    wide, high = (round(s/CELL) for s in SIZE)
    field = np.full((-(-len(zones)//3), 3, high, wide), -REACH, 'f4')
    x, y = (CORNER[i]+(np.arange(n)+.5)*CELL for i, n in enumerate((wide, high)))
    for k, zone in enumerate(zones.values()):
        low, top = np.min(zone['outline'], 0)-REACH, np.max(zone['outline'], 0)+REACH
        col, row = (slice(*np.searchsorted(v, (low[i], top[i]))) for i, v in enumerate((x, y)))
        field[k//3, k % 3, row, col] = inside(zone['outline'], x[col], y[row][:, None])
    images = []
    for part in field:
        image = bpy.data.images.new('road_zones', wide, high, alpha=False, is_data=True)
        image.pixels.foreach_set(np.dstack([*np.clip(.5+part/(2*REACH), 0, 1), np.ones((high, wide))]).astype('f').ravel())
        image.pack()
        images.append(image)
    return images


def values(path):
    """A layout file without its remarks: a changed note does not change the look."""
    return json.loads(path.read_text(), object_hook=lambda part: {k: v for k, v in part.items() if k not in REMARKS})


def settings():
    plan = values(PLAN)
    for look in plan['materials'].values():
        look.update({k: v for k, v in plan['materials'].get(look.pop('like', None), {}).items() if k not in look})
    plan['bricks'] |= values(JOINTS)['stamped'][plan['bricks']['of']]
    plan['zones']['lane']['stamped']['outline'] = plan['bricks']['outline']
    areas = {row['name']: row for row in values(AREAS)['areas']}
    measured = json.loads((ROOT/plan['tone']).read_text())['areas'] if plan['tone'] else {}
    for name, row in areas.items():                                  # each has a lightness of its own, so each is a zone of its material
        zones = plan['zones'].setdefault(SURFACES.get(row['material'], row['material']), {})
        if not any(zone.get('area') == name for zone in zones.values()):
            zones[name] = {'area': name}
    for zones in plan['zones'].values():
        for zone in zones.values():
            if 'area' in zone:
                name = zone.pop('area')
                zone['outline'] = areas[name]['outline']
                if plan['tone']:
                    if name not in measured:
                        raise ValueError(f'{plan["tone"]} has no level for the area {name} of {AREAS.name}. Run scripts/measure/pavement_tone.py picture')
                    if abs(areas[name].get('level', measured[name]['level'])-measured[name]['level']) > .001:
                        raise ValueError(f'{plan["tone"]} has another level for the area {name} than {AREAS.name}. Run scripts/measure/pavement_tone.py picture')
                    zone['tone'] = measured[name]['level']
    return plan


def fingerprint(plan):
    """Changes with everything that changes the average colour."""
    listed = ROOT/plan['scrapes']['list']
    files = [listed, *(listed.with_name(f'{listed.stem}_{name}.jpg') for name in plan['scrapes']['places'].values())]
    if plan['tone']:
        files += [(ROOT/plan['tone']).with_suffix(end) for end in ('.json', '.jpg')]
    data = b''.join(f.read_bytes() for f in files)
    code = ''.join(inspect.getsource(f) for f in (stone_share, pavement, inside, zone_pictures, dressed))
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()+code.encode()+data).hexdigest()[:16]


def dressed(mat, look, zones, plan, groups, images, level):
    """Give one material its nodes."""
    net = Net(mat)
    flat = np.array(net.shader.inputs['Base Color'].default_value[:3])
    look = INPUTS | look
    channels = []
    for image in images:
        parts = net.new('ShaderNodeSeparateColor')
        net.put(net.on_map(image, CORNER, SIZE), parts.inputs[0])
        channels += parts.outputs
    masks = {name: net.ramp(channel, .5-FADE/(4*REACH), .5+FADE/(4*REACH)) for name, channel in zip(zones, channels)}
    surface = net.new('ShaderNodeGroup', node_tree=groups[0])
    colour = tuple(flat*level)
    for name, zone in zones.items():
        if 'tint' in zone:
            colour = net.mix(masks[name], colour, tuple(flat*level*zone['tint']))
    net.put((*colour, 1.) if isinstance(colour, tuple) else colour, surface.inputs['colour'])
    # Barriers, footings and the like share these materials: what lies on the ground must not run down their upright faces.
    up = net.new('ShaderNodeSeparateXYZ')
    net.put(net.p.node.outputs['True Normal'], up.inputs[0])
    level_face = net.math('GREATER_THAN', up.outputs[2], .7)
    for key, value in look.items():
        for name, zone in zones.items():
            if key in zone:
                value = net.math('MULTIPLY_ADD', masks[name], zone[key]-look[key], value)
        look[key] = value
        net.put(value, surface.inputs[key])

    def printed(path, lies, socket):
        """Factors from a picture that lies on the site: 128 is 1. A zone with a factor of its own multiplies them."""
        shade = net.on_map(picture(path.with_suffix('.jpg')), lies['corner'], lies['size'])
        factor = net.math('MULTIPLY', shade, look[socket])
        net.put(net.math('MULTIPLY_ADD', net.math('MULTIPLY_ADD', factor, 255/128, -1.), level_face, 1.), surface.inputs[socket])
    if plan['tone']:
        printed(ROOT/plan['tone'], json.loads((ROOT/plan['tone']).read_text()), 'tone')
    if mat.name in plan['scrapes']['places']:                        # pale scrapes, read from photos
        listed, name = ROOT/plan['scrapes']['list'], plan['scrapes']['places'][mat.name]
        printed(listed.with_name(f'{listed.stem}_{name}'), json.loads(listed.read_text())[name], 'scrape')
    place = net.new('ShaderNodeSeparateXYZ')
    net.put(net.p, place.inputs[0])
    x, y = place.outputs[0], place.outputs[1]

    def stretched(along, across, short, wide, socket):
        """Coordinates of a pattern whose features are short times longer than a metre along and wide times narrower across."""
        v = net.new('ShaderNodeCombineXYZ')
        for i, (q, k) in enumerate(((along, short), (across, wide))):
            net.put(net.math('MULTIPLY', q, k), v.inputs[i])
        net.put(v.outputs[0], surface.inputs[socket])
    for key, socket in (('brush', 'brushed'), ('streak', 'streaked')):
        if any(key in q for q in (plan['materials'][mat.name], *zones.values())):
            stretched(y, x, *plan[key+'_per_metre'], socket)           # along the highway, and across the street in town
    last = net.new('ShaderNodeGroup', node_tree=groups[1])
    for k, socket in (('colour', 'Base Color'), ('roughness', 'Roughness'), ('normal', 'Normal')):
        net.put(surface.outputs[k], last.inputs[k])
        net.put(last.outputs[k], net.shader.inputs[socket])
    mat['average_base_colour'] = [float(c) for c in flat]           # read by scripts/score/material_pass.py


def dress(measured=True):
    """Called by scripts/build/details.py after the surfaces are built. measured=False: only for scripts/build/surface_average.py."""
    plan = settings()
    levels = {}
    if measured:
        stored = json.loads(AVERAGE.read_text())
        if stored['of'] != fingerprint(plan):
            raise ValueError('The average colours belong to another look of the pavement. Run scripts/build/surface_average.py')
        levels = stored['level']
    groups, images = (pavement(plan), weather()), {name: zone_pictures(zones) for name, zones in plan['zones'].items()}
    for name, look in plan['materials'].items():
        kind = 'asphalt' if name == 'pad' else name
        matt, light = MATT.get(name, (0., 1.))
        light = light if measured else 1.
        dressed(materials[name], look, plan['zones'].get(kind, {}), plan, groups, images.get(kind, []), np.array(levels.get(name, (1., 1., 1.)))*light)
        materials[name].node_tree.nodes['Principled BSDF'].inputs['Diffuse Roughness'].default_value = matt
