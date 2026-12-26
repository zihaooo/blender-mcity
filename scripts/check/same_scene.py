"""Do two scenes hold the same faces in the same places with the same materials? Names, groups, ids and library files do not count.

blender -b A.blend --python scripts/check/same_scene.py -- --dump A.npz
blender -b B.blend --python scripts/check/same_scene.py -- --dump B.npz
.venv/bin/python scripts/check/same_scene.py --compare A.npz B.npz [--tolerance 0.0001]

Every rendered object counts: meshes by the centre, area and normal of each face in MAP metres, linked plants by the content of
their mesh and their place, texts and points by their content, materials by their nodes, settings and images. A part may move from one object to another; nothing may appear, vanish or shift.
"""
import argparse
import functools
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np


def digest(*parts):
    return hashlib.blake2b(b''.join(p if isinstance(p, bytes) else repr(p).encode() for p in parts), digest_size=8).hexdigest()


@functools.cache
def shape(mesh):
    """Points, faces, materials per face, UVs and value per leaf of a mesh, to the last bit."""
    parts = []
    for source, field, size, kind in ((mesh.vertices, 'co', 3, 'f'), (mesh.loops, 'vertex_index', 1, 'i'), (mesh.polygons, 'loop_start', 1, 'i'),
                                      (mesh.polygons, 'material_index', 1, 'i'), (mesh.polygons, 'use_smooth', 1, '?'),
                                      *((uv.data, 'uv', 2, 'f') for uv in mesh.uv_layers)):
        data = np.empty(len(source)*size, kind)
        source.foreach_get(field, data)
        parts += [field, data.tobytes()]
    if tone := mesh.attributes.get('tone'):
        data = np.empty(len(tone.data), 'f')
        tone.data.foreach_get('value', data)
        parts += ['tone', data.tobytes()]
    return digest(*parts)


@functools.cache
def content(v):
    """What a node or a socket refers to, by its content."""
    kind = type(v).__name__
    if kind == 'Image':
        pixels = np.empty(v.size[0]*v.size[1]*v.channels, 'f')
        v.pixels.foreach_get(pixels)
        return digest(tuple(v.size), v.colorspace_settings.name, pixels.tobytes())
    if kind == 'Material':
        return look(v)
    if kind == 'Collection':
        return digest(sorted(content(o) for o in v.all_objects))
    if kind == 'Object':
        return digest(shape(v.data) if v.type == 'MESH' else v.type, [look(k.material) for k in v.material_slots], np.round(np.array(v.matrix_world), 5).tolist())
    return nodes(v) if hasattr(v, 'nodes') else kind


def plain(v):
    if hasattr(v, 'bl_rna'):
        return content(v) if hasattr(v, 'name') else type(v).__name__
    return [round(float(x), 6) for x in v] if hasattr(v, '__len__') and not isinstance(v, str) else round(v, 6) if isinstance(v, float) else v


def nodes(tree):
    """The nodes of a tree with their settings, values and links."""
    import bpy
    out, common = [], set(bpy.types.Node.bl_rna.properties.keys())
    for n in sorted(tree.nodes, key=lambda n: n.name):
        own = [(p.identifier, plain(getattr(n, p.identifier))) for p in n.bl_rna.properties if p.identifier not in common
               and (p.type in ('ENUM', 'BOOLEAN', 'INT', 'FLOAT', 'STRING') or p.identifier in ('image', 'node_tree')) and getattr(n, p.identifier) is not None]
        ramp = [(round(e.position, 6), plain(e.color)) for e in n.color_ramp.elements] if hasattr(n, 'color_ramp') else []
        out.append((n.bl_idname, own, ramp, [(k.name, plain(k.default_value)) for k in n.inputs if getattr(k, 'default_value', None) is not None]))
    return digest(out, sorted((k.from_node.name, k.from_socket.identifier, k.to_node.name, k.to_socket.identifier) for k in tree.links))


@functools.cache
def look(m):
    """What a material looks like, without its name."""
    return 'none' if m is None else digest(plain(m.diffuse_color), nodes(m.node_tree) if m.node_tree else '')


def dump(target):
    import bpy
    sys.path[:0] = [str(Path(__file__).resolve().parents[2]/'src')]
    from mcity.blender.common import whole
    whole()
    scene = bpy.context.scene
    looks = {}
    faces, plants, others = defaultdict(list), defaultdict(list), defaultdict(int)
    cache = {}
    for o in scene.objects:
        if o.hide_render or o.type in ('EMPTY', 'CAMERA') or any(c.hide_render for c in o.users_collection):
            continue
        world = np.array(o.matrix_world)
        for s in o.material_slots:
            if (name := s.material.name if s.material else '') not in looks:
                looks[name] = look(s.material)
        mats = [looks[s.material.name if s.material else ''] for s in o.material_slots]
        if o.type != 'MESH' or not len(o.data.polygons):
            extra = o.data.body if o.type == 'FONT' else sorted((a.name, len(a.data)) for a in o.data.attributes) if o.type == 'MESH' else ''
            size = [round(o.data.size, 5)] if o.type == 'FONT' else [round(o.data.energy, 4)] if o.type == 'LIGHT' else []
            if o.type == 'MESH':
                co = np.empty(len(o.data.vertices)*3, 'f'); o.data.vertices.foreach_get('co', co)
                size = [hashlib.blake2b(np.round(co, 4).tobytes(), digest_size=8).hexdigest(), [(m.type, content(m.node_group) if m.type == 'NODES' else '') for m in o.modifiers]]
            others[repr((o.type, extra, size, mats, np.round(world, 4).tolist()))] += 1
            continue
        if o.data.library:
            own = [round(o[k], 5) for k in ('plant_light', 'plant_hue') if o.get(k)]          # a plant's own colour, where it has one
            plants[repr((shape(o.data), mats, *own))].append(world.ravel())
            continue
        if o.data.name not in cache:
            me, n = o.data, len(o.data.polygons)
            data = {k: np.empty(n*w, 'f') for k, w in (('center', 3), ('normal', 3), ('area', 1))}
            for k in data:
                me.polygons.foreach_get(k, data[k])
            slot, smooth = np.empty(n, 'i'), np.empty(n, bool)
            me.polygons.foreach_get('material_index', slot)
            me.polygons.foreach_get('use_smooth', smooth)
            cache[o.data.name] = data['center'].reshape(-1, 3).astype(float), data['normal'].reshape(-1, 3), data['area'], slot, smooth
        c, nor, area, slot, smooth = cache[o.data.name]
        scale = abs(np.linalg.det(world[:3, :3]))**(2/3)
        turn = np.linalg.inv(world[:3, :3]).T
        nor = nor @ turn.T
        nor = nor/np.maximum(np.linalg.norm(nor, axis=1), 1e-9)[:, None]
        rows = np.c_[c @ world[:3, :3].T+world[:3, 3], nor, area*scale]
        for s in np.unique(slot):
            for soft in (False, True):
                if (use := (slot == s) & (smooth == soft)).any():
                    faces[f"{mats[s] if s < len(mats) else 'none'} {'smooth' if soft else 'flat'} {len(o.modifiers)}"].append(rows[use])
    if scene.world and scene.world.node_tree:
        others['world '+nodes(scene.world.node_tree)] += 1
    names = defaultdict(list)
    for k, v in looks.items():
        names[v].append(k)
    np.savez_compressed(target, info=json.dumps(dict(others=others, names=names)),
                        **{'F '+k: np.concatenate(v).astype('f8') for k, v in faces.items()}, **{'P '+k: np.array(v) for k, v in plants.items()})
    print('DUMPED', sum(len(x) for v in faces.values() for x in v), 'faces,', sum(map(len, plants.values())), 'linked plants,', sum(others.values()), 'others')


def compare(a, b, tolerance):
    from scipy.spatial import cKDTree
    a, b = (np.load(f, allow_pickle=True) for f in (a, b))
    ia, ib = (json.loads(str(d['info'])) for d in (a, b))
    bad = 0
    total = 0
    for k in sorted({*a.files, *b.files}-{'info'}):
        name = ', '.join(ia['names'].get(k[2:].split()[0], ib['names'].get(k[2:].split()[0], [k[:60]]))[:3])
        x, y = (d[k] if k in d.files else np.zeros((0, 7 if k[0] == 'F' else 16)) for d in (a, b))
        total += len(x)
        if len(x) != len(y):
            print(f'COUNT {name}: {len(x)} and {len(y)}')
            bad += abs(len(x)-len(y))
            for t, p, q in (('only in A', x, y), ('only in B', y, x)):
                far = p[cKDTree(q[:, :3]).query(p[:, :3])[0] > tolerance] if len(q) else p
                if len(far) and k[0] == 'F':
                    print(f'   {t}: {len(far)} faces, for example near', np.round(far[:3, :3], 2).tolist())
            continue
        weight = np.r_[1, 1, 1, .01, .01, .01, .1] if k[0] == 'F' else np.ones(x.shape[1])
        far = np.maximum(cKDTree(y*weight).query(x*weight, workers=8)[0], cKDTree(x*weight).query(y*weight, workers=8)[0])
        off = far > tolerance
        if off.any():
            print(f'MOVED {name}: {off.sum()} of {len(x)}, up to {far.max():.4f}, for example near', np.round(x[off][:3, :3], 2).tolist())
            bad += int(off.sum())
    for k in {*ia['others'], *ib['others']}:
        if ia['others'].get(k, 0) != ib['others'].get(k, 0):
            bad += 1
            print('OTHER', ia['others'].get(k, 0), 'and', ib['others'].get(k, 0), k[:160])
    print(f'{total} faces and plants compared,', 'THE SAME' if not bad else f'{bad} DIFFERENCES')
    return bad


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dump')
    ap.add_argument('--compare', nargs=2)
    ap.add_argument('--tolerance', type=float, default=1e-4)
    opts = ap.parse_args(argv)
    if opts.dump:
        dump(opts.dump)
    else:
        sys.exit(bool(compare(*opts.compare, opts.tolerance)))
