"""Smooth curves for pipes and cables."""
from mathutils import Vector


def smooth(points, n=5):
    """Even curve through the points of a pipe or cable."""
    p = [Vector(q) for q in points]
    p = [2*p[0]-p[1],*p,2*p[-1]-p[-2]]
    line = [p[1]]
    for a,b,c,d in zip(p,p[1:],p[2:],p[3:]):
        for i in range(1,n+1):
            t = i/n
            line.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return line
