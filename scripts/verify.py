"""Reopen the saved scene in Blender and check the built data without rendering."""
from collections import Counter

import bpy
import numpy as np
from mathutils.kdtree import KDTree

scene = bpy.context.scene
assert scene.render.engine == 'CYCLES' and scene.cycles.device == 'GPU'
assert scene.camera.name == 'site_overview'
assert scene.world.name == 'mcity sky P05'
assert any(image.packed_file for image in bpy.data.images if "P05" in image.name)
counts = Counter()
for obj in scene.objects:
    if obj.type != 'MESH':
        continue
    assert obj.parent.type == 'EMPTY' and len(obj.users_collection) == 1
    mesh = obj.data
    assert mesh.uv_layers.active and not mesh.validate()
    assert all(face.area > 0 for face in mesh.polygons),obj.name
    layer = obj.users_collection[0].name
    counts[layer] += 1
    if layer != 'marking':
        continue
    road = bpy.data.objects[obj.parent.name + '_surface']
    assert road.matrix_world == obj.matrix_world
    tree = KDTree(len(road.data.vertices))
    for v in road.data.vertices:
        tree.insert(v.co, v.index)
    tree.balance()
    matching = []
    for v in mesh.vertices:
        co = v.co.copy()
        co.z -= .01
        _, idx, error = tree.find(co)
        assert error < .00001, (obj, error)
        matching.append(idx)
    triangles = {tuple(p.vertices) for p in road.data.polygons}
    assert all(tuple(matching[i] for i in face.vertices) in triangles for face in mesh.polygons),obj.name
print('Verified mesh counts', counts, 'including paint-to-surface matching', flush=True)

heads = [obj for obj in scene.objects if obj.type == 'EMPTY' and obj.name.startswith('head_')]
assert {o.name for o in heads} == {f'head_{i:03}' for i in range(73)}
assert all(len(o.children) and o['fit_views']>=2 for o in heads)
lamps = [m for m in bpy.data.materials if m.node_tree and m.node_tree.nodes.get('lamp_strength')]
assert len(lamps)>=3 and all(m.node_tree.nodes['lamp_strength'].outputs[0].default_value==0 for m in lamps)
print('Heads',len(heads),Counter(o['variant'] for o in heads),'lamp emission disabled',flush=True)
print('Parents',sum(o.type=='EMPTY' for o in scene.objects),'mesh objects',sum(counts.values()),flush=True)

if scene.get('library'):
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    for obj in scene.objects:
        if obj.type in ('EMPTY','FONT','MESH'):
            source=obj.get('source') or (obj.parent or obj)['source']
            assert source.startswith('components/') and (root/source).is_file(), obj
    def linked(suffix,n):
        rows=[obj for obj in scene.objects if obj.name.split('.')[0].endswith(suffix)]
        assert len(rows)==n and len({obj.data for obj in rows})==1,(suffix,len(rows))
        return rows[0].dimensions
    w=linked('_legend_stop',12)
    np.testing.assert_allclose(w.y,.0254*24.67,atol=.0001)
    np.testing.assert_allclose(tuple(linked('_stop_red',12))[1:],(.7239,.7239),atol=.0001)
    assert sum(o.name.endswith('_perforated_post') for o in scene.objects)==64
    assert sum(o.name.endswith('_dome') and o.parent.name.startswith('sidewalk') for o in scene.objects)=={'Stage 1 v10':24,'Stage 1 v9':16,'Stage 1 v8':14,'Stage 1 v7':6}.get(scene.get('library'),5)
    assert len({o.data for o in scene.objects if o.name.startswith('lamp_') and o.name.endswith('_diffuser')})==1
    print('Verified linked STOP lettering, octagons, signposts, lamps, tactile paving and component paths',flush=True)

if scene.get('library') == 'Stage 1 v10':
    divider = bpy.data.objects['divider_001']
    assert divider.users_collection[0].name == 'channelizer'
    blades = [c for c in divider.children if c.name.split('.')[0]=='divider_001_blade']
    assert len(blades)==3 and len({b.data for b in blades})==1
    np.testing.assert_allclose(linked('_panel_yellow',3).z,.728,atol=.0001)
    print('Verified divider and three linked reflector blades',flush=True)

if scene.get('library') in ('Stage 1 v7','Stage 1 v8','Stage 1 v9','Stage 1 v10'):
    west,east = [bpy.data.objects['solar_crossing_%03d'%i] for i in (1,2)]
    for obj in (west,east):
        def count_part(label):
            return sum(c.name.split('.')[0]==obj.name+'_'+label for c in obj.children)
        assert count_part('pedestrian')==count_part('diagonal_arrow')==2
        assert count_part('module')==int(obj==east)
        assert count_part('rrfb_case')==count_part('pedestal')==1
    for key in ('shaft','pedestal','pv_cells','rrfb_case','unlit_optic','pedestrian'):
        assert bpy.data.objects[west.name+'_'+key].data == bpy.data.objects[east.name+'_'+key].data
    assert sum(obj.type=='EMPTY' and obj.name.startswith('cabinet_') for obj in scene.objects)==12
    print('Verified both crossings, shared parts and site-specific hardware',flush=True)
