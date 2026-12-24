"""The six-camera November drive, expressed in the July Blender MAP frame."""
import csv
import json
from functools import cache

import cv2
import numpy as np
from scipy.spatial.transform import Rotation
import yaml

from . import ROOT, DRIVE

N24 = ROOT / 'data/mcity_n24'
SFM = N24 / 'sfm/backbone_r3'
ALIGNMENT = ROOT / 'layout/fitted/n24_registration.json'
CAMS = tuple(range(6))


def _earth_from_map(drive):
    """Apply the survey's fitted MAP -> local ENU -> WGS84 ECEF transform."""
    info = json.loads((drive / 'index' / f'{drive.name}_map_georef.json').read_text())
    lat, lon, alt = info['enu_reference_lat_lon_alt']
    a, b = np.radians([lat, lon])
    sa, sb = np.sin([a, b])
    ca, cb = np.cos([a, b])
    e2 = 1 - (1 - 1/298.257223563)**2
    n = 6378137 / np.sqrt(1-e2*sa*sa)
    origin = np.array([(n+alt)*ca*cb, (n+alt)*ca*sb, (n*(1-e2)+alt)*sa])
    enu = np.array([[-sb, cb, 0], [-sa*cb, -sa*sb, ca], [ca*cb, ca*sb, sa]])
    t = np.eye(4)
    t[:3, :3] = enu.T @ info['map_to_enu_rotation']
    t[:3, 3] = origin + enu.T @ info['map_to_enu_translation_m']
    return t


def georeference():
    return np.linalg.solve(_earth_from_map(DRIVE), _earth_from_map(N24))


def july_from_n24():
    data = json.loads(ALIGNMENT.read_text())
    np.testing.assert_allclose(georeference(), data['georeference'], atol=1e-7, rtol=0)
    return np.asarray(data['july_from_n24'])


def transform(xyz, matrix):
    return xyz @ matrix[:3, :3].T + matrix[:3, 3]


@cache
def _mount(cam):
    if cam not in CAMS:
        raise ValueError(cam)
    c = yaml.safe_load((SFM / f'calibration/camera_arenacam{cam+1}.yaml').read_text())
    assert (c['width'], c['height'], c['calibration_model']) == (1920, 1200, 'opencv')
    k = np.array([[c['fx'], 0, c['cx']], [0, c['fy'], c['cy']], [0, 0, 1.]])
    # Deepen body axes to OpenCV optical axes, via the shared rig datum.
    body_from_optical = np.array([[0, 0, 1], [-1, 0, 0], [0, -1, 0]])
    rot = Rotation.from_euler('xyz', [c['roll'], c['pitch'], c['yaw']], degrees=True)
    m = np.eye(4)
    m[:3, :3] = rot.as_matrix() @ body_from_optical
    m[:3, 3] = [c['x'], c['y'], c['z']]
    return m, k, np.array(c['distortion'])


def calibration(cam):
    return _mount(cam)[1:]


@cache
def cam0_from_camera(cam):
    return np.linalg.solve(_mount(0)[0], _mount(cam)[0])


@cache
def frames():
    with (N24 / 'index/frames.csv').open() as f:
        rows = list(csv.DictReader(f))
    assert all(int(row['g']) == g and int(row['held_out']) == (g % 10 == 0)
               for g, row in enumerate(rows))
    return rows


@cache
def _timestamps(chunk, cam):
    directory = N24 / 'chunks' / chunk
    with (directory / f'cameras/arenacam{cam+1}/frames.csv').open() as f:
        rows = list(csv.DictReader(f))
    stamps = np.array([int(row['stamp_ns']) for row in rows])
    assert (np.diff(stamps) > 0).all()
    return stamps, [directory / row['file'] for row in rows]


def photo(g, cam):
    """Resolve a native instant by stamp. Decoded PNG indices drift after drops."""
    frame = frames()[g]
    times, paths = _timestamps(frame['chunk'], cam)
    delta = times - int(frame['stamp_ns'])
    i = int(np.argmin(abs(delta)))
    if abs(delta[i]) > (34_000_000 if cam else 0):
        raise ValueError(f'No synchronized frame for g{g} cam{cam}')
    return paths[i]


@cache
def hood(cam):
    if cam not in (0, 5):
        return None
    mask = cv2.imread(str(N24 / f'ego_masks/arenacam{cam+1}.png'), 0)
    assert mask.shape == (1200, 1920) and mask[-1, 960]
    return mask


def poses(backbone=True):
    """Return frame numbers and July MAP from each OpenCV front camera."""
    with np.load(SFM / ('sfm_backbone.npz' if backbone else 'sfm_full.npz')) as data:
        g = data['g']
        if backbone:
            assert np.all(g % 10)
        return g, july_from_n24() @ data['world_from_cam0']


def review_views():
    from .camera import pinhole
    config = json.loads((ROOT/'layout/review/n24_review.json').read_text())
    selected = sorted(set(config['additional_instants'] + [g for g, c in config['regression_views']]))
    ids, track = poses(False)
    for g in selected:
        assert ids[g] == g and g % 10
        for cam in CAMS:
            yield dict(g=g, cam=cam, drive='n24', file=str(photo(g, cam).relative_to(N24)),
                       pinhole=list(pinhole(cam, calibration)), pose=(track[g] @ cam0_from_camera(cam)).tolist())


if __name__ == '__main__':
    from . import WORK
    (WORK/'n24.json').write_text(json.dumps(list(review_views())))
