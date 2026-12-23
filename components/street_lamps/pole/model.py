"""Square walk and highway columns, including their monitoring equipment."""
from .foundation import anchor, grade, pier
from parts import Instance, Matrix, base, cos, direction, pi, sin, site
from components.street_lamps.arm.model import arm
from components.street_lamps.luminaire.model import luminaire


def pedestal(o,h,exposed,round_shaft):
    pier(o,h,.305)
    o.obj['base_style'] = 'open' if exposed else 'cover'
    if exposed:
        o.box('plate','metal',(0,0,h+.064),(.305,.305,.034))
        for x in (-.121,.121):
            for y in (-.121,.121):
                anchor(o,x,y,h,h+.081,.012)
        o.box('weld','iron',(0,0,h+.089),(.168,.168,.016))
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


def equipment(o,i):
    path='misc'
    o.post('conduit','metal',-.09,.038,.21,7.49,.012)
    for z in (1.33,1.65,3.23,5.07,7.38):
        o.box('strap','metal',(0,0,z),(.162,.162,.022))
    if i in (2,4,6,7,9,10,11,23,24,27,28,29,38):
        o.box('enclosure','zinc',(-.185,0,1.487),(.21,.321,.421),path=path)
        o.box('cover','aluminium',(-.296,0,1.487),(.024,.323,.426),path=path)
        o.box('latch','iron',(-.314,.123,1.492),(.017,.029,.071),path=path)
    if i==24:
        for j in range(3):
            a=j*2*pi/3
            rot=Matrix.Rotation(a,3,'Z')
            for z in (8.77,9.22):
                o.rod('standoff','zinc',(0,0,z),(.32*cos(a),.32*sin(a),z),.023,path=path)
            o.box('radio_panel','trim',(.35*cos(a),.35*sin(a),9),(.118,.256,.675),rot,path)
            o.post('feeder','wire',.31*cos(a),.31*sin(a),8.53,8.69,.014,path=path)
            o.rod('loop','wire',(.31*cos(a),.31*sin(a),8.54),(0,0,8.36),.014,path=path)
    else:
        for side in (-1,1):
            o.box('bracket','metal',(0,.176*side,7.32),(.106,.351,.036),path=path)
            o.box('camera','trim',(0,.315*side,7.406),(.22,.118,.12),path=path)
            o.rod('lens','iron',(.11,.315*side,7.406),(.147,.315*side,7.406),.047,path=path)
    if i==27:
        o.post('extension','zinc',0,0,9.31,10.17,.039,path=path)
        o.box('sensor','slate',(0,0,10.16),(.23,.18,.13),path=path)


def lamps():
    for i,(x,y,az) in enumerate(site['street_lamps'],1):
        o=Instance('lamp','street_lamp/pole',base((x,y)),direction(az))
        h=site['lamp_exposure'][i-1]+grade(o)
        long_arm=i in (2,3,33,35)
        o.obj['variant']='radio' if i==24 else 'long_arm' if long_arm else 'cutoff'
        circular = i in site['round_lamps']
        if i==32:
            # The utility timber and riser are embedded directly in the verge.
            o.post('shaft','wood',0,0,-.21,9.32,.138,.089,20)
            o.post('riser','zinc',.15,0,-.02,1.1,.024)
            o.box('junction','zinc',(.163,0,1.12),(.12,.183,.21))
            o.obj['base_style']='embedded'
        else:
            bottom = pedestal(o,h,i in site['open_shoe_lamps'],circular)
            if circular:
                o.post('shaft','zinc' if i==24 else 'iron',0,0,bottom,9.32,.099,.069,n=32)
            else:
                o.box('shaft','iron',(0,0,(bottom+9.32)/2),(.152,.152,9.32-bottom))
            o.box('cap','slate',(0,0,9.335),(.163,.163,.033))
            dx = .099 if circular else .076
            o.box('handhole','slate',(dx,0,h+.532),(.015,.079,.184))
            o.box('outlet','metal',(dx+.024,0,h+.533),(.048,.079,.127))
            o.box('cover','cast_alloy',(dx+.051,0,h+.533),(.012,.083,.131))
            for z in (h+.454,h+.612):
                o.rod('screw','zinc',(dx+.006,0,z),(dx+.011,0,z),.005,n=6)
        if i!=24:
            arm(o,long_arm)
            luminaire(o,long_arm)
        if [x,y] in site['instrumented_lamps'] or i in (4,6,7,9,10,11,23,24,27,29,38):
            equipment(o,i)
        o.finish()
