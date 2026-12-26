"""How bright each mix of stones, dust and earth in the gravel is by itself. Writes layout/fitted/gravel_average.json: `mix`, the fit of this
brightness (terms() in components/road/surface/gravel.py), `colour`, which brings the stone to `reference` of layout/gravel.json where
the brightness is 1, and `average`, the colour over the whole site.

blender -b --python scripts/build/gravel_average.py -- [--check]

Run it after a change of layout/gravel.json, of the pattern or of the outlines of the gravel. It builds only the ground and looks at the
gravel from straight above as plain emission, 12 cm a pixel. It stops when the palette does not hold the average. --check writes nothing:
it measures the finished stone. Cycles with OptiX.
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
from components.road.detail.dirt.model import linear
from components.road.surface import gravel

HIGH, WIDE = (420., 3500), (245., 2042)                # metres and pixels
LUMA = np.array([.2126, .7152, .0722])


def ground():
    import build
    from components.road.surface.model import build_surfaces
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts.make_collections(bpy.context.scene)
    build.PALETTE.update({**parts.palette, **finish.COLOURS})
    parts.materials.update({name: build.material(name) for name in build.PALETTE})
    build_surfaces()


def measure(check):
    scene = bpy.context.scene
    cycles(scene)
    mat = parts.materials['gravel']
    palette = np.array(mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value[:3])
    field = gravel.stone(measured=check)
    links, ns = mat.node_tree.links, mat.node_tree.nodes
    glow = ns.new('ShaderNodeEmission')
    links.new(ns['Principled BSDF'].inputs['Base Color'].links[0].from_socket, glow.inputs[0])
    links.new(glow.outputs[0], ns['Material Output'].inputs['Surface'])
    for other in bpy.data.materials:                   # everything else covers the gravel, but is not counted
        if other != mat and other.node_tree:
            tree = other.node_tree
            tree.links.new(tree.nodes.new('ShaderNodeHoldout').outputs[0], tree.nodes['Material Output'].inputs['Surface'])
    eye = bpy.data.objects.new('above', bpy.data.cameras.new('above'))
    scene.collection.objects.link(eye)
    eye.location = -45+WIDE[0]/2, -45+HIGH[0]/2, 450
    eye.data.type, eye.data.ortho_scale, eye.data.sensor_fit, eye.data.clip_end = 'ORTHO', HIGH[0], 'VERTICAL', 1000
    render = scene.render
    scene.camera, render.use_border = eye, False
    render.resolution_x, render.resolution_y, render.film_transparent = WIDE[1], HIGH[1], True
    scene.cycles.samples, scene.cycles.max_bounces, scene.cycles.use_denoising = 16, 0, False
    scene.view_settings.view_transform = 'Raw'
    settings = render.image_settings
    settings.file_format, settings.color_mode, settings.color_depth = 'OPEN_EXR', 'RGBA', '32'
    with tempfile.TemporaryDirectory(dir=ROOT/'work') as folder:
        render.filepath = f'{folder}/average.exr'
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(render.filepath)
        image.colorspace_settings.name = 'Non-Color'
        p = np.empty(4*WIDE[1]*HIGH[1], 'f')
        image.pixels.foreach_get(p)
    p = p.reshape(HIGH[1], WIDE[1], 4)
    row, column = np.nonzero(p[:, :, 3] > .99)
    p = p[row, column, :3]
    at = np.c_[column+.5, row+.5]*HIGH[0]/HIGH[1]-45
    i, j = ((at-gravel.CORNER)/gravel.CELL).astype(int).clip(0, np.array(field.shape[1::-1])-1).T
    fines, brightness, soil = field[j, i].T
    plan = json.loads(gravel.PLAN.read_text())
    reference = np.array(linear(plan['reference']))
    terms = gravel.terms(fines, soil)
    if check:
        for low, high in ((0, .9), (.9, 1.1), (1.1, 1.3), (1.3, 1.5), (1.5, 9)):
            here = (brightness >= low) & (brightness < high)
            if here.any():
                print(f'BRIGHTNESS {low} to {high}: {here.sum()*(HIGH[0]/HIGH[1])**2:.0f} m2, wanted {brightness[here].mean():.3f},',
                      f'found {(p[here] @ LUMA).mean()/(reference @ LUMA):.3f}', flush=True)
        average = p.mean(0)
    else:
        mix = np.linalg.lstsq(terms, p @ LUMA, rcond=None)[0].round(5)
        colour = reference*brightness.sum()/(p*(brightness/(terms @ mix))[:, None]).sum(0)
        average = reference*brightness.mean()
        gravel.AVERAGE.write_text(json.dumps({'mix': mix.tolist(), 'colour': colour.round(5).tolist(), 'average': average.round(5).tolist(),
                                              'of': gravel.fingerprint(plan)})+'\n')
    hexa = ''.join(f'{round(255*(1.055*v**(1/2.4)-.055)):02x}' for v in average)
    print('GRAVEL', round(len(p)*(HIGH[0]/HIGH[1])**2), 'm2, average', hexa, 'over palette', (average/palette).round(4).tolist(), flush=True)
    if (abs(average/palette-1) > .02).any():
        raise SystemExit(f"The gravel is {hexa} on average. Set 'gravel' in src/mcity/blender/parts.py to it.")


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true')
    opts = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    ground()
    measure(opts.check)
