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
    revised = scene.get('library') in ('Stage 1 v11','Stage 1 v12','Stage 1 v13','Stage 1 v14','Stage 1 v15','Stage 1 v16')
    if revised:
        for name in ('yard_office_001', 'yard_garage_001'):
            root_obj = bpy.data.objects[name]
            assert root_obj.users_collection[0].name == 'building'
            assert any('roof' in c.name for c in root_obj.children)
    stops = 13 if revised else 12
    w=linked('_legend_stop',stops)
    np.testing.assert_allclose(w.y,.0254*24.67,atol=.0001)
    np.testing.assert_allclose(tuple(linked('_stop_red',stops))[1:],(.7239,.7239),atol=.0001)
    assert sum(o.name.endswith('_perforated_post') for o in scene.objects)==(66 if scene.get('library')=='Stage 1 v16' else 65 if revised else 64)
    assert sum(o.name.endswith('_dome') and o.parent.name.startswith('sidewalk') for o in scene.objects)=={'Stage 1 v16':25,'Stage 1 v15':25,'Stage 1 v14':25,'Stage 1 v13':24,'Stage 1 v12':24,'Stage 1 v11':24,'Stage 1 v10':24,'Stage 1 v9':16,'Stage 1 v8':14,'Stage 1 v7':6}.get(scene.get('library'),5)
    assert len({o.data for o in scene.objects if o.name.startswith('lamp_') and o.name.endswith('_diffuser')})==1
    print('Verified linked STOP lettering, octagons, signposts, lamps, tactile paving and component paths',flush=True)

if scene.get('library') in ('Stage 1 v10','Stage 1 v11','Stage 1 v12','Stage 1 v13','Stage 1 v14','Stage 1 v15','Stage 1 v16'):
    divider = bpy.data.objects['divider_001']
    assert divider.users_collection[0].name == 'channelizer'
    blades = [c for c in divider.children if c.name.split('.')[0]=='divider_001_blade']
    assert len(blades)==3 and len({b.data for b in blades})==1
    np.testing.assert_allclose(linked('_panel_yellow',3).z,.728,atol=.0001)
    print('Verified divider and three linked reflector blades',flush=True)

if scene.get('library') in ('Stage 1 v7','Stage 1 v8','Stage 1 v9','Stage 1 v10','Stage 1 v11','Stage 1 v12','Stage 1 v13','Stage 1 v14','Stage 1 v15','Stage 1 v16'):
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

if scene.get('library') in ('Stage 1 v12','Stage 1 v13','Stage 1 v14','Stage 1 v15','Stage 1 v16'):
    def parts_of(name,label):
        return [c for c in bpy.data.objects[name].children if c.name.split('.')[0]==name+'_'+label]
    assert len(parts_of('globe_001','rib'))==1
    assert [i for i in range(1,10) if parts_of(f'globe_{i:03}','banner')]==[2,3,6,8]
    assert len([o for o in scene.objects if o.name.startswith('lamp_') and o.name.endswith('_diffuser')])==39
    assert parts_of('lamp_024','radio_panel') and not parts_of('lamp_024','diffuser')
    for i in (4,5):
        p=parts_of(f'facade_{i:03}','brace')[0]
        assert p.matrix_world.translation.y < p.parent.location.y
    assert parts_of('signal_pole_011','flex')
    for i in (29,32,34,35):
        assert parts_of(f'signal_pole_{i:03}','spar')
    assert parts_of('cabinet_008','strut')
    case=parts_of('cabinet_011','case')[0]
    np.testing.assert_allclose(case.dimensions,(.662,1.076,1.819),atol=.001)
    assert all(parts_of(f'span_{i:03}','messenger') for i in range(1,16))

    for i in (46,67):
        assert 0 < bpy.data.objects[f'head_{i:03}']['bearing'] < 45
    for i in (36,40,41,42):
        assert parts_of(f'signal_pole_{i:03}','shoulder')
    for i in (9,14,15,16,17):
        assert parts_of(f'bracket_{i:03}','elbow')
    print('Verified v12 lights, town bracing, cabinets, signal supports, cable spans and paired heads',flush=True)

if scene.get('library') in ('Stage 1 v13','Stage 1 v14','Stage 1 v15','Stage 1 v16'):
    # Check actual meshes, including the connected arrow, the two blank sizes
    # and the through-openings of the cone tips.
    def closed_solid(mesh):
        edges=Counter(tuple(sorted(e)) for p in mesh.polygons for e in p.edge_keys)
        assert edges and set(edges.values())=={2},mesh.name

    linked('_two_direction_arrow',3)
    for i in range(1,4):
        name=f'both_sign_{i:03}'
        arrow=parts_of(name,'two_direction_arrow')[0]
        closed_solid(arrow.data)
        np.testing.assert_allclose(parts_of(name,'face')[0].dimensions[1:],(.0254*48,.0254*24),atol=.0001)
        assert not parts_of(name,'arrow')
    for i,width in enumerate((24,18,18,18,24,24),1):
        name=f'chevron_sign_{i:03}'
        assert parts_of(name,'chevron') and not parts_of(name,'keyline')
        np.testing.assert_allclose(parts_of(name,'face')[0].dimensions[1:],
                                   (.0254*width,.0254*(width+6)),atol=.0001)
    for i in range(1,13 if scene.get("library") in ('Stage 1 v14','Stage 1 v15','Stage 1 v16') else 12):
        name=f'cone_{i:03}'
        shell=parts_of(name,'shell')[0]
        assert bool(parts_of(name,'sleeve'))==(i not in (1,4,6))
        assert not parts_of(name,'opening')
        closed_solid(shell.data)
        closed_solid(parts_of(name,'foot')[0].data)
        # Measure each ring about its own axis, including tilted shells.
        rings = np.array([v.co[:] for v in shell.data.vertices]).reshape(-1,56,3)
        radial = rings[:,:,:2]-rings[:,:,:2].mean(axis=1,keepdims=True)
        assert np.linalg.norm(radial,axis=2).min()>.017,name
    for kind,label in [('flagger','paddle'),('shift','reverse_curve'),('merge','taper')]:
        closed_solid(parts_of('construction_'+kind+'_001',label)[0].data)
    for obj in scene.objects:
        if obj.type=='EMPTY' and obj.name.startswith('construction_'):
            assert parts_of(obj.name,'leg') and parts_of(obj.name,'sandbag')
            assert bool(parts_of(obj.name,'crossbar'))==(obj.name!='construction_stand_001')
    for obj in scene.objects:
        if obj.type=="MESH" and obj.parent.name.startswith(("both_sign_","chevron_sign_","construction_","cone_","pail_","drum_","impact_")):
            closed_solid(obj.data)
    for i in range(1,18):
        assert parts_of(f'drum_{i:03}','grip') and parts_of(f'drum_{i:03}','tyre')
    for i in range(1,19):
        assert parts_of(f'impact_barrel_{i:03}','spoke')
    for i in (1,2):
        assert parts_of(f'impact_cushion_{i:03}','fender')
    print('Verified W1-7 and W1-8, hollow cones, drums, roll-up graphics, supports and crash cushions',flush=True)
    if scene.get('library') in ('Stage 1 v15', 'Stage 1 v16'):
        for name,variant in [('parking_sign_001','temporary'), ('parking_sign_002','overnight'),
                             ('parking_main_sign_001','tow')]:
            assert bpy.data.objects[name]['variant']==variant
            face = parts_of(name,'face')[0]
            np.testing.assert_allclose(tuple(face.dimensions)[1:],(.3048,.4572),atol=.0001)
            assert bool(parts_of(name,'ring'))==(variant!='overnight')
            assert bool(parts_of(name,'truck'))==(variant=='tow')
        assert any(o.type=='FONT' and o.data.body=='Spence'
                   for o in bpy.data.objects['stop_spencer_sign_001'].children)
        for i in range(1,18):
            obj = bpy.data.objects[f'drum_{i:03}']
            assert obj['short_shell']==(i in (5,6,9,16))
        print('Verified three measured parking panels, Spence Rd and short drum shells')

    # Ignore ground contact and contacts within a single physical assembly.
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from functools import lru_cache
    @lru_cache(None)
    def tree(obj):
        return BVHTree.FromPolygons([obj.matrix_world @ v.co for v in obj.data.vertices],
                                    [p.vertices[:] for p in obj.data.polygons])

    def bounds(obj):
        points = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
        return [(min(a),max(a)) for a in zip(*points)]

    ground_types = ('terrain_','highway_','segment_','bridge_','pad_','intersection_')
    solids = {o:bounds(o) for o in scene.objects if o.type=='MESH'
              and not o.parent.name.startswith(ground_types)}
    checked = ('cone_','drum_','impact_','both_sign_','chevron_sign_','construction_','pail_')
    if scene.get('library') in ('Stage 1 v14','Stage 1 v15','Stage 1 v16'):
        checked += ('guardrail_003','guardrail_007','barrier_003')
        closed_solid(parts_of('barrier_003','concrete')[0].data)
        assert len(parts_of('cone_012','sleeve')[0].data.vertices)==2*4*56
        for i in range(1,19):
            name = f'impact_barrel_{i:03}'
            assert 'lid_yaw_deg' in bpy.data.objects[name]
            assert len(parts_of(name,'spoke')[0].data.vertices)==12*8
        for name in ('guardrail_003','guardrail_007'):
            assert parts_of(name,'end_return')
            for part in bpy.data.objects[name].children:
                closed_solid(part.data)
    if scene.get('library')=='Stage 1 v16':
        checked += ('guardrail_', 'bare_post_')
        assert parts_of('bare_post_001','perforated_post')
        for i in range(1,9):
            name = f'guardrail_{i:03}'
            assert all(parts_of(name,label) for label in ('lap','web','flange','blockout','end_return'))
            for part in bpy.data.objects[name].children:
                closed_solid(part.data)
        for i in range(1,3):
            for part in bpy.data.objects[f'bin_{i:03}'].children:
                closed_solid(part.data)
            assert parts_of(f'bin_{i:03}','hopper')
        for name,count in [('lamp',40),('signal_pole',42),('globe',9),
                           ('utility_pole',3),('crossing_signal',2),('solar_crossing',2)]:
            for i in range(1,count+1):
                parent = bpy.data.objects[f'{name}_{i:03}']
                parts = [c for c in parent.children if c.type=='MESH']
                top = parent.location.z+parent.get('finished_grade_m',0.)
                for bevel in parts_of(parent.name,'chamfer'):
                    assert max((bevel.matrix_world @ v.co).z for v in bevel.data.vertices) >= top-.001, parent.name
                assert any(min((c.matrix_world @ Vector(v)).z for v in c.bound_box)
                           <= parent.location.z+.001 for c in parts),parent.name
        assert {bpy.data.objects[f'drum_{i:03}']['mould'] for i in range(1,18)} == {
            'ribbed','flared','wide','arch'}
        print('Verified v16 guardrails, bins, pole bases, bare sign post and drum families')
    for obj,box in solids.items():
        if not obj.parent.name.startswith(checked):
            continue
        for other,neighbor in solids.items():
            if obj.parent==other.parent or any(b<c or d<a for (a,b),(c,d) in zip(box,neighbor)):
                continue
            assert not tree(obj).overlap(tree(other)),(obj.name,other.name)
    print('Checked component clearances against nearby structures',flush=True)
