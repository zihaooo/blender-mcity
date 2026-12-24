"""Buildings / tunnel. Dimensions in metres.

Seven portal frames at 10 ft on two concrete walls, with corrugated steel on the roof and sides.
The roof, rafters and wall tops follow the road grade. Columns are plumb and the wall sheets level.
Measured on the portal planes, the unrolled walls and the ceiling, in both drives.
"""
from math import cos, pi, sin
from collections import Counter

from mcity.blender.parts import Instance, Matrix, Vector, angle, base, ground, np, site
from components.traffic_signs.panel.alphabet import legend
from components.traffic_signs.panel.model import IN, INK, panel, rectangle

GRADE = .0306            # roof, rafters and wall tops
ROOF = 4.955             # MAP height of the roof surface at the south edge
BAY = 3.048
PITCH = .127             # corrugation of the roof and the walls
FACE = 4.50              # outer face of the side sheets
WARNING = 'traffic_control/sign/warning'


def sheet(o, label, mat, polygons, offset):
    """Solid of small thickness from polygons that share edges."""
    offset = Vector(offset)
    verts,ids,faces = [],{},[]
    for polygon in polygons:
        face = []
        for p in polygon:
            key = tuple(round(c,6) for c in p)
            if key not in ids:
                ids[key] = len(verts)
                verts.append(Vector(p))
            if ids[key] not in face:
                face.append(ids[key])
        if len(face)>2:
            faces.append(face)
    a,b,c = (verts[i] for i in faces[0][:3])
    if (b-a).cross(c-a).dot(offset)>0:
        faces = [f[::-1] for f in faces]
    n = len(verts)
    edges = Counter((i,j) for f in faces for i,j in zip(f,f[1:]+f[:1]))
    rim = [(j,i,n+i,n+j) for i,j in edges if (j,i) not in edges]
    o.add(label,mat,verts+[v+offset for v in verts],
          [tuple(f) for f in faces]+[tuple(n+i for i in f[::-1]) for f in faces]+rim)


def wave(start, end, low, high):
    """Trapezoidal corrugation as (position, depth) knots."""
    knots = []
    k = 0
    while True:
        for u,d in ((0,high),(.047,high),(.0635,low),(.1105,low)):
            p = start+k*PITCH+u
            if p>=end:
                a,b = knots[-1]
                t = (end-a)/(p-a)
                return knots+[(end,b+t*(d-b))]
            knots.append((p,d))
        k += 1


def section(o, label, a, b, depth, width, plate=.01, up=Vector((0,0,1))):
    """Rolled I section between two points. Up points from flange to flange."""
    a,b,up = Vector(a),Vector(b),Vector(up)
    along = (b-a).normalized()
    across = along.cross(up).normalized()
    up = across.cross(along)
    rot = Matrix((along,-across,up)).transposed()     # right-handed, so the faces point outward
    size = (b-a).length
    middle = (a+b)/2
    for s in (-1,1):
        o.box(label,'zinc',middle+s*(depth-plate)/2*up,(size,width,plate),rot)
    o.box(label,'zinc',middle,(size,plate*.8,depth-2*plate),rot)


def banner(o):
    """White print on the east wall in July. Its left part has come off and hangs folded."""
    face = dict(side=1,rotation=Matrix.Rotation(-pi/2,3,'Z'),origin=(0,-FACE,0))
    down = -o.start.z
    def print_on(label,mat,x,outline,holes=(),depth=INK):
        panel(o,label,mat,x,0,[(u,v+down) for u,v in outline],depth=depth,
              holes=[[(u,v+down) for u,v in hole] for hole in holes],**face)
    print_on('banner','banner',.004,[(18.13,4.65),(16.31,4.65),(12.73,2.88),(11.62,2.68),(12.35,1.21),
                                    (13.0,1.28),(14.54,2.68),(18.15,2.71)],depth=.004)
    for a,b in (((16.0,4.36),(12.75,2.72)),((15.4,3.85),(12.8,2.35)),((14.9,3.2),(12.9,1.8))):
        o.beam('banner_fold','banner',(a[0],-FACE-.012,a[1]+down),(b[0],-FACE-.03,b[1]+down),.05,.07)
    def oval(x,z,w,h):
        return [(x+w/2*cos(i*pi/24),z+h/2*sin(i*pi/24)) for i in range(48)]
    x = .0085
    print_on('letter','banner_blue',x,oval(16.36,3.66,1.18,1.0),[oval(16.36,3.66,.58,.88)])
    print_on('letter','banner_blue',x,[(17.0,4.14),(17.0,3.84),(17.05,3.84),(17.18,4.08),(17.37,4.08),
             (17.37,3.25),(17.24,3.23),(17.24,3.19),(17.78,3.19),(17.78,3.23),(17.65,3.25),(17.65,4.08),
             (17.82,4.08),(17.95,3.84),(18.0,3.84),(18.0,4.14)])
    print_on('letter','banner_blue',x,[(15.56,3.90),(15.68,3.74),(15.72,3.52),(15.65,3.32),(15.46,3.20),
             (15.08,3.18),(15.24,3.27),(15.37,3.40),(15.42,3.62)])


def clearance(o, side, x, z):
    """W12-2a, 78 x 24 in, on two short posts above the roof edge."""
    at = dict(rotation=Matrix.Identity(3),origin=(x,1.84*side,0))
    def plate(label,mat,depth,outline,thick=INK,holes=()):
        panel(o,label,mat,depth,z,outline,side,thick,holes=holes,path=WARNING,**at)
    def line(d):
        return rectangle(78*IN-2*d,24*IN-2*d,1.5*IN-d)
    plate('aluminium_blank','aluminium',0,line(0),.00254)
    plate('face','warning_yellow',.00254,line(0))
    ink = .00254+INK
    plate('keyline','iron',ink,line(.5*IN),holes=[line(1.45*IN)])
    for word,height,centre,y,width in (('13',12*IN,0,-.600,.394),('FT',8*IN,-2*IN,-.187,.320),
                                     ('9',12*IN,0,.368,.242),('IN',8*IN,-2*IN,.668,.250)):
        legend(o,word,ink,z+centre,height,series='D',y=y,side=side,width=width,
               angle=at['rotation'],path=WARNING,origin=at['origin'])
    for y in (-.61,.61):
        q = Vector((x-side*.03,1.84*side+y,0))
        o.box('sign_post','zinc',q+Vector((0,0,z-.08)),(.05,.05,.60),path=WARNING)
        for h in (-.23,.23):
            r = q+Vector((side*(.03+ink),0,z+h))
            o.rod('bolt','zinc',r,r+Vector((side*.006,0,0)),.010,.006,n=12,path=WARNING)
    o.box('sign_rail','zinc',(x-side*.06,1.84*side,z-.360),(.09,1.88,.03),path=WARNING)


def tunnel():
    a,b = site['tunnel']
    o = Instance('tunnel',base(a),angle(a,b))
    length = (Vector(b)-Vector(a)).length
    down = -o.start.z
    def roof(x):
        return ROOF+GRADE*x+down
    def sill(x):
        return roof(x)-3.572
    frames = [.23+BAY*i for i in range(7)]

    for k in (-1,1):
        # Concrete wall with a pilaster under each column. The sides of the frame are seen from outside.
        ends = [-.09]+[v for x in frames for v in (x-.305,x+.305)][1:-1]+[length+.09]
        for i,(p,q) in enumerate(zip(ends,ends[1:])):
            y0,y1 = 3.95,4.475 if i%2==0 else 4.30
            foot = min(ground(*(o.start+o.inv.transposed() @ Vector((x,k*y1,0))).xy) for x in (p,q))+down-.35
            pts = [(x,k*y,z) for y in (y0,y1) for x,z in ((p,foot),(q,foot),(q,sill(q)),(p,sill(p)))]
            faces = [(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]
            o.add('foundation','concrete',pts,faces if k>0 else [f[::-1] for f in faces])
        # Side sheets stop at every column line, where a flat strip lies behind them.
        low = 1.05+down
        stops = [0]+[v for x in frames[1:-1] for v in (x-.06,x+.06)]+[length]
        for p,q in zip(stops[::2],stops[1::2]):
            knots = wave(low,roof(q),FACE-.06,FACE)
            polygons = []
            for (z0,y0),(z1,y1) in zip(knots,knots[1:]):
                # Cut each level fold where it meets the sloping eave.
                ring = [(p,y0,z0),(q,y0,z0),(q,y1,z1),(p,y1,z1)]
                clipped = []
                for m,n in zip(ring,ring[1:]+ring[:1]):
                    dm,dn = m[2]-roof(m[0])+.02,n[2]-roof(n[0])+.02
                    if dm<=0:
                        clipped.append(m)
                    if dm*dn<0:
                        t = dm/(dm-dn)
                        clipped.append(tuple(u+t*(v-u) for u,v in zip(m,n)))
                if len(clipped)>2:
                    polygons.append([(x,k*y,z) for x,y,z in clipped])
            sheet(o,'cladding','zinc',polygons,(0,-k*.0015,0))
        for x in frames[1:-1]:
            top = roof(x)-.02
            o.box('seam','zinc',(x,k*(FACE-.062),(low+top)/2),(.16,.003,top-low))
            for v in (-.0615,.0615):
                o.box('seam','zinc',(x+v,k*(FACE-.030),(low+top)/2),(.003,.062,top-low))
        for x in (.07,length-.07):
            top = roof(x)
            o.box('edge_trim','zinc',(x,k*(FACE+.007),(low+top)/2),(.14,.012,top-low))
        y = k*(FACE+.009)
        o.beam('eave_trim','zinc',(0,y,roof(0)-.08),(length,y,roof(length)-.08),.016,.16)

    # Roof sheet with lengthwise folds, and the flat trim across both ends.
    knots = wave(-FACE,FACE,-.062,0)
    sheet(o,'roof','zinc',[[(0,y0,roof(0)+d0),(length,y0,roof(length)+d0),
                          (length,y1,roof(length)+d1),(0,y1,roof(0)+d1)]
                         for (y0,d0),(y1,d1) in zip(knots,knots[1:])],(0,0,-.0015))
    for x in (-.006,length+.006):
        o.box('roof_trim','zinc',(x,0,roof(x)-.031),(.012,2*FACE+.03,.066))

    for i,x in enumerate(frames):
        rafter = roof(x)-.136
        section(o,'rafter',(x,-4.34,rafter),(x,4.34,rafter),.138,.15)
        if 0<i<6:
            o.box('splice','zinc',(x,.05,rafter-.076),(.17,.75,.012))
        for k in (-1,1):
            foot,top = sill(x)+.02,roof(x)-.205
            section(o,'column',(x,k*4.22,foot),(x,k*4.22,top),.30,.20,.012,up=(0,k,0))
            o.box('base_plate','zinc',(x,k*4.20,foot-.012),(.34,.40,.036))
            for u in (-.13,.13):
                for y in (4.04,4.36):
                    o.post('anchor','metal',x+u,k*y,foot,foot+.07,.011,n=8)
    for i,(p,q) in enumerate(zip(frames,frames[1:])):
        # Diagonals run from the columns to the middle of the next rafter towards the centre.
        far,near = (q,p) if i<3 else (p,q)
        inward = 1 if far>near else -1
        for k in (-1,1):
            m,n = near+inward*.08,far-inward*.08
            o.beam('brace','zinc',(m,k*3.98,roof(m)-.115),(n,k*.50,roof(n)-.115),.05,.03)
            s,t = p+.10,q-.10
            for y,h,w,d in ((4.09,-.165,.008,.20),(4.13,-.069,.08,.008),(4.13,-.261,.08,.008)):
                o.beam('eave_strut','zinc',(s,k*y,roof(s)+h),(t,k*y,roof(t)+h),w,d)

    clearance(o,-1,-.13,roof(0)+.377)
    clearance(o,1,length+.05,roof(length)+.370)
    banner(o)
    o.finish()
