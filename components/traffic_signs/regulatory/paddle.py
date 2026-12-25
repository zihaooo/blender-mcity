"""In-road marker "yield to pedestrians": a white hollow paddle with printed sheets on both faces, on a long yellow rubber base.

Dimensions in metres, from close views of the one at (70.26, 56.87) in both drives. X = normal of the faces and long side of the base."""
from components.traffic_signs.panel.alphabet import legend
from components.traffic_signs.panel.model import INK, panel, rectangle, walker
from mcity.blender.parts import cos, np, pi, sin

LENGTH, WIDTH = .985, .335       # base


def loft(o, label, mat, rings):
    """Closed body through rings of equal length."""
    n = len(rings[0])
    o.smooth.add(label)
    o.add(label,mat,[p for r in rings for p in r],
          [(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for k in range(len(rings)-1) for i in range(n)]
          +[tuple(range(n-1,-1,-1)),tuple(range((len(rings)-1)*n,len(rings)*n))])


def hump(x):
    """Half width of the base, half width of its hump and height, at the distance x from the middle."""
    x = abs(x)
    end = max(0,(x-LENGTH/2+.17)/.17)
    wide = WIDTH/2-.05*(1-(1-min(end,1)**2)**.5)
    fall = max(0,(x-.24)/(LENGTH/2-.24))
    return wide,wide-.045,.024+.071*(1-fall**1.7)


def base(o):
    rings = []
    for x in np.r_[-LENGTH/2,np.linspace(-.485,.485,33),LENGTH/2]:
        wide,half,high = hump(x)
        side = [(wide,0),(wide,.010),(wide-.010,.018),(wide-.018,.013),(wide-.028,.024),(half,.022)]
        arch = [(half*cos(t),.022+(high-.022)*sin(t)**.8) for t in np.linspace(0,pi,13)[1:-1]]
        profile = [(-y,z) for y,z in side]+[(-y,z) for y,z in arch]+[(y,z) for y,z in side[::-1]]
        rings.append([(x,-y,z) for y,z in profile])
    loft(o,'base','marker_base',rings)
    # Two reflective strips and two black clamps lie over the hump.
    for name,mat,at,broad,lift in (('strip','aluminium',.187,.036,.003),('clamp','rubber',.062,.04,.007)):
        for s in (-1,1):
            rings = []
            for x in (s*at-broad/2,s*at+broad/2):
                _,half,high = hump(x)
                arc = [(half*cos(t),.022+(high-.022)*sin(t)**.8) for t in np.linspace(.12,pi-.12,13)]
                grow = lambda y,z,d: (y*(1+d/half),z+d)
                rings.append([(x,*grow(y,z,lift)) for y,z in arc]+[(x,*grow(y,z,-.002)) for y,z in arc[::-1]])
            loft(o,name,mat,rings)
    # Each long face has a bolt hole on one end and a slot on the other, turned by half a circle between the faces.
    def surface(x, t):
        _,half,high = hump(x)
        return half*cos(t),.022+(high-.022)*sin(t)**.8
    for s in (-1,1):
        y,z = surface(.25,.4)
        o.rod('bolt_hole','iron',(s*.25,-s*(y-.004),z-.004),(s*.25,-s*(y+.0015),z+.0015),.007,n=10)
        ends = [surface(x,.75) for x in (.23,.35)]
        o.rod('slot','iron',*[(s*x,s*(y-.002),z-.001) for x,(y,z) in zip((.23,.35),ends)],.006,n=8)


def oval(x, wide, thick, z, n=28):
    """Flat faces with round narrow sides."""
    pts = []
    for q in np.linspace(0,2*pi,n,endpoint=False):
        c,s = cos(q),sin(q)
        pts.append((x+thick/2*np.sign(c)*abs(c)**.7,wide/2*np.sign(s)*abs(s)**.55,z))
    return pts


def yield_marker(o, lean=(0,0)):
    base(o)
    # The base lies flat on the road; boot and paddle may lean.
    flat = set(o.parts)
    # Hinged boot with its rivets, then the paddle with a wider foot and a round top.
    loft(o,'boot','rubber',[oval(0,.17,.09,.03),oval(0,.15,.07,.075),oval(0,.15,.056,.13),oval(0,.18,.06,.146)])
    loft(o,'boot_rim','rubber',[oval(0,.244,.068,.146),oval(0,.244,.068,.192)])
    loft(o,'paddle','white',[oval(0,.236,.06,.186),oval(0,.232,.058,.262),oval(0,.222,.04,.283),oval(0,.222,.04,1.032),oval(0,.21,.034,1.046),oval(0,.17,.02,1.054)])
    o.post('knob','white',0,0,1.05,1.078,.0135,.012,14)
    face = .0202
    for side in (-1,1):
        panel(o,'border','lime',face,.654,rectangle(.196,.714,.006),side)
        panel(o,'face','white',face+INK,.651,rectangle(.166,.412,.012),side)
        x = face+2*INK
        panel(o,'keyline','iron',x,.651,rectangle(.163,.409,.011),side,holes=[rectangle(.155,.401,.008)])
        panel(o,'yield','vermilion',x,.785,[(-.066,.052),(.066,.052),(0,-.075)],side,
              holes=[[(-.043,.037),(.043,.037),(0,-.045)]])
        legend(o,'YIELD',x,.808,.012,'vermilion',width=.036,side=side)
        walker(o,x,.545,side,.25)
        legend(o,'TO',x,.671,.024,width=.036,side=side)
        for word,z,width in (('WITHIN',.397,.092),('CROSSWALK',.352,.158)):
            legend(o,word,face+INK,z,.026,width=width,side=side)
        for y in (-.09,-.02,0,.02,.09):
            o.rod('rivet','zinc',(side*.0335,y,.17),(side*.0355,y,.17),.0035,n=8)
    for key,(verts,_) in o.parts.items():
        if key not in flat:
            verts[:] = [(x+lean[0]*max(0,z-.05),y+lean[1]*max(0,z-.05),z) for x,y,z in verts]
