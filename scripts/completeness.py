"""Completeness of a Stage 1 scene: how much of the photographed structure it explains.

The evidence is a fixed set of July SfM points, so that versions can be compared:
reprojection error up to 1 px, at least 4 images from up to 40 m with 4 degrees between
them, a depth uncertainty below 10 cm, 0.25 to 14 m above grade, within 12 m of the
pavement, no plants. Vehicles, trees and things beyond the site were removed by eye.
Each 25 cm voxel counts once. A point is explained by a model surface within 25 cm.

  evidence  Read the SfM model. Distances to the pavement come from the present layout,
            so the frozen file is the reference and not a new run.
  freeze    Join the points with the classes given by eye to the large gaps.
  score     Scene score, from the output of scripts/completeness_distance.py.
  gaps      Group what is still unexplained, largest first, with a map.
  sheet     Photo crops of the listed gaps, the unexplained points marked.

Gaps of the baseline too small to review one by one count with the share a random
sample found to be real (29 of 40). A voxel that the baseline explained and the new
scene does not is always a full gap.
"""
import argparse
import csv
import json
from pathlib import Path
import sys

import cv2
import numpy as np
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

sys.path[:0] = [str(Path(__file__).resolve().parents[1]/p) for p in ('src', 'scripts', '')]
VOXEL, NEAR = .25, .25
REAL, REAL_WITHOUT_FENCE = 29/40, 17/28


def evidence(opts):
    import pycolmap
    import shapely as sh
    from mcity import BACKBONE
    from mcity.ground import surface
    from mcity.layout import surfaces
    model = pycolmap.Reconstruction(BACKBONE/'refined')
    centre = {i.image_id: i.projection_center() for i in model.images.values()}
    view = {i.image_id: (int(i.name.split('/')[1][:5]), int(i.name[3])) for i in model.images.values()}
    X, Q, C, O = [], [], [], []
    for p in model.points3D.values():
        ids = sorted({e.image_id for e in p.track.elements})
        if p.error > 1 or len(ids) < 4:
            continue
        ray = np.array([centre[i] for i in ids])-p.xyz
        reach = np.linalg.norm(ray, axis=1)
        unit = ray/reach[:, None]
        turn = np.degrees(np.arccos(np.clip((unit@unit.T).min(), -1, 1)))
        if reach.min() > 40 or turn < 4:
            continue
        X.append(p.xyz)
        C.append(p.color)
        Q.append(reach.min()/1180/np.sin(np.radians(min(turn, 90))))
        near = np.argsort(reach)[:6]
        O.append([ids[k] for k in near]+[-1]*(6-len(near)))
    X, C = np.array(X), np.array(C)
    paved = sh.union_all([g for k, g in surfaces().items() if k not in ('grass', 'gravel', 'island', 'terrain')])
    sh.prepare(paved)
    tone = C.astype(float)
    green = (2*tone[:, 1]-tone[:, 0]-tone[:, 2])/np.maximum(tone.sum(1), 1) > .06
    _, near = cKDTree(X).query(X, k=20, distance_upper_bound=.6)
    ok = near < len(X)
    plant = np.where(ok, green[np.minimum(near, len(X)-1)], False).sum(1)/ok.sum(1) > .35
    np.savez_compressed(opts.output, xyz=X, sigma=np.array(Q), rgb=C, obs=np.array(O), plant=plant,
                        img=np.array([view.get(i, (-1, -1)) for i in range(max(view)+1)]),
                        h=X[:, 2]-surface()(X[:, :2]), site=sh.distance(paved, sh.points(X[:, :2])) < 12)
    print(len(X), 'points')


def freeze(opts):
    """classes: {class name: [cluster numbers]}; clusters: list with the point indices of each."""
    data = dict(np.load(opts.evidence))
    clusters, classes = json.loads(opts.clusters.read_text()), json.loads(opts.classes.read_text())
    z = dict(np.load(opts.baseline))
    near = np.char.startswith(z['names'], 'fence')[np.maximum(z['k'], 0)] & (z['k'] >= 0) & (z['d'] <= NEAR)
    label = np.full(len(data['xyz']), -1)
    for n, group in enumerate(classes.values()):
        for c in group:
            label[clusters[c]['idx']] = n
    np.savez_compressed(opts.output, **data, label=label, classes=np.array(list(classes)),
                        baseline=z['d'], near_fence=near)


class Evidence:
    def __init__(self, path):
        data = np.load(path)
        self.__dict__.update({k: data[k] for k in data.files})
        self.excluded = np.isin(self.label, np.flatnonzero(np.char.startswith(self.classes, 'EXCL')))
        self.fence = np.isin(self.label, np.flatnonzero(np.char.startswith(self.classes, 'fence')))
        self.kept = self.site & (self.h >= .25) & (self.h < 14) & (self.sigma < .10) & ~self.plant & ~self.excluded
        self.voxel = np.floor(self.xyz/VOXEL).astype(int)


def result(e, z, reach=NEAR, fence=True):
    d, keep, real = z['d'], e.kept.copy(), REAL
    if not fence:
        keep &= ~(e.fence | e.near_fence)      # frozen with the evidence, so every version keeps the same voxels
        real = REAL_WITHOUT_FENCE
    _, inv = np.unique(e.voxel[keep], axis=0, return_inverse=True)
    inv = inv.ravel()
    n = np.bincount(inv)
    hit = np.bincount(inv, d[keep] <= reach)/n
    small = np.bincount(inv, (e.label[keep] < 0) & (d[keep] > reach) & (e.baseline[keep] > reach))/n
    gaps = (1-hit-small).sum()+small.sum()*real
    return dict(score=round(100*hit.sum()/(hit.sum()+gaps), 1), voxels=len(n), raw=round(100*hit.mean(), 1),
                full_gaps=round((1-hit-small).sum()), small_gaps=round(small.sum()),
                lost=round((np.bincount(inv, (d[keep] > reach) & (e.baseline[keep] <= reach))/n).sum()))


def score(opts):
    e, z = Evidence(opts.evidence), dict(np.load(opts.distance))
    report = {opts.version: {'all': result(e, z)['score'], 'without_perimeter_fence': result(e, z, fence=False)['score'],
                             'detail': result(e, z), 'detail_without_fence': result(e, z, fence=False),
                             'at_10_cm': result(e, z, .10)['score'], 'at_50_cm': result(e, z, .50)['score']}}
    d, keep = z['d'], e.kept
    _, inv = np.unique(e.voxel[keep], axis=0, return_inverse=True)
    inv = inv.ravel()
    n = np.bincount(inv)
    for i, name in enumerate(e.classes):
        if not name.startswith('EXCL'):
            m = e.label[keep] == i
            left, all_ = np.bincount(inv, m & (d[keep] > NEAR))/n, np.bincount(inv, m)/n
            print(f'  {name:40} left {100*left.mean():5.2f}% of the evidence, was {100*all_.mean():5.2f}%')
    print(json.dumps(report, indent=1))
    if opts.output:
        opts.output.parent.mkdir(parents=True, exist_ok=True)
        opts.output.write_text(json.dumps({'evidence': __doc__.split('\n\n')[1].replace('\n', ' '), **report}, indent=1)+'\n')


def gaps(opts):
    e, z = Evidence(opts.evidence), dict(np.load(opts.distance))
    miss = np.flatnonzero(e.kept & (z['d'] > NEAR))
    p = e.xyz[miss]*[1, 1, .5]
    t = cKDTree(p)
    n, part = connected_components(t.sparse_distance_matrix(t, opts.join, output_type='coo_matrix'))
    rows = []
    for c in range(n):
        i = miss[part == c]
        near, cnt = np.unique(z['k'][i], return_counts=True)
        rows.append(dict(voxels=len(np.unique(e.voxel[i], axis=0)), xyz=np.median(e.xyz[i], 0).round(2).tolist(),
                         h=np.percentile(e.h[i], [2, 50, 98]).round(2).tolist(), extent=np.ptp(e.xyz[i], axis=0).round(1).tolist(),
                         distance=round(float(np.median(z['d'][i])), 2), rgb=np.median(e.rgb[i], 0).astype(int).tolist(),
                         label=str(e.classes[np.bincount(e.label[i]+1).argmax()-1]) if np.bincount(e.label[i]+1).argmax() else '',
                         lost=round(float((e.baseline[i] <= NEAR).mean()), 2),
                         near=str(z['names'][near[cnt.argmax()]]) if near[cnt.argmax()] >= 0 else '', idx=i.tolist()))
    rows.sort(key=lambda r: -r['voxels'])
    opts.output.mkdir(parents=True, exist_ok=True)
    (opts.output/'gaps.json').write_text(json.dumps(rows))
    total = sum(r['voxels'] for r in rows)
    with open(opts.output/'gaps.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['gap', 'voxels', 'east_m', 'north_m', 'up_m', 'low_m', 'high_m', 'distance_m', 'class', 'nearest'])
        for i, r in enumerate(rows):
            w.writerow([i, r['voxels'], *r['xyz'], r['h'][0], r['h'][2], r['distance'], r['label'], r['near']])
    for i, r in enumerate(rows[:opts.show]):
        print(i, r['voxels'], r['xyz'], 'h', r['h'], 'ext', r['extent'], 'd', r['distance'], r['rgb'], 'lost', r['lost'], r['label'][:22], r['near'])
    print(len(rows), 'gaps', total, 'voxels')
    scale, low = 5, np.array([-60, -55])
    im = np.full((435*scale, 255*scale, 3), 255, 'u1')
    for m, c, r in ((e.kept & (z['d'] <= NEAR), (150, 170, 60), 1), (e.kept & (z['d'] > NEAR), (40, 40, 215), 2)):
        for a in np.unique(np.rint((e.xyz[m][:, :2]-low)*scale).astype(int), axis=0):
            cv2.circle(im, tuple(int(v) for v in a), r, c, -1)
    im = np.ascontiguousarray(im[::-1])
    for i, r in enumerate(rows[:opts.show]):
        x, y = np.rint((np.array(r['xyz'][:2])-low)*scale).astype(int)
        cv2.putText(im, str(i), (int(x)+5, im.shape[0]-int(y)), 0, .5, (0, 0, 0), 1, cv2.LINE_AA)
    cv2.imwrite(str(opts.output/'gaps_map.png'), im)


def sheet(opts):
    from mcity import BACKBONE, WORK
    from mcity.camera import project
    e, rows = Evidence(opts.evidence), json.loads((opts.gaps/'gaps.json').read_text())
    views = {(v['g'], v['cam']): v for v in json.loads((WORK/'survey_views.json').read_text())}
    size, tiles = opts.size, []
    for n in opts.numbers:
        i = np.array(rows[n]['idx'])
        i = i[np.linalg.norm(e.xyz[i]-e.xyz[i][np.argmin(np.linalg.norm(e.xyz[i]-np.median(e.xyz[i], 0), axis=1))], axis=1) < opts.span]
        seen, count = np.unique(e.obs[i], return_counts=True)
        best = []
        for s, c in sorted(zip(seen, count), key=lambda a: -a[1]):
            key = tuple(int(v) for v in e.img[s]) if s >= 0 else None
            if key not in views:
                continue
            uv, depth = project(e.xyz[i], np.array(views[key]['pose']), key[1])
            ok = (depth > 1) & (uv > 0).all(1) & (uv < [1920, 1200]).all(1)
            if ok.sum() < .6*len(i) or any(abs(key[0]-b[0]) < 12 and key[1] == b[1] for b in best):
                continue
            best.append((*key, uv[ok], float(np.median(depth[ok]))))
            if len(best) == opts.views:
                break
        for g, cam, uv, depth in best:
            photo = cv2.imread(str(BACKBONE/f'images/cam{cam}/{g:05}.png'))
            r = int(np.clip(max(np.ptp(uv, axis=0).max()*.75, 1180*opts.margin/depth), 60, 900))
            x, y = np.rint((uv.min(0)+uv.max(0))/2).astype(int)
            pad = cv2.copyMakeBorder(photo, r, r, r, r, cv2.BORDER_CONSTANT)
            tile = cv2.resize(pad[y:y+2*r, x:x+2*r], (size, size), interpolation=cv2.INTER_AREA)
            for u in (uv-[x-r, y-r])*size/(2*r):
                cv2.circle(tile, tuple(int(v) for v in u), 2, (255, 0, 255), -1)
            cv2.putText(tile, f"{n}: {rows[n]['xyz'][0]:.1f},{rows[n]['xyz'][1]:.1f} h{rows[n]['h'][0]:.1f}-{rows[n]['h'][2]:.1f} g{g}c{cam} {depth:.0f}m",
                        (4, 14), 0, .45, (0, 255, 255), 1, cv2.LINE_AA)
            tiles.append(tile)
        tiles += [np.zeros((size, size, 3), 'u1')]*(opts.views-len(best))
    while len(tiles) % opts.columns:
        tiles.append(np.zeros((size, size, 3), 'u1'))
    cv2.imwrite(str(opts.output), np.vstack([np.hstack(tiles[i:i+opts.columns]) for i in range(0, len(tiles), opts.columns)]), [1, 90])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('evidence')
    p.add_argument('--output', type=Path, required=True)
    p = sub.add_parser('freeze')
    for name in ('evidence', 'clusters', 'classes', 'baseline', 'output'):
        p.add_argument('--'+name, type=Path, required=True)
    p = sub.add_parser('score')
    p.add_argument('--evidence', type=Path, required=True)
    p.add_argument('--distance', type=Path, required=True)
    p.add_argument('--version', required=True)
    p.add_argument('--output', type=Path)
    p = sub.add_parser('gaps')
    p.add_argument('--evidence', type=Path, required=True)
    p.add_argument('--distance', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True, help='folder')
    p.add_argument('--join', type=float, default=.7, help='largest step inside one gap, metres')
    p.add_argument('--show', type=int, default=80)
    p = sub.add_parser('sheet')
    p.add_argument('--evidence', type=Path, required=True)
    p.add_argument('--gaps', type=Path, required=True, help='folder written by gaps')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--numbers', type=int, nargs='+', required=True)
    p.add_argument('--views', type=int, default=2)
    p.add_argument('--size', type=int, default=380)
    p.add_argument('--columns', type=int, default=4)
    p.add_argument('--span', type=float, default=6)
    p.add_argument('--margin', type=float, default=1.4)
    opts = parser.parse_args()
    {'evidence': evidence, 'freeze': freeze, 'score': score, 'gaps': gaps, 'sheet': sheet}[opts.command](opts)


if __name__ == '__main__':
    main()
