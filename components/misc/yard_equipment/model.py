"""Movable and pad-mounted equipment around the site. Dimensions in metres."""
import json
from parts import Instance, Matrix, Vector, base, cos, direction, np, pi, placements, sin

PANEL = .64      # the control panel is turned off the drawbar
rows = json.loads((placements/'equipment.json').read_text())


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


def steel_cabinet(o, w=.96, d=.75, h=1.52):
    o.box('case','white',(-d/2,0,.04+h/2),(d,w,h))
    o.box('top','trim',(-d/2,0,h+.055),(d+.03,w+.03,.03))
    for y in (-w/4,w/4):
        o.box('door','white',(.008,y,.04+h/2),(.016,w/2-.03,h-.1))
    for y in (-.06,.06):
        o.box('handle','metal',(.03,y,.9),(.03,.02,.16))
    o.box('skid','slate',(-d/2,0,.02),(d-.06,w-.06,.06))


def call_post(o, h=2.0):
    o.box('pad','concrete',(0,0,-.02),(.6,.6,.12))
    o.box('tower','iron',(0,0,h/2-.08),(.28,.3,h-.2))
    o.box('beacon','banner_blue',(0,0,h-.11),(.14,.16,.14))
    o.box('cap','trim',(0,0,h-.02),(.22,.24,.04))
    o.box('speaker','slate',(.02,.18,1.2),(.24,.06,1.0))
    text = o.text('EMERGENCY',(.145,0,1.2),.17,'trim')
    text.rotation_euler = (text.rotation_euler.to_matrix()@Matrix.Rotation(-pi/2,3,'Z')).to_euler()


def light_bollard(o, h=1.1):
    """Pale round bollard: a half-round dome over a clear ring, with a bright reflector cone that flares down inside it."""
    r = .085
    ring, neck = h-.265, h-r
    o.post('footing','concrete',0,0,-.2,.03,.17,n=20)
    o.post('post','aluminium',0,0,.03,ring,r,n=24)
    o.post('reflector','white',0,0,ring,h-.135,r*.94,.02,24)
    o.post('lamp','white',0,0,h-.135,neck,.032,n=16)
    o.post('lens','clear',0,0,ring,neck,r*.98,n=24)
    steps = np.linspace(0,pi/2,7)
    for a,b in zip(steps,steps[1:]):
        o.post('dome','aluminium',0,0,neck+r*sin(a),neck+r*sin(b),r*cos(a),max(r*cos(b),.002),24)


def picnic_table(o):
    """Local Y runs along the boards."""
    for x in (-.29,-.1,.1,.29):
        o.box('top','aluminium',(x,0,.76),(.18,2.44,.04))
    for x in (-.74,.74):
        o.box('bench','aluminium',(x,0,.45),(.25,2.44,.04))
    for y in (-.87,.87):
        o.beam('bench_rail','zinc',(-.8,y,.41),(.8,y,.41),.045)
        o.beam('top_rail','zinc',(-.36,y,.72),(.36,y,.72),.045)
        for s in (-1,1):
            o.rod('leg','zinc',(.3*s,y,.72),(.74*s,y,0),.024,n=10)
        o.rod('stay','zinc',(0,y,.44),(0,y*.35,.73),.016,n=8)


def pump_trailer(o):
    """Local +X runs along the drawbar towards the coupler."""
    # Frame, axle and wheels.
    o.beam('drawbar','zinc',(-.35,0,.42),(1.55,0,.42),.09,.075)
    o.rod('coupler','metal',(1.5,0,.45),(1.68,0,.45),.055)
    o.post('jack','zinc',1.22,0,-.05,1.0,.035,n=12)
    o.box('jack_foot','zinc',(1.22,0,-.05),(.2,.2,.02))
    o.beam('axle','zinc',(-.4,-.6,.32),(-.4,.6,.32),.07)
    for y in (-.66,.66):
        o.rod('tyre','rubber',(-.4,y-.09,.3),(-.4,y+.09,.3),.31,n=28)
        o.rod('rim','aluminium',(-.4,y-.095,.3),(-.4,y+.095,.3),.17,n=20)
    # Vertical motor over a yellow pump casing.
    o.post('casing','gold',-.32,0,.36,.62,.17,n=20)
    o.post('neck','gold',-.32,0,.62,.88,.13,n=20)
    o.post('flange','iron',-.32,0,.88,.92,.2,n=20)
    o.post('motor','aluminium',-.32,0,.92,1.42,.175,n=24)
    for k in range(12):
        a = k*pi/6
        o.box('fin','zinc',(-.32+.18*cos(a),.18*sin(a),1.12),(.02,.02,.34),Matrix.Rotation(a,3,'Z'))
    o.post('cowl','trim',-.32,0,1.42,1.5,.19,.12,24)
    o.post('rain_cap','aluminium',-.32,0,1.53,1.55,.19,n=24)
    # Control panel with two rows of buttons.
    turn = Matrix.Rotation(PANEL,3,'Z')
    def at(x,y,z):
        return turn@Vector((x,y,0))+Vector((.095,0,z))
    o.box('stand','zinc',at(-.23,0,.62),(.05,.5,.5),turn)
    o.box('control_panel','aluminium',at(-.11,0,.94),(.2,.54,.7),turn)
    o.box('panel_door','trim',at(-.004,0,.94),(.012,.52,.68),turn)
    for row,z in enumerate((.94,.84)):
        for y in (-.16,-.06,.04,.14):
            o.rod('button','vermilion' if row==0 else 'iron',at(.002,y,z),at(.02,y,z),.02,n=12)
    o.rod('isolator','vermilion',at(.002,-.2,1.12),at(.03,-.2,1.12),.035,n=12)
    # Coiled supply hose hung beside the panel.
    points = [Vector((.02+.015*(k//24),-.47-.012*(k%5),.68))+Vector((.2*cos(k*pi/12),0,.36*sin(k*pi/12))) for k in range(73)]
    for p,q in zip(points,points[1:]):
        o.rod('hose','wire',p,q,.025,n=8)
    o.rod('hanger','zinc',(.02,-.1,1.0),(.02,-.46,1.0),.018)


def pole_box(o, w, d, h, z):
    """Weather box between two channel posts."""
    for y in (-w/2-.05,w/2+.05):
        o.box('channel','zinc',(0,y,(z+h)/2+.05),(.045,.045,z+h+.1))
    for v in (z+.1,z+h-.1):
        o.beam('rail','zinc',(-.03,-w/2-.12,v),(-.03,w/2+.12,v),.041)
    o.box('case','zinc',(.02+d/2,0,z+h/2),(d,w,h))
    o.box('door','aluminium',(.03+d,0,z+h/2),(.02,w-.06,h-.08))
    o.box('hood','aluminium',(.02+d/2,0,z+h+.015),(d+.06,w+.05,.03))
    o.box('latch','iron',(.05+d,w/2-.09,z+h/2),(.03,.03,.12))
    o.post('conduit','metal',.02+d/2,0,-.05,z,.028,n=10)


def pad_cabinet(o, w, d, h):
    o.box('pad','concrete',(0,0,.03),(d+.2,w+.2,.16))
    o.box('case','zinc',(0,0,.11+h/2),(d,w,h))
    o.box('hood','aluminium',(0,0,.12+h),(d+.06,w+.06,.05))
    for y in (-w/4,w/4):
        o.box('door','aluminium',(d/2+.008,y,.11+h/2),(.016,w/2-.04,h-.12))


def gate_panel(o):
    """Operator cabinet of the south gate between two posts."""
    for y in (-.45,.45):
        o.post('post','zinc',0,y,-.2,1.7,.044,n=16)
        o.post('cap','zinc',0,y,1.7,1.74,.048,.02,16)
    for z in (.7,1.45):
        o.beam('rail','zinc',(.05,-.45,z),(.05,.45,z),.041)
    o.box('operator','iron',(.2,0,1.08),(.26,.8,1.05))
    o.box('door','slate',(.335,0,1.08),(.016,.74,.98))
    o.box('latch','metal',(.35,.3,1.08),(.02,.04,.12))
    o.post('conduit','metal',.2,-.2,-.05,.56,.025,n=10)


def keypad(o, square=False):
    """Drive-up keypad on a curved stem. Local +X points at the lane."""
    if square:
        o.box('base','concrete',(0,0,.12),(.42,.42,.46))
    else:
        o.post('base','concrete',0,0,-.15,.3,.24,n=28)
    top = .3 if not square else .35
    o.box('plate','iron',(0,0,top+.02),(.17,.17,.04))
    o.post('stem','iron',0,0,top,1.06,.032,n=12)
    arc = [(.22-.22*cos(a),0,1.06+.2*sin(a)) for a in np.linspace(0,pi/2,7)]
    for p,q in zip(arc,arc[1:]):
        o.rod('stem','iron',p,q,.032,n=12)
    o.rod('stem','iron',arc[-1],(.4,0,1.26),.032,n=12)
    o.box('keypad','iron',(.48,0,1.2),(.16,.24,.36))
    o.box('keys','aluminium',(.565,0,1.2),(.012,.13,.17))


def guard_post(o, h=1.4):
    o.post('post','post_yellow',0,0,-.3,h-.06,.084,n=24)
    o.post('dome','post_yellow',0,0,h-.06,h,.084,.04,24)


def hose_block(o):
    """Concrete block beside the hydrant. The valve that rests on it belongs to the hydrant."""
    o.box('block','concrete',(0,0,.155),(.2,.21,.45))
    o.box('cap','concrete',(0,0,.4025),(.17,.18,.045))
    for z in (.12,.29):
        # Hollow cores of the block, which stands on its end.
        o.box('core','slate',(0,-.1055,z),(.12,.004,.13))


def pipe_frame(o, w=1.1, h=1.3):
    for y in (-w/2,w/2):
        o.post('leg','bronze',0,y,-.2,h,.03,n=12)
    for z in (.3,.92,h):
        o.rod('rail','bronze',(0,-w/2,z),(0,w/2,z),.026,n=12)
    o.post('stile','bronze',0,0,-.1,h,.022,n=12)
    o.box('plate','aluminium',(.03,0,1.13),(.01,.18,.28))


def bike_rack(o, length=3.05):
    """Straight schoolyard rack. Local Y runs along the rails."""
    for y in (-length/2,length/2):
        o.post('post','iron',0,y,0,.74,.03,n=12)
        o.rod('foot','iron',(-.3,y,.03),(.3,y,.03),.024,n=10)
    for z in (.12,.69):
        o.rod('rail','iron',(0,-length/2,z),(0,length/2,z),.024,n=10)
    for y in np.linspace(-length/2,length/2,21)[1:-1]:
        o.post('bar','iron',0,y,.12,.69,.011,n=8)


def bar_box(o):
    """Weathered counter-height box on four short legs."""
    for z in np.linspace(.23,.93,7):
        o.box('board','driftwood',(0,0,z),(.56,.56,.108))
    o.box('core','bark',(0,0,.56),(.54,.54,.8))
    o.box('top','driftwood',(0,0,1.02),(.76,.76,.05))
    for x in (-.24,.24):
        for y in (-.24,.24):
            o.box('leg','driftwood',(x,y,.08),(.09,.09,.18))


def lattice(o, length):
    """Diagonal lattice between two rails. Local X runs along the panel."""
    low,high = .2,.88
    for z in (low,high):
        o.box('rail','driftwood',(length/2,0,z),(length,.09,.09))
    span = high-low
    for s,y in ((1,-.012),(-1,.012)):
        for u in np.arange(-span,length,.16):
            a,b = max(u,0),min(u+span,length)
            if b-a < .03:
                continue
            z = [low+(v-u) if s>0 else high-(v-u) for v in (a,b)]
            o.beam('lath','driftwood',(a,y,z[0]),(b,y,z[1]),.012,.04)


def looper_cone(o, h=1.07):
    """Slim trailblazer cone with a grab loop and two reflective bands."""
    o.post('foot','rubber',0,0,-.02,.05,.12,.11,8)
    def radius(z):
        return .092-.05*z/h
    levels = [(.05,.1,'work_orange'),(.1,.27,'white'),(.27,.51,'work_orange'),(.51,.68,'white'),(.68,.96,'work_orange')]
    for a,b,mat in levels:
        o.post('body',mat,0,0,a,b,radius(a),radius(b),20)
    o.post('neck','work_orange',0,0,.96,1.01,.03,.024,16)
    arc = [(0,.036*cos(a),1.035+.036*np.sin(a)) for a in np.linspace(-pi/2,3*pi/2,17)]
    for p,q in zip(arc,arc[1:]):
        o.rod('loop','work_orange',p,q,.011,n=8)


def pipes(o, ends):
    """Loose white drain pipes lying in the grass."""
    for a,b in ends:
        p,q = (o.local(base(end,.05)) for end in (a,b))
        o.rod('pipe','white',p,q,.055,n=16)
        t = (q-p).normalized()
        o.rod('bell','white',p-.02*t,p+.12*t,.064,n=16)


def mailbox(o, w=.52, d=.55, h=1.2):
    """Collection box: round top across the depth, four legs, chute in the front."""
    r,low = d/2,.27
    profile = [(r,low),(r,h-r),*[(r*np.cos(a),h-r+r*np.sin(a)) for a in np.linspace(0,pi,17)[1:-1]],(-r,h-r),(-r,low)]
    n = len(profile)
    o.add('body','siding',[(x,y,z) for y in (-w/2,w/2) for x,z in profile],
          [tuple(range(n)),tuple(range(2*n-1,n-1,-1)),*[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]])
    for x in (-r+.03,r-.03):
        for y in (-w/2+.03,w/2-.03):
            o.box('leg','siding',(x,y,low/2),(.05,.05,low+.02))
    o.box('chute','iron',(r*.86,0,h-r*.55),(.03,w-.12,.2),Matrix.Rotation(-.55,3,'Y'))
    o.box('handle','metal',(r*.86+.03,0,h-r*.55-.08),(.03,w-.2,.03))
    o.box('door','siding',(r+.004,0,low+.24),(.012,w-.08,.4))
    for side in (-1,1):
        # Flag with the block M, low on the rear half.
        for k in range(5):
            o.box('flag','gold',(-.07,side*(w/2+.004),low+.27+.025*k),(.2,.006,.01))
        o.box('mark','iron',(-.13,side*(w/2+.007),low+.32),(.07,.006,.07))


def timber(o, top, length, width):
    """Old sleeper laid as an edging, given by the height of its top. The soil hides its lower part."""
    z = top-o.obj.location.z
    o.box('timber','driftwood',(0,0,z-.21),(width,length,.42))


BUILD = {'dumpster':dumpster,'steel_cabinet':steel_cabinet,'call_post':call_post,'light_bollard':light_bollard,
         'picnic_table':picnic_table,'pump_trailer':pump_trailer,'pole_box':pole_box,'pad_cabinet':pad_cabinet,
         'gate_panel':gate_panel,'keypad':keypad,'guard_post':guard_post,'hose_block':hose_block,'pipe_frame':pipe_frame,'looper_cone':looper_cone,
         'bike_rack':bike_rack,'bar_box':bar_box,'mailbox':mailbox,'timber':timber}
# Kinds that belong to another branch of the scene hierarchy.
HOME = {'looper_cone':'traffic_sign/channelizer'}


def yard_equipment():
    for kind,x,y,facing,*size in rows['equipment']:
        o = Instance(kind,HOME.get(kind,'misc'),base((x,y)),direction(facing))
        BUILD[kind](o,*size)
        o.finish()
    o = Instance('drain_pipes','misc',base(rows['pipes'][0][0]))
    pipes(o,rows['pipes'])
    o.finish()
    for a,b in rows['lattice']:
        o = Instance('lattice','misc',base(a),np.arctan2(b[1]-a[1],b[0]-a[0]))
        lattice(o,(Vector(b)-Vector(a)).length)
        o.finish()
