"""How far the patterns of components/road/surface/look.py move the average colour of each pavement material. Writes
layout/fitted/surface_average.json: factors that bring the average back to the palette.

blender -b --python scripts/build/surface_average.py -- [--check]

Builds only the ground and looks at it from straight above, each material as plain emission, 12 cm a pixel. The build stops
when the stored factors belong to other settings. --check writes nothing: it measures again with the factors, from afar and with
the full grain of a close view. Cycles with OptiX.
"""
import argparse
import json
from pathlib import Path
import sys
import tempfile

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT), str(ROOT/'scripts/build')]
from mcity.blender import finish, parts
from mcity.blender.common import cycles
import build
from components.road.surface import look
from components.road.surface.model import build_surfaces

HIGH, WIDE = (420., 3500), (245., 2042)                # metres and pixels


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true')
    opts = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    cycles(scene)
    parts.make_collections(scene)
    build.PALETTE.update({**parts.palette, **finish.COLOURS})
    parts.materials.update({name: build.material(name) for name in build.PALETTE})
    build_surfaces()
    plan = look.settings()
    flat = {name: np.array(parts.materials[name].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value[:3]) for name in plan['materials']}
    look.dress(measured=opts.check)
    eye = bpy.data.objects.new('above', bpy.data.cameras.new('above'))
    scene.collection.objects.link(eye)
    eye.location = -45+WIDE[0]/2, -45+HIGH[0]/2, 450
    eye.data.type, eye.data.ortho_scale, eye.data.sensor_fit, eye.data.clip_end = 'ORTHO', HIGH[0], 'VERTICAL', 1000
    scene.camera = eye
    render = scene.render
    render.resolution_x, render.resolution_y, render.film_transparent = WIDE[1], HIGH[1], True
    scene.cycles.samples, scene.cycles.max_bounces, scene.cycles.use_denoising = 8, 0, False
    scene.view_settings.view_transform = 'Raw'
    settings = render.image_settings
    settings.file_format, settings.color_mode, settings.color_depth = 'OPEN_EXR', 'RGBA', '32'
    shown = {}
    for mat in parts.materials.values():                # everything black and cut out, except the one that is measured
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        base = nodes['Principled BSDF'].inputs['Base Color']
        glow, hold = nodes.new('ShaderNodeEmission'), nodes.new('ShaderNodeHoldout')
        if base.is_linked:
            links.new(base.links[0].from_socket, glow.inputs[0])
        shown[mat.name] = lambda on, a=glow, b=hold, t=links, o=nodes['Material Output']: t.new((a if on else b).outputs[0], o.inputs['Surface'])
        shown[mat.name](False)

    def average(name):
        shown[name](True)
        with tempfile.TemporaryDirectory(dir=ROOT/'work') as folder:
            render.filepath = f'{folder}/average.exr'
            bpy.ops.render.render(write_still=True)
            image = bpy.data.images.load(render.filepath)
            image.colorspace_settings.name = 'Non-Color'
            p = np.empty(4*WIDE[1]*HIGH[1], 'f')
            image.pixels.foreach_get(p)
            bpy.data.images.remove(image)
        shown[name](False)
        p = p.reshape(-1, 4)
        p = p[p[:, 3] > .99][:, :3]
        print('PAVEMENT', name, round(len(p)*(HIGH[0]/HIGH[1])**2), 'm2, average / palette', (p.mean(0)/flat[name]).round(4).tolist(),
              'lightest pixel', p.max(0).round(2).tolist(), flush=True)
        return p.mean(0)/flat[name]
    ratio = {name: average(name) for name in flat}
    if not opts.check:
        level = {name: [round(float(1/c), 5) for c in r] for name, r in ratio.items()}
        look.AVERAGE.write_text(json.dumps(dict(level=level, of=look.fingerprint(plan)), indent=1)+'\n')
        return
    for node in bpy.data.node_groups['pavement'].nodes:  # now without fading
        if node.type == 'CAMERA':
            for link in list(node.outputs['View Distance'].links):
                socket = link.to_socket
                bpy.data.node_groups['pavement'].links.remove(link)
                socket.default_value = 0.
    print('PAVEMENT with the full grain')
    ratio = {name: average(name) for name in flat}


main()
