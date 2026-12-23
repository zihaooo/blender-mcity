"""Independent cross-date image check using July COLMAP features and November photos."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import cv2
import numpy as np
import pycolmap
from scipy.spatial import cKDTree

from mcity import BACKBONE, n24
from mcity.camera import project
from register_n24 import validation_tile


def pairs():
    # Match similar camera locations and directions, including opposite runs.
    model = pycolmap.Reconstruction(BACKBONE / 'refined')
    photos = sorted(model.images.values(), key=lambda im: im.name)
    poses = np.array([im.cam_from_world().inverse().matrix() for im in photos])
    def key(t):
        return np.c_[t[:, :3, 3], 5*t[:, :3, 2]]
    g, track = n24.poses()
    tree = cKDTree(key(poses))
    for cam in n24.CAMS:
        views = track @ n24.cam0_from_camera(cam)
        distance, near = tree.query(key(views))
        cells = set()
        for i in np.argsort(distance):
            if distance[i] > 2.5 or len(cells) >= 32:
                break
            pose = views[i]
            cell = tuple(np.floor(pose[:2, 3]/25))
            if cell in cells:
                continue
            cells.add(cell)
            im = photos[near[i]]
            features = [pt for pt in im.points2D if pt.has_point3D()]
            if not features:
                continue
            xyz = np.array([model.points3D[pt.point3D_id].xyz for pt in features])
            uv = np.array([pt.xy for pt in features]) - .5
            yield im.name, uv, xyz, int(g[i]), cam, pose


def measure(pair):
    name, uv, xyz, g, cam, pose = pair
    def read(path, mask):
        image = cv2.imread(str(path), 0)
        valid = None if mask is None else (mask == 0).astype('uint8')*255
        keys, desc = cv2.SIFT_create(nfeatures=4000).detectAndCompute(image, valid)
        return np.array([k.pt for k in keys]), desc
    path = BACKBONE/'images'/name
    c = int(name[3])
    mask = cv2.imread(str(path.resolve().parents[1]/f'ego_masks/{c}.png'), 0) if c in (0, 5) else None
    a, da = read(path, mask)
    b, db = read(n24.photo(g, cam), n24.hood(cam))
    # Associate only keypoints coincident with a measured July 3D track.
    distance, j = cKDTree(uv).query(a)
    valid = np.flatnonzero(distance < 1.5)
    if len(valid) < 2:
        return []
    matches = cv2.BFMatcher().knnMatch(da[valid], db, k=2)
    take = [(j[valid[m.queryIdx]], m.trainIdx) for m, n in matches if m.distance < .68*n.distance]
    if not take:
        return []
    v, u = np.unique(take, axis=0).T
    seen = xyz[v]
    before = n24.georeference() @ np.linalg.inv(n24.july_from_n24()) @ pose
    old = project(seen, before, cam, n24.calibration)[0]
    new, depth = project(seen, pose, cam, n24.calibration)
    rows = []
    for k in np.flatnonzero((depth > 4) & (depth < 55) & validation_tile(seen[:, :2])):
        rows.append([name, g, cam, *seen[k], depth[k], *b[u[k]], *old[k], *new[k]])
    return rows


def check(out):
    cv2.setNumThreads(1)
    jobs = list(pairs())
    with ThreadPoolExecutor(10) as pool:
        rows = sum(pool.map(measure, jobs), [])
    out.mkdir(exist_ok=True, parents=True)
    (out/'feature_matches.json').write_text(json.dumps(rows))
    p = np.array([row[1:] for row in rows])
    report = {}
    for c in [*n24.CAMS, 'all']:
        a = p if c == 'all' else p[p[:, 1] == c]
        before, after = [np.linalg.norm(a[:, i:i+2]-a[:, 6:8], axis=1) for i in (8, 10)]
        report[c] = dict(matches=len(a), median_prior_px=float(np.median(before)),
                         median_fit_px=float(np.median(after)), within_5px=int((after < 5).sum()))
        print(c, report[c])
    (out/'feature_check.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    check(parser.parse_args().output)
