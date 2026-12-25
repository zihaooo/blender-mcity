"""Cafe tables of the town streets. Dimensions in metres."""
from mcity.blender.parts import cos, pi, sin


def table(o, shape='round'):
    """Cafe table: steel top with a rolled rim on one post with four cast feet."""
    if shape=='square':     # 71 cm wide, rounded corners
        h,r = .355,.05
        arcs = [(sx*(h-r)+r*cos(a+q),sy*(h-r)+r*sin(a+q)) for sx,sy,a in ((1,1,0),(-1,1,pi/2),(-1,-1,pi),(1,-1,3*pi/2))
                for q in (0,pi/8,pi/4,3*pi/8,pi/2)]
        n = len(arcs)
        for label,mat,s,low,high in (('rim','aluminium',1,.712,.74),('top','metal',.965,.735,.7425)):
            verts = [(s*x,s*y,z) for z in (low,high) for x,y in arcs]
            o.add(label,mat,verts,[tuple(reversed(range(n))),tuple(range(n,2*n)),*((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))])
    else:
        o.post('rim','aluminium',0,0,.712,.74,.383,n=48)
        o.post('top','metal',0,0,.735,.7425,.37,n=48)
    o.post('plate','metal',0,0,.695,.714,.12,n=24)
    o.post('stem','aluminium',0,0,.06,.70,.031,n=20)
    o.post('hub','metal',0,0,.028,.095,.05,.036,24)
    for i in range(4):
        a = i*pi/2
        path = [(r*cos(a),r*sin(a),z) for r,z in ((.0,.066),(.09,.062),(.18,.045),(.25,.026),(.3,.017))]
        o.tube('foot','metal',path,[.024,.023,.02,.017,.013])
