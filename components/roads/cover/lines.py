"""Roads / cover. Outlines that the project Python (shapes.py) and Blender (model.py, square.py) share. size: radius, or (length, width)."""
import numpy as np

CHIPS = (.06, 0., .02, .04), (0., .05, .07, .01), (.03, .07, 0., .02)      # share of the way from a corner to the middle
HIDDEN = .012                                   # a piece covers the edge of its hole in the ground by this much


def wider(size, edge):
    """Size with an edge of this width on every side."""
    return size+edge if np.ndim(size) == 0 else (size[0]+2*edge, size[1]+2*edge)


def around(size, turn=0., n=48):
    """n points round it, counterclockwise from the upper right corner. As many for a circle as for a rectangle, so that a round
    piece can have a square collar. turn: in radians."""
    a = 2*np.pi*np.arange(n)/n+np.pi/4
    way = np.c_[np.cos(a), np.sin(a)]
    p = size*way if np.ndim(size) == 0 else way/abs(way).max(1)[:, None]*np.array(size)/2
    return turned(p, turn)


def turned(p, turn):
    return p @ np.array([(np.cos(turn), np.sin(turn)), (-np.sin(turn), np.cos(turn))])


def covered(p):
    """The edge of the hole in the ground for this outline of a piece, in the frame of the piece: a little smaller."""
    return p*(1-HIDDEN/abs(p).max())


def chipped(p, number):
    """An outline of around() with its four corners broken off a little. Three shapes that take turns, so that the meshes are shared."""
    p, quarter = p.copy(), len(p)//4
    p[::quarter] *= 1-np.array(CHIPS[number % len(CHIPS)])[:, None]
    return p
