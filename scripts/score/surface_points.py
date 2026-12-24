"""Even points on triangles.

The points depend on the shape alone. The order of the triangles, the order of their corners and the way an object is
split into parts do not matter, and there is no random draw. With a spacing of at most 0.7 pixels every pixel that a
surface covers gets a point, so the drawn object has no holes.
"""
import numpy as np


def cover(corners, spacing):
    """Points on a regular grid along the longest side of every triangle, the triangle of each and the area it stands for.

    corners: (n, 3, 3), spacing: metres, one value or one for each triangle. Every triangle gets at least one point.
    """
    c = np.asarray(corners, float)
    n = len(c)
    spacing = np.broadcast_to(np.asarray(spacing, float), n)
    row = np.arange(n)
    # The corners in the order of their coordinates, so that the grid does not depend on how the mesh lists them.
    first = np.lexsort(np.moveaxis(np.round(c, 4), 2, 0)[::-1], axis=1)
    c = c[row[:, None], first]
    side = np.linalg.norm(c[:, [1, 2, 0]]-c, axis=2)
    k = np.round(side, 4).argmax(axis=1)
    a, b, top = c[row, k], c[row, (k+1) % 3], c[row, (k+2) % 3]
    base = np.maximum(side[row, k], 1e-12)
    area = np.linalg.norm(np.cross(b-a, top-a), axis=1)/2
    rows = np.maximum(np.ceil(2*area/base/spacing-1e-6), 1).astype(int)
    t = np.repeat(row, rows)
    up = (np.arange(len(t))-np.repeat(np.cumsum(rows)-rows, rows)+.5)/rows[t]
    each = np.maximum(np.ceil(base[t]*(1-up)/spacing[t]-1e-6), 1).astype(int)
    r = np.repeat(np.arange(len(t)), each)
    along = (np.arange(len(r))-np.repeat(np.cumsum(each)-each, each)+.5)/each[r]
    t, up = t[r], up[r]
    left, right = a[t]+(top[t]-a[t])*up[:, None], b[t]+(top[t]-b[t])*up[:, None]
    return left+(right-left)*along[:, None], t, 2*area[t]/rows[t]*(1-up)/each[r]


def count(corners, spacing):
    """About how many points cover() would give."""
    c = np.asarray(corners, float)
    side = np.linalg.norm(c[:, [1, 2, 0]]-c, axis=2).max(axis=1)
    area = np.linalg.norm(np.cross(c[:, 1]-c[:, 0], c[:, 2]-c[:, 0]), axis=1)/2
    return float((area/spacing**2+side/spacing+1).sum())


def dice(points, seed):
    """An even random number from 0 to 1 for each point, made from its place in centimetres."""
    x = np.uint64(seed)
    with np.errstate(over='ignore'):
        for q in np.round(np.asarray(points)*100).astype(np.int64).T:
            x = (x ^ q.astype(np.uint64))*np.uint64(0x9E3779B97F4A7C15)
            x = (x ^ (x >> np.uint64(30)))*np.uint64(0xBF58476D1CE4E5B9)
            x = (x ^ (x >> np.uint64(27)))*np.uint64(0x94D049BB133111EB)
            x = x ^ (x >> np.uint64(31))
    return ((x >> np.uint64(11)).astype(float)+.5)/2**53


def pick(points, weight, n, seed):
    """n of the points, drawn in proportion to their weight. The draw belongs to the place of a point, not to its
    position in the list, so a change somewhere in the scene leaves the picks elsewhere as they are."""
    key = -np.log(dice(points, seed))/np.maximum(weight, 1e-30)
    if len(key) > n:
        few = np.argpartition(key, n)[:n]
    else:
        few = np.arange(len(key))
    return few[np.lexsort((*np.round(points[few], 4).T, key[few]))]
