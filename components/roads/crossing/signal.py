"""Railway crossing flasher with its gate raised. Dimensions in metres.
Local +X faces the approach, +Y reads right from there, z is height above the ground.
The castings are drawn once; site.json crossing_details holds what differs between the two units."""
from math import cos, pi, sin, tan
import numpy as np
from mathutils import Matrix, Vector
from mcity.blender.parts import Instance, direction
from components.traffic_signs.other.model import crossbuck
from components.traffic_signs.panel.model import fillet, panel

UP = Vector((0,0,1))
STRIPE = .406      # 16 in bands of the gate arm, cut at 45 degrees
ARM = (.05,.104)   # depth of the arm and width of its sheeting
LIP = .060         # half width of the bar, which stands out beside the sheeting
SPAN = .375        # half distance between the outer faces of the two side castings


def smooth(points, n=6):
    """Curve through all points."""
    pts = [Vector(p) for p in points]
    ends = [2*pts[0]-pts[1],*pts,2*pts[-1]-pts[-2]]
    out = [pts[0]]
    for a,b,c,d in zip(ends,ends[1:],ends[2:],ends[3:]):
        for i in range(1,n+1):
            t = i/n
            out.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return out


def rounded(corners, n=8):
    """Closed outline from corners (y, z, radius)."""
    out = []
    pts = [Vector(c[:2]) for c in corners]
    for a,b,c,(_,_,r) in zip(pts[-1:]+pts[:-1],pts,pts[1:]+pts[:1],corners):
        if r==0:
            out.append(b)
            continue
        u,v = (a-b).normalized(),(c-b).normalized()
        half = u.angle(v)/2
        mid = b+(u+v).normalized()*(r/sin(half))
        p,q = b+u*(r/tan(half))-mid,b+v*(r/tan(half))-mid
        out += [mid+p.slerp(q,i/n)*r for i in range(n+1)]
    return out


def prism(o, label, mat, outline, near, far, path=None):
    """Closed solid between two planes. near and far turn an outline point into a place."""
    k = len(outline)
    v = [Vector(f(*p)) for f in (near,far) for p in outline]
    faces = [tuple(range(k)),tuple(range(2*k-1,k-1,-1)),*((i,i+k,(i+1)%k+k,(i+1)%k) for i in range(k))]
    size = sum((v[i].cross(v[(i+1)%k]) for i in range(k)),Vector())
    if size.dot(v[k]-v[0])>0:
        faces = [f[::-1] for f in faces]
    o.add(label,mat,v,faces,path)


def strip(line, d):
    """Outline of a flange of width d on the inner side of an open line that runs clockwise around its plate."""
    pts = [Vector(p) for p in line]
    steps = [(b-a).normalized() for a,b in zip(pts,pts[1:])]
    inner = []
    for p,a,b in zip(pts,steps[:1]+steps,steps+steps[-1:]):
        n,m = Vector((a.y,-a.x)),Vector((b.y,-b.x))
        inner.append(p+(n+m)*(d/(1+n.dot(m))))
    return pts+inner[::-1]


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


def footing(o, at, tray):
    """Cast foot in a front and a rear half, bolted together around the mast, on a low steel tray. Heights count from the top
    of the tray, which has its own measured place and height on each unit."""
    x0,y0 = at
    tx,ty,base = tray
    o.box('foot_tray','zinc',(tx,ty,base-.20),(.424,.400,.39))
    o.box('foot_tray_top','zinc',(tx,ty,base-.003),(.440,.416,.006))
    cut = lambda a,b,c: [(-a,-b+c),(-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c)]
    level = lambda z: lambda x,y: (x0+x,y0+y,base+z)
    prism(o,'foot_flange','zinc',cut(.200,.186,.050),level(0),level(.018))
    prism(o,'foot_flange','zinc',cut(.184,.170,.062),level(.018),level(.032))
    for x in (-.148,.148):
        for y in (-.130,.130):
            o.post('anchor_washer','metal',x0+x,y0+y,base+.018,base+.036,.027,n=14)
            o.post('anchor_nut','metal',x0+x,y0+y,base+.036,base+.052,.019,n=6)
            o.post('anchor','metal',x0+x,y0+y,base+.052,base+.066,.011,n=10)
    o.box('foot_core','zinc',(x0,y0,base+.230),(.116,.200,.400))
    o.box('foot_top','zinc',(x0,y0,base+.430),(.168,.204,.020))
    # The side walls sweep out to the flange. A joint of 3 mm separates the halves.
    outer = [(.030,.176),(.038,.158),(.054,.142),(.080,.130),(.115,.123),(.170,.119),(.434,.109)]
    for s in (-1,1):
        near = lambda x,d=0: lambda y,z: (x0+x,y0+s*(y-d if (y,z) in side else y),base+z)
        side = [(y,z) for z,y in outer]
        wall = side+[(y-.022,z) for y,z in side[::-1]]
        for t in (-1,1):
            prism(o,'foot_wall','zinc',wall,near(t*.0015),near(t*.068))
            prism(o,'foot_wall','zinc',wall,near(t*.068),near(t*.080,.003))
            prism(o,'foot_wall','zinc',wall,near(t*.080,.003),near(t*.088,.010))
    for t in (-1,1):
        # Rib in the middle of each half, leaning out and widening to the flange.
        flank = lambda s: lambda x,z: (x0+t*x,y0+s*(.036-.028*z),base+z)
        prism(o,'foot_rib','zinc',[(.040,.028),(.200,.028),(.200,.044),(.106,.430),(.040,.430)],flank(-1),flank(1))
        for y in (-.066,.066):
            for z in (.098,.394):
                p = Vector((x0+t*.058,y0+y,base+z))
                o.rod('foot_bolt','metal',p,p+Vector((t*.016,0,0)),.019,n=6)
                o.rod('foot_bolt','metal',p+Vector((t*.016,0,0)),p+Vector((t*.028,0,0)),.011,n=10)
    # Cable box on the front half. Its lid stands out all round, with cut corners below and a raised legend.
    y0 += .015
    face = fillet([(-.112,.092),(.112,.092),(.150,.137),(.150,.385),(-.150,.385),(-.150,.137)],.026,5)
    inset = lambda d: [(y*(1-d/.15),.2385+(z-.2385)*(1-d/.1465)) for y,z in face]
    across = lambda x,d=0: lambda y,z: (x0+x,y0+y*(1-d/.15),base+.2385+(z-.2385)*(1-d/.1465))
    prism(o,'junction','zinc',inset(.009),across(.060),across(.206))
    prism(o,'junction_lid','zinc',face,across(.206),across(.232))
    prism(o,'junction_lid','zinc',face,across(.232),across(.240,.008))
    o.rod('junction_screw','iron',(x0+.236,y0,base+.352),(x0+.245,y0,base+.352),.009,n=10)
    for y,z,w,h in ((0,.292,.200,.004),(-.098,.281,.004,.020),(.098,.281,.004,.020),(-.004,.275,.180,.011),(0,.243,.130,.010),(-.004,.222,.150,.010),(.006,.201,.110,.010)):
        o.box('junction_legend','zinc',(x0+.2405,y0+y,base+z),(.003,w,h))


# Side casting of the gate arm in y and z around the mast, traced square to the plate: n24 g5567, g2502, g1324, g1317.
HUB = (.147,1.771)
SIDE = rounded([(-.380,2.157,0),(-.187,2.170,0),(-.181,1.882,.065),(.2545,1.878,.107),(.313,1.02,.115),(.078,1.02,.115),(.058,1.43,.12),(-.367,1.805,.15)])
FRONT = [(.0735,1.11),*SIDE[-18:],(-.375,1.955)]
BACK = [(-.187,2.165),*SIDE[2:20],(.307,1.11)]
SLOT = [(.147,1.513),(.169,1.518),(.196,1.080),(.174,1.075)]
RIBS = [((-.362,1.945),(-.195,1.700)),((-.200,2.020),(-.290,1.745)),((-.183,1.905),(-.012,1.688)),((-.265,1.712),(0,1.682)),((0,1.682),(0,1.475))]


def mechanism(o, at, dz, row, box):
    """Two equal side castings carry the arm at one end and the counterweight at the other. box is the height of the cable box."""
    x0,y0 = at
    place = lambda pts: [(y+y0,z+dz) for y,z in pts]
    for s in (-1,1):
        outer = x0+s*SPAN
        inner = outer-s*.010
        at_x = lambda x: lambda y,z: (x,y+y0,z+dz)
        panel(o,'side_casting','zinc',min(outer,inner),0,place(SIDE),depth=.010,holes=[place(SLOT)])
        # The casting is hollow on the inside: a flange along its long edges and ribs across the neck. Its round tip is a bare plate.
        for line in (FRONT,BACK):
            prism(o,'casting_edge','zinc',strip(line,.010),at_x(inner),at_x(outer-s*.050))
        for (a,b),(c,d) in RIBS:
            p,q = (Vector((inner-s*.019,y+y0,z+dz)) for y,z in ((a,b),(c,d)))
            along = (q-p).normalized()
            turn = Matrix(((1,0,0),along,Vector((1,0,0)).cross(along))).transposed()
            o.box('casting_rib','zinc',(p+q)/2,(.038,(q-p).length,.007),turn)
        hub = (HUB[0]+y0,HUB[1]+dz)
        # Hub plate with its six bolts outside, collar and shaft to the housing inside.
        o.rod('hub','zinc',(outer,*hub),(outer+s*.007,*hub),.099,.097,36)
        o.rod('hub_boss','zinc',(outer,*hub),(outer+s*.012,*hub),.037,n=24)
        o.rod('shaft','metal',(outer,*hub),(outer+s*.032,*hub),.019,n=6)
        for k in range(6):
            a = pi/6+k*pi/3
            p = Vector((outer,hub[0]+.082*cos(a),hub[1]+.082*sin(a)))
            o.rod('hub_bolt','metal',p,p+Vector((s*.019,0,0)),.012,n=6)
        o.rod('hub_collar','bronze',(inner,*hub),(inner-s*.028,*hub),.085,n=28)
        o.rod('hub_shaft','zinc',(inner-s*.02,*hub),(x0+s*.27,*hub),.036,n=20)
        # Bolts that hold the two channels to the ear of the casting.
        for z in (2.043,2.142):
            for y,d in ((-.392,-1),(-.175,1)):
                q = Vector((x0+s*.340,y+y0,z+dz))
                mat = 'metal' if (s,z,d)==(-1,2.142,-1) else 'rust'
                o.rod('channel_bolt',mat,q,q+Vector((0,d*.014,0)),.015,n=6)
                o.rod('channel_bolt',mat,q,q+Vector((0,d*.032,0)),.008,n=8)
                if d<0:
                    o.rod('channel_hole','iron',q+Vector((s*.036,-.0005,0)),q+Vector((s*.036,.004,0)),.006,n=10)
    # A channel in front of the two ears and one behind them, open to the outside.
    for y,d,w in ((-.386,-1,.81),(-.181,1,.75)):
        o.box('channel','zinc',(x0,y+y0,2.099+dz),(w,.010,.174))
        for z in (2.016,2.182):
            o.box('channel_flange','zinc',(x0,y+d*.0255+y0,z+dz),(w,.041,.008))
    face = -.391+y0
    for x,z in ((-.304,2.129),(-.260,2.085),(-.083,2.163),(-.075,2.116),(-.098,2.100),(-.080,2.064),(.066,2.163),(.057,2.110),(.080,2.100),(.244,2.080)):
        o.rod('channel_rivet','metal',(x0+x,face,z+dz),(x0+x,face-.009,z+dz),.0075,.006,10)
    for x,z in ((-.217,2.042),(-.080,2.042),(-.012,2.034),(.198,2.037),(.291,2.126)):
        o.rod('channel_hole','iron',(x0+x,face-.0005,z+dz),(x0+x,face+.004,z+dz),.006,n=10)
    o.rod('stop_stud','metal',(x0-.012,face,2.113+dz),(x0-.012,face-.125,2.113+dz),.0095,n=12)
    o.rod('stop_nut','rust',(x0-.012,face,2.113+dz),(x0-.012,face-.013,2.113+dz),.019,n=6)
    # Drive housing between the castings: the body around the mast, the lip of its cover and the cover at the back.
    across = lambda x: lambda y,z: (x0+x,y+y0,z+dz)
    prism(o,'drive','zinc',rounded([(-.005,1.368,.02),(.205,1.368,0),(.205,1.996,0),(-.005,1.965,.03)]),across(-.280),across(.270))
    level = lambda y: lambda x,z: (x0+x,y+y0,z+dz)
    prism(o,'drive_lip','zinc',rounded([(-.297,1.355,.05),(.292,1.355,.05),(.292,2.000,.05),(-.297,2.000,.05)]),level(.200),level(.216))
    prism(o,'drive_cover','zinc',rounded([(.216,1.372,0),(.425,1.367,.045),(.425,1.945,.045),(.216,1.972,0)]),across(-.285),across(.280))
    for x in (-.17,-.085,.095,.18):
        o.box('drive_web','zinc',(x0+x,.19+y0,1.995+dz),(.010,.03,.014))
    for s,x in ((-1,-.280),(1,.270)):
        o.box('drive_rail','zinc',(x0+x+s*.006,.095+y0,1.912+dz),(.016,.19,.014))
        o.tube('drive_clip','metal',[(x0+x+s*.017,.208+y0,z+dz) for z in (1.86,1.95,1.99)]+[(x0+x+s*.005,.208+y0,2.003+dz),(x0+x-s*.03,.208+y0,2.005+dz)],.007,10)
        # Raised seat of the mast on the front.
        o.box('drive_seat','zinc',(x0+s*.092,-.012+y0,1.665+dz),(.012,.022,.58))
    o.box('drive_stop','zinc',(x0+.195,-.018+y0,1.958+dz),(.080,.032,.032))
    for z in (1.653,1.855):
        c = (x0-.216,z+dz)
        prism(o,'dome_plate','zinc',rounded([(c[0]-.036,c[1],.012),(c[0],c[1]+.058,.014),(c[0]+.036,c[1],.012),(c[0],c[1]-.058,.014)],4),
              *(lambda x,h,y=y: (x,y+y0,h) for y in (-.004,-.012)))
        o.rod('dome_neck','zinc',(c[0],-.008+y0,c[1]),(c[0],-.082+y0,c[1]),.030,.027,20)
        ball(o,'dome','zinc',(c[0],-.082+y0,c[1]),.027,(0,-1,0),16)
        for h in (-.043,.043):
            o.rod('dome_screw','metal',(c[0],-.012+y0,c[1]+h),(c[0],-.020+y0,c[1]+h),.0075,n=8)
    # Lifting eye on the housing.
    o.tube('drive_eye','iron',[(x0+.01-.006*cos(a),.112+.018*cos(a)+y0,2.018+.020*sin(a)+dz) for a in np.linspace(-pi/2,1.5*pi,17)],.0055,8)
    gland = Vector((x0+.180,-.004+y0,1.533+dz))
    o.rod('cable_gland','iron',gland,gland-Vector((0,.016,0)),.016,.011,14)
    # Three clamp bars hold the housing to the mast. The bolts of the lowest run through two eyes under the housing.
    for z,mat in ((1.340,'rust'),(1.545,'metal'),(1.892,'metal')):
        bar = rounded([(-.116,z-.028,.024),(-.070,z-.028,0),(-.050,z-.023,0),(.034,z-.023,0),(.054,z-.028,0),(.100,z-.028,.024),
                       (.100,z+.028,.024),(.054,z+.028,0),(.034,z+.023,0),(-.050,z+.023,0),(-.070,z+.028,0),(-.116,z+.028,.024)],5)
        prism(o,'mast_clamp','zinc',bar,level(-.096),level(-.066))
        for x in (-.092,.076):
            q = Vector((x0+x,-.096+y0,z+dz))
            o.rod('clamp_nut',mat,q,q-Vector((0,.013,0)),.016,n=6)
            o.rod('clamp_bolt',mat,q-Vector((0,.034,0)),q+Vector((0,.2 if mat=='rust' else .1,0)),.0085,n=8)
            if mat=='rust':
                eye,hole = (rounded([(a,z-h,h-.001),(.092+h,z-h,h-.001),(.092+h,z+h,h-.001),(a,z+h,h-.001)],5) for a,h in ((-.030,.026),(-.021,.017)))
                panel(o,'clamp_eye','zinc',x0+x-.018,dz,[(y+y0,w) for y,w in eye],depth=.036,holes=[[(y+y0,w) for y,w in hole]])
                o.box('eye_seat','zinc',(x0+x,.055+y0,z+.030+dz),(.036,.11,.014))
    counterweight(o,x0-SPAN,y0,dz-row['weight_drop'],row)
    # Elbow under the gland, its collar and the bent conduit down to the junction box.
    ox = row['conduit']
    c = x0+.190
    o.rod('elbow_seat','zinc',(c,-.003+y0,1.458+dz),(c,-.012+y0,1.458+dz),.056,.050,20)
    o.tube('elbow','zinc',smooth([(c,-.004+y0,1.458+dz),(c,-.030+y0,1.455+dz),(c,-.052+y0,1.436+dz),(c,-.062+y0,1.405+dz),(c,-.063+y0,1.350+dz)],4),.0375,16)
    o.post('elbow_collar','zinc',c,-.063+y0,1.333+dz,1.383+dz,.043,n=20)
    for s in (-1,1):
        o.box('collar_lug','zinc',(c+s*.045,-.063+y0,1.358+dz),(.018,.020,.046))
    o.tube('conduit','aluminium',smooth([(c,-.063+y0,1.360+dz),*((x,y,z+dz) for x,y,z in ox[:-1]),(*ox[-1][:2],box)],6),.0305,18)
    # Compression fitting on the cable box.
    x,y = ox[-1][:2]
    for a,b,r,n in ((0,.012,.040,20),(.012,.030,.041,8),(.034,.056,.041,8),(.056,.064,.036,20)):
        o.post('gland','metal',x,y,box+a,box+b,r,n=n)
    o.post('gland_core','zinc',x,y,box,box+.060,.035,n=20)
    o.tube('gate_cable','wire',smooth([(x,y,z+dz) for x,y,z in row['cable']]+[gland-Vector((0,.012,0))],5),.0036,8)


def counterweight(o, face, y0, dz, row):
    """Steel plates on the outside of the rear casting, held by two studs in level slots."""
    place = lambda pts: [(y+y0,z+dz) for y,z in pts]
    o.box('weight_seat','zinc',(face-.006,.147+y0,1.45+dz),(.012,.205,.345))
    if row['plates']>1:
        o.rod('weight_mark','oxide',(face-.010,.147+y0,1.524+dz),(face-.013,.147+y0,1.524+dz),.069,n=30)
    outline = rounded([(-.083,.795,.018),(.300,.793,.018),(.300,1.558,.022),(-.083,1.558,.058)],7)
    slots = [rounded([(.062,z-.011,.010),(.230,z-.011,.010),(.230,z+.011,.010),(.062,z+.011,.010)],4) for z in (1.297,1.492)]
    hole = [(.100+.007*cos(k*pi/6),.866+.007*sin(k*pi/6)) for k in range(12)]
    x = face-.012
    for k in range(row['plates']):
        x -= .023
        panel(o,'counterweight','metal',x,0,place(outline),depth=.021,holes=[place(p) for p in (*slots,hole)])
    for z in (1.297,1.492):
        p = Vector((x,.147+y0,z+dz))
        o.rod('weight_nut','zinc',p,p-Vector((.013,0,0)),.017,n=6)
        o.rod('weight_stud','rust',p+Vector((.05,0,0)),p-Vector((.085,0,0)),.009,n=10)


def coil(o, a, b, r, turns):
    """Stiff coiled cable on the channel beside the foot of the arm. Its loops lean towards the arm."""
    a,b = Vector(a),Vector(b)
    u,w = Vector((.83,0,-.56)),UP.cross(Vector((1,0,0)))
    o.tube('cable_coil','rust',[a.lerp(b,k)+r*(cos(2*pi*turns*k)*u+sin(2*pi*turns*k)*w) for k in np.linspace(0,1,round(20*turns)+1)],.0065,8)


def gate_lamp(o, at, turn, s):
    """Marker lamp: a disc with a red lens to both sides of the arm, in a clamp housing on the inner edge."""
    face = turn@Vector((1,0,0))
    clamp = rounded([(LIP-.012,s-.050,.004),(LIP+.028,s-.050,.012),(LIP+.050,s-.026,.010),(LIP+.050,s+.026,.010),(LIP+.028,s+.050,.012),(LIP-.012,s+.050,.004)],4)
    prism(o,'lamp_clamp','iron',clamp,lambda y,z: at(-.0225,y,z),lambda y,z: at(.0225,y,z))
    for side in (-1,1):
        for z in (-.032,.032):
            p = at(side*.0225,LIP+.012,s+z)
            o.rod('lamp_screw','metal',p,p+side*.004*face,.007,n=8)
        p = at(0,LIP+.007,s+side*.049)
        o.rod('cord_nipple','metal',p,p+side*.034*(turn@Vector((0,0,1))),.0115,.009,12)
    marker(o,at(0,.158,s),face)


def marker(o, c, face, back=True):
    """Round lamp body, .106 across. face is the axis of the lens; the body is closed behind if there is only one."""
    if back:
        turned(o,'lamp_body','iron',c,face,[(-.017,.0465),(-.017,.051),(-.012,.053),(.012,.053),(.017,.051),(.017,.0465)],36)
        for q in (1,-1):
            turned(o,'marker_lens','lens_red',Vector(c)+q*.0165*Vector(face),q*Vector(face),[(0,.0475),(.004,.0465),(.008,.040),(.011,.028),(.0125,.014),(.013,0)],36)
    else:
        turned(o,'lamp_body','iron',c,face,[(-.020,.036),(-.014,.049),(-.006,.0535),(0,.0535)],36)
        turned(o,'marker_lens','lens_red',c,face,[(0,.0525),(.010,.0515),(.0145,.047),(.019,.036),(.0215,.020),(.022,0)],36)


def cord(o, at, spots, coils, leave, end, bundle=None):
    """Pair of thin wires from lamp to lamp along the inner edge of the arm. coils: stretches where it winds loosely, with the
    radius and the pitch of the turns. leave: where it turns from the edge to the back of the arm, on its way to the point end.
    bundle: stretch with the slack bound up in loops."""
    rest,edge = .0042,LIP+.009
    def winding(s):
        r,p = rest,.046
        for a,b,big,pitch in coils:
            k = min(1,max(0,min(s-a,b-s)/.05))
            r += k*(big-rest)
            p += k*(pitch-.046)
        return r,p
    low = spots[0]-.083
    stretches = [(low,leave),*((a+.083,b-.083) for a,b in zip(spots,spots[1:]))]
    for i,(a,b) in enumerate(stretches):
        for hand in (0,pi):
            pts,phase = [],hand
            n = round(abs(b-a)/.0055)
            for k in range(n+1):
                s = a+(b-a)*k/n
                r,p = winding(s)
                fade = min(1,k/6,(n-k)/6 if i else 1)
                y = edge+(r-rest)*1.05-.002*(1-fade)
                pts.append(at(fade*r*cos(phase),y+fade*r*sin(phase),s))
                phase += 2*pi*abs(b-a)/n/p
            if i==0:
                # Over the back of the arm to the cable of the mechanism.
                q = -ARM[0]/2-.007
                pts = smooth([*pts[:-1:6],at(-.006+.002*cos(hand),edge+.002*sin(hand),b-.012),at(q,LIP-.006,b-.045),end+.003*Vector((0,cos(hand),sin(hand)))],3)
            o.tube('gate_cord','wire',pts,.0027,6)
    if bundle:
        a,b = bundle
        # Loops of the bound slack and a loose end that hangs over the front of the arm.
        m = (a+b)/2
        for n,(y,wide,tall,turn) in enumerate(((.071,.010,.058,.10),(.076,.013,.064,-.12),(.082,.015,.050,.24),(.088,.014,.038,-.35))):
            loop = []
            for t in np.linspace(0,2*pi,25):
                u,v = wide*cos(t),tall*sin(t)
                loop.append(at(.012*sin(t+n)+.004*(n-2),y+u*cos(turn)-v*sin(turn),m+.008*(n%3)+u*sin(turn)+v*cos(turn)))
            o.tube('gate_cord','wire',loop,.0027,6)
        q = ARM[0]/2+.006
        o.tube('gate_cord','wire',smooth([at(.012,.078,m-.02),at(q,.058,m-.045),at(q,.036,m-.066),at(q,.024,m-.090)],4),.0022,6)
        o.rod('cord_tie','iron',at(0,LIP+.002,m-.036),at(0,LIP+.030,m-.030),.007,n=8)


def gate(o, low, high, row, seat, end):
    """Raised arm. first_cut is the height of the lowest slanted cut on its outer edge, label the place of the plate
    at its foot, seat the height of the channel below, end the point where its cable goes over to the mechanism."""
    first,lamps,label = row['first_cut'],row['lamps'],row['label']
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
    # Hollow aluminium bar with white and red sheeting on its two broad faces.
    slab('arm','aluminium',((0,0),(length,length)),thick/2,-LIP,LIP)
    slab('arm_face','white',((.17,.17),(length+.0004,length+.0004)),thick/2+.0008,-wide/2+.001,wide/2+.0004)
    slab('arm_foot','gate_red',((-.001,-.001),(.17,.17)),thick/2+.003,-wide/2+.003,wide/2-.001)
    slab('arm_label','white',((label,label),(label+.045,label+.045)),thick/2+.004,-.018,.014)
    for s in (.035,.205):
        for y in (-.036,.036):
            o.rod('arm_bolt','metal',at(-thick/2-.012,y,s),at(thick/2+.012,y,s),.009,n=6)
    for y,s,w in row.get('spots',[]):
        o.box('arm_rivet','rust',at(thick/2+.002,y,s),(.006,w,.012),turn)
    s,k = (first-low.z)/up.z,0
    while s<length:
        if k%2==0:
            y0,y1 = -wide/2+.001,wide/2+.0008
            a,b = s+.001,s+wide
            # Bands fall towards the mast. The last one is cut off with the arm.
            ends = ((s-.001,s-wide),(min(s+STRIPE-.001,length+.0008),min(s+STRIPE-wide,length+.0008)))
            slab('gate_band','gate_red',ends,thick/2+.0016,y0,y1)
        s += STRIPE
        k += 1
    spots = [(z-low.z)/up.z for z in lamps]
    for s in spots:
        gate_lamp(o,at,turn,s)
    cord(o,at,spots,row['cord'],max(.42,(end.z-low.z)/up.z+.075),end,row.get('bundle'))
    # Cast holder between the channel and the arm, with a drain hole on both narrow sides.
    x,y,z = low
    o.box('arm_seat','zinc',(x,y,seat+.008),(.104,.108,.016))
    o.box('arm_holder','zinc',(x,y,(seat+z)/2),(.082,.102,z-seat-.004))
    o.box('arm_collar','zinc',(x,y,z-.010),(.104,.106,.014))
    for s in (-1,1):
        o.rod('holder_hole','iron',(x+.006,y+s*.048,seat+.050),(x+.006,y+s*.0515,seat+.050),.013,n=14)


def flashers(o, at, ends, joint, axis, radius):
    """Pair of lamps on a crossarm. at: centre between the shields and their heading in degrees.
    ends are the heights of the crossarm over each lamp, joint is its place beside the mast, axis the centre line of the mast."""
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
    o.add('cable_box','zinc',v,[(0,1,2,3,4),(9,8,7,6,5),*((i,i+5,(i+1)%5+5,(i+1)%5) for i in range(5))])
    for dz in (-.022,.022):
        m,r = axis(level),radius+.006
        bolt = [(m.x+r*cos(t),m.y+r*sin(t),level+dz) for t in np.linspace(0,-pi,13)]
        o.tube('u_bolt','metal',[(m.x+r,joint+.03,level+dz),*bolt,(m.x-r,joint+.03,level+dz)],.007,8)
    ball(o,'crossarm_joint','zinc',knob,.046,(1,0,0),16)
    o.rod('joint_lid','metal',knob+Vector((.025,0,0)),knob+Vector((.052,0,0)),.036,.031,16)
    for side,top in zip((-1,1),ends):
        c = Vector((x,y,z))+side*.393*right
        neck = c-.055*face
        run = [knob,knob+Vector((.03,side*.05,.004)),knob.lerp(Vector((neck.x-.03,neck.y,top)),.5)+Vector((.03,0,.008)),Vector((neck.x-.018,neck.y-side*.06,top)),
               Vector((neck.x-.002,neck.y-side*.015,top-.006)),Vector((neck.x,neck.y,top-.035)),Vector((neck.x,neck.y,z+.12))]
        o.tube('crossarm','aluminium',run,.022,12)
        o.post('lamp_neck','aluminium',neck.x,neck.y,z+.15,z+.215,.034,n=14)
        # Spun housing, round shield, lens in its ring, and a long hood open below.
        turned(o,'lamp_housing','aluminium',c,-face,[(-.004,.172),(.05,.168),(.1,.148),(.135,.115),(.16,.062),(.168,0)],32)
        turned(o,'lamp_shield','iron',c,face,[(-.008,.292),(0,.302),(.008,.3),(.014,.29)],48)
        o.rod('lens_ring','metal',c+.01*face,c+.024*face,.166,n=40)
        turned(o,'lens','flasher_red',c+.02*face,face,[(0,.152),(.012,.148),(.026,.11),(.034,.055),(.036,0)],40)
        for t in (0,pi/2,pi,1.5*pi):
            p = c+.198*(cos(t)*right+sin(t)*UP)
            o.rod('shield_screw','metal',p,p+.012*face,.007,n=8)
        # The hood is cut off slanting: full length over the upper half of the lens, down to nothing below its middle.
        verts,n = [],41
        for t in np.linspace(-.24,pi+.24,n):
            k = min(1,max(0,(sin(t)+.24)/.72))
            tip = .016+.355*k*k*(3-2*k)
            for s,r in ((.012,.172),(tip,.172-.04*tip),(tip,.167-.04*tip),(.012,.167)):
                verts.append(c+s*face+r*(cos(t)*right+sin(t)*UP)-.03*s*UP)
        last = 4*(n-1)
        faces = [(0,1,2,3),(last+3,last+2,last+1,last)]
        for j in range(0,last,4):
            faces += [(j+i,j+4+i,j+4+(i+1)%4,j+(i+1)%4) for i in range(4)]
        o.add('hood','iron',verts,faces)


def signal(x, y, az, row):
    # The first mast is a pipe of 136 mm, the second one of 141 mm.
    # All heights were measured from this level, in MAP height.
    o = Instance('crossing_signal',(x,y,row['z']),direction(az))
    foot,lean = row['foot'],row['lean']
    axis = lambda z: Vector((foot[0]+lean[0]*z,foot[1]+lean[1]*z,z))
    dz = row['rise']
    tray = row['tray']
    footing(o,axis(tray[2])[:2],tray)
    top = row['top']
    o.smooth |= {'mast','sleeve','mast_cap','sleeve_cap','crossarm','lamp_neck','lamp_housing','lens','hood','conduit','lamp_shield',
                 'crossarm_joint','lamp_body','marker_lens','cable_coil','gate_cable','gate_cord','u_bolt','elbow','elbow_collar','hub','hub_collar','hub_shaft','dome','dome_neck',
                 'casting_edge','drive','drive_lip','drive_cover','drive_clip','lamp_clamp','cord_nipple','foot_wall','junction_lid','junction'}
    if row['cap']=='sleeve':
        # A sleeve with four oval openings and a cap lengthens this mast.
        o.rod('mast','aluminium',axis(tray[2]+.425),axis(top-.43),row['radius'],n=28)
        windowed(o,'sleeve','aluminium',axis,top-.47,top-.05,.0755,(top-.37,top-.145,.5),first=pi/4)
        for a,b in ((-.47,-.44),(-.42,-.4)):
            o.rod('sleeve_band','zinc',axis(top+a),axis(top+b),.081,n=28)
        o.rod('sleeve_cap','aluminium',axis(top-.105),axis(top),.0775,n=28)
        o.rod('sleeve_lid','zinc',axis(top),axis(top+.008),.074,.066,28)
    else:
        o.rod('mast','aluminium',axis(tray[2]+.425),axis(top),row['radius'],n=28)
        o.rod('mast_cap','aluminium',axis(top-.036),axis(top+.004),.0735,n=28)
        # Marker lamp on the cap. Its lens looks to the west, its back is closed.
        c = axis(top)+Vector((0,0,.075))
        o.box('lamp_foot','iron',axis(top)+Vector((0,0,.014)),(.052,.046,.028))
        marker(o,c,Vector((0,-cos(.14),sin(.14))),False)
    x,y,z = row['cable'][0]
    gate(o,*row['arm'],row,2.186+dz,Vector((x,y,z+dz)))
    mechanism(o,row['gate'],dz,row,tray[2]+.385)
    coil(o,*[(x,y,z+dz) for x,y,z in row['coil']],.050,3)
    # Two level bars guide the raised arm between them. A strap runs from each bar to the side of the mast.
    z = row['bars']
    q = axis(z)
    r,end = row['radius'],row['bars_end']
    for side,reach in ((-1,-.665),(1,-.645)):
        xb = -.04+side*.158
        o.box('guide_bar','zinc',(xb,(reach+end)/2,z),(.035,end-reach,.055))
        inner = xb-side*.0205
        run = [Vector((inner,-.44,z)),Vector((inner,-.40,z)),Vector((q.x+side*(r+.004),q.y-.035,z)),Vector((q.x+side*(r+.004),q.y+.045,z))]
        for m,n in zip(run,run[1:]):
            o.beam('guide_strap','zinc',m,n,.006,.044)
        o.rod('bar_spacer','metal',(xb,q.y,z),(q.x,q.y,z),.012,n=10)
        o.rod('bar_nut','metal',(xb+side*.012,q.y,z),(xb+side*.030,q.y,z),.017,n=6)
        m = run[1].lerp(run[2],.55)
        o.rod('bar_nut','metal',m-Vector((side*.014,0,0)),m+Vector((side*.016,0,0)),.011,n=6)
    o.rod('bar_band','metal',axis(z-.055),axis(z-.030),r+.006,n=24)
    # Crossbuck on two bands around the mast, each with a rod to one of its bolts.
    x,y,z = row['sign']
    crossbuck(o,row['sign'],*row['sign_angles'])
    for d in (-.14,.14):
        m = axis(z+d)
        o.rod('sign_band','metal',m-Vector((0,0,.007)),m+Vector((0,0,.007)),row['radius']+.005,n=24)
        o.box('band_clamp','zinc',m+Vector((.098,0,0)),(.058,.062,.036))
        o.rod('band_bolt','metal',m+Vector((.09,-.05,0)),m+Vector((.09,.05,0)),.008,n=6)
        o.rod('sign_arm','zinc',m+Vector((.10,0,0)),(x-.012,y,z+d),.0125,n=12)
    flashers(o,row['flashers'],row['crossarm'],row['joint'],axis,row['radius'])
    o.finish()
