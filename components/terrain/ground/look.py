"""Terrains / ground look: shredded bark around the trees and dry bare earth, as patterns in real metres.

Every part of a pattern changes the light of the palette colour by a factor that is 1 on average. Only the gaps between the shreds make
the ground darker than that: GAPS holds the average that is left, measured by scripts/build/ground_look_average.py."""
from mcity.blender import nodes
from mcity.blender.parts import materials

SHREDS = (.055, .014, .3), (.042, .011, 1.35), (.048, .013, 2.4)       # length, width and direction of the layers, from the lowest
CLODS = (.035, .12), (.014, .3)       # size, and share of the places where one lies
GAPS = {'mulch': .872, 'bare_earth': 1.}


def shreds(net):
    """Light factor and height of layers of torn bark that lie across each other."""
    bend = net.new('ShaderNodeTexNoise')
    net.put(net.p, bend.inputs['Vector'])
    bend.inputs['Scale'].default_value, bend.inputs['Detail'].default_value = 9., 1.
    place = net.new('ShaderNodeVectorMath', operation='MULTIPLY_ADD')
    for value, socket in zip((bend.outputs['Color'], (.06,)*3, net.p), place.inputs):
        net.put(value, socket)
    light, high = net.math('MULTIPLY_ADD', net.noise(60., 3.), 1.2, .15), 0.
    for i, (long, wide, turn) in enumerate(SHREDS):
        way = net.new('ShaderNodeMapping', vector_type='TEXTURE')
        net.put(place.outputs[0], way.inputs['Vector'])
        way.inputs['Rotation'].default_value = 0, 0, turn
        way.inputs['Scale'].default_value = long, wide, 1
        way.inputs['Location'].default_value = i*.37, i*.61, 0
        cell = net.new('ShaderNodeTexVoronoi', voronoi_dimensions='2D')
        net.put(way.outputs[0], cell.inputs['Vector'])
        cell.inputs['Scale'].default_value = 1.
        chance = net.new('ShaderNodeSeparateColor')
        net.put(cell.outputs['Color'], chance.inputs[0])
        r, g, b = chance.outputs
        body = net.ramp(cell.outputs['Distance'], .62, .30)
        cover = net.math('MULTIPLY', body, net.math('GREATER_THAN', g, .35))
        tone = net.math('MULTIPLY', net.math('MULTIPLY_ADD', r, 1.3, .35), net.math('MULTIPLY_ADD', body, .5, .5))
        light = net.math('ADD', net.math('MULTIPLY', light, net.math('SUBTRACT', 1., cover)), net.math('MULTIPLY', tone, cover))
        high = net.math('MAXIMUM', high, net.math('MULTIPLY', cover, net.math('MULTIPLY_ADD', b, .008, .003+.003*i)))
    return light, high


def crumbs(net):
    """Light factor and height of dry earth: trodden dust with fine grain, and a few loose clods of different size."""
    dust, grain = net.noise(28., 6., .72), net.noise(190., 3., .7)
    light = net.math('MULTIPLY', net.math('MULTIPLY_ADD', dust, .9, .55), net.math('MULTIPLY_ADD', grain, .8, .6))
    high = net.math('ADD', net.math('MULTIPLY', dust, .012), net.math('MULTIPLY', grain, .002))
    for size, few in CLODS:
        cell = net.new('ShaderNodeTexVoronoi', voronoi_dimensions='2D')
        net.put(net.p, cell.inputs['Vector'])
        cell.inputs['Scale'].default_value = 1/size
        chance = net.new('ShaderNodeSeparateColor')
        net.put(cell.outputs['Color'], chance.inputs[0])
        r, g, _ = chance.outputs
        ragged = net.math('ADD', cell.outputs['Distance'], net.math('MULTIPLY_ADD', grain, .5, -.25))
        clod = net.math('MULTIPLY', net.ramp(ragged, .42, .24), net.math('GREATER_THAN', g, 1-few))
        light = net.math('MULTIPLY', light, net.math('MULTIPLY_ADD', net.math('MULTIPLY', clod, net.math('SUBTRACT', r, .5)), .7, 1.))
        high = net.math('ADD', high, net.math('MULTIPLY', clod, size*.3))
    return light, high


def loose_ground(gaps=None):
    """Called by scripts/build/details.py after the surfaces are built. gaps: other averages than the stored ones, to measure them."""
    for name, pattern in (('mulch', shreds), ('bare_earth', crumbs)):
        mat = materials[name]
        net = nodes.Net(mat)
        socket = net.shader.inputs['Base Color']
        colour = tuple(socket.default_value[:3])
        light, high = pattern(net)
        patches = net.math('MULTIPLY_ADD', net.noise(2.2, 2.), .5, .75)                                     # damp and dry places
        light = net.math('MULTIPLY', net.math('MULTIPLY', light, patches), 1/(gaps or GAPS)[name])
        net.put(net.scale(colour, light), socket)
        mat['average_base_colour'] = list(colour)
        bump = net.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value, bump.inputs['Strength'].default_value = 1., .6
        net.put(high, bump.inputs['Height'])
        net.put(bump.outputs[0], net.shader.inputs['Normal'])
        net.shader.inputs['Roughness'].default_value = .95
        net.shader.inputs['Specular IOR Level'].default_value = .2
