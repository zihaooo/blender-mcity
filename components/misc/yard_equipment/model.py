"""Movable and pad-mounted equipment around the site. Dimensions in metres."""
import json
from components.misc.cabinet.shell import smooth
from components.misc.drain_end.model import drain_end
from components.misc.junction_box.model import junction_box
from components.misc.turned import turned
from components.street_lamps.pole.foundation import finished_surface, grade
from components.traffic_signs.panel.alphabet import legend
from components.traffic_signs.panel.model import panel
from mcity.blender.parts import Instance, Matrix, Vector, base, cos, direction, np, pi, placements, sin
from . import power, yard_gate
from .fire_equipment import fire_extinguisher, safety_case
from .meter_stand import meter_stand
from .pump_trailer import pump_trailer
from .switch_stand import stand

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


def steel_cabinet(o, foot, w=.90, d=1.45):
    """White case with a low hipped lid and four lifting lugs. Local +X is the plain front, foot the MAP height of its lower edge.

    Read on unrolled photos of both drives; the back and the left side are not visible in any of them."""
    z,h = foot-o.start.z,1.470
    o.box('case','white',(-d/2,0,z+h/2-.10),(d,w,h+.20))
    o.box('door_seam','iron',(-.002,-.010,z+.142),(.010,w-.030,.016))
    for v in (1.170,.490):
        o.rod('lock','iron',(-.001,-.410,z+v),(.005,-.410,z+v),.011,n=14)
    # Raised panels in the middle of the right side, with a seam between the upper and the lower one and a lever at the rear.
    for low,high in ((.012,.285),(.301,1.425)):
        o.box('side_panel','white',(-.730,w/2+.012,z+(low+high)/2),(.800,.030,high-low))
    o.box('panel_seam','iron',(-.730,w/2+.006,z+.293),(.794,.016,.020))
    o.rod('lever_hub','aluminium',(-1.095,w/2+.026,z+.825),(-1.095,w/2+.058,z+.825),.020,n=16)
    o.box('lever','iron',(-1.095,w/2+.052,z+.625),(.024,.014,.380))
    x0,x1,y,low,edge = -d-.040,.040,w/2+.040,z+h,z+h+.070
    o.box('lid','white',((x0+x1)/2,0,(low+edge)/2),(x1-x0,2*y,edge-low))
    ridge = [(-d/2-.28,0,edge+.026),(-d/2+.28,0,edge+.026)]
    o.add('lid_top','white',[(x0,-y,edge),(x1,-y,edge),(x1,y,edge),(x0,y,edge),*ridge],[(3,2,1,0),(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4)])
    for x in (-.030,-d+.030):
        for s in (-1,1):
            o.box('lug','white',(x,s*.395,edge+.030),(.010,.090,.070))
            o.rod('lug_hole','iron',(x-.0056,s*.395,edge+.040),(x+.0056,s*.395,edge+.040),.010,n=14)


def call_post(o, top, slab=None):
    """Emergency post with the word on its front and the call panel in a niche on its right side. top: MAP height of the black
    part, below the clear cap with the blue lamp. Sizes from six November views of the one at the yard gate; the other is the same.
    slab: rear edge, front edge and half width of a concrete slab flush with the lawn, from the middle of the post."""
    if slab:
        back,front,half = slab
        o.box('slab','concrete',((back+front)/2,0,-.09),(front-back,2*half,.21))
    d,w,niche = .239,.249,.045
    v = top-o.start.z
    side = [(-w/2,-.25),(w/2,-.25),(w/2,v-.915),(w/2-niche,v-.885),(w/2-niche,v-.559),(w/2,v-.559),(w/2,v),(-w/2,v)]
    n = len(side)
    o.add('tower','iron',[(x,y,z) for x in (d/2,-d/2) for y,z in side],
          [tuple(range(n)),tuple(range(2*n-1,n-1,-1)),*[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]])
    wall = w/2-niche
    o.box('panel','metal',(0,wall+.002,v-.73),(d-.04,.004,.29))
    o.box('notice','white',(.05,wall+.005,v-.81),(.06,.003,.085))
    o.rod('button','flasher_red',(-.045,wall+.003,v-.825),(-.045,wall+.02,v-.825),.022,n=16)
    for i,letter in enumerate('EMERGENCY'):
        legend(o,letter,d/2+.001,v-.150-.1127*i,.0885,'trim',width=.1,y=-.023)
    o.post('lamp','wrap',0,0,v,v+.115,.081,.079,24)
    o.post('lamp','wrap',0,0,v+.115,v+.143,.079,.058,24)
    # Thick clear cover, open below: its outer and its inner faces.
    for inset in (0,.012):
        o.box('cap','clear',(0,0,v+.084-inset/2),(d-2*inset,w-.004-2*inset,.168-inset))


def light_bollard(o, top, east=0., north=0., base=(0.,0.)):
    """Grey round bollard with a flat dome over a clear ring, on a round concrete footing that stands out of the soil by up to 27 cm.

    x and y of the row are the place of the foot, `top` is the MAP height of the dome; the axis leans by `east` and `north` metres
    per metre of height. The post does not stand in the middle of its footing: `base` is the way from the post to that middle, to
    the east and to the north. The front is always 90, so that local X is east.
    Outline from the mean of 330 rectified strips of both drives."""
    h = top-o.start.z
    seat = h-1.08
    def part(label,mat,profile,n=32):
        turned(o,label,mat,[(h+z,r) for z,r in profile],seat,(east,north),n)
    turned(o,'footing','plinth',[(min(seat,0)-.3,.229),(seat-.016,.229),(seat-.005,.225),(seat,.214)],n=48,at=base)
    part('post','bollard_grey',[(-1.082,.0905),(-.2575,.0905)])
    # Bright cone on a thin plate, over it the lamp holder that hangs from the dome.
    part('reflector','white',[(-.2555,.084),(-.2535,.084),(-.2530,.051),(-.225,.0435),(-.195,.0345),(-.165,.0250),(-.146,.0180)])
    part('lamp_holder','aluminium',[(-.121,.042),(-.0755,.042)])
    part('lamp_plate','white',[(-.127,.056),(-.121,.056)])
    part('lens','clear',[(-.2565,.0925),(-.0775,.0925)])
    steps = [i*pi/16 for i in range(8)]
    part('dome','bollard_grey',[(-.0765,.0915),*[(-.0755+.0755*sin(a),.0925*cos(a)) for a in steps],(0,.004)])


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


def pole_box(o, w, d, h, low):
    """Plain steel case of the south gate on two round posts, below it five conduits that sweep aside into the ground.

    low is the MAP height of the lower edge of the case. The front is one cover with rounded edges, hinged on the left
    and held by four screws; there is no lid, no latch and no handle. Read on unrolled photos of both drives."""
    z = low-o.start.z
    x0,x1 = .025,.025+d
    pipe,grip = .024,.031
    for y,top in ((-.567,.980),(.547,1.030)):
        o.post('post','zinc',0,y,-.35,z+top,pipe,n=20)
        o.post('cap','zinc',0,y,z+top,z+top+.015,pipe,.012,20)
        # Tee fittings hold the two pipes that carry the case.
        for a,b in ((.845,.935),(-.035,.06)):
            o.post('tee','metal',0,y,z+a,z+b,grip,n=20)
    for v in (.905,.018):
        o.rod('rail','zinc',(0,-.567,z+v),(0,.547,z+v),.021,n=16)
    o.box('case','case_white',((x0+x1-.040)/2,0,z+h/2),(x1-.040-x0,w-.006,h-.006))
    # Cover: its bent edges are rounded.
    rings = [(x1-.040,0),(x1-.012,0),(x1-.0035,.0035),(x1,.012)]
    v = [(x,a*(w/2-e),z+h/2+b*(h/2-e)) for x,e in rings for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
    f = [(3,2,1,0),(12,13,14,15)]+[(4*j+i,4*j+(i+1)%4,4*j+4+(i+1)%4,4*j+4+i) for j in range(3) for i in range(4)]
    o.add('cover','case_white',v,f)
    for y,v in ((0,.855),(.402,.778),(.402,.128),(0,.058)):
        o.rod('cover_screw','metal',(x1-.002,y,z+v),(x1+.005,y,z+v),.011,n=12)
    # Dark pane in the side beside the screws.
    o.box('pane_frame','rubber',(x0+.170,w/2,z+.790),(.178,.006,.182))
    o.box('pane','iron',(x0+.170,w/2+.002,z+.790),(.160,.008,.164))
    # Conduits, strapped to a slotted channel between the posts.
    o.box('channel','zinc',(.045,-.010,z-.245),(.041,1.114,.041))
    for x,path in ((.092,[(-.417,0),(-.417,-.35),(-.417,-1)]),
                   (.092,[(-.330,0),(-.330,-.30),(-.326,-.46),(-.285,-.66),(-.250,-.80),(-.23,-1)]),
                   (.092,[(-.252,0),(-.252,-.28),(-.240,-.42),(-.175,-.58),(-.085,-.72),(.02,-.84),(.09,-1)]),
                   (.115,[(-.175,0),(-.175,-.20),(-.155,-.34),(-.085,-.49),(.005,-.64),(.08,-.78),(.13,-1)]),
                   (.075,[(-.097,0),(-.097,-.28),(-.080,-.44),(-.030,-.60),(.035,-.74),(.09,-.86),(.12,-1)])):
        y = path[0][0]
        o.tube('conduit','aluminium',smooth([(.092 if v>-.2 else x,u,z+v) for u,v in path]),.0185,12)
        o.box('strap','metal',(.092,y,z-.245),(.044,.046,.022))
    o.smooth |= {'post','rail','conduit','tee','cover'}


def pad_cabinet(o, w, d, h, top, kind='cabinet'):
    """Closed cabinet on its own slab or a dry transformer on feet. h counts from the bottom of the case at height top."""
    z = top-o.obj.location.z
    if kind=='transformer':
        return transformer(o,w,d,h,z)
    o.box('pad','concrete',(0,0,z-.25),(d+.07,w+.07,.5))
    o.box('case','aluminium',(0,0,z+(h-.083)/2),(d-.024,w-.012,h-.083))
    o.box('hood','aluminium',(0,0,z+h-.040),(d,w,.080))
    o.box('door','aluminium',(d/2-.006,0,z+(h-.083)/2),(.012,w-.1,h-.101))


def transformer(o, w, d, h, z):
    o.box('case','zinc',(0,0,z+(h-.032)/2),(d,w,h-.032))
    o.box('hood','zinc',(0,0,z+h-.016),(d+.012,w+.012,.032))
    for x in (-1,1):
        for y in (-1,1):
            o.box('foot','zinc',(x*(d/2-.05),y*(w/2-.04),z-.12),(.09,.06,.25))
        # Sloping rain hood above the air slots at the front and at the back.
        side = [(d/2-.004,h-.034),(d/2+.095,h-.125),(d/2+.095,h-.150),(d/2+.055,h-.187),(d/2-.004,h-.187)]
        v = [(x*a,y*(w/2+.004),z+b) for y in (-1,1) for a,b in side]
        n = len(side)
        f = [tuple(range(n)),tuple(range(2*n-1,n-1,-1)),*[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]]
        o.add('rain_hood','zinc',v,f if x>0 else [q[::-1] for q in f])
    o.box('maker_plate','divider_yellow',(d/2+.001,0,z+h-.200),(.002,.34,.018))
    for width,low,high in ((.150,.405,.225),(.095,.540,.430)):
        o.box('notice','trim',(d/2+.001,0,z+h-(low+high)/2),(.002,width,low-high))
    o.tube('conduit','trim',[(0,-w/2+.02,z+.135),(.03,-w/2-.08,z+.125),(.10,-w/2-.26,z+.050),(.17,-w/2-.44,z-.060)],.034,16)
    o.smooth |= {'conduit'}


def gate_panel(o, top, low, high):
    """Operator cabinet of the south gate between two posts. top is the MAP height of the posts, low and high
    are the lower and upper edge of the case."""
    top,low,high = (v-o.start.z for v in (top,low,high))
    for y in (-.425,.425):
        o.post('post','zinc',0,y,-.25,top,.03,n=16)
        o.post('cap','zinc',0,y,top,top+.03,.034,.016,16)
    for z in (low+.12,high-.12):
        o.beam('rail','zinc',(.01,-.425,z),(.01,.425,z),.041)
    mid,tall = (low+high)/2,high-low
    o.box('operator','iron',(.1,.012,mid),(.26,.712,tall))
    o.box('door','slate',(.233,.012,mid),(.014,.69,tall-.03))
    o.box('hood','iron',(.115,.012,high+.008),(.3,.73,.016))
    left = -.344
    o.rod('lamp','flasher_red',(.235,left+.055,high-.11),(.255,left+.055,high-.11),.017)
    for y,z,w,h,mat in ((.17,-.12,.05,.035,'aluminium'),(.33,-.075,.09,.06,'white'),(.50,-.13,.1,.16,'iron'),
                        (.505,-.09,.06,.05,'white'),(.46,.06-tall,.1,.07,'white'),(.58,.05-tall,.12,.06,'white')):
        o.box('label',mat,(.244 if mat!='white' else .248,left+y,high+z),(.012,w,h))
    o.box('latch','metal',(.255,left+.665,mid+.02),(.03,.03,.11))
    for y in (.52,.6):
        o.post('conduit','metal',.1,left+y,-.1,low,.021,n=10)


def keypad(o, kind=False, reach=.41, level=None):
    """Key pad on a curved stem. Local +X points at the user. kind: false for a round concrete foot, true for a square
    one, "flush" for a foot level with the ground. reach is the distance from the stem to the middle of the pad,
    level the MAP height of the top of the foot, for a foot that the ground of the model does not meet.
    Sizes from close views of all three at the south gate."""
    if kind == 'flush':
        top = .02
        o.post('base','concrete',0,0,-.3,top,.22,n=28)
    elif kind:
        top = .35
        o.box('base','concrete',(0,0,.12),(.42,.42,.46))
    else:
        top = .23 if level is None else level-o.start.z
        o.post('base','concrete',0,0,-.22,top,.24,n=28)
    o.box('plate','iron',(0,0,top+.02),(.17,.17,.04))
    r,z = .15,top+.9
    o.post('stem','iron',0,0,top,z-r,.03,n=12)
    arc = [(r-r*cos(a),0,z-r+r*sin(a)) for a in np.linspace(0,pi/2,7)]
    for p,q in zip(arc,arc[1:]):
        o.rod('stem','iron',p,q,.03,n=12)
    o.rod('stem','iron',arc[-1],(reach-.06,0,z),.03,n=12)
    # The face with the keys leans back below, so that it can be read from above.
    low,high = z-.13,z+.12
    corners = [(x,y,h) for h,front in ((low,reach+.04),(high,reach+.1))
               for x,y in ((reach-.08,-.12),(front,-.12),(front,.12),(reach-.08,.12))]
    o.add('keypad','iron',corners,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    o.box('keys','aluminium',(reach+.072,0,z),(.012,.11,.09))


def guard_post(o, top):
    """Yellow plastic sleeve with a half-round dome. `top` is the MAP height of the dome."""
    r, h = .067, top-o.start.z
    o.post('post','post_yellow',0,0,-.3,h-r,r,n=24)
    steps = np.linspace(0,pi/2,7)
    for a,b in zip(steps,steps[1:]):
        o.post('dome','post_yellow',0,0,h-r+r*sin(a),h-r+r*sin(b),r*cos(a),max(r*cos(b),.002),24)


def hose_block(o):
    """Concrete block beside the hydrant. The valve that rests on it belongs to the hydrant."""
    o.box('block','concrete',(0,0,.155),(.2,.21,.45))
    o.box('cap','concrete',(0,0,.4025),(.17,.18,.045))
    for z in (.12,.29):
        # Hollow cores of the block, which stands on its end.
        o.box('core','slate',(0,-.1055,z),(.12,.004,.13))


def strut(o, a, b, out):
    """Slotted steel channel, 41 mm square, open on the side out. a and b lie in the middle of the open side."""
    a,b = Vector(a),Vector(b)
    along = (b-a).normalized()
    n = (Vector(out)-along*along.dot(Vector(out))).normalized()
    turn = Matrix((n,along.cross(n),along)).transposed()
    length = (b-a).length
    slots = [[(-.0055,s),(.0055,s),(.0055,s+.021),(-.0055,s+.021)] for s in np.arange(.015,length-.04,.0508)]
    panel(o,'strut','zinc',-.041,0,[(-.0205,0),(.0205,0),(.0205,length),(-.0205,length)],depth=.0025,holes=slots,rotation=turn,origin=a)
    for s in (-1,1):
        o.box('strut','zinc',a+turn@Vector((-.0193,s*.01925,length/2)),(.0386,.0025,length),turn)
        o.box('strut','zinc',a+turn@Vector((-.00125,s*.0145,length/2)),(.0025,.007,length),turn)


def pipe_frame(o, top):
    """Leaning frame of slotted channels that carries a cable box, with a white pipe from the box into the ground.
    top is the MAP height of its upper edge in the middle. Local +X is the open side of the channels, +Y reads right from there."""
    h = top-o.start.z
    ground = -.02
    # Outer edge of the two legs at the ground and at the top: x, y. The rails rise to the right.
    feet,heads = ((.048,-.467),(.0235,.4905)),((-.003,-.487),(-.001,.4895))
    rise = lambda y: .0184*(y/.489)
    def edge(side, z):
        (x0,y0),(x1,y1) = feet[side],heads[side]
        t = (z-ground)/(h-ground)
        return Vector((x0+(x1-x0)*t,y0+(y1-y0)*t-(-1,1)[side]*.0205,z))
    for side in (0,1):
        strut(o,edge(side,-.30),edge(side,h+(-1,1)[side]*.0184),(1,0,0))
    for z in (h-.0205,h-.400,h-1.012):
        a,b = (edge(side,z+(-1,1)[side]*.0184) for side in (0,1))
        d = (b-a).normalized()
        strut(o,a+d*.0205,b-d*.0205,(1,0,0))
        # Plate and four bolts at each end.
        for side,p,q in ((0,a,d),(1,b,-d)):
            o.beam('strut_plate','zinc',p+Vector((.0015,0,0))-q*.018,p+Vector((.0015,0,0))+q*.105,.003,.038)
            low = Vector((.0015,0,-.075 if z>h-.1 else -.055))
            o.box('strut_plate','zinc',p+low,(.0028,.038,.11 if z>h-.1 else .15))
            for w in (Vector((.003,0,0)),q*.045+Vector((.003,0,0)),q*.088+Vector((.003,0,0)),Vector((.003,0,-.055))):
                o.rod('strut_bolt','rust',p+w,p+w+Vector((.007,0,0)),.0105,n=6)
    # Cable box behind the upper rails, its cables on the left side, and the pipe below it.
    o.box('cable_box','radio_grey',(-.095,-.040,h-.200),(.100,.175,.355))
    o.box('cable_box_lid','radio_grey',(-.043,-.040,h-.200),(.004,.183,.363))
    for y,z,k in ((-.155,h-.055,.030),(-.143,h-.100,.026)):
        o.box('cable_plug','iron',(-.080,y,z),(.030,.028,k))
    o.tube('box_cable','wire',[(-.080,-.160,h-.060),(-.080,-.156,h-.110),(-.082,-.143,h-.200),(-.082,-.146,h-.290),(-.085,-.136,h-.345),(-.090,-.120,h-.372)],.0045,8)
    o.tube('conduit','white',[(-.128,-.018,h-.370),(-.105,-.004,h-.90),(-.078,.012,ground),(-.066,.018,-.30)],.0225,16)
    o.tube('box_cable','wire',[(-.105,-.062,h-.370),(-.102,-.052,h-.50),(-.088,-.040,h-.95),(-.070,-.016,ground),(-.066,-.010,-.10)],.002,6)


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


def mailbox(o, d=.56, w=.557):
    """Mail collection box on angle legs. Local +X is the front with the open chute; it stands on the walk."""
    foot = grade(o)
    low,spring,arch = .28,.94,d/2     # the top is a half circle, 1.22 m above the feet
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
    # Between the cheeks the arch is open at the front: a lip, a tray that rises little and the back of the chute.
    top = 1.15
    front = [(d/2,low),(d/2,spring),(-.03,spring+.035),(-.06,spring+arch*sin(top)-.03),*arc(top,pi,23),(-d/2,low)]
    slab('body','mail_blue',front,-w/2+cheek,w/2-cheek)
    o.box('chute_bar','metal',(.09,0,foot+spring+arch-.05),(.012,.12,.012))
    # Door below a rolled seam, with a lock on the left.
    o.box('seam','mail_blue',(d/2+.006,0,foot+.846),(.02,w-.06,.02))
    o.box('door','mail_blue',(d/2+.003,0,foot+.595),(.008,w-2*cheek-.007,.48))
    o.box('door_gap','navy',(d/2+.001,0,foot+.595),(.004,w-2*cheek,.487))
    o.rod('lock','metal',(d/2+.004,-w/2+.08,foot+.595),(d/2+.013,-w/2+.08,foot+.595),.009,n=12)
    for s in (-1,1):
        for u,height in ((1,.825),(-1,.8)):
            # Angle legs run up the corners outside the box.
            # They run on into the walk, which slopes across the four feet.
            o.box('leg','mail_blue',(u*(d/2-.024),s*(w/2+.003),foot+height/2-.02),(.055,.006,height+.04))
            o.box('leg','mail_blue',(u*(d/2+.003),s*(w/2-.021),foot+(low+.3 if u<0 else height)/2-.02),(.006,.054,(low+.3 if u<0 else height)+.04))
            for z in (.31,.54,.78):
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
        z = .706-.0235*i
        strip('postmark','gold',[(a,z+.009*sin((a+.16)*42)) for a in np.linspace(-.162,.016,15)],.0035,.001)
    strip('postmark','gold',[(-.012+.066*cos(t),.659+.07*sin(t)) for t in np.linspace(.35,pi*1.35,17)],.0035,.0016)
    for label,mat,k,lift in (('letter_edge','gold',1.14,.003),('letter','navy',1.,.0045)):
        pts = [at(.083+k*x,.635+k*z,g) for g in (lift,lift-.002) for x,z in BLOCK_M]
        n = len(BLOCK_M)
        o.add(label,mat,pts,[tuple(range(n)),tuple(range(2*n-1,n-1,-1)),*[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]])
    text = o.text('University Mail Service',at(-.004,.556,.002),.031,'gold')
    text.rotation_euler = (pi/2,0,0 if s<0 else pi)


def timber(o, top, length, width, rise=0):
    """Old sleeper laid as an edging, given by the height of the middle of its top and how much its +Y end lies above the
    other one. The soil hides its lower part."""
    z = top-o.obj.location.z
    o.box('timber','driftwood',(0,0,z-.21),(width,length,.42),Matrix.Rotation(np.arctan2(rise,length),3,'X'))


def footing(o, top, radius, bolts=(), stub=None):
    """Round concrete footing that carries nothing. top is its MAP height, bolts and stub are places from its axis along the
    MAP axes: two anchor bolts and the cut end of the conduit (with its radius)."""
    z = top-o.start.z
    o.post('footing','concrete',0,0,min(z,0)-.35,z-.012,radius,n=48)
    o.post('footing','concrete',0,0,z-.012,z,radius,radius-.012,48)
    for x,y in bolts:
        o.post('bolt','iron',x,y,z-.02,z+.045,.011,n=12)
        o.post('nut','iron',x,y,z,z+.018,.021,n=6)
    if stub:
        x,y,r = stub
        o.post('stub','metal',x,y,z-.02,z+.022,r,n=20)
    o.smooth |= {'footing','stub'}


def loose_block(o, top, length, width, height):
    """Concrete block that lies loose on the ground; top is the MAP height of its upper face."""
    z = top-o.start.z
    o.box('block','concrete',(0,0,z-height/2),(length,width,height))


def loose_board(o, stations):
    """Dark sheet with turned-down edges on the ground, one end bent up. stations: front and back point of its top, each x, y (m, MAP) and
    height above the ground."""
    top = finished_surface()
    def at(x,y,h):
        z = base((x,y)).z
        return o.local((x,y,(top.ray_cast((x,y,z+1),(0,0,-1),2)[0] or Vector((0,0,z))).z+h))
    n = len(stations)
    high = [at(*p) for pair in stations for p in pair]
    low = [at(p[0],p[1],-.02) for pair in stations for p in pair]
    faces = []
    for k in range(n-1):
        a,b,c,d = 2*k,2*k+1,2*k+3,2*k+2
        faces += [(a,d,b),(d,c,b)]+[(2*n+a,2*n+b,2*n+c,2*n+d),(a,2*n+a,2*n+d,d),(c,2*n+c,2*n+b,b)]
    e = 2*n-2
    faces += [(0,1,2*n+1,2*n),(e+1,e,2*n+e,2*n+e+1)]
    o.add('board','rail',high+low,faces)


def equipment_slab(o, top, length, width):
    """Level concrete slab under free-standing equipment. top is its MAP height, the length runs along local Y."""
    z,edge = top-o.start.z,.012
    v = [(x*(width/2-c),y*(length/2-c),h) for c,h in ((0,z-.45),(0,z-edge),(edge,z)) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
    f = [(3,2,1,0),(8,9,10,11)]+[(k+i,k+(i+1)%4,k+4+(i+1)%4,k+4+i) for k in (0,4) for i in range(4)]
    o.add('slab','plinth',v,f)


def pipe_post(o, top, lean, r):
    """Bare steel pipe that leans towards local +X by lean metres per metre, with a light bent strip on its tip.
    top is the MAP height of the tip."""
    z = top-o.start.z
    end = z-.170
    o.rod('pipe','zinc',(-.35*lean,0,-.35),(end*lean,0,end),r,n=24)
    o.tube('tip','trim',smooth([(end*lean,0,end-.02),(end*lean+.016,0,end+.07),(end*lean+.045,0,end+.135),(end*lean+.085,0,z)]),.014,10)
    o.smooth |= {'pipe'}


def gate_sensor(o, low, high, eye):
    """Light barrier of the sliding gate: white housing on a cast box over a conduit, with an arm to the end post of the fence.
    Local +X runs along the fence to the gate, +Y to the road; low and high are the MAP heights of the housing. The conduit
    stands at the origin. eye is the MAP height of the round black part on the mesh below the housing."""
    low,high,eye = (v-o.start.z for v in (low,high,eye))
    mid = (low+high)/2
    o.post('conduit','zinc',0,0,-.25,low-.02,.015,n=12)
    o.box('cast_box','zinc',(0,0,low+.045),(.055,.055,.17))
    o.beam('arm','zinc',(0,0,mid+.005),(.13,-.16,mid+.005),.032)
    o.box('neck','zinc',(-.03,-.04,mid-.02),(.05,.05,.05))
    o.box('housing','white',(-.091,-.08,mid),(.145,.08,high-low))
    o.rod('eye','iron',(-.108,-.155,eye),(-.108,-.125,eye),.055)


STANDS = {'stand':stand,'meters':meter_stand}
BUILD = {'dumpster':dumpster,'steel_cabinet':steel_cabinet,'call_post':call_post,'light_bollard':light_bollard,
         'picnic_table':picnic_table,'pump_trailer':pump_trailer,'pole_box':pole_box,'pad_cabinet':pad_cabinet,
         'gate_panel':gate_panel,'keypad':keypad,'guard_post':guard_post,'hose_block':hose_block,'pipe_frame':pipe_frame,'looper_cone':looper_cone,
         'bike_rack':bike_rack,'bar_box':bar_box,'mailbox':mailbox,'timber':timber,
         'pad_transformer':lambda o,make,*size: {'cooler':power.cooler_transformer,'bricks':yard_gate.brick_transformer}[make](o,*size),
         'footing':footing,'loose_block':loose_block,'loose_board':loose_board,'equipment_slab':equipment_slab,'pipe_post':pipe_post,
         'fire_extinguisher':fire_extinguisher,'safety_case':safety_case,'gate_sensor':gate_sensor,'drain_end':drain_end,'junction_box':junction_box,
         **power.BUILD,**yard_gate.BUILD,
         'switch_rack':lambda o,form,*row: STANDS[form](o,*row) if form in STANDS else power.switch_rack(o,form,*row)}


def hose(o, r, mat, points):
    """Hose or cable on the ground. points: x, y (m, MAP) and how high its lower side lies above the ground."""
    rows = np.array([[*p,0][:3] for p in points],float)
    knots = np.r_[0,np.cumsum(np.hypot(*np.diff(rows[:,:2],axis=0).T))]
    pad = np.vstack([2*rows[0]-rows[1],rows,2*rows[-1]-rows[-2]])
    line = []
    for i,(a,b,c,d) in enumerate(zip(pad,pad[1:],pad[2:],pad[3:])):
        n = max(2,int((knots[i+1]-knots[i])/.06))
        for t in np.arange(n)/n:
            line.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t**2+(3*b-a-3*c+d)*t**3))
    line.append(rows[-1])
    top = finished_surface()
    at = []
    for x,y,h in line:
        z = base((x,y)).z
        hit = top.ray_cast((x,y,z+1),(0,0,-1),2)[0]
        at.append(o.local((x,y,max(z,hit.z if hit else z)+max(h,0)+r)))
    o.smooth.add('hose')
    o.tube('hose',mat,at,r,12)


def yard_equipment():
    for kind,x,y,facing,*size in rows['equipment']:
        o = Instance(kind,base((x,y)),direction(facing))
        BUILD[kind](o,*size)
        o.finish()
    o = Instance('drain_pipes',base(rows['pipes'][0][0]))
    pipes(o,rows['pipes'])
    o.finish()
    for r,mat,points in rows['hoses']:
        o = Instance('hose',base(points[0][:2]))
        hose(o,r,mat,points)
        o.finish()
    for a,b in rows['lattice']:
        o = Instance('lattice',base(a),np.arctan2(b[1]-a[1],b[0]-a[0]))
        lattice(o,a,b)
        o.finish()
