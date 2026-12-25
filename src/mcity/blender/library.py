"""Keep the plant meshes of a scene in library files beside it: tree_v#.blend for trees and shrubs, grass_v#.blend for grass.

The scene keeps every plant object at its place; only the mesh data are linked. A library is never changed once written:
if the meshes differ from those of all existing libraries, the next version is written. Older scenes keep the look they had.
"""
import hashlib
import json
import re

import bpy
import numpy as np


def inside(tree):
    """The nodes of a node group with their settings, values and links."""
    common = set(bpy.types.Node.bl_rna.properties.keys())
    rows = [[n.name, n.bl_idname,
             [str(getattr(n, p.identifier)) for p in n.bl_rna.properties if p.identifier not in common and p.type in ('ENUM', 'BOOLEAN', 'INT', 'FLOAT', 'STRING')],
             [[round(x, 5) for x in s.default_value] if hasattr(s.default_value, '__len__') and not isinstance(s.default_value, str) else s.default_value
              for s in n.inputs if getattr(s, 'default_value', None) is not None]] for n in sorted(tree.nodes, key=lambda n: n.name)]
    return repr([rows, sorted((k.from_node.name, k.from_socket.identifier, k.to_node.name, k.to_socket.identifier) for k in tree.links)])


def fingerprint(meshes):
    """Hash of everything a mesh contributes to the picture: shape, UVs, value per leaf, faces per material and the material colours.

    Images are not read. A material that uses one keeps a hash of it in its custom property 'version'.
    """
    h = hashlib.sha256()
    for m in meshes:
        h.update(m.name.encode())
        for source, field, size, kind in ((m.vertices, 'co', 3, 'f'), (m.loops, 'vertex_index', 1, 'i'), (m.polygons, 'material_index', 1, 'i'),
                                          (m.polygons, 'use_smooth', 1, '?'), *((uv.data, 'uv', 2, 'f') for uv in m.uv_layers[:1])):
            data = np.empty(len(source)*size, kind)
            source.foreach_get(field, data)
            h.update(data.tobytes())
        if tone := m.attributes.get('tone'):          # one random value per leaf or blade, see components/vegetation/plant_colour.py
            data = np.empty(len(tone.data), 'f')
            tone.data.foreach_get('value', data)
            h.update(data.tobytes())
        for mat in m.materials:
            h.update(mat.name.encode()+str(mat.get('version', '')).encode())
            for node in sorted(mat.node_tree.nodes, key=lambda n: n.name):
                h.update(repr([node.bl_idname]+[tuple(round(v, 5) for v in s.default_value) if hasattr(s.default_value, '__len__') else s.default_value
                                                for s in node.inputs if hasattr(s, 'default_value')]).encode())
                if node.type == 'GROUP' and node.node_tree:
                    h.update(inside(node.node_tree).encode())
    return h.hexdigest()


def one_name_each():
    """Let the scene use the library's material where both hold the same name: checks look materials up by name."""
    linked = {m.name: m for m in bpy.data.materials if m.library}
    for m in [m for m in bpy.data.materials if not m.library and m.name in linked]:
        m.user_remap(linked[m.name])
        bpy.data.materials.remove(m)


def share(meshes, folder, name='tree'):
    """Move these meshes into a library in the folder, or find the version that already holds them, and link them."""
    meshes = sorted(set(meshes), key=lambda m: m.name)
    names, key = [m.name for m in meshes], fingerprint(meshes)
    folder.mkdir(parents=True, exist_ok=True)
    versions = {int(re.search(r'_v(\d+)$', f.stem)[1]): f for f in folder.glob(f'{name}_v*.json')}
    file = next((f.with_suffix('.blend') for _, f in sorted(versions.items(), reverse=True)
                 if json.loads(f.read_text())['fingerprint'] == key and f.with_suffix('.blend').exists()), None)
    if file:
        print(f'Plant meshes unchanged: linked to {file.name}', flush=True)
    else:
        file = folder/f'{name}_v{max(versions, default=0)+1}.blend'
        if file.exists():
            raise FileExistsError(file)
        bpy.data.libraries.write(str(file), set(meshes), fake_user=True, compress=True)
        file.chmod(0o444)
        triangles = sum(len(m.loops)-2*len(m.polygons) for m in meshes)
        file.with_suffix('.json').write_text(json.dumps(dict(fingerprint=key, meshes=len(meshes), triangles=triangles), indent=1)+'\n')
        print(f'Plant meshes written: {file.name}, {len(meshes)} meshes, {triangles} triangles, {file.stat().st_size/1e6:.0f} MB', flush=True)
    with bpy.data.libraries.load(str(file), link=True) as (held, wanted):
        if missing := set(names)-set(held.meshes):
            raise KeyError(f'{file.name} lacks {sorted(missing)[:3]}')
        wanted.meshes = list(names)
    used = {mat for m in meshes for mat in m.materials}
    linked = dict(zip(meshes, wanted.meshes))
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data in linked:
            o.data = linked[o.data]
    bpy.data.batch_remove(meshes)
    bpy.data.batch_remove([m for m in used if m.users == 0])
    one_name_each()
    return file
