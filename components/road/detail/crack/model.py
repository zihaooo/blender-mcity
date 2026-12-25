"""Roads / crack. Sealed and open cracks, from layout/fitted/pavement_sealer.json and pavement_cracks.json. Dimensions in metres.

The sealer is weathered bitumen: grey, not black, dusty, smoother than the asphalt, worn through in places. Settings of both materials:
"look" in layout/pavement_cracks.json. How dark the sealer is at every place was measured in the July photos and stands in
layout/fitted/pavement_sealer_tone.png (value / 100: share of the mean). Every pattern has the average 1, so the average colour stays that of the palette."""
import json

from components.road.detail.sheet import lay
from mcity.blender.nodes import Net, picture
from mcity.blender.parts import ROOT, materials

LOOK = json.loads((ROOT/'layout/pavement_cracks.json').read_text())['look']
CORNER, SIZE = (-52., -42.), (252., 412.)      # the picture of the tone in MAP metres, as in scripts/measure/pavement_sealer.py


def dress(name, tone=None):
    """Turn the flat colour of a material into a worn one."""
    look, net = LOOK[name], Net(materials[name])
    base = net.shader.inputs['Base Color']
    colour = tuple(base.default_value)[:3]
    materials[name]['average_base_colour'] = list(colour)
    far = net.math('DIVIDE', net.new('ShaderNodeCameraData').outputs['View Distance'], look['fade'])
    near = net.math('DIVIDE', 1., net.math('MULTIPLY_ADD', far, far, 1.))
    light = 1.
    for key in ('spots', 'dust', 'grain'):
        size, strength = look[key]
        spot = net.math('MULTIPLY_ADD', net.noise(1/size, 3., .6), 4., -2.)                                      # average 0
        if key == 'grain':
            net.put(net.math('MULTIPLY_ADD', spot, look['relief'], 0.), (height := net.new('ShaderNodeBump')).inputs['Height'])
            spot = net.math('MULTIPLY', spot, near)
        elif key == 'spots':
            net.put(net.math('MULTIPLY_ADD', spot, look['gloss'], look['roughness']), net.shader.inputs['Roughness'])
        light = net.math('MULTIPLY_ADD', spot, strength, light)
    height.inputs['Strength'].default_value = height.inputs['Distance'].default_value = 1.                       # the relief is in metres
    net.put(height.outputs[0], net.shader.inputs['Normal'])
    net.shader.inputs['Diffuse Roughness'].default_value = look['matt']
    if tone:
        light = net.math('MULTIPLY', light, net.math('MULTIPLY', net.on_map(picture(tone), CORNER, SIZE), 2.55))
    net.put(net.scale(colour, net.math('MAXIMUM', light, .25)), base)


def cracks():
    """Called by scripts/build/details.py after the surfaces are built."""
    dress('sealer', tone=ROOT/'layout/fitted/pavement_sealer_tone.png')
    dress('crack')
    lay('crack')
