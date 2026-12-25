"""Misc / riprap. The broken stone along the ditch at the south drain: one object whose points carry a few shared stones.

Settings, outlines and the measured large stones: layout/riprap.json. Measured height of the top: layout/fitted/riprap_top.json, written by
scripts/measure/riprap_top.py. pile.py lays the stones on the ground of this build, so they follow every change of it.
"""
import json

from mcity.blender import nodes
from mcity.blender.parts import ROOT, Instance, base, bpy, collection, ground, materials, np, source, uv_map
from components.terrain.rock.riprap.pile import stones
from components.terrain.rock.riprap.shapes import stone
from components.vegetation.tall_grass.lawn import carry

PLAN, TOP = ROOT/'layout/riprap.json', ROOT/'layout/fitted/riprap_top.json'
# Planes that split each shape, worn corners, depth of the bevel, how hollow the faces are, splits and depth of the chips. The second half is for
# small stones. Broken stone has sharp edges: a deep bevel makes river pebbles of it
CUTS = *[(7, 1, .012, .05, 2, .035)]*8, *[(4, 1, .02, .04, 0, .02)]*8
MOST = 6000000                          # triangles as drawn; the file holds each shape once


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
    up = net.new('ShaderNodeSeparateXYZ')
    net.put(net.new('ShaderNodeNewGeometry').outputs['Normal'], up.inputs[0])
    dusty = net.math('MULTIPLY', net.ramp(net.math('MULTIPLY_ADD', net.math('SUBTRACT', blot, .5), .8, up.outputs[2]), .35, .95), look['dust'])
    bare = net.scale(net.mix(warm, tuple(grey), tuple(brown)), light)
    net.put(net.mix(dusty, bare, net.scale(tuple(colour*look['dust_colour']), net.math('MULTIPLY_ADD', own, .6, .4))), net.shader.inputs['Base Color'])
    bump = net.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value, bump.inputs['Strength'].default_value = 1., .6
    net.put(net.math('ADD', net.math('MULTIPLY', net.noise(35., 4.), .008), net.math('MULTIPLY', grain, .0010)), bump.inputs['Height'])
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
    a, b, c = corners[triangles].swapaxes(0, 1)
    normals = np.zeros_like(corners)
    for k in range(3):                                              # large faces stay flat, the bevels between them turn round
        np.add.at(normals, triangles[:, k], np.cross(b-a, c-a))
    mesh.normals_split_custom_set_from_vertices((normals/np.linalg.norm(normals, axis=1)[:, None]).tolist())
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
    tone = np.exp(rng.normal(size=len(rows))*look['spread']).clip(0, look['lightest'])
    tone *= np.where(kind == 2, look['strip'], 1.)/tone[kind != 2].mean()
    for name, sort, key, values in (('turn', 'FLOAT_VECTOR', 'vector', turn), ('size', 'FLOAT_VECTOR', 'vector', rows[:, 4:7]),
                                    ('pick', 'INT', 'value', rows[:, 3]), ('tone', 'FLOAT', 'value', tone),
                                    ('warm', 'FLOAT', 'value', rng.random(len(rows))),
                                    ('measured', 'INT', 'value', kind == 1)):
        mesh.attributes.new(name, sort, 'POINT').data.foreach_set(key, np.asarray(values, 'i' if sort == 'INT' else 'f').ravel())
    area = np.prod(rows[:, 4:6], axis=1)                                # read by scripts/score/material_pass.py
    hue = (np.array(look['grey'])+look['brown'])/2
    hue = hue+look['dust']/2*(np.array(look['dust_colour'])-hue)         # about half of what is seen faces up
    materials['riprap']['average_base_colour'] = [float(v) for v in np.array(look['colour'])*hue*np.average(tone, weights=area)]
    child = o.attach('stones', mesh, o.path)
    child['hide_in_measurement_passes'] = True
    child['invented'] = 'all stones without the attribute "measured", and the part behind the pipe end'
    carry(child, group)
    child.modifiers[0].show_viewport = True
    child.modifiers[0].node_group.name = 'riprap'
    triangles = sum(len(forms[int(k)][1]) for k in rows[:, 3])
    if triangles > MOST:
        raise ValueError(f'The riprap has {triangles} triangles, more than {MOST}')
    print(f"Riprap: {len(rows)} stones, {(kind == 1).sum()} measured, {triangles} triangles; top against the measured height {report['gap']} m")
