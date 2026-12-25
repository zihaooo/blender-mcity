"""Roads / cover. Materials of the pieces; the average colours stand in the palette.

cast_iron   weathered: rust in two shades, dirt in the recesses, paler worn tops
collar      dirty concrete round a casting, uneven
shaft       the dark below grates, in the throat of an inlet and in pick holes: no shine of the sky

A piece may have a tone of its own: the property `tone_offset` of its objects (red, green, blue, linear) is added to a factor of 1,
so that an object without it keeps the average colour. The property `level` is the height of the middle of a mesh in its piece."""
from mcity.blender.nodes import Net
from mcity.blender.parts import materials

LOW, TOP = -.0045, -.0010                       # heights in a piece between which a face counts as recess or as top
TOPS = .60                                      # share of the tops in the area of a cover
RECESS = .66                                    # brightness of the recesses; the tops make up for it


def dress():
    for name, nodes in (('cast_iron', iron), ('collar', collar), ('shaft', shaft)):
        if 'average_base_colour' not in materials[name]:
            net = Net(materials[name])
            colour = tuple(net.shader.inputs['Base Color'].default_value[:3])
            materials[name]['average_base_colour'] = list(colour)
            nodes(net, colour)


def shaft(net, colour):
    net.shader.inputs['Specular IOR Level'].default_value = 0.
    net.shader.inputs['Roughness'].default_value = 1.


def collar(net, colour):
    dirt = net.math('MULTIPLY_ADD', net.noise(5., 6., .7), .9, .55)      # both factors have the mean 1
    grain = net.math('MULTIPLY_ADD', net.noise(260., 2.), .6, .7)
    net.put(net.scale(colour, net.math('MULTIPLY', dirt, grain)), net.shader.inputs['Base Color'])
    net.shader.inputs['Roughness'].default_value = .92


def iron(net, colour):
    fine = net.noise(420., 3., .6)
    # Every factor has the mean 1: a noise is .5 on average.
    blotch = net.math('MULTIPLY_ADD', net.noise(26., 4., .6), 1.1, .45)
    grain = net.math('MULTIPLY_ADD', fine, 1., .5)
    height = net.new('ShaderNodeSeparateXYZ')
    net.put(net.new('ShaderNodeTexCoord').outputs['Object'], height.inputs[0])
    level = net.new('ShaderNodeAttribute', attribute_type='OBJECT', attribute_name='level')
    top = net.ramp(net.math('ADD', height.outputs[2], level.outputs['Fac']), LOW, TOP)
    worn = net.math('MULTIPLY_ADD', top, (1-RECESS)/TOPS, RECESS)
    light = net.math('MULTIPLY', net.math('MULTIPLY', blotch, grain), worn)
    shade = net.mix(net.ramp(net.noise(9., 3.), .25, .75), (.90, 1.02, 1.10), (1.10, .98, .90))
    tone = net.new('ShaderNodeAttribute', attribute_type='OBJECT', attribute_name='tone_offset')
    own = net.new('ShaderNodeVectorMath', operation='ADD')
    net.put((1, 1, 1), own.inputs[0])
    net.put(tone.outputs['Vector'], own.inputs[1])
    base = colour
    for factor in (shade, own.outputs[0]):
        times = net.new('ShaderNodeVectorMath', operation='MULTIPLY')
        net.put(base, times.inputs[0])
        net.put(factor, times.inputs[1])
        base = times.outputs[0]
    net.put(net.scale(base, light), net.shader.inputs['Base Color'])
    net.put(net.math('MULTIPLY_ADD', top, -.14, .84), net.shader.inputs['Roughness'])
    net.shader.inputs['Metallic'].default_value = 0.
    net.shader.inputs['Specular IOR Level'].default_value = .35
    bump = net.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = .5, .001
    net.put(fine, bump.inputs['Height'])
    net.put(bump.outputs[0], net.shader.inputs['Normal'])
