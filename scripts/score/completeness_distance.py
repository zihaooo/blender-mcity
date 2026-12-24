"""Distance from each frozen evidence point to the nearest surface of a saved scene.

blender -b scene.blend --python scripts/score/completeness_distance.py -- --evidence E.npz --output distance.npz
d: metres, 3 when nothing is nearer; k: index into names, -1 for none. The background is left out.
"""
import argparse
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

REACH = 3.

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--evidence', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
opts = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
points = np.load(opts.evidence)['xyz']
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'src'))
from mcity.blender.common import whole
from mcity.classes import family, having

whole()
graph = bpy.context.evaluated_depsgraph_get()
beyond = having('background')
V, T, owner, names, count = [], [], [], [], 0
for o in bpy.context.scene.objects:
    if o.type not in ('MESH', 'FONT', 'CURVE') or family((o.parent or o).name) in beyond:
        continue
    shape = o.evaluated_get(graph)
    mesh = shape.to_mesh()
    mesh.calc_loop_triangles()
    n = len(mesh.loop_triangles)
    if n:
        v = np.empty(len(mesh.vertices)*3, 'f')
        mesh.vertices.foreach_get('co', v)
        world = np.array(shape.matrix_world)
        t = np.empty(n*3, 'i')
        mesh.loop_triangles.foreach_get('vertices', t)
        V.append(v.reshape(-1, 3).astype(float) @ world[:3, :3].T + world[:3, 3])
        T.append(t.reshape(-1, 3)+count)
        owner.append(np.full(n, len(names)))
        names.append((o.parent or o).name)
        count += len(V[-1])
    shape.to_mesh_clear()
owner = np.concatenate(owner)
tree = BVHTree.FromPolygons(np.concatenate(V).tolist(), np.concatenate(T).tolist(), all_triangles=True)
found = [tree.find_nearest(p, REACH) for p in points.tolist()]
d = np.array([REACH if f[3] is None else f[3] for f in found])
k = np.array([-1 if f[2] is None else owner[f[2]] for f in found])
opts.output.parent.mkdir(parents=True, exist_ok=True)
np.savez_compressed(opts.output, d=d, k=k, names=np.array(names))
print('DISTANCE', len(points), 'points; median and 90th percentile (m)', np.percentile(d, [50, 90]).round(3))
