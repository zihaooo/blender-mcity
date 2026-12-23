"""Drive cameras. All photo coordinates use integer pixel centres."""
from functools import lru_cache
import csv

import cv2
import numpy as np

from . import BACKBONE, DRIVE

CAMS = (0, 1, 2, 3, 5)
WIDTH, HEIGHT = 1920, 1200
_undistort = getattr(cv2, "undistortPointsIter", cv2.undistortPoints)


def calibration(cam):
    fx, fy, cx, cy, *dist = np.loadtxt(
        DRIVE / f"chunks/fns_000_005/processed/native/000/intrinsics/{cam}.txt")
    return np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]]), np.array(dist)


@lru_cache(None)
def pinhole(cam, intrinsics=calibration):
    # Cover every native pixel after inverse distortion, with space for the
    # interpolation kernel. Centre the principal point on a square pixel grid.
    k, d = intrinsics(cam)
    x, y = np.arange(WIDTH), np.arange(HEIGHT)
    edge = np.vstack([np.c_[x, x*0 + row] for row in (0, HEIGHT-1)] +
                     [np.c_[y*0 + col, y] for col in (0, WIDTH-1)])
    rays = _undistort(edge.astype(float), k, d, None, None,
                                   criteria=(cv2.TERM_CRITERIA_COUNT, 20, 0))
    f = k[0, 0]
    w, h = (32 * np.ceil((np.abs(rays[:, 0]).max(0)*f + 2)/16)).astype(int)
    return int(w), int(h), float(f)


@lru_cache(6)
def warp_grid(cam, intrinsics=calibration):
    w, h, f = pinhole(cam, intrinsics)
    k, d = intrinsics(cam)
    uv = np.indices((HEIGHT, WIDTH), np.float32)[::-1].transpose(1, 2, 0).copy()
    rays = _undistort(uv.reshape(-1, 2), k, d, None, None,
                                   criteria=(cv2.TERM_CRITERIA_COUNT, 20, 0))
    grid = rays.reshape(uv.shape)*f + np.float32([(w-1)/2, (h-1)/2])
    assert (grid >= 1).all() and (grid < [w-1, h-1]).all()
    return grid


def render_to_photo(padded, cam, intrinsics=calibration):
    w, h, _ = pinhole(cam, intrinsics)
    if padded.shape[:2] != (h, w):
        raise ValueError(f"cam{cam} requires a {w} × {h} render")
    return cv2.remap(padded, warp_grid(cam, intrinsics), None, cv2.INTER_LINEAR)


def project(xyz, pose, cam, intrinsics=calibration):
    camera = (xyz - pose[:3, 3]) @ pose[:3, :3]
    k, d = intrinsics(cam)
    uv, _ = cv2.projectPoints(camera, np.zeros(3), np.zeros(3), k, d)
    return uv[:, 0], camera[:, 2]


def views():
    """Build S-iter from the SfM front poses and the calibrated five-camera rig."""
    import pycolmap

    model = pycolmap.Reconstruction(BACKBONE / "refined")
    rig, = model.rigs.values()
    images = {i.name: i for i in model.images.values()}
    with (DRIVE / "sfm/backbone.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    backbone = np.load(BACKBONE / "sfm_backbone.npz")
    assert len(rows) == 615 and [int(r["g"]) for r in rows] == list(backbone["g"])
    relative = {}
    for cam in CAMS:
        camera = images[f"cam{cam}/00000.png"].camera
        if cam == 0:
            assert rig.is_ref_sensor(camera.sensor_id)
            relative[cam] = np.eye(4)
        else:
            relative[cam] = np.vstack([rig.sensor_from_rig(camera.sensor_id).inverse().matrix(),
                                        [0, 0, 0, 1]])
        k, d = calibration(cam)
        np.testing.assert_allclose(camera.params, [k[0, 0], k[1, 1], k[0, 2], k[1, 2], *d[:4]])
        assert d[4] == 0
    sample, errors = [], []
    for index, (row, pose) in enumerate(zip(rows, backbone["world_from_cam0"])):
        g = int(row["g"])
        assert (g + 2) % 10 != 0
        base = DRIVE / "chunks" / row["chunk"] / "processed/native/000"
        for cam in CAMS:
            name = f"cam{cam}/{g:05d}.png"
            world = pose @ relative[cam]
            other = images[name].cam_from_world().inverse().matrix()
            np.testing.assert_allclose(world[:3, :3], other[:, :3], atol=1e-8)
            errors.append(np.linalg.norm(world[:3, 3] - other[:, 3]))
            if index % 5:
                continue
            filename = f"{int(row['t']):03d}_{cam}.png"
            assert (BACKBONE / "images" / name).samefile(base / "images" / filename)
            assert (base / f"ego_masks/{cam}.png").is_file()
            assert (base / "sky_masks" / filename).is_file()
            sample.append(dict(g=g, cam=cam, base=str(base.relative_to(DRIVE)),
                               file=filename, pose=world.tolist(), pinhole=pinhole(cam)))
    assert len(sample) == 615 and max(errors) < .02
    print(f"COLMAP centres ({len(errors)} poses), max discrepancy {max(errors):.6f} m")
    return sample


def view_camera(view):
    if view.get('drive') == 'n24':
        from . import n24
        return n24.calibration
    return calibration


def view_files(view):
    """Return the source PNG, ego mask and optional sky mask for this drive."""
    cam = view['cam']
    if view.get('drive') == 'n24':
        from . import n24
        mask = n24.hood(cam)
        if mask is None:
            mask = np.zeros((HEIGHT, WIDTH), np.uint8)
        return n24.N24/view['file'], mask, None
    base = DRIVE/view['base']
    mask = cv2.imread(str(base/'ego_masks'/f'{cam}.png'), 0)
    sky = base/'sky_masks'/view['file']
    return base/'images'/view['file'], mask, sky
