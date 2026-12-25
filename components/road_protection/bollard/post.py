"""Light bollards, sleeved guard posts and bare pipes. Dimensions in metres."""
from components.shared.curves import smooth
from components.shared.turned import turned
from mcity.blender.parts import base, cos, np, pi, sin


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


def guard_post(o, top):
    """Yellow plastic sleeve with a half-round dome. `top` is the MAP height of the dome."""
    r, h = .067, top-o.start.z
    o.post('post','post_yellow',0,0,-.3,h-r,r,n=24)
    steps = np.linspace(0,pi/2,7)
    for a,b in zip(steps,steps[1:]):
        o.post('dome','post_yellow',0,0,h-r+r*sin(a),h-r+r*sin(b),r*cos(a),max(r*cos(b),.002),24)


def pipe_post(o, top, lean, r):
    """Bare steel pipe that leans towards local +X by lean metres per metre, with a light bent strip on its tip.
    top is the MAP height of the tip."""
    z = top-o.start.z
    end = z-.170
    o.rod('pipe','zinc',(-.35*lean,0,-.35),(end*lean,0,end),r,n=24)
    o.tube('tip','trim',smooth([(end*lean,0,end-.02),(end*lean+.016,0,end+.07),(end*lean+.045,0,end+.135),(end*lean+.085,0,z)]),.014,10)
    o.smooth |= {'pipe'}
