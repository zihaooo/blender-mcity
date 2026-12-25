"""Operator cabinet, key pads and light barrier of the sliding gates. Dimensions in metres."""
from mcity.blender.parts import cos, np, pi, sin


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
