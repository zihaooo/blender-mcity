"""Render which material, which way it faces, or how much direct sun each pixel sees.

Run in Blender on a saved scene. Changes stay in memory; the .blend is never saved.
Objects marked 'hide_in_measurement_passes' are left out, printed, and listed in settings.json.
  --kind material  one flat emission code per material (table in materials.json)
  --kind normal    direction each visible surface faces, as (n+1)/2 in MAP axes
  --kind sun       white diffuse surfaces lit by the Sun lamp alone, no bounces
Cycles with OptiX only, one sample per pixel, on the padded pinhole grid.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'src'))
from mcity.blender.common import ROOT, cycles, hide_marked, set_view

from mcity.review import stem


def base_colour(mat):
    """Linear base colour. Where a texture drives it, the average that the texture's own script measured and
    stored on the material as 'average_base_colour'. None where there is no such average (lamp lenses)."""
    shader = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if shader is None:
        return None
    if shader.inputs['Base Color'].is_linked:
        average = mat.get('average_base_colour')
        return None if average is None else [round(float(c), 5) for c in average]
    return [round(float(c), 5) for c in shader.inputs['Base Color'].default_value[:3]]


def flat(mat, colour):
    """Replace a material by plain emission. See through the clear sheets."""
    see_through = False
    shader = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if shader is not None and shader.inputs['Alpha'].default_value < .5:
        see_through = True
    tree = mat.node_tree
    tree.nodes.clear()
    output = tree.nodes.new('ShaderNodeOutputMaterial')
    node = tree.nodes.new('ShaderNodeBsdfTransparent' if see_through else 'ShaderNodeEmission')
    if not see_through:
        node.inputs['Color'].default_value = (*colour, 1)
    tree.links.new(node.outputs[0], output.inputs['Surface'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kind', choices=('material', 'normal', 'sun'), required=True)
    parser.add_argument('--sample', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--sun', type=float, nargs=2, metavar=('AZIMUTH', 'ELEVATION'),
                        help='With --kind sun: aim the Sun lamp there, in degrees, for photos of another date')
    parser.add_argument('--worker', type=int, default=0)
    parser.add_argument('--workers', type=int, default=1)
    opts = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    out = opts.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    cycles(scene)
    hidden = hide_marked(scene)
    scene.world = bpy.data.worlds.new('Black')
    scene.world.color = (0, 0, 0)
    used = sorted({slot.material.name for o in scene.objects if o.type in ('MESH', 'FONT')
                   for slot in o.material_slots if slot.material})
    assert len(used) < 1024, f'{len(used)} materials: position_lines.py can tell only 1023 apart'
    if opts.kind == 'material':
        table = [None] + [dict(name=name, base=base_colour(bpy.data.materials[name]),
                                averaged='average_base_colour' in bpy.data.materials[name]) for name in used]
        for i, name in enumerate(used, 1):
            # Four-bit channels survive 8-bit quantization exactly.
            flat(bpy.data.materials[name], [((i >> n) & 15)/15 for n in (0, 4, 8)])
        if opts.worker == 0:
            (out/'materials.json').write_text(json.dumps(table, indent=1))
    elif opts.kind == 'normal':
        for name in used:
            mat = bpy.data.materials[name]
            flat(mat, (0, 0, 0))
            nodes, links = mat.node_tree.nodes, mat.node_tree.links
            emit = next((n for n in nodes if n.type == 'EMISSION'), None)
            if emit is None:
                continue
            face, scale = nodes.new('ShaderNodeNewGeometry'), nodes.new('ShaderNodeVectorMath')
            scale.operation = 'MULTIPLY_ADD'
            scale.inputs[1].default_value = scale.inputs[2].default_value = (.5, .5, .5)
            links.new(face.outputs['True Normal'], scale.inputs[0])
            links.new(scale.outputs[0], emit.inputs['Color'])
    else:
        white = bpy.data.materials.new('sun_mask')
        white.use_nodes = True
        shader = white.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value = (.8, .8, .8, 1)
        shader.inputs['Roughness'].default_value = 1
        shader.inputs['Specular IOR Level'].default_value = 0
        for layer in scene.view_layers:
            layer.material_override = white
        # The limits for 'sunlit' in material_check.py and leaf_colour.py are set for this strength, whatever sun the scene has.
        for lamp in bpy.data.lights:
            if lamp.type == 'SUN':
                lamp.energy = 3
        if opts.sun:
            az, el = np.radians(opts.sun)
            for lamp in (o for o in scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN'):
                lamp.rotation_mode = 'QUATERNION'
                lamp.rotation_quaternion = Vector((np.sin(az)*np.cos(el), np.cos(az)*np.cos(el), np.sin(el))).to_track_quat('Z', 'Y')
    scene.view_settings.view_transform = 'Raw'
    scene.render.dither_intensity = 0
    scene.cycles.samples = 1
    scene.cycles.max_bounces = 0
    scene.cycles.pixel_filter_type = 'BOX'
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_auto_tile = False
    scene.render.use_persistent_data = True
    scene.render.use_motion_blur = False
    scene.render.use_border = False
    settings = scene.render.image_settings
    settings.file_format, settings.color_mode, settings.compression = 'PNG', 'RGB', 15

    sample = json.loads(opts.sample.read_text())
    if opts.worker == 0:
        (out/'rendered.json').write_text(json.dumps(sample))
        blend = Path(bpy.data.filepath)
        (out/'settings.json').write_text(json.dumps(dict(
            blender=bpy.app.version_string, engine='CYCLES', backend='OPTIX', samples=1, kind=opts.kind, hidden=hidden,
            sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in (blend, Path(__file__).resolve())}), indent=1))
    views = sample[opts.worker::opts.workers]
    cam = bpy.data.objects['drive']
    cam.rotation_mode = 'QUATERNION'
    # Group stills by resolution as one keyed sequence, as render.py does.
    for w, h in sorted({tuple(v['pinhole'][:2]) for v in views}):
        group = [v for v in views if tuple(v['pinhole'][:2]) == (w, h)]
        cam.animation_data_clear()
        cam.data.animation_data_clear()
        for i, view in enumerate(group, 1):
            set_view(scene, cam, view)
            cam.keyframe_insert(data_path='location', frame=i)
            cam.keyframe_insert(data_path='rotation_quaternion', frame=i)
            cam.data.keyframe_insert(data_path='lens', frame=i)
        for i, view in enumerate(group, 1):
            scene.frame_set(i)
            expected = np.array(view['pose']) @ np.diag([1, -1, -1, 1])
            assert np.allclose(cam.matrix_world, expected, rtol=0, atol=2e-5), stem(view)
        scene.frame_start, scene.frame_end = 1, len(group)

        def written(s):
            name = stem(group[s.frame_current-1])+'.png'
            Path(s.render.frame_path(frame=s.frame_current)).replace(out/name)
        scene.render.filepath = str(out/f'part{opts.worker}_####')
        bpy.app.handlers.render_write.append(written)
        try:
            if bpy.ops.render.render(animation=True) != {'FINISHED'}:
                raise RuntimeError('Render failed')
        finally:
            bpy.app.handlers.render_write.remove(written)
    print('RENDERED', opts.kind, len(views), flush=True)


if __name__ == '__main__':
    main()
