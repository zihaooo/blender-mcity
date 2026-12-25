"""Height of the grass beside the roads, as a correction to the fitted ground.

The ground fit follows the driven lanes and bridges the blocks between them, so drainage
hollows and banks are missing. This reads the lowest dense layer of the SfM points of both
drives in each cell and the foot of the measured fences, and fits a smooth correction. It
is zero on roads, curbs, walks and wide gravel and within MARGIN of them, so these never
move; a narrow shoulder tilts with the verge.

.venv/bin/python scripts/measure/terrain_grade.py            writes layout/fitted/terrain_grade.json
"""
import argparse
import json

import numpy as np
import shapely as sh
from scipy import sparse
from scipy.interpolate import RegularGridInterpolator

from mcity import BACKBONE, ROOT, n24
from mcity.ground import X, Y, observations, regularizer, surface

CELL, MARGIN, FULL = 1.5, 1.45, 3.4    # metres; MARGIN exceeds the diagonal of the stored grid
FACE = 2.41                            # fence top rail above the ground at its foot


def low_layer(points, ground, cell=CELL, least=10):
    """Median of the lowest dense 25 cm of points in each cell, as a difference to the ground."""
    d = points[:, 2]-ground(points[:, :2])
    near = np.abs(d) < 1.8
    points, d = points[near], d[near]
    key = np.floor(points[:, :2]/cell).astype(int)
    order = np.lexsort((d, key[:, 1], key[:, 0]))
    key, d, points = key[order], d[order], points[order]
    first = np.flatnonzero(np.r_[True, (np.diff(key, axis=0) != 0).any(axis=1)])
    out = []
    for a, b in zip(first, np.r_[first[1:], len(d)]):
        if b-a < least:
            continue
        q = d[a:b]
        inside = np.searchsorted(q, q+.25)-np.arange(len(q))       # points in the 25 cm above each one
        j = np.flatnonzero(inside >= min(inside.max(), max(least*.6, .3*inside.max())))[0]
        w = slice(j, j+inside[j])
        out.append((*np.median(points[a:b][w, :2], axis=0), np.median(q[w]), inside[j]))
    return np.array(out)


def structures(site, fences):
    """Plan of upright things whose lower points could pass for ground."""
    def line(points, r):
        return sh.LineString(np.asarray(points, float)[:, :2]).buffer(r)
    parts = [line(v, 1.) for v in site['guardrails']+site['barriers']]
    parts += [line(v[:2], 2.) for v in site['facades']]
    parts += [line(v['posts'], .9) for k, v in fences.items() if k != 'frame']
    parts += [sh.Point(site[k][:2]).buffer(r) for k, r in (('pavilion', 5), ('container_shed', 5), ('water_tower', 9), ('bus_stop', 3))]
    parts += [line(site['tunnel'], 5)]
    return sh.union_all(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--output', default=ROOT/'layout/fitted/terrain_grade.json')
    opts = parser.parse_args()
    from components.roads.surface.layout import surfaces
    layers = surfaces()
    wide = layers['gravel'].buffer(-1.3).buffer(1.35)
    paved = sh.union_all([*(v for k, v in layers.items() if k not in ('grass', 'gravel', 'mulch', 'bare_earth')), wide])
    ground = surface(terrain=False)
    site = json.loads((ROOT/'layout/placements/site.json').read_text())
    fences = json.loads((ROOT/'layout/placements/fences.json').read_text())
    masks = structures(site, fences)

    rows = []
    july = np.load(BACKBONE/'sfm_backbone.npz')['xyz']
    november = n24.transform(np.load(n24.SFM/'sfm_backbone.npz')['xyz'], n24.july_from_n24())
    for points, trust in ((july, .6), (november, 1.)):        # the November grass was short
        points = points[((points > [X[1], Y[1], -9]) & (points < [X[-2], Y[-2], 18])).all(axis=1)]
        low = low_layer(points, ground)
        rows.append(np.c_[low[:, :3], trust*np.minimum(low[:, 3], 60)/60])
    low = np.vstack(rows)
    shapes = sh.points(low[:, :2])
    keep = (sh.distance(shapes, paved) > .5) & (sh.distance(shapes, masks) > 0)
    low = low[keep]
    foot = np.vstack([np.array(v['posts'], float) for k, v in fences.items() if k != 'frame'])
    foot = np.c_[foot[:, :2], foot[:, 2]-FACE-ground(foot[:, :2]), np.full(len(foot), 1.5)]
    print(len(low), 'cells beside the pavement,', len(foot), 'fence posts')

    grid = np.stack(np.meshgrid(X, Y), axis=-1).reshape(-1, 2)
    zero = grid[sh.distance(sh.points(grid), paved) < 1.]
    a, b, c = (observations(p) for p in (low[:, :2], foot[:, :2], zero))
    reg = regularizer()+.01*sparse.eye(len(grid))              # far from any evidence it returns to zero
    z = np.zeros(len(grid))
    for spread, slack in ((.5, 1.5), (.3, 1.), (.2, .6), (.15, .35), (.15, .35)):
        up = low[:, 2]-a @ z
        w = low[:, 3]/(1+(np.maximum(up, 0)/spread)**4+(np.maximum(-up, 0)/.5)**4)
        side = foot[:, 2]-b @ z
        v = foot[:, 3]/(1+(side/slack)**4)
        lhs = .12*reg+a.T @ sparse.diags(w) @ a+b.T @ sparse.diags(v) @ b+20*c.T @ c
        z = sparse.linalg.spsolve(lhs.tocsc(), a.T @ (w*low[:, 2])+b.T @ (v*foot[:, 2]))
    x, y = np.arange(-78, 229), np.arange(-78, 409)
    at = np.stack(np.meshgrid(x, y), axis=-1).astype(float)
    field = RegularGridInterpolator((Y, X), z.reshape(len(Y), len(X)))(at[..., ::-1])
    t = np.clip((sh.distance(sh.points(at), paved)-MARGIN)/(FULL-MARGIN), 0, 1)
    field *= t*t*(3-2*t)
    field[np.abs(field) < .02] = 0
    before = np.abs(low[:, 2])
    after = np.abs(low[:, 2]-RegularGridInterpolator((y, x), field)(low[:, 1::-1]))
    print('Difference to the low layer, P50/P80 before and after:', np.percentile(before, [50, 80]).round(3), np.percentile(after, [50, 80]).round(3))
    print('Correction', field.min().round(2), 'to', field.max().round(2), 'm; area over 10 cm', int((np.abs(field) > .1).sum()), 'm2')
    spans = []
    for r, line in zip(y, np.round(field*100).astype(int)):
        used = np.flatnonzero(line)
        for part in np.split(used, np.flatnonzero(np.diff(used) > 4)+1) if len(used) else []:
            spans.append([int(x[part[0]]), int(r), line[part[0]:part[-1]+1].tolist()])
    text = ['{', '  "frame": "MAP metres. Correction in centimetres on a 1 m grid beside the pavement: x of the first value, y, values eastward.",',
            f'  "x": [{x[0]}, {x[-1]}], "y": [{y[0]}, {y[-1]}],', '  "rows": [']
    text += ['    '+json.dumps(s, separators=(',', ':'))+(',' if i < len(spans)-1 else '') for i, s in enumerate(spans)]
    with open(opts.output, 'w') as f:
        f.write('\n'.join(text+['  ]', '}'])+'\n')


if __name__ == '__main__':
    main()
