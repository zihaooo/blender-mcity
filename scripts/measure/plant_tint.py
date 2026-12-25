"""Colour of single trees and shrubs against their kind, from the July photos.

Compares each plant's leaf pixels in photo and lit render, as scripts/score/leaf_colour.py does. What the plants of one kind
have in common is the business of the kind's leaf colour; here only the rest is kept, how far one plant lies from the others.
Half of it is used, less for plants with few views, because light and shade are in the measurement too. The render must hold
the leaf colours without a shift per plant (strengths 'plant_light' and 'plant_hue' 0). Only every second view is used, so that the other
half can check the result with scripts/score/leaf_colour.py. Writes layout/fitted/plant_tint.json.

.venv/bin/python scripts/measure/plant_tint.py --passes PASSES --lit LEAF_PASS
"""
import argparse
import collections
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import re
import sys

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT/'scripts/score')]
from leaf_colour import GROUNDS, look
from material_check import load
from mcity.plan import TINT, vegetation, write_tint

# Largest shift of a plant that was not seen well enough, in brightness and hue: the spread measured between the plants of a kind.
SPREAD = {'leaf_light': (.12, .07), 'leaf_wood': (.12, .04), 'leaf_walnut': (0, .04), 'leaf_ash': (.04, .05), 'leaf_olive': (0, .05), 'needle_pine': (.08, .05)}
MOST = .2, .12        # largest measured shift that is kept
LEAST, VIEWS = 100, 2


def places():
    """Name of each plant in the scene and its place. Site plants have fixed ids, the woodland is numbered in order."""
    plan = vegetation()
    out = {f'tree_line_{i:03d}': tuple(r[2:4]) for i, r in enumerate(plan['landmarks']+plan['outside'], 1)}
    for line in (ROOT/'layout/objects.csv').read_text().splitlines():
        if m := re.match(r'((?:tree|shrub)_\d+),([-\d.]+),([-\d.]+)', line):
            out[m[1]] = float(m[2]), float(m[3])
    return out


def ratios(rgb):
    """Logarithms of brightness, red to green and blue to green."""
    return np.array([np.log(rgb @ (.2126, .7152, .0722)), np.log(rgb[0]/rgb[1]), np.log(rgb[2]/rgb[1])])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--passes', type=Path, required=True, help='folder with material/, asm/ and sun/ of the July views, from the scene of this layout')
    parser.add_argument('--lit', type=Path, required=True, help='folder of scripts/score/leaf_pass.py')
    parser.add_argument('--output', type=Path, default=TINT)
    parser.add_argument('--jobs', type=int, default=2)
    opts = parser.parse_args()
    cv2.setNumThreads(1)
    views, table, names = load(opts.lit/'rendered.json')[::2], load(opts.passes/'material/materials.json'), load(opts.passes/'asm/assemblies.json')
    leaves = [i for i, r in enumerate(table) if r and r['name'].startswith(('leaf', 'needle'))]
    asphalt = next(i for i, r in enumerate(table) if r and r['name'] == 'asphalt')
    paved = [i for i, n in enumerate(names) if n and str(n).startswith(GROUNDS)]
    with ProcessPoolExecutor(opts.jobs) as pool:
        found = list(pool.map(look, [(opts.passes, opts.lit, v, leaves, (asphalt, paved)) for v in views], chunksize=2))
    apart, main_leaf = collections.defaultdict(list), collections.defaultdict(collections.Counter)
    for plant, count, photo, render, leaf in (row for rows in found if rows for row in rows):
        if count >= LEAST:
            apart[str(names[plant])].append(ratios(photo)-ratios(render))
            main_leaf[str(names[plant])][table[leaf]['name'].removesuffix('_new')] += 1
    kind = {n: c.most_common(1)[0][0] for n, c in main_leaf.items()}
    middle = {k: np.median(np.concatenate([apart[n] for n in apart if kind[n] == k]), 0) for k in set(kind.values())}
    at, rows = places(), []
    for n, k in kind.items():
        if k in SPREAD and n in at and len(apart[n]) >= VIEWS:
            light, red, blue = np.median(apart[n], 0)-middle[k]
            sure = len(apart[n])/(len(apart[n])+1)
            # The node group changes blue twice as much as red: the best single hue value for both.
            shift = .5*sure*light, .6*sure*(red+2*blue)/5
            rows.append([k, *(round(v, 2) for v in at[n]), *(round(float(np.clip(v, -m, m)), 4) for v, m in zip(shift, MOST))])
    write_tint(SPREAD, sorted(rows), opts.output)
    print(len(rows), 'plants measured; scatter of brightness and hue', np.std([r[3:] for r in rows], 0).round(3))


if __name__ == '__main__':
    main()
