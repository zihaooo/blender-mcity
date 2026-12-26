"""Build and save the Stage 1 facility scene. This script never calls render."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import bpy
from mathutils import Vector
import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[2]/'src'), str(Path(__file__).resolve().parent)]
from mcity.blender import finish, parts, prints
from mcity.blender.common import ROOT, camera, cycles, set_view
from mcity.blender.library import share


# Stage 1 swatches in display sRGB, with no baked-in reference colours.
PALETTE = {
    'divider_yellow': 'f2c557', 'asphalt': '7b716a', 'concrete': '9a9286', 'lane': 'a29787', 'grass': '7a7e58', 'blue': '26364c', 'logo': 'edcd76',
}


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    rgb = np.array(list(bytes.fromhex(PALETTE[name])))/255.
    rgba = (*np.where(rgb <= .04045, rgb/12.92, ((rgb+.055)/1.055)**2.4), 1.)
    m.diffuse_color = rgba
    if not m.node_tree:
        m.use_nodes = True
    shader = m.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = rgba
    finish.dress(m, [float(c) for c in rgba])
    return m


def environment(scene, angles):
    with bpy.data.libraries.load(str(ROOT / 'sky/mcity_sky.blend'), link=False) as (_, assets):
        assets.worlds = ['mcity sky P05']
    scene.world = assets.worlds[0]
    assert scene.world is not None
    az, el = np.radians(angles)
    direction = Vector((np.sin(az)*np.cos(el), np.cos(az)*np.cos(el), np.sin(el)))
    light = bpy.data.lights.new('sun', 'SUN')
    light.energy = 5
    light.angle = np.radians(.53)
    obj = bpy.data.objects.new('sun', light)
    bpy.data.collections['_eval'].objects.link(obj)
    obj.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
    obj.location = (75, 160, 100)


def check_views(scene):
    obj = camera('drive')
    sample = json.loads((ROOT/'layout/fitted/s_iter.json').read_text())
    # Verify Blender's actual world-to-clip projection, including float32
    # object transforms at MAP coordinates well away from the origin.
    test = np.array([[x, y, 20, 1] for x in (-17, 0, 17) for y in (-10, 0, 10)])
    errors = []
    for view in sample:
        set_view(scene, obj, view)
        w, h, f = view['pinhole']
        world = test @ np.array(view['pose']).T
        proj = obj.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=w, y=h)
        clip = world @ np.linalg.inv(np.array(obj.matrix_world)).T @ np.array(proj).T
        uv = clip[:, :2]/clip[:, 3:] * [w/2, -h/2]
        errors.append(abs(uv-test[:, :2]*f/20).max())
    print('Max Blender projection error at 20 m (px)', max(errors), flush=True)
    assert len(errors) == 615 and max(errors) < .003
    set_view(scene, obj, sample[0])
    top = camera('site_overview')
    top.location = (76, 161, 450)
    top.data.type = 'ORTHO'
    top.data.ortho_scale = 440
    top.data.clip_end = 1000
    scene.camera = top
    scene.render.resolution_x, scene.render.resolution_y = 1600, 2400


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, help='scene/mcity_stage1_vNN.blend')
    parser.add_argument('--label', required=True, help="for example 'Stage 1 v17'")
    parser.add_argument('--library', help='folder of the linked plants (default: library/ beside the scene file)')
    opts = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = 'Mcity | Stage 1'
    scene.unit_settings.system = 'METRIC'
    cycles(scene, require_device=False)
    parts.make_collections(scene)
    scene['library'] = opts.label
    import details, signals, structures, roadside
    from components.road.surface.model import build_surfaces
    PALETTE.update({**parts.palette, **finish.COLOURS})
    parts.materials.update({name: material(name) for name in PALETTE})
    parts.materials.update(prints.materials())
    environment(scene, build_surfaces())
    details.build()
    check_views(scene)
    signals.build()
    structures.build()
    roadside.build()
    from components.vegetation.tall_grass.lawn import lawn
    lawn()   # after all that stands in the lawns, before the meshes are shared
    print('Site assets', parts.counts, flush=True)
    if parts.numbers.new or parts.numbers.missing():
        print('Not as in layout/objects.csv. New:', parts.numbers.new, 'Missing:', parts.numbers.missing(), '(see scripts/check/register.py)', flush=True)
    target = ROOT / opts.output
    from components.vegetation.tall_grass.model import grass_meshes
    from components.vegetation.tree.model import plant_meshes
    folder = ROOT/opts.library if opts.library else target.parent/'library'
    share({**plant_meshes(), 'grass': grass_meshes()}, folder, opts.label)
    bpy.context.preferences.filepaths.save_version = 0
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                space = area.spaces.active
                space.clip_start = .1                  # with the usual 1 cm the paint, 3 mm above the road, flickers from 20 m on
                space.region_3d.view_location = (74, 163, 4)
                space.region_3d.view_distance = 340
                space.region_3d.view_rotation = (1, 0, 0, 0)
                space.region_3d.view_perspective = 'ORTHO'
                space.overlay.show_overlays = False
                space.shading.color_type = 'MATERIAL'
    target.parent.mkdir(exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True, relative_remap=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile(compress=True)
    print(f'Saved {target} with {len(bpy.data.meshes)} meshes', flush=True)


if __name__ == '__main__':
    main()
