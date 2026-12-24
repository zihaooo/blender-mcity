"""Two shipping containers under one ribbed gable roof. Dimensions in metres.

Local origin is the north-east corner of the pair at grade, +X points west and
+Y south. The south and west ends are hidden from the drive; the length is that
of a standard 20 ft container.
"""
from math import pi
from mcity.blender.parts import Instance, Matrix, np, site

WIDE,LONG,HIGH = 2.44,6.06,2.6


def container(o, x):
    o.box('shell','container',(x+WIDE/2,LONG/2,.12+HIGH/2),(WIDE-.08,LONG-.08,HIGH-.06))
    for z in (.18,.12+HIGH-.06):
        for u in (.05,WIDE-.05):
            o.box('rail','container',(x+u,LONG/2,z),(.1,LONG,.13))
        for v in (.05,LONG-.05):
            o.box('rail','container',(x+WIDE/2,v,z),(WIDE,.1,.13))
    for u in (.06,WIDE-.06):
        for v in (.06,LONG-.06):
            o.box('corner','container',(x+u,v,.12+HIGH/2),(.13,.13,HIGH))
    for u in (.02,WIDE-.02):
        for v in np.arange(.25,LONG-.15,.278):
            o.box('corrugation','container',(x+u,v,.12+HIGH/2),(.05,.11,HIGH-.2))
    # Doors on the north end with four locking bars.
    for u in (.3,.85,1.59,2.14):
        o.post('lock_bar','zinc',x+u,-.02,.25,HIGH,.017,n=8)
    o.box('door_joint','iron',(x+WIDE/2,.0,.12+HIGH/2),(.025,.02,HIGH-.25))
    o.box('sleeper','wood',(x+WIDE/2,.4,.03),(WIDE,.2,.18))
    o.box('sleeper','wood',(x+WIDE/2,LONG-.4,.03),(WIDE,.2,.18))


def container_shed():
    x,y,z,width = site['container_shed']
    o = Instance('container_shed',(x,y,z),pi)
    for u in (0,width-WIDE):
        container(o,u)
    eave,ridge,over = 2.78,3.72,.22
    run = width/2+over
    slope = np.arctan2(ridge-eave,run)
    for side in (-1,1):
        turn = Matrix.Rotation(side*slope,3,'Y')
        mid = (width/2+side*run/2,LONG/2,(eave+ridge)/2)
        o.box('roof','zinc',mid,(run/np.cos(slope),LONG+.7,.04),turn)
        for v in np.arange(-.3,LONG+.36,.305):
            o.box('roof_rib','metal',(mid[0],v,mid[2]+.03),(run/np.cos(slope),.035,.03),turn)
    for v in (-.28,LONG+.28):
        for side in (-1,1):
            o.beam('rafter','wood',(width/2,v,ridge-.1),(width/2+side*(run-.1),v,eave-.08),.05,.14)
        o.beam('tie','wood',(0,v,eave-.06),(width,v,eave-.06),.05,.14)
        for u in (.02,width-.02):
            o.box('post','wood',(u,v,(eave-.1)/2),(.09,.09,eave-.1))
    o.box('ridge','metal',(width/2,LONG/2,ridge+.03),(.3,LONG+.72,.04))
    o.finish()
