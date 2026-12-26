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
from components.road.surface.look import stone_share

PLAN = ROOT/'layout/fitted/paint_wear.json'
LOOK = json.loads((ROOT/'layout/markings.json').read_text())['wear']
PAINTS = ('white', 'yellow', 'yellow_bright', 'yellow_deep', 'yellow_pale', 'blue_paint', 'black_paint')      # with masks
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
    # Specks: single stones that stand out of sound paint, and pits in it. The masks measure paint against the best paint of its line, so they know nothing of
    # them. A thin film has more of them. What they take is given back to the film, and to its colour where it is whole: the mean light of a line stays.
    more = m('MULTIPLY_ADD', m('SUBTRACT', 1., film), given['thin'], 1.)
    many = m('MULTIPLY', m('MULTIPLY', more, given['specks']), masked)
    (low, high), rim = LOOK['speck'], LOOK['speck_rim']
    covered = stone_share(low, high, rim)                                    # part of its cell that a speck takes
    free = m('SUBTRACT', 1., m('MULTIPLY', many, covered))
    crowd = m('MULTIPLY_ADD', net.noise(1/LOOK['speck_group'], 3., .6), 4., -2.)       # around 0: they stand in groups
    many = m('MULTIPLY', many, m('MAXIMUM', m('MULTIPLY_ADD', crowd, given['gather'], 1.), 0.))
    spot = m('DIVIDE', m('SUBTRACT', m('MULTIPLY_ADD', pick.outputs[1], high-low, low), cells.outputs['Distance']), rim, clamp=True)
    spot = m('MULTIPLY', m('LESS_THAN', pick.outputs[2], many), spot)
    usual = m('MULTIPLY', many, covered)
    bare = m('MULTIPLY_ADD', m('SUBTRACT', spot, usual), near, usual)
    lack = m('MAXIMUM', m('SUBTRACT', film, free), 0.)
    film = m('MULTIPLY', m('MINIMUM', m('DIVIDE', film, free), 1.), m('SUBTRACT', 1., bare))
    # Paint is a film with an upper side only: light that comes from the road below it passes. So it casts no shadow on the road, at any height.
    above = m('SUBTRACT', 1., net.new('ShaderNodeNewGeometry').outputs['Backfacing'])
    worn = m('MAXIMUM', masked, given['sound'])
    net.put(m('MULTIPLY', m('MULTIPLY', left, film), m('MAXIMUM', above, m('SUBTRACT', 1., worn))), out['alpha'])
    # Dust and rubber in soft spots and on single stones, a little more on thin paint. Around 0, so that the average colour stays.
    spots = m('SUBTRACT', net.ramp(net.noise(*LOOK['spot_sizes']), .30, .70), .5)
    grain = m('MULTIPLY', m('SUBTRACT', pick.outputs[1], .5), near)
    dirt = m('ADD', m('MULTIPLY', m('MULTIPLY', spots, more), given['spots']), m('MULTIPLY', grain, given['grain']))
    light = m('MULTIPLY', m('MULTIPLY_ADD', worn, m('MULTIPLY', dirt, -1.), 1.), m('ADD', 1., m('MULTIPLY', lack, 1-LOOK['under'])))
    net.put(net.scale(given['colour'], light), out['colour'])
    net.put(m('MULTIPLY_ADD', worn, m('SUBTRACT', given['roughness'], given['new_roughness']), given['new_roughness']), out['roughness'])
    return tree


def solid(code):
    """A colour of layout/markings.json as linear light, with alpha."""
    return *(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in (c/255 for c in bytes.fromhex(code))), 1.


def rubbed_band(net, look):
    """1 where the disk is rubbed most, 0 where it is whole: a band along the rim, worst on one side."""
    m, (x, y) = net.math, look['centre']
    offset = net.new('ShaderNodeVectorMath', operation='MULTIPLY_ADD')          # from the centre, level
    net.put(net.p, offset.inputs[0])
    offset.inputs[1].default_value, offset.inputs[2].default_value = (1, 1, 0), (-x, -y, 0)
    size = net.new('ShaderNodeVectorMath', operation='LENGTH')
    net.put(offset.outputs[0], size.inputs[0])
    size = size.outputs['Value']
    ahead = net.new('ShaderNodeVectorMath', operation='DOT_PRODUCT')
    net.put(offset.outputs[0], ahead.inputs[0])
    side = np.radians(look['side'])
    ahead.inputs[1].default_value = np.cos(side), np.sin(side), 0
    turn = m('DIVIDE', ahead.outputs['Value'], m('MAXIMUM', size, .01))         # cosine of the angle to the worst side
    inner, full = (look['radius']-w for w in look['band'])
    turned = m('MAXIMUM', net.ramp(turn, *np.cos(np.radians(look['spread'])).tolist()), look['rest'])
    return m('MULTIPLY', net.ramp(size, inner, full), turned)


def sheen(net, look):
    """A closed film of paint is smooth: at a flat angle it mirrors the sky and stays dark towards the sun. In a band along the rim it is worn in fine
    streaks; these light up against the sun and glint, because a fine relief tilts their surface. From other sides they hardly show, as in the photos."""
    m = net.math
    along = net.new('ShaderNodeVectorMath', operation='MULTIPLY')              # the streaks run north
    net.put(net.p, along.inputs[0])
    along.inputs[1].default_value = 1, 1/look['streak'], 1
    gather = m('MULTIPLY_ADD', net.noise(1/look['cloud'], 2.), look['gather'], -look['gather']/2)      # streaks stand in groups
    shut = m('MULTIPLY_ADD', rubbed_band(net, look), look['push'], -look['push'])                       # lowers the noise outside the band
    worn = net.ramp(m('ADD', m('ADD', net.noise(1/look['patch'], 8., .72, along.outputs[0]), gather), shut), *look['edge'])
    for key, socket in (('roughness', 'Roughness'), ('specular', 'Specular IOR Level')):
        whole, rubbed = look[key]
        net.put(m('MULTIPLY_ADD', worn, rubbed-whole, whole), net.shader.inputs[socket])
    net.shader.inputs['Specular Tint'].default_value = *look['tint'], 1.
    far = m('DIVIDE', net.new('ShaderNodeCameraData').outputs['View Distance'], LOOK['values']['fade'])
    near = m('DIVIDE', 1., m('MULTIPLY_ADD', far, far, 1.))
    bump = net.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = bump.inputs['Distance'].default_value = 1.                  # the relief is in metres
    grain = m('SUBTRACT', net.noise(1/look['grain'], 2., .6), .5)                                       # around 0, so that the edge of a patch is no step
    net.put(m('MULTIPLY', grain, m('MULTIPLY', m('MULTIPLY', worn, near), look['relief'])), bump.inputs['Height'])
    net.put(bump.outputs[0], net.shader.inputs['Normal'])


def dress(material, tree):
    net = Net(material)
    flat = tuple(net.shader.inputs['Base Color'].default_value)
    paint = net.new('ShaderNodeGroup', node_tree=tree)
    film = solid(LOOK['solid'][material.name]) if material.name in LOOK['solid'] else flat
    paint.inputs['colour'].default_value = film
    paint.inputs['new_roughness'].default_value = net.shader.inputs['Roughness'].default_value
    paint.inputs['sound'].default_value = float(material.name in SOUND)
    for name, socket in (('colour', 'Base Color'), ('roughness', 'Roughness')):
        net.put(paint.outputs[name], net.shader.inputs[socket])
    if material.name != 'blue':                                             # the disk is the ground itself, all others are films on it
        net.put(paint.outputs['alpha'], net.shader.inputs['Alpha'])
    if material.name in LOOK['sheen']:
        sheen(net, LOOK['sheen'][material.name])
    material['average_base_colour'] = list(film[:3])                         # read by scripts/score/material_pass.py


def wear():
    """Called by scripts/build/details.py after the surfaces are built."""
    plan = json.loads(PLAN.read_text())
    changed = [c for c, value in plan['colours'].items() if parts.palette[c] != value]
    if changed:
        raise ValueError(f'the film of the paint was measured for other colours of {changed}: change them in scripts/measure/paint_wear.py and run its step pack')
    lost = total = 0
    for obj in bpy.data.objects:
        if obj.get('source') != 'components/road/marking/model.py' or obj.data.materials[0].name not in PAINTS:
            continue
        mesh = obj.data
        points, corner = np.empty(3*len(mesh.vertices)), np.empty(len(mesh.loops), int)
        mesh.vertices.foreach_get('co', points)
        mesh.loops.foreach_get('vertex_index', corner)
        at = points.reshape(-1, 3)[:, :2]+np.array(obj.parent.location)[:2]
        uv = places(plan, 'yellow' if mesh.materials[0].name.startswith('yellow') else mesh.materials[0].name, at[corner].reshape(-1, 3, 2))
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
