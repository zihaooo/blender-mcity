"""Diagnostic projection of surveyed curves on the native S-iter photos.

This measures distance to nearby photo edges. Texture, shadows and occlusion
can all break the correspondence. It is not a rendered evaluation.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import shutil
import argparse
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial import cKDTree

from mcity import ROOT, WORK
from mcity.camera import view_files, view_camera, project
from mcity.review import instant, instants, stem


def boundary_samples(path):
    """Sample all tessellated surface and paint boundaries every 5 cm."""
    m = dict(np.load(path))
    tri = m['tri']
    edges = np.vstack([tri[:, [i, (i+1)%3]] for i in range(3)])
    edges.sort(axis=1)
    order = np.lexsort(edges.T)
    paired = np.flatnonzero((np.diff(edges[order], axis=0) == 0).all(axis=1))
    a = order[paired] % len(tri)
    b = order[paired+1] % len(tri)
    names = m['names'][m['ids']]
    terrain = np.isin(names, ['grass', 'gravel', 'island', 'curb', 'curb_drop']) | np.char.startswith(names,'sidewalk')
    use = (terrain[a] != terrain[b]) | (m['paint_ids'][a] != m['paint_ids'][b])
    use |= ((names[a] == 'gravel') & (names[b] == 'grass') |
            (names[b] == 'gravel') & (names[a] == 'grass') |
            ((names[a] == 'pad_concrete') != (names[b] == 'pad_concrete')))
    segments = m['xyz'][edges[order[paired[use]]]]
    paint = (m['paint_ids'][a[use]] != m['paint_ids'][b[use]])
    segments[paint, :, 2] += .01
    lengths = np.linalg.norm(segments[:, 1]-segments[:, 0], axis=1)
    n = np.ceil(lengths/.05).astype(int)
    fraction = ((np.arange(n.sum()) - np.repeat(n.cumsum()-n, n))+.5)/np.repeat(n, n)
    points = np.repeat(segments[:, 0], n, axis=0)
    points += np.repeat(segments[:, 1]-segments[:, 0], n, axis=0)*fraction[:, None]
    return points, np.repeat(paint, n)


def check(view):
    cam = view['cam']
    path, mask, sky = view_files(view)
    photo = cv2.imread(str(path))
    valid = mask == 0
    if sky is not None:
        valid &= cv2.imread(str(sky), 0) == 0
    pose = np.asarray(view['pose'])
    nearby = np.array(TREE.query_ball_point(pose[:2, 3], 30), dtype=int)
    # Cull rays behind the camera before evaluating the nonlinear lens.
    depth = (POINTS[nearby] - pose[:3, 3]) @ pose[:3, 2]
    # Include close sides of the vehicle in inspection images. Keep the
    # original 4 m cut for metrics, so the fixed 615 views stay comparable.
    nearby = nearby[depth > 1.3]
    uv, _ = project(POINTS[nearby], pose, cam, view_camera(view))
    u, v = np.rint(uv).astype(int).T
    inside = (u >= 0) & (v >= 0) & (u < 1920) & (v < 1200)
    ok = np.flatnonzero(inside)
    idx = ok[valid[v[ok], u[ok]]]
    visible = nearby[idx]
    score = (POINTS[visible]-pose[:3,3]) @ pose[:3,2] > 4
    x, y, pt = u[idx], v[idx], visible[score]
    edges = cv2.Canny(cv2.GaussianBlur(cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY), (5,5), 1),
                      40, 95, L2gradient=True)
    edges[~valid] = 0
    d = cv2.distanceTransform(255-edges, cv2.DIST_L2, 5)[y[score], x[score]]
    photo[mask != 0] = 0
    annotated = photo.copy()
    for is_paint, color in [(False, (0,210,255)), (True, (255,230,0))]:
        chosen = PAINT[visible] == is_paint
        for xx, yy in zip(x[chosen], y[chosen]):
            cv2.circle(annotated, (xx,yy), 2, color, -1, cv2.LINE_AA)
    pair = cv2.resize(np.hstack([photo, annotated]), (1280,400), interpolation=cv2.INTER_AREA)
    cv2.putText(pair, f"{instant(view)} cam{cam}", (12,28), 0, .7, (0,0,0), 4)
    cv2.putText(pair, f"{instant(view)} cam{cam}", (12,28), 0, .7, (255,255,255), 1, cv2.LINE_AA)
    return pair, pt, d


def main():
    global POINTS, PAINT, TREE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run')
    parser.add_argument('--sample', type=Path, default=WORK/'review.json')
    parser.add_argument('--site', type=Path, default=WORK/'site.npz')
    args = parser.parse_args()
    out = ROOT/'eval/stage1'/args.run
    out.mkdir(exist_ok=True, parents=True)
    sample = json.loads(args.sample.read_text())
    groups = instants(sample)
    cv2.setNumThreads(1)
    POINTS, PAINT = boundary_samples(args.site)
    TREE = cKDTree(POINTS[:, :2])
    shutil.copyfile(args.sample, out/'s_iter.json')
    sources = [*ROOT.glob('scripts/*.py'), *ROOT.glob('src/mcity/*.py'),
               *ROOT.glob('layout/**/*.json'), *ROOT.glob('components/**/*.py'), args.site.resolve()]
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    (out/'versions.json').write_text(json.dumps(hashes, indent=2))
    errors, sheets, stats = [], [], []
    with ThreadPoolExecutor(max_workers=10) as pool:
        for view, (pair, pt, d) in zip(sample, pool.map(check, sample)):
            sheets.append(pair)
            errors.append(np.c_[pt, d])
            stats.append([view['g'], view['cam'], len(pt), float(np.median(d)) if len(d) else None, stem(view)])
            if len(sheets) == len(groups[instant(view)]):
                if not cv2.imwrite(str(out/(instant(view)+'.jpg')), np.vstack(sheets)):
                    raise IOError(instant(view))
                sheets.clear()
    (out/'per_view.json').write_text(json.dumps(stats))
    points, distances = np.vstack(errors).T
    points = points.astype(int)
    np.savez(out/'observations.npz', xy=POINTS[points, :2], d=distances, paint=PAINT[points])
    for paint in (False, True):
        d = distances[PAINT[points] == paint]
        print('Paint' if paint else 'Pavement edge', 'samples', len(d),
              'P50/P90 px', np.percentile(d, [50,90]), 'within 10px', np.mean(d <= 10))
    print('Sheets', len(groups), 'views with boundary samples', sum(s[2]>0 for s in stats))


if __name__ == '__main__':
    main()
