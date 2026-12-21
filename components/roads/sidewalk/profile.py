"""Shared heights for the Blender mesh, vertical returns and inspection curves."""
import numpy as np


def height(data, lift, vertices):
    if 'ramp' not in data:  # Archived constant-height sites.
        return np.broadcast_to(lift, vertices.shape)
    rise = np.where(lift == .137, .13, lift)
    # Keep each warning surface 7 mm above its ramp. Where the only
    # adjoining ground is lawn, the grass meets the edge of the walk.
    return np.where(lift == 0., data['rim'][vertices],
                    lift + (data['ramp'][vertices]-1)*rise)
