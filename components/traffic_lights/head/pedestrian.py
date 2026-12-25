"""Pedestrian signal: yellow case, black door and a visor with a mesh of crossed slats. Dimensions in metres.

Size of the door and of the case fitted to the outlines of five heads in the photos of both drives; the mesh is read from the close views.
"""
from components.traffic_signs.panel.model import panel, rectangle
from mcity.blender.parts import Matrix, Vector, cos, pi, sin

WIDE, TALL, ROUND = .458, .417, .059    # outline of the door
FACE = 'traffic_control/signal_head'


def slats(o, at, wide, tall, back, front, path):
    """Two sets of thin slats that cross in flat diamonds, cut to the opening and its round corners."""
    slope, pitch, corner = .64, .0185, .022
    for side in (-1,1):
        way = Vector((cos(slope),side*sin(slope)))
        across = Vector((-way.y,way.x))
        turn = Matrix.Rotation(side*slope,3,'X')
        reach = (wide*abs(across.x)+tall*abs(across.y))/2
        for i in range(-int(reach/pitch),int(reach/pitch)+1):
            foot = across*i*pitch
            low,high = -1.,1.
            # Each wall of the opening, also the four cut corners, limits the slat from one side.
            diagonal = (wide+tall)/2-corner
            for a,b,c in ((1,0,wide/2),(-1,0,wide/2),(0,1,tall/2),(0,-1,tall/2),
                          (1,1,diagonal),(1,-1,diagonal),(-1,1,diagonal),(-1,-1,diagonal)):
                rate,room = a*way.x+b*way.y,c-a*foot.x-b*foot.y
                if rate > 1e-6:
                    high = min(high,room/rate)
                elif rate < -1e-6:
                    low = max(low,room/rate)
            if high-low > .012:
                mid = foot+way*(low+high)/2
                o.box('louvre','iron',at+Vector(((back+front)/2,mid.x,mid.y)),(front-back,high-low,.0012),turn,path)


def pedestrian(o, at=Vector((0,0,0)), path=FACE):
    """at is the middle of the head in the frame of o: x is the facing, the door ends 3.5 cm in front of it."""
    def prism(label, mat, x, depth, wide, tall, r, holes=()):
        panel(o,label,mat,x,0,rectangle(wide,tall,r),depth=depth,holes=holes,rotation=Matrix.Identity(3),origin=at,path=path)
    # The back of the case is rounded off in two steps.
    for x,depth,less in ((-.13,.12,.014),(-.141,.011,.03),(-.148,.007,.054)):
        prism('case','gold',x,depth,WIDE-less,TALL-less,ROUND-less/2)
    wide,tall = WIDE-.072,TALL-.068
    opening = rectangle(wide,tall,.034)
    prism('door','iron',-.01,.04,WIDE,TALL,ROUND,[opening])
    prism('door','iron',.03,.005,WIDE-.006,TALL-.006,ROUND-.003,[opening])
    prism('lens','iron',-.01,.012,wide+.004,tall+.004,.036)
    inner = rectangle(wide-.01,tall-.01,.029)
    prism('visor','iron',.002,.057,wide,tall,.034,[inner])
    slats(o,at,wide-.01,tall-.01,.022,.057,path)
    # Two latches above, two hinge lugs below.
    for i in (-1,1):
        o.box('latch','zinc',at+Vector((.005,.117*i,TALL/2+.007)),(.022,.014,.018),path=path)
        o.box('hinge','iron',at+Vector((.005,.117*i,-TALL/2-.008)),(.026,.018,.02),path=path)
