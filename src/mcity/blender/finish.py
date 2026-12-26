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
    'globe_opal': 'e9e8e4', 'globe_clear': 'c9d5dc', 'case_dark': '3c3d3f',
}

SIGN = {'white': 'sheet_white', 'vermilion': 'sheet_red', 'warning_yellow': 'sheet_yellow', 'iron': 'sheet_black', 'sign_ink': 'sheet_black',
        'route_blue': 'sheet_blue', 'navy': 'sheet_navy', 'gold': 'sheet_gold', 'logo': 'sheet_maize', 'pale_yellow': 'sheet_pale_yellow',
        'aluminium': 'sign_aluminium', 'zinc': 'post_zinc', 'metal': 'post_zinc'}
PLACES = [
    # place, {colour of the component: material}, only these parts (all if left out)
    ('radio_028', {'cast_grey': 'case_dark'}),
    # Its back is brighter than the others in both photos that show it in the sun (g05790/2, g05796/5): a more weathered sheet.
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
    if 'crinkle' in look:
        scale, height = look['crinkle']
        bump = net.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value = height
        # Folds of a thin film: sharp creases where the noise crosses its middle, small and large ones.
        fold = [net.math('ABSOLUTE', net.math('MULTIPLY_ADD', net.noise(s, 2., .5), 2., -1.)) for s in (scale, scale*2.7)]
        net.put(net.math('MULTIPLY_ADD', fold[1], .35, fold[0]), bump.inputs['Height'])
        for socket in ('Normal', 'Coat Normal'):      # the gloss must follow the creases too
            net.put(bump.outputs[0], put[socket])
