"""Shared Blender-only settings and calibrated pinhole cameras."""
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

from mcity import ROOT
from mcity.blender.library import own_materials



def whole():
    """Stop when a linked library is missing. Blender only drops its meshes, so every plant would be gone without an error.

    Then give the scene the plant materials of its own version."""
    for library in bpy.data.libraries:
        path = Path(bpy.path.abspath(library.filepath))
        if library.users_id and not path.exists():
            raise FileNotFoundError(f'{path} is missing: {len(library.users_id)} data blocks of this scene are linked from it. Keep the folder library/ beside the scene.')
    own_materials()
    if lost := [m.name for m in [*bpy.data.meshes, *bpy.data.materials] if m.is_missing]:
        raise RuntimeError(f'{len(lost)} linked meshes or materials are not in their library, for example {lost[0]}')


def cycles(scene, require_device=True):
    whole()
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    for device in prefs.devices:
        device.use = device.type == 'OPTIX'
    scene.cycles.device = 'GPU'
    scene.view_settings.view_transform = 'Standard'
    usable = [d.name for d in prefs.devices if d.use and d.type == 'OPTIX']
    if not usable and require_device:
        raise RuntimeError("No OptiX device visible. Refusing to render.")
    print("OptiX devices", usable, flush=True)


def hide_marked(scene):
    """Leave out what a measurement pass must not see, in memory: objects with the property 'hide_in_measurement_passes'.

    Blades of a lawn are one example: the passes measure the ground below them. Returns their names, for the record."""
    hidden = sorted(o.name for o in scene.objects if o.get('hide_in_measurement_passes'))
    for name in hidden:
        scene.objects[name].hide_render = True
    print('HIDDEN IN THIS PASS', len(hidden), hidden, flush=True)
    return hidden


def camera(name):
    obj = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    bpy.data.collections['_eval'].objects.link(obj)
    return obj


def set_view(scene, obj, view):
    w, h, f = view['pinhole']
    scene.camera = obj
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    obj.matrix_world = Matrix(np.asarray(view['pose']) @ np.diag([1, -1, -1, 1]))
    obj.data.sensor_fit = 'HORIZONTAL'
    obj.data.sensor_width = 36
    obj.data.lens = f*36/w
    obj.data.shift_x = obj.data.shift_y = 0
    obj.data.clip_start = .05
    obj.data.clip_end = 1200
