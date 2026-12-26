"""Bent flat iron of the street furniture: straps and slats. Dimensions in metres."""
from mathutils import Vector


def bar(o, label, mat, path, across, width, thick):
    """Flat bar bent along a path, closed. across: the direction of its width, one for the whole bar or one per point."""
    pts = [Vector(p) for p in path]
    sides = [Vector(a) for a in across] if hasattr(across[0], '__len__') else [Vector(across)]*len(pts)
    steps = [(q-p).normalized() for p, q in zip(pts, pts[1:])]
    verts = []
    for p, a, before, after in zip(pts, sides, [steps[0], *steps], [*steps, steps[-1]], strict=True):
        t = (before+after).normalized()
        a = (a-t*a.dot(t)).normalized()
        n = t.cross(a)
        k = thick/2/max(t.dot(after), .5)       # keeps the thickness in the bends
        verts += [p+a*(e*width/2)+n*(f*k) for e, f in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    m = len(verts)
    o.add(label, mat, verts, [(3, 2, 1, 0), (m-4, m-3, m-2, m-1), *((j+i, j+(i+1)%4, j+4+(i+1)%4, j+4+i) for j in range(0, m-4, 4) for i in range(4))])


def spaced(path, n):
    """n even places along a path, with the direction of the path there: the first and the last one are its ends."""
    pts = [Vector(p) for p in path]
    lengths = [(q-p).length for p, q in zip(pts, pts[1:])]
    total, out = sum(lengths), []
    for i in range(n):
        rest, k = total*i/(n-1), 0
        while k < len(lengths)-1 and rest > lengths[k]:
            rest -= lengths[k]
            k += 1
        d = pts[k+1]-pts[k]
        out.append((pts[k]+d*min(rest/lengths[k], 1), d.normalized()))
    return out
