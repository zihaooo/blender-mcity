"""Pump on a two-wheeled trailer with its control panel, hose and three levelling jacks. Dimensions in metres.

Local +X runs along the drawbar towards the coupler, +Y reads right as seen from there. The trailer stands nose-up, so everything
that is bolted together is written in its own frame and tipped back by PITCH. Triangulated in both drives, in which it stands at
the same place; the white pipes that lie around it in November are not there in July."""
from components.misc.cabinet.shell import smooth
from mcity.blender.parts import Matrix, Vector, cos, np, pi, sin

PITCH,PIVOT = .08,.65
TIP = Matrix.Rotation(-PITCH,3,'Y')
STEEL = 'zinc'


def at(x, y, z):
    return TIP@Vector((x,y,z-PIVOT))+Vector((0,0,PIVOT))


def block(o, label, mat, x, y, z):
    """Box between two limits on each axis, in the frame of the trailer."""
    lim = np.array((x,y,z))
    o.box(label,mat,at(*lim.mean(1)),tuple(lim[:,1]-lim[:,0]),TIP)


def disc(o, label, mat, x, y, low, high, r, r2=None, n=32):
    o.rod(label,mat,at(x,y,low),at(x,y,high),r,r if r2 is None else r2,n)


def jack(o, top, foot, slots, reach, half=.041):
    """Square tube with a row of slots on one face, an inner tube down to the ground and a crank on top.
    slots is the direction of the face with the slots, reach the way from the axis to the black grip of the crank."""
    top,foot = Vector(top),Vector(foot)
    up = (top-foot).normalized()
    side = Vector(slots)
    side = (side-up*side.dot(up)).normalized()
    turn = Matrix((side,up.cross(side),up)).transposed()
    low = foot+up*.36
    o.box('jack',STEEL,(top+low)/2,(2*half,2*half,(top-low).length),turn)
    o.box('jack_cap',STEEL,top+up*.004,(2*half+.006,2*half+.006,.008),turn)
    o.box('jack_leg',STEEL,(low+foot)/2+up*.02,(.056,.056,(low-foot).length+.04),turn)
    o.box('jack_foot',STEEL,foot,(.13,.13,.012),turn)
    count = int(((top-low).length-.10)/.075)
    for k in range(count):
        o.box('jack_slot','slate',top-up*(.09+.075*k)+side*(half+.0005),(.001,.050,.013),turn)
    hub = top+up*.045
    o.rod('crank',STEEL,top,hub,.013,n=12)
    end = hub+Vector((*reach,0))
    o.rod('crank',STEEL,hub-up*.006,end-up*.006,.0095,n=10)
    o.rod('crank_grip','wire',end-up*.010,end+up*.100,.0135,n=12)


def wheels(o):
    x,z = -.46,.318
    o.rod('axle',STEEL,at(x,-.86,z),at(x,.86,z),.032,n=16)
    for s in (-1,1):
        rings = [(.790,.170),(.800,.225),(.835,.262),(.900,.270),(.980,.270),(1.045,.262),(1.080,.225),(1.085,.170)]
        for (a,r),(b,q) in zip(rings,rings[1:]):
            o.rod('tyre','rubber',at(x,s*a,z),at(x,s*b,z),r,q,36)
        for y in (.784,1.079):
            o.rod('rim','aluminium',at(x,s*y,z),at(x,s*(y+.012),z),.166,n=32)
        o.rod('hub',STEEL,at(x,s*1.085,z),at(x,s*1.110,z),.055,n=20)
        for k in range(24):
            a = 2*pi*k/24
            o.box('tread','rubber',at(x+.265*cos(a),s*.940+(.06 if k%2 else -.06),z+.265*sin(a)),(.018,.130,.030),TIP@Matrix.Rotation(-a,3,'Y'))


def frame(o):
    o.beam('drawbar',STEEL,at(-.62,0,.375),at(1.46,0,.375),.085)
    o.rod('coupler','metal',at(1.44,0,.375),at(1.60,0,.375),.045,n=20)
    for s in (-1,1):
        o.beam('rail',STEEL,at(-.70,s*.25,.345),at(.06,s*.25,.345),.070)
        o.rod('jack_arm',STEEL,at(-.70,s*.42,.345),at(-1.03 if s>0 else -.89,s*1.06,.345),.030,n=16)
    for x in (-.68,.03):
        o.beam('cross',STEEL,at(x,-.45,.345),at(x,.45,.345),.065)
    block(o,'base',STEEL,(-.55,.03),(-.28,.28),(.378,.390))
    block(o,'base_front',STEEL,(.010,.026),(-.285,.275),(.330,.575))
    # Clamp of the front jack with the bent tube around it.
    block(o,'jack_clamp',STEEL,(1.165,1.305),(-.055,.075),(.330,.420))
    ring = [at(1.235+.150*sin(a),.010+.150*cos(a),.375) for a in np.linspace(0,pi,13)]
    o.tube('jack_ring',STEEL,[at(1.04,.150,.375),*ring,at(1.04,-.130,.375)],.021,14)


def pump(o):
    x = -.25
    disc(o,'casing','post_yellow',x,0,.390,.780,.200,n=36)
    disc(o,'casing','post_yellow',x,0,.780,.800,.200,.185,36)
    disc(o,'neck','post_yellow',x,0,.800,1.050,.152,n=36)
    disc(o,'flange','iron',x,0,1.050,1.078,.200,n=36)
    o.rod('outlet','rubber',at(x-.05,-.15,.500),at(x-.14,-.80,.500),.040,n=20)
    # Motor with cooling fins, a terminal box, a round cowl and a rain cap over it.
    disc(o,'motor','box_grey',x,0,1.078,1.110,.190,.178,36)
    disc(o,'motor','box_grey',x,0,1.110,1.470,.166,n=36)
    for k in range(36):
        a = 2*pi*k/36
        o.box('fin','box_grey',at(x+.174*cos(a),.174*sin(a),1.290),(.026,.007,.350),TIP@Matrix.Rotation(a,3,'Z'))
    block(o,'terminal_box','box_grey',(x+.05,x+.24),(-.265,-.150),(1.130,1.290))
    for low,high,r,q in ((1.462,1.480,.188,.188),(1.480,1.570,.188,.176),(1.570,1.640,.176,.146),(1.640,1.662,.146,.110)):
        disc(o,'cowl','box_grey',x,0,low,high,r,q,36)
    for k in range(4):
        a = pi/4+k*pi/2
        o.rod('cap_leg',STEEL,at(x+.100*cos(a),.100*sin(a),1.655),at(x+.100*cos(a),.100*sin(a),1.715),.006,n=8)
    disc(o,'rain_cap','aluminium',x,0,1.712,1.720,.168,n=36)


def control(o):
    """Case with its door to the front, carried by two upright channels; a hook for the hose on each of them."""
    y0,y1,z0,z1 = -.255,.257,.670,1.380
    block(o,'control_panel','case_white',(.020,.292),(y0,y1),(z0,z1))
    block(o,'panel_door','case_white',(.294,.310),(y0,y1),(z0,z1))
    face = .3105
    def label(name, mat, y, z, w, h, t=.0016):
        block(o,name,mat,(face-.001,face+t),(y-w/2,y+w/2),(z-h/2,z+h/2))
    label('notice','trim',.125,1.215,.180,.215)
    label('notice','vermilion',.125,1.315,.180,.016,.0020)
    for k in range(5):
        label('notice','slate',.125,1.265-.030*k,.150,.006,.0022)
    for y,mat in ((-.150,'vermilion'),(-.060,'divider_yellow'),(.030,'vermilion'),(.120,'route_blue')):
        label('notice','trim',y,.752,.080,.036)
        label('notice',mat,y,.764,.080,.010,.0020)
    for z in (1.285,.765):
        label('latch','iron',-.222,z,.026,.036,.012)
    o.rod('isolator','iron',at(face,-.190,1.215),at(face+.012,-.190,1.215),.036,n=24)
    o.rod('isolator','vermilion',at(face+.012,-.190,1.215),at(face+.034,-.190,1.215),.028,n=24)
    block(o,'isolator','vermilion',(face+.030,face+.046),(-.199,-.181),(1.165,1.240))
    for k,y in enumerate((-.170,-.095,-.022,.052,.122)):
        o.rod('button_ring',STEEL,at(face,y,1.065),at(face+.006,y,1.065),.018,n=20)
        o.rod('button','vermilion' if k<4 else 'iron',at(face+.006,y,1.065),at(face+.012,y,1.065),.014,n=20)
        o.rod('button_ring',STEEL,at(face,y,.945),at(face+.008,y,.945),.018,n=20)
        o.rod('button','iron',at(face+.008,y,.945),at(face+.015,y,.945),.012,n=16)
    block(o,'socket_box','trim',(.080,.180),(y1,y1+.052),(.715,.835))
    for s in (-1,1):
        block(o,'column',STEEL,(-.080,.050),sorted((s*.283,s*.327)),(.340,1.395))
        o.beam('strut',STEEL,at(.0,s*.262,.780),at(-.30,s*.262,.405),.040,.016)
        y,r = .423,.096
        arc = [at(-.010,s*(y-r*cos(a)),1.085-r*sin(a)) for a in np.linspace(0,pi,13)]
        o.tube('hook',STEEL,[at(-.010,s*.327,1.285),*arc,at(-.010,s*.519,1.165)],.0125,12)


def hose(o):
    """Eight turns of black hose over the hook on the left, close together at the top; the end runs down to the drawbar."""
    points = []
    for k in range(8*20+1):
        turn = k/20
        a = 2*pi*turn
        drop = (1-cos(a))/2                      # 0 at the hook, 1 below
        aside = .5*sin(2*pi*.38*turn)            # spreads the turns over the width of the bundle
        reach,depth = .235-.012*(turn%3),.815-.018*(turn*1.7%4)
        points.append(at(reach*sin(a)*(1-.20*cos(a)),-.425-.030*drop+aside*(.10+.22*drop),1.060-depth*drop))
    o.tube('hose','wire',points,.0145,10)
    o.tube('hose','wire',smooth([at(.225,-.40,.62),at(.31,-.33,.52),at(.45,-.17,.455),at(.62,-.075,.435),at(.95,-.060,.432)]),.0145,10)


def cradle(o):
    """Rest behind the wheels on which the pump lies when it is tilted: a bent plate on two cut-out side plates and a bent tube."""
    z = 1.100
    o.box('saddle',STEEL,(-1.205,-.010,z),(.230,.190,.010))
    rear = [(-1.320,z),(-1.334,z-.030),(-1.330,z-.090),(-1.312,z-.170)]
    for (x0,z0),(x1,z1) in zip(rear,rear[1:]):
        a,b = Vector((x0,-.010,z0)),Vector((x1,-.010,z1))
        d = (b-a).normalized()
        turn = Matrix((d.cross(Vector((0,1,0))),Vector((0,1,0)),d)).transposed()
        o.box('saddle',STEEL,(a+b)/2,(.010,.190,(b-a).length+.006),turn)
    for y in (-.060,.040):
        o.box('saddle_lug',STEEL,(-1.095,y,z-.055),(.100,.010,.100))
    for h in (z-.035,z-.080):
        o.rod('saddle_bolt','metal',(-1.080,-.085,h),(-1.080,.065,h),.009,n=10)
    # Side plate: outline in the plane through its top, its outer and its lower corner; the arc is its cut-out.
    top,outer,low = Vector((-1.10,-.140,1.000)),Vector((-.650,-.451,.368)),Vector((-.920,-.570,.298))
    n = (outer-top).cross(low-top).normalized()
    drop = lambda p: Vector((p[0],p[1]-(Vector(p)-top).dot(n)/n.y,p[2]))
    edge = [(-1.050,0,1.045),(-.650,0,.368),(-.690,0,.300),(-.920,0,.285),(-.880,0,.360),(-.862,0,.440),(-.868,0,.510),(-.900,0,.575),
            (-.955,0,.625),(-1.040,0,.665),(-1.165,0,.835),(-1.150,0,1.045)]
    ring = [drop(p) for p in edge]
    card = [Vector(p) for p in ((-1.165,-.300,.850),(-1.095,-.270,.892),(-.985,-.310,.722),(-1.045,-.366,.680))]
    def sheet(name, mat, pts, s, t, off=0.):
        k = len(pts)
        v = [Vector((p.x,s*p.y,p.z))+Vector((n.x,s*n.y,n.z))*(off+h) for h in (0,-t) for p in pts]
        f = [tuple(range(k)),tuple(range(2*k-1,k-1,-1)),*[(i,i+k,(i+1)%k+k,(i+1)%k) for i in range(k)]]
        o.add(name,mat,v,f if s<0 else [q[::-1] for q in f])
    for s in (1,-1):
        sheet('side_plate',STEEL,ring,s,.008)
    sheet('plate_label','trim',[drop(p) for p in card],1,.0015,-.008)
    path = [(-1.124,-.030,1.090),(-1.120,-.200,.920),(-1.130,-.340,.760),(-1.160,-.420,.620),(-1.195,-.495,.490),(-1.215,-.565,.380),(-1.190,-.610,.300),(-1.100,-.640,.262),(-.960,-.660,.262)]
    o.tube('rest_tube',STEEL,smooth(path),.030,18)


def pump_trailer(o):
    frame(o)
    wheels(o)
    pump(o)
    control(o)
    hose(o)
    cradle(o)
    jack(o,(1.208,.050,1.075),(1.282,-.045,-.030),(1,0,0),(-.142,-.015))
    jack(o,(-1.050,1.000,.955),(-.985,1.000,-.060),(0,1,0),(-.110,-.150))
    jack(o,(-.950,-1.090,1.010),(-.800,-1.140,-.040),(0,-1,0),(-.160,-.005))
    o.smooth |= {'casing','neck','flange','outlet','motor','cowl','rain_cap','tyre','rim','hub','axle','jack_arm','crank','crank_grip','coupler'}
