"""Wrought-iron armchair with a round back and a seat of expanded metal. Dimensions in metres.

Read in July on the chair at the south end of facade_001, from eight sides at 5 to 9 m. Local +Y is the direction a seated person faces, heights count
from the walk. The mesh is real wire: two layers of flat strands, so that it can be looked through and throws the right shadow."""
from components.shared.curves import smooth
from components.street_furniture.ironwork import bar
from mcity.blender.parts import np, pi

PITCH = .016, .0115             # one opening of the mesh, across and up
BACK_STRAND, SEAT_STRAND = (.0024,.0012), (.0021,.0015)         # width and thickness of a strand
SEAT, RISE, RAIL = .4205, .047, .024            # upper edge of the seat in its middle, its rise to the front, height of the flat bar round it
FRONT, REAR = (.226,.216), (.212,-.211)         # corners of the seat
REAR_LEG = [(.194,-.232,.004),(.200,-.211,.15),(.209,-.189,.32),(.216,-.171,.42),(.234,-.149,.50),(.259,-.126,.59),
            (.281,-.103,.655),(.294,-.079,.685),(.303,-.049,.694)]
FRONT_LEG = [(.218,.230,.004),(.219,.224,.10),(.229,.226,.20),(.239,.229,.30),(.235,.223,.36),(.224,.213,.415)]
# Thin braces from the legs to the seat: one behind, two in front.
BRACES = [[(.206,-.198,.25),(.212,-.170,.33),(.216,-.113,.378),(.217,-.060,.393)],[(.237,.225,.29),(.233,.199,.35),(.225,.162,.386),(.222,.136,.402)],
          [(.237,.225,.29),(.215,.222,.35),(.180,.221,.39),(.155,.221,.406)]]
# Front end of the arm, rolled down and back.
SCROLL = [(.314,-.064,.7005),(.317,-.030,.698),(.319,-.005,.683),(.318,.003,.664),(.311,-.003,.640),(.294,-.024,.619),(.272,-.053,.612)]
LOWER = (0,26,50,67,80,84,90), (0,.04,.20,.55,.93,1,1)          # lower edge of the back: angle from its middle, share of the height


def hoop(a):
    """Upper edge of the arms and the back, at angle a from its middle."""
    return .312*np.sin(a),-.097-.245*np.cos(a),.700+.068*np.cos(a)


def back(a, v):
    """Point of the round back. v: 0 at its foot, 1 at the rod along its upper edge."""
    s,c = np.sin(a),np.cos(a)
    return np.stack([(.205+.080*v)*s,-.056-.040*v-(.152+.074*v)*c,.436+v*(.250+.055*c)],-1)


def outline(n=7):
    """Edge of the seat: rounded corners, front and sides slightly bent outwards."""
    corners = [(np.array(p),r) for p,r in ((FRONT,.014),((-FRONT[0],FRONT[1]),.014),((-REAR[0],REAR[1]),.115),(REAR,.115))]
    line = []
    for k,(p,r) in enumerate(corners):
        before,(after,end) = corners[k-1][0],corners[(k+1)%4]
        u,w = ((q-p)/np.linalg.norm(q-p) for q in (before,after))
        line += [(1-t)**2*(p+r*u)+2*t*(1-t)*p+t*t*(p+r*w) for t in np.linspace(0,1,n)]
        swell = (.012,.005,.003,.005)[k]
        normal = np.array((w[1],-w[0]))
        first,last = p+r*w,after-end*w
        line += [first+(last-first)*t+normal*swell*4*t*(1-t) for t in (.25,.5,.75)]
    return np.array(line)


def strands(o, label, strand, point, inside, size, bend):
    """Mesh on the surface point(a, h), cut off where inside(a, h) ends. size: a from -size[0] to size[0],
    h from size[1] to size[2]. bend: longest piece along a."""
    wide,low,high = size
    (w,rise),(half,thick) = PITCH,np.array(strand)/2
    h = np.linspace(low,high,500)
    for lean in (1,-1):
        reach = wide/w+max(abs(low),abs(high))/rise
        for n in np.arange(-np.floor(reach),reach+1):
            a = w*(n+lean*h/rise)
            on = np.flatnonzero((abs(a) <= wide) & inside(a,h))
            if len(on) < 8:
                continue
            ends = h[on[0]],h[on[-1]]
            k = max(1,round((ends[1]-ends[0])*w/rise/bend))
            t = np.linspace(*ends,k+1)
            line = point(w*(n+lean*t/rise),t)
            along = np.gradient(line,axis=0) if k > 1 else np.repeat(line[1:]-line[:1],2,axis=0)
            along /= np.linalg.norm(along,axis=1)[:,None]
            e = 1e-3
            normal = np.cross(point(w*(n+lean*t/rise)+e,t)-line,point(w*(n+lean*t/rise),t+e)-line)
            normal /= np.linalg.norm(normal,axis=1)[:,None]
            across = np.cross(normal,along)
            middle = line+normal*lean*thick          # the two layers touch where they cross
            verts = np.stack([middle+i*half*across+j*thick*normal for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))],1).reshape(-1,3)
            m = len(verts)
            o.add(label,'iron',verts.tolist(),[(3,2,1,0),(m-4,m-3,m-2,m-1),
                                               *((j+i,j+(i+1)%4,j+4+(i+1)%4,j+4+i) for j in range(0,m-4,4) for i in range(4))])


def seat(o):
    edge = outline()
    ahead,behind = np.roll(edge,-1,0),np.roll(edge,1,0)
    normal = (ahead-behind)[:,::-1]*(1,-1)
    normal /= np.linalg.norm(normal,axis=1)[:,None]
    m = len(edge)
    rings = [np.c_[edge+normal*d,SEAT+RISE*edge[:,1]+z] for d,z in ((-.005,-RAIL),(.005,-RAIL),(.005,0),(-.005,0))]
    o.add('seat_rail','iron',np.concatenate(rings).tolist(),[(j*m+i,j*m+(i+1)%m,(j+1)%4*m+(i+1)%m,(j+1)%4*m+i) for j in range(4) for i in range(m)])
    def inside(x, y):
        hit = np.zeros(len(x),bool)
        for (a,b),(c,d) in zip(edge,ahead):
            with np.errstate(divide='ignore',invalid='ignore'):
                hit ^= ((b > y) != (d > y)) & (x < (c-a)*(y-b)/(d-b)+a)
        return hit
    strands(o,'seat_mesh',SEAT_STRAND,lambda x,y: np.stack([x,y,SEAT+RISE*y-.010],-1),inside,(.25,-.23,.24),1.)


def mesh_chair(o, spread=REAR_LEG[0][0]):
    """spread: distance of the rear feet from the middle."""
    o.smooth |= {'rear_leg','front_leg','back_rod','brace'}
    seat(o)
    radius,height = .255,.312           # the back unrolled: its mean radius, and its height in the middle
    lower = lambda a: np.interp(abs(np.degrees(a)),*LOWER)
    strands(o,'back_mesh',BACK_STRAND,lambda a,h: back(a/radius,h/height),lambda a,h: h/height >= lower(a/radius),(radius*np.radians(86),0,height),.06)
    turn = np.linspace(-pi/2,pi/2,25)
    o.tube('back_rod','iron',back(turn,np.ones(25)),.005,8)
    turn = np.radians(np.linspace(-84,84,25))
    o.tube('back_rod','iron',back(turn,np.array([lower(a) for a in turn])),.004,8)
    o.rod('back_stay','iron',back(0.,0.),(0,-.212,.405),.005,n=8)
    # Arms and top of the back are one flat bar.
    turn = np.linspace(0,1.45,12)
    half = [hoop(a) for a in turn]+[tuple(p) for p in smooth(SCROLL,3)]
    sides = [(np.sin(a),-np.cos(a),0) for a in turn]+[(1,0,0)]*(len(half)-12)
    bar(o,'arm','iron',[(-x,y,z) for x,y,z in half[:0:-1]]+half,[(x,-y,z) for x,y,z in sides[:0:-1]]+sides,.024,.007)
    for a in (-1.05,0,1.05):
        o.rod('spacer','iron',back(a,1.),hoop(a),.0045,n=6)
    for s in (-1,1):
        rear = [(x+(spread-REAR_LEG[0][0])*max(0,1-z/.42),y,z) for x,y,z in REAR_LEG]
        for label,line in (('rear_leg',rear),('front_leg',FRONT_LEG)):
            o.tube(label,'iron',[(s*p.x,p.y,p.z) for p in smooth(line,2)],.0095,8)
            x,y,_ = line[0]
            o.post('foot','iron',s*x,y,0,.008,.021,.016,12)
        for line in BRACES:
            o.tube('brace','iron',[(s*p.x,p.y,p.z) for p in smooth(line,2)],.004,6)
