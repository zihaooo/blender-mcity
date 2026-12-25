"""Roads / marking. Worn paint: how much of each marking is left, from the July photos.

The masks and their places come from scripts/measure/paint_wear.py, the settings from 'wear' in layout/markings.json. Every corner of a
painted face gets its place in the picture of masks as the UV layer 'Wear'. Other objects in the same white have no such layer: they stay
new and clean. All paints share the node group 'paint_wear'."""
import json

import bpy
import numpy as np

from mcity import ROOT
from mcity.blender import parts
from mcity.blender.nodes import Net, picture

PLAN = ROOT/'layout/fitted/paint_wear.json'
LOOK = json.loads((ROOT/'layout/markings.json').read_text())['wear']
PAINTS = ('white', 'yellow', 'yellow_bright', 'yellow_deep', 'blue_paint', 'black_paint')      # with masks
SOUND = ('logo', 'blue')                        # the disk of the roundabout: all of its paint is left, it is only dusty
NEAR = .05                                      # a face may lie this far outside its stroke, because outlines are rounded to 1 cm


def along(line, p):
    """Metres along a line and to the left of it for points p (n, 2). The ends reach a little further, straight on."""
    a, way = line[:-1], np.diff(line, axis=0)
    size = np.linalg.norm(way, axis=1)
    way = way/size[:, None]
    d = p[:, None]-a
    s = (d*way).sum(2)
    first, last = np.arange(len(a)) == 0, np.arange(len(a)) == len(a)-1
    held = s.clip(np.where(first, -NEAR, 0), size+np.where(last, NEAR, 0))
    k = np.linalg.norm(d-held[..., None]*way, axis=2).argmin(1)
    n = np.arange(len(p))
    left = way[k, 0]*d[n, k, 1]-way[k, 1]*d[n, k, 0]
    return np.r_[0, size.cumsum()][k]+s[n, k], left


def places(plan, colour, faces):
    """Place in the picture (n, 3, 2) of painted faces (n, 3, 2) in MAP metres; 0 where no stroke fits."""
    out, best = np.zeros(faces.shape), np.full(len(faces), np.inf)
    middle = faces.mean(1)
    wide, high = plan['size']
    for piece in plan['pieces']:
        if piece['colour'] != colour:
            continue
        line, half = np.array(piece['line']), piece['half']
        near = np.flatnonzero(((middle > line.min(0)-half-NEAR) & (middle < line.max(0)+half+NEAR)).all(1))
        if not len(near):
            continue
        x, y, w, h = piece['box']

        def pixel(points):
            s, t = along(line, points)
            return (s-piece['start'][0])/piece['step'][0], (t-piece['start'][1])/piece['step'][1], np.abs(t)
        col, _, off = pixel(middle[near])
        # Where strokes cross, the narrower one counts; of the rows of a long line, the one that reaches furthest around the face.
        slack = np.minimum(col, w-1-col)*piece['step'][0]
        poor = 10*np.maximum(off-half, 0)+half-.001*np.minimum(slack, 2.)
        ok = (off < half+NEAR) & (slack > -NEAR) & (poor < best[near])
        some = near[ok]
        if not len(some):
            continue
        col, row, _ = pixel(faces[some].reshape(-1, 2))
        out[some] = np.c_[(x+col.clip(0, w-1)+.5)/wide, 1-(y+row.clip(0, h-1)+.5)/high].reshape(-1, 3, 2)
        best[some] = poor[ok]
    return out


def threshold(share, soft):
    """The threshold at which this share of the paint is left, when the lots are even between 0 and 1 and the edge of a chip is soft."""
    tail = np.sqrt(2*soft*(1-soft)*np.minimum(share, 1-share))
    end = np.where(np.minimum(share, 1-share) < soft/(2*(1-soft)), tail, np.minimum(share, 1-share)*(1-soft)+soft/2)
    return np.where(share < .5, end, 1-end)


def coat(image):
    """The node group: colour, roughness and alpha of a paint of this flat colour. sound: 1 for paint on the road without a mask. Inputs are the settings in layout/markings.json."""
    # The picture holds two masks. Red: which part of the stones is painted. Green: the film, how much of whole paint this paint has everywhere.
    tree = bpy.data.node_groups.new('paint_wear', 'ShaderNodeTree')
    for name, way, kind, value in (('colour', 'INPUT', 'Color', None), ('new_roughness', 'INPUT', 'Float', .85), ('sound', 'INPUT', 'Float', 0.), *((k, 'INPUT', 'Float', v) for k, v in LOOK['values'].items()),
                                   ('colour', 'OUTPUT', 'Color', None), ('roughness', 'OUTPUT', 'Float', None), ('alpha', 'OUTPUT', 'Float', None)):
        socket = tree.interface.new_socket(name, in_out=way, socket_type='NodeSocket'+kind)
        if value is not None:
            socket.default_value = value
    net = Net(tree)
    m, given, out = net.math, net.new('NodeGroupInput').outputs, net.new('NodeGroupOutput').inputs
    place = net.new('ShaderNodeUVMap', uv_map='Wear').outputs[0]
    split = net.new('ShaderNodeSeparateXYZ')
    net.put(place, split.inputs[0])
    masked = m('GREATER_THAN', split.outputs[0], 1e-5)
    mask = net.new('ShaderNodeTexImage', image=image, extension='EXTEND')
    net.put(place, mask.inputs[0])
    both = net.new('ShaderNodeSeparateColor')
    net.put(mask.outputs[0], both.inputs[0])
    share, film = (m('MAXIMUM', v, m('SUBTRACT', 1., masked)) for v in both.outputs[:2])
    # Chips: whole stones of the asphalt are bare or painted. Every point draws a lot, even between 0 and 1; the mean stays the share.
    cells = net.new('ShaderNodeTexVoronoi', voronoi_dimensions='2D')
    net.put(net.p, cells.inputs['Vector'])
    net.put(m('DIVIDE', 1., given['stone_size']), cells.inputs['Scale'])
    pick = net.new('ShaderNodeSeparateColor')
    net.put(cells.outputs['Color'], pick.inputs[0])
    patch = net.ramp(net.noise(45., 4., .7), .30, .70)
    even = net.new('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
    net.put(m('ADD', m('MULTIPLY', pick.outputs[0], given['by_stone']), m('MULTIPLY', patch, m('SUBTRACT', 1., given['by_stone']))), even.inputs['Value'])
    even.inputs['From Min'].default_value, even.inputs['From Max'].default_value = LOOK['even']
    soft = LOOK['softness']
    lot = m('MULTIPLY_ADD', even.outputs[0], 1-soft, soft/2)
    limit = net.new('ShaderNodeFloatCurve')
    points = limit.mapping.curves[0].points
    for x in np.linspace(0, 1, 13)[1:-1]:
        points.new(x, float(threshold(x, soft)))
    net.put(share, limit.inputs['Value'])
    far = m('DIVIDE', net.new('ShaderNodeCameraData').outputs['View Distance'], given['fade'])
    near = m('DIVIDE', 1., m('MULTIPLY_ADD', far, far, 1.))                  # far away a pixel holds many stones: only their share is left
    chip = m('MULTIPLY_ADD', m('SUBTRACT', limit.outputs[0], lot), 1/soft, .5, clamp=True)
    left = m('MULTIPLY_ADD', m('SUBTRACT', chip, share), near, share)
    # Paint is a film with an upper side only: light that comes from the road below it passes. So it casts no shadow on the road, at any height.
    above = m('SUBTRACT', 1., net.new('ShaderNodeNewGeometry').outputs['Backfacing'])
    worn = m('MAXIMUM', masked, given['sound'])
    net.put(m('MULTIPLY', m('MULTIPLY', left, film), m('MAXIMUM', above, m('SUBTRACT', 1., worn))), out['alpha'])
    # Dust and rubber in soft spots and on single stones, a little more on thin paint. Around 0, so that the average colour stays.
    spots = m('SUBTRACT', net.ramp(net.noise(2.3, 5.), .30, .70), .5)
    grain = m('MULTIPLY', m('SUBTRACT', pick.outputs[1], .5), near)
    dirt = m('ADD', m('MULTIPLY', spots, given['spots']), m('MULTIPLY', grain, given['grain']))
    light = m('MULTIPLY_ADD', worn, m('MULTIPLY', dirt, -1.), 1.)
    net.put(net.scale(given['colour'], light), out['colour'])
    net.put(m('MULTIPLY_ADD', worn, m('SUBTRACT', given['roughness'], given['new_roughness']), given['new_roughness']), out['roughness'])
    return tree


def solid(code):
    """A colour of layout/markings.json as linear light, with alpha."""
    return *(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in (c/255 for c in bytes.fromhex(code))), 1.


def dress(material, tree):
    net = Net(material)
    flat = tuple(net.shader.inputs['Base Color'].default_value)
    paint = net.new('ShaderNodeGroup', node_tree=tree)
    film = solid(LOOK['solid'][material.name]) if material.name in LOOK['solid'] else flat
    paint.inputs['colour'].default_value = film
    paint.inputs['new_roughness'].default_value = net.shader.inputs['Roughness'].default_value
    paint.inputs['sound'].default_value = float(material.name in SOUND)
    if material.name in LOOK['roughness']:
        paint.inputs['roughness'].default_value = LOOK['roughness'][material.name]
    for name, socket in (('colour', 'Base Color'), ('roughness', 'Roughness')):
        net.put(paint.outputs[name], net.shader.inputs[socket])
    if material.name != 'blue':                                             # the disk is the ground itself, all others are films on it
        net.put(paint.outputs['alpha'], net.shader.inputs['Alpha'])
    material['average_base_colour'] = list(film[:3])                         # read by scripts/score/material_pass.py


def wear():
    """Called by scripts/build/details.py after the surfaces are built."""
    plan = json.loads(PLAN.read_text())
    changed = [c for c, value in plan['colours'].items() if parts.palette[c] != value]
    if changed:
        raise ValueError(f'the film of the paint was measured for other colours of {changed}: change them in scripts/measure/paint_wear.py and run its step pack')
    lost = total = 0
    for obj in bpy.data.objects:
        if obj.get('source') != 'components/roads/marking/model.py' or obj.data.materials[0].name not in PAINTS:
            continue
        mesh = obj.data
        points, corner = np.empty(3*len(mesh.vertices)), np.empty(len(mesh.loops), int)
        mesh.vertices.foreach_get('co', points)
        mesh.loops.foreach_get('vertex_index', corner)
        at = points.reshape(-1, 3)[:, :2]+np.array(obj.parent.location)[:2]
        uv = places(plan, mesh.materials[0].name.split('_bright')[0].split('_deep')[0], at[corner].reshape(-1, 3, 2))
        lost, total = lost+int((uv[:, 0, 0] == 0).sum()), total+len(uv)
        layer = mesh.uv_layers.get('Wear') or mesh.uv_layers.new(name='Wear')
        layer.data.foreach_set('uv', uv.astype('f').ravel())
        mesh.uv_layers.active = mesh.uv_layers['Metres']
    print('Paint wear', total, 'faces,', lost, 'on no stroke')
    if lost:
        raise ValueError(f'{lost} faces of paint lie on no stroke. layout/fitted/paint_wear.json does not fit the markings: run scripts/measure/paint_wear.py')
    tree = coat(picture(PLAN.with_suffix('.png')))
    for name in PAINTS+SOUND:
        dress(parts.materials[name], tree)
