"""Finish of the materials of objects: gloss, metal, clear coat, transparency and fine pattern, and which part gets which.

A component names a colour, such as 'white'. PLACES says what this colour means at its place: sheeting on a sign, plastic on a
divider. The first row that fits counts. A place is a type or a collection of layout/classes.json, or one object, such as radio_028.
FINISH says what each material is made of. Whatever it does not name is matt, with a roughness of .85.
Paving and plants have shaders of their own in components/road/ and components/vegetation/.
"""
from mcity.blender.nodes import Net
from mcity.classes import CLASSES, GROUPS

MATT = .85

# Materials that exist only here, in display sRGB. All other colours stand in `palette` of parts.py.
COLOURS = {
    # Hot-dip galvanised steel of the guardrails, and the thinner, smoother coat of the sign posts, their bolts and sockets.
    'galvanised': '8a939b', 'post_zinc': '969da2', 'block_plastic': '474a50',
    # Bare sheet on the back and the edges of the signs; coated back of the roll-up signs.
    'sign_aluminium': 'b6b6b6', 'sign_aluminium_matt': 'b6b6b6', 'rollup_back': '878d92',
    # Reflective sheeting, measured against asphalt in July. It is greyer than white paint and its colours are purer.
    'sheet_white': 'bcbfc4', 'sleeve_white': 'bcbfc4', 'sheet_red': 'ab1033', 'sheet_yellow': 'cd8f00', 'sheet_black': '232326', 'sheet_blue': '0a68ca',
    'sheet_navy': '272b3c', 'sheet_gold': 'd0965e', 'sheet_maize': 'edcd76', 'sheet_pale_yellow': 'e9cc79',
    # Steel tubes of the folding stands.
    'stand_red': 'ae5058',
    'enamel_red': 'a51634', 'enamel_faded': 'b5473f', 'hydrant_steel': '8a8784',
    'cone_orange': 'e36335', 'drum_orange': 'd4562c', 'plastic_white': 'e9e7e2', 'curb_yellow': 'eac07c', 'panel_yellow': 'e5a804', 'rubber_dusty': '454548',
    'bag_film': 'f07a3a', 'bag_film_yellow': 'c5946c',
    # Weathered zinc of the signal poles and of the fence tubes; spun aluminium posts of the small signals; grey plastic conduit.
    'pole_zinc': '7c858d', 'fence_zinc': '757d83', 'pole_aluminium': 'c4c6c8', 'conduit_grey': 'a5a8ad',
    # Polished aluminium of the cafe chairs; dull sheet of the controller and pad cabinets; paint of the switch cabinet.
    'aluminium_bright': 'e6e8ea', 'cabinet_aluminium': 'a9afb8', 'cabinet_paint': 'a8aeb1',
    # Printed film on the blue cabinets. Under the gloss its dark blue is darker than it looks in the shade.
    'cabinet_wrap': '007fc3', 'cabinet_print': '1a2140',
    # Satin black of the globe lamps and the bus stop, bronze sockets on the street lamps, weathered wooden poles.
    'pole_black': '27282a', 'outlet_bronze': '5a4f46', 'pole_wood': '646459',
    # Plastic of the sand barrels, each kind against asphalt in 8 to 18 July photos; barrel 6 is a faded yellow one. Light bollards and their footings; newspaper box.
    'tub_yellow': 'e9be4b', 'tub_faded': 'dcba68', 'tub_pale': 'dccd8a', 'tub_white': 'dcd5c0', 'bollard_paint': '6f7174', 'bollard_footing': '7d776b', 'dispenser_green': '143d37',
    # Weathered steel of the cantilever and of the gantry beams; footings of the lamps and of the key pads; cast feet of the small signal posts.
    'cantilever_steel': '51524f', 'gantry_beam': '61564a', 'footing_dull': '8c8377', 'footing_pale': 'ada297', 'pedestal_cast': 'a2a5a7',
    # Yellow guard posts, bollards and the pale sleeve at the gate; boxes on poles; vinyl banners on the fence; shell of the snow maker.
    'post_paint': 'e3ae27', 'post_sleeve': 'edb627', 'sleeve_cream': 'edc67e', 'pole_box_dull': '939b9f', 'pole_box_grey': 'b9bab3',
    'banner_vinyl': 'adaeb1', 'snowmaker_yellow': 'e8aa3e', 'snowmaker_white': 'e7e5db',
    # Walls and roof of the yard buildings, wall of the gate shed; grating of the bridge; mast arms; braces behind the front of facade_003.
    'office_vinyl': 'a9a19a', 'garage_steel': '9a948f', 'garage_roof': '585251', 'shed_siding': '9599a5',
    'grating_zinc': '7b8894', 'arm_zinc': '7c858d', 'brace_zinc': '5d6364', 'pole_box_beige': 'b8ada2',
    'ceiling_zinc': '9ba6b0', 'wall_zinc': 'a1acb6',      # corrugated sheet of the tunnel: it mirrors the bright mouths; the beams are matt
    'block_bleached': '5d6167',      # the blocks of guardrails 002 and 003 are paler than all others
    'sheet_yellow_bright': 'eaa800',
    'window_glass': '3a3a3c', 'glass_shelter': '1c1c1c',
    'cabinet_rusty': 'a8aeb1',      # door of the switch cabinet, cabinet_paint with a streak of rust
    'table_steel': 'c4c1bd',      # polished tops of the cafe tables: they mirror bricks and bollards sharply
    'cloth_back': '6d696a',      # rear of the printed cloth of facade_003: it mirrors the sky above and the dark trees below
    # Brick base of the shop fronts, the same painted black; weathered boards, laths and legs of the bar boxes and lattices between them.
    'brick_front': '98796b', 'brick_black': '222222', 'board_grey': '5b5859', 'lath_grey': '5b5859', 'lath_grey_mirrored': '5b5859', 'leg_grey': '6f675f',
    'globe_opal': 'e9e8e4', 'globe_clear': 'c9d5dc', 'case_dark': '3c3d3f',
}

SIGN = {'white': 'sheet_white', 'vermilion': 'sheet_red', 'warning_yellow': 'sheet_yellow', 'iron': 'sheet_black', 'sign_ink': 'sheet_black',
        'route_blue': 'sheet_blue', 'navy': 'sheet_navy', 'gold': 'sheet_gold', 'logo': 'sheet_maize', 'pale_yellow': 'sheet_pale_yellow',
        'aluminium': 'sign_aluminium', 'zinc': 'post_zinc', 'metal': 'post_zinc'}
ZINC = {'zinc': 'post_zinc', 'metal': 'post_zinc'}
TUBES = {'zinc': 'fence_zinc', 'metal': 'fence_zinc'}
SHEETS = {'aluminium': 'cabinet_aluminium'}
BRIGHT = {'aluminium': 'aluminium_bright', 'metal': 'aluminium_bright'}
PLACES = [
    # place, {colour of the component: material}, only these parts (all if left out)
    ('radio_028', {'cast_grey': 'case_dark'}),
    # Its back is brighter than the others in both photos that show it in the sun (g05790/2, g05796/5): a more weathered sheet.
    ('walk_right_sign_001', {'warning_yellow': 'sheet_yellow_bright'}),
    *[(f'guardrail_{n:03d}', {'slate': 'block_bleached'}) for n in (2, 3)],
    ('stop_sign_009', {'aluminium': 'sign_aluminium_matt'}),
    ('traffic_control/sign/construction', {'zinc': 'rollup_back'}, ('back',)),
    ('traffic_control/sign/construction', {'orange': 'bag_film', 'gold': 'bag_film_yellow'}, ('sandbag',)),
    ('traffic_control/sign/post', {'red_dark': 'stand_red', 'oxide': 'stand_red', 'zinc': 'post_zinc', 'metal': 'post_zinc', 'aluminium': 'sign_aluminium'}),
    ('traffic_control/sign', SIGN),
    ('road_protection/guardrail', {'zinc': 'galvanised', 'metal': 'galvanised', 'slate': 'block_plastic'}),
    ('hydrant', {'hydrant_red': 'enamel_red', 'hydrant_faded': 'enamel_faded', 'metal': 'hydrant_steel'}),
    ('globe', {'trim': 'globe_opal'}, ('opal',)),
    ('globe', {'clear': 'globe_clear'}, ('glass',)),
    ('sandbag', {'orange': 'bag_film', 'gold': 'bag_film_yellow'}, ('bag', 'sandbag')),
    # The wire mesh of the fences keeps its own material.
    ('fence', TUBES, ('post', 'brace', 'rail', 'transom', 'gate_frame', 'gate_brace', 'gate_rail', 'cap', 'tightener', 'band', 'bolt', 'rail_end', 'tension_bar')),
    ('gate_panel', TUBES), ('gate_sensor', ZINC), ('swing_gate', {'zinc': 'pole_zinc', 'metal': 'pole_zinc'}), ('test_frame', ZINC),
    ('gantry_002', {**ZINC, 'aluminium': 'post_zinc'}, ('conduit', 'channel', 'clip', 'coupling', 'drilled_plate', 'feed')),
    ('gantry_002', {**SHEETS, 'white': 'cabinet_aluminium'}, ('cabinet', 'door', 'hood', 'lid', 'small_box')),
    ('mast_arm', {'zinc': 'arm_zinc', 'metal': 'pole_zinc'}),
    # These posts are lighter in the photos than the other steel poles: the tall ones of the span wires at x -20 to -9 and 69 to 89 m, and 21.
    *[(f'signal_pole_{n:03d}', {'zinc': 'galvanised'}) for n in (7, 8, 9, 10, 15, 16, 17, 18, 21)],
    ('signal_pole', {'zinc': 'pole_zinc', 'metal': 'post_zinc', 'aluminium': 'pole_aluminium', 'wood': 'pole_wood'}),
    ('signal_pole', {'trim': 'conduit_grey'}, ('conduit', 'coupling', 'hood', 'guard')),
    ('signal_pole_012', {'trim': 'conduit_grey'}, ('insulator',)),
    ('lamp', {'wood': 'pole_wood', 'bronze': 'outlet_bronze'}), ('utility_pole', {'wood': 'pole_wood'}),
    ('globe', {'iron': 'pole_black'}), ('bus_stop', {'iron': 'pole_black'}),
    ('table', {'aluminium': 'table_steel', 'metal': 'table_steel'}, ('top', 'rim')), ('chair', {**BRIGHT, 'iron': 'pole_black'}), ('table', BRIGHT),
    ('impact_barrel_006', {'barrel_pale': 'tub_faded'}),
    ('impact_barrel', {'barrel_yellow': 'tub_yellow', 'barrel_pale': 'tub_pale', 'trim': 'tub_white'}),
    ('light_bollard', {'bollard_grey': 'bollard_paint', 'plinth': 'bollard_footing'}), ('dispenser', {'green_dark': 'dispenser_green'}),
    # The small box on the blue cabinets mirrors the lawn: bare metal.
    ('blue_cabinet', {'aluminium': 'sign_aluminium'}, ('side_box', 'side_box_door', 'box_eave', 'box_handle')),
    ('switch_cabinet', {'aluminium': 'cabinet_rusty'}, ('door', 'louvre')),
    ('yard_office_001', {'office_siding': 'office_vinyl', 'window': 'window_glass'}),
    ('yard_garage_001', {'garage_siding': 'garage_steel', 'roofing': 'garage_roof', 'window': 'window_glass'}), ('gate_shed_001', {'siding': 'shed_siding'}),
    ('facade', {'brick': 'brick_front', 'iron': 'brick_black'}, ('plinth',)),
    ('bar_box', {'driftwood': 'leg_grey'}, ('leg',)), ('bar_box', {'driftwood': 'board_grey'}), ('lattice_002', {'driftwood': 'lath_grey_mirrored'}, ('lath',)), ('lattice', {'driftwood': 'lath_grey'}, ('lath',)), ('lattice', {'driftwood': 'board_grey'}),
    ('facade', {'window': 'window_glass'}, ('pane',)), ('bus_stop', {'glass_bronze': 'glass_shelter'}, ('glass',)),      # the panes of the doors are flat and dark in the photos
    ('tunnel', {'zinc': 'ceiling_zinc'}, ('roof',)), ('tunnel', {'zinc': 'wall_zinc'}, ('cladding', 'closure')), ('bridge', {'zinc': 'grating_zinc'}), ('facade_003', {'metal': 'cloth_back'}, ('back',)), ('facade_003', {'metal': 'brace_zinc', 'zinc': 'brace_zinc'}, ('brace', 'end_brace', 'end_post', 'end_rail', 'knee')),
    ('pole_boxes_002', {'aluminium': 'pole_box_beige'}, ('case', 'door')), ('pole_boxes_004', {'aluminium': 'pole_box_beige'}, ('case', 'door', 'cover')),
    ('cantilever', {'gantry_brace': 'cantilever_steel'}), ('gantry', {'gantry_brace': 'gantry_beam'}),
    ('lamp', {'concrete': 'footing_dull'}), ('globe', {'concrete': 'footing_dull'}), ('keypad', {'concrete': 'footing_pale'}), ('signal_pole', {'case_grey': 'pedestal_cast'}),
    ('guard_post', {'post_yellow': 'post_paint'}), ('bollard', {'post_yellow': 'post_sleeve'}), ('gate_bollard', {'yellow': 'sleeve_cream', 'gold': 'sleeve_cream'}),
    ('pole_box', {'case_white': 'pole_box_dull'}), ('pole_boxes', {'trim': 'pole_box_grey'}), ('radio_015', {'barrel_yellow': 'tub_yellow'}),
    ('fence', {'banner': 'banner_vinyl'}), ('fence_002', {'white': 'galvanised'}, ('gate_plate',)),
    ('snow_maker', {'barrel_yellow': 'snowmaker_yellow', 'trim': 'snowmaker_white'}),
    ('cabinet', SHEETS), ('blue_cabinet', {**SHEETS, 'wrap': 'cabinet_wrap', 'navy': 'cabinet_print'}),
    ('pad_cabinet', {**SHEETS, 'zinc': 'cabinet_aluminium'}), ('switch_cabinet', {'aluminium': 'cabinet_paint'}),
    ('divider', {'white': 'plastic_white', 'warning_yellow': 'panel_yellow', 'divider_yellow': 'curb_yellow', 'rubber': 'rubber', 'zinc': 'post_zinc'}),
    ('delineator', {'white': 'plastic_white', 'box_white': 'plastic_white', 'rubber': 'rubber'}),
    ('traffic_control/channelizer', {'orange': 'cone_orange', 'work_orange': 'drum_orange', 'white': 'sleeve_white', 'gold': 'sheet_gold', 'rubber': 'rubber_dusty'}),
]


def zinc(cell, spread, streak):
    """Crystals of zinc that differ in tone and gloss, and soft streaks of the weather. cell: size in metres."""
    def pattern(net, colour, rough):
        flake = net.new('ShaderNodeTexVoronoi')
        net.put(net.p, flake.inputs['Vector'])
        flake.inputs['Scale'].default_value = 1/cell
        tone = net.new('ShaderNodeSeparateColor')
        net.put(flake.outputs['Color'], tone.inputs[0])
        cloud = net.noise(16., 5., .65)
        light = net.math('MULTIPLY_ADD', tone.outputs[0], spread, 1-spread/2)
        light = net.math('MULTIPLY', light, net.math('MULTIPLY_ADD', cloud, streak, 1-streak/2))
        gloss = net.math('MULTIPLY_ADD', tone.outputs[1], .16, rough-.08)
        return net.scale(colour, light), net.math('ADD', gloss, net.math('MULTIPLY_ADD', cloud, .2, -.1))
    return pattern


def dust(share, scale=9.):
    """Dirt that lies in clouds: tone and gloss change slowly over the surface."""
    def pattern(net, colour, rough):
        cloud = net.noise(scale, 5., .62)
        return (net.scale(colour, net.math('MULTIPLY_ADD', cloud, 2*share, 1-share)),
                net.math('MULTIPLY_ADD', cloud, .24, rough-.12))
    return pattern


def grain(across, along, spread, check):
    """Weathered wood of an upright pole: light and dark streaks along it, and narrow dark checks. across, along: streaks per metre."""
    def pattern(net, colour, rough):
        def stretched(k):
            place = net.new('ShaderNodeVectorMath', operation='MULTIPLY')
            net.put(net.p, place.inputs[0])
            place.inputs[1].default_value = (across*k, across*k, along*k)
            return net.noise(1., 3., .6, place.outputs[0])
        streak = net.ramp(stretched(1.), .32, .68)
        crack = net.ramp(stretched(2.3), .37, .31)
        light = net.math('MULTIPLY_ADD', streak, 2*spread, 1-spread)
        light = net.math('MULTIPLY', light, net.math('MULTIPLY_ADD', crack, -check, 1.015))      # 1.015 makes up for the checks
        return net.scale(colour, light), net.math('MULTIPLY_ADD', streak, .2, rough-.1)
    return pattern


def split(net, value):
    node = net.new('ShaderNodeSeparateXYZ')
    net.put(value, node.inputs[0])
    return node.outputs


def join(net, *values):
    node = net.new('ShaderNodeCombineXYZ')
    for socket, v in zip(node.inputs, values):
        net.put(v, socket)
    return node.outputs[0]


# Thin bricks with their joint, in metres, measured on straightened photos (g03697/2, g03726/2).
BRICK, COURSE, JOINT = .2032, .0677, .010
# Share of the bricks and colour against the average of the wall, from 127 bricks in these photos: cream, salmon, orange, red, dark red. The hues are
# spread by a third, because the middle of each group is paler than its bricks. Then the joints.
BRICKS = ((.21, (1.16, 1.64, 1.68)), (.16, (1.12, 1.33, 1.25)), (.17, (.99, .99, .85)), (.29, (.91, .63, .69)), (.17, (.86, .48, .56)))
MORTAR = (.70, .97, 1.18)


def bricks(tones, joint, speckle):
    """Running bond on an upright wall: every brick has one of the tones, the joints lie 3 mm deep."""
    bed = 1-(1-JOINT/BRICK)*(1-JOINT/COURSE)      # share of the joints
    total = sum(share for share, _ in tones)
    mean = [(1-bed)*sum(share*tone[i] for share, tone in tones)/total+bed*joint[i] for i in range(3)]

    def pattern(net, colour, rough):
        x, y, z = split(net, net.new('ShaderNodeTexCoord').outputs['Object'])
        place = join(net, net.math('ADD', x, y), net.math('ADD', z, 200*COURSE-.064), 0.)      # -.064: a joint 4.04 m above zero at facade_001
        def wall(size):
            node = net.new('ShaderNodeTexBrick')
            net.put(place, node.inputs['Vector'])
            for key, v in (('Scale', 1.), ('Brick Width', BRICK), ('Row Height', COURSE), ('Mortar Size', size), ('Mortar Smooth', .3 if size else 0.), ('Color1', (0., 0., 0., 1.)), ('Color2', (1., 1., 1., 1.))):
                node.inputs[key].default_value = v
            return node.outputs
        pick = net.new('ShaderNodeValToRGB')
        pick.color_ramp.interpolation = 'CONSTANT'
        net.put(wall(0.)[0], pick.inputs[0])
        stops, end = pick.color_ramp.elements, 0.
        while len(stops) > 1:
            stops.remove(stops[-1])
        for k, (share, tone) in enumerate(tones):
            stop = stops[0] if k == 0 else stops.new(end/total)
            stop.position = end/total
            stop.color = (*(c*t/m for c, t, m in zip(colour, tone, mean)), 1.)
            end += share
        fine = net.noise(70., 4., .7)
        face = net.scale(pick.outputs[0], net.math('MULTIPLY_ADD', fine, 4*speckle, 1-2*speckle))
        depth = wall(JOINT/2)[1]
        bump = net.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value = .003
        net.put(net.math('MULTIPLY_ADD', depth, -1., net.math('MULTIPLY', fine, .3)), bump.inputs['Height'])
        net.put(bump.outputs[0], net.shader.inputs['Normal'])
        return net.mix(depth, face, tuple(c*j/m for c, j, m in zip(colour, joint, mean))), net.math('MULTIPLY_ADD', depth, .1, rough)
    return pattern


def boards(way, even, knots=0., stain=0.):
    """Weathered softwood: growth lines along every board, no two boards alike, brown knots, brown stains below the top.

    way: 'level' for boards, 'crossed' for the two layers of a lattice, 'mirrored' for one whose rising laths have the larger local Y, 'upright' for legs. even: brings the average of the pattern to 1."""
    def pattern(net, colour, rough):
        at = net.new('ShaderNodeTexCoord')
        x, y, z = split(net, at.outputs['Object'])
        if way == 'upright':
            along, across = z, net.math('ADD', x, y)
        elif way in ('crossed', 'mirrored'):      # one layer rises along local X, the other falls
            side = net.math('MULTIPLY', net.math('SIGN', y), -1. if way == 'mirrored' else 1.)
            along = net.math('MULTIPLY', net.math('SUBTRACT', x, net.math('MULTIPLY', z, side)), .7071)
            across = net.math('MULTIPLY', net.math('ADD', z, net.math('MULTIPLY', x, side)), .7071)
        else:      # on faces that look up the lines run along local Y
            up = net.math('GREATER_THAN', net.math('ABSOLUTE', split(net, at.outputs['Normal'])[2]), .7)
            along = net.math('MULTIPLY_ADD', x, net.math('SUBTRACT', 1., up), y)
            across = net.math('ADD', net.math('MULTIPLY', x, up), net.math('MULTIPLY', z, net.math('SUBTRACT', 1., up)))
        board = net.new('ShaderNodeNewGeometry').outputs['Random Per Island']
        along = net.math('MULTIPLY_ADD', board, 57., along)
        across = net.math('MULTIPLY_ADD', board, 13.7, across)
        def noise(a, c, detail=2., rough=.5):
            return net.noise(1., detail, rough, join(net, net.math('MULTIPLY', along, a), net.math('MULTIPLY', across, c), 0.))
        line = net.math('MULTIPLY_ADD', noise(2.2, 9.), .11, across)      # the lines wander, and they bend round the knots
        if knots:
            cell = net.new('ShaderNodeTexVoronoi', voronoi_dimensions='2D')
            net.put(join(net, net.math('MULTIPLY', along, 4.), net.math('MULTIPLY', across, 7.), 0.), cell.inputs['Vector'])
            cell.inputs['Scale'].default_value = 1.
            there = net.math('LESS_THAN', split(net, cell.outputs['Color'])[0], knots)
            far = net.math('MULTIPLY_ADD', noise(60., 60.), .05, net.math('SUBTRACT', cell.outputs['Distance'], .025))
            line = net.math('ADD', line, net.math('MULTIPLY', net.math('MULTIPLY', net.ramp(far, .36, .05), there), .04))
        rings = net.noise(1., 1., .5, join(net, net.math('MULTIPLY', line, 75.), net.math('MULTIPLY', along, .5), 0.))
        fibre = net.noise(1., 3., .65, join(net, net.math('MULTIPLY', line, 330.), net.math('MULTIPLY', along, 6.), 0.))
        light = net.math('MULTIPLY_ADD', net.ramp(rings, .30, .70), 1.0, .5)
        light = net.math('MULTIPLY', light, net.math('MULTIPLY_ADD', fibre, 1.5, .25))
        light = net.math('MULTIPLY', light, net.math('MULTIPLY_ADD', noise(3., 14.), 2., 0.))
        light = net.math('MULTIPLY', light, net.math('MULTIPLY_ADD', board, .4, .8))
        base = tuple(c/e for c, e in zip(colour, even))
        tone = net.scale(base, light)
        if stain:
            run = net.noise(1., 4., .6, join(net, net.math('MULTIPLY', x, 5.), net.math('MULTIPLY', y, 5.), net.math('MULTIPLY', z, 1.6)))
            wet = net.math('MULTIPLY', net.ramp(z, .10, .40), net.ramp(run, .53, .61))
            tone = net.mix(net.math('MULTIPLY', wet, stain), tone, tuple(c*k for c, k in zip(base, (.62, .36, .27))))
        if knots:
            tone = net.mix(net.math('MULTIPLY', net.ramp(far, .20, .08), net.math('MULTIPLY', there, .5)), tone, tuple(c*k for c, k in zip(base, (.75, .52, .40))))
            tone = net.mix(net.math('MULTIPLY', net.ramp(far, .085, .05), net.math('MULTIPLY', there, .8)), tone, tuple(c*k for c, k in zip(base, (1.7, 1.02, .55))))
        bump = net.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value = .0008
        net.put(fibre, bump.inputs['Height'])
        net.put(bump.outputs[0], net.shader.inputs['Normal'])
        return tone, rough
    return pattern


def rust_streak(under, side, top, bottom, width, tint):
    """Rust that ran down an upright sheet, on top of the pattern `under`. side, top, bottom: metres from the middle of the part, seen from the front; tint: colour against the sheet."""
    def pattern(net, colour, rough):
        tone, gloss = under(net, colour, rough)
        place = net.new('ShaderNodeSeparateXYZ')
        net.put(net.new('ShaderNodeTexCoord').outputs['Object'], place.inputs[0])
        _, y, z = place.outputs
        fine = net.new('ShaderNodeCombineXYZ')      # thin runs along the streak
        net.put(net.math('MULTIPLY', y, 90.), fine.inputs[1])
        net.put(net.math('MULTIPLY', z, 3.), fine.inputs[2])
        run = net.noise(1., 3., .6, fine.outputs[0])
        off = net.math('ABSOLUTE', net.math('SUBTRACT', net.math('MULTIPLY_ADD', z, -.027, y), side))      # it leans by 3 cm per metre
        off = net.math('MULTIPLY_ADD', run, width*.7, net.math('SUBTRACT', off, width*.35))
        share = net.math('MULTIPLY', net.ramp(off, width*.85, width*.2), net.math('MULTIPLY', net.ramp(z, top, top-.5), net.ramp(z, bottom, bottom+.3)))
        return net.mix(share, tone, tuple(c*k for c, k in zip(colour, tint))), net.math('MULTIPLY_ADD', share, .25, gloss)
    return pattern


SHEET = dict(rough=.5, spec=.3, pattern=dust(.04, 5.))
FILM = dict(rough=.4, coat=.7, coat_rough=.1, crinkle=(20., .005), pattern=dust(.10, 14.))
PLASTIC = dict(rough=.42, pattern=dust(.08, 11.))
PAINT = dict(rough=.34, coat=.35, coat_rough=.12, pattern=dust(.07, 12.))

FINISH = {
    # Used by more objects than the ones above.
    'clear': dict(alpha=.16), 'glass_bronze': dict(alpha=.34), 'screen_mesh': dict(alpha=.35), 'lens_red': dict(rough=.2),
    'galvanised': dict(metal=.5, rough=.6, pattern=zinc(.011, .13, .50), round=True),
    'post_zinc': dict(metal=.8, rough=.5, pattern=zinc(.004, .10, .16), round=True),
    'sign_aluminium': dict(metal=1., rough=.46, pattern=dust(.06, 3.), round=True),
    'sign_aluminium_matt': dict(metal=1., rough=.75, pattern=dust(.06, 3.), round=True),
    'rollup_back': dict(metal=.4, rough=.55),
    'block_plastic': dict(rough=.6, pattern=dust(.14)),
    **{name: SHEET for name in ('sheet_white', 'sheet_red', 'sheet_yellow', 'sheet_black', 'sheet_blue', 'sheet_navy', 'sheet_gold', 'sheet_maize',
                                'sheet_pale_yellow', 'panel_yellow', 'street_green', 'guide_green', 'route_red', 'advisory_yellow', 'crossing_yellow', 'lime',
                                'sign_navy', 'vermilion_worn', 'vermilion_bleached', 'vermilion_pale', 'faded_yellow', 'faded_arrow', 'work_orange')},
    'sleeve_white': dict(SHEET, round=True),
    'stand_red': dict(rough=.45, pattern=dust(.12), round=True),
    'enamel_red': dict(PAINT, round=True), 'enamel_faded': dict(rough=.55, pattern=dust(.14), round=True),
    'hydrant_worn': dict(rough=.62, pattern=dust(.20), round=True), 'hydrant_steel': dict(metal=1., rough=.5, round=True),
    'cone_orange': dict(PLASTIC, round=True), 'drum_orange': dict(PLASTIC, rough=.38, round=True), 'plastic_white': dict(PLASTIC, round=True),
    'curb_yellow': dict(PLASTIC, rough=.55, round=True), 'rubber_dusty': dict(rough=.8, pattern=dust(.16, 7.), round=True),
    # The yellow bags are woven sacks, not film: frayed edges, broad soft sheen (g05979/2).
    'bag_film': dict(FILM, round=True), 'bag_film_yellow': dict(rough=.45, pattern=dust(.10, 14.), round=True),
    'globe_opal': dict(rough=.75, transmit=.45, ior=1.01, alpha=.92, coat=.6, coat_rough=.08, round=True), 'globe_clear': dict(rough=.08, alpha=.16, round=True),
    'case_dark': dict(rough=.6),
    'pole_zinc': dict(metal=.5, rough=.6, pattern=zinc(.016, .24, .45), round=True), 'fence_zinc': dict(metal=.6, rough=.55, pattern=zinc(.004, .10, .25), round=True),
    'pole_aluminium': dict(metal=.5, rough=.22, pattern=dust(.06, 3.), round=True), 'conduit_grey': dict(PLASTIC, rough=.5, round=True),
    'aluminium_bright': dict(metal=1., rough=.27, round=True),
    'cabinet_aluminium': dict(metal=.1, rough=.5, pattern=dust(.10, 4.)),
    'cabinet_paint': dict(rough=.5, pattern=dust(.06, 3.)),
    'cabinet_wrap': dict(rough=.3, coat=1., coat_rough=.06), 'cabinet_print': dict(rough=.3, coat=.6, coat_rough=.06),
    'pole_black': dict(rough=.5, coat=.1, coat_rough=.3, round=True), 'lamp_column': dict(rough=.42, coat=.2, coat_rough=.2, pattern=dust(.06, 5.), round=True),
    'outlet_bronze': dict(rough=.5), 'pole_wood': dict(rough=.8, pattern=grain(38., 1.5, .42, .6), round=True),
    'tub_yellow': dict(PLASTIC, round=True), 'tub_pale': dict(PLASTIC, round=True), 'tub_white': dict(PLASTIC, round=True),
    'bollard_paint': dict(rough=.45, pattern=dust(.06, 9.), round=True), 'bollard_footing': dict(rough=.85, pattern=dust(.12, 7.)),
    'dispenser_green': dict(rough=.45, pattern=dust(.08)),
    'cantilever_steel': dict(rough=.6, pattern=dust(.15, 3.), round=True), 'gantry_beam': dict(rough=.7, pattern=dust(.2, 4.)),
    'footing_dull': dict(rough=.85, pattern=dust(.12, 7.)), 'footing_pale': dict(rough=.85, pattern=dust(.12, 7.)),
    'pedestal_cast': dict(metal=.5, rough=.4, pattern=dust(.08, 6.)),
    'post_paint': dict(PAINT, round=True), 'post_sleeve': dict(PLASTIC, round=True), 'sleeve_cream': dict(PLASTIC, round=True),
    'pole_box_dull': dict(rough=.8, spec=.25, pattern=dust(.06, 4.)), 'pole_box_grey': dict(rough=.5, pattern=dust(.06, 4.)),
    'banner_vinyl': dict(rough=.45, pattern=dust(.05, 3.)), 'snowmaker_yellow': dict(PLASTIC, rough=.3, round=True), 'snowmaker_white': dict(PLASTIC, rough=.3, round=True),
    'office_vinyl': dict(rough=.6, pattern=dust(.04, 2.)), 'garage_steel': dict(rough=.45, pattern=dust(.05, 2.)), 'garage_roof': dict(rough=.5, pattern=dust(.08, 2.)),
    'shed_siding': dict(rough=.6, pattern=dust(.05, 2.)), 'grating_zinc': dict(rough=.65, pattern=dust(.12, 3.)), 'arm_zinc': dict(metal=.8, rough=.55, pattern=zinc(.016, .24, .45), round=True),
    'brace_zinc': dict(metal=.4, rough=.6, pattern=dust(.12, 4.)), 'pole_box_beige': dict(rough=.6, pattern=dust(.06, 4.)), 'block_bleached': dict(rough=.65, pattern=dust(.14)),
    'ceiling_zinc': dict(metal=.85, rough=.4, pattern=zinc(.016, .18, .35)), 'wall_zinc': dict(metal=.6, rough=.5, pattern=zinc(.016, .18, .35)),
    # Pictures from our photos, see prints.py. No pattern: it would replace the picture. No crinkle: the folds are in the picture.
    'front_print': dict(rough=.7, spec=.3), 'banner_print': dict(rough=.45), 'window_print': dict(rough=.5, spec=.3),
    # Panes that mirror the street. glass_shelter: the high index makes up for alpha, which weakens the mirror image too.
    # Leaves and petals in the town planters. through: share of the light that passes, and its tint against the surface, as for the trees.
    **{name: dict(rough=.6, spec=.3, through=(.38, (1.25, 1.3, .7))) for name in ('leaf_planter', 'leaf_planter_yellow')},
    **{name: dict(rough=.7, spec=.3, through=(.3, (1., 1., 1.))) for name in ('petal_orange', 'petal_purple', 'petal_cream')},
    'casing_grey': dict(rough=.55, pattern=dust(.05, 3.)),
    'window_glass': dict(rough=0., ior=1.7), 'glass_shelter': dict(rough=0., ior=2.4, alpha=.41),
    'sheet_yellow_bright': dict(rough=.45, spec=.2, coat=.25, coat_rough=.1, pattern=dust(.08, 6.)),
    # From photos of both drives: 7 cm wide, left of the middle of the door, from half a metre above the middle down to the lower edge.
    'table_steel': dict(metal=1., rough=.07, round=True),
    'cloth_back': dict(rough=.4, coat=1., coat_rough=.12, pattern=dust(.28, 2.5)),
    'brick_front': dict(pattern=bricks(BRICKS, MORTAR, .22)), 'brick_black': dict(rough=.6, pattern=bricks(((1., (1., 1., 1.)),), (2.1, 2.1, 2.1), .18)),
    'board_grey': dict(pattern=boards('level', (.987, .971, .963), knots=.45, stain=.85)), 'lath_grey': dict(pattern=boards('crossed', (1., 1., 1.))), 'lath_grey_mirrored': dict(pattern=boards('mirrored', (1., 1., 1.))), 'leg_grey': dict(pattern=boards('upright', (1., 1., 1.))),
    'cabinet_rusty': dict(rough=.5, pattern=rust_streak(dust(.06, 3.), -.158, .5, -1.05, .065, (1.05, .5, .22))),
}


def check():
    """Every place must be known to layout/classes.json."""
    for place, *_ in PLACES:
        if not (place in CLASSES or any(g == place or g.startswith(place+'/') for g in GROUPS) or place.rsplit('_', 1)[0] in CLASSES):
            raise ValueError(f'finish.py: {place} is no type or collection of layout/classes.json')


check()


def made_of(name, kind, path, label, colour):
    """Material of a part. name and kind: its object and the type; path: collection of the part."""
    for place, table, *labels in PLACES:
        if colour in table and (not labels or label in labels[0]) and (place in (name, kind) or path == place or path.startswith(place+'/')):
            return table[colour]
    return colour


def is_round(material):
    """Glossy parts are shaded round except at sharp edges, or every facet would show."""
    return FINISH.get(material, {}).get('round', False)


def dress(m, colour):
    """Give the material m its finish. colour: linear base colour."""
    look = FINISH.get(m.name, {})
    net = Net(m) if look.get('pattern') or look.get('crinkle') else None
    put = m.node_tree.nodes.get('Principled BSDF').inputs
    rough = look.get('rough', MATT)
    put['Roughness'].default_value = rough
    for key, socket in (('metal', 'Metallic'), ('spec', 'Specular IOR Level'), ('transmit', 'Transmission Weight'), ('ior', 'IOR'), ('coat', 'Coat Weight'), ('coat_rough', 'Coat Roughness'), ('alpha', 'Alpha')):
        if key in look:
            put[socket].default_value = look[key]
    m.diffuse_color = (*colour[:3], look.get('alpha', 1.))
    if 'metal' in look or 'pattern' in look:
        m.metallic, m.roughness = look.get('metal', 0.), rough
    if 'pattern' in look:
        tone, gloss = look['pattern'](net, tuple(colour[:3]), rough)
        net.put(tone, put['Base Color'])
        net.put(gloss, put['Roughness'])
        m['average_base_colour'] = [float(c) for c in colour[:3]]      # the patterns have an average of 1
    if 'through' in look:
        share, tint = look['through']
        nodes, links = m.node_tree.nodes, m.node_tree.links
        out = nodes.get('Material Output').inputs['Surface']
        back, mix = nodes.new('ShaderNodeBsdfTranslucent'), nodes.new('ShaderNodeMixShader')
        back.inputs['Color'].default_value = (*[min(1., c*f) for c, f in zip(colour[:3], tint)], 1.)
        mix.inputs['Fac'].default_value = share
        links.new(nodes.get('Principled BSDF').outputs[0], mix.inputs[1])
        links.new(back.outputs[0], mix.inputs[2])
        links.new(mix.outputs[0], out)
    if 'crinkle' in look:
        scale, height = look['crinkle']
        bump = net.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value = height
        # Folds of a thin film: sharp creases where the noise crosses its middle, small and large ones.
        fold = [net.math('ABSOLUTE', net.math('MULTIPLY_ADD', net.noise(s, 2., .5), 2., -1.)) for s in (scale, scale*2.7)]
        net.put(net.math('MULTIPLY_ADD', fold[1], .35, fold[0]), bump.inputs['Height'])
        for socket in ('Normal', 'Coat Normal'):      # the gloss must follow the creases too
            net.put(bump.outputs[0], put[socket])
