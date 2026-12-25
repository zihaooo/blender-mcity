"""Buildings / bus stop. Dimensions in metres.

Fitted to seven July views, with four of November for the parts they hide. Local +Y faces the road and +X lies
to the left as seen from it. The glass screen stands in the middle of the front,
and the two entrances are beside it.
"""
from mcity.blender.parts import Instance, Matrix, Vector, np, pi, site

HALF, DEEP = 1.885, .924     # corner posts, from the middle to their axes
SCREEN = (-.863,.9)          # posts of the front screen
REAR = ((-.935,.2),(.01,.12),(.945,.2))   # position and width of the rear uprights
SILL, HEAD = .25, 2.2        # lower and upper edge of the glass
RIM = (2.22,2.37)            # fascia
# Underside of each foot plate against the floor: the paving falls to the west and to the road.
FEET = {'front':(-.028,-.026,-.010,.009),'rear':(-.008,.012,.017)}


def screen(o,a,b):
    """Glass between two points of the plan, framed at the sill and at the head."""
    p,q = Vector((*a,0)),Vector((*b,0))
    for z,h in ((SILL-.045,.09),(HEAD+.03,.06)):
        o.beam('rail','iron',p+Vector((0,0,z)),q+Vector((0,0,z)),.05,h)
    mid = Vector((0,0,(SILL+HEAD)/2))
    o.beam('glass','glass_bronze',p+mid,q+mid,.01,HEAD-SILL)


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
    for u,w in REAR:
        # Only the narrow one in the middle reaches the floor; the wide ones end at the lower rail.
        low = SILL-.09 if w>.15 else FEET['rear'][1]
        o.box('support','iron',(u,-DEEP+.01,(low+2.24)/2),(w,.055,2.24-low))
        if w<.15:
            shoe(o,u,-DEEP+.01,low)
    # Front screen, back and both ends. Upright bars stand between the panes.
    screen(o,front[1],front[2])
    screen(o,(-HALF,-DEEP),(HALF,-DEEP))
    middle = (SILL+HEAD)/2
    o.box('mullion','iron',(.007,DEEP,middle),(.055,.055,HEAD-SILL))
    for s in (-1,1):
        screen(o,(s*HALF,-DEEP),(s*HALF,DEEP))
        o.box('mullion','iron',(s*HALF,0,middle),(.05,.05,HEAD-SILL))
    roof(o)
    bench(o)
    # Timetables on the uprights, a notice on the screen and the stop flag on the end glass.
    for (u,_),tall in zip(REAR,(.33,.375,.33)):
        o.box('timetable_frame','banner_blue',(u,-DEEP+.05,1.53+tall/2),(.235,.026,tall))
        o.box('timetable','trim',(u,-DEEP+.066,1.688),(.2,.008,.285))
        for i in range(3):
            o.box('schedule','slate',(u,-DEEP+.071,1.6+.035*i),(.16,.003,.006))
    o.box('notice','white',(-.742,DEEP+.009,1.262),(.155,.006,.145))
    o.box('notice_head','navy_band',(-.742,DEEP+.009,1.367),(.155,.006,.065))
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
    top = [(u*a,v*b,high-.02+.23*(1-abs(u)**2.6)*(1-abs(v)**2.6))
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
    """Narrow shelf along the back on triangular brackets."""
    back,lip = -DEEP+.04,-.42
    o.box('bench','iron',(0,(back+lip)/2,.488),(3.64,lip-back,.044))
    for u in (-1.79,*[r[0] for r in REAR],1.79):
        side = [(back,.24),(lip+.02,.466),(back,.466)]
        o.add('bench_bracket','iron',[(u+s*.012,v,z) for s in (-1,1) for v,z in side],
              [(0,2,1),(3,4,5),(0,1,4,3),(1,2,5,4),(2,0,3,5)])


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
