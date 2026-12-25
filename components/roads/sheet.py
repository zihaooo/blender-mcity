"""Thin sheets on the pavement (cracks, joints, stains), computed by scripts/build/road_details.py and loaded in Blender."""
import bpy
import numpy as np

from mcity.blender import parts
from mcity.classes import group


def lay(kind):
    """All sheets of this kind. Their names in work/road_details.npz: KIND/number/material/points and .../uv."""
    data = np.load(parts.ROOT/'work/road_details.npz')
    for key in sorted(k for k in data if k.startswith(kind+'/') and k.endswith('/points')):
        _, number, mat, _ = key.split('/')
        sheet(kind, int(number), data[key].astype(float), mat, data[key[:-6]+'uv'])


def sheet(kind, number, points, mat, uv=None):
    """One object of thin pieces from drape(): an Empty KIND_NUMBER and its mesh. mat: name of the material. Left out by the scoring passes."""
    flat_points = points.reshape(-1, 3)
    unique, faces = np.unique(np.round(flat_points, 5), axis=0, return_inverse=True)
    empty = bpy.data.objects.new(f'{kind}_{number:03}', None)
    empty.empty_display_size = .25
    empty.location = unique.mean(0)
    empty['class'], empty['source'] = kind, parts.source()
    mesh = bpy.data.meshes.new(f'{kind}_{number:03}_surface')
    faces = faces.reshape(-1, 3)
    ok = (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])
    mesh.from_pydata((unique-unique.mean(0)).tolist(), [], faces[ok].tolist())
    corner = np.asarray(uv, float).reshape(-1, 3, 2)[ok] if uv is not None else unique[faces[ok]][:, :, :2]
    mesh.uv_layers.new(name='Metres').data.foreach_set('uv', np.ascontiguousarray(corner.ravel(), np.float32))
    if mesh.validate():
        raise ValueError(f'double or empty faces in {mesh.name}')
    mesh.materials.append(parts.materials[mat])
    child = bpy.data.objects.new(mesh.name, mesh)
    child.parent, child['source'] = empty, empty['source']
    child['hide_in_measurement_passes'] = True                     # the passes measure the pavement below
    if kind in ('crack', 'joint'):                                 # paper-thin: a shadow, reflected light or a mirror image in smooth paint would show as an edge
        child.visible_shadow = child.visible_diffuse = child.visible_glossy = False
    for o in (empty, child):
        parts.collection(group(kind)).objects.link(o)
    return empty
