"""The point of the scene that every pixel of a view shows, for scripts/measure/edge_find.py.

python3 workflow/jobs.py run --kind render --ram 22 --name positions -- blender -b SCENE.blend --python scripts/measure/view_positions.py -- VIEWS.json OUT

Writes OUT/<stem>.npy: height, width, 3 in metres, float32, on the padded pinhole grid, 0 where the ray meets nothing. One sample in the middle of each
pixel. Lawn blades and the wire mesh of fences are left out, as in the scoring passes."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'src'))
from mcity.blender.common import camera, cycles, set_view
from mcity.review import stem


def position_material():
    """Shows the place of a point as its colour."""
    material = bpy.data.materials.new('see_position')
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()
    place, shine, out = (tree.nodes.new(f'ShaderNode{n}') for n in ('NewGeometry', 'Emission', 'OutputMaterial'))
    tree.links.new(place.outputs['Position'], shine.inputs['Color'])
    tree.links.new(shine.outputs[0], out.inputs['Surface'])
    return material


def settings(scene):
    cycles(scene)
    c, r = scene.cycles, scene.render
    c.samples, c.use_adaptive_sampling, c.use_denoising, c.filter_width, c.max_bounces = 1, False, False, .01, 0
    r.use_persistent_data, r.use_border, r.film_transparent, r.use_compositing, r.use_sequencer = True, False, True, False, False
    f = r.image_settings
    f.file_format, f.color_depth, f.color_mode, f.exr_codec = 'OPEN_EXR', '32', 'RGBA', 'ZIP'
    for layer in scene.view_layers:
        layer.material_override = position_material()
    for o in bpy.data.objects:
        if o.get('hide_in_measurement_passes') or o.parent and o.parent.get('hide_in_measurement_passes'):
            o.hide_render = True


def keep(picture, file):
    """The picture as an array with the first row on top."""
    image = bpy.data.images.load(str(picture))
    image.colorspace_settings.name = 'Non-Color'
    w, h = image.size
    a = np.empty(w*h*4, 'f')
    image.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[::-1]
    np.save(file, np.where(a[..., 3:] < .5, 0, a[..., :3]).astype('f'))
    bpy.data.images.remove(image)
    picture.unlink()


views_file, out = map(Path, sys.argv[sys.argv.index('--')+1:])
out = out.resolve()
out.mkdir(parents=True, exist_ok=True)
scene, views = bpy.context.scene, json.loads(views_file.read_text())
settings(scene)
eye = camera('position_view')
eye.rotation_mode = 'QUATERNION'
for size in sorted({tuple(v['pinhole'][:2]) for v in views}):       # one animation for each picture size: no new preparation for every view
    group = [v for v in views if tuple(v['pinhole'][:2]) == size]
    eye.animation_data_clear()
    eye.data.animation_data_clear()
    for i, v in enumerate(group, 1):
        set_view(scene, eye, v)
        for data, path in ((eye, 'location'), (eye, 'rotation_quaternion'), (eye.data, 'lens')):
            data.keyframe_insert(data_path=path, frame=i)
    scene.frame_start, scene.frame_end = 1, len(group)
    scene.render.filepath = str(out/f'part_{views_file.stem}_{size[0]}_####')
    assert bpy.ops.render.render(animation=True) == {'FINISHED'}
    for i, v in enumerate(group, 1):
        keep(Path(scene.render.filepath.replace('####', f'{i:04d}')+'.exr'), out/(stem(v)+'.npy'))
print('positions of', len(views), 'views')
