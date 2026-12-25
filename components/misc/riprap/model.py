"""Misc / riprap. The broken stone along the ditch at the south drain: one object whose points carry a few shared stones.

Settings, outlines and the measured large stones: layout/riprap.json. Measured height of the top: layout/fitted/riprap_top.json, written by
scripts/measure/riprap_top.py. pile.py lays the stones on the ground of this build, so they follow every change of it.
"""
import json

from mcity.blender import nodes
from mcity.blender.parts import ROOT, Instance, base, bpy, collection, ground, materials, np, source, uv_map
from components.misc.riprap.pile import stones
from components.misc.riprap.shapes import stone
from components.vegetation.tall_grass.lawn import carry

PLAN, TOP = ROOT/'layout/riprap.json', ROOT/'layout/fitted/riprap_top.json'
# Planes that split each shape, worn corners, hollow faces. The second half is for small stones
CUTS = *[(7, 7, True)]*4, *[(3, 2, False)]*4
SOFT = np.radians(42)                   # edges below this angle are worn round


def paint(mat, look):
    """Broken limestone: every stone has its own tone, with paler dust on what faces up and dark stains. look: see layout/riprap.json."""
    net = nodes.Net(mat)
    own = net.new('ShaderNodeAttribute', attribute_type='INSTANCER', attribute_name='tone').outputs['Fac']
    warm = net.new('ShaderNodeAttribute', attribute_type='INSTANCER', attribute_name='warm').outputs['Fac']
    colour = np.array(look['colour'])
    grey, brown = colour*look['grey'], colour*look['brown']
    grain, blot = net.noise(160., 3.), net.noise(18., 4., .6)
    light = net.math('MULTIPLY', own, net.math('MULTIPLY_ADD', grain, .5, .75))
    light = net.math('MULTIPLY', light, net.math('MULTIPLY_ADD', net.ramp(blot, .35, .65), .3, .85))
    net.put(net.scale(net.mix(warm, tuple(grey), tuple(brown)), light), net.shader.inputs['Base Color'])
    bump = net.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value, bump.inputs['Strength'].default_value = 1., .6
    net.put(net.math('ADD', net.math('MULTIPLY', net.noise(35., 4.), .012), net.math('MULTIPLY', grain, .0015)), bump.inputs['Height'])
    net.put(bump.outputs[0], net.shader.inputs['Normal'])
    net.shader.inputs['Roughness'].default_value = .92
    net.shader.inputs['Specular IOR Level'].default_value = .25


def form(number, corners, triangles):
    mesh = bpy.data.meshes.new(f'riprap_stone_{number}')
    mesh.from_pydata(corners.tolist(), [], triangles.tolist())
    if mesh.validate():
        raise ValueError(mesh.name)
    uv_map(mesh)
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=SOFT)
    mesh.materials.append(materials['riprap'])
    return bpy.data.objects.new(mesh.name, mesh)


def riprap():
    plan, top = json.loads(PLAN.read_text()), json.loads(TOP.read_text())
    origin, along = np.array(plan['origin']), np.array(plan['along'])/np.linalg.norm(plan['along'])
    axes = np.array([along, [along[1], -along[0]]])
    forms = [stone(k, *cuts) for k, cuts in enumerate(CUTS)]

    def height(p):
        return np.array([ground(*xy) for xy in origin+p @ axes])
    rows, report = stones(plan, top, height, forms)
    paint(materials['riprap'], plan['look'])
    group = bpy.data.collections.new('riprap_stones')                   # in no scene: only the points use them
    for k, (corners, triangles, _) in enumerate(forms):
        group.objects.link(form(k, corners, triangles))
    o = Instance('riprap', base(origin))
    points = np.c_[origin+rows[:, :2] @ axes, rows[:, 2]]-o.start
    mesh = bpy.data.meshes.new(o.obj.name+'_stones')
    mesh.from_pydata(points.tolist(), [], [])
    mesh.uv_layers.new(name='Metres')
    turn = rows[:, 7:10].copy()
    turn[:, 2] += np.arctan2(-along[0], along[1])+np.pi/2                # from the frame of the ditch to MAP
    rng, kind = np.random.default_rng(plan['seed']+1), rows[:, 10]
    look = plan['look']
    tone = np.exp(rng.normal(size=len(rows))*look['spread'])
    tone *= np.where(kind == 2, look['strip'], 1.)/tone[kind != 2].mean()
    for name, sort, key, values in (('turn', 'FLOAT_VECTOR', 'vector', turn), ('size', 'FLOAT_VECTOR', 'vector', rows[:, 4:7]),
                                    ('pick', 'INT', 'value', rows[:, 3]), ('tone', 'FLOAT', 'value', tone),
                                    ('warm', 'FLOAT', 'value', rng.random(len(rows))),
                                    ('measured', 'INT', 'value', kind == 1)):
        mesh.attributes.new(name, sort, 'POINT').data.foreach_set(key, np.asarray(values, 'i' if sort == 'INT' else 'f').ravel())
    area = np.prod(rows[:, 4:6], axis=1)                                # read by scripts/score/material_pass.py
    materials['riprap']['average_base_colour'] = [float(v) for v in np.array(look['colour'])*np.average(tone, weights=area)]
    child = o.attach('stones', mesh, o.path)
    child['hide_in_measurement_passes'] = True
    child['invented'] = 'all stones without the attribute "measured", and the part behind the pipe end'
    carry(child, group)
    child.modifiers[0].show_viewport = True
    child.modifiers[0].node_group.name = 'riprap'
    triangles = sum(len(forms[int(k)][1]) for k in rows[:, 3])
    if triangles > 150000:
        raise ValueError(f'The riprap has {triangles} triangles, more than 150,000')
    print(f"Riprap: {len(rows)} stones, {(kind == 1).sum()} measured, {triangles} triangles; top against the measured height {report['gap']} m")
