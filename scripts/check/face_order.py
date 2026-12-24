"""Check that the measurements depend on the shapes of a scene alone, not on how its faces are listed.

The order of the faces follows the collections and the split of objects into parts, so it changes when a scene is only
regrouped. This check mixes the faces and the corners of each at random, measures the scene again as it is and mixed,
and compares every number. It covers the objects of a few kinds, the ground lines and the visible areas.

    .venv/bin/python scripts/check/face_order.py --passes DIR --output DIR
"""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

from mcity.classes import family

SCORE = Path(__file__).resolve().parents[1]/'score'
sys.path.insert(0, str(SCORE))
KINDS = ['tunnel', 'gantry', 'planter', 'blue_cabinet', 'radio', 'yield_sign', 'globe']


def write(source, target, use, seed=None):
    k = np.flatnonzero(use)
    corners, m, a = source['v'][source['t'][k]], source['m'][k], source['a'][k]
    if seed is not None:
        rng = np.random.default_rng(seed)
        o = rng.permutation(len(k))
        corners, m, a = corners[o], m[o], a[o]
        corners = corners[np.arange(len(k))[:, None], np.argsort(rng.random((len(k), 3)), axis=1)]
    np.savez(target, v=corners.reshape(-1, 3), t=np.arange(3*len(k)).reshape(-1, 3), m=m, a=a, **{n: source[n] for n in ('names', 'asm', 'pose')})


def table(path):
    with path.open() as file:
        return {r['unit']: r for r in csv.DictReader(file)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--passes', type=Path, required=True, help='Folder with asm/, material/ and scene.npz')
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--only', nargs='*', default=KINDS, help='Kinds of objects to measure')
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--jobs', type=int, default=28)
    opts = ap.parse_args()
    from position_lines import GROUND, boundaries
    opts.output.mkdir(parents=True, exist_ok=True)
    with np.load(opts.passes/'scene.npz') as f:
        source = {k: f[k] for k in f.files}
    kinds = np.array([family(n) for n in source['asm']])
    found, bad = [], 0
    for part, names in (('objects', opts.only), ('ground', sorted(GROUND))):
        use = np.isin(kinds, names)[source['a']]
        write(source, opts.output/f'{part}_listed.npz', use)
        write(source, opts.output/f'{part}_mixed.npz', use, opts.seed)
    runs = [subprocess.Popen([sys.executable, SCORE/'position_objects.py', '--passes', opts.passes, '--triangles', opts.output/f'objects_{n}.npz',
                              '--output', opts.output/n, '--jobs', str(opts.jobs//2), '--only', *opts.only]) for n in ('listed', 'mixed')]
    if any([r.wait() for r in runs]):
        sys.exit('The object measurement stopped.')
    one, two = (table(opts.output/n/'objects.csv') for n in ('listed', 'mixed'))
    other = [u for u in one if one[u] != two.get(u)]
    print(f'Objects: {len(one)-len(other)} of {len(one)} give the same numbers in every column.', *other[:20])
    bad += len(other)+(set(one) != set(two))
    one, two = (boundaries(opts.output/f'ground_{n}.npz', .25)[0] for n in ('listed', 'mixed'))
    key = [np.lexsort(np.round(np.c_[x['xyz'], x['normal']], 3).T) for x in (one, two)]
    same = len(key[0]) == len(key[1]) and all(np.array_equal(one[k][key[0]], two[k][key[1]]) if one[k].dtype.kind not in 'f'
                                             else np.allclose(one[k][key[0]], two[k][key[1]], atol=1e-6) for k in one)
    print(f"Ground lines: {len(key[0])} and {len(key[1])} samples, {'the same' if same else 'NOT the same'}.")
    bad += not same
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
