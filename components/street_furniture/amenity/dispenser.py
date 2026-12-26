"""Newspaper dispenser of the town streets. Dimensions in metres.

Read on photos of November from 5 to 12 m, unrolled onto its front and its sides; July shows it at the same place. Local +Y is the
front, heights count from the walk. A box with a glazed door stands on a base that widens towards the ground."""
from math import cos, pi, sin
from components.shared.panel.model import rectangle

SIDE, DOOR = .2145, .187        # half width of the upper box and of its door opening
LOW, HIGH = .390, 1.058


def prism(o, label, mat, stations):
    """Solid through outlines of the same number of points, each a list of (x, y, z). Equal points are joined, faces without area left out."""
    index,verts = {},[]

    def at(p):
        key = tuple(round(c,6) for c in p)
        if key not in index:
            index[key] = len(verts)
            verts.append(p)
        return index[key]

    rings = [[at(p) for p in ring] for ring in stations]
    n = len(rings[0])
    faces = [tuple(dict.fromkeys(reversed(rings[0]))),tuple(dict.fromkeys(rings[-1]))]
    for a,b in zip(rings,rings[1:]):
        for i in range(n):
            face = list(dict.fromkeys((a[i],a[(i+1)%n],b[(i+1)%n],b[i])))
            if len(face)>2:
                faces.append(tuple(face))
    o.add(label,mat,verts,faces)


def case(o):
    """Upper box: roof falling to the back, rounded edges, the door set back in its front."""
    r = .030

    def ring(x, drop, sunk):
        y = .234 if sunk else .264
        return [(x,-.258,LOW),(x,.272,LOW),(x,.272,.462),(x,.264,.472),(x,y,.472),(x,y,.966),(x,.250,.970),(x,.238,1.036-drop*.6),
                (x,.222,1.053-drop),(x,.195,HIGH-drop),(x,-.236,.984-drop),(x,-.252,.968-drop*.8),(x,-.258,.945-drop*.5)]

    edge = [(SIDE-r+r*sin(a),r*(1-cos(a))) for a in (0,pi/6,pi/3,pi/2)]
    left = [ring(-x,d,False) for x,d in reversed(edge)]
    right = [ring(x,d,False) for x,d in edge]
    # The box is as wide as the door opening plus its rounded edges, so the sunk part lies between the inner rings.
    prism(o,'case','green_dark',[*left[:-1],ring(-DOOR,0,False),ring(-DOOR,0,True),ring(DOOR,0,True),ring(DOOR,0,False),*right[1:]])


def plate(o, label, mat, outline, place, thick):
    """Thin sheet: place(a, b, d) puts the point a, b of the outline at the distance d from the wall."""
    n = len(outline)
    v = [place(a,b,d) for d in (0,thick) for a,b in outline]
    o.add(label,mat,v,[tuple(range(n-1,-1,-1)),tuple(range(n,2*n)),*((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))])


def dispenser(o):
    # Base.
    half = lambda z: .2315-.0265*z/LOW
    face = lambda z: .262-.047*z/LOW
    corner = [(x*half(z),face(z) if front else -.250,z) for z in (0,LOW) for x,front in ((-1,0),(1,0),(1,1),(-1,1))]
    o.add('base','green_dark',corner,[(3,2,1,0),(4,5,6,7),*((i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4))])
    case(o)
    # Front panels: the plate of the base follows its slope, the label lies on the bevel above the door.
    sheet = [(-a,b) for a,b in rectangle(.360,.252,.016)]
    plate(o,'display','trim',sheet,lambda a,b,d: (a,face(.2065+b)+d,.2065+b),.002)
    plate(o,'display','trim',[(.1785,.976),(-.1785,.976),(-.1785,1.034),(.1785,1.034)],lambda a,b,d: (a,.250-.012*(b-.970)/.066+d,b),.002)
    # One sheet on each side wall; that of the east side hangs further back.
    for s,y0,y1 in ((1,-.250,.162),(-1,-.218,.194)):
        o.box('display','trim',(s*(SIDE+.001),(y0+y1)/2,.6215),(.002,y1-y0,.367))
    # Door: frame, and in its window the front page with a card.
    for x in (-.1525,.1525):
        o.box('door','green_dark',(x,.247,.7175),(.035,.022,.475))
    for z,h in ((.5025,.045),(.9325,.045)):
        o.box('door','green_dark',(0,.247,z),(.270,.022,h))
    o.box('inside','bronze',(0,.2375,.7175),(.270,.003,.385))
    o.box('front_page','soil',(.0125,.2395,.690),(.195,.001,.320))
    o.box('card','trim',(.0775,.2405,.700),(.085,.001,.060))
    o.box('handle','green_dark',(-.1425,.269,.7125),(.042,.026,.145))
    for x in (.070,-.030):
        o.rod('screw','metal',(x,.2575,.503),(x,.2595,.503),.004,n=8)
