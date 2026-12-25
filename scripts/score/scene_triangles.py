"""Export the world triangles of a saved scene for the material and position checks.

blender -b scene.blend --python scripts/score/scene_triangles.py -- --output scene.npz
v, t: vertices and triangles; m, a: material and assembly of each triangle, indexing
names (0 = none) and asm; pose: 4x4 world matrix of each assembly.
Objects marked 'hide_in_measurement_passes' give no triangles, because the passes do not show them either.
"""
import argparse
from pathlib import Path
import sys

import bpy
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
opts = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
objects = [o for o in bpy.context.scene.objects if o.type in ('MESH', 'FONT') and o.material_slots]
names = sorted({s.material.name for o in objects for s in o.material_slots if s.material})
assemblies = sorted({(o.parent or o).name for o in bpy.context.scene.objects})
material, assembly = ({k: i for i, k in enumerate(x)} for x in (['']+names, assemblies))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'src'))
from mcity.blender.common import whole

whole()
graph = bpy.context.evaluated_depsgraph_get()
V, T, M, A, count = [], [], [], [], 0
for o in objects:
    if o.get('hide_in_measurement_passes'):
        continue
    shape = o.evaluated_get(graph)
    mesh = shape.to_mesh()
    mesh.calc_loop_triangles()
    n = len(mesh.loop_triangles)
    if n:
        v = np.empty(len(mesh.vertices)*3, 'f')
        mesh.vertices.foreach_get('co', v)
        world = np.array(shape.matrix_world)
        V.append(v.reshape(-1, 3).astype(float) @ world[:3, :3].T + world[:3, 3])
        t, slot = np.empty(n*3, 'i'), np.empty(n, 'i')
        mesh.loop_triangles.foreach_get('vertices', t)
        mesh.loop_triangles.foreach_get('material_index', slot)
        slots = np.array([material[s.material.name] if s.material else 0 for s in o.material_slots])
        T.append(t.reshape(-1, 3)+count)
        M.append(slots[np.minimum(slot, len(slots)-1)])
        A.append(np.full(n, assembly[(o.parent or o).name]))
        count += len(V[-1])
    shape.to_mesh_clear()
np.savez(opts.output, v=np.concatenate(V), t=np.concatenate(T), m=np.concatenate(M), a=np.concatenate(A),
         names=np.array(['']+names), asm=np.array(assemblies),
         pose=np.array([np.array(bpy.data.objects[k].matrix_world) for k in assemblies]))
print('TRIANGLES', sum(map(len, T)), 'ASSEMBLIES', len(assemblies))
