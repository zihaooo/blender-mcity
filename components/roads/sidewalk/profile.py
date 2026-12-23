"""Shared heights for the Blender mesh, vertical returns and inspection curves."""
import numpy as np


def height(data, lift, vertices):
    if 'ramp' not in data:  # Archived constant-height sites.
        return np.broadcast_to(lift, vertices.shape)
    rise = np.where(lift == .137, .13, np.where(lift == .122, .115, lift))
    factor = data['ramp'][vertices]
    if 'path' in data:  # Low paths through medians; the curbs beside them keep their height.
        factor = np.where(lift < .05, factor*data['path'][vertices], factor)
    # Keep each warning surface 7 mm above its ramp. Where the only
    # adjoining ground is lawn, the grass meets the edge of the walk.
    return np.where(lift == 0., data['rim'][vertices],
                    lift + (factor-1)*rise)
