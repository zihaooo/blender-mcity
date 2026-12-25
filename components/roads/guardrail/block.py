"""The two offset blocks between post and beam, measured in close views of both drives. Metres.

Block frame: x along the beam, u from the front flange of the post towards traffic, z above the rail top.
Each function gives (vertices, faces) of one closed skin per piece. The faces turn outwards."""
import numpy as np

DEPTH = .1895       # flange to the back of the beam
RAIL = .318         # height of the beam
TOP = .020          # post top above the rail top; the hollow block hangs on it

# Upper lobe of the hollow block. Rows from the rim down to the waist: half width and height at each depth.
STATIONS = [0,.039,.080,.118,.160,DEPTH]
SIDE = [([.0405,.0405,.041,.042,.0435,.045],[.0337,.0252,.0163,.0078,.0005,-.007]),
        ([.045,.0455,.0465,.0475,.0485,.049],[-.009,-.009,-.009,-.010,-.011,-.016]),
        ([.049,.0495,.050,.050,.050,.050],[-.034,-.036,-.039,-.042,-.046,-.0505]),
        ([.048,.0485,.049,.049,.049,.049],[-.070,-.073,-.075,-.077,-.079,-.080]),
        ([.043]*6,[-.115]*6),
        ([.041]*6,[-RAIL/2]*6)]
# Ramp in front of the opening: middle, half way and edge. It ends in an arch above the beam.
ARCH = [.195,.194,.192]
RAMP = [([0]*5,[.0146,.0142,.0138,.0132,.0125]),
        ([.014,.0155,.017,.018,.018],[.0146,.0138,.0126,.0113,.0098]),
        ([.029,.0315,.0345,.036,.036],[.0146,.0115,.0081,.0045,.0012])]
RIM = [(.029,.0337),(.029,.0252),(.0315,.0163)]     # inner edge of the rim at the first three stations
# Hollow in the side between the rim and the lobe, from the post to the fifth station: lip under the rim, its two inner edges.
RECESS = [([.0405,.0405,.041,.042,.0435],[.0277,.0192,.0103,.0018,-.0055]),
          ([.0315,.0315,.025,.025,.027],[.0116,.0104,.0051,.0015,-.0065]),
          ([.0315,.0315,.025,.025,.027],[-.004,-.004,-.004,-.006,-.0095])]
WALL,FLOOR = .011,-.15      # back wall and depth of the pocket


def nose(h):
    """How far the block reaches into the hollow behind the crest of the beam."""
    return float(np.interp(-h,[0,.014,.044,.0587,.074,.108,RAIL/2],[0,0,.031,.046,.031,0,0]))


class Skin:
    def __init__(self):
        self.verts,self.index,self.faces = [],{},[]

    def face(self,out,*points):
        """One face, turned towards `out`. Points that coincide are joined."""
        points = [tuple(round(float(c),6) for c in p) for p in points]
        normal = sum(np.cross(np.subtract(p,points[0]),np.subtract(q,points[0])) for p,q in zip(points[1:],points[2:]))
        if normal@np.array(out,float)<0:
            points = points[::-1]
        ids = []
        for p in points:
            if p not in self.index:
                self.index[p] = len(self.verts)
                self.verts.append(p)
            if self.index[p] not in ids:
                ids.append(self.index[p])
        if len(ids)>2:
            self.faces.append(tuple(ids))

    def pair(self,out,*points):
        """A face and its mirror image."""
        self.face(out,*points)
        self.face((-out[0],*out[1:]),*[(-x,u,z) for x,u,z in points])

    def box(self,lo,hi):
        x,u,z = zip(lo,hi)
        for a in range(3):
            for s in (0,1):
                b,c = [i for i in range(3) if i!=a]
                corner = lambda i,j: tuple((x,u,z)[k][{a:s,b:i,c:j}[k]] for k in range(3))
                out = [0,0,0]
                out[a] = 2*s-1
                self.face(out,corner(0,0),corner(1,0),corner(1,1),corner(0,1))


def hollow(hook=True):
    """Moulded hollow block: a lobe behind each crest of the beam, flared towards it, and a waist between them.
    The upper end is open behind a sloping rim, the lower end is closed. hook: the bar over the opening is thick and
    reaches over the edge of the flange. Two blocks on the bridge deck have only a thin bar."""
    s = Skin()
    for end in (1,-1):
        shell(s,(lambda h: h) if end>0 else (lambda h: -RAIL-h),end,end>0,hook)
    # The face to the post, in one piece with both notches.
    edge = [(x[0],h[0]) for x,h in (SIDE[0],*RECESS,*SIDE[1:])]
    cut = lambda is_open: [RIM[0],(RIM[0][0],TOP)] if is_open else [RIM[0],*[(x,.017) for x in (RIM[0][0],.014,0)]]
    up = edge[::-1]+cut(True)
    down = [(x,-RAIL-h) for x,h in edge[:-1]]
    low = [(x,-RAIL-h) for x,h in cut(False)]
    right = low[::-1]+down+up
    s.face((0,-1,0),*[(x,0,z) for x,z in right],*[(-x,0,z) for x,z in right[::-1]])
    return s.verts,s.faces


def shell(s,level,end,is_open,hook):
    up = lambda x,u,z: (x,u,z*end)
    front = lambda i,j: DEPTH+nose(SIDE[j][1][-1]) if i==5 else STATIONS[i]
    side = lambda i,j: (SIDE[j][0][i],front(i,j),level(SIDE[j][1][i]))
    ramp = lambda i,j: (RAMP[j][0][i-1],ARCH[j] if i==5 else STATIONS[i],level(RAMP[j][1][i-1]))
    rim = lambda i: (RIM[i][0],STATIONS[i],level(RIM[i][1]))
    flip = lambda p: (-p[0],*p[1:])
    groove = lambda i,j: (RECESS[j][0][i],STATIONS[i],level(RECESS[j][1][i]))
    for i in range(5):
        for j in range(1,5):
            s.pair((1,0,0),side(i,j),side(i+1,j),side(i+1,j+1),side(i,j+1))
    for i in range(4):
        for out,a,b in (((1,0,0),lambda i: side(i,0),lambda i: groove(i,0)),(up(0,0,-1),lambda i: groove(i,0),lambda i: groove(i,1)),
                        ((1,0,0),lambda i: groove(i,1),lambda i: groove(i,2)),(up(0,0,1),lambda i: groove(i,2),lambda i: side(i,1))):
            s.pair(out,a(i),a(i+1),b(i+1),b(i))
    s.pair((0,-1,0),*[groove(4,j) for j in range(3)],side(4,1))
    s.pair((1,0,0),side(4,0),side(5,0),side(5,1),side(4,1),groove(4,0))
    for i in range(1,5):
        for j in range(2):
            s.pair(up(0,0,1),ramp(i,j),ramp(i+1,j),ramp(i+1,j+1),ramp(i,j+1))
        if i>2:
            s.pair(up(0,0,1),ramp(i,2),ramp(i+1,2),side(i+1,0),side(i,0))
    # Rim, level with the ramp from the fourth station on.
    s.pair(up(0,0,1),rim(0),rim(1),side(1,0),side(0,0))
    s.pair(up(0,0,1),rim(1),rim(2),side(2,0),side(1,0))
    s.pair(up(0,0,1),rim(2),ramp(3,2),side(3,0),side(2,0))
    s.pair((-1,0,0),rim(1),rim(2),ramp(2,2),ramp(1,2))
    s.pair((-1,0,0),rim(2),ramp(3,2),ramp(2,2))
    x = RIM[0][0]
    if is_open:
        at = lambda u,h: (x,u,level(h))
        floor,edge,lip = FLOOR,RAMP[2][1][0],TOP
        s.pair((-1,0,0),rim(0),rim(1),at(.039,edge),at(.039,floor),at(WALL,floor),at(WALL,lip),at(0,lip))
        s.face((0,-1,0),ramp(1,2),ramp(1,1),ramp(1,0),flip(ramp(1,1)),flip(ramp(1,2)),flip(at(.039,floor)),at(.039,floor))
        s.face((0,1,0),at(WALL,lip),flip(at(WALL,lip)),flip(at(WALL,floor)),at(WALL,floor))
        s.face(up(0,0,1),at(WALL,lip),flip(at(WALL,lip)),flip(at(0,lip)),at(0,lip))
        s.face(up(0,0,1),at(WALL,floor),flip(at(WALL,floor)),flip(at(.039,floor)),at(.039,floor))
        # Bar over the two slots, with the tongue that hooks behind the flange.
        bar = [(-.014,.0367),(WALL,.0313),(WALL,.0263),(-.009,.0306),(-.009,.012),(-.014,.012)]
        w = SIDE[0][0][0]
        top = lambda q,sign: (sign*w,q[0],level(q[1]))
        neck = lambda q,sign: (sign*.022,q[0],level(q[1]))
        plate = [bar[0],bar[1],bar[2],bar[3],(-.014,.0317)] if hook else [(0,.0317),(WALL,.0313),(WALL,.0275),(0,.028)]
        middle = [sum(q[i] for q in plate)/len(plate) for i in (0,1)]
        s.pair((1,0,0),*[top(q,1) for q in plate])
        for a,b in zip(plate,plate[1:]+plate[:1]):
            m,n = (a[0]+b[0])/2,(a[1]+b[1])/2
            s.face((0,m-middle[0],end*(n-middle[1])),top(a,1),top(b,1),top(b,-1),top(a,-1))
        for sign in (-1,1) if hook else ():
            lo,hi = sorted((sign*.004,sign*.022))
            a,b = sorted((level(.012),level(.031)))
            s.box((lo,-.014,a),(hi,-.009,b))
        a,b = sorted((level(lip),level(.028)))
        s.box((-.004,0,a),(.004,WALL,b))
    else:
        back = lambda j: ((0,.014,x)[j],0,level(.017))
        for j in range(2):
            s.pair(up(0,0,1),back(j),ramp(1,j),ramp(1,j+1),back(j+1))
        s.pair((-1,0,0),rim(0),rim(1),ramp(1,2),back(2))
    # Mouth of the arch: its edge, a short dark hollow and the face below.
    lip = [(0,ARCH[0],level(.0075)),(.0165,ARCH[1],level(.0048)),(.0315,ARCH[2],level(-.004)),(.0315,DEPTH,level(-.014))]
    deep = [(px,.11,z) for px,_,z in lip]
    for j in range(2):
        s.pair((0,1,0),ramp(5,j),ramp(5,j+1),lip[j+1],lip[j])
        s.pair(up(0,0,-1),lip[j],lip[j+1],deep[j+1],deep[j])
    s.pair((0,1,0),ramp(5,2),side(5,0),lip[3],lip[2])
    s.pair((-1,0,0),lip[2],lip[3],deep[3],deep[2])
    s.face(up(0,0,1),lip[3],flip(lip[3]),flip(deep[3]),deep[3])
    s.face((0,1,0),*deep,*[flip(p) for p in deep[:0:-1]])
    s.pair((0,1,0),lip[3],side(5,0),side(5,1))
    s.face((0,1,0),lip[3],flip(lip[3]),flip(side(5,1)),side(5,1))
    for j in range(1,5):
        s.face((0,1,0),side(5,j),flip(side(5,j)),flip(side(5,j+1)),side(5,j+1))
    # Lugs that hold the edges of the flange.
    a,b = sorted((level(-.023),level(-.047)))
    for sign in (-1,1):
        lo,hi = sorted((sign*.0505,sign*.061))
        s.box((lo,-.009,a),(hi,.009,b))


def solid():
    """Pressed solid block with a flat top above the rail. It widens at the post and grips the flange."""
    s = Skin()
    plan = [(.046,DEPTH),(.046,.034),(.065,.008),(.065,-.009),(.054,-.009),(.054,.0003)]
    top = [.030,.0265,.026,.026,.026,.026]
    high = [(x,u,z) for (x,u),z in zip(plan,top)]
    low = [(x,u,-.332) for x,u in plan]
    mirror = lambda p: (-p[0],*p[1:])
    for i,out in enumerate([(1,0,0),(1,1,0),(1,0,0),(0,-1,0),(-1,0,0)]):
        s.pair(out,high[i],high[i+1],low[i+1],low[i])
    s.face((0,1,0),high[0],mirror(high[0]),mirror(low[0]),low[0])
    s.face((0,-1,0),high[5],mirror(high[5]),mirror(low[5]),low[5])
    s.face((0,0,1),high[0],high[1],mirror(high[1]),mirror(high[0]))
    s.face((0,0,1),*high[1:],*[mirror(p) for p in high[:0:-1]])
    s.face((0,0,-1),*low,*[mirror(p) for p in low[::-1]])
    return s.verts,s.faces


def flange(low, high, rows, front, back):
    """Flange of the post, 100 mm wide, between the depths `front` and `back`. low, high and rows are heights; each row has two 19 mm holes."""
    s = Skin()
    cols = [-.050,-.045,-.012,.012,.045,.050]
    half,r = .0165,.0095
    ring = [(np.cos(a),np.sin(a)) for a in np.arange(8)*np.pi/4]
    square = [(1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1)]
    cuts = [low]
    for z in sorted(rows):
        cuts += [z-half,z+half]
    cuts.append(high)
    for u,out in ((front,1),(back,-1)):
        n = (0,out,0)
        for k,(a,b) in enumerate(zip(cuts,cuts[1:])):
            if k%2==0:
                lower = cols if k else [cols[0],cols[-1]]
                upper = cols if k<len(cuts)-2 else [cols[0],cols[-1]]
                mids = [] if not k else [-.0285,.0285]
                over = [] if k==len(cuts)-2 else [-.0285,.0285]
                s.face(n,*[(x,u,a) for x in sorted([*lower,*mids])],*[(x,u,b) for x in sorted([*upper,*over])[::-1]])
                continue
            z = (a+b)/2
            for c in (0,2,4):
                p,q = cols[c],cols[c+1]
                near = [(p,u,a),(q,u,a)]+([(q,u,z)] if c<4 else [])+[(q,u,b),(p,u,b)]+([(p,u,z)] if c else [])
                s.face(n,*near)
            for x in (-.0285,.0285):
                for i in range(8):
                    j = (i+1)%8
                    s.face(n,(x+half*square[i][0],u,z+half*square[i][1]),(x+half*square[j][0],u,z+half*square[j][1]),
                           (x+r*ring[j][0],u,z+r*ring[j][1]),(x+r*ring[i][0],u,z+r*ring[i][1]))
    for z in rows:
        for x in (-.0285,.0285):
            for i in range(8):
                j = (i+1)%8
                m = (ring[i][0]+ring[j][0],0,ring[i][1]+ring[j][1])
                s.face((-m[0],0,-m[2]),*[(x+r*ring[a][0],u,z+r*ring[a][1]) for a,u in ((i,front),(j,front),(j,back),(i,back))])
    edge = [(cols[-1],z) for z in cuts]
    s.pair((1,0,0),*[(x,front,z) for x,z in edge],*[(x,back,z) for x,z in edge[::-1]])
    for z,o in ((low,-1),(high,1)):
        s.face((0,0,o),(-.05,front,z),(.05,front,z),(.05,back,z),(-.05,back,z))
    return s.verts,s.faces
