"""Vegetation / tree. Trees measured in the July photos, from layout/placements/vegetation.json. Dimensions in metres.

Wood and leaves are separate parts in separate collections: hide vegetation/*/leaves for the bare trees of winter.
Trees with a file in layout/placements/limbs/ carry the limbs traced in the leafless November photos; the leaves grow on them.
"""
import json
from parts import Instance, ROOT, bpy, collection, dtm, np, pi
from components.vegetation.tree.growth import grow
from components.vegetation.tree.kinds import MATERIALS, SPECIES
from components.vegetation.tall_grass.model import MATERIALS as GRASSES, tall_grass

models = {}
LIMBS = ROOT/'layout/placements/limbs'


def ground(x, y):
    """Height of the 25 cm ground grid. Beyond its border the edge height continues."""
    u = float(np.clip((x+75)*4, 0, dtm.shape[1]-1.001))
    v = float(np.clip((y+48)*4, 0, dtm.shape[0]-1.001))
    i, j, a, b = int(u), int(v), u % 1, v % 1
    return float((1-b)*((1-a)*dtm[j, i]+a*dtm[j, i+1])+b*((1-a)*dtm[j+1, i]+a*dtm[j+1, i+1]))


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
    return mesh


def model(kind, seed, name=None, own=None):
    """Meshes of one grown tree, shared by all of its instances. own: fields of a single tree with traced limbs."""
    key = (kind, seed, name)
    if key not in models:
        s = {**SPECIES[kind], **(own or {})}
        mats = dict(wood=s['bark'], twigs=s.get('twig_bark', s['bark']), leaves=s['foliage'], new_leaves=s['foliage']+'_new',
                    needles=s['foliage'], new_needles=s['foliage']+'_new')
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
    """Fields of a tree with limbs from the November photos, in the size its kind is grown at."""
    file = LIMBS/f'{name}.json'
    if not file.exists():
        return None
    kind, seed, x, y, height, width, yaw = row
    data, s = json.loads(file.read_text()), SPECIES[kind]
    if np.hypot(data['at'][0]-x, data['at'][1]-y) > .6:
        raise ValueError(f'{file.name} belongs to a tree at {data["at"]}, not {x, y}')
    c, d, k = np.cos(yaw*pi/180), np.sin(yaw*pi/180), width/s['width']
    turn = np.array([[c, -d, 0], [d, c, 0], [0, 0, 1]])/[k, k, height/s['height']]      # MAP offsets to the unscaled model
    limbs = [dict(length=l['length']/k, line=np.array(l['line']) @ turn) for l in data['limbs']]
    return dict(data.get('fit', {}), traced=limbs)


def plant(name, path, row, collection_path):
    kind, seed, x, y, height, width, yaw = row
    s = SPECIES[kind]
    o = Instance(name, path, (x, y, ground(x, y)), yaw*pi/180)
    o.obj.scale = (width/s['width'], width/s['width'], height/s['height'])
    o.obj['species'] = o.obj['variant'] = kind
    own = traced(o.obj.name, row)
    evergreen = s['habit'] != 'broadleaf' or bool(s.get('needles')) or s.get('evergreen', False)
    for part, mesh in model(kind, seed, own and o.obj.name, own).items():
        o.attach(part, mesh, layer(collection_path, part, evergreen))


def plant_meshes():
    """All meshes shared by plants, for the library file. The strip of grass under the far trees belongs to the scene."""
    from components.vegetation.tall_grass.model import library
    return [m for parts_ in models.values() for m in parts_.values()]+list(library.values())


def foliage():
    from components.backgrounds.tree_line.model import woodland
    plan = json.loads((ROOT/'layout/placements/vegetation.json').read_text())
    for row in plan['inside']:
        plant('tree', 'vegetation/tree', row, 'vegetation/tree')
    for row in plan['shrubs']:
        plant('shrub', 'vegetation/shrub', row, 'vegetation/shrub')
    woodland(plan)
    tall_grass()
