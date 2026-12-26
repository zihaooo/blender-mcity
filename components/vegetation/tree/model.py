"""Vegetation / tree. Trees measured in the July photos, from layout/placements/vegetation.json. Dimensions in metres.

Wood and leaves are separate parts in separate collections: hide vegetation/*/leaves for the bare trees of winter.
Trees with a file in layout/placements/limbs/ carry the limbs traced in the leafless November photos; the leaves grow on them.
"""
import json
import random
import zlib
from mcity.blender.parts import Instance, ROOT, bpy, collection, dtm, np, pi
from mathutils import Vector
from mcity.plan import plant_tint, vegetation
from components.vegetation.plant_colour import add_tone, vary
from components.vegetation.tree.growth import grow
from components.vegetation.tree.kinds import MATERIALS, SPECIES, VARIATION, YELLOWED
from components.vegetation.tall_grass.model import MATERIALS as GRASSES, tall_grass

models = {}
stands = {}      # the types of plant that use each entry of models
TINT, TINTED = plant_tint(), vegetation().get('tints', [])
LIMBS = ROOT/'layout/placements/limbs'


def ground(x, y):
    """Height of the 25 cm ground grid. Beyond its border the edge height continues."""
    u = float(np.clip((x+75)*4, 0, dtm.shape[1]-1.001))
    v = float(np.clip((y+48)*4, 0, dtm.shape[0]-1.001))
    i, j, a, b = int(u), int(v), u % 1, v % 1
    return float((1-b)*((1-a)*dtm[j, i]+a*dtm[j, i+1])+b*((1-a)*dtm[j+1, i]+a*dtm[j+1, i+1]))


def leafy(name):
    """Is this a material of the leaves or needles of trees and shrubs? The tall grass has leaf_ materials too."""
    return name in MATERIALS and name.startswith(('leaf_', 'needle_'))


def material(name):
    """Flat Stage 1 colour. Leaves also pass some light, which makes a sunlit crown glow from behind."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    code, through = {**MATERIALS, **GRASSES}[name]
    rgb = np.array(list(bytes.fromhex(code)))/255
    rgba = (*np.where(rgb <= .04045, rgb/12.92, ((rgb+.055)/1.055)**2.4), 1.)
    m = bpy.data.materials.new(name)
    m.diffuse_color = rgba
    if not m.node_tree:
        m.use_nodes = True
    tree = m.node_tree
    shader = tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = rgba
    shader.inputs['Roughness'].default_value = .6 if through else .9
    shader.inputs['Specular IOR Level'].default_value = .3
    if through:
        output = tree.nodes.get('Material Output')
        back, mix = tree.nodes.new('ShaderNodeBsdfTranslucent'), tree.nodes.new('ShaderNodeMixShader')
        back.inputs['Color'].default_value = (min(1, rgba[0]*1.25), min(1, rgba[1]*1.3), rgba[2]*.7, 1)
        mix.inputs['Fac'].default_value = through
        tree.links.new(shader.outputs[0], mix.inputs[1])
        tree.links.new(back.outputs[0], mix.inputs[2])
        tree.links.new(mix.outputs[0], output.inputs['Surface'])
    if leafy(name):
        strength = {}
        for start in sorted((s for s in VARIATION if name.startswith(s)), key=len):
            strength.update(VARIATION[start])
        vary(m, dry_colour=[min(1., c*f) for c, f in zip(rgba, YELLOWED)], **strength)
    return m


def build_mesh(name, verts, faces, uv, mat):
    mesh = bpy.data.meshes.new(name)
    n, k = faces.shape
    mesh.vertices.add(len(verts))
    mesh.vertices.foreach_set('co', verts.astype('f').ravel())
    mesh.loops.add(n*k)
    mesh.loops.foreach_set('vertex_index', faces.astype('i').ravel())
    mesh.polygons.add(n)
    mesh.polygons.foreach_set('loop_start', np.arange(0, n*k, k, dtype='i'))
    mesh.uv_layers.new(name='UV').data.foreach_set('uv', uv.astype('f').ravel())
    mesh.update(calc_edges=True)
    mesh.materials.append(material(mat))
    if k == 4:
        mesh.shade_smooth()
    if mesh.validate():
        raise ValueError(name)
    if leafy(mat):
        add_tone(mesh, zlib.crc32(name.encode()), 'FACE')
    return mesh


def part_materials(s):
    return dict(wood=s['bark'], twigs=s.get('twig_bark', s['bark']), leaves=s['foliage'], new_leaves=s['foliage']+'_new',
                needles=s['foliage'], new_needles=s['foliage']+'_new')


def model(kind, seed, name=None, own=None):
    """Meshes of one grown tree, shared by all of its instances. own: fields of a single tree with traced limbs."""
    key = (kind, seed, name)
    if key not in models:
        s = {**SPECIES[kind], **(own or {})}
        mats = part_materials(s)
        models[key] = {part: build_mesh(f'{name or kind}_{seed}_{part}', *data, mats[part])
                       for part, data in grow(s, seed).items()}
    return models[key]


def layer(path, part, evergreen):
    """Collection of a part: wood stays all year, leaves fall. Needles of evergreens stay as well."""
    name = 'wood' if part in ('wood', 'twigs') else 'needles' if evergreen else 'leaves'
    parent = collection(path)
    if not any(c.name.split('.')[0] == name for c in parent.children):
        parent.children.link(bpy.data.collections.new(name))
    return f'{path}/{name}'


def traced(name, row):
    """Fields of a single tree in the size its kind is grown at: limbs from the November photos, crown outline from the July photos."""
    file = LIMBS/f'{name}.json'
    if not file.exists():
        return None
    kind, seed, x, y, height, width, yaw = row
    data, s = json.loads(file.read_text()), SPECIES[kind]
    if np.hypot(data['at'][0]-x, data['at'][1]-y) > .6:
        raise ValueError(f'{file.name} belongs to a tree at {data["at"]}, not {x, y}')
    c, d, k = np.cos(yaw*pi/180), np.sin(yaw*pi/180), width/s['width']
    # MAP offsets to the unscaled model. The limbs are scaled to the July height, so that their leaves end at the July crown.
    turn = np.array([[c, -d, 0], [d, c, 0], [0, 0, 1]])/[k, k, data['height']/s['height']]
    limbs = [dict(length=l['length']/k, line=np.array(l['line']) @ turn) for l in data['limbs']]
    own = dict(data.get('fit', {}))
    if limbs:
        own['traced'] = limbs
    if 'outline' in data:                                            # July crown in metres and MAP directions, see growth.Outline
        up = height/s['height']
        own['views'] = [(a-yaw, [(z/up, l/k, r/k) for z, l, r in rows]) for a, rows in data['outline']]
        own.setdefault('cut', .03)
    return own


def tint(leaf, x, y):
    """Brightness and hue of one plant against its kind: measured in the July photos, entered by hand, or by chance within the spread of the kind."""
    near = min(((np.hypot(r[1]-x, r[2]-y), *r[3:5]) for r in [*TINT['plants'], *TINTED] if r[0] == leaf), default=(9.,))
    if near[0] < 1.:
        return near[1:]
    chance = random.Random(f'{x:.2f} {y:.2f}')
    return [chance.uniform(-a, a) for a in TINT['spread'].get(leaf, (0., 0.))]


def plant(name, row, leaning=()):
    kind, seed, x, y, height, width, yaw = row
    s = SPECIES[kind]
    o = Instance(name, (x, y, ground(x, y)), yaw*pi/180)
    o.obj.scale = (width/s['width'], width/s['width'], height/s['height'])
    if o.obj.name in leaning:                                        # the whole tree leans about its foot
        o.obj.rotation_euler = (Vector((0, 0, 1)).rotation_difference(Vector((*leaning[o.obj.name], height))).to_matrix() @ o.obj.rotation_euler.to_matrix()).to_euler()
    o.obj['species'] = o.obj['variant'] = kind
    own = traced(o.obj.name, row)
    own_colour = tint(s['foliage'], x, y)
    evergreen = s['habit'] != 'broadleaf' or bool(s.get('needles')) or s.get('evergreen', False)
    stands.setdefault((kind, seed, own and o.obj.name), set()).add(name)
    for part, mesh in model(kind, seed, own and o.obj.name, own).items():
        child = o.attach(part, mesh, layer(o.path, part, evergreen))
        if part not in ('wood', 'twigs'):
            child['plant_light'], child['plant_hue'] = map(float, own_colour)     # read by the node group plant_colour


def plant_meshes():
    """All shared meshes of trees and shrubs by library file. The strip of grass under the far trees belongs to the scene.

    A shape lies in one file only: with the trees or shrubs if one stands inside the site, else with the woodland."""
    files = dict(tree=[], shrub=[], woodland=[])
    for key, parts_ in models.items():
        files['tree' if 'tree' in stands[key] else 'shrub' if stands[key] & {'shrub', 'vine'} else 'woodland'] += parts_.values()
    return files


def vine(place):
    """A vine on the fence. It has its own mesh, grown at its place, and is not scaled or turned."""
    from components.vegetation.tree.vine import drape
    s = SPECIES[place['kind']]
    at, parts = drape(s, place, ground)
    o = Instance('vine', at)
    o.obj['species'] = o.obj['variant'] = place['kind']
    o.obj['fence'] = place['fence']
    mats, own_colour = part_materials(s), tint(s['foliage'], *at[:2])
    stands['vine', o.obj.name, None] = {'vine'}
    models['vine', o.obj.name, None] = meshes = {part: build_mesh(f'{o.obj.name}_{part}', *data, mats[part]) for part, data in parts.items()}
    for part, mesh in meshes.items():
        child = o.attach(part, mesh, layer(o.path, part, False))
        if part not in ('wood', 'twigs'):
            child['plant_light'], child['plant_hue'] = map(float, own_colour)


def foliage():
    from components.vegetation.woodland.model import woodland
    plan = vegetation()
    for row in plan['inside']:
        plant('tree', row, plan['leaning'])
    for row in plan['shrubs']:
        plant('shrub', row)
    for place in plan.get('vines', []):
        vine(place)
    woodland(plan)
    tall_grass()
