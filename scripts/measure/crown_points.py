"""Points on the leaves of every grown tree of a scene, for scripts/measure/tree_silhouette.py.

blender -b scene/mcity_stage1_v28.blend --python scripts/measure/crown_points.py -- --output work/crown_points.npz
Each entry KIND|SEED holds points in units of the crown width and the height, drawn evenly by leaf area. Single trees with traced limbs
and vines are left out, because their meshes belong to one place.
"""
import argparse
from pathlib import Path
import re
import sys

import bpy
import numpy as np

sys.path[:0] = [str(p) for p in (Path(__file__).resolve().parents[2]/'src', Path(__file__).resolve().parents[2])]
from components.vegetation.tree.kinds import SPECIES

ap = argparse.ArgumentParser()
ap.add_argument('--output', required=True)
ap.add_argument('--count', type=int, default=5000)
opts = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
rng, out, parts = np.random.default_rng(3), {}, {}
for mesh in sorted(bpy.data.meshes, key=lambda m: m.name):
    m = re.fullmatch(r'(.+)_(\d+)_(leaves|new_leaves|needles|new_needles)', mesh.name)
    if m and 'width' in SPECIES.get(m[1], {}):
        parts.setdefault((m[1], int(m[2])), []).append(mesh)
for (kind, seed), meshes in sorted(parts.items()):
    centre, area = [], []
    for mesh in meshes:
        c, a = np.empty(3*len(mesh.polygons), 'f'), np.empty(len(mesh.polygons), 'f')
        mesh.polygons.foreach_get('center', c)
        mesh.polygons.foreach_get('area', a)
        centre.append(c.reshape(-1, 3))
        area.append(a)
    centre, area = np.concatenate(centre), np.concatenate(area).astype(float)
    pick = centre[rng.choice(len(centre), opts.count, p=area/area.sum())]
    out[f'{kind}|{seed}'] = pick/[SPECIES[kind]['width'], SPECIES[kind]['width'], SPECIES[kind]['height']]
np.savez_compressed(opts.output, **out)
print(len(out), 'crowns', {k: sum(n.startswith(k+'|') for n in out) for k in sorted({n.split('|')[0] for n in out})})
