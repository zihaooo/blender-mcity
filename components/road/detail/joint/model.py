"""Roads / joint. Joints of concrete slabs, curbs and walks and seams of the asphalt, from layout/pavement_joints.json. Dimensions in metres."""
from components.road.detail.sheet import lay
from mcity.blender.nodes import Net
from mcity.blender.parts import collection, materials
from mcity.classes import group


WORN = .6, .8      # the pale compound varies between .6 and 1.4 of its measured contrast, mean 1. With real gaps the line looked dashed from the street;
                   # the photos show one even line there, although 23 % of 1,036 places of 10 cm show no pale line in close July photos


def joints():
    """Called by scripts/build/details.py after the surfaces are built."""
    lay('joint')
    for strip in collection(group('joint')).objects:
        strip.visible_shadow = False                               # a strip stands for a groove. Its shadow would draw a second line beside it
    dress('joint', 1.)
    dress('joint_light', .2)


def dress(name, dirt):
    """Sand and dirt in the joints: darker and paler places of some decimetres and a fine grain. The average is the colour of the palette. dirt: 0 to 1."""
    mat = materials[name]
    if 'average_base_colour' in mat:
        return
    net = Net(mat)
    colour = tuple(net.shader.inputs['Base Color'].default_value[:3])
    mat['average_base_colour'] = list(colour)
    # Both factors have the mean 1: a noise is .5 on average.
    fill = net.math('MULTIPLY_ADD', net.noise(4., 3.), 1.2*dirt, 1-.6*dirt)
    grain = net.math('MULTIPLY_ADD', net.noise(180., 2.), .8*dirt, 1-.4*dirt)
    if name == 'joint_light':                                        # the pale compound is worn in places: there the concrete shows through
        left = net.math('MULTIPLY_ADD', net.ramp(net.noise(7., 2.), .3, .7), WORN[1], WORN[0])
        colour = net.mix(left, tuple(materials['walk_concrete'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value[:3]), colour)
        colour.node.clamp_factor = False
    net.put(net.scale(colour, net.math('MULTIPLY', fill, grain)), net.shader.inputs['Base Color'])
    net.shader.inputs['Metallic'].default_value = 0.
    net.shader.inputs['Roughness'].default_value = .95
    net.shader.inputs['Specular IOR Level'].default_value = .2
