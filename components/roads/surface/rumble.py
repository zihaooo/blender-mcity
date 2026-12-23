"""Milled transverse grooves in the west concrete shoulder from the gantry towards the bridge."""
import numpy as np
import shapely as sh

# MAP metres. The grooves start a little inboard of the pavement seam.
# Rectified photos resolve the pitch and width. Depth is an estimate.
START = 62.45
END = 147.2
PITCH = .3048
DEPTH = .009
# Northing and easting of the groove centres, measured on the orthophotos of both drives.
CENTRE = [(60,109.75),(67,109.78),(79,109.87),(88,109.97),(100,110.10),(115,110.23),(130,110.37),(145,110.47),(155,110.52)]


def centre(y):
    return np.interp(y, *zip(*CENTRE))


def constraints():
    """Closed constraints share the road triangulation. The top ring limits the cut."""
    rows = []
    for y in np.arange(START, END, PITCH):
        x = centre(y)
        rows.extend([sh.box(x-.205,y-.085,x+.205,y+.085),
                     sh.box(x-.185,y-.027,x+.185,y+.027)])
    return sh.MultiPolygon(rows)


def mill(xy, z):
    x,y = xy.T
    offset = abs((y-START+.5*PITCH) % PITCH - .5*PITCH)
    inside = (y >= START-.09) & (y <= END+.09) & (abs(x-centre(y)) < .20)
    bottom = inside & (offset < .04)
    z[bottom] -= DEPTH
    assert bottom.sum() == 4*len(np.arange(START, END, PITCH))

