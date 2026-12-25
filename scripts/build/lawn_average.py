"""Average base colour of the lawn texture over the lawn, linear. Writes layout/fitted/lawn_average.json.

blender -b --python scripts/build/lawn_average.py

The colour check compares this value with the photos, because a texture has no single base colour. The build stops
when the stored value belongs to another texture. Run it after scripts/build/lawn.py or a change of the lawn colours.
The lawn is seen from straight above as plain emission, 12 cm a pixel. Cycles with OptiX.
"""
import argparse
import json
from pathlib import Path
import sys
import tempfile

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'src'))
from mcity.blender.common import ROOT, cycles
from mcity.plan import LAWN_AVERAGE
from components.vegetation.tall_grass.lawn import DATA, PLAN, fingerprint, paint

HIGH = 420., 3500      # metres and pixels from south to north
WIDE = 245., 2042


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--plan', type=Path, default=PLAN)
    ap.add_argument('--output', type=Path, default=LAWN_AVERAGE)
    ap.add_argument('--data', type=Path, default=DATA)
    ap.add_argument('--site', type=Path, default=ROOT/'work/site.npz')
    opts = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    plan, colours = json.loads(opts.plan.read_text()), np.load(opts.data)['map']
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    cycles(scene)
    site = np.load(opts.site, allow_pickle=True)
    kind = np.isin(site['names'][site['ids']].astype(str), ('grass', 'island'))
    mat = bpy.data.materials.new('grass')
    mat.use_nodes = True
    paint(mat, plan['colour'], colours)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    glow = nodes.new('ShaderNodeEmission')
    links.new(nodes['Principled BSDF'].inputs['Base Color'].links[0].from_socket, glow.inputs[0])
    links.new(glow.outputs[0], next(n for n in nodes if n.type == 'OUTPUT_MATERIAL').inputs['Surface'])
    black = bpy.data.materials.new('holdout')              # paving above the lawn covers it, as in the scene
    black.use_nodes = True
    hold = black.node_tree.nodes.new('ShaderNodeHoldout')
    black.node_tree.links.new(hold.outputs[0], black.node_tree.nodes['Material Output'].inputs['Surface'])
    for name, part, m in (('lawn', kind, mat), ('rest', ~kind, black)):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(site['xyz'].tolist(), [], site['tri'][part].tolist())
        mesh.materials.append(m)
        scene.collection.objects.link(bpy.data.objects.new(name, mesh))
    eye = bpy.data.objects.new('above', bpy.data.cameras.new('above'))
    scene.collection.objects.link(eye)
    eye.location = -45+WIDE[0]/2, -45+HIGH[0]/2, 450
    eye.data.type, eye.data.ortho_scale, eye.data.sensor_fit, eye.data.clip_end = 'ORTHO', HIGH[0], 'VERTICAL', 1000
    scene.camera = eye
    render = scene.render
    render.resolution_x, render.resolution_y, render.film_transparent = WIDE[1], HIGH[1], True
    scene.cycles.samples, scene.cycles.max_bounces, scene.cycles.use_denoising = 4, 0, False
    scene.view_settings.view_transform = 'Raw'
    settings = render.image_settings
    settings.file_format, settings.color_mode, settings.color_depth = 'OPEN_EXR', 'RGBA', '32'
    with tempfile.TemporaryDirectory(dir=opts.data.parent) as folder:
        render.filepath = f'{folder}/average.exr'
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(render.filepath)
        image.colorspace_settings.name = 'Non-Color'
        p = np.empty(4*WIDE[1]*HIGH[1], 'f')
        image.pixels.foreach_get(p)
    p = p.reshape(-1, 4)
    seen = p[p[:, 3] > .99][:, :3]
    average = dict(linear=[round(float(c), 5) for c in seen.mean(0)], of=fingerprint(plan, colours))
    opts.output.write_text(json.dumps(average)+'\n')
    print('LAWN AVERAGE', average, 'over', round(len(seen)*(HIGH[0]/HIGH[1])**2), 'm2', flush=True)


main()
