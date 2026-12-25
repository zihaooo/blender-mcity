"""Roads / surface. Gravel and crushed stone: its material, and loose stones on the pavement beside it. Dimensions in metres.

Settings and zones: layout/gravel.json. Coarse stones lie over chips and dust: where there are more fines, more stones are buried and the
gaps are filled. The brightness of each zone is the one measured in the photos, with the asphalt beside the stone = 1; `reference` is the base
colour that looks as bright as that asphalt. scripts/build/gravel_average.py measures how bright each mix of stones, dust and earth is by
itself, so that the finished stone meets these values: layout/fitted/gravel_average.json. The palette holds the average over the site. How far
the loose stones reach onto the asphalt is measured: layout/fitted/edge_dust.json.
"""
import ast
import hashlib
import inspect
import json

from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

from mcity.blender import nodes
from mcity.blender.parts import ROOT, bpy, collection, materials, np, pi, source
from components.vegetation.tall_grass.lawn import carry

PLAN, AVERAGE, DUST = ROOT/'layout/gravel.json', ROOT/'layout/fitted/gravel_average.json', ROOT/'layout/fitted/edge_dust.json'
PAVED = ('asphalt', 'pad', 'lane', 'walk_concrete')
CORNER, SPAN, CELL = (-52., -42.), (250., 410.), .2      # the map of the zones
SOFT = .6                                                # half width of the border between two zones
KEYS = ('fines', 'brightness', 'soil')
MOST = 2.5                                               # the picture of the zones holds the tone up to this value
# Colours against the average: fresh stone, stained stone, dust, earth, moss
FRESH, STAINED, DUSTY, EARTH, MOSS = (1.32, 1.34, 1.42), (.98, .95, .84), (1.02, .97, .86), (.60, .50, .40), (.66, .68, .34)


def triangles(names):
    """The ground objects of these materials: object and corners (n, 3, 3) in the scene."""
    for o in sorted(bpy.context.scene.objects, key=lambda o: o.name):
        if o.type == 'MESH' and o.name.endswith('_surface') and o.data.materials and o.data.materials[0].name in names and o.parent.get('feature'):
            points = np.empty(len(o.data.vertices)*3, 'f')
            o.data.vertices.foreach_get('co', points)
            index = np.empty(len(o.data.loops), 'i')
            o.data.loops.foreach_get('vertex_index', index)
            world = np.array(o.matrix_world)
            yield o, index.reshape(-1, 3), points.reshape(-1, 3).astype(float) @ world[:3, :3].T+world[:3, 3]


def rims():
    """Where gravel meets pavement: for each gravel object its edges as a, b and the direction to the pavement; and the pavement itself."""
    points, faces, n = [], [], 0
    for _, tri, xyz in triangles(PAVED):
        points.append(xyz)
        faces.append(tri+n)
        n += len(xyz)
    paved = BVHTree.FromPolygons(np.concatenate(points).tolist(), np.concatenate(faces).tolist())
    found = []
    for o, tri, xyz in triangles(('gravel',)):
        edge, third = np.concatenate([tri[:, [i, (i+1) % 3]] for i in range(3)]), np.concatenate([tri[:, (i+2) % 3] for i in range(3)])
        _, first, count = np.unique(np.sort(edge, 1), axis=0, return_index=True, return_counts=True)
        a, b, c = (xyz[v[first[count == 1]]] for v in (edge[:, 0], edge[:, 1], third))
        out = np.c_[-(b-a)[:, 1], (b-a)[:, 0]]/np.linalg.norm((b-a)[:, :2], axis=1)[:, None]
        out *= -np.sign(((c-a)[:, :2]*out).sum(1))[:, None]
        beyond = (a+b)/2+np.c_[out*.03, np.full(len(a), .5)]
        on = [paved.ray_cast(Vector(p), Vector((0, 0, -1)), 1.)[0] is not None for p in beyond]
        found.append((o, a[on], b[on], out[on]))
    return found, paved


def distance(points, a, b):
    """From points (n, 2) to the line from a to b."""
    d = b-a
    t = np.clip(((points-a) @ d)/(d @ d), 0, 1)
    return np.linalg.norm(points-a-t[:, None]*d, axis=1)


def along(points, knots):
    """Values at points (n, 2): one value, or knots [x, y, value] along a strip, joined by straight lines."""
    if np.isscalar(knots):
        return np.full(len(points), float(knots))
    value, best = np.empty(len(points)), np.full(len(points), np.inf)
    for (*a, u), (*b, v) in zip(knots, knots[1:]):
        a, d = np.array(a), np.subtract(b, a)
        t = np.clip(((points-a) @ d)/(d @ d), 0, 1)
        far = np.linalg.norm(points-a-t[:, None]*d, axis=1)
        value, best = np.where(far < best, u+(v-u)*t, value), np.minimum(far, best)
    return value


def terms(fines, soil):
    """What the brightness of a mix is fitted with."""
    return np.stack([np.ones_like(fines), fines, soil, fines**2, soil**2, fines*soil], -1)


def zones(plan, edges):
    """Fines, brightness and soil (rows, columns, 3), one cell every CELL metres."""
    w, h = (round(v/CELL) for v in SPAN)
    field = np.empty((h, w, 3))
    field[:] = [plan['usual'][k] for k in KEYS]

    def near(line, reach):
        """Index and place of the cells in the box of a line, widened by reach."""
        low, high = np.min(line, 0)-reach-CORNER, np.max(line, 0)+reach-CORNER
        i, j = np.meshgrid(*(np.arange(max(int(low[k]/CELL), 0), min(int(high[k]/CELL)+1, n)) for k, n in ((0, w), (1, h))))
        return j.ravel(), i.ravel(), np.c_[i.ravel(), j.ravel()]*CELL+CORNER+CELL/2

    def lay(j, i, p, share, look):
        for k, key in enumerate(KEYS):
            if key in look:
                value = along(p, look[key])
                if key == 'brightness':
                    value *= along(p, look.get('correction', 1.))
                field[j, i, k] += share*(value-field[j, i, k])
    for zone in plan['zones']:
        ring = np.array(zone['outline'], float)
        j, i, p = near(ring, SOFT)
        inside, far = np.zeros(len(p), bool), np.full(len(p), np.inf)
        for a, b in zip(ring, np.roll(ring, -1, 0)):
            if a[1] != b[1]:
                inside ^= ((a[1] > p[:, 1]) != (b[1] > p[:, 1])) & (p[:, 0] < (b[0]-a[0])*(p[:, 1]-a[1])/(b[1]-a[1])+a[0])
            far = np.minimum(far, distance(p, a, b))
        lay(j, i, p, np.clip(.5+np.where(inside, far, -far)/SOFT/2, 0, 1), zone)
    strip, share = plan['beside_road'], np.zeros((h, w))
    for a, b in edges:
        j, i, p = near((a, b), strip['width'])
        share[j, i] = np.maximum(share[j, i], 1-distance(p, a, b)/strip['width'])
    j, i = np.nonzero(share)
    lay(j, i, np.c_[i, j]*CELL+CORNER+CELL/2, share[j, i], strip)
    return field


def picture(field, mix):
    """The zones as a picture: fines, tone (part of MOST), soil. The tone brings the mix to the brightness of its zone. mix: see terms()."""
    fines, brightness, soil = np.moveaxis(field, 2, 0)
    tone = np.ones_like(fines) if mix is None else brightness/(terms(fines, soil) @ mix)
    if tone.max() > MOST:
        raise ValueError(f'A zone of {PLAN.name} needs a tone of {tone.max():.2f}: the picture holds only up to {MOST}')
    h, w = fines.shape
    image = bpy.data.images.new('road_gravel_zones', w, h, alpha=False, is_data=True)
    image.pixels.foreach_set(np.stack([fines, tone/MOST, soil, np.ones_like(fines)], 2).astype('f').ravel())
    image.pack()
    return nodes.pictures.setdefault('gravel zones', image)


def paint(mat, plan, image, colour, average):
    """Two layers of stones in dust, with earth and moss between them and relief in real metres."""
    net = nodes.Net(mat)
    split = net.new('ShaderNodeSeparateColor')
    net.put(net.on_map(image, CORNER, SPAN), split.inputs[0])
    fines, tone, soil = split.outputs

    def vector(op, a, b):
        node = net.new('ShaderNodeVectorMath', operation=op)
        net.put(a, node.inputs[0])
        net.put(b, node.inputs[1])
        return node.outputs['Value' if op == 'DOT_PRODUCT' else 'Vector']
    bend = net.new('ShaderNodeTexNoise')
    net.put(net.p, bend.inputs['Vector'])
    bend.inputs['Scale'].default_value, bend.inputs['Detail'].default_value = .9/plan['stone'], 1.
    place = vector('ADD', net.p, net.scale(vector('SUBTRACT', bend.outputs['Color'], (.5,)*3), plan['stone']*.9))      # stones with corners

    def layer(size, buried):
        """Stones of one size: the places they cover, two random values for each, and their height. buried: share of them under dust."""
        cell = net.new('ShaderNodeTexVoronoi', voronoi_dimensions='2D')
        net.put(place, cell.inputs['Vector'])
        cell.inputs['Scale'].default_value = 1/size
        chance = net.new('ShaderNodeSeparateColor')
        net.put(cell.outputs['Color'], chance.inputs[0])
        r, g, b = chance.outputs
        cover = net.math('MULTIPLY', net.ramp(cell.outputs['Distance'], .58, .30), net.ramp(net.math('SUBTRACT', r, buried), -.03, .03))
        tilt = vector('DOT_PRODUCT', vector('SUBTRACT', place, cell.outputs['Position']), vector('SUBTRACT', cell.outputs['Color'], (.5,)*3))
        return cover, g, b, net.math('MULTIPLY', cover, net.math('MULTIPLY_ADD', tilt, .6, size*.16))

    def stones(pale, stain):
        light = net.math('MULTIPLY_ADD', pale, .40, .82)
        light = net.math('MULTIPLY', light, net.math('MULTIPLY_ADD', net.ramp(stain, .90, .93), -.5, 1.))              # a few dark ones
        return net.scale(net.mix(net.math('MULTIPLY', stain, .8), FRESH, STAINED), light)
    buried = net.math('MULTIPLY_ADD', net.math('SUBTRACT', net.noise(1.1, 4., .6), .5), 1., fines, clamp=True)
    coarse, pale, stain, high = layer(plan['stone'], buried)
    chips, pale_chip, stain_chip, low = layer(plan['chip'], net.math('MULTIPLY', buried, .85))
    grain = net.noise(260., 2.)
    earth = net.ramp(net.math('MULTIPLY_ADD', soil, .8, net.noise(4.5, 4., .65)), .62, .95)
    moss = net.math('MULTIPLY', earth, net.ramp(net.noise(1.7, 2.), .5, .62))
    dust = net.scale(net.mix(moss, net.mix(earth, DUSTY, EARTH), MOSS), net.math('MULTIPLY_ADD', grain, .9, .55))
    bed = net.scale(net.mix(chips, dust, stones(pale_chip, stain_chip)), net.math('MULTIPLY_ADD', buried, .28, .72))      # deep gaps between clean stones
    look = net.mix(coarse, bed, net.mix(net.math('MULTIPLY', earth, .4), stones(pale, stain), EARTH))
    clumps = net.math('MULTIPLY', net.math('MULTIPLY', net.noise(11., 2.), 2.), net.math('MULTIPLY_ADD', net.noise(.45, 3.), .3, .85))
    light = net.math('MULTIPLY', net.math('MULTIPLY', tone, MOST), clumps)
    net.put(vector('MULTIPLY', net.scale(look, light), tuple(colour)), net.shader.inputs['Base Color'])
    mat['average_base_colour'] = list(average)
    bump = net.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value, bump.inputs['Strength'].default_value = 1., .5       # real stones light each other's dark sides
    net.put(net.math('ADD', net.math('ADD', high, low), net.math('MULTIPLY', grain, .0003)), bump.inputs['Height'])
    net.put(bump.outputs[0], net.shader.inputs['Normal'])
    net.shader.inputs['Roughness'].default_value = .95
    net.shader.inputs['Specular IOR Level'].default_value = .2


def fingerprint(plan):
    """Changes with everything that changes the average colour."""
    text = json.dumps({k: v for k, v in plan.items() if k != 'loose'}, sort_keys=True)
    text += ''.join(ast.dump(ast.parse(inspect.getsource(f))) for f in (along, terms, zones, picture, paint))
    return hashlib.sha256((text+repr((MOST, SOFT, FRESH, STAINED, DUSTY, EARTH, MOSS))).encode()).hexdigest()[:16]


def shape(number):
    """A broken stone about 1 wide: the hull of a few points on a flat ball."""
    import bmesh
    rng = np.random.default_rng(number)
    p = rng.normal(size=(11, 3))
    p *= np.array([.55, .45, .32])/np.linalg.norm(p, axis=1)[:, None]*rng.uniform(.8, 1.1, 11)[:, None]
    form = bmesh.new()
    for v in p:
        form.verts.new(v)
    inner = bmesh.ops.convex_hull(form, input=form.verts)['geom_interior']
    bmesh.ops.delete(form, geom=[g for g in inner if isinstance(g, bmesh.types.BMVert)], context='VERTS')
    mesh = bpy.data.meshes.new(f'loose_stone_{number}')
    form.to_mesh(mesh)
    form.free()
    uv = mesh.uv_layers.new(name='Metres').uv
    for loop in mesh.loops:
        uv[loop.index].vector = mesh.vertices[loop.vertex_index].co.xy
    mesh.materials.append(materials['concrete'])
    return bpy.data.objects.new(mesh.name, mesh)


def scatter(plan, found, paved):
    """Loose stones on both sides of every edge, as points of one object for each piece of gravel. They carry a few shared shapes."""
    rng = np.random.default_rng(plan['seed'])
    stations = np.array([p for run in json.loads(DUST.read_text())['runs'] for p in run])
    tree = KDTree(len(stations))
    for i, (x, y, *_) in enumerate(stations):
        tree.insert((x, y, 0), i)
    tree.balance()
    forms = bpy.data.collections.new('loose_stones')            # in no scene: only the points use them
    for k in range(4):
        forms.objects.link(shape(k))
    extra = {}
    for spot in plan['spots']:                                  # each belongs to the nearest piece of gravel
        near = min(found, key=lambda f: np.linalg.norm(f[1][:, :2]-spot['centre'], axis=1).min(initial=np.inf))[0]
        extra.setdefault(near, []).append(spot['centre']+rng.normal(size=(spot['count'], 2))*spot['spread']/2)
    total, group = 0, None
    for o, a, b, out in found:
        at = extra.get(o, [])
        for p, q, away in zip(a, b, out):
            length = np.linalg.norm(q-p)
            _, i, far = tree.find((*(p+q)[:2]/2, 0))
            width, strength = stations[i, 2:] if far < 1. else (0., 0.)
            for count, reach in ((plan['per_metre']+plan['per_metre_dusty']*min(width/.4, 1)*strength, plan['reach']+width/2), (plan['rim'], -.03)):
                n = rng.poisson(count*length)
                at.append(p[:2]+(q-p)[:2]*rng.random((n, 1))+away*(np.abs(rng.normal(size=(n, 1)))*reach))
        at = np.concatenate(at) if at else np.zeros((0, 2))
        top = [paved.ray_cast(Vector((*xy, 60)), Vector((0, 0, -1)))[0] or Vector((*xy, a[np.linalg.norm(a[:, :2]-xy, axis=1).argmin(), 2])) for xy in at]
        if not top:
            continue
        low, high = plan['size']
        size = low*(high/low)**rng.beta(1.6, 2.2, len(top))
        mesh = bpy.data.meshes.new(o.parent.name+'_loose_stones')
        mesh.from_pydata([tuple(v-o.parent.location+Vector((0, 0, s*.22))) for v, s in zip(top, size)], [], [])
        mesh.uv_layers.new(name='Metres')
        turn = rng.uniform(-.35, .35, (len(top), 3))
        turn[:, 2] += rng.random(len(top))*2*pi
        for name, kind, key, values in (('turn', 'FLOAT_VECTOR', 'vector', turn),
                                        ('size', 'FLOAT_VECTOR', 'vector', np.repeat(size[:, None], 3, 1)),
                                        ('pick', 'INT', 'value', rng.integers(4, size=len(top)))):
            mesh.attributes.new(name, kind, 'POINT').data.foreach_set(key, np.asarray(values, 'i' if kind == 'INT' else 'f').ravel())
        stones = bpy.data.objects.new(mesh.name, mesh)
        collection('terrain/ground').objects.link(stones)
        stones.parent, stones['source'], stones['hide_in_measurement_passes'] = o.parent, source(), True
        if group is None:
            carry(stones, forms)
            stones.modifiers[0].show_viewport = True
            group = stones.modifiers[0].node_group
            group.name = 'loose_stones'
        else:
            stones.modifiers.new('loose stones', 'NODES').node_group = group
        total += len(top)
    print('Gravel:', total, 'loose stones beside', len(found), 'pieces')


def stone(measured=True):
    """Called by scripts/build/details.py after the surfaces are built. measured=False: every mix as it is by itself, to measure it.
    Returns the zones."""
    bpy.context.view_layer.update()                             # in a build, new objects do not have their world matrices yet
    plan = json.loads(PLAN.read_text())
    mix, colour, average = None, (1., 1., 1.), (1., 1., 1.)
    if measured:
        stored = json.loads(AVERAGE.read_text())
        if stored['of'] != fingerprint(plan):
            raise ValueError('The stored average colour belongs to another gravel. Run scripts/build/gravel_average.py')
        mix, colour, average = stored['mix'], stored['colour'], stored['average']
    found, paved = rims()
    edges = [(p, q) for _, a, b, _ in found for p, q in zip(a[:, :2], b[:, :2])]
    field = zones(plan, edges)
    paint(materials['gravel'], plan, picture(field, mix), colour, average)
    scatter(plan['loose'], found, paved)
    return field
