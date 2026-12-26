"""Colour of the grass in the July photos, laid out on the map. Writes layout/fitted/lawn_colour.npz.

.venv/bin/python scripts/measure/lawn_colour.py --passes eval/stage1/evaluation_vNN/passes/materials

rgb    10 cm cells, linear: the sunlit lawn, each photo scaled by its own sunlit asphalt, near photos counting more
spots  5 cm cells: how much redder a spot is than the lawn within a few metres (worn and dry spots)
mask   5 cm cells: lawn
--passes holds the material and sun passes of a scored scene (scripts/score/evaluate_stage1.py), which tell where a photo
shows sunlit lawn and asphalt. Only training instants are read. For scripts/build/lawn.py and scripts/build/tall_grass.py.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from multiprocessing import get_context
from pathlib import Path
import sys

import cv2
import numpy as np

from mcity import BACKBONE, FITTED, ROOT, WORK
from mcity.camera import project, render_to_photo, view_camera, view_files
from mcity.review import stem

from mcity.passes import labels

X0, Y0, X1, Y1 = -45., -45., 200., 375.
CODE = np.arange(256)/255
LINEAR = np.where(CODE <= .04045, CODE/12.92, ((CODE+.055)/1.055)**2.4).astype('f4')
ASPHALT = np.array([.1981, .1651, .1441])     # the model's asphalt, 7b716a
REACH, NEAR = 24., 16.                        # metres from the camera, for the colour and for the spots
SHARED = {}


def lawn_mask(step):
    site = np.load(WORK/'site.npz', allow_pickle=True)
    grass = site['names'][site['ids']].astype(str) == 'grass'
    mask = np.zeros((round((Y1-Y0)/step), round((X1-X0)/step)), 'u1')
    corner = np.round((site['xyz'][site['tri']][:, :, :2]-[X0, Y0])/step*16-8).astype('i4')
    for value, some in ((1, grass), (0, ~grass)):          # paving lies on the lawn
        for c in corner[some]:
            cv2.fillConvexPoly(mask, c, value, shift=4)
    return mask


def height(x, y):
    grid = SHARED['ground']
    out = [cv2.remap(grid, ((a+75)*4).astype('f4')[None], ((b+48)*4).astype('f4')[None], cv2.INTER_LINEAR)[0]
           for a, b in zip(np.array_split(x, len(x)//30000+1), np.array_split(y, len(y)//30000+1))]
    return np.concatenate(out)


def tone(view):
    """Lawn cells that one photo shows in the sun, their colour and weight."""
    xyz, passes, table = (SHARED[k] for k in ('xyz', 'passes', 'table'))
    pose = np.array(view['pose'])
    path, hood, _ = view_files(view)
    photo = LINEAR[cv2.imread(str(path))[:, :, ::-1]]
    kind = labels(passes/'material', view)
    sun = render_to_photo(cv2.imread(str(passes/'sun'/(stem(view)+'.png'))), view['cam'], view_camera(view))[:, :, 0]
    kernel = np.ones((9, 9), 'u1')
    lit = (cv2.erode(sun, kernel) > 40) & (hood == 0) & (photo.max(2) < .95)
    road, lawn = (lit & (cv2.erode((kind == table.index(k)).astype('u1'), kernel) > 0) for k in ('asphalt', 'grass'))
    if road.sum() < 4000:
        return None
    white = np.median(photo[road], 0)
    d = xyz-pose[:3, 3]
    r = np.hypot(d[:, 0], d[:, 1])
    near = np.flatnonzero((r < REACH) & (d @ pose[:3, 2] > 1.5))
    uv = np.rint(project(xyz[near], pose, view['cam'], view_camera(view))[0]).astype(int)
    ok = ((uv >= 4) & (uv < [1916, 1196])).all(1)
    near, uv = near[ok], uv[ok]
    ok = lawn[uv[:, 1], uv[:, 0]]
    near, uv = near[ok], uv[ok]
    return near, (cv2.blur(photo, (3, 3))[uv[:, 1], uv[:, 0]]/white*ASPHALT).astype('f4'), (6/np.maximum(r[near], 3))**2


def redness(view):
    """One photo unrolled on the ground: log(red/green) less its mean over a few metres."""
    mask, s = SHARED['mask'], .05
    pose = np.array(view['pose'])
    cx, cy = pose[:2, 3]
    i, j, n = int((cx-NEAR-X0)/s), int((cy-NEAR-Y0)/s), int(2*NEAR/s)
    a, b = max(i, 0), max(j, 0)
    part = mask[b:min(j+n, mask.shape[0]), a:min(i+n, mask.shape[1])]
    if part.sum() < 8000:
        return None
    x, y = np.meshgrid(X0+(np.arange(a, a+part.shape[1])+.5)*s, Y0+(np.arange(b, b+part.shape[0])+.5)*s)
    r, ahead = np.hypot(x-cx, y-cy), (x-cx)*pose[0, 2]+(y-cy)*pose[1, 2]
    use = (part > 0) & (r < NEAR) & (ahead > .55*r) & (ahead > 2)
    if use.sum() < 8000:
        return None
    uv = project(np.c_[x[use], y[use], height(x[use], y[use])].astype('f8'), pose, view['cam'])[0].astype('f4')
    path = BACKBONE/f"images/cam{view['cam']}/{view['g']:05}.png"
    photo = cv2.imread(str(path)).astype('f4')
    if view['cam'] in (0, 5):
        photo[cv2.imread(str(path.resolve().parents[1]/f"ego_masks/{view['cam']}.png"), 0) > 0] = np.nan
    got = np.concatenate([cv2.remap(photo, q[None, :, 0], q[None, :, 1], cv2.INTER_LINEAR, borderValue=(np.nan,)*3)[0]
                          for q in np.array_split(uv, len(uv)//30000+1)])
    value, ok = np.zeros(part.shape, 'f4'), np.zeros(part.shape, 'f4')
    red = np.log(np.maximum(got[:, 2], 1)/np.maximum(got[:, 1], 1))
    good = np.isfinite(red) & (got.max(1) < 245) & (got[:, 1] > 12)
    value[use], ok[use] = np.where(good, red, 0), good
    blur = lambda z, width: cv2.GaussianBlur(z, (0, 0), width)
    value = blur(value, 3)/np.maximum(blur(ok, 3), .2)
    value = np.clip(value-blur(value*ok, 50)/np.maximum(blur(ok, 50), .05), -.4, .4)*ok
    weight = ok*(5/np.maximum(r, 4))**2
    return b, a, (value*weight).astype('f4'), weight.astype('f4')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--passes', type=Path, required=True)
    ap.add_argument('--output', type=Path, default=FITTED/'lawn_colour.npz')
    ap.add_argument('--jobs', type=int, default=8)
    opts = ap.parse_args()
    cv2.setNumThreads(1)
    opts.passes = opts.passes.resolve()
    wide, fine = lawn_mask(.1), lawn_mask(.05)
    j, i = np.nonzero(wide)
    x, y = X0+(i+.5)*.1, Y0+(j+.5)*.1
    SHARED.update(ground=np.load(WORK/'foundations.npy').astype('f4'), mask=fine, passes=opts.passes,
                  table=[r['name'] if r else '' for r in json.loads((opts.passes/'material/materials.json').read_text())])
    SHARED['xyz'] = np.c_[x, y, height(x, y)].astype('f8')
    total, mass = np.zeros((len(x), 3)), np.zeros(len(x))
    value, weight = np.zeros(fine.shape, 'f4'), np.zeros(fine.shape, 'f4')
    scored = [v for v in json.loads((opts.passes/'material/rendered.json').read_text()) if v.get('drive', 'fns') == 'fns']
    with ProcessPoolExecutor(opts.jobs, mp_context=get_context('fork')) as pool:
        tones, reds = pool.map(tone, scored, chunksize=8), pool.map(redness, json.loads((FITTED/'survey_views.json').read_text())[::2], chunksize=8)
        used = 0
        for got in filter(None, tones):
            k, rgb, w = got
            total[k] += np.log(np.maximum(rgb, .004))*w[:, None]
            mass[k] += w
            used += 1
        for b, a, v, w in filter(None, reds):
            value[b:b+v.shape[0], a:a+v.shape[1]] += v
            weight[b:b+v.shape[0], a:a+v.shape[1]] += w
    rgb, seen = np.full((*wide.shape, 3), np.nan, 'f4'), mass > 0
    rgb[j[seen], i[seen]] = np.exp(total[seen]/mass[seen, None])
    spots = np.where(weight > 0, value/np.maximum(weight, 1e-6), np.nan).astype('f2')
    np.savez_compressed(opts.output, rgb=rgb, spots=spots, mask=fine)
    print(f'{used} of {len(scored)} photos with enough sunlit asphalt; colour on {seen.mean():.0%} of the lawn, spots on {(weight > 0).sum()/fine.sum():.0%}')


if __name__ == '__main__':
    main()
