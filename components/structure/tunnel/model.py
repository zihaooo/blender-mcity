"""Buildings / tunnel. Dimensions in metres.

Seven portal frames at 10 ft on two concrete walls, with corrugated steel on the roof and sides.
The roof, rafters and wall tops follow the road grade. Columns are plumb and the wall sheets level.
A column is a square tube with a flat closure plate on its north side, which folds onto the wall sheet.
Measured on the portal planes, the unrolled walls and the ceiling, in both drives.
"""
from math import cos, pi, sin
from collections import Counter

from mcity.blender.parts import Instance, Matrix, Vector, angle, base, ground, np, site
from components.shared.panel.alphabet import legend
from components.shared.panel.model import IN, INK, panel, rectangle

GRADE = .0295            # roof and rafters
ROOF = 4.974             # MAP height of the roof surface at x = 0
WALL = 1.357             # MAP height of the concrete walls at x = 0, and their slope
WALL_GRADE = .0304
FIRST = .21              # first column line, and the bay
BAY = 3.048
OVERHANG = .315          # sheets and concrete walls beyond the outer column lines
PITCH = .127             # corrugation of the roof and the walls
FACE = 4.50              # outer face of the side sheets
TRIM = .075              # flat strip around both portals
TUBE = .145              # column, square
COLUMN = 4.2125          # distance of the column line from the tunnel axis
MIDDLE = .018            # middle of the plates half way along the rafters
INSET = {(-1,6):.03}     # the north-east column stands closer to the road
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


def hollow(o, label, a, b, width, height, wall=.006):
    """Rectangular tube with open ends between two points."""
    a,b = Vector(a),Vector(b)
    along = (b-a).normalized()
    across = along.cross(Vector((0,0,1))).normalized()
    up = across.cross(along)
    ring = [(-1,-1),(1,-1),(1,1),(-1,1)]
    pts = [p+u*(width/2-t)*across+v*(height/2-t)*up for p in (a,b) for t in (0,wall) for u,v in ring]
    faces = []
    for i in range(4):
        k = (i+1)%4
        faces += [(i,k,8+k,8+i),(4+k,4+i,12+i,12+k),(k,i,4+i,4+k),(8+i,8+k,12+k,12+i)]
    o.add(label,'zinc',pts,[f[::-1] for f in faces])


def banner(o):
    """White print on the east wall in July. Its left part has come off and hangs folded."""
    face = dict(side=1,rotation=Matrix.Rotation(-pi/2,3,'Z'),origin=(0,-FACE,0))
    down = -o.start.z
    def print_on(label,mat,x,outline,holes=(),depth=INK):
        panel(o,label,mat,x,0,[(u,v+down) for u,v in outline],depth=depth,
              holes=[[(u,v+down) for u,v in hole] for hole in holes],**face)
    print_on('banner','banner',.004,[(18.13,4.65),(16.31,4.65),(12.73,2.88),(11.62,2.68),(12.35,1.21),
                                    (13.0,1.28),(14.54,2.68),(18.15,2.71)],depth=.004)
    # The folds lie outside the sheet as a whole.
    for a,b in (((16.0,4.36),(12.75,2.72)),((15.4,3.85),(12.8,2.35)),((14.9,3.2),(12.9,1.8))):
        o.beam('banner_fold','banner',(a[0],-FACE-.029,a[1]+down),(b[0],-FACE-.031,b[1]+down),.05,.07)
    def oval(x,z,w,h):
        return [(x+w/2*cos(i*pi/24),z+h/2*sin(i*pi/24)) for i in range(48)]
    x = .0085
    print_on('letter','banner_blue',x,oval(16.36,3.66,1.18,1.0),[oval(16.36,3.66,.58,.88)])
    print_on('letter','banner_blue',x,[(17.0,4.14),(17.0,3.84),(17.05,3.84),(17.18,4.08),(17.37,4.08),
             (17.37,3.25),(17.24,3.23),(17.24,3.19),(17.78,3.19),(17.78,3.23),(17.65,3.25),(17.65,4.08),
             (17.82,4.08),(17.95,3.84),(18.0,3.84),(18.0,4.14)])
    print_on('letter','banner_blue',x,[(15.56,3.90),(15.68,3.74),(15.72,3.52),(15.65,3.32),(15.46,3.20),
             (15.08,3.18),(15.24,3.27),(15.37,3.40),(15.42,3.62)])


def clearance(o, side, x, z, edge):
    """W12-2a, 78 x 24 in, on two flat straps in front of the roof edge. edge is the height of the roof there."""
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
        q = Vector((x,1.84*side+y,0))
        low,high = edge-.035,z+.26
        o.box('sign_strap','zinc',q+Vector((-side*.004,0,(low+high)/2)),(.008,.030,high-low),path=WARNING)
        for h in (-.23,.23):
            r = q+Vector((side*ink,0,z+h))
            o.rod('bolt','zinc',r,r+Vector((side*.006,0,0)),.010,.006,n=12,path=WARNING)


def wall_block(o, k, p, q, y0, y1, foot, top, ends):
    """Concrete block with bevelled edges on the road side. ends holds the bevel at p and at q."""
    c,(a,b) = .03,ends
    low = [(p+a,y0),(q-b,y0),(q,y0+b),(q,y1),(p,y1),(p,y0+a)]
    high = [(p+1.5*a,y0+c),(q-1.5*b,y0+c),(q-b,y0+c+.5*b),(q-b,y1),(p+a,y1),(p+a,y0+c+.5*a)]
    rings = [[(x,k*y,foot) for x,y in low],[(x,k*y,top(x)-c) for x,y in low],[(x,k*y,top(x)) for x,y in high]]
    faces = [tuple(range(6))[::-1],tuple(range(12,18))]
    faces += [(n+i,n+(i+1)%6,n+6+(i+1)%6,n+6+i) for n in (0,6) for i in range(6)]
    o.add('foundation','concrete',[v for ring in rings for v in ring],faces if k>0 else [f[::-1] for f in faces])


def column(o, k, x, y, foot, top):
    """Square tube with base plate, cap, knife plate and closure plate. foot and top are the ends of the tube.

    The closure plate reaches into the gap between two wall sheets.
    """
    face = x+TUBE/2
    y0,y1 = y-.0175,FACE-.01
    o.box('column','zinc',(x,k*y,(foot+top)/2),(TUBE,TUBE,top-foot))
    # Closure plate in two lengths, then the strip that is screwed to the wall sheet.
    joint = foot+.34
    end = top+.012
    for z0,z1,d in ((foot+.004,joint,.0015),(joint-.05,end,.0045)):
        o.box('closure','zinc',(face+d,k*(y0+y1)/2,(z0+z1)/2),(.003,y1-y0,z1-z0))
        o.box('closure','zinc',(x+.11625,k*(FACE-.0645-d),(z0+z1)/2),(.0875,.003,z1-z0))
    for i in range(int((end-foot)/PITCH)):
        z = foot+.07+i*PITCH
        o.rod('screw','metal',(x+.12,k*(FACE-.066),z),(x+.12,k*(FACE-.0745),z),.007,n=6)
    # Knife plate below the rafter end.
    o.box('knife_plate','zinc',(x,k*(y-TUBE/2-.013),top-.155),(.010,.030,.25))
    # Base plate on a grout bed, with four anchors.
    y0,y1 = y-.185,y+.185
    bed = [(x+u*.21,k*v,foot-.066+u*.21*WALL_GRADE) for u,v in ((-1,y0),(1,y0),(1,y1),(-1,y1))]
    bed += [(x+u*.19,k*v,foot-.025) for u,v in ((-1,y0+.02),(1,y0+.02),(1,y1-.02),(-1,y1-.02))]
    faces = [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    o.add('grout','concrete',bed,faces if k>0 else [f[::-1] for f in faces])
    o.box('base_plate','zinc',(x,k*y,foot-.0125),(.35,.30,.025))
    for u in (-.125,.125):
        for v in (-.105,.105):
            o.post('anchor','metal',x+u,k*(y+v),foot,foot+.085,.010,n=8)
            o.post('anchor_nut','metal',x+u,k*(y+v),foot,foot+.022,.019,n=6)
    # Cap with four studs, which carry the gusset plate.
    o.box('cap_plate','zinc',(x,k*y,top+.005),(TUBE,TUBE,.010))
    for u in (-.05,.05):
        for v in (-.05,.05):
            o.post('stud','metal',x+u,k*(y+v),top+.010,top+.054,.009,n=8)
            o.post('nut','metal',x+u,k*(y+v),top+.010,top+.026,.017,n=6)


def gusset(o, k, x, z, west, east):
    """Level plate through the end of a rafter. west and east are its reach along the tunnel."""
    def half(r):
        return [(r,3.80),(r,4.19),(.22,4.24),(.155,4.315)] if r>.2 else [(r,3.77),(r,4.315)]
    ring = [(x+u,k*v) for u,v in half(east)]+[(x-u,k*v) for u,v in half(west)[::-1]]
    n = len(ring)
    faces = [tuple(range(n))[::-1],tuple(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
    o.add('gusset','zinc',[(u,v,z+d) for d in (-.004,.004) for u,v in ring],faces if k>0 else [f[::-1] for f in faces])


def tunnel():
    a,b = site['tunnel']
    o = Instance('tunnel',base(a),angle(a,b))
    down = -o.start.z
    def roof(x):
        return ROOF+GRADE*x+down
    def sill(x):
        return WALL+WALL_GRADE*x+down
    frames = [FIRST+BAY*i for i in range(7)]
    south,north = frames[0]-OVERHANG,frames[-1]+OVERHANG
    low = 1.05+down

    for k in (-1,1):
        # Concrete wall with a pilaster under each column. The sides of the frame are seen from outside.
        ends = [v for x in frames for v in (x-OVERHANG,x+OVERHANG)]
        for i,(p,q) in enumerate(zip(ends,ends[1:])):
            y1 = 4.435 if i%2==0 else 4.30
            foot = min(ground(*(o.start+o.inv.transposed() @ Vector((x,k*y1,0))).xy) for x in (p,q))+down-.35
            wall_block(o,k,p,q,3.95,y1,foot,sill,(.03 if p==south else .012,.03 if q==north else .012))
        # Side sheets stop at every column line, where the closure plate and its strip lie behind the gap.
        stops = [south]+[v for x in frames for v in (x+.02,x+.15)]+[north]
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
        for x in frames:
            top = roof(x)-.02
            # The strip closes the whole gap from behind: no light falls past the column into the tunnel.
            o.box('seam','zinc',(x+.0895,k*(FACE-.062),(low+top)/2),(.138,.0015,top-low))
            for v in (.0215,.1485):
                o.box('seam','zinc',(x+v,k*(FACE-.030),(low+top)/2),(.003,.062,top-low))
        # Flat strips around the portals: one leg covers the open folds, the other lies on the side sheet.
        for x,s in ((south,-1),(north,1)):
            top = roof(x)+.004
            o.box('portal_trim','zinc',(x+s*.0015,k*(FACE+.005-TRIM/2),(low+top-TRIM)/2),(.003,TRIM,top-TRIM-low))
            o.box('portal_trim','zinc',(x-s*.05,k*(FACE+.0025),(low+top-.007)/2),(.10,.005,top-.007-low))
        y = k*(FACE+.003)
        p,q = south+.10,north-.10
        o.beam('eave_trim','zinc',(p,y,roof(p)-.08),(q,y,roof(q)-.08),.006,.16)

    # Roof sheet with lengthwise folds, and the flat strip across both ends.
    knots = wave(-FACE,FACE,-.062,0)
    sheet(o,'roof','zinc',[[(south,y0,roof(south)+d0),(north,y0,roof(north)+d0),
                          (north,y1,roof(north)+d1),(south,y1,roof(south)+d1)]
                         for (y0,d0),(y1,d1) in zip(knots,knots[1:])],(0,0,-.0015))
    for x,s in ((south,-1),(north,1)):
        o.box('portal_trim','zinc',(x+s*.0015,0,roof(x)+.004-TRIM/2),(.003,2*FACE+.01,TRIM))
        o.beam('portal_trim','zinc',(x,0,roof(x)+.002),(x-s*.10,0,roof(x-s*.10)+.002),2*FACE+.01,.004)

    for i,x in enumerate(frames):
        rafter = roof(x)-.129
        inset = [INSET.get((k,i),0) for k in (-1,1)]
        hollow(o,'rafter',(x,inset[0]-4.10,rafter),(x,4.10-inset[1],rafter),.14,.13)
        if 0<i<6:
            o.box('splice','zinc',(x,MIDDLE,rafter-.071),(.17,.765,.012))
        for k,d in zip((-1,1),inset):
            column(o,k,x,COLUMN-d,sill(x)+.06,roof(x)-.170)
            gusset(o,k,x,roof(x)-.112,.155 if i==0 else .30,.155 if i==6 else .30)
    for i,(p,q) in enumerate(zip(frames,frames[1:])):
        # Diagonals run from the columns to the middle of the next rafter towards the centre.
        far,near = (q,p) if i<3 else (p,q)
        inward = 1 if far>near else -1
        # They meet on a level plate, which is welded to that rafter just below its top on the side they come from.
        o.box('gusset','zinc',(far-inward*.157,MIDDLE,roof(far)-.112),(.176,.765,.008))
        for k in (-1,1):
            m,n,edge = near+inward*.06,far-inward*.085,far-inward*.25
            start = Vector((m,k*4.13,roof(m)-.093))
            end = start+(Vector((edge,MIDDLE+k*.385,roof(edge)-.093))-start)*((n-m)/(edge-m))
            o.beam('brace','zinc',start,end,.06,.030)
            for d in (.03,.105,.18):
                bolt = end+(start-end).normalized()*d
                o.post('bolt','metal',bolt.x,bolt.y,roof(bolt.x)-.129,roof(bolt.x)-.115,.011,n=6)
            for d in (.07,.13,.19,.25,.31):
                bolt = start+(end-start).normalized()*d
                o.post('bolt','metal',bolt.x,bolt.y,bolt.z-.036,bolt.z-.022,.011,n=6)
            # Tube along the eave, slotted onto a tongue of each gusset plate.
            s,t = p+.34,q-.34
            hollow(o,'eave_beam',(s,k*4.18,roof(s)-.133),(t,k*4.18,roof(t)-.133),.14,.138)
            for x,e in ((p,1),(q,-1)):
                m,n = x+e*.30,x+e*.50
                o.beam('gusset','zinc',(m,k*4.17,roof(x)-.112),(n,k*4.17,roof(n)-.122),.09,.008)
                for u in (.39,.45):
                    z = roof(x+e*u)-.202
                    o.post('bolt','metal',x+e*u,k*4.18,z-.012,z,.014,n=6)

    clearance(o,-1,south-.011,5.318+down,roof(south))
    clearance(o,1,north+.011,5.862+down,roof(north))
    banner(o)
    o.finish()
