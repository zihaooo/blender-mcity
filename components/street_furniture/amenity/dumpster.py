"""Waste container behind the shops. Dimensions in metres."""
from mcity.blender.parts import Matrix, np


def dumpster(o):
    """Local +X is the front with the access door; lids slope down to it."""
    w,d,front,rear = 1.85,1.5,1.1,1.34
    side = [(0,.06),(0,front),(-d,rear),(-d,.06)]
    o.add('body','iron',[(x,y,z) for y in (-w/2,w/2) for x,z in side],
          [(0,1,2,3),(7,6,5,4),(0,4,5,1),(2,6,7,3),(3,7,4,0),(1,5,6,2)])
    slope = Matrix.Rotation(np.arctan2(rear-front,d),3,'Y')
    for y in (-w/4,w/4):
        o.box('lid','slate',(-d/2+.02,y,(front+rear)/2+.05),(d+.14,w/2-.02,.05),slope)
        for k in np.linspace(-.38,.38,6):
            o.box('lid_rib','iron',(-d/2+.02,y+k,(front+rear)/2+.085),(d+.08,.035,.03),slope)
    o.box('access','slate',(.015,.05,.5),(.03,.62,.8))
    for y in (-w/2-.05,w/2+.05):
        o.box('pocket','iron',(-d*.5,y,.86),(1.0,.1,.13))
    o.box('label','trim',(.012,-.55,.86),(.012,.42,.13))
    for x in (-.15,-d+.15):
        o.box('skid','iron',(x,0,.03),(.1,w,.06))
