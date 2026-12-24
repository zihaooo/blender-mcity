"""Estimate a single metric, rigid N24 -> July MAP transform from two SfM surveys."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

from mcity import BACKBONE, ROOT
from mcity.n24 import ALIGNMENT, SFM, georeference, transform


def validation_tile(xy):
    # Reserve a checkerboard of 25 m tiles. Drop training sites near tile edges.
    tile = np.floor(xy / 25).astype(int)
    return (tile[:, 0] + 2*tile[:, 1]) % 4 == 0


def controls(xyz):
    good = ((xyz > [-47, -40, -7]) & (xyz < [201, 370, 20])).all(axis=1)
    xy = xyz[:, :2]
    train = ~validation_tile(xy) & (np.abs(xy % 25 - 12.5) < 12.1).all(axis=1)
    return xyz[good & train], xyz[good & validation_tile(xy)]


def column_alignment(path):
    """Fit the remaining horizontal offset and yaw using paired verticals."""
    rows = json.loads(path.read_text())['observations']
    assert len({name for name,*_ in rows}) == len(rows)
    x,y,east,north = np.array([row[1:] for row in rows]).T
    assert not validation_tile(np.c_[x,y]).any()
    assert np.all(abs(np.c_[x,y] % 25 - 12.5) < 12.1)

    def residual(v):
        c,s = np.cos(v[2]),np.sin(v[2])
        return np.r_[v[0]+(c-1)*x-s*y-east*.001, v[1]+s*x+(c-1)*y-north*.001]

    fit = least_squares(residual,[0.,0.,0.],loss='soft_l1',f_scale=.011)
    assert fit.success and abs(fit.x[2]) < .001 and np.linalg.norm(fit.x[:2]) < .15
    m = np.eye(4)
    m[:3,:3] = Rotation.from_euler('z',fit.x[2]).as_matrix()
    m[:2,3] = fit.x[:2]
    return m,dict(controls=len(rows),xy_yaw_rad=fit.x.tolist(),
                  median_abs_coordinate_mm=[float(1000*np.median(abs(residual(v))))
                                            for v in (np.zeros(3),fit.x)])


def register(columns=ROOT/'layout/registration_columns.json'):
    prior = georeference()
    fns = np.load(BACKBONE / 'sfm_backbone.npz')
    n24 = np.load(SFM / 'sfm_backbone.npz')
    p = fns['world_from_cam0'][:, :3, 3]
    q = transform(n24['world_from_cam0'][:, :3, 3], prior)
    dist, j = cKDTree(p[:, :2]).query(q[:, :2])
    close = (dist < .8) & ~validation_tile(q[:, :2]) & ~validation_tile(p[j, :2])
    # A vertical datum discrepancy survives the two supplied georeferences.
    # Same-path camera heights are only a seed, never the final constraint.
    seed = np.eye(4)
    seed[2, 3] = np.median((p[j] - q)[close, 2])
    a, check = controls(fns['xyz'])
    b, test = controls(transform(n24['xyz'], prior))
    tree = cKDTree(b)
    # Cap the influence of dense facades. Robustly tighten the correspondence
    # radius as the static features converge. Never estimate scale or local warps.
    ids = np.floor(a / 2).astype(int)
    _, k, n = np.unique(ids, axis=0, return_inverse=True, return_counts=True)
    balance = np.minimum(1., 45/n[k])
    corr = seed.copy()
    for width in [.11]*6 + [.072]*7 + [.05]*9:
        da, ja = tree.query(transform(a, np.linalg.inv(corr)), distance_upper_bound=3*width, workers=8)
        i = np.flatnonzero(da < 3*width)
        w = balance[i] / (1 + (da[i]/width)**2)**2
        w /= w.sum()
        x, y = b[ja[i]], a[i]
        u, v = w @ x, w @ y
        left, _, right = np.linalg.svd((w[:, None]*(y-v)).T @ (x-u))
        r = left @ right
        assert np.linalg.det(r) > .999999
        corr[:3, :3] = r
        corr[:3, 3] = v - r @ u
    print('Seed Z', seed[2, 3], 'fit', corr, 'angles deg',
          Rotation.from_matrix(corr[:3, :3]).as_rotvec(degrees=True))
    initial = corr
    adjustment, column_stats = column_alignment(columns)
    corr = adjustment @ initial
    result = dict(source='mcity_n24/sfm/backbone_r3', target='mcity_fns/sfm/backbone',
                  units='metres, column vectors, world_from_camera = july_from_n24 @ n24_from_camera',
                  georeference=prior.tolist(), july_from_n24=(corr @ prior).tolist())
    stats = dict(seed_z_m=float(seed[2, 3]), fit_points=len(a), test_points=len(check),
                 columns=column_stats)
    for name, mat in [('georeference', np.eye(4)), ('seed', seed), ('cloud',initial), ('registered', corr)]:
        distance, _ = cKDTree(transform(test, mat)).query(check, workers=8)
        stats[name] = dict(nearest_cm_p25_p50_p75=(100*np.percentile(distance, [25, 50, 75])).tolist(),
                           within_5cm=int((distance <= .05).sum()), within_10cm=int((distance <= .1).sum()))
        print(name, stats[name])
    assert stats['registered']['within_5cm'] > stats['seed']['within_5cm']
    return result, stats


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ALIGNMENT)
    parser.add_argument('--metrics', type=Path, required=True)
    parser.add_argument('--columns',type=Path,default=ROOT/'layout/registration_columns.json')
    args = parser.parse_args()
    result, stats = register(args.columns)
    args.metrics.parent.mkdir(exist_ok=True, parents=True)
    args.metrics.write_text(json.dumps(stats, indent=2) + '\n')
    args.output.write_text(json.dumps(result, indent=2) + '\n')
