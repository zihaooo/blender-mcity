"""Places where the cameras of both drives passed, one for every four metres, for the rule that gives a plant its near kind.

.venv/bin/python scripts/measure/camera_paths.py     writes layout/fitted/camera_paths.json, read by components/vegetation/woodland/model.py
"""
import json
from pathlib import Path
import sys

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[2]/'src')]
from mcity import BACKBONE, n24
from mcity.plan import PATHS

STEP = 4.
july = np.load(BACKBONE/'sfm_full.npz')['world_from_cam0']
places = np.r_[july[:, :2, 3], n24.poses(False)[1][:, :2, 3]]
_, first = np.unique(np.floor(places/STEP).astype(int), axis=0, return_index=True)
rows = [[round(float(v), 1) for v in p] for p in places[np.sort(first)]]
PATHS.write_text('{"about": "Places of the front cameras of both drives, one in every square of four metres: x, y in MAP metres. Written by scripts/measure/camera_paths.py.",\n'
                 f' "places": {json.dumps(rows)}}}\n')
print(len(rows), 'places')
