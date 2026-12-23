"""Render the lit scene from a camera sample, for leaf_colour.py. Cycles with OptiX, few samples, no denoising.

blender -b SCENE -P leaf_pass.py -- --sample VIEWS.json --output FOLDER

The scene keeps its own sky and Sun. Stills use the Standard view transform on the padded pinhole grid.
Changes stay in memory; the .blend is never saved.
"""
import argparse
import json
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_common import ROOT, camera, cycles, set_view

sys.path.insert(0, str(ROOT/'src'))
from mcity.review import stem


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sample', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--samples', type=int, default=16)
    parser.add_argument('--limit', type=int, help='Test: only this many views')
    opts = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    opts.output.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    cycles(scene)
    scene.cycles.samples = opts.samples
    scene.cycles.use_adaptive_sampling = scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 6
    scene.render.use_persistent_data = True
    scene.render.use_border = False
    look = scene.view_settings
    look.view_transform, look.look, look.gamma = 'Standard', 'None', 1
    settings = scene.render.image_settings
    settings.file_format, settings.color_mode, settings.color_depth, settings.compression = 'PNG', 'RGB', '8', 15
    print('world', scene.world.name, 'exposure', look.exposure, 'device', scene.cycles.device, [d.name for d in bpy.context.preferences.addons['cycles'].preferences.devices if d.use])
    eye = camera('leaf_view')
    views = json.loads(opts.sample.read_text())[:opts.limit]
    for view in views:
        path = opts.output/(stem(view)+'.png')
        if not path.exists():
            set_view(scene, eye, view)
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
    (opts.output/'rendered.json').write_text(json.dumps(views))


main()
