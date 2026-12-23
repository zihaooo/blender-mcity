"""Square walk and highway columns, including their monitoring equipment."""
from .foundation import anchor, grade, pier
from parts import Instance, Matrix, Vector, base, cos, direction, pi, sin, site
from components.street_lamps.arm.model import arm
from components.street_lamps.luminaire.model import luminaire


# Side of the square columns, and radius of the round ones at the base and at the top.
# Read from the column edges in July photos at six heights.
SIDE = .119
ROUND = (.1,.044)
RADIO = (.155,.099)


def half_width(i,z,top):
    """Distance from the axis to the face of column i at height z."""
    if i not in site['round_lamps']:
        return SIDE/2
    a,b = RADIO if i==24 else ROUND
    return a+(b-a)*min(max(z/top,0),1)


def pedestal(o,h,exposed,round_shaft):
    pier(o,h,.305)
    o.obj['base_style'] = 'open' if exposed else 'cover'
    if exposed:
        o.box('plate','metal',(0,0,h+.064),(.305,.305,.034))
        for x in (-.121,.121):
            for y in (-.121,.121):
                anchor(o,x,y,h,h+.081,.012)
        o.box('weld','iron',(0,0,h+.089),(.136,.136,.016))
        return h+.081
    # Folded cover with a narrow top bevel, corner seam and retaining screws.
    o.box('shoe','iron',(0,0,h+.069),(.289,.289,.138))
    corners = [(s*r,t*r,h+z) for z,r in ((.138,.1445),(.155,.126))
               for s,t in ((1,1),(-1,1),(-1,-1),(1,-1))]
    o.add('shoulder','iron',corners,[(3,2,1,0),(4,5,6,7)]+
          [(i,(i+1)%4,4+(i+1)%4,4+i) for i in range(4)])
    for s in (-1,1):
        o.box('joint','slate',(s*.145,0,h+.069),(.002,.003,.136))
        for t in (-1,1):
            o.rod('rivet','metal',(s*.144,.102*t,h+.105),(s*.148,.102*t,h+.105),.004,n=8)
    if round_shaft:
        o.post('socket','iron',0,0,h+.155,h+.174,.112,n=24)
    return h+.154


# Upward tilt of the fixture on each long arm, in degrees, read from side views.
LONG_ARMS = {2:8.5, 3:3, 33:0, 35:3}


def lift(o,degrees,pivot):
    """Tilt the arm and its fixture about the cleat on the pole."""
    turn, pivot = Matrix.Rotation(-degrees*pi/180,3,'Y'), Vector(pivot)
    for (path,_,_),(verts,_) in o.parts.items():
        if path in ('street_lamp/arm','street_lamp/luminaire'):
            verts[:] = [pivot+turn @ (Vector(p)-pivot) for p in verts]


def equipment(o,i,rise=0):
    path='misc'
    half = [half_width(i,z,9.32+rise) for z in (.21,1.5,7.49)]
    o.rod('conduit','metal',(-half[0]-.013,.038,.21),(-half[2]-.013,.038,7.49),.012,n=12)
    for z in (1.33,1.65,3.23,5.07,7.38):
        w = half_width(i,z,9.32+rise)+.005
        if i in site['round_lamps']:
            o.post('strap','metal',0,0,z-.011,z+.011,w,n=24)
        else:
            o.box('strap','metal',(0,0,z),(2*w,2*w,.022))
    if i==11:
        # Its boxes and cameras differ and are placed one by one in devices.json.
        return
    if i in (2,4,6,7,9,10,23,24,27,28,29,38):
        o.box('enclosure','zinc',(-half[1]-.109,0,1.487),(.21,.321,.421),path=path)
        o.box('cover','aluminium',(-half[1]-.22,0,1.487),(.024,.323,.426),path=path)
        o.box('latch','iron',(-half[1]-.238,.123,1.492),(.017,.029,.071),path=path)
    if i==24:
        for j in range(3):
            a=j*2*pi/3
            rot=Matrix.Rotation(a,3,'Z')
            for z in (8.77+rise,9.22+rise):
                o.rod('standoff','zinc',(0,0,z),(.4*cos(a),.4*sin(a),z),.023,path=path)
            o.box('radio_panel','trim',(.42*cos(a),.42*sin(a),9+rise),(.13,.30,.72),rot,path)
            o.post('feeder','wire',.36*cos(a),.36*sin(a),8.53+rise,8.69+rise,.014,path=path)
            o.rod('loop','wire',(.36*cos(a),.36*sin(a),8.54+rise),(0,0,8.36+rise),.014,path=path)
    else:
        for side in (-1,1):
            o.box('bracket','metal',(0,.176*side,7.32),(.106,.351,.036),path=path)
            o.box('camera','trim',(0,.315*side,7.406),(.22,.118,.12),path=path)
            o.rod('lens','iron',(.11,.315*side,7.406),(.147,.315*side,7.406),.047,path=path)
    if i==27:
        o.post('extension','zinc',0,0,9.31+rise,10.17+rise,.039,path=path)
        o.box('sensor','slate',(0,0,10.16+rise),(.23,.18,.13),path=path)


def lamps():
    for i,(x,y,az) in enumerate(site['street_lamps'],1):
        o=Instance('lamp','street_lamp/pole',base((x,y)),direction(az))
        h=site['lamp_exposure'][i-1]+grade(o)
        long_arm=i in LONG_ARMS
        o.obj['variant']='radio' if i==24 else 'long_arm' if long_arm else 'cutoff'
        circular = i in site['round_lamps']
        rise = site['lamp_rise'][i-1]
        top = 9.32+rise
        if i==32:
            # The utility timber and riser are embedded directly in the verge.
            o.post('shaft','wood',0,0,-.21,top,.138,.089,20)
            o.post('riser','zinc',.15,0,-.02,1.1,.024)
            o.box('junction','zinc',(.163,0,1.12),(.12,.183,.21))
            # No fixture is left on this pole, only a small receiver near its top.
            o.box('receiver','slate',(.155,0,top-.27),(.13,.17,.3),path='misc')
            o.obj['base_style']='embedded'
        else:
            bottom = pedestal(o,h,i in site['open_shoe_lamps'],circular)
            if circular:
                o.post('shaft','zinc' if i==24 else 'iron',0,0,bottom,top,*(RADIO if i==24 else ROUND),n=32)
            else:
                o.box('shaft','iron',(0,0,(bottom+top)/2),(SIDE,SIDE,top-bottom))
            if circular:
                o.post('cap','slate',0,0,top-.002,top+.031,half_width(i,top,top)+.006,n=32)
            else:
                o.box('cap','slate',(0,0,top+.015),(SIDE+.011,SIDE+.011,.033))
            dx = half_width(i,h+.532,top)
            o.box('handhole','slate',(dx,0,h+.532),(.015,.079,.184))
            o.box('outlet','metal',(dx+.024,0,h+.533),(.048,.079,.127))
            o.box('cover','cast_alloy',(dx+.051,0,h+.533),(.012,.083,.131))
            for z in (h+.454,h+.612):
                o.rod('screw','zinc',(dx+.006,0,z),(dx+.011,0,z),.005,n=6)
        if i not in (24,32):
            arm(o,long_arm,rise,half_width(i,9.2,top))
            luminaire(o,long_arm,rise)
            if LONG_ARMS.get(i):
                lift(o,LONG_ARMS[i],(.088,0,9.211+rise))
        if [x,y] in site['instrumented_lamps'] or i in (4,6,7,9,10,11,23,24,27,29,38):
            equipment(o,i,rise)
        o.finish()
