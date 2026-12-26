"""Do the points of a painted line hold its curve? Numpy only, for Blender and for the measuring scripts."""
import numpy as np


def growth(points):
    """How far the curve through these points (a natural cubic spline over their distances) moves at most when one of them is read wrong by 1.
    Even steps give about 1. One short step at the end works like a lever: 1 cm there moved a yellow line by 9 cm in its middle."""
    p = np.asarray(points, float)
    n = len(p)
    if n < 3:
        return 1.
    walk = np.r_[0, np.linalg.norm(np.diff(p, axis=0), axis=1).cumsum()]
    h = np.diff(walk)
    each = np.eye(n)
    a, b = np.eye(n), np.zeros((n, n))                          # second derivatives of the curve through each unit reading
    for i in range(1, n-1):
        a[i, i-1:i+2] = h[i-1], 2*(h[i-1]+h[i]), h[i]
        b[i] = 6*((each[i+1]-each[i])/h[i]-(each[i]-each[i-1])/h[i-1])
    bend = np.linalg.solve(a, b)
    t = np.linspace(0, walk[-1], 40*n)
    k = np.clip(np.searchsorted(walk, t)-1, 0, n-2)
    u, v, w = ((walk[k+1]-t)[:, None], (t-walk[k])[:, None], h[k][:, None])
    curve = (bend[k]*u**3+bend[k+1]*v**3)/(6*w)+(each[k]/w-bend[k]*w/6)*u+(each[k+1]/w-bend[k+1]*w/6)*v
    return float(np.abs(curve).max())
