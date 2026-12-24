"""Draw random boundary samples as flattened ground patches with a ruler, to check them by eye.

Each tile shows one sample from two instants: the photograph on top, the model's materials
below, both seen from straight above. The model's boundary is at 0 and the road (or the
inside of the paint) is on the left. The matcher's own answer is not shown.

Read the sheet, add a column by_eye_cm to its .csv (photo minus model, positive to the
right; 'absent' if the photo has no such edge within reach; empty if it cannot be told),
then run again with --readings to save the true edges as map coordinates. Later scene
versions are scored against those points, so do not use them to correct the layout.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np

from mcity.camera import view_files
from mcity.ground import surface
from position_lines import SHARED, labels, load, prepare_grids, project

COLOUR = dict(asphalt=(105, 100, 95), pad=(105, 100, 95), lane=(105, 100, 95), blue=(190, 120, 50), concrete=(200, 215, 225),
              curb=(235, 170, 235), tactile=(70, 70, 210), gravel=(90, 160, 200), grass=(60, 140, 60), white=(255, 255, 255),
              yellow=(0, 215, 255), logo=(0, 215, 255))
S = np.arange(-1.5, 1.5, .01)
A = np.arange(-.45, .45, .01)


def tile(job):
    number, i = job
    data, views, folder, table, dz = (SHARED[k] for k in ('data', 'views', 'folder', 'table', 'dz'))
    x, n = data['xyz'][i], data['normal'][i]
    along = np.array([-n[1], n[0]])
    flat = x[:2]+n*S[None, :, None]+along*A[:, None, None]
    ground = np.concatenate([flat, np.broadcast_to(x[2]+dz[number][None, :, None], (*flat.shape[:2], 1))], axis=2)
    found = []
    for view in views:
        pose = np.array(view['pose'])
        d = np.linalg.norm(x-pose[:3, 3])
        if not 2.5 < d < 20:
            continue
        uv, z = project(ground.reshape(-1, 3), pose, view)
        if z.min() < 1 or not ((uv > 4) & (uv < [1915, 1195])).all():
            continue
        uv = uv.reshape(*ground.shape[:2], 2)
        size = np.linalg.norm(uv[45, -1]-uv[45, 0])/3
        if size > 20 and view_files(view)[1][int(uv[45, 150, 1]), int(uv[45, 150, 0])] == 0:
            found.append((-size, view, uv.astype('f')))
    found.sort(key=lambda f: f[0])
    pick = found[:1]+[f for f in found[1:] if abs(f[1]['g']-found[0][1]['g']) > 3][:1]
    out = []
    for _, view, uv in pick:
        photo = cv2.remap(cv2.imread(str(view_files(view)[0])), uv, None, cv2.INTER_CUBIC)
        mat = cv2.remap(labels(folder/'material', view), uv, None, cv2.INTER_NEAREST)
        model = np.array([COLOUR.get(table[k], (0, 0, 0)) if k else (0, 0, 0) for k in range(len(table))], 'u1')[mat][25:55]
        photo = cv2.resize(photo, (480, 144), interpolation=cv2.INTER_CUBIC)
        model = cv2.resize(model, (480, 26), interpolation=cv2.INTER_NEAREST)
        rule = np.full((16, 480, 3), 255, 'u1')
        for cm in range(-150, 151, 10):
            at = min(int((cm+150)*1.6), 479)
            cv2.line(rule, (at, 0), (at, 14 if cm % 50 == 0 else 6), (0, 0, 0) if cm else (255, 0, 255), 3 if cm == 0 else 1)
        cv2.line(photo, (240, 0), (240, 10), (255, 0, 255), 2)
        cv2.line(photo, (240, 133), (240, 143), (255, 0, 255), 2)
        out.append(np.vstack([photo, rule, model]))
    while len(out) < 2:
        out.append(np.zeros((186, 480, 3), 'u1'))
    out = np.hstack(out)
    for col, w in (((0, 0, 0), 4), ((0, 255, 255), 1)):
        cv2.putText(out, f"{number} {data['kind'][i]}", (4, 17), 0, .52, col, w)
    return np.pad(out, ((0, 5), (0, 5), (0, 0)))


def reference(opts):
    """True edge positions in the map frame from the readings."""
    data = dict(np.load(opts.lines))
    rows = []
    for path in opts.readings:
        with path.open() as file:
            for r in csv.DictReader(file):
                if r['by_eye_cm'] == '':
                    continue
                i = int(r['sample'])
                gone = r['by_eye_cm'] == 'absent'
                xy = data['xyz'][i, :2]+data['normal'][i]*(0 if gone else float(r['by_eye_cm'])/100)
                rows.append(dict(kind=str(data['kind'][i]), pair=str(data['owner'][i]).split()[1], absent=gone,
                                 xy=xy.round(3).tolist(), normal=data['normal'][i].round(4).tolist()))
    opts.output.write_text('[\n'+',\n'.join(json.dumps(r) for r in rows)+'\n]\n')
    print(len(rows), 'reference points')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--passes', type=Path)
    ap.add_argument('--lines', type=Path, required=True)
    ap.add_argument('--kinds', nargs='+')
    ap.add_argument('--readings', type=Path, nargs='+', help='Sheets already read: write the reference points instead')
    ap.add_argument('--count', type=int, default=40)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--output', type=Path, required=True, help='Sheet to write, with its key beside it as .csv; or the reference file')
    ap.add_argument('--jobs', type=int, default=8)
    opts = ap.parse_args()
    if opts.readings:
        return reference(opts)
    if not opts.passes or not opts.kinds:
        ap.error('--passes and --kinds are needed to draw a sheet')
    cv2.setNumThreads(1)
    data = dict(np.load(opts.lines))
    views = load(opts.passes/'material/rendered.json')
    prepare_grids(views)
    use = np.flatnonzero(np.isin(data['kind'], opts.kinds) & data['seen'] & ~data['end'] & (data['views'] >= 2))
    pick = np.random.default_rng(opts.seed).choice(use, opts.count, replace=False, p=data['length'][use]/data['length'][use].sum())
    height = surface()
    xy = data['xyz'][pick, None, :2]+data['normal'][pick, None]*S[:, None]
    table = load(opts.passes/'material/materials.json')
    table = [m['name'] if m else '' for m in table]
    SHARED.update(data=data, views=views, folder=opts.passes, table=table, dz=height(xy)-height(data['xyz'][pick, :2])[:, None])
    with ProcessPoolExecutor(opts.jobs, mp_context=get_context('fork')) as ex:
        tiles = list(ex.map(tile, enumerate(pick)))
    tiles += [np.zeros_like(tiles[0])]*(len(tiles) % 2)
    cv2.imwrite(str(opts.output), np.vstack([np.hstack(tiles[k:k+2]) for k in range(0, len(tiles), 2)]), [1, 90])
    with opts.output.with_suffix('.csv').open('w', newline='') as file:
        w = csv.writer(file)
        w.writerow(['number', 'sample', 'kind', 'x', 'y', 'matched', 'shift_cm', 'score', 'rival'])
        for k, i in enumerate(pick):
            w.writerow([k, i, data['kind'][i], *data['xyz'][i, :2].round(1), data['matched'][i], round(float(data['shift'][i])*100),
                        round(float(data['score'][i]), 2), round(float(data['rival'][i]), 2)])


if __name__ == '__main__':
    main()
