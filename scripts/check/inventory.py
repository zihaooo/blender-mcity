"""Reopen a saved scene and enumerate every object and physical assembly."""
import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

root = Path(__file__).resolve().parents[2]


def collections(node, path=''):
    for c in node.children:
        full = path + c.name.split('.')[0]
        yield c, full
        yield from collections(c, full+'/')


def geometry(obj):
    if obj.type in ('MESH','FONT'):
        return np.array([tuple(obj.matrix_world @ Vector(p)) for p in obj.bound_box])
    return np.array([tuple(obj.matrix_world.translation)])


def row(obj, paths, children):
    parent = obj.parent or obj
    data = obj.data
    meshes = children.get(obj) or [obj]
    bounds = np.concatenate([geometry(o) for o in meshes])
    mn, mx = bounds.min(axis=0), bounds.max(axis=0)
    xyz = obj.matrix_world.translation
    kind = parent.name.rsplit('_',1)[0]
    return dict(object=obj.name, type=obj.type, assembly=parent.name, kind=kind,
                variant=parent.get('variant',parent.get('feature',parent.get('style',''))),
                collection=paths[obj.users_collection[0]],
                **{k:round(v,5) for k,v in zip(('x','y','z','min_x','min_y','min_z','max_x','max_y','max_z'),[*xyz,*mn,*mx])},
                yaw_deg=round(np.degrees(obj.matrix_world.to_euler().z),4),
                parts=len(children.get(obj,[])),data=data.name if data else '',
                data_users=data.users if data else '', faces=sum(len(o.data.polygons) for o in meshes if o.type=='MESH'),
                material='|'.join(slot.name for slot in obj.material_slots),
                legend=data.body if obj.type=='FONT' else '',
                source=obj.get('source',parent.get('source','scripts/build/build.py' if not obj.parent and obj.type!='EMPTY' else '')))


def inventory(out):
    scene = bpy.context.scene
    out.mkdir(parents=True,exist_ok=True)
    paths = dict(collections(scene.collection))
    children = defaultdict(list)
    for o in scene.objects:
        assert len(o.users_collection)==1
        if o.parent:
            children[o.parent].append(o)
    rows = sorted([row(o,paths,children) for o in scene.objects],key=lambda r:(r['assembly'],r['object']))
    assert len(rows)==len({r['object'] for r in rows})==len(bpy.data.objects)
    parents = [r for r in rows if r['type']=='EMPTY']
    for fname,records in [('objects',rows),('instances',parents)]:
        with (out/(fname+'.csv')).open('w',newline='') as stream:
            writer = csv.DictWriter(stream,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(records)
    families = Counter((r['collection'],r['kind'],r['variant'],r['source']) for r in parents)
    meshes = [r for r in rows if r['type']=='MESH']
    counts = Counter(r['type'] for r in rows)
    title = f"{len(rows):,} objects in {Path(bpy.data.filepath).name}"
    print(title,counts,len(families),flush=True)
    with (out/'inventory.md').open('w') as file:
        print('#',title,'\n',file=file)
        print(f"[Object inventory](objects.csv) · [Physical instances](instances.csv)\n",file=file)
        print(f"{counts['EMPTY']} physical assemblies, {counts['MESH']:,} mesh objects, "
              f"{counts['FONT']} text objects, {counts['CAMERA']} cameras and {counts['LIGHT']} light.",file=file)
        print(f"{len(meshes):,} mesh objects use {len(set(r['data'] for r in meshes)):,} mesh data blocks. "
              "Coordinates and conservative world bounds are in MAP metres. Each empty groups the parts of a physical instance. "
              "The two cameras and Sun are listed only in the object inventory.\n",file=file)
        print('| Collection | Type | Variant | Count | Assembly builder |\n|---|---|---|---:|---|',file=file)
        for (path,kind,variant,source),n in sorted(families.items()):
            link = f'[{source.removeprefix("components/")}]({Path("../"*len(out.relative_to(root).parts)) / source})' if source else 'v5'
            print(f'| {path} | {kind} | {variant} | {n} | {link} |',file=file)
    if scene.get('library'):
        for r in rows:
            assert r['source'] and (root/r['source']).is_file(),r


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,required=True)
    inventory(root/parser.parse_args(sys.argv[sys.argv.index('--')+1:]).output)
