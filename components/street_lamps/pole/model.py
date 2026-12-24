"""Square walk and highway columns, including their monitoring equipment."""
from .foundation import anchor, grade, pier
from mcity.blender.parts import Instance, Matrix, Vector, atan2, base, cos, direction, pi, sin, site
from components.street_lamps.arm.model import arm
from components.street_lamps.luminaire.model import luminaire
from components.misc.pole_hardware.model import guy, weatherhead


# Side of the square columns, and radius of the round ones at the base and at the top.
# Read from the column edges in July photos at six heights.
SIDE = .119
ROUND = (.1,.044)
RADIO = (.155,.099)
# Radius of the timber pole that carries radio 32, at the ground and at the top.
TIMBER = (.138,.089)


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
        if path in ('lighting/arm','lighting/luminaire'):
            verts[:] = [pivot+turn @ (Vector(p)-pivot) for p in verts]


def conduit(o,top):
    """Riser pipe on the tall radio pole, with its bands. All other equipment is placed in devices.json."""
    yaw = direction(268)-direction(site['street_lamps'][23][2])
    way = Vector((cos(yaw),sin(yaw),0))
    for a,b,r in ((-.05,1.77,.039),(1.75,7.9,.032)):
        p,q = (way*(half_width(24,z,top)+r+.002)+Vector((0,0,z)) for z in (a,b))
        o.rod('conduit','zinc',p,q,r,n=20)
    for z in (1.1,1.92,3.15,5.1,6.2,7.85):
        o.post('strap','metal',0,0,z-.011,z+.011,half_width(24,z,top)+.005,n=24)
        r = .039 if z < 1.77 else .032
        o.rod('strap','metal',way*(half_width(24,z,top)+r+.002)+Vector((0,0,z-.011)),way*(half_width(24,z,top)+r+.002)+Vector((0,0,z+.011)),r+.004,n=20)


def timber(o,row):
    """Meter box, white riser and sidewalk guy of the timber pole. The radios are placed in devices.json."""
    x,y,z,bearing = row['box']
    p = o.local((x,y,z))
    out = p.xy.normalized()
    turn = Matrix.Rotation(atan2(out.y,out.x),3,'Z')
    o.box('junction','aluminium',p,(.12,.183,.175),turn)
    o.box('junction_lid','aluminium',p+turn@Vector((.063,0,0)),(.008,.193,.185),turn)
    o.post('riser','zinc',p.x,p.y,-.1,p.z-.08,.024)
    path = [o.local(q) for q in row['conduit']]
    for a,b in zip(path,path[1:]):
        o.rod('conduit','white',a,b,.027,n=20)
    up = (path[2]-path[1]).normalized()
    o.rod('coupling','white',path[1]-up*.05,path[1]+up*.05,.034,n=20)
    for z in (.3,2.9,4.2):
        q = path[0].lerp(path[1],(z-path[0].z)/(path[1].z-path[0].z)) if z<path[1].z else path[1].lerp(path[2],(z-path[1].z)/(path[2].z-path[1].z))
        o.rod('clamp','metal',q-up*.012,q+up*.012,.032,n=20)
    weatherhead(o,path[2],Vector((*path[2].xy,0)).normalized(),.027,.027)
    guy(o,row)


def lamps():
    for i,(x,y,az) in enumerate(site['street_lamps'],1):
        o=Instance('lamp',base((x,y)),direction(az))
        h=site['lamp_exposure'][i-1]+grade(o)
        long_arm=i in LONG_ARMS
        o.obj['variant']='radio' if i==24 else 'long_arm' if long_arm else 'cutoff'
        circular = i in site['round_lamps']
        rise = site['lamp_rise'][i-1]
        top = 9.32+rise
        if i==32:
            # The utility timber and riser are embedded directly in the verge.
            o.post('shaft','wood',0,0,-.21,top,*TIMBER,20)
            timber(o,site['timber_pole'])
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
            luminaire(o,long_arm,rise,arm(o,long_arm,rise,half_width(i,9.2,top),circular))
            if LONG_ARMS.get(i):
                lift(o,LONG_ARMS[i],(.088,0,9.211+rise))
        if i==24:
            conduit(o,top)
        o.finish()
