"""Prepare a camera manifest and check the native distortion round trip."""
import json
import numpy as np
from mcity.camera import CAMS, views, pinhole, warp_grid, project
from mcity import FITTED, WORK

sample = views()
for cam in CAMS:
    w, h, f = pinhole(cam)
    grid = warp_grid(cam)[::20, ::20]
    rays = (grid.reshape(-1, 2) - [(w-1)/2, (h-1)/2])/f
    uv, _ = project(np.c_[rays, np.ones(len(rays))], np.eye(4), cam)
    error = np.abs(uv.reshape(grid.shape) - np.indices(grid.shape[:2])[::-1].transpose(1, 2, 0)*20)
    assert error.max() < .001
    print(f"cam{cam} padded {w} × {h}, max round trip {error.max():.5f} px")
WORK.mkdir(exist_ok=True)
(FITTED / "s_iter.json").write_text(json.dumps(sample))
