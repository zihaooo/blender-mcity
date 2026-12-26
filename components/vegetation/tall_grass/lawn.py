"""Vegetation / mown lawn. Colour of the lawn ground and short blades on it. Dimensions in metres.

Settings: layout/placements/lawn.json, average colour: layout/fitted/lawn_average.json. Positions and the colour map:
work/lawn.npz, from scripts/build/lawn.py.
The blades are one object: points on the lawn mesh that carry shared tiles of blades. Renders draw them all; the viewport
draws every 20th blade, wider and just as high (LIGHT). Call lawn() last, when everything that stands in the lawns is in the scene: blades stay off it,
and the clumps of the tall stands too (bodies.py).
The tile meshes go to the grass library and their materials to the shared plant materials (grass_meshes() in model.py); the points stay in the scene.
"""
import ast
import hashlib
import inspect
import json
import zlib

from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from mcity.blender.parts import ROOT, bpy, np, pi
from mcity.classes import CLASSES, family, having
from mcity.plan import lawn as settings
from components.vegetation.plant_colour import add_tone, vary
from components.vegetation.tall_grass.bodies import bodies, clear_stands, is_soil, within

PLAN = ROOT/'layout/placements/lawn.json'
DATA = ROOT/'work/lawn.npz'
SITE = ROOT/'work/site.npz'
CORNER, SPAN = (-45., -45.), (245., 420.)      # the colour map in MAP metres
TUFT = .0625                                   # spacing of the smallest tiles
# key in the data, half width (0: a round tuft), index of the first of its four tiles
SIZES = (('big', .25, 0), ('mid', .125, 12), ('tuft', 0, 4), ('straw', 0, 8))
NEAR_GROUND = .12
LIGHT = 20, 4.                                 # viewport: one blade in this many, this many times as wide (chosen by the user, 2026-12-24)
BEND = .03                                     # most that a corner of a tile may lie off the ground
RING = (.11, .32), (.65, .2), .45              # round the iron of a cover: metres, share of dry tufts at these distances, their height (July photos)
LOW_TOP = .3                                    # slabs and footings up to this high are trimmed round like paving
COVER = .4                                     # no blades in a body whose top is up to this far above the ground: higher tops hide them


def linear(code):
    c = np.array(list(bytes.fromhex(code)))/255
    return (*np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4), 1.)


def fingerprint(plan, colours):
    """Changes with everything that changes the average colour of the ground texture."""
    code = ast.parse(inspect.getsource(paint)).body[0]
    code.body = code.body[1:]   # without the description: words do not change the colour
    text = json.dumps(plan['colour'], sort_keys=True)+ast.dump(code)
    return hashlib.sha256(text.encode()+colours.tobytes()).hexdigest()[:16]


def paint(mat, look, colours):
    """Mowing lines, dry grass and fine grain in place of the flat colour. colours: the map of scripts/build/lawn.py."""
    tree = mat.node_tree
    nodes, links = tree.nodes, tree.links
    shader = nodes['Principled BSDF']
    shader.inputs['Specular IOR Level'].default_value = 0.
    shader.inputs['Roughness'].default_value = 1.

    def new(kind, **settings):
        node = nodes.new(kind)
        for k, v in settings.items():
            setattr(node, k, v)
        return node

    def math(op, *values, clamp=False):
        node = new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for socket, v in zip(node.inputs, values):
            if isinstance(v, (int, float)):
                socket.default_value = v
            else:
                links.new(v, socket)
        return node.outputs[0]

    def noise(scale, detail, rough=.55):
        node = new('ShaderNodeTexNoise')
        for name, v in (('Scale', scale), ('Detail', detail), ('Roughness', rough)):
            node.inputs[name].default_value = v
        links.new(place, node.inputs['Vector'])
        return node.outputs[0]

    def ramp(v, low, high):
        return math('MULTIPLY_ADD', v, 1/(high-low), -low/(high-low), clamp=True)

    h, w = colours.shape[:2]
    image = bpy.data.images.new('lawn_map', w, h, alpha=False, is_data=True)
    image.pixels.foreach_set(np.dstack([colours/255, np.ones((h, w))]).astype('f').ravel())
    image.pack()
    place = new('ShaderNodeNewGeometry').outputs['Position']
    split = new('ShaderNodeSeparateXYZ')
    links.new(place, split.inputs[0])
    x, y = split.outputs[0], split.outputs[1]
    uv = new('ShaderNodeCombineXYZ')
    for i, v in enumerate((x, y)):
        links.new(math('MULTIPLY_ADD', v, 1/SPAN[i], -CORNER[i]/SPAN[i]), uv.inputs[i])

    def sample(how):
        node, parts = new('ShaderNodeTexImage', image=image, interpolation=how, extension='EXTEND'), new('ShaderNodeSeparateColor')
        links.new(uv.outputs[0], node.inputs[0])
        links.new(node.outputs[0], parts.inputs[0])
        return parts.outputs

    turn, soft = math('MULTIPLY', sample('Closest')[0], pi), sample('Linear')
    strength, dry = soft[1], soft[2]
    across = math('SUBTRACT', math('MULTIPLY', y, math('COSINE', turn)), math('MULTIPLY', x, math('SINE', turn)))
    across = math('ADD', across, math('MULTIPLY', noise(.08, 1.), .16))
    band = math('SINE', math('MULTIPLY', across, 2*pi/look['pass_width']))
    seam = math('POWER', math('ABSOLUTE', math('COSINE', math('MULTIPLY', across, pi/look['pass_width']))), 14.)
    clippings = math('MULTIPLY', math('MULTIPLY', seam, ramp(noise(.8, 3.), .36, .6)), strength)
    worn = ramp(noise(.22, 5.), .69, .76)
    dryness = math('ADD', math('MULTIPLY', math('SUBTRACT', dry, .5), 1.3), math('MULTIPLY', math('SUBTRACT', noise(2.6, 5.), .5), .45))
    dryness = math('ADD', math('ADD', dryness, .2), math('MULTIPLY', clippings, .42))
    dryness = math('ADD', dryness, math('MULTIPLY', worn, .12), clamp=True)
    mix = new('ShaderNodeMix', data_type='RGBA')
    links.new(dryness, mix.inputs['Factor'])
    mix.inputs[6].default_value, mix.inputs[7].default_value = linear(look['green']), linear(look['dry'])
    grain = math('MULTIPLY_ADD', math('SUBTRACT', noise(38., 4., .75), .5), 1.5, 1.)
    light = math('MULTIPLY', grain, math('MULTIPLY_ADD', math('MULTIPLY', band, strength), look['line_contrast'], 1.))
    out = new('ShaderNodeVectorMath', operation='SCALE')
    links.new(mix.outputs[2], out.inputs[0])
    links.new(light, out.inputs['Scale'])
    links.new(out.outputs[0], shader.inputs['Base Color'])


def blade_material(ground, factor, through, version):
    """The colour of the ground below, lighter because blades shade each other, and partly see-through to light."""
    mat = ground.copy()
    mat.name = 'turf'
    mat['version'] = version                                    # tells the file of plant materials when the colour map or the nodes change
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes['Principled BSDF']
    tint = nodes.new('ShaderNodeVectorMath')
    tint.operation = 'MULTIPLY'
    tint.inputs[1].default_value = factor
    links.new(shader.inputs['Base Color'].links[0].from_socket, tint.inputs[0])
    links.new(tint.outputs[0], shader.inputs['Base Color'])
    back, mix = nodes.new('ShaderNodeBsdfTranslucent'), nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value = through
    links.new(tint.outputs[0], back.inputs['Color'])
    links.new(shader.outputs[0], mix.inputs[1])
    links.new(back.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], next(n for n in nodes if n.type == 'OUTPUT_MATERIAL').inputs['Surface'])
    return mat


def differ(mesh):
    """What the colour needs of every blade of five points: its height from foot to tip as UV, and one random value."""
    k = np.empty(len(mesh.loops), 'i')
    mesh.loops.foreach_get('vertex_index', k)
    mesh.uv_layers.new(name='UV').data.foreach_set('uv', np.c_[np.array([0, 1, 0, 1, .5])[k % 5], np.array([0, 0, .6, .6, 1.])[k % 5]].astype('f').ravel())
    add_tone(mesh, zlib.crc32(mesh.name.encode()))
    return mesh


def shade(turf, ground, how):
    """Blades that are either green or dry, in the share that the ground texture mixes, and patches of colour. The average stays."""
    mix = next(n for n in turf.node_tree.nodes if n.type == 'MIX' and n.data_type == 'RGBA')
    vary(turf, socket=mix.outputs[2], dry=mix.inputs[0].links[0].from_socket, dry_colour=tuple(mix.inputs[7].default_value), **how['blades'])
    vary(ground, **how['ground'])                               # last: the blades have their own copy of these nodes


def tile(name, size, count, low, high, width, seed, mat, tuft=False):
    """Bent blades of three triangles on a square, or upright ones on a round tuft that stands beside paving."""
    rng, n = np.random.default_rng(seed), count
    foot = np.c_[rng.uniform(-.5, .5, (n, 2))*size, np.full(n, -.004)]
    height, a = rng.uniform(low, high, n), rng.random(n)*2*pi
    lean = rng.uniform(.15, .65, n) if tuft else rng.uniform(.35, 1.35, n)
    if tuft:
        r, t = size/2*np.sqrt(rng.random(n)), rng.random(n)*2*pi
        foot[:, 0], foot[:, 1] = r*np.cos(t), r*np.sin(t)
    out = np.c_[np.cos(a), np.sin(a), np.zeros(n)]
    b = a+pi/2+rng.normal(0, .5, n)
    side = np.c_[np.cos(b), np.sin(b), np.zeros(n)]*(width*rng.uniform(.7, 1.2, n))[:, None]/2
    up = np.array([0, 0, 1.])
    middle = foot+out*(height*lean*.35)[:, None]+up*(height*.6+.004)[:, None]
    tip = foot+out*(height*lean)[:, None]+up*(height+.004)[:, None]
    v = np.stack([foot-side, foot+side, middle-side*.85, middle+side*.85, tip], 1).reshape(-1, 3)
    f = (np.array([(0, 1, 3), (0, 3, 2), (2, 3, 4)])[None]+5*np.arange(n)[:, None, None]).reshape(-1, 3)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(v.tolist(), [], f.tolist())
    mesh.materials.append(mat)
    return bpy.data.objects.new(name, differ(mesh))


def low_weed(name, size, count, high, seed, mat):
    """A small, open plant of the gravel: short runners with small leaves, and a few thin blades between them. The stones show through.
    Every leaf has the five points of the blades of tile(), short and wide."""
    rng = np.random.default_rng(seed)
    runs, thin = int(rng.integers(5, 9)), count//4
    n = count-thin
    run, along = rng.integers(runs, size=n), rng.random(n)**.8
    way, far, rise = rng.random(runs)*2*pi, rng.uniform(.3, 1, runs)*size/2, rng.uniform(.25, 1, runs)*high
    t = way[run]+rng.normal(0, .5, n)*along
    foot = np.c_[far[run]*along*np.cos(t), far[run]*along*np.sin(t), .002+rise[run]*np.sqrt(along)*rng.uniform(.5, 1, n)]
    foot[:, :2] += rng.normal(0, .003, (n, 2))
    a, lift, long = rng.random(n)*2*pi, rng.uniform(-.1, .9, n), rng.uniform(.007, .015, n)
    wide = long*rng.uniform(.2, .34, n)
    r, t = size*.3*np.sqrt(rng.random(thin)), rng.random(thin)*2*pi                           # the thin blades
    foot = np.r_[foot, np.c_[r*np.cos(t), r*np.sin(t), np.zeros(thin)]]
    a, lift = np.r_[a, rng.random(thin)*2*pi], np.r_[lift, rng.uniform(.6, 1.35, thin)]
    long, wide = np.r_[long, rng.uniform(.02, .05, thin)], np.r_[wide, np.full(thin, .0012)]
    out = np.c_[np.cos(a)*np.cos(lift), np.sin(a)*np.cos(lift), np.sin(lift)]*long[:, None]
    side = np.c_[-np.sin(a), np.cos(a), rng.uniform(-.35, .35, count)]*wide[:, None]
    middle = foot+out*.6
    v = np.stack([foot-side*.4, foot+side*.4, middle-side, middle+side, foot+out], 1).reshape(-1, 3)
    f = (np.array([(0, 1, 3), (0, 3, 2), (2, 3, 4)])[None]+5*np.arange(count)[:, None, None]).reshape(-1, 3)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(v.tolist(), [], f.tolist())
    mesh.materials.append(mat)
    return bpy.data.objects.new(name, differ(mesh))


def litter(name, size, count, seed, mat):
    """Dry clippings that the mower left: blades lying flat, one over the other."""
    rng, n = np.random.default_rng(seed), count
    r, a, long = size/2*np.sqrt(rng.random(n)), rng.random(n)*2*pi, rng.uniform(.015, .05, n)
    t = rng.random(n)*2*pi
    foot = np.c_[r*np.cos(t), r*np.sin(t), rng.uniform(.002, .007, n)]
    way = np.c_[np.cos(a), np.sin(a), rng.uniform(-.06, .1, n)]*long[:, None]
    side = np.c_[-np.sin(a), np.cos(a), rng.uniform(-.3, .3, n)]*.0016
    middle = foot+way*.55+np.c_[-np.sin(a), np.cos(a), np.zeros(n)]*(rng.normal(0, .12, n)*long)[:, None]
    v = np.stack([foot-side, foot+side, middle-side, middle+side, foot+way], 1).reshape(-1, 3)
    f = (np.array([(0, 1, 3), (0, 3, 2), (2, 3, 4)])[None]+5*np.arange(n)[:, None, None]).reshape(-1, 3)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(v.tolist(), [], f.tolist())
    mesh.materials.append(mat)
    return bpy.data.objects.new(name, differ(mesh))


def clippings(places, bleached):
    """Points on the covers that dry clippings hide in part, with the first tile to pick from. places: share by name of the cover, bleached: covers
    with pale ones. They lie in patches."""
    down, rows, step = Vector((0, 0, -1)), [], .04
    for name, share in places.items():
        rng = np.random.default_rng(zlib.crc32(name.encode()))
        top = faces_of(lambda o: o.parent and o.parent.name == name and o.material_slots and o.material_slots[0].material.name != 'grass')
        corner = [o.matrix_world @ Vector(c) for o in bpy.context.scene.objects if o.type == 'MESH' and o.parent and o.parent.name == name for c in o.bound_box]
        if not corner:
            raise ValueError(f'{name} is named in the clippings of layout/placements/lawn.json, but the scene has no such cover')
        (x0, y0), (x1, y1) = np.min(corner, 0)[:2], np.max(corner, 0)[:2]
        spots = [(x, y) for x in np.arange(x0, x1, step) for y in np.arange(y0, y1, step)]
        hits = [top.ray_cast(Vector((x+rng.uniform(-.02, .02), y+rng.uniform(-.02, .02), 60)), down) for x, y in spots]
        hits = [h for h in hits if h[0] is not None and h[1].z > .7]
        at = np.array([h[0][:2] for h in hits])
        waves = [(rng.normal(size=2)*(2*pi/w/1.4), rng.random()*2*pi) for w in (.5, .5, .3, .3, .2, .2)]        # patches 0.2 to 0.5 m wide
        level = sum(np.sin(at @ k+p) for k, p in waves)+.8*rng.normal(size=len(at))
        level += 2.5*(((at-[(x0+x1)/2, (y0+y1)/2])/[(x1-x0)/2, (y1-y0)/2])**2).sum(1)                                        # the rim is blown free first
        rows += [(h[0], h[1], 24 if name in bleached else 20) for h, rank in zip(hits, level.argsort().argsort()) if rank < share*len(hits)]
    return rows


def light_tile(full):
    """The same tile for the viewport: every n-th blade, wider, with the same height, foot and lean."""
    step, wide = LIGHT
    v = np.empty(3*len(full.data.vertices), 'f')
    full.data.vertices.foreach_get('co', v)
    v = v.reshape(-1, 5, 3)[::step].copy()
    for a, b in ((0, 1), (2, 3)):
        middle = (v[:, a]+v[:, b])/2
        v[:, a], v[:, b] = middle+(v[:, a]-middle)*wide, middle+(v[:, b]-middle)*wide
    f = (np.array([(0, 1, 3), (0, 3, 2), (2, 3, 4)])[None]+5*np.arange(len(v))[:, None, None]).reshape(-1, 3)
    mesh = bpy.data.meshes.new(full.name+'_light')
    mesh.from_pydata(v.reshape(-1, 3).tolist(), [], f.tolist())
    mesh.materials.append(full.data.materials[0])
    return bpy.data.objects.new(mesh.name, differ(mesh))


def faces_of(wanted):
    """The faces of all meshes for which wanted(object) is true."""
    v, f = [], []
    for o in bpy.context.scene.objects:
        if o.type == 'MESH' and o.data.polygons and wanted(o):
            n = len(v)
            v += [o.matrix_world @ p.co for p in o.data.vertices]
            f += [[n+i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(v, f)


def obstacles(ground, soil):
    """Faces near the ground of everything that stands or lies in the lawns, and those of them that are tops of low slabs.
    Not the edge of the soil round a sunk cover: grass grows on it."""
    passes = having('lawn_passes')
    apart = {o for o in bpy.context.scene.objects if o.parent is None or family(o.parent.name) in passes}
    on_map = lambda p: -74 < p.x < 200 and -47 < p.y < 375
    above = lambda p: p.z-ground(p.x, p.y) if on_map(p) else 9.
    v, f, tops, names = [], [], [], set()
    for o in bpy.context.scene.objects:
        if o.type != 'MESH' or o in apart or not o.data.polygons or is_soil(o, soil):
            continue
        box = [o.matrix_world @ Vector(c) for c in o.bound_box]
        low = min(box, key=lambda c: c.z)
        if not on_map(low) or low.z > max(ground(c.x, c.y) for c in box if on_map(c))+NEAR_GROUND:
            continue
        points = [o.matrix_world @ p.co for p in o.data.vertices]
        height, n = [above(p) for p in points], len(v)
        faces = [[n+i for i in p.vertices] for p in o.data.polygons if min(height[i] for i in p.vertices) < COVER]
        if faces:
            v += points
            f += faces
            if CLASSES[family((o.parent or o).name)]['group'] != 'road/cover':
                up = o.matrix_world.to_3x3().inverted_safe().transposed()
                tops += [[n+i for i in p.vertices] for p in o.data.polygons
                         if (up @ p.normal).normalized().z > .9 and all(0 < height[i] < LOW_TOP for i in p.vertices)]
            names.add((o.parent or o).name)
    return BVHTree.FromPolygons(v, f), BVHTree.FromPolygons(v, tops), names


def place(data, surface, solid, slabs, near, lids, stone, trim, straw):
    """Tiles that meet an object, bent ground or a hole in it break up into tufts, and tufts on an object go, unless soil covers it there.
    Heights and slopes are those of the mesh. slabs: tops of low slabs. trim: share of the
    height beside them, and metres to the full height. lids: covers of manholes, the grass round them is dry. stone: gravel, tufts grow in it.
    straw: places and slopes of the dry clippings, and their first tile."""
    down, up = Vector((0, 0, -1)), Vector((0, 0, 1))

    def flat(hit, normal, half):
        for a, b in ((-half, -half), (half, -half), (half, half), (-half, half)):
            corner = surface.ray_cast(Vector((hit.x+a, hit.y+b, 60)), down)[0]
            if corner is not None and abs(hit.z-(normal.x*a+normal.y*b)/normal.z-corner.z) > BEND:
                return False
        return True

    def buried(p):
        soil = surface.ray_cast(Vector((p.x, p.y, 60)), down)[0]
        return soil is not None and soil.z > p.z+.002

    def free(x, y):
        foot = surface.ray_cast(Vector((x, y, 60)), down)[0]
        return foot is not None and all(buried(p) for p, _, _, _ in solid.find_nearest_range(foot, .06)) and not within(near, foot, COVER)
    def trimmed(p, share):
        gap = slabs.find_nearest(p, trim[1])[3]
        return share if gap is None else min(share, trim[0]+(1-trim[0])*max(gap-.1, 0)/(trim[1]-.1))
    turns = [Matrix.Rotation(k*pi/2, 3, 'Z') for k in range(4)]
    kept = {key: [] for key, _, _ in SIZES}
    for key, half, _ in SIZES:
        for x, y, share in data[key]:
            hit, normal, _, _ = surface.ray_cast(Vector((x, y, 60)), down)
            if hit is not None and solid.find_nearest(hit, half*1.42+.06)[0] is None and not within(near, hit, COVER) and (not half or flat(hit, normal, half)):
                kept[key].append((x, y, share))
            elif half:
                at = (np.arange(round(2*half/TUFT))+.5)*TUFT-half
                kept['tuft'] += [(x+a, y+b, share) for a in at for b in at if free(x+a, y+b)]
    rng = np.random.default_rng(4)
    green = []
    for row in kept['tuft']:
        foot = surface.ray_cast(Vector((*row[:2], 60)), down)[0]
        gap = lids.find_nearest(foot, RING[0][1])[3] if foot is not None else None
        dry = gap is not None and rng.random() < np.interp(gap, *RING[:2])
        if dry:
            kept['straw'].append((*row[:2], row[2]*RING[2]))
        else:
            green.append(row)
    kept['tuft'] = green
    at, turn, pick, size = [], [], [], []
    for key, _, first in sorted(SIZES, key=lambda s: ('big', 'tuft', 'straw', 'mid').index(s[0])):
        for x, y, share in kept[key]:
            hit, normal, _, _ = surface.ray_cast(Vector((x, y, 60)), down)
            rotation = up.rotation_difference(normal if normal.z > 0 else -normal).to_matrix() @ turns[int(rng.integers(4))]
            at.append(tuple(hit))
            turn.append(tuple(rotation.to_euler()))
            pick.append(first+int(rng.integers(4)))
            size.append((1, 1, trimmed(hit, share)))
    for key, first in (('stone', 4), ('stone_dry', 8), ('stone_leaf', 16)):      # the round tufts, larger or smaller, turned at random
        for x, y, wide, share in data[key] if key in data else ():
            hit, normal, _, _ = stone.ray_cast(Vector((x, y, 60)), down)
            if hit is None or solid.find_nearest(hit, .05)[0] is not None or within(near, hit, COVER):
                continue
            at.append(tuple(hit))
            turn.append(tuple((up.rotation_difference(normal if normal.z > 0 else -normal).to_matrix() @ Matrix.Rotation(rng.random()*2*pi, 3, 'Z')).to_euler()))
            pick.append(first+int(rng.integers(4)))
            size.append((wide, wide, share))
    for hit, normal, first in straw:
        at.append(tuple(hit))
        turn.append(tuple((up.rotation_difference(normal).to_matrix() @ Matrix.Rotation(rng.random()*2*pi, 3, 'Z')).to_euler()))
        pick.append(first+int(rng.integers(4)))
        size.append((1, 1, 1))
    return at, turn, pick, size


def carry(o, tiles, light=None):
    """Geometry nodes that put a tile on every point: the full tiles in renders, the light ones in the viewport. Without light ones the
    viewport shows the full tiles too. The loose stones of the gravel use this as well."""
    tree = bpy.data.node_groups.new('turf', 'GeometryNodeTree')
    for way in ('INPUT', 'OUTPUT'):
        tree.interface.new_socket('Geometry', in_out=way, socket_type='NodeSocketGeometry')
    nodes, links = tree.nodes, tree.links
    start, end, put, turn, view, which = (nodes.new(k) for k in ('NodeGroupInput', 'NodeGroupOutput', 'GeometryNodeInstanceOnPoints',
                                                                 'FunctionNodeEulerToRotation', 'GeometryNodeIsViewport', 'GeometryNodeSwitch'))
    which.input_type = 'GEOMETRY'
    links.new(view.outputs[0], which.inputs['Switch'])
    for collection, way in ((tiles, 'False'), (light or tiles, 'True')):
        group = nodes.new('GeometryNodeCollectionInfo')
        group.inputs['Collection'].default_value = collection
        group.inputs['Separate Children'].default_value = group.inputs['Reset Children'].default_value = True
        links.new(group.outputs[0], which.inputs[way])
    put.inputs['Pick Instance'].default_value = True

    def stored(name, kind):
        node = nodes.new('GeometryNodeInputNamedAttribute')
        node.data_type = kind
        node.inputs['Name'].default_value = name
        return node.outputs['Attribute']
    links.new(start.outputs[0], put.inputs['Points'])
    links.new(which.outputs[0], put.inputs['Instance'])
    links.new(stored('pick', 'INT'), put.inputs['Instance Index'])
    links.new(stored('turn', 'FLOAT_VECTOR'), turn.inputs[0])
    links.new(turn.outputs[0], put.inputs['Rotation'])
    links.new(stored('size', 'FLOAT_VECTOR'), put.inputs['Scale'])
    links.new(put.outputs[0], end.inputs[0])
    modifier = o.modifiers.new('turf', 'NODES')
    modifier.node_group = tree


def lawn(plan_file=PLAN, data_file=DATA, check=True):
    from components.vegetation.tall_grass.basis import ground_key
    from components.vegetation.tall_grass.model import coloured, library
    from components.vegetation.tree.model import ground
    from mcity.blender.parts import Instance
    plan, data = settings(plan_file), np.load(data_file)
    if check and str(data['ground']) != ground_key(SITE):
        raise ValueError('The ground has changed since the grass was placed on it. Run scripts/build/tall_grass.py, scripts/build/lawn.py and scripts/build/lawn_average.py')
    base, blades = bpy.data.materials['grass'], plan['blades']
    paint(base, plan['colour'], data['map'])
    average = plan['average'] or {}
    if check and average.get('of') != fingerprint(plan, data['map']):
        raise ValueError('The stored average colour belongs to another lawn texture. Run scripts/build/lawn_average.py')
    if average:
        base['average_base_colour'] = average['linear']         # read by scripts/score/material_pass.py
    mat = blade_material(base, blades['colour_factor'], blades['through'], fingerprint(plan, data['map']))
    shade(mat, base, plan['variation'])
    (low, high), width, dense = blades['height'], blades['width'], blades['per_m2']
    tiles, light = (bpy.data.collections.new(n) for n in ('turf_tiles', 'turf_light'))      # in no scene: only the modifier uses them
    for k in range(4):                                          # the nodes pick them by name, in alphabetical order
        for o in (tile(f'turf_a{k}', .5, round(dense*.25), low, high, width, k, mat),
                  tile(f'turf_b{k}', .12, round(dense/256*1.15), low, high, width, 9+k, mat, True),
                  tile(f'turf_c{k}', .15, 110, low*1.1, high*1.9, .003, 20+k, coloured('leaf_straw'), True),
                  tile(f'turf_d{k}', .25, round(dense/16), low, high, width, 30+k, mat),
                  low_weed(f'turf_e{k}', .13, 80, .025, 40+k, mat), litter(f'turf_f{k}', .1, 60, 50+k, coloured('leaf_straw')),
                  litter(f'turf_g{k}', .1, 60, 60+k, coloured('leaf_hay'))):
            thin = light_tile(o)
            for where, tile_ in ((tiles, o), (light, thin)):
                where.objects.link(tile_)
                library['turf', tile_.name] = tile_.data
    bpy.context.view_layer.update()                             # in a build, new objects do not have their world matrices yet
    solid, slabs, names = obstacles(ground, base)
    surface, near = faces_of(lambda o: is_soil(o, base)), bodies(ground, base)
    lids = faces_of(lambda o: o.parent and CLASSES[family(o.parent.name)]['group'] == 'road/cover')
    stone = faces_of(lambda o: o.parent and o.parent.get('feature') == 'gravel' and o.name.endswith('_surface'))
    clear_stands(near, surface, ground)
    at, turn, pick, size = place(data, surface, solid, slabs, near, lids, stone, (blades['edge_share'], blades['full_from']), clippings(plan.get('clippings', {}), plan.get('bleached', [])))
    mesh = bpy.data.meshes.new('turf')
    mesh.from_pydata(at, [], [])
    mesh.uv_layers.new(name='UV')                               # empty: every mesh of the scene has one
    for name, kind, key, values in (('turn', 'FLOAT_VECTOR', 'vector', turn), ('size', 'FLOAT_VECTOR', 'vector', size), ('pick', 'INT', 'value', pick)):
        mesh.attributes.new(name, kind, 'POINT').data.foreach_set(key, np.array(values, 'i' if kind == 'INT' else 'f').ravel())
    turf = Instance('turf', (0, 0, 0))
    o = turf.attach('blades', mesh, turf.path)
    o['hide_in_measurement_passes'] = True                      # the passes measure the ground below the blades
    carry(o, tiles, light)
    print('Lawn:', len(at), 'tiles of blades,', len(names), 'objects kept clear')
