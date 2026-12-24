"""Measure grade where the November vehicle covers gaps in the July drive."""
import json
import numpy as np
from scipy import sparse
from scipy.spatial import cKDTree

from mcity import ROOT, BACKBONE
from mcity.ground import X, Y, surface, regularizer, observations
from mcity import n24


def solve():
    # East gravel return, northeast ramp, southern pad, west splitter.
    boxes = [(128,88,174,164), (124,178,188,302), (48,-6,112,54), (-30,30,12,62)]
    ground = surface(include_n24=False)
    g, poses = n24.poses(False)
    track = poses[g % 10 != 0, :3, 3].copy()
    points = n24.transform(np.load(n24.SFM/'sfm_backbone.npz')['xyz'], n24.july_from_n24())
    dist, j = cKDTree(track[:, :2]).query(points[:, :2], workers=8)
    h = track[j, 2] - points[:, 2]
    clearance = np.median(h[(dist < 1.) & (abs(h-1.6) < .21)])
    track[:, 2] -= clearance
    near = (dist < 4.) & (abs(h-clearance) < .15)
    p = points[near]
    data = np.vstack([track, p])
    residual = data[:, 2] - ground(data[:, :2])
    # Give one metre of track roughly the same weight as three populated
    # square metres of ground features, regardless of speed and feature count.
    def weight(samples):
        _, ids, n = np.unique(np.floor(samples[:, :2]), axis=0, return_inverse=True, return_counts=True)
        return 1./n[ids]
    base = np.r_[weight(track)*3, weight(p)]
    P = observations(data[:, :2])
    xx, yy = np.meshgrid(X, Y)
    grid = np.c_[xx.ravel(), yy.ravel()]
    july = np.load(BACKBONE/'sfm_full.npz')['world_from_cam0'][:, :2, 3]
    distance = cKDTree(july).query(grid)[0]
    taper = np.clip((distance-1.5)/7, 0, 1)
    taper = taper*taper*(3-2*taper)
    system = 2.5*regularizer() + sparse.diags(.04 + 3*(1-taper))
    fit = np.zeros(len(grid))
    for s in [.25,.10,.06,.04]:
        weights = base / (1 + ((residual-P @ fit)/s)**2)
        fit = sparse.linalg.spsolve(system + P.T @ sparse.diags(weights) @ P, P.T @ (weights*residual))
    patches = []
    for x0, y0, x1, y1 in boxes:
        edge = np.minimum.reduce([xx-x0, x1-xx, yy-y0, y1-yy])
        f = np.clip(edge/7, 0, 1)
        patch = (fit*taper).reshape(xx.shape) * f*f*(3-2*f)
        mm = np.rint(1000*patch[edge >= 0]).astype(int).reshape((y1-y0)//2+1, -1)
        patches.append([x0, y0, mm.tolist()])
    result = dict(units='Patches of [x0, y0, dz_mm] on the 2 m MAP grid, rows increasing north.',
                  camera_height_m=round(float(clearance), 5), patches=patches)
    (ROOT/'layout/fitted/n24_grade.json').write_text(json.dumps(result, separators=(',', ':'))+'\n')


if __name__ == '__main__':
    solve()
