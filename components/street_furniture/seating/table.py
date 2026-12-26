"""Cafe tables of the town streets. Dimensions in metres."""
from mcity.blender.parts import Matrix, Vector, cos, pi, sin


def table(o, shape='round', tip=None, radius=None, high=.7425, turn=0):
    """Cafe table: steel top with a rolled rim on one post with four cast feet.
    tip: degrees by which a loose top leans, and the compass bearing of its lower side. radius: of the round top, or half the width of the square one.
    high: its height. turn: degrees by which the feet are turned against the top."""
    radius = radius or (.355 if shape=='square' else .383)
    if shape=='square':     # rounded corners
        h,r = radius,.05
        arcs = [(sx*(h-r)+r*cos(a+q),sy*(h-r)+r*sin(a+q)) for sx,sy,a in ((1,1,0),(-1,1,pi/2),(-1,-1,pi),(1,-1,3*pi/2))
                for q in (0,pi/8,pi/4,3*pi/8,pi/2)]
        n = len(arcs)
        for label,mat,s,z0,z1 in (('rim','aluminium',1,high-.0305,high-.0025),('top','metal',.965,high-.0075,high)):
            verts = [(s*x,s*y,z) for z in (z0,z1) for x,y in arcs]
            o.add(label,mat,verts,[tuple(reversed(range(n))),tuple(range(n,2*n)),*((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))])
    else:
        o.post('rim','aluminium',0,0,high-.0305,high-.0025,radius,n=48)
        o.post('top','metal',0,0,high-.0075,high,radius-.013,n=48)
    o.post('plate','metal',0,0,high-.0475,high-.0285,.12,n=24)
    o.post('stem','aluminium',0,0,.06,high-.0425,.031,n=20)
    o.post('hub','metal',0,0,.028,.095,.05,.036,24)
    for i in range(4):
        a = i*pi/2+turn*pi/180
        path = [(r*cos(a),r*sin(a),z) for r,z in ((.0,.066),(.09,.062),(.18,.045),(.25,.026),(.3,.017))]
        o.tube('foot','metal',path,[.024,.023,.02,.017,.013])
    if tip:
        lean,bearing = (a*pi/180 for a in tip)
        side = o.inv@Vector((sin(bearing),cos(bearing),0))
        turn = Matrix.Rotation(lean,3,Vector((0,0,1)).cross(side))
        hub = Vector((0,0,high-.0425))
        for (_,label,_),(verts,_) in o.parts.items():
            if label in ('rim','top','plate'):
                verts[:] = [hub+turn@(Vector(v)-hub) for v in verts]
