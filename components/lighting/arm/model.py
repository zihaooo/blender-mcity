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


def long_mount(o,top,face=.0595,cable=True,ring=None):
    """Tenon with a slip fitter and a knuckle; from there a neck rises to the back of the area light."""
    z = top-.105
    o.box('cleat','lamp_column',(face+.012,0,z),(.024,.1,.13),path=PATH)
    o.rod('tenon','lamp_column',(face,0,z),(.44,0,z+.006),.024,n=16,path=PATH)
    o.box('fitter','lamp_column',(.155,0,z+.002),(.11,.07,.062),path=PATH)
    o.box('fitter','lamp_column',(.335,0,z+.004),(.24,.078,.074),path=PATH)
    for x in (.13,.18,.26,.41):
        o.rod('bolt','zinc',(x,-.05,z+.004),(x,.05,z+.004),.009,n=6,path=PATH)
    o.box('knuckle','lamp_column',(.464,0,z-.044),(.05,.05,.064),path=PATH)
    o.beam('neck','lamp_column',(.45,0,z+.004),(.64,0,z+.072),.07,.06,path=PATH)
    if cable:   # spare cable, wound to a ring below the arm
        # ring: distance from the column axis, half width and half height where they were measured; then a loose turn hangs out farther.
        turns = [(.17,.057,.076),(.185,.05,.066)]
        if ring:
            x,w,h = ring
            turns = [(x,w,h),(x+.012,.85*w,.93*h),(x-.008,.92*w,.88*h),(x+.10,.17,.80*h)]
        for i,(x,w,h) in enumerate(turns):
            loop = [(x+w*sin(a),(.012+.008*i)*cos(a),z-.03-h+h*cos(a)) for a in (k*pi/9 for k in range(19))]
            o.tube('cable','wire',loop,.006 if i<3 else .004,8,PATH)
