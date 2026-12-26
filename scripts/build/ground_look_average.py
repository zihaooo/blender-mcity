"""How far the patterns of mulch and dry earth (components/terrain/ground/look.py) move the light of their colour. Prints GAPS for that file.

blender -b --python scripts/build/ground_look_average.py -- [--check] [--picture FILE.png]

Run it after a change of a pattern. It looks at 8 x 8 m of each from straight above as plain emission, 4 mm a pixel. --check uses the stored
values and must find 1. --picture also saves 1.6 x 1.6 m of both, lit by the sun. Cycles with OptiX.
"""
import argparse
from pathlib import Path
import sys
import tempfile

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT), str(ROOT/'scripts/build')]
from mcity.blender import finish, parts
from mcity.blender.common import cycles
from components.terrain.ground import look

SIZE, PIXELS = 8., 2000


def main(opts):
    import build
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build.PALETTE.update({**parts.palette, **finish.COLOURS})
    parts.materials.update({name: build.material(name) for name in look.GAPS})
    look.loose_ground(None if opts.check else dict.fromkeys(look.GAPS, 1.))
    scene = bpy.context.scene
    cycles(scene)
    eye = bpy.data.objects.new('above', bpy.data.cameras.new('above'))
    scene.collection.objects.link(eye)
    eye.location = 0, 0, 10
    eye.data.type, eye.data.ortho_scale = 'ORTHO', SIZE
    scene.camera, render = eye, scene.render
    render.resolution_x = render.resolution_y = PIXELS
    scene.cycles.samples, scene.cycles.use_denoising = 16, False
    scene.view_settings.view_transform = 'Raw'
    settings = render.image_settings
    settings.file_format, settings.color_mode, settings.color_depth = 'OPEN_EXR', 'RGB', '32'
    bpy.ops.mesh.primitive_plane_add(size=SIZE*2)
    plane = bpy.context.object
    for name in look.GAPS:
        mat = parts.materials[name]
        plane.data.materials.clear()
        plane.data.materials.append(mat)
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        shader, end = nodes['Principled BSDF'], nodes['Material Output'].inputs['Surface']
        glow = nodes.new('ShaderNodeEmission')
        links.new(shader.inputs['Base Color'].links[0].from_socket, glow.inputs[0])
        links.new(glow.outputs[0], end)
        with tempfile.TemporaryDirectory(dir=ROOT/'work') as folder:
            render.filepath = f'{folder}/average.exr'
            bpy.ops.render.render(write_still=True)
            image = bpy.data.images.load(render.filepath)
            image.colorspace_settings.name = 'Non-Color'
            p = np.empty(4*PIXELS**2, 'f')
            image.pixels.foreach_get(p)
        light = p.reshape(-1, 4)[:, :3]/np.array(mat['average_base_colour'])
        print('GAPS', name, round(float(light.mean()), 4), 'light 5 50 95 %', np.percentile(light.mean(1), [5, 50, 95]).round(2), flush=True)
        links.new(shader.outputs[0], end)
    if opts.picture:
        sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
        scene.collection.objects.link(sun)
        sun.rotation_euler, sun.data.energy, sun.data.angle = (np.radians(37), 0, np.radians(-20)), 9., np.radians(.53)
        eye.data.ortho_scale, render.resolution_x, render.resolution_y, scene.cycles.samples = 3.2, 1600, 800, 64
        scene.view_settings.view_transform, settings.file_format, settings.color_depth = 'Standard', 'PNG', '8'
        plane.location.x = -SIZE
        bpy.ops.mesh.primitive_plane_add(size=SIZE*2, location=(SIZE, 0, 0))
        for thing, name in zip((plane, bpy.context.object), look.GAPS):
            thing.data.materials.clear()
            thing.data.materials.append(parts.materials[name])
        render.filepath = str(opts.picture.resolve())
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--picture', type=Path)
    main(ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []))
