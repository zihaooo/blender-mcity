"""Roads / dirt. Stains, tape, dust and small damage, from layout/pavement_dirt.json. Dimensions in metres."""
import json

from mcity.blender.nodes import Net
from mcity.blender.parts import ROOT, bpy, materials, np
from components.road.detail.sheet import lay

PLAN = ROOT/'layout/pavement_dirt.json'
SETTINGS = ('strength', 'soft', 'ragged', 'patchy', 'roughness')


def linear(code):
    return [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in (c/255 for c in bytes.fromhex(code))]


def paint(mat):
    """Soft, uneven rims. Every sheet carries its own settings and its colour as properties."""
    net = Net(mat)

    def own(name, output='Fac'):
        return net.new('ShaderNodeAttribute', attribute_type='OBJECT', attribute_name=name).outputs[output]
    strength, soft, ragged, patchy, roughness = (own(k) for k in SETTINGS)
    place = net.new('ShaderNodeSeparateXYZ')
    net.put(net.new('ShaderNodeUVMap', uv_map='Metres').outputs[0], place.inputs[0])
    inside = net.math('DIVIDE', place.outputs[1], soft)
    wave = net.math('MULTIPLY', net.math('SUBTRACT', net.noise(13., 5., .65), .5), 2.2)
    cover = net.ramp(net.math('MULTIPLY_ADD', wave, ragged, inside), .15, .85)
    holes = net.math('MULTIPLY', net.ramp(net.noise(55., 3.), .40, .60), patchy)
    net.put(net.math('MULTIPLY', net.math('MULTIPLY', cover, strength), net.math('SUBTRACT', 1., holes)), net.shader.inputs['Alpha'])
    net.put(net.scale(own('tint', 'Vector'), net.math('MULTIPLY_ADD', net.noise(160., 2.), .7, .65)), net.shader.inputs['Base Color'])
    net.put(roughness, net.shader.inputs['Roughness'])


def dirt():
    """Called by scripts/build/details.py after the surfaces are built."""
    lay('stain')
    plan, weight = json.loads(PLAN.read_text()), {}
    for number, mark in enumerate(plan['marks']):
        mark = plan['kinds'][mark['kind']] | mark
        sheet = bpy.data.objects.get(f'stain_{number:03}_surface')
        if sheet is None:                                          # a temporary mark that is switched off
            continue
        for key in SETTINGS:
            sheet[key] = float(mark[key])
        sheet['tint'] = linear(mark['colour'])
        if mark.get('no_shadow'):                                  # else a dark line runs beside a narrow pale one
            sheet.visible_shadow = False
        if 'height' in mark:                                       # a heap: scripts/check/verify.py lets it stand above the paving
            sheet['height'] = mark['height']
        sheet.parent['mark'] = f"{mark['kind']}: {mark['name']}"
        area = sum(p.area for p in sheet.data.polygons)*mark['strength']
        weight.setdefault(mark['material'], []).append((area, *linear(mark['colour'])))
    for name, rows in weight.items():
        rows = np.array(rows)
        paint(materials[name])
        materials[name]['average_base_colour'] = (rows[:, 1:]*rows[:, :1]).sum(0)/rows[:, 0].sum()
