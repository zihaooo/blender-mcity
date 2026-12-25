"""Fixture mounts: a thin stub on the square columns, a block on the round ones, a jointed arm for the area lights.

`top` is the height of the column in the frame of the lamp."""
from math import cos, pi, sin

PATH = 'lighting/arm'


def mount(o,top,face=.0595,circular=False):
    """Returns where the back of the fixture stands, from the axis of the column."""
    if circular:
        back = face+.12
        o.box('arm','slate',((face+back)/2-.01,0,top-.126),(back-face+.03,.085,.1),path=PATH)
        return back
    back = .13
    o.rod('arm','slate',(face-.01,0,top-.127),(back+.02,0,top-.127),.015,n=16,path=PATH)
    return back


def long_mount(o,top,face=.0595,cable=True):
    """Tenon with a slip fitter and a knuckle; from there a neck rises to the back of the area light."""
    z = top-.105
    o.box('cleat','iron',(face+.012,0,z),(.024,.1,.13),path=PATH)
    o.rod('tenon','iron',(face,0,z),(.44,0,z+.006),.024,n=16,path=PATH)
    o.box('fitter','iron',(.155,0,z+.002),(.11,.07,.062),path=PATH)
    o.box('fitter','iron',(.335,0,z+.004),(.24,.078,.074),path=PATH)
    for x in (.13,.18,.26,.41):
        o.rod('bolt','zinc',(x,-.05,z+.004),(x,.05,z+.004),.009,n=6,path=PATH)
    o.box('knuckle','iron',(.464,0,z-.044),(.05,.05,.064),path=PATH)
    o.beam('neck','iron',(.45,0,z+.004),(.64,0,z+.072),.07,.06,path=PATH)
    if cable:   # spare cable, wound to a ring below the arm
        for r,x in ((.076,.17),(.066,.185)):
            ring = [(x+.75*r*sin(a),.012*cos(a),z-.03-r+r*cos(a)) for a in (k*pi/9 for k in range(19))]
            o.tube('cable','wire',ring,.006,8,PATH)
