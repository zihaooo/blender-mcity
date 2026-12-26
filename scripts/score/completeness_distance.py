"""Distance from each frozen evidence point to the nearest surface of a saved scene.

blender -b scene.blend --python scripts/score/completeness_distance.py -- --evidence E.npz --output distance.npz
d: metres, 3 when nothing is nearer; k: index into names, -1 for none. The background is left out.
The surfaces are searched in portions, because one search tree over the whole scene took more than 60 GB for v29. The nearest of all counts.
"""
import argparse
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

REACH = 3.
PORTION = 6e6          # triangles in one search tree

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
d, k = np.full(len(points), REACH), np.full(len(points), -1)


def search():
    """Compares the nearest surface of the portion at hand with those before it, then forgets the portion."""
    global count
    if not V:
        return
    tree, whose = BVHTree.FromPolygons(np.concatenate(V).tolist(), np.concatenate(T).tolist(), all_triangles=True), np.concatenate(owner)
    for i, p in enumerate(points.tolist()):
        _, _, face, away = tree.find_nearest(p, REACH)
        if face is not None and (away < d[i] or k[i] < 0):
            d[i], k[i] = away, whose[face]
    V.clear(), T.clear(), owner.clear()
    count = 0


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
        if sum(map(len, T)) > PORTION:
            search()
    shape.to_mesh_clear()
search()
opts.output.parent.mkdir(parents=True, exist_ok=True)
np.savez_compressed(opts.output, d=d, k=k, names=np.array(names))
print('DISTANCE', len(points), 'points; median and 90th percentile (m)', np.percentile(d, [50, 90]).round(3))
