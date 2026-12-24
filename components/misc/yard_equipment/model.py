"""Movable and pad-mounted equipment around the site. Dimensions in metres."""
import json
from components.street_lamps.pole.foundation import grade
from mcity.blender.parts import Instance, Matrix, Vector, base, cos, direction, np, pi, placements, sin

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


def light_bollard(o, lift=0, h=1.1):
    """Pale round bollard: a half-round dome over a clear ring, with a bright reflector cone that flares down inside it.

    Each footing stands out of the soil by its own amount, `lift` more than the usual 3 cm."""
    r, h, seat = .085, h+lift, .03+lift
    ring, neck = h-.265, h-r
    o.post('footing','concrete',0,0,-.25,seat,.228,n=32)
    o.post('post','metal',0,0,seat,ring,r,n=24)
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
    """Weathered hollow box of seven boards on four legs, open at the top inside a flat frame. Heights from the pavement."""
    z0 = grade(o)
    low,high,half,out = z0+.22,z0+1.205,.30,.40
    pitch = (high-low)/7
    for k in range(7):
        z = low+(k+.5)*pitch
        for s in (-1,1):
            o.box('board','driftwood',(s*(half-.0125),0,z),(.025,2*half,pitch-.006))
            o.box('board','driftwood',(0,s*(half-.0125),z),(2*half-.05,.025,pitch-.006))
    o.box('core','bark',(0,0,(low+high)/2-.05),(2*half-.055,2*half-.055,high-low-.12))
    for x in (-1,1):
        o.box('top','driftwood',(x*(out-.08),0,high+.021),(.16,2*out,.042))
        o.box('top','driftwood',(0,x*(out-.08),high+.021),(2*out-.32,.16,.042))
        for y in (-1,1):
            o.box('leg','driftwood',(x*(half-.07),y*(half-.07),(z0-.03+low+.1)/2),(.09,.09,low+.13-z0))


def lattice(o, a, b):
    """Diagonal lattice between two rails from a to b. Local X runs along the panel, heights from the pavement."""
    length = (Vector(b)-Vector(a)).length
    start = grade(o)
    slope = (base(b).z-base(a).z)/length
    low,high = .457,1.072
    at = lambda x,y,z: (x,y,start+slope*x+z)
    for z in (low,high):
        o.beam('rail','driftwood',at(0,0,z),at(length,0,z),.09,.14)
    span = high-low
    for s,y in ((1,-.012),(-1,.012)):
        for u in np.arange(-span,length,.16):
            p,q = max(u,0),min(u+span,length)
            if q-p < .03:
                continue
            z = [low+(v-u) if s>0 else high-(v-u) for v in (p,q)]
            o.beam('lath','driftwood',at(p,y,z[0]),at(q,y,z[1]),.012,.04)


def looper_cone(o, lift=0, lean=(0,0)):
    """Slim trailblazer cone, 1.16 m high, with a grab loop and four reflective bands. `lift` is the height of the
    lawn above the bare ground, `lean` the offset of the axis per metre of height, east and north."""
    turn = o.obj.rotation_euler.z
    lean = (cos(turn)*lean[0]+np.sin(turn)*lean[1],cos(turn)*lean[1]-np.sin(turn)*lean[0])
    def axis(z):
        return lean[0]*z,lean[1]*z,lift+z
    def post(label,mat,a,b,r,s,n=24):
        o.rod(label,mat,axis(a),axis(b),r,s,n)
    def radius(z):
        return .094-.044*z
    post('foot','rubber',-.03,.045,.14,.125,8)
    for a,b,mat in ((.03,.19,'work_orange'),(.19,.355,'white'),(.355,.4,'work_orange'),(.4,.56,'gold'),(.56,.62,'work_orange'),
                    (.62,.77,'white'),(.77,.82,'work_orange'),(.82,.98,'gold'),(.98,1.035,'work_orange')):
        sheet = 0 if mat=='work_orange' else .001
        post('body' if mat=='work_orange' else 'band',mat,a,b,radius(a)+sheet,radius(b)+sheet)
    # Loop between two short necks, closed by a round knob.
    post('neck','work_orange',1.035,1.055,.047,.03,16)
    loop = [Vector(axis(1.082))+Vector((0,.027*cos(a),.03*np.sin(a))) for a in np.linspace(-pi/2,3*pi/2,21)]
    o.tube('loop','work_orange',loop,.011,8)
    post('neck','work_orange',1.108,1.125,.016,.024,16)
    post('knob','work_orange',1.125,1.145,.033,.033,16)
    post('knob','work_orange',1.145,1.158,.033,.018,16)


def pipes(o, ends):
    """Loose white drain pipes lying in the grass."""
    for a,b in ends:
        p,q = (o.local(base(end,.05)) for end in (a,b))
        o.rod('pipe','white',p,q,.055,n=16)
        t = (q-p).normalized()
        o.rod('bell','white',p-.02*t,p+.12*t,.064,n=16)


# Slab-serif M, counter-clockwise.
BLOCK_M = [(-.066,-.05),(-.026,-.05),(-.026,-.03),(-.034,-.03),(-.034,.008),(0,-.04),(.034,.008),(.034,-.03),
           (.026,-.03),(.026,-.05),(.066,-.05),(.066,-.03),(.056,-.03),(.056,.03),(.066,.03),(.066,.05),
           (.032,.05),(0,.003),(-.032,.05),(-.066,.05),(-.066,.03),(-.056,.03),(-.056,-.03),(-.066,-.03)]


def mailbox(o, d=.56, w=.561, h=1.2):
    """Mail collection box on angle legs. Local +X is the front with the open chute; it stands on the walk."""
    foot = grade(o)
    low,spring,arch = .27,.891,.309
    cheek = .05
    def arc(a,b,n):
        return [(d/2*cos(t),spring+arch*sin(t)) for t in np.linspace(a,b,n)]
    def slab(label,mat,shape,v0,v1):
        """Closed plate between two planes of constant y; the outline runs from the front over the top."""
        n = len(shape)
        o.add(label,mat,[(x,v,foot+z) for v in (v0,v1) for x,z in shape],
              [tuple(range(n)),tuple(range(2*n-1,n-1,-1)),*[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]])
    whole = [(d/2,low),*arc(0,pi,33),(-d/2,low)]
    for s in (-1,1):
        slab('cheek','mail_blue',whole,min(s*w/2,s*(w/2-cheek)),max(s*w/2,s*(w/2-cheek)))
    # Between the cheeks the arch is open at the front: a lip, a sloping tray and the back of the chute.
    lip,top = .2,1.15
    front = [(d/2,low),*arc(0,lip,4),(-.03,spring+.14),(-.06,spring+arch*sin(top)-.03),*arc(top,pi,23),(-d/2,low)]
    slab('body','mail_blue',front,-w/2+cheek,w/2-cheek)
    o.box('chute_bar','metal',(.09,0,foot+spring+arch-.05),(.012,.12,.012))
    # Door below a rolled seam, with a lock on the left.
    o.box('seam','mail_blue',(d/2+.006,0,foot+.818),(.02,w-.06,.022))
    o.box('door','mail_blue',(d/2+.003,0,foot+.565),(.008,w-2*cheek-.012,.44))
    o.box('door_gap','iron',(d/2+.001,0,foot+.565),(.004,w-2*cheek,.452))
    o.rod('lock','metal',(d/2+.004,-w/2+.095,foot+.58),(d/2+.013,-w/2+.095,foot+.58),.009,n=12)
    for s in (-1,1):
        for u,height in ((1,.83),(-1,.8)):
            # Angle legs run up the corners outside the box.
            # They run on into the walk, which slopes across the four feet.
            o.box('leg','mail_blue',(u*(d/2-.024),s*(w/2+.003),foot+height/2-.02),(.055,.006,height+.04))
            o.box('leg','mail_blue',(u*(d/2+.003),s*(w/2-.021),foot+(low+.3 if u<0 else height)/2-.02),(.006,.054,(low+.3 if u<0 else height)+.04))
            for z in (.31,.55,.77):
                o.rod('rivet','metal',(u*(d/2-.024),s*(w/2+.005),foot+z),(u*(d/2-.024),s*(w/2+.009),foot+z),.006,n=8)
        logo(o,s,w/2+.001,foot)


def logo(o,s,face,foot):
    """Wavy cancellation lines and a block M over two words. It reads from left to right on both sides."""
    def at(a,z,lift=.002):
        # a runs to the right as seen from outside.
        return Vector((-s*a,s*(face+lift),foot+z))
    def strip(label,mat,points,half,lift):
        for p,q in zip(points,points[1:]):
            o.beam(label,mat,at(*p,lift),at(*q,lift),.002,2*half)
    for i in range(5):
        z = .688-.021*i
        strip('postmark','gold',[(a,z+.009*sin((a+.16)*42)) for a in np.linspace(-.162,.016,15)],.0035,.001)
    strip('postmark','gold',[(-.012+.062*cos(t),.655+.066*sin(t)) for t in np.linspace(.35,pi*1.35,17)],.0035,.0016)
    for label,mat,k,lift in (('letter_edge','gold',1.14,.003),('letter','navy',1.,.0045)):
        pts = [at(.083+k*x,.635+k*z,g) for g in (lift,lift-.002) for x,z in BLOCK_M]
        n = len(BLOCK_M)
        o.add(label,mat,pts,[tuple(range(n)),tuple(range(2*n-1,n-1,-1)),*[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]])
    text = o.text('University Mail Service',at(-.004,.535,.002),.031,'gold')
    text.rotation_euler = (pi/2,0,0 if s<0 else pi)


def timber(o, top, length, width):
    """Old sleeper laid as an edging, given by the height of its top. The soil hides its lower part."""
    z = top-o.obj.location.z
    o.box('timber','driftwood',(0,0,z-.21),(width,length,.42))


BUILD = {'dumpster':dumpster,'steel_cabinet':steel_cabinet,'call_post':call_post,'light_bollard':light_bollard,
         'picnic_table':picnic_table,'pump_trailer':pump_trailer,'pole_box':pole_box,'pad_cabinet':pad_cabinet,
         'gate_panel':gate_panel,'keypad':keypad,'guard_post':guard_post,'hose_block':hose_block,'pipe_frame':pipe_frame,'looper_cone':looper_cone,
         'bike_rack':bike_rack,'bar_box':bar_box,'mailbox':mailbox,'timber':timber}


def yard_equipment():
    for kind,x,y,facing,*size in rows['equipment']:
        o = Instance(kind,base((x,y)),direction(facing))
        BUILD[kind](o,*size)
        o.finish()
    o = Instance('drain_pipes',base(rows['pipes'][0][0]))
    pipes(o,rows['pipes'])
    o.finish()
    for a,b in rows['lattice']:
        o = Instance('lattice',base(a),np.arctan2(b[1]-a[1],b[0]-a[0]))
        lattice(o,a,b)
        o.finish()
