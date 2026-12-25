"""Lay covers, cracks, joints and stains on the ground mesh and write work/covers.json and work/road_details.npz for Blender. Run after
scripts/build/mesh.py."""
import argparse
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT)]


def main():
    from components.road.cover import shapes as cover
    from components.road.detail.crack import shapes as crack
    from components.road.detail.dirt import shapes as stain
    from components.road.detail.joint import shapes as joint
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'work/road_details.npz')
    parser.add_argument('--only', nargs='*', help='cover, crack, joint, stain; the others are kept as they are in the file')
    opts = parser.parse_args()
    if not opts.only or 'cover' in opts.only:   # first: the other kinds leave the covers free
        cover.write()
    out = {}
    if opts.only and opts.output.exists():
        with np.load(opts.output) as old:
            out = {k: old[k] for k in old if k.split('/')[0] not in opts.only}
    for kind, module in (('crack', crack), ('joint', joint), ('stain', stain)):
        if opts.only and kind not in opts.only:
            continue
        total = 0
        for number, mat, points, uv in module.sheets():
            out[f'{kind}/{number:03}/{mat}/points'] = np.round(points, 5)
            out[f'{kind}/{number:03}/{mat}/uv'] = uv.astype('f4')
            total += len(points)
        print(kind, total, 'triangles')
    np.savez_compressed(opts.output, **out)


if __name__ == '__main__':
    main()
