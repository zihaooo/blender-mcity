"""Buildings / cantilever. Dimensions in metres.

A steel pipe on a round footing carries two galvanised pipes with an exit board.
Each arm is bolted to a short stub on the pole. Plates through the pole stiffen the stub,
four small gussets stiffen the end of the arm. Sizes are measured in photos of both drives.
"""
from mcity.blender.parts import Instance, Matrix, Vector, cos, ground, np, pi, sin, site
from components.structure.frame.gantry import prism
from components.traffic_control.sign.guide.overhead import exit_board

POLE, ARM, FLANGE = .22, .132, .255            # radii
SEAT = .49                                     # face of the arm's flange, from the pole axis
STEEL = 'gantry_brace'
ROUND = {'footing','base_plate','pole','stub','flange','arm','u_bolt','anchor'}


def foot(o, low, top):
    """Footing, base plate on levelling nuts, eight flared stiffeners and eight anchor bolts."""
    o.post('footing','concrete',0,0,low-.3,top,.605,n=48)
    plate = top+.05
    o.post('base_plate',STEEL,0,0,plate,plate+.045,.49,n=48)
    level = plate+.045
    curve = [(POLE-.01,level),(.455,level),(.455,level+.03)]+[(POLE+.012+.21*(1-sin(t)),level+.42-.36*cos(t)) for t in np.linspace(.1,pi/2,10)]+[(POLE-.01,level+.42)]
    for k in range(8):
        turn = Matrix.Rotation(pi/4*(k+.5),3,'Z')
        prism(o,'stiffener',STEEL,[turn @ Vector((r,0,h)) for r,h in curve],turn @ Vector((0,1,0)),.014)
        p = Matrix.Rotation(pi/4*k,3,'Z') @ Vector((.41,0,0))
        o.post('anchor',STEEL,p.x,p.y,top-.05,level+.095,.02,n=10)
        for h in (plate-.03,level):
            o.post('nut','metal',p.x,p.y,h,h+.03 if h<plate else h+.045,.036,n=6)


def joint(o, x, h):
    """Stub on the pole with its plates, and the two bolted flanges. The pole's axis is at x."""
    at = lambda points: [(x+u,v,w) for u,v,w in points]
    rim = SEAT-.075
    o.rod('stub',STEEL,(x+POLE-.05,0,h),(x+rim+.01,0,h),ARM,n=32)
    for sign in (-1,1):
        prism(o,'plate',STEEL,at([(-.12,sign*(POLE-.05),h),(-.12,sign*.235,h),(0,sign*.265,h),(rim,sign*.248,h),(rim,sign*(ARM-.01),h),(0,sign*(POLE-.05),h)]),(0,0,1),.02)
        reach = .27 if sign>0 else .42
        prism(o,'plate',STEEL,at([(POLE-.03,0,h+sign*(ARM-.01)),(rim,0,h+sign*(ARM-.01)),(rim,0,h+sign*.24),(POLE-.03,0,h+sign*reach)]),(0,1,0),.02)
    o.rod('flange',STEEL,(x+rim,0,h),(x+rim+.037,0,h),FLANGE,n=48)
    o.rod('flange',STEEL,(x+rim+.038,0,h),(x+SEAT,0,h),FLANGE,n=48)
    for k in range(12):
        a = pi/12+k*pi/6
        o.rod('bolt','iron',(x+rim-.03,.198*cos(a),h+.198*sin(a)),(x+SEAT+.035,.198*cos(a),h+.198*sin(a)),.021,n=6)


def arm(o, a, b, mat):
    a, b = Vector(a), Vector(b)
    o.rod('arm',mat,a,b,ARM,n=32)
    for k in range(4):
        out = Vector((0,cos(k*pi/2),sin(k*pi/2)))
        prism(o,'gusset',mat,[a+out*(ARM-.01),a+out*.24,a+out*.24+Vector((.02,0,0)),a+out*(ARM+.004)+Vector((.27,0,0)),a+out*(ARM-.01)+Vector((.27,0,0))],(0,-out.z,out.y),.014)


def cantilever():
    x,y,z = site['cantilever']
    o = Instance('cantilever',(x,y,z))
    o.smooth |= ROUND
    grade = ground(x,y)-z
    # The pole leans away from the arms.
    foot(o,grade,grade+.33)
    o.rod('pole',STEEL,(0,0,grade+.38),(-.055,0,.265),POLE,n=48)
    # Each arm: start on the pole, tip, colour. The upper one swings back a little, so the board leans. The lower one is weathered.
    arms = [(Vector((SEAT-.05,0,-.202)),Vector((7.625,-.17,-.13)),'metal'),(Vector((SEAT-.04,0,-1.725)),Vector((7.625,-.04,-1.687)),STEEL)]
    uprights = exit_board(x,y,z,ARM)
    for a,b,mat in arms:
        joint(o,a.x-SEAT,a.z)
        arm(o,a,b,mat)
        for u in uprights:
            # Two bolts bent around the pipe hold each upright of the board.
            c = a.lerp(b,(u-a.x)/(b.x-a.x))
            for side in (-.045,.045):
                r = ARM+.011
                bend = [(u+side,c.y+r*sin(t),c.z+r*cos(t)) for t in np.linspace(pi,2*pi,13)]
                o.tube('u_bolt','aluminium',[(u+side,c.y+ARM+.03,c.z-r),*bend,(u+side,c.y+ARM+.03,c.z+r)],.011,8)
    o.finish()
