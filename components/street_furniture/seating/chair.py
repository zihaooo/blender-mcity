"""Aluminium cafe armchair, measured in July photos of the street front. Local +Y is the direction a seated person faces."""
import numpy as np


def rounded(points, radius, n=6):
    """Polyline with its inner corners replaced by arcs of the given size."""
    pts = [np.array(p,float) for p in points]
    out = [pts[0]]
    for a,b,c in zip(pts,pts[1:],pts[2:]):
        u,v = (a-b)/np.linalg.norm(a-b),(c-b)/np.linalg.norm(c-b)
        p,q = b+radius*u,b+radius*v
        out += [(1-t)**2*p+2*t*(1-t)*b+t*t*q for t in np.linspace(0,1,n)]
    return out+[pts[-1]]


def hoop():
    """Front legs, arms and top rail are one bent tube."""
    back = [(.255*np.cos(t),-.065-.205*np.sin(t),.672+.056*np.sin(t)) for t in np.linspace(0,np.pi,25)]
    half = rounded([(.237,.271,.004),(.251,.137,.612),back[0]],.055)[:-1]
    return half+[np.array(p) for p in back]+[p*(-1,1,1) for p in reversed(half)]


def rear_leg(s):
    """Rear leg, bent forward under the seat up to the front leg."""
    return [p*(s,1,1) for p in rounded([(.194,-.279,.004),(.205,-.118,.392),(.243,.182,.400)],.045)]


def back_post(s):
    return [p*(s,1,1) for p in rounded([(.158,-.02,.400),(.156,-.121,.396),(.150,-.236,.714)],.05)]


def slat(centre, across, along, sag, thick=.012, n=8):
    """Bent strip: centre line across the chair with a sag at its middle; width along the second direction."""
    centre,along,sag = (np.array(v,float) for v in (centre,along,sag))
    normal = np.cross((1,0,0),along)
    normal /= np.linalg.norm(normal)
    rings = []
    for u in np.linspace(-1,1,n+1):
        c = centre+np.array((u*across,0,0))+(1-u*u)*sag
        rings.append([c+a*along/2+b*normal*thick/2 for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))])
    verts = [p for r in rings for p in r]
    m = len(verts)
    return verts,[(3,2,1,0),(m-4,m-3,m-2,m-1),*((j+i,j+(i+1)%4,j+4+(i+1)%4,j+4+i) for j in range(0,m-4,4) for i in range(4))]


def slats():
    """Three slats in the back and five in the seat."""
    top,low = np.array((0,-.213,.671)),np.array((0,-.142,.463))
    step = (top-low)/3
    for j in range(3):
        yield 'back',slat(low+(j+.5)*step,.150,step*.86,(0,-.018,-.004))
    for j in range(5):
        y = .152-.066*j
        yield 'seat',slat((0,y,.408-.012*(j>1)),.236-.005*j,(0,.058,.002),(0,0,-.022))


def chair(o):
    o.tube('frame','aluminium',hoop(),.0125)
    for s in (-1,1):
        o.tube('leg','aluminium',rear_leg(s),.0125)
        o.tube('back_post','aluminium',back_post(s),.010)
        for x,y in ((.237,.271),(.194,-.279)):
            o.post('foot','rubber',s*x,y,0,.02,.0145)
    # Cross tubes under the seat.
    o.rod('tie','aluminium',(-.243,.194,.352),(.243,.194,.352),.009)
    o.rod('tie','aluminium',(-.202,-.146,.342),(.202,-.146,.342),.009)
    for label,(verts,faces) in slats():
        o.add(label,'metal',verts,faces)
