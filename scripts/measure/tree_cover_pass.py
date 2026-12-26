"""What tree_cover.py needs from a scene. Three runs of Blender:

blender -b SCENE --python scripts/measure/tree_cover_pass.py -- --points work/tree_cover/leaves.npz
    points spread evenly over the leaves of every shape of plant, in metres of the model, and the leaf area
blender -b SCENE --python scripts/measure/tree_cover_pass.py -- --merge work/tree_cover/bare.npz
    all that stands without trees, shrubs and woodland, as two meshes: what closes the view, and far buildings with the water tower
blender -b --factory-startup --python scripts/measure/tree_cover_pass.py -- --render work/tree_cover/bare.npz --output work/tree_cover/bare
    these two meshes from every July survey view, at half size: red closes, green is a far building, black is open
"""
import argparse
import json
from pathlib import Path
import re
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'src'))
from mcity import FITTED, WORK
from mcity.review import stem

FAR = ('far_building', 'water_tower')
LEAVES = r'_(leaves|new_leaves|needles|new_needles)$'


def points(path, count):
    shapes, shown = {}, {}
    for obj in bpy.data.objects:
        if obj.type == 'MESH' and obj.parent and obj.parent.name.startswith(('tree_', 'shrub_')) and re.search(LEAVES, obj.data.name):
            shapes.setdefault(re.sub(LEAVES, '', obj.data.name), {})[obj.data.name] = obj.data
    rng, area = np.random.default_rng(3), {}
    for key, meshes in sorted(shapes.items()):
        centre, size = [], []
        for _, mesh in sorted(meshes.items()):
            c, a = np.empty(3*len(mesh.polygons), 'f'), np.empty(len(mesh.polygons), 'f')
            mesh.polygons.foreach_get('center', c)
            mesh.polygons.foreach_get('area', a)
            centre.append(c.reshape(-1, 3))
            size.append(a.astype(float))
        centre, size = np.concatenate(centre), np.concatenate(size)
        shown[key], area[key] = centre[rng.choice(len(centre), count, p=size/size.sum())], size.sum()
    np.savez_compressed(path, **shown)
    path.with_suffix('.json').write_text(json.dumps(area))
    print('POINTS', len(shown), 'shapes')


def merge(path):
    from mcity.blender.common import hide_marked
    hide_marked(bpy.context.scene)
    plants = {o.name for c in bpy.data.collections if c.name.split('.')[0] in ('tree', 'shrub', 'woodland') for o in c.all_objects}
    grid = np.load(WORK/'foundations.npy')
    parts, count, known = {0: ([], []), 1: ([], [])}, {0: 0, 1: 0}, {}
    for i in bpy.context.evaluated_depsgraph_get().object_instances:
        obj = i.object.original
        if i.object.type != 'MESH' or obj.hide_render or obj.name in plants:
            continue
        top = obj
        while top.parent:
            top = top.parent
        kind, mesh = int(top.name.startswith(FAR)), i.object.data
        key = (mesh.original or mesh).as_pointer()
        if key not in known:
            v = np.empty(3*len(mesh.vertices), 'f4')
            mesh.vertices.foreach_get('co', v)
            mesh.calc_loop_triangles()
            f = np.empty(3*len(mesh.loop_triangles), 'i4')
            mesh.loop_triangles.foreach_get('vertices', f)
            known[key] = v.reshape(-1, 3), f.reshape(-1, 3)
        v, f = known[key]
        m = np.array(i.matrix_world, 'f4')
        v = v @ m[:3, :3].T+m[:3, 3]
        a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]             # blades of grass and pebbles close no sky: small triangles near the ground go
        high = np.maximum(np.maximum(a[:, 2], b[:, 2]), c[:, 2])
        at = [np.clip(((a[:, k]+o)*4).astype(int), 0, n-1) for k, o, n in ((1, 48, grid.shape[0]), (0, 75, grid.shape[1]))]
        f = f[(np.linalg.norm(np.cross(b-a, c-a), axis=1) > .008) | (high-grid[at[0], at[1]] > 1.)]
        if not len(f):
            continue
        used, f = np.unique(f, return_inverse=True)
        parts[kind][0].append(v[used])
        parts[kind][1].append(f.reshape(-1, 3).astype('i4')+count[kind])
        count[kind] += len(used)
    np.savez(path, **{f'{w}{k}': np.concatenate(p[j]) for k, p in parts.items() for j, w in enumerate('vf')})
    print('MERGED', {k: sum(map(len, p[1])) for k, p in parts.items()}, 'triangles')


def render(path, folder):
    from mcity.blender.common import camera, cycles, set_view
    scene, data = bpy.context.scene, np.load(path)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    scene.collection.children.link(bpy.data.collections.new('_eval'))
    scene.world = bpy.data.worlds.new('black')
    scene.world.color = (0, 0, 0)
    for k, colour in enumerate(((1, 0, 0, 1), (0, 1, 0, 1))):
        v, f = data[f'v{k}'], data[f'f{k}']
        mesh = bpy.data.meshes.new(f'part{k}')
        mesh.from_pydata(v, [], f)
        paint = bpy.data.materials.new(f'part{k}')
        paint.use_nodes = True
        tree = paint.node_tree
        tree.nodes.clear()
        light = tree.nodes.new('ShaderNodeEmission')
        light.inputs[0].default_value = colour
        tree.links.new(light.outputs[0], tree.nodes.new('ShaderNodeOutputMaterial').inputs[0])
        mesh.materials.append(paint)
        scene.collection.objects.link(bpy.data.objects.new(f'part{k}', mesh))
    bpy.ops.preferences.addon_enable(module='cycles')
    cycles(scene)
    scene.view_settings.view_transform = 'Raw'
    c, r = scene.cycles, scene.render
    c.samples, c.max_bounces, c.pixel_filter_type, c.filter_width = 1, 0, 'BOX', .01
    c.use_adaptive_sampling = c.use_denoising = c.use_auto_tile = False
    r.use_persistent_data, r.use_motion_blur, r.use_border = True, False, False
    r.image_settings.file_format, r.image_settings.color_mode = 'PNG', 'RGB'
    folder.mkdir(parents=True, exist_ok=True)
    grids = {v['cam']: v['pinhole'] for v in json.loads((FITTED/'s_iter.json').read_text())}
    views = [dict(v, pinhole=grids[v['cam']]) for v in json.loads((FITTED/'survey_views.json').read_text()) if (v['g']+2) % 10]
    views = [v for v in views if not (folder/f'{stem(v)}.png').exists()]
    eye = camera('tree_cover')
    eye.rotation_mode = 'QUATERNION'
    for size in sorted({tuple(v['pinhole'][:2]) for v in views}):
        group = [v for v in views if tuple(v['pinhole'][:2]) == size]
        eye.animation_data_clear()
        eye.data.animation_data_clear()
        for i, view in enumerate(group, 1):
            set_view(scene, eye, view)
            for owner, field in ((eye, 'location'), (eye, 'rotation_quaternion'), (eye.data, 'lens')):
                owner.keyframe_insert(data_path=field, frame=i)
        r.resolution_percentage, scene.frame_start, scene.frame_end = 50, 1, len(group)
        r.filepath = str(folder/'frame_####')

        def written(s, *_):
            Path(s.render.frame_path(frame=s.frame_current)).replace(folder/f'{stem(group[s.frame_current-1])}.png')
        bpy.app.handlers.render_write.append(written)
        bpy.ops.render.render(animation=True)
        bpy.app.handlers.render_write.remove(written)
    print('RENDERED', len(views), 'views')


parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('--points', type=Path)
parser.add_argument('--count', type=int, default=8000, help='points per shape')
parser.add_argument('--merge', type=Path)
parser.add_argument('--render', type=Path)
parser.add_argument('--output', type=Path)
opts = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
for path in (opts.points, opts.merge):
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
if opts.points:
    points(opts.points, opts.count)
if opts.merge:
    merge(opts.merge)
if opts.render:
    render(opts.render, opts.output)
