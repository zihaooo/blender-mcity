"""Roads / surface. Dimensions in metres."""
import bpy
import numpy as np
from collections import Counter
from mcity.blender.parts import ROOT, materials, Instance, collection
from mcity.classes import group as group_of
from components.road.surface.bridge import deck
from components.road.lifts import PAINT
from components.road.sidewalk.model import domes
from components.road.sidewalk.profile import height
from components.terrain.ground.model import COVERS, cover


def mesh_part(parent, label, path, verts, faces, mat, uv, round=False):
    """One mesh of a road part. A round one is shaded smooth, along its arcs and across the section of a curb."""
    name = parent.name + '_' + label
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata((verts - np.array(parent.location)).tolist(), [], [face.tolist() for face in faces])
    if mesh.validate(verbose=True):
        raise ValueError(f"Invalid faces on {name}")
    mesh.update()
    layer = mesh.uv_layers.new(name="Metres")
    layer.data.foreach_set("uv", np.ascontiguousarray(uv.ravel(), np.float32))
    mesh.materials.append(materials[mat])
    if round:
        mesh.shade_smooth()
        mesh.set_sharp_from_angle(angle=np.radians(50))
    obj = bpy.data.objects.new(name, mesh)
    collection(path).objects.link(obj)
    obj.parent = parent
    return obj


def build_surfaces():
    data = dict(np.load(ROOT/'work/site.npz'))
    xyz, triangles = data['xyz'], data['tri']
    groups, walls = data['groups'], data['walls']
    counts = Counter()
    for group in np.unique(groups):
        select = np.flatnonzero(groups == group)
        first = select[0]
        label = str(data['names'][data['ids'][first]])
        category = 'terrain' if label in COVERS else label.split('_')[0]
        mat = cover(label) if category=='terrain' else { 'segment_driveway':'walk_concrete', 'pad_concrete':'walk_concrete', 'segment_concrete':'lane', 'segment_paver':'walk_concrete', 'curb_gutter':'walk_concrete', 'segment_apron':'walk_concrete', 'sidewalk_warning':'tactile', 'sidewalk_pad':'tactile', 'sidewalk_tactile':'tactile', 'sidewalk_cut': 'walk_concrete', 'sidewalk_refuge':'walk_concrete', 'sidewalk': 'walk_concrete', 'curb': 'curb', 'curb_drop': 'curb', 'curb_path': 'curb',
               'bridge': 'walk_concrete', 'highway_concrete': 'lane', 'crossing': 'pad', 'roundabout_apron': 'walk_concrete', 'roundabout_blue': 'blue'}.get(
                   label, 'pad' if category == 'pad' else 'asphalt')
        indices, faces = np.unique(triangles[select], return_inverse=True)
        coords = xyz[indices]
        lift = data['delta'][first]
        coords[:, 2] += height(data, lift, indices)
        counts[category] += 1
        parent = bpy.data.objects.new(f"{category}_{counts[category]:03}", None)
        parent.empty_display_size = .25
        parent.location = coords.mean(axis=0)
        parent['feature'] = label
        parent['class'] = category
        home = group_of(category)
        parent['source'] = 'components/terrain/ground/model.py' if category=='terrain' else 'components/road/surface/model.py'
        collection(home).objects.link(parent)
        faces = faces.reshape(-1, 3)
        surface=mesh_part(parent,'surface',home,coords,faces,mat,coords[faces,:2],category=='curb')
        if label=='bridge':
            parent['source']='components/road/surface/bridge.py'
            deck(Instance.on_surface(parent,'road/surface/bridge'),surface,coords,faces,data['paint_ids'][select]>=0)
        if label in ('sidewalk_pad','sidewalk_tactile','sidewalk_warning'):
            parent['source']='components/road/sidewalk/model.py'
            domes(Instance.on_surface(parent,'road/sidewalk'),coords,faces)
        sections = walls[groups[walls[:, 0].astype(int)] == group]
        if len(sections):
            a, b = (xyz[sections[:, j].astype(int)] for j in (1, 2))
            wall = np.stack([a, b, b, a], axis=1)
            ends = sections[:, 1:3].astype(int)
            lower = height(data, sections[:, 3:4], ends)
            upper = height(data, lift, ends)
            upper = np.where(abs(upper-lower) < 1e-6, lower, upper)  # equal but for rounding: a point at the foot of a curb
            tall = upper > lower
            assert np.all(tall.any(axis=1) & (upper >= lower).all(axis=1))
            wall[:, :2, 2] += lower
            wall[:, 2:, 2] += upper[:, ::-1]
            uv = np.zeros((len(wall), 4, 2))
            lengths = np.linalg.norm(a-b, axis=1)
            uv[:, :, 0] = (lengths.cumsum()-lengths)[:, None]
            uv[:, 1:3, 0] += lengths[:, None]
            uv[:, 2:, 1] = (upper - lower)[:, ::-1]
            # A wall that starts at the foot of a curb is a triangle.
            keep = np.c_[np.ones_like(tall), tall[:, ::-1]]
            corners, quads = np.unique(wall.reshape(-1, 3), axis=0, return_inverse=True)
            mesh_part(parent, 'edge', home, corners, [quad[k] for quad, k in zip(quads.reshape(-1, 4), keep)], mat, uv[keep], category=='curb')
        for j, color in enumerate(data['paint_names']):
            mask = data['paint_ids'][select] == j
            if not mask.any():
                continue
            idx, strokes = np.unique(faces[mask], return_inverse=True)
            painted = coords[idx] + [0, 0, PAINT]
            strokes = strokes.reshape(-1, 3)
            paint_obj = mesh_part(parent, str(color), 'road/marking', painted, strokes, str(color), painted[strokes, :2])
            paint_obj['source'] = 'components/road/marking/model.py'
    print("Instances", counts)
    return data['sun']
