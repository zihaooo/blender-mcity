"""Buildings / bus stop. Dimensions in metres.

Fitted to seven July views, with four of November for the parts they hide. Local +Y faces the road and +X lies
to the left as seen from it. The glass screen stands in the middle of the front,
and the two entrances are beside it.
"""
from mcity.blender.parts import Instance, Matrix, Vector, np, pi, site

HALF, DEEP = 1.885, .924     # corner posts, from the middle to their axes
SCREEN = (-.863,.9)          # posts of the front screen
PLATES = ((-.94,.207),(.002,.124),(.93,.207))   # position and width of the flat uprights in the plane of the rear glass
POST = .0075                 # square post in front of the middle one, the only rear upright that reaches the floor
PANE = -.938                 # plane of the rear glass
SILL, HEAD = .25, 2.2        # lower and upper edge of the glass
RIM = (2.228,2.37)           # fascia
EDGE = 2.325                 # edge of the white dome behind the fascia, and top of the rear header
# Underside of each foot plate against the floor: the paving falls to the west and to the road.
FEET = {'front':(-.028,-.026,-.010,.009),'rear':(-.008,.012,.017)}


def screen(o,a,b):
    """Glass between two points of the plan, framed at the sill and at the head."""
    p,q = Vector((*a,0)),Vector((*b,0))
    for z,h in ((SILL-.045,.09),(HEAD+.03,.06)):
        o.beam('rail','iron',p+Vector((0,0,z)),q+Vector((0,0,z)),.05,h)
    mid = Vector((0,0,(SILL+HEAD)/2))
    o.beam('glass','glass_bronze',p+mid,q+mid,.01,HEAD-SILL)


def back(o):
    """Rear glass between the corner posts. Its rails are tubes, each with a narrow glazing bead set back at the glass."""
    w = 2*HALF
    low,high = .271,2.22
    o.box('rail','iron',(0,-.9075,.211),(w,.05,.054))
    o.box('rail','iron',(0,PANE,low-.0165),(w,.022,.033))
    o.box('rail','iron',(0,-.895,(high+.03+EDGE)/2),(w,.075,EDGE-high-.03))
    o.box('rail','iron',(0,PANE,high+.015),(w,.022,.03))
    o.box('glass','glass_bronze',(0,PANE,(low+high)/2),(w,.01,high-low+.014))
    o.box('maker_plate','print_ivory',(0,-.8565,2.291),(.150,.002,.027))
    o.box('maker_plate','iron',(0,-.8545,2.291),(.142,.002,.019))


def shoe(o,u,v,low):
    """Dark foot plate with two anchor bolts."""
    o.box('shoe','iron',(u,v,low+.004),(.17,.09,.008))
    for s in (-1,1):
        o.post('anchor','metal',u+s*.065,v,low+.008,low+.045,.008,n=8)
        o.post('nut','metal',u+s*.065,v,low+.008,low+.02,.013,n=6)


def shelter():
    x,y = site['bus_stop']
    o = Instance('bus_stop',(x,y,site['bus_stop_floor']),-.0078)
    front = [(-HALF,DEEP),(SCREEN[0],DEEP),(SCREEN[1],DEEP),(HALF,DEEP)]
    corners = [(-HALF,-DEEP),(HALF,-DEEP)]
    for (u,v),low in zip(front+corners,(*FEET['front'],FEET['rear'][0],FEET['rear'][2]),strict=True):
        o.box('support','iron',(u,v,(low+2.24)/2),(.07,.07,2.24-low))
        o.box('sleeve','iron',(u,v,low+.062),(.079,.079,.124))
        o.box('slot','slate',(u,v+.04,low+.065),(.008,.002,.05))
        shoe(o,u,v,low)
    for u,w in PLATES:
        t = .03 if w>.15 else .014
        o.box('support','iron',(u,PANE,(.238+2.24)/2),(w,t,2.24-.238))
    low = FEET['rear'][1]
    o.box('support','iron',(POST,-.9125,(low+2.24)/2),(.07,.07,2.24-low))
    shoe(o,POST,-.9125,low)
    # Front screen, back and both ends. Upright bars stand between the panes.
    screen(o,front[1],front[2])
    back(o)
    middle = (SILL+HEAD)/2
    o.box('mullion','iron',(.007,DEEP,middle),(.055,.055,HEAD-SILL))
    for s in (-1,1):
        screen(o,(s*HALF,-DEEP),(s*HALF,DEEP))
        o.box('mullion','iron',(s*HALF,0,middle),(.05,.05,HEAD-SILL))
    roof(o)
    bench(o)
    # Timetables on the uprights, a notice on the screen and the stop flag on the end glass.
    for u,v,tall in ((PLATES[0][0],-.923,.33),(POST,-.8775,.375),(PLATES[2][0],-.923,.33)):
        o.box('timetable_frame','banner_blue',(u,v+.013,1.53+tall/2),(.222,.026,tall))
        o.box('timetable','trim',(u,v+.029,1.688),(.2,.008,.285))
        for i in range(3):
            o.box('schedule','slate',(u,v+.034,1.6+.035*i),(.16,.003,.006))
    o.box('notice','white',(-.739,DEEP+.009,1.2725),(.162,.006,.139))
    o.box('notice_head','navy_band',(-.739,DEEP+.009,1.374),(.162,.006,.064))
    for z,h,m in ((2.025,.29,'warning_yellow'),(1.785,.19,'banner_blue')):
        o.box('stop_flag',m,(-HALF-.016,.64,z),(.012,.29,h))
    word = o.text('BUS',(-HALF-.024,.64,2.01),.13,'iron')
    word.rotation_euler = (pi/2,0,-pi/2)
    a_frame(o,-1.385,'NOTICE')
    a_frame(o,1.36,'NO PARKING')
    o.finish()


def roof(o):
    """Deep fascia around a shallow dome of white translucent plastic."""
    low,high = RIM
    L,D = HALF+.071,DEEP+.055
    for s in (-1,1):
        o.box('fascia','iron',(0,s*(D-.0225),(low+high)/2),(2*L,.045,high-low))
        o.box('fascia','iron',(s*(L-.0225),0,(low+high)/2),(.045,2*D-.09,high-low))
    nx,ny = 25,13
    a,b = L-.045,D-.045
    top = [(u*a,v*b,EDGE+.012+.243*(1-abs(u)**2.6)*(1-abs(v)**2.6))
           for v in np.linspace(-1,1,ny) for u in np.linspace(-1,1,nx)]
    n = len(top)
    faces = []
    for j in range(ny-1):
        for i in range(nx-1):
            k = j*nx+i
            faces.append((k,k+1,k+nx+1,k+nx))
            faces.append((n+k+nx,n+k+nx+1,n+k+1,n+k))
    rim = [*range(nx),*[j*nx+nx-1 for j in range(1,ny)],
           *[(ny-1)*nx+i for i in range(nx-2,-1,-1)],*[j*nx for j in range(ny-2,0,-1)]]
    faces += [(q,p,p+n,q+n) for p,q in zip(rim,rim[1:]+rim[:1])]
    o.add('dome','white',top+[(u,v,z-.012) for u,v,z in top],faces)


def bench(o):
    """Narrow shelf on triangular brackets. It stops short of the glass: the floor signs stand in the gap."""
    back,lip,low,high = -.75,-.42,.478,.512
    o.box('bench','iron',(0,(back+lip)/2,(low+high)/2),(3.70,lip-back,high-low))
    wall = -.92
    for u in (-1.825,-.965,-.01,.965,1.825):
        # The gusset ends in a short flat arm, bolted to the shelf.
        side = [(wall,.212),(-.61,.432),(-.50,.458),(-.50,low),(wall,low)]
        n = len(side)
        o.add('bench_bracket','iron',[(u+s*.0225,v,z) for s in (-1,1) for v,z in side],
              [tuple(range(n-1,-1,-1)),tuple(range(n,2*n)),*((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))])
        o.post('bench_bolt','iron',u,-.53,.436,.460,.010,n=8)


def a_frame(o,u,label):
    """Folded plastic floor sign leaning on the back glass, behind the bench."""
    w,h,t = .65,.77,.05
    foot,lean = -.715,.215
    arc = [(-.255*np.cos(a),.27*np.sin(a)) for a in np.linspace(0,pi,17)]
    shape = [(w/2,0),(w/2,h-.02),(w/2-.02,h),(-w/2+.02,h),(-w/2,h-.02),(-w/2,0),*arc]
    turn = Matrix.Rotation(lean,3,'X')

    def place(a,d,b):
        return Vector((u,foot,0))+turn@Vector((a,d,b))

    n = len(shape)
    o.add('a_frame','trim',[place(a,d,b) for d in (0,-t) for a,b in shape],
          [tuple(range(n-1,-1,-1)),tuple(range(n,2*n)),
           *[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]])
    if label=='NOTICE':
        o.box('a_frame_label','mail_blue',place(0,.003,.585),(.47,.006,.115),turn)
        lines = [('NOTICE',.585,.122,'white'),('DO NOT FEED',.47,.05,'iron'),('GEESE',.36,.045,'iron')]
    else:
        # A window with the notice behind it: its edges cut off the P and most of the G.
        o.box('a_frame_label','metal',place(.009,.002,.48),(.345,.004,.256),turn)
        o.box('a_frame_notice','aluminium',place(.009,.003,.48),(.331,.006,.242),turn)
        o.box('a_frame_print','slate',place(.014,.0065,.59),(.27,.003,.01),turn)
        o.box('a_frame_print','navy',place(-.151,.0065,.511),(.011,.003,.048),turn)
        lines = [('ARKIN',.507,.103,'navy')]
    for words,b,size,mat in lines:
        text = o.text(words,place(.014 if words=='ARKIN' else 0,.008,b),size,mat)
        if words=='ARKIN':
            text.data.offset = .0022      # bold
        text.rotation_euler = (pi/2-lean,0,pi)
