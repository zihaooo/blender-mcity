"""Misc / junction box. Plastic box with a screwed lid, let into the lawn at the foot of a signal post. Dimensions in metres.

Local frame: +X out of the long side towards the road, +Z along the leaning axis of the box, the origin on the ground below
the middle of the lid. Outline of the lid from 14 July and 14 November views 3.5 to 9 m away (within 1 cm); the parts below
the lid from the July views.
"""
from components.traffic_signs.panel.model import panel, rectangle
from mcity.blender.parts import Matrix, Vector, pi

DEPTH, WIDTH = .302, .342       # rim of the lid
FIELD = .280, .313              # raised middle of the lid
STEP, SKIRT = .008, .022        # height of the raised middle and of the rim
BODY = .290, .330
NOTCH, POCKET = .024, .054      # recesses at the corners of the body, height below the lid
BURIED = .27                    # from the ground to the unseen lower end
UP = Matrix.Rotation(-pi/2,3,'Y')


def sheet(o, label, mat, size, radius, z0, z1, center=(0,0)):
    """Lying plate with round corners; size and center in X and Y."""
    panel(o,label,mat,0,0,rectangle(size[1],size[0],radius),depth=z1-z0,rotation=UP,origin=(*center,z0))


def stepped(o, label, mat, size, radius, levels):
    """Closed shell of one outline at several heights: z and how far the outline is drawn in."""
    rings = [[(x,y,z) for x,y in rectangle(size[0]-2*d,size[1]-2*d,radius-d)] for z,d in levels]
    n = len(rings[0])
    faces = [tuple(range(n-1,-1,-1)),tuple(range(n*(len(rings)-1),n*len(rings)))]
    faces += [(k+i,k+(i+1)%n,k+n+(i+1)%n,k+n+i) for k in range(0,n*(len(rings)-1),n) for i in range(n)]
    o.add(label,mat,[Vector(p) for ring in rings for p in ring],faces)


def junction_box(o, top, front, left):
    """top is the MAP height of the lid; front and left say how far the box leans to +X and +Y per metre of height."""
    lean = Vector((0,0,1)).rotation_difference(Vector((front,left,1))).to_matrix()
    rim = (top-o.start.z)/lean[2][2]-STEP
    under = rim-SKIRT
    x,y = (s/2 for s in BODY)
    sheet(o,'body','white',BODY,.004,-BURIED,under-POCKET)
    corners = [(a*u,b*v) for a,b,turn in ((1,1,1),(-1,1,-1),(-1,-1,1),(1,-1,-1))
               for u,v in ((y,x-NOTCH),(y-NOTCH,x-NOTCH),(y-NOTCH,x))[::turn]]
    panel(o,'body','white',0,0,corners,depth=POCKET+.004,rotation=UP,origin=(0,0,under-POCKET))
    for a in (-1,1):
        for b in (-1,1):
            u,v = a*(x-NOTCH/2),b*(y-NOTCH/2)
            o.post('nut','brass',u,v,under-.026,under+.004,.0115,n=24)
            o.box('clamp','iron',(u,v,under-.040),(.021,.021,.028))
    stepped(o,'lid','white',(DEPTH,WIDTH),.018,[(under,0),(rim-.002,0),(rim,.002)])
    stepped(o,'lid','white',FIELD,.010,[(rim-.004,0),(rim,0),(rim+STEP-.002,.002),(rim+STEP,.004)])
    face = rim+STEP
    sheet(o,'label_frame','print_black',(.146,.037),.002,face-.001,face+.0010,(.0105,.045))
    sheet(o,'label_field','print_slate',(.066,.028),.001,face,face+.0014,(-.025,.045))
    sheet(o,'label_field','box_grey',(.064,.028),.001,face,face+.0014,(.046,.045))
    for u in (-.070,.082):
        for v in (-.057,.008):
            o.post('screw','zinc',u,v,face-.001,face+.0015,.004,n=12)
    o.smooth |= {'nut','screw'}
    o.finish(lean)
