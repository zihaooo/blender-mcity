"""Railway crossing flasher with its gate raised. Dimensions in metres.
Local +X faces the approach, +Y reads right from there, z is height above the ground.
The castings are drawn once; site.json crossing_details holds what differs between the two units."""
from math import cos, pi, sin
import numpy as np
from mathutils import Matrix, Vector
from mcity.blender.parts import Instance, base, direction, site
from components.traffic_signs.other.model import crossbuck
from components.traffic_signs.panel.model import fillet, panel

MAST = .068
UP = Vector((0,0,1))
STRIPE = .406      # 16 in bands of the gate arm, cut at 45 degrees
ARM = (.05,.104)   # depth and width of the arm
SPAN = .4          # half distance between the outer faces of the two side castings
RIBS = [((-.352,1.965),(-.03,1.515)),((-.245,1.768),(-.145,1.885)),((-.06,1.545),(.09,1.878))]     # y, z of their ends


def tube(o, label, mat, points, r, n=8, path=None):
    """One closed tube along a line of points."""
    pts = [Vector(p) for p in points]
    dirs = [(b-a).normalized() for a,b in zip(pts,pts[1:])]
    tangents = [dirs[0]]+[(a+b).normalized() for a,b in zip(dirs,dirs[1:])]+[dirs[-1]]
    u = tangents[0].orthogonal().normalized()
    verts,faces = [],[]
    for p,t in zip(pts,tangents):
        u = (u-t*u.dot(t)).normalized()
        w = t.cross(u)
        verts += [p+r*(cos(2*pi*i/n)*u+sin(2*pi*i/n)*w) for i in range(n)]
    for k in range(0,len(verts)-n,n):
        faces += [(k+i,k+(i+1)%n,k+n+(i+1)%n,k+n+i) for i in range(n)]
    faces += [tuple(range(n-1,-1,-1)),tuple(range(len(verts)-n,len(verts)))]
    o.add(label,mat,verts,faces,path)


def turned(o, label, mat, origin, axis, profile, n=24, path=None):
    """Solid of revolution. The profile lists distance along the axis and radius; radius 0 closes an end."""
    origin,axis = Vector(origin),Vector(axis).normalized()
    u = axis.orthogonal().normalized()
    w = axis.cross(u)
    verts,rings = [],[]
    for s,r in profile:
        count = n if r>0 else 1
        rings.append((len(verts),count))
        verts += [origin+axis*s+r*(cos(2*pi*i/n)*u+sin(2*pi*i/n)*w) for i in range(count)]
    faces = []
    for (a,k),(b,m) in zip(rings,rings[1:]):
        for i in range(n):
            j = (i+1)%n
            faces.append((a+i,a+j,b) if m==1 else (a,b+j,b+i) if k==1 else (a+i,a+j,b+j,b+i))
    if rings[0][1]>1:
        faces.append(tuple(range(n-1,-1,-1)))
    if rings[-1][1]>1:
        faces.append(tuple(range(rings[-1][0],rings[-1][0]+n)))
    o.add(label,mat,verts,faces,path)


def ball(o, label, mat, center, r, axis=(0,1,0), n=20, path=None):
    turned(o,label,mat,center,axis,[(-r*cos(a),r*sin(a) if 0<k<10 else 0) for k,a in enumerate(np.linspace(0,pi,11))],n,path)


def inset(points, d):
    """Closed outline moved inwards by d."""
    pts = [Vector(p) for p in points]
    turn = 1 if sum(a.x*b.y-b.x*a.y for a,b in zip(pts,pts[1:]+pts[:1]))>0 else -1
    result = []
    for a,b,c in zip(pts[-1:]+pts[:-1],pts,pts[1:]+pts[:1]):
        n,m = ((q-p).normalized().orthogonal()*turn for p,q in ((a,b),(b,c)))
        result.append(b+(n+m)*(d/(1+n.dot(m))))
    return result


def windowed(o, label, mat, axis, z0, z1, r, window, wall=.005, first=0.):
    """Sleeve with four oval openings. window: bottom, top and half angle of an opening."""
    low,high,half = window
    index,verts,faces = {},[],[]
    def vertex(a, z, rad):
        key = round((a%(2*pi))*1e5)%round(2e5*pi),round(z*1e5),round(rad*1e5)
        if key not in index:
            index[key] = len(verts)
            verts.append(axis(z)+rad*Vector((cos(a),sin(a),0)))
        return index[key]
    side = np.linspace(-1,1,9)
    # Corresponding points on the edge of a quarter of the sleeve and on the opening, anticlockwise from outside.
    frame = [(u,-1) for u in side[:-1]]+[(1,u) for u in side[:-1]]+[(-u,1) for u in side[:-1]]+[(-1,-u) for u in side[:-1]]
    for q in range(4):
        middle = first+q*pi/2
        rings = []
        for k in (0,.5,1):
            ring = []
            for u,w in frame:
                e = 1/(abs(u)**3+abs(w)**3)**(1/3)
                a = (1-k)*u*pi/4+k*u*e*half
                z = (1-k)*(z0+(z1-z0)*(w+1)/2)+k*((low+high)/2+w*e*(high-low)/2)
                ring.append((middle+a,z))
            rings.append(ring)
        n = len(frame)
        for i in range(n):
            j = (i+1)%n
            for p,s in zip(rings,rings[1:]):
                quad = [p[i],p[j],s[j],s[i]]
                faces.append(tuple(vertex(*v,r) for v in quad))
                faces.append(tuple(vertex(*v,r-wall) for v in quad[::-1]))
            a,b = rings[-1][i],rings[-1][j]
            faces.append((vertex(*a,r),vertex(*b,r),vertex(*b,r-wall),vertex(*a,r-wall)))
            if frame[i][1]==-1 and frame[j][1]==-1:
                a,b = rings[0][i],rings[0][j]
                faces.append((vertex(*b,r),vertex(*a,r),vertex(*a,r-wall),vertex(*b,r-wall)))
            if frame[i][1]==1 and frame[j][1]==1:
                a,b = rings[0][i],rings[0][j]
                faces.append((vertex(*b,r),vertex(*a,r),vertex(*a,r-wall),vertex(*b,r-wall)))
    o.add(label,mat,verts,faces)


def arc(center, r, a, b, n=8):
    """Points in (y, z) from bearing a to b in degrees."""
    return [(center[0]+r*cos(t),center[1]+r*sin(t)) for t in np.linspace(a*pi/180,b*pi/180,n)]


def footing(o, dz):
    # Heights rise by dz with the paved ground under the unit.
    o.box('plinth','concrete',(0,0,-.055+dz),(.44,.44,.3))
    o.box('foot','zinc',(0,0,.115+dz),(.36,.32,.04))
    for x in (-.14,.14):
        for y in (-.12,.12):
            o.post('anchor','zinc',x,y,.13+dz,.2+dz,.013,n=8)
            o.post('anchor_nut','metal',x,y,.134+dz,.158+dz,.024,n=6)
    # Two cast halves are bolted together around the mast, with ribs down to the foot.
    o.add('socket','zinc',[(s*x,t*y,z+dz) for z,x,y in ((.13,.115,.125),(.53,.085,.095)) for s,t in ((-1,-1),(1,-1),(1,1),(-1,1))],
          [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    for side in (-1,1):
        o.box('socket_flange','zinc',(0,side*.118,.35+dz),(.034,.07,.36))
        for z in (.24,.36,.48):
            o.rod('socket_bolt','metal',(-.035,side*.13,z+dz),(.035,side*.13,z+dz),.012,n=6)
        rib = [(side*.075,.13),(side*.03,.5),(side*.045,.5),(side*.09,.13)]
        panel(o,'socket_rib','zinc',-.15,dz,rib,depth=.07)
    # Cable box at the front, with the conduit up to the mechanism.
    face = fillet([(-.112,.165),(.112,.165),(.152,.21),(.152,.46),(-.152,.46),(-.152,.21)],.03,4)
    panel(o,'junction','zinc',.08,dz,face,depth=.145)
    panel(o,'junction_lid','zinc',.227,dz,[(y*.97,.3125+(z-.3125)*.97) for y,z in face],depth=.014)
    for y,z in ((-.12,.43),(.12,.43),(0,.185)):
        o.rod('junction_screw','metal',(.24,y,z+dz),(.247,y,z+dz),.009,n=6)
    o.box('junction_neck','zinc',(.075,0,.32+dz),(.05,.2,.2))
    o.post('gland','metal',.15,.03,.455+dz,.5+dz,.034,n=6)
    tube(o,'conduit','aluminium',[(x,y,z+dz) for x,y,z in ((.15,.03,.48),(.158,.033,.62),(.165,.036,.8),(.162,.032,1.0),(.145,.02,1.18),(.125,.01,1.32),(.12,.005,1.42))],.024,14)


def mechanism(o, at, dz):
    """Two equal side castings carry the arm at one end and the counterweight at the other."""
    x0,y0 = at
    side = (arc((-.122,1.95),.055,180,262,6)+[(.215,1.892)]+arc((.225,1.837),.055,90,0,5)+[(.288,1.42)]
            +arc((.178,1.135),.11,0,-180,13)+[(.05,1.36)]+[(.035,1.41),(.005,1.455)]+[(-.11,1.575),(-.335,1.862)]
            +[(-.362,1.905),(-.38,1.955),(-.385,2.01),(-.385,2.195),(-.178,2.175)])
    side = [(y+y0,z+dz) for y,z in side]
    slot = [(y+y0,z+dz) for y,z in ((.158,1.505),(.174,1.505),(.189,1.075),(.173,1.075))]
    hub = (.137+y0,1.777+dz)
    for s in (-1,1):
        outer = x0+s*SPAN
        panel(o,'side_casting','zinc',outer-(.03 if s>0 else 0),0,side,depth=.03,holes=[slot])
        # The casting is hollow on the inside: an edge flange all around, and ribs across the neck.
        inner = outer-s*.0302
        panel(o,'casting_edge','zinc',inner-(.055 if s>0 else 0),0,side,depth=.055,holes=[inset(side,.009)])
        for (a,b),(c,d) in RIBS:
            p,q = (Vector((inner-s*.024,y+y0,z+dz)) for y,z in ((a,b),(c,d)))
            along = (q-p).normalized()
            turn = Matrix(((1,0,0),along,Vector((1,0,0)).cross(along))).transposed()
            o.box('casting_rib','zinc',(p+q)/2,(.046,(q-p).length,.007),turn)
        # Hub of the main shaft with its ring of bolts.
        o.rod('hub','zinc',(outer-s*.02,*hub),(outer+s*.018,*hub),.058,.05,24)
        o.rod('shaft','metal',(outer,*hub),(outer+s*.034,*hub),.03,n=6)
        for k in range(6):
            a = pi/6+k*pi/3
            p = Vector((outer,hub[0]+.086*cos(a),hub[1]+.086*sin(a)))
            o.rod('hub_bolt','metal',p-Vector((s*.01,0,0)),p+Vector((s*.016,0,0)),.014,n=6)
        # Bolts through the web of the channel.
        for z in (2.045,2.15):
            q = Vector((x0+s*.35,-.397+y0,z+dz))
            o.rod('channel_bolt','rust',q-Vector((0,.012,0)),q+Vector((0,.02,0)),.014,n=6)
        o.box('channel_lug','zinc',(x0+s*.355,-.365+y0,2.1+dz),(.03,.05,.16))
    # Channel across the two castings; the arm is clamped to it.
    o.box('channel','zinc',(x0,-.391+y0,2.1+dz),(2*SPAN,.012,.165))
    o.box('channel_flange','zinc',(x0,-.4+y0,2.187+dz),(2*SPAN+.05,.075,.01))
    o.box('channel_flange','zinc',(x0,-.374+y0,2.022+dz),(2*SPAN,.045,.01))
    # Drive housing between the castings, with its flanged cover at the back.
    o.box('drive','zinc',(x0,.13+y0,1.675+dz),(.51,.205,.59))
    o.box('drive_lip','zinc',(x0,.232+y0,1.69+dz),(.55,.018,.63))
    cover = fillet([(.241,1.385),(.45,1.385),(.45,1.955),(.241,1.955)],.045,5)
    panel(o,'drive_cover','zinc',x0-.255,0,[(y+y0,z+dz) for y,z in cover],depth=.51)
    for x in (-.17,.17):
        o.rod('drive_hinge','metal',(x0+x-.03,.232+y0,2.0+dz),(x0+x+.03,.232+y0,2.0+dz),.012,n=8)
    # Clamps on the mast below the housing.
    for z in (1.36,1.52,1.8):
        o.box('mast_clamp','zinc',(0,0,z+dz),(.2,.17,.035))
        for y in (-.1,.1):
            o.rod('clamp_bolt','metal',(-.12,y,z+dz),(.14,y,z+dz),.01,n=6)
    o.box('clamp_arm','zinc',(x0*.5,.08,1.44+dz),(.16,.14,.12))
    # Counterweight on the rear fork.
    weight = fillet([(-.105,.8),(.275,.8),(.275,1.555),(-.105,1.555)],.05,5)
    back = x0-SPAN
    panel(o,'counterweight','metal',back-.056,0,[(y+y0,z+dz) for y,z in weight],depth=.055)
    o.box('weight_label','oxide',(back-.004,.15+y0,1.6+dz),(.01,.18,.022))
    for z in (1.485,1.29):
        o.box('weight_bar','iron',(back-.062,.11+y0,z+dz),(.014,.15,.02))
        o.rod('weight_bolt','metal',(back-.03,.165+y0,z+dz),(back-.095,.165+y0,z+dz),.013,n=8)


def spring(o, a, b, r, turns):
    """Slack cable coil between the arm and the casting."""
    a,b = Vector(a),Vector(b)
    along = (b-a).normalized()
    u = along.orthogonal().normalized()
    w = along.cross(u)
    tube(o,'cable_coil','wire',[a.lerp(b,k)+r*(cos(2*pi*turns*k)*u+sin(2*pi*turns*k)*w) for k in np.linspace(0,1,round(18*turns)+1)],.0055,6)


def gate(o, low, high, first, lamps, coil):
    """Raised arm. first is the height of the lowest slanted cut on its outer edge."""
    low,high = Vector(low),Vector(high)
    up = (high-low).normalized()
    out = Vector((0,-1,0))
    out = (out-up*out.dot(up)).normalized()
    turn = Matrix((up.cross(out),-out,up)).transposed()
    length = (high-low).length
    at = lambda x,y,s: low+turn@Vector((x,y,s))
    thick,wide = ARM
    def slab(label,mat,ends,x,y0,y1):
        # ends: heights at the outer and inner edge, bottom and top.
        (a,b),(c,d) = ends
        verts = [at(sx*x,y,s) for sx in (-1,1) for y,s in ((y0,a),(y1,b),(y1,d),(y0,c))]
        o.add(label,mat,verts,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    slab('arm','white',((.17,.17),(length,length)),thick/2,-wide/2,wide/2)
    slab('arm_core','aluminium',((0,0),(.175,.175)),thick/2,-wide/2+.006,wide/2-.006)
    slab('arm_foot','gate_red',((-.001,-.001),(.18,.18)),thick/2+.0012,-wide/2+.004,wide/2-.004)
    o.box('arm_label','aluminium',at(0,.0,.105),(thick+.006,.03,.035),turn)
    o.beam('arm_stub','zinc',at(0,0,-.3),at(0,0,.012),.044,.088)
    s,k = (first-low.z)/up.z,0
    while s<length:
        if k%2==0:
            y0,y1 = -wide/2+.01,wide/2+.0008
            a,b = s+.01,s+wide
            # Bands fall towards the mast. The last one is cut off with the arm.
            ends = ((s-.01,s-wide),(min(s+STRIPE-.01,length+.0008),min(s+STRIPE-wide,length+.0008)))
            slab('gate_band','gate_red',ends,thick/2+.001,y0,y1)
        s += STRIPE
        k += 1
    spots = []
    for z in lamps:
        s = (z-low.z)/up.z
        edge = at(0,wide/2,s)
        d = turn@Vector((0,1,0))
        o.rod('lamp_plate','iron',edge-d*.01,edge+d*.02,.03,n=12)
        o.rod('lamp_socket','iron',edge+d*.015,edge+d*.088,.024,.03,14)
        ball(o,'gate_lamp','vermilion',edge+d*.123,.047,d)
        spots.append(s)
    # Loosely wound cord beside the arm, from lamp to lamp and down to the mechanism.
    lowest,highest = .16,max(spots)-.01
    turns = round((highest-lowest)/.13)
    helix = [at(.006*cos(t),wide/2+.013+.007*sin(t),lowest+(highest-lowest)*t/(2*pi*turns)) for t in np.linspace(0,2*pi*turns,8*turns+1)]
    tube(o,'gate_cord','wire',helix,.0042,6)
    for z in coil:
        s = (z-low.z)/up.z
        for j,(r,dx) in enumerate(((.045,.0),(.035,.012))):
            ring = [at(dx,wide/2+.012+r+r*cos(t),s+.03*j+1.5*r*sin(t)) for t in np.linspace(pi,3*pi,19)]
            tube(o,'cord_loop','wire',ring,.0045,5)
    return at(0,wide/2+.017,lowest)


def flashers(o, at, ends, joint):
    """Pair of lamps on a crossarm. at: centre between the shields and their heading in degrees.
    ends are the heights of the crossarm over each lamp, joint is its place beside the mast."""
    x,y,z,yaw = at
    face = Vector((cos(yaw*pi/180),sin(yaw*pi/180),0))
    right = Vector((-face.y,face.x,0))
    level = sum(ends)/2-.015
    knob = Vector((.12,joint,level))
    # A square bar beside the mast carries the joint. Two U-bolts hold it, with a cable box under its rear end.
    o.box('support_bar','zinc',(-.09,joint-.014,level),(.42,.056,.066))
    o.box('support_lid','aluminium',(-.24,joint+.0155,level),(.1,.004,.05))
    box = [(-.215,-.034),(-.205,-.062),(-.13,-.118),(-.035,-.118),(-.035,-.034)]
    v = [(a,joint-.014+s*.04,level+b) for s in (-1,1) for a,b in box]
    o.add('cable_box','iron',v,[(0,1,2,3,4),(9,8,7,6,5),*((i,i+5,(i+1)%5+5,(i+1)%5) for i in range(5))])
    for dz in (-.022,.022):
        bolt = [(.078*cos(t),.078*sin(t),level+dz) for t in np.linspace(0,-pi,13)]
        tube(o,'u_bolt','metal',[(.078,joint+.03,level+dz),*bolt,(-.078,joint+.03,level+dz)],.007,8)
    ball(o,'crossarm_joint','zinc',knob,.054,(1,0,0),16)
    o.rod('joint_lid','metal',knob+Vector((.03,0,0)),knob+Vector((.058,0,0)),.042,.037,16)
    for side,top in zip((-1,1),ends):
        c = Vector((x,y,z))+side*.393*right
        neck = c-.055*face
        run = [knob,knob+Vector((.03,side*.05,.004)),knob.lerp(Vector((neck.x-.03,neck.y,top)),.5)+Vector((.03,0,.008)),Vector((neck.x-.018,neck.y-side*.06,top)),
               Vector((neck.x-.002,neck.y-side*.015,top-.006)),Vector((neck.x,neck.y,top-.035)),Vector((neck.x,neck.y,z+.12))]
        tube(o,'crossarm','aluminium',run,.022,12)
        o.post('lamp_neck','aluminium',neck.x,neck.y,z+.15,z+.215,.034,n=14)
        # Spun housing, round shield, lens in its ring, and a long hood open below.
        turned(o,'lamp_housing','aluminium',c,-face,[(-.004,.172),(.05,.168),(.1,.148),(.135,.115),(.16,.062),(.168,0)],32)
        turned(o,'lamp_shield','iron',c,face,[(-.008,.292),(0,.302),(.008,.3),(.014,.29)],48)
        o.rod('lens_ring','metal',c+.01*face,c+.024*face,.166,n=40)
        turned(o,'lens','flasher_red',c+.02*face,face,[(0,.152),(.012,.148),(.026,.11),(.034,.055),(.036,0)],40)
        verts = []
        for t in np.linspace(-.12,pi+.12,29):
            tip = .345+.03*max(0,sin(t))
            for s,r in ((.012,.172),(tip,.158),(tip,.153),(.012,.167)):
                verts.append(c+s*face+r*(cos(t)*right+sin(t)*UP)-.03*s*UP)
        faces = [(0,1,2,3),(115,114,113,112)]
        for j in range(0,112,4):
            faces += [(j+i,j+4+i,j+4+(i+1)%4,j+(i+1)%4) for i in range(4)]
        o.add('hood','iron',verts,faces)


def signal(x, y, az, row):
    o = Instance('crossing_signal',base((x,y)),direction(az))
    lean = row['lean']
    axis = lambda z: Vector((lean[0]*z,lean[1]*z,z))
    dz = row['rise']
    footing(o,dz)
    top = row['top']
    o.smooth |= {'mast','sleeve','mast_cap','sleeve_cap','finial','crossarm','lamp_neck','lamp_housing','lens','hood','conduit','lamp_shield',
                 'crossarm_joint','gate_lamp','cable_coil','gate_cable','gate_cord','cord_loop','u_bolt'}
    if row['cap']=='sleeve':
        # A sleeve with four oval openings and a cap lengthens this mast.
        o.rod('mast','aluminium',axis(.1),axis(top-.43),MAST-.003,n=28)
        windowed(o,'sleeve','aluminium',axis,top-.47,top-.05,.0735,(top-.37,top-.145,.5),first=pi/4)
        for a,b in ((-.47,-.44),(-.42,-.4)):
            o.rod('sleeve_band','zinc',axis(top+a),axis(top+b),.081,n=28)
        o.rod('sleeve_cap','aluminium',axis(top-.105),axis(top),.0775,n=28)
        o.rod('sleeve_lid','zinc',axis(top),axis(top+.008),.074,.066,28)
    else:
        o.rod('mast','aluminium',axis(.1),axis(top),MAST,n=28)
        o.rod('mast_cap','aluminium',axis(top-.036),axis(top+.004),.0735,n=28)
        o.rod('finial_seat','zinc',axis(top),axis(top+.012),.034,n=18)
        ball(o,'finial','vermilion',axis(top+.052),.047,(0,0,1))
    foot = gate(o,*row['arm'],row['first_cut'],row['lamps'],row.get('loops',()))
    at = (axis(1.8).x-.01,axis(1.8).y)
    mechanism(o,at,dz)
    # Spare cord from the arm through the castings to the conduit.
    x0,y0 = at
    run = [foot,(x0-.02,-.25+y0,2.3+dz),(x0+.06,-.3+y0,2.05+dz),(x0+.09,-.25+y0,1.86+dz),(x0+.13,-.12+y0,1.66+dz),(.12,-.03,1.5+dz),(.12,.005,1.4+dz)]
    tube(o,'gate_cable','wire',run,.006,8)
    spring(o,*row['coil'])
    # Two level bars guide the raised arm between them.
    z = row['bars']
    q = axis(z)
    for side,reach in ((-1,-.665),(1,-.645)):
        xb = -.04+side*.158
        o.box('guide_bar','zinc',(xb,reach/2,z),(.035,-reach,.055))
        o.rod('bar_spacer','metal',(xb,q.y,z),(q.x,q.y,z),.016,n=10)
        o.rod('bar_nut','metal',(xb+side*.012,q.y,z),(xb+side*.034,q.y,z),.02,n=6)
    # Crossbuck on two bands.
    c = row['sign']
    before = {k:len(v[0]) for k,v in o.parts.items()}
    crossbuck(o,c[1],row['sign_turn'])
    q = axis(c[1])
    for key,(v,_) in o.parts.items():
        if key[0]=='traffic_control/sign/other':
            n = before.get(key,0)
            v[n:] = [Vector(p)+Vector((.275,c[0],0)) for p in v[n:]]
    for dz_ in (-.14,.14):
        m = axis(c[1]+dz_)
        o.rod('sign_band','metal',m-Vector((0,0,.014)),m+Vector((0,0,.014)),MAST+.008,n=24)
        o.beam('sign_arm','zinc',m+Vector((.05,0,0)),Vector((.392,c[0],c[1]+dz_)),.03,.03)
    flashers(o,row['flashers'],row['crossarm'],row['joint'])
    o.finish()
