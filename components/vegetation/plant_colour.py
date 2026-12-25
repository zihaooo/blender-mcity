"""Shared node group 'plant_colour': natural variation of the colour of leaves and grass.

vary(material, settings) puts it between the present base colour and everything that used it. All strengths 0: today's picture.
Every part keeps the average: it multiplies with factors whose mean is 1, or takes the dry blades' colour from the green ones.

each, each_hue     every blade or leaf (mesh attribute 'tone', 0 to 1): brightness, and yellow-green against blue-green
along, along_hue   root to tip, UV y: brightness and hue, both higher at the tip. along_middle: mean height of what a camera sees
dry, dry_colour    share of blades that are dry, and their colour. 'more_dry' adds dry ones without holding the average (autumn)
patch, patch_hue   noise at the world position, patch_size in metres
patch_dry          the same noise moves the share of dry blades by this part of 'dry': 1 = from none to twice as many
plant, plant_hue   one value per object, from its location. An object can also bring its own: properties 'plant_light' and 'plant_hue'
under              the side that faces down: paler, the upper side deeper by the same amount
most_green         limit of the hue strengths of one plant together, on the green side. 10 = no limit
most_yellow        the same on the yellow side: above about .2 single leaves turn tan. 10 = no limit
A strength s changes brightness by a factor from 1-s to 1+s. A hue strength h changes R by 1-h..1+h and B 'blue' times
as much: the direction in which the July plants vary, from saturated green to greyish straw. Lawn 2.1 to 2.5, tall grass about 3.8.
"""
import bpy

NAMES = ('each', 'each_hue', 'along', 'along_hue', 'dry', 'more_dry', 'patch', 'patch_hue', 'patch_dry', 'plant', 'plant_hue', 'under')


def group():
    if 'plant_colour' in bpy.data.node_groups:
        return bpy.data.node_groups['plant_colour']
    t = bpy.data.node_groups.new('plant_colour', 'ShaderNodeTree')
    face = t.interface
    face.new_socket('Color', in_out='INPUT', socket_type='NodeSocketColor')
    face.new_socket('dry_colour', in_out='INPUT', socket_type='NodeSocketColor')
    for n in NAMES:
        face.new_socket(n, in_out='INPUT', socket_type='NodeSocketFloat').default_value = 0.
    face.new_socket('along_middle', in_out='INPUT', socket_type='NodeSocketFloat').default_value = .5
    face.new_socket('blue', in_out='INPUT', socket_type='NodeSocketFloat').default_value = 2.
    face.new_socket('patch_size', in_out='INPUT', socket_type='NodeSocketFloat').default_value = 1.5
    face.new_socket('most_green', in_out='INPUT', socket_type='NodeSocketFloat').default_value = 10.
    face.new_socket('most_yellow', in_out='INPUT', socket_type='NodeSocketFloat').default_value = 10.
    face.new_socket('Color', in_out='OUTPUT', socket_type='NodeSocketColor')
    N, L = t.nodes, t.links
    a, z = N.new('NodeGroupInput').outputs, N.new('NodeGroupOutput')

    def math(op, *v, clamp=False):
        n = N.new('ShaderNodeMath'); n.operation, n.use_clamp = op, clamp
        for s, x in zip(n.inputs, v):
            if isinstance(x, (int, float)): s.default_value = x
            else: L.new(x, s)
        return n.outputs[0]

    def swing(x):                       # 0..1 to -1..1
        return math('MULTIPLY_ADD', x, 2., -1.)

    def vector(op, u, v):
        n = N.new('ShaderNodeVectorMath'); n.operation = op
        L.new(u, n.inputs[0])
        L.new(v, n.inputs['Scale'] if op == 'SCALE' else n.inputs[1])
        return n.outputs[0]
    tone = N.new('ShaderNodeAttribute'); tone.attribute_name = 'tone'
    tone = tone.outputs['Fac']
    other = lambda k: math('FRACT', math('MULTIPLY', tone, k))      # independent values from the one that is stored
    uv = N.new('ShaderNodeUVMap'); uv.uv_map = 'UV'
    y = N.new('ShaderNodeSeparateXYZ'); L.new(uv.outputs[0], y.inputs[0]); y = y.outputs[1]
    geo = N.new('ShaderNodeNewGeometry')
    place = N.new('ShaderNodeObjectInfo').outputs['Location']
    spot = N.new('ShaderNodeTexWhiteNoise'); spot.noise_dimensions = '3D'; L.new(place, spot.inputs['Vector'])
    parts = N.new('ShaderNodeSeparateColor'); L.new(spot.outputs['Color'], parts.inputs[0])

    def cloud(shift):
        n = N.new('ShaderNodeTexNoise'); n.inputs['Detail'].default_value, n.inputs['Roughness'].default_value = 6., .65
        at = N.new('ShaderNodeVectorMath'); at.operation = 'ADD'; at.inputs[1].default_value = (shift, shift, 0)
        L.new(geo.outputs['Position'], at.inputs[0]); L.new(at.outputs[0], n.inputs['Vector'])
        L.new(math('DIVIDE', 1., math('MAXIMUM', a['patch_size'], .01)), n.inputs['Scale'])
        return math('MINIMUM', math('MAXIMUM', math('MULTIPLY', math('SUBTRACT', n.outputs[0], .5), 4.), -1.), 1.)
    height = math('MULTIPLY', math('SUBTRACT', y, a['along_middle']), 2.)
    wide, tinted = cloud(0.), cloud(37.)
    tinted.node.name = 'tinted'
    light = math('ADD', 1., 0.)
    for name, x in (('each', swing(tone)), ('along', height), ('patch', wide), ('plant', swing(parts.outputs[0]))):
        light = math('MULTIPLY', light, math('MULTIPLY_ADD', a[name], x, 1.))
    hue = math('ADD', 0., 0.)
    for name, x in (('each_hue', swing(other(61.7))), ('along_hue', height), ('patch_hue', tinted), ('plant_hue', swing(parts.outputs[1]))):
        hue = math('ADD', hue, math('MULTIPLY', a[name], x))
    hue = math('MINIMUM', math('MAXIMUM', hue, math('MULTIPLY', a['most_green'], -1.)), a['most_yellow'])
    own = {}
    for name in ('plant_light', 'plant_hue'):       # 0 where the object has no such property
        n = N.new('ShaderNodeAttribute'); n.attribute_type, n.attribute_name = 'OBJECT', name; own[name] = n.outputs['Fac']
    light, hue = math('MULTIPLY', light, math('ADD', own['plant_light'], 1.)), math('ADD', hue, own['plant_hue'])
    # green blades give up what the dry ones have more, so that the mean stays Color
    share = math('MINIMUM', a['dry'], .9)
    green = N.new('ShaderNodeVectorMath'); green.operation = 'SUBTRACT'
    L.new(a['Color'], green.inputs[0]); L.new(vector('SCALE', a['dry_colour'], share), green.inputs[1])
    green = vector('SCALE', green.outputs[0], math('DIVIDE', 1., math('SUBTRACT', 1., share)))
    floor = N.new('ShaderNodeVectorMath'); floor.operation = 'MAXIMUM'; L.new(green, floor.inputs[0]); floor.inputs[1].default_value = (0, 0, 0)
    pick = N.new('ShaderNodeMix'); pick.data_type = 'RGBA'
    L.new(math('LESS_THAN', other(23.3), math('ADD', math('MULTIPLY', share, math('MULTIPLY_ADD', a['patch_dry'], tinted, 1.)), a['more_dry'])), pick.inputs[0])
    L.new(floor.outputs[0], pick.inputs[6]); L.new(a['dry_colour'], pick.inputs[7])
    tint = N.new('ShaderNodeCombineXYZ')
    L.new(math('ADD', 1., hue), tint.inputs[0]); tint.inputs[1].default_value = 1.; L.new(math('MAXIMUM', math('MULTIPLY_ADD', hue, a['blue'], 1.), 0.), tint.inputs[2])
    out = vector('SCALE', vector('MULTIPLY', pick.outputs[2], tint.outputs[0]), light)
    # Lower side: the side that faces down, whichever way the face is wound. It gets paler, the upper side deeper by the same amount.
    side = N.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Normal'], side.inputs[0])
    down = math('SUBTRACT', math('LESS_THAN', side.outputs[2], 0.), .5)
    grey = N.new('ShaderNodeRGBToBW'); L.new(out, grey.inputs[0])
    lift = N.new('ShaderNodeCombineXYZ'); [L.new(math('MULTIPLY', grey.outputs[0], 1.25), lift.inputs[i]) for i in range(3)]
    away = N.new('ShaderNodeVectorMath'); away.operation = 'SUBTRACT'; L.new(lift.outputs[0], away.inputs[0]); L.new(out, away.inputs[1])
    last = N.new('ShaderNodeVectorMath'); last.operation = 'MAXIMUM'; last.inputs[1].default_value = (0, 0, 0)
    L.new(vector('ADD', out, vector('SCALE', away.outputs[0], math('MULTIPLY', down, a['under']))), last.inputs[0]); L.new(last.outputs[0], z.inputs[0])
    return t


def vary(mat, dry_colour=None, socket=None, **strength):
    """Puts the group behind the socket that gives the material its base colour, or behind its fixed base colour."""
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    base = shader.inputs['Base Color']
    old = [n for n in nodes if n.type == 'GROUP' and n.node_tree and n.node_tree.name == 'plant_colour']
    if old:
        g = old[0]
    else:
        g = nodes.new('ShaderNodeGroup'); g.node_tree = group()
        source = socket or (base.links[0].from_socket if base.links else None)
        if source:
            users = [l.to_socket for l in source.links]
            links.new(source, g.inputs['Color'])
            for u in users: links.new(g.outputs[0], u)
        else:                           # a fixed colour: the light that passes through keeps its own tint
            flat = tuple(base.default_value)
            g.inputs['Color'].default_value = flat
            if 'average_base_colour' not in mat: mat['average_base_colour'] = list(flat[:3])     # scripts/score/material_pass.py reads it
            links.new(g.outputs[0], base)
            for n in [n for n in nodes if n.type == 'BSDF_TRANSLUCENT']:
                ratio = nodes.new('ShaderNodeVectorMath'); ratio.operation = 'MULTIPLY'
                ratio.inputs[1].default_value = [b/max(a, 1e-6) for a, b in zip(flat[:3], n.inputs['Color'].default_value)]
                links.new(g.outputs[0], ratio.inputs[0]); links.new(ratio.outputs[0], n.inputs['Color'])
    for k, v in strength.items():
        if isinstance(v, (int, float)): g.inputs[k].default_value = v
        else: links.new(v, g.inputs[k])
    if dry_colour: g.inputs['dry_colour'].default_value = (*dry_colour[:3], 1.)
    return g


def islands(faces, n):
    """Number of the separate piece that each point belongs to."""
    import numpy as np
    label = np.arange(n)
    while True:
        low = label[faces].min(1); new = label.copy()
        np.minimum.at(new, faces.ravel(), np.repeat(low, faces.shape[1])); new = new[new]
        if (new == label).all(): return np.unique(label, return_inverse=True)[1]
        label = new


def add_tone(mesh, seed, domain='POINT'):
    """One random value per blade or leaf, stored on the points or on the faces."""
    import numpy as np
    f = np.empty(len(mesh.loops), 'i'); mesh.loops.foreach_get('vertex_index', f); f = f.reshape(-1, 3)
    piece = islands(f, len(mesh.vertices))
    value = np.random.default_rng(seed).random(piece.max()+1).astype('f')[piece]
    if 'tone' in mesh.attributes: mesh.attributes.remove(mesh.attributes['tone'])
    mesh.attributes.new('tone', 'FLOAT', domain).data.foreach_set('value', value if domain == 'POINT' else value[f[:, 0]])
    return piece.max()+1
