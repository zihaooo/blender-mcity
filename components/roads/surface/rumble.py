"""Milled transverse grooves in the west concrete shoulder south of the bridge."""
import numpy as np
import shapely as sh

# MAP metres. The grooves start a little inboard of the pavement seam.
# Rectified photos resolve the pitch and width. Depth is an estimate.
START = 128.25
END = 153.65
PITCH = .3048
DEPTH = .009


def centre(y):
    return 110.64 + (y-120)*.0085 - .37


def constraints():
    """Closed constraints share the road triangulation. The top ring limits the cut."""
    rows = []
    for y in np.arange(START, END, PITCH):
        x = centre(y)
        rows.extend([sh.box(x-.218,y-.085,x+.218,y+.085),
                     sh.box(x-.185,y-.027,x+.185,y+.027)])
    return sh.MultiPolygon(rows)


def mill(xy, z):
    x,y = xy.T
    offset = abs((y-START+.5*PITCH) % PITCH - .5*PITCH)
    inside = (y >= START-.09) & (y <= END) & (abs(x-centre(y)) < .20)
    bottom = inside & (offset < .04)
    z[bottom] -= DEPTH
    assert bottom.sum() == 4*len(np.arange(START, END, PITCH))

