"""Roads / cover. Cuts outlines out of the finished ground meshes, so that a casting can lie in the ground and a grate has a pit.

Every triangle that an outline touches is split exactly along it; UV layers, material and all other data are carried over."""
import bmesh
from mathutils import Vector, geometry

from mcity.blender.parts import bpy, np
from mcity.classes import CLASSES, family

NEAR = .35                                      # metres above or below the piece: other levels stay as they are
SAME = 1e-5


def surfaces():
    """Mesh objects of the ground and the paint on it."""
    return [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.parent and CLASSES[family(o.parent.name)].get('ground')]


def inside(p, outline):
    """Signed distance of points (n, 2) to a convex counterclockwise outline, positive inside."""
    a = np.asarray(outline)
    d = np.roll(a, -1, 0)-a
    d /= np.linalg.norm(d, axis=1)[:, None]
    q = np.asarray(p)[:, None]-a
    return (d[:, 0]*q[:, :, 1]-d[:, 1]*q[:, :, 0]).min(1)


def cut(openings):
    """openings: (outline (n, 2) counterclockwise in MAP metres, height, names of surfaces to keep). An outline may be bent inwards a
    little: only upright faces are then left where it is. Returns the cut area of each one, in square metres."""
    bpy.context.view_layer.update()              # new objects have no place in the world before
    area = np.zeros(len(openings))
    boxes = np.array([[*np.min(q, 0), *np.max(q, 0), z] for q, z, _ in openings])
    for o in surfaces():
        corner = np.array([o.matrix_world @ Vector(c) for c in o.bound_box])
        low, high = corner.min(0), corner.max(0)
        hit = np.flatnonzero((boxes[:, 0] < high[0]) & (boxes[:, 2] > low[0]) & (boxes[:, 1] < high[1]) & (boxes[:, 3] > low[1])
                             & (boxes[:, 4]+NEAR > low[2]) & (boxes[:, 4]-NEAR < high[2]))
        hit = [k for k in hit if o.parent.get('feature') not in openings[k][2]]
        if hit:
            area[hit] += cut_mesh(o, [openings[k] for k in hit])
    return area


def spans(mesh):
    """Lowest and highest corner of every face."""
    co, loops = np.empty(3*len(mesh.vertices), 'f'), np.empty(len(mesh.loops), 'i')
    start = np.empty(len(mesh.polygons), 'i')
    mesh.vertices.foreach_get('co', co)
    mesh.loops.foreach_get('vertex_index', loops)
    mesh.polygons.foreach_get('loop_start', start)
    corner = co.reshape(-1, 3)[loops]
    return np.minimum.reduceat(corner, start), np.maximum.reduceat(corner, start)


def cut_mesh(o, openings):
    if o.data.users > 1:
        o.data = o.data.copy()
    place = np.array(o.matrix_world)[:3, 3]      # surfaces are moved, never turned
    low, high = spans(o.data)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    every, fresh, done, changed = list(bm.faces), [], [], False
    for outline, z, _ in openings:
        q, level = np.asarray(outline)-place[:2], z-place[2]
        near = np.flatnonzero((low[:, :2] < q.max(0)).all(1) & (high[:, :2] > q.min(0)).all(1) & (low[:, 2] < level+NEAR) & (high[:, 2] > level-NEAR))
        faces, away = [], []
        for f in [*(every[i] for i in near), *fresh]:
            if not f.is_valid:
                continue
            if abs(f.normal.z) > .05:
                faces.append(f)
            elif (inside([v.co.xy for v in f.verts], q) > -SAME).all():
                away.append(f)                   # an upright edge between two surfaces
        total, new = split(bm, faces, q) if faces else (0., [])
        done.append(total)
        fresh += new
        if away:
            bmesh.ops.delete(bm, geom=away, context='FACES')
        changed |= bool(away) or total > 0
    if changed:
        bm.to_mesh(o.data)
        o.data.update()
    bm.free()
    return np.array(done)


def split(bm, faces, outline):
    """Replaces the faces by their parts outside the outline. Returns the area that went and the new faces."""
    verts = list(dict.fromkeys(v for f in faces for v in f.verts))        # in a fixed order, so that equal builds are equal
    number = {v: i for i, v in enumerate(verts)}
    points = [Vector(v.co.xy) for v in verts]+[Vector(p) for p in outline]
    ring = list(range(len(verts), len(points)))
    out = geometry.delaunay_2d_cdt(points, [], [*[[number[v] for v in f.verts] for f in faces], ring], 1, 1e-7)
    xy, _, parts, origin, _, source = out
    if not any(len(faces) in s and len(s) > 1 for s in source):
        return 0., []
    known = {}
    for i, k in enumerate(origin):
        old = [j for j in k if j < len(verts)]
        if old:
            known[i] = verts[old[0]]
    fresh, area = [], 0.
    touched = {f for s in source if len(faces) in s for f in s if f < len(faces)}
    for part, of in zip(parts, source):
        old = [f for f in of if f < len(faces)]
        if not old:
            continue
        a, b, c = (xy[i] for i in part)
        size = (b-a).cross(c-a)/2
        if len(faces) in of:
            area += abs(size)
            continue
        if old[0] not in touched or abs(size) < 1e-10:
            continue
        f = faces[old[0]]
        n, first = f.normal, f.verts[0].co
        corner = []
        for i in (part if (size > 0) == (n.z > 0) else part[::-1]):
            if i not in known:
                p = xy[i]
                known[i] = bm.verts.new((p.x, p.y, first.z-(n.x*(p.x-first.x)+n.y*(p.y-first.y))/n.z))
            corner.append(known[i])
        if len(set(corner)) < 3 or bm.faces.get(corner):
            continue
        new = bm.faces.new(corner)
        new.copy_from_face_interp(f, True)
        new.material_index, new.smooth = f.material_index, f.smooth
        fresh.append(new)
    bmesh.ops.delete(bm, geom=[faces[i] for i in touched], context='FACES')
    return area, fresh
