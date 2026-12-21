"""Shared Blender-only settings and calibrated pinhole cameras."""
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

ROOT = Path(__file__).resolve().parents[1]


def cycles(scene, require_device=True):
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
