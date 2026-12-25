"""Vegetation / objects that stand in the grass. Keeps the lawn and the clumps of the tall stands out of footings, slabs and walls.

The clumps are placed by scripts/build/tall_grass.py, which knows the paving but no objects. clear_stands() corrects them
in the scene, once all objects are in it: a clump in a body moves beside it, or shrinks, or goes.
"""
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from mcity.blender.parts import bpy, np, pi
from mcity.classes import CLASSES, family

UP, DOWN = Vector((0, 0, 1)), Vector((0, 0, -1))
REACH = 1.                  # bodies that begin up to this far above the ground
TALL = 3.                   # a foot is in a body when the body ends up to this far above it
MOST = .08                  # share of the feet of a clump that may stand in a body: thin posts stay in the grass
TRIES = [(1, 0)]+[(size, way) for size in (1, .7, .5) for way in (.1, .2, .3, .4)]+[(.7, 0), (.5, 0)]    # width, metres to the side


def is_soil(o, soil):
    """The lawn ground, and pieces of it that belong to an object, like the edge round a sunk cover."""
    return bool(o.material_slots) and all(s.material == soil for s in o.material_slots)


def bodies(ground, soil):
    """Faces of all objects near the ground, without the ground itself and without plants. soil: material of the lawn ground."""
    v, f = [], []
    for o in bpy.context.scene.objects:
        if o.type != 'MESH' or o.parent is None or not o.data.polygons or is_soil(o, soil):
            continue
        kind = CLASSES[family(o.parent.name)]
        if kind.get('ground') or kind.get('background') or kind['group'].startswith(('vegetation', 'terrain/ground')):
            continue
        box = [o.matrix_world @ Vector(c) for c in o.bound_box]
        feet = [ground(c.x, c.y) for c in box if -74 < c.x < 200 and -47 < c.y < 375]
        if not feet or min(c.z for c in box) > max(feet)+REACH:
            continue
        n, turn = len(v), -1 if o.matrix_world.determinant() < 0 else 1      # mirrored parts have their faces the other way round
        v += [o.matrix_world @ p.co for p in o.data.vertices]
        f += [[n+i for i in list(p.vertices)[::turn]] for p in o.data.polygons]
    return BVHTree.FromPolygons(v, f)


def within(tree, foot, reach):
    """In a body: the first face above is a top seen from below. Where two bodies touch, the lower one counts."""
    hit, normal, _, _ = tree.ray_cast(foot, UP, reach)
    return normal is not None and (normal.z > .1 or any(n.z > .1 for _, n, _, _ in tree.find_nearest_range(hit, .0005)))


def clear_stands(tree, lawn, ground):
    """Moves clumps out of bodies. lawn: the grass ground, that a clump must not leave when it moves.
    Plants in cracks and joints of the paving stay where they are."""
    feet, moved, gone = {}, 0, 0
    for o in [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.parent and family(o.parent.name) == 'tall_grass' and not o.parent.get('in_paving')]:
        if o.data.name not in feet:
            v = np.empty(3*len(o.data.vertices), 'f')
            o.data.vertices.foreach_get('co', v)
            v = v.reshape(-1, 3)
            low = v[v[:, 2] < .02]
            feet[o.data.name] = low[::max(1, len(low)//150)], np.hypot(*v[:, :2].T).max()
        local, radius = feet[o.data.name]
        world = np.array(o.matrix_world)
        middle, radius = world[:3, 3], radius*np.linalg.norm(world[:3, 0])
        if tree.find_nearest(Vector(middle), radius+.6)[0] is None:
            continue
        spread = local*(1, 1, 0) @ world[:3, :3].T+(0, 0, .02)
        reach = np.hypot(*spread[:, :2].T).max()

        def share(x, y, size):
            return np.mean([within(tree, Vector(p), TALL) for p in spread*size+(x, y, ground(x, y))])

        def on_lawn(x, y, size):
            around = [(x+size*reach*np.cos(a), y+size*reach*np.sin(a)) for a in np.arange(8)*pi/4]
            return all(lawn.ray_cast(Vector((*p, 60)), DOWN)[0] is not None for p in around)

        x0, y0 = middle[:2]
        if share(x0, y0, 1) <= MOST:
            continue
        for size, way in TRIES[1:]:
            spots = [(x0+way*np.cos(a), y0+way*np.sin(a)) for a in np.arange(8 if way else 1)*pi/4]
            spots = [(share(*p, size), k) for k, p in enumerate(spots) if not way or on_lawn(*p, size)]
            if spots and min(spots)[0] <= MOST/2:
                a = min(spots)[1]*pi/4
                x, y = (x0+way*np.cos(a), y0+way*np.sin(a)) if way else (x0, y0)
                base = o.parent.matrix_world.translation
                o.location = x-base.x, y-base.y, ground(x, y)-base.z
                o.scale = o.scale[0]*size, o.scale[1]*size, o.scale[2]
                moved += 1
                break
        else:
            bpy.data.objects.remove(o)
            gone += 1
    print('Tall grass:', moved, 'clumps moved out of objects,', gone, 'removed')
