"""Mail collection box of the university. Dimensions in metres."""
from components.shared.surface import grade
from mcity.blender.parts import Vector, cos, np, pi, sin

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
