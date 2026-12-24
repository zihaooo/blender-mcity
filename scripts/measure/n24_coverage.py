"""Map facility coverage in the shared frame. Validate all N24 timestamps and R3 poses."""
import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
from scipy.spatial import cKDTree

from mcity import BACKBONE, n24
from mcity.layout import surfaces


def audit():
    g, poses = n24.poses(False)
    keys, selected = n24.poses()
    np.testing.assert_array_equal(g, np.arange(len(n24.frames())))
    np.testing.assert_array_equal(keys, [i for i, f in enumerate(n24.frames()) if int(f['backbone'])])
    assert np.max(np.linalg.norm(poses[keys, :3, 3]-selected[:, :3, 3], axis=1)) < .01
    result = {}
    for c in n24.CAMS:
        transform = n24.cam0_from_camera(c)
        np.testing.assert_allclose(transform[:3, :3].T @ transform[:3, :3], np.eye(3), atol=1e-10)
        files = [n24.photo(i, c) for i in g]
        assert len(set(files)) == len(files) and all(path.is_file() for path in files)
        diffs = [abs(int(p.stem)-int(row['stamp_ns'])) for p, row in zip(files, n24.frames())]
        result[c] = dict(images=len(files), max_offset_ns=max(diffs))
    return poses[:, :2, 3], result


def main(out):
    out.mkdir(exist_ok=True, parents=True)
    november, timing = audit()
    july = np.load(BACKBONE/'sfm_full.npz')['world_from_cam0'][:, :2, 3]
    # Red boxes measured from the Dec 21 annotation on layout12/reference.jpg.
    boxes = [[168.63,267.89,11.64,11.8],[150.13,226.84,16.65,16.32],
             [152.40,127.69,26.99,53.01],[-10.66,46.88,24.08,24.89],[82.67,19.90,37.82,32.65]]
    weak = [[-30,75],[-50,200],[130,50],[155,250],[85,35],[65,265]]
    targets = np.vstack((np.array(boxes)[:, :2], weak))
    routes = (july, november)
    track = np.concatenate(routes)
    distances, ids = cKDTree(track).query(targets)
    data = dict(sync=timing, boxes=boxes, layout12_weak_xy=weak,
                positions=len(track), nearest_m=distances.round(2).tolist(),
                nearest_frame=[f'g{i:05}' if i < len(july) else f'n24_g{i-len(july):05}' for i in ids])
    fig, ax = plt.subplots(figsize=(7,10), layout='constrained')
    model = surfaces()
    for region in ('segment','gravel','island'):
        boundary = model[region].boundary
        for geom in getattr(boundary, 'geoms', [boundary]):
            ax.plot(*geom.xy, lw=.57, color='#9ca9b5')
    for route in routes:
        ax.plot(*route.T, lw=.96, color='#156196')
    for i, (x,y,w,h) in enumerate(boxes, 1):
        ax.add_patch(Rectangle((x-w/2, y-h/2), w,h, ec='#992750', fc='none', lw=1.4))
        ax.text(x+w/2+2, y+h/2, str(i), color='#992750', weight='bold')
    ax.scatter(*np.array(weak).T, s=55, facecolors='white', edgecolors='#172434', marker='D', zorder=4)
    ax.set(aspect='equal', xlim=(-58,207), ylim=(-46,370), xlabel='East (m)', ylabel='North (m)')
    ax.set_title(f'Mcity    /    Camera coverage    ·    {len(track):,} positions', loc='left', pad=12)
    ax.spines[['top','right']].set_visible(False)
    fig.supxlabel('Boxes mark the five review areas. Diamonds mark the six earlier weak cells.', fontsize=10)
    fig.savefig(out/'coverage.png', dpi=165)
    (out/'coverage.json').write_text(json.dumps(data, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    main(parser.parse_args().output)
