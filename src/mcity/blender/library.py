"""Keep the plants of a scene in files beside it. The scene holds every plant object at its place; only the mesh data are linked.

library/vegetation/   the meshes: tree_v#, shrub_v# with the vines, woodland_v# for what stands only beyond the fence, grass_v# for the
                      tall grass and the lawn. A file is never changed once written. If the shapes differ, the next version is written.
library/material/     the materials of all plants, each of them once. The mesh files link to plant_material.blend, the current version, so a
                      new colour does not write any mesh again. Every version is also kept as plant_material_v#.blend.
library/versions.json which versions a scene was built with. own_materials() gives an older scene its own materials after opening.

Scenes up to v27 use the files directly in library/, which hold meshes and materials together. The numbers go on from there.
"""
import filecmp
import hashlib
import json
import os
from pathlib import Path
import re
import shutil

import bpy
import numpy as np

FIRST = 28                         # first scene with the materials in a file of their own
MATERIALS = 'plant_material'       # name of that file


def inside(tree):
    """The nodes of a node group with their settings, values and links."""
    common = set(bpy.types.Node.bl_rna.properties.keys())
    rows = [[n.name, n.bl_idname,
             [str(getattr(n, p.identifier)) for p in n.bl_rna.properties if p.identifier not in common and p.type in ('ENUM', 'BOOLEAN', 'INT', 'FLOAT', 'STRING')],
             [[round(x, 5) for x in s.default_value] if hasattr(s.default_value, '__len__') and not isinstance(s.default_value, str) else s.default_value
              for s in n.inputs if getattr(s, 'default_value', None) is not None]] for n in sorted(tree.nodes, key=lambda n: n.name)]
    return repr([rows, sorted((k.from_node.name, k.from_socket.identifier, k.to_node.name, k.to_socket.identifier) for k in tree.links)])


def look(mat):
    """Hash of what a material looks like: its nodes with their values and links.

    Pictures are not read. A material that uses one keeps a hash of it in its custom property 'version'.
    """
    trees = [mat.node_tree]+[n.node_tree for n in sorted(mat.node_tree.nodes, key=lambda n: n.name) if n.type == 'GROUP' and n.node_tree]
    if 'version' not in mat and any(n.type == 'TEX_IMAGE' for t in trees for n in t.nodes):
        raise ValueError(f"{mat.name} uses a picture, but has no property 'version'")
    return hashlib.sha256(repr([str(mat.get('version', '')), [round(c, 5) for c in mat.diffuse_color], [inside(t) for t in trees]]).encode()).hexdigest()


def fingerprint(meshes):
    """Hash of the shapes: points, faces, UVs, value per leaf, and the names of the materials with their faces."""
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
        h.update(repr([mat.name for mat in m.materials]).encode())
    return h.hexdigest()


def versions(folder, name):
    """The versions of a library in a folder, by number."""
    return {int(re.search(r'_v(\d+)$', f.stem)[1]): f.with_suffix('.blend') for f in folder.glob(f'{name}_v*.json')}


def replace(file, text=None, source=None):
    """Put a text or a copy in the place of a file in one step, so that nobody reads half of it."""
    new = file.with_name(file.name+'.new')
    new.unlink(missing_ok=True)
    if source:
        shutil.copy2(source, new)
    else:
        new.write_text(text)
    os.replace(new, file)


def link(file, kind, names):
    """Data of a library file by name, linked."""
    with bpy.data.libraries.load(str(file), link=True) as (held, wanted):
        if missing := set(names)-set(getattr(held, kind)):
            raise KeyError(f'{file.name} lacks {sorted(missing)[:3]}')
        setattr(wanted, kind, list(names))
    return getattr(wanted, kind)


def keep_materials(mats, folder):
    """Put these materials into the shared file, unless its current version has them all with the same look, and link them.

    No material is ever taken out, because older mesh files may still need it. Returns the number of the version."""
    folder.mkdir(parents=True, exist_ok=True)
    looks, known, current = {m.name: look(m) for m in mats}, versions(folder, MATERIALS), folder/f'{MATERIALS}.blend'
    number = max(known, default=0)
    held = json.loads(known[number].with_suffix('.json').read_text())['materials'] if known else {}
    if known and not (current.exists() and filecmp.cmp(current, known[number], shallow=False)):
        raise ValueError(f'{current} is not the same file as its newest copy {known[number].name}. Copy that one over it, unless somebody changed the materials by hand')
    changed = sorted(n for n in looks if held.get(n) != looks[n])
    if changed:
        others, before = sorted(set(held)-set(looks)), {*bpy.data.node_groups, *bpy.data.images}
        carried = []
        if others:
            with bpy.data.libraries.load(str(known[number]), link=False) as (_, wanted):
                wanted.materials = list(others)
            carried = list(wanted.materials)
        if wrong := [m.name for m, n in zip(carried, others) if m.name != n]:
            raise ValueError(f'The scene has other materials with the names of older plant materials: {wrong[:3]}')
        number += 1
        for m in [*mats, *carried]:
            m['library_version'] = number
        file = folder/f'{MATERIALS}_v{number}.blend'
        if file.exists():
            raise FileExistsError(file)
        bpy.data.libraries.write(str(file), {*mats, *carried}, fake_user=True, compress=True)
        file.chmod(0o444)
        file.with_suffix('.json').write_text(json.dumps(dict(materials=dict(sorted({**held, **looks}.items()))), indent=1)+'\n')
        bpy.data.batch_remove([*carried, *({*bpy.data.node_groups, *bpy.data.images}-before)])
        print(f'Plant materials written: {file.name}, {len(held | looks)} materials, new or changed: {len(changed)} {changed[:8]}', flush=True)
        replace(current, source=file)
    else:
        print(f'Plant materials unchanged: version {number}', flush=True)
    for old, new in zip(mats, link(current, 'materials', [m.name for m in mats])):
        old.user_remap(new)
    bpy.data.batch_remove(mats)
    return number


def keep_meshes(meshes, folder, name):
    """The library file that holds exactly these meshes: the version that has them already, or a new one."""
    key, known = fingerprint(meshes), versions(folder, name)
    for _, file in sorted(known.items(), reverse=True):
        if file.exists() and json.loads(file.with_suffix('.json').read_text())['fingerprint'] == key:
            print(f'Plant meshes unchanged: linked to {file.name}', flush=True)
            return file
    file = folder/f'{name}_v{max([*known, *versions(folder.parent, name)], default=0)+1}.blend'
    if file.exists():
        raise FileExistsError(file)
    bpy.data.libraries.write(str(file), set(meshes), path_remap='RELATIVE_ALL', fake_user=True, compress=True)
    file.chmod(0o444)
    triangles = sum(len(m.loops)-2*len(m.polygons) for m in meshes)
    file.with_suffix('.json').write_text(json.dumps(dict(fingerprint=key, meshes=len(meshes), triangles=triangles), indent=1)+'\n')
    print(f'Plant meshes written: {file.name}, {len(meshes)} meshes, {triangles} triangles, {file.stat().st_size/1e6:.0f} MB', flush=True)
    return file


def share(groups, library, scene):
    """Move groups of meshes, {name of the file: meshes}, into the library, link them, and note the versions for this scene."""
    groups = {name: sorted(set(meshes), key=lambda m: m.name) for name, meshes in groups.items() if meshes}
    if len({m for meshes in groups.values() for m in meshes}) < sum(map(len, groups.values())):
        raise ValueError('A mesh belongs to two libraries')
    folder = library/'vegetation'
    folder.mkdir(parents=True, exist_ok=True)
    mats = sorted({mat for meshes in groups.values() for m in meshes for mat in m.materials}, key=lambda m: m.name)
    used = {MATERIALS: keep_materials(mats, library/'material')}           # first: the mesh files link to it
    linked = {}
    for name, meshes in groups.items():
        file = keep_meshes(meshes, folder, name)
        used[name] = int(file.stem.rsplit('_v', 1)[1])
        linked.update(zip(meshes, link(file, 'meshes', [m.name for m in meshes])))
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data in linked:
            o.data = linked[o.data]
    bpy.data.batch_remove(list(linked))
    record = library/'versions.json'
    scenes = json.loads(record.read_text())['scenes'] if record.exists() else {}
    rows = ',\n'.join(f'  {json.dumps(k)}: {json.dumps(v)}' for k, v in {**scenes, scene: used}.items())
    replace(record, text=f'{{\n "first_scene": {FIRST},\n "scenes": {{\n{rows}\n }}\n}}\n')


def own_materials():
    """Give the open scene the plant materials it was built with, in memory: its mesh files always link to the current ones."""
    lib = next((l for l in bpy.data.libraries if Path(l.filepath).name == f'{MATERIALS}.blend'), None)
    if lib is None:                                                        # up to v27, or a scene without plants
        return
    file, scene = Path(bpy.path.abspath(lib.filepath)), bpy.context.scene.get('library')
    row = json.loads((file.parent.parent/'versions.json').read_text())['scenes'].get(scene)
    if row is None:
        raise KeyError(f'library/versions.json has no row for the scene {scene!r}, so its plant materials are not known')
    number = row[MATERIALS]
    if {m.get('library_version') for m in bpy.data.materials if m.library == lib} != {number}:
        own = file.with_name(f'{MATERIALS}_v{number}.blend')
        if not own.exists():
            raise FileNotFoundError(f'{own} is missing: the scene {scene!r} was built with it')
        lib.filepath = str(own)
        lib.reload()
        print(f'Plant materials of this scene: version {number}', flush=True)
