"""Tied sandbags: a woven plastic sack with a sewn bottom seam, half filled, gathered in pleats to a tied neck with a crumpled loose end.

A few makes are modelled; bags of one make share their mesh. The frame of a make: the seam lies along Y through the origin, the knot is
on the side of +X or above. Dimensions in metres."""
from math import cos, pi, sin
import numpy as np
from mcity.blender.parts import Matrix, Vector

AROUND,NECK = 120,.022
# `body`: share of the length of the filled part, half width along the seam, half thickness across it. `length`: of the filled part; `shift`: how
# far its end stands aside; `shoulder`: how full the film leaves it; `knot`: centre of the tie; `tail`: reach of the loose end; `flare`: its half
# width and thickness; `fill`: where the film becomes loose; `reach`, `deep`: longer and deeper folds; `rest`: height of the feet it lies on.
MAKES = {
    # Standing on its bottom, neck up: sandbag_001 and the flagger sign. Outline of 001 fitted in fns g02644/2 and
    # g02647/2: 0.9 and 1.3 px off on average.
    'upright': {'up': True, 'body': [(0,.206,.06),(.5,.156,.124),(1,.117,.14)], 'length': .158, 'shift': (-.02,-.005), 'shoulder': .133, 'box': .15,
                'knot': (-.004,.006,.437), 'tail': (.013,.022,.13), 'flare': (.082,.058), 'fill': .38, 'reach': 1.75, 'seed': 1},
    # Standing, round and slumped: sandbag_002 (same views: 1.6 and 1.4 px).
    'slumped': {'up': True, 'body': [(0,.155,.068),(.5,.163,.138),(1,.155,.095)], 'length': .232, 'shift': (-.019,-.041), 'shoulder': .329, 'box': .22,
                'knot': (.005,-.005,.42), 'tail': (.082,.037,.133), 'flare': (.056,.073), 'fill': .3, 'reach': 1.25, 'seed': 4},
    # Standing against the slope of its own filling, neck far to one side: sign "work" (fns g02541/2, g02546/5) and (fns g01811, g05440/2).
    'leaning': {'up': True, 'body': [(0,.215,.085),(.5,.195,.13),(1,.13,.115)], 'length': .135, 'shift': (.02,0), 'shoulder': .16,
                'knot': (.15,.02,.365), 'tail': (.05,.035,.1), 'flare': (.07,.052), 'fill': .25, 'reach': 1.35, 'seed': 22},
    # Lying on its side, the tie off the ground: most bags on the feet of the signs.
    'lying': {'up': False, 'body': [(0,.145,.036),(.5,.165,.1),(1,.15,.103)], 'length': .3, 'shoulder': .17,
              'knot': (.455,.02,.09), 'tail': (.105,.03,.045), 'flare': (.062,.05), 'fill': .5, 'seed': 10},
    # Lying with the tie down on the pavement: the front bag at the stand without a sign (fns g01842, g01840, g01837/2: 2.9, 1.6, 1.7 px).
    'dropped': {'up': False, 'body': [(0,.139,.036),(.5,.163,.101),(1,.155,.11)], 'length': .322, 'shift': (.005,-.035), 'shoulder': .221, 'box': .27,
                'knot': (.483,.034,.026), 'tail': (.06,-.111,-.036), 'flare': (.065,.06), 'fill': .45, 'reach': 1.3, 'seed': 13},
    # The bag behind it: a box on the feet of the stand, the tie at its upper edge (same views: 2.0, 1.6, 1.7 px; its seam is hidden).
    'boxed': {'up': False, 'body': [(0,.134,.073),(.5,.149,.102),(1,.13,.121)], 'length': .31, 'shift': (.02,.006), 'shoulder': .094, 'box': .27,
              'knot': (.349,-.03,.169), 'tail': (.187,-.054,.037), 'flare': (.066,.04), 'fill': .42, 'reach': 1.35, 'deep': .55, 'rest': .033, 'seed': 16},
    # Lying on a heap, the neck bent up and the long loose end beyond it: sandbag_003 in the grass (fns g00541 to g00545, g05539/2).
    'propped': {'up': False, 'body': [(0,.14,.06),(.5,.16,.112),(1,.145,.122)], 'length': .25, 'shoulder': .13,
                'knot': (.3,.03,.215), 'tail': (.185,.03,.078), 'flare': (.1,.06), 'fill': .45, 'reach': 1.2, 'seed': 16},
    # Rolled onto its edge, narrow, the neck bent up: right "closed" sign (outlines in fns g00470, g00473, g00477, g05486/2 and g02550/1).
    'rolled': {'up': False, 'body': [(0,.12,.04),(.5,.13,.084),(1,.115,.095)], 'length': .33, 'shoulder': .13,
               'knot': (.43,.01,.13), 'tail': (.065,.02,.085), 'flare': (.058,.05), 'fill': .5, 'seed': 10},
    # Not tied: the filling at the seam, the empty half flat on the ground: sign "merge" (fns g02553 to g02555/2).
    'open': {'up': False, 'body': [(0,.2,.05),(.5,.175,.11),(1,.135,.095)], 'length': .27, 'shoulder': .16, 'neck': (.085,.022),
             'knot': (.57,.02,.03), 'tail': (.07,.01,.004), 'flare': (.095,.025), 'fill': .4, 'reach': 1.3, 'seed': 25, 'tied': False},
    # Smaller woven sack of the tables in the town: seam 0.34 long, pointed corners, short tail.
    'woven': {'up': False, 'body': [(0,.145,.03),(.5,.134,.076),(1,.122,.08)], 'length': .245, 'shoulder': .13,
              'knot': (.37,.02,.052), 'tail': (.075,.015,.03), 'flare': (.045,.036), 'fill': .5, 'seed': 19},
}


def smooth(x):
    x = np.clip(x,0,1)
    return x*x*(3-2*x)


def curve(rows, s):
    """Smooth curve through the stations, without overshoot (Fritsch and Carlson)."""
    x,*ys = np.array(rows,float).T
    out = []
    for y in ys:
        h,d = np.diff(x),np.diff(y)/np.diff(x)
        m = np.concatenate([[d[0]],np.where(d[1:]*d[:-1] > 0,2*d[1:]*d[:-1]/np.where(d[1:]+d[:-1] == 0,1,d[1:]+d[:-1]),0),[d[-1]]])
        i = np.clip(np.searchsorted(x,s,side='right')-1,0,len(h)-1)
        t = (s-x[i])/h[i]
        out.append(y[i]*(1+2*t)*(1-t)**2+h[i]*m[i]*t*(1-t)**2+y[i+1]*t*t*(3-2*t)-h[i]*m[i+1]*t*t*(1-t))
    return out


def layout(make, rng):
    """Columns of the mesh: they run along the folds. Per column the share of a circle, the fold it belongs to and how deep it lies in it."""
    n = make.get('folds',13)
    gaps = rng.uniform(.45,1.7,n)
    ridge = np.concatenate([[0],np.cumsum(gaps)])/gaps.sum()
    size = np.maximum(4,np.round(gaps/gaps.sum()*AROUND/2).astype(int)*2)
    while size.sum() != AROUND:
        size[np.argmax(size) if size.sum() > AROUND else np.argmin(size)] += -2 if size.sum() > AROUND else 2
    fold = np.repeat(np.arange(n),size)
    part = np.concatenate([np.arange(m)/m for m in size])
    return fold,part,ridge


def cells(rng, count, x, y, wide, high):
    """Crumpled film: shallow pits with sharp ridges between them. 0 in the middle of a pit, about 1 on a ridge; joins around the bag."""
    p = np.stack([rng.uniform(0,wide,count),rng.uniform(0,high,count)],1)
    dx = np.abs(x[...,None]-p[:,0])
    d = np.hypot(np.minimum(dx,wide-dx),y[...,None]-p[:,1])
    return d.min(-1)/(.6*(wide*high/count)**.5)


def surface(make):
    """Rings of points from the seam over the knot to the closed mouth of the loose end. The filling gives the volume: full sections with a
    flat underside. From the end of the filling the film runs to the knot in folds with sharp ridges and flat areas between them."""
    rng = np.random.default_rng(make['seed'])
    fold,part,ridge = layout(make,rng)
    n = len(ridge)-1
    up,knot,tail = make['up'],np.array(make['knot'],float),np.array(make['tail'],float)
    y = np.array([0.,1,0])
    first = np.array([0,0,1.]) if up else np.array([1.,0,0])
    size = np.linalg.norm(tail)
    neck = tail/size
    # Each fold: how far it reaches from the knot, how deep its valley is, and how much it slants. Every fourth one is long and slanting.
    long = np.arange(n)%4 == 1
    reach = np.minimum(np.where(long,rng.uniform(.5,.68,n),rng.uniform(.24,.46,n))*make.get('reach',1),.72)
    depth = np.where(long,rng.uniform(.6,.9,n),rng.uniform(.5,1,n))*make.get('deep',1)
    slant = np.where(long,rng.uniform(-.09,.09,n),rng.uniform(-.035,.035,n))
    count = np.bincount(fold)
    place = np.clip(np.round(rng.uniform(.3,.7,n)*count),1,count-1)/count      # the valley too is one line of the mesh
    turn = ridge[fold]*(1-part)+ridge[fold+1]*part
    line = lambda q: q[fold]*(1-part)+q[(fold+1)%n]*part
    left = (part < place[fold])[:,None]
    valley = np.where(part < place[fold],part/place[fold],(1-part)/(1-place[fold]))[:,None]
    heads = np.flatnonzero(part == 0)

    def frame(along):
        side = y-along*(y@along)
        side /= np.linalg.norm(side)
        return side,np.cross(along,side)

    def section(centre, side, over, w, h, power=1., point=1., shift=0.):
        a = 2*pi*(turn+shift)
        c,z = np.cos(a),np.sin(a)
        c,z = np.sign(c)*np.abs(c)**power,np.sign(z)*np.abs(z)**(power*point)
        return centre+(w*c)[:,None]*side+(h*z)[:,None]*over

    def facets(ring, centre, sink):
        """The same ring with straight facets between each ridge and the valley beside it."""
        a = ring[heads]
        b = np.roll(a,-1,0)
        bottom = a*(1-place[:,None])+b*place[:,None]
        bottom = centre+(bottom-centre)*(1-sink)[:,None]
        return bottom[fold]*valley+np.where(left,a[fold],b[fold])*(1-valley)

    def push(ring, centre, amount):
        out = ring-centre
        return ring+out/np.maximum(np.linalg.norm(out,axis=1),.004)[:,None]*amount[:,None]

    # Filled part: along a straight axis from the seam. A bag on its side rests on the lower half of its section.
    low = 0. if up else .8
    v = np.concatenate([[0,.02,.05],np.linspace(.1,1,18)])
    half,thick = curve([(q,w,h) for q,w,h in make['body']],v)
    side,over = frame(first)
    shift = make.get('shift',(0,0))
    skin,middle = [],[]
    for q,w,h in zip(v,half,thick):
        centre = first*make['length']*q+smooth(q)*(np.array([*shift,0.]) if up else np.array([0,*shift]))+np.array([0,0,low*h*(.4+.6*smooth(q/.2))])
        if not up:     # closed by the seam like a cushion
            h = .006+(h-.006)*(1-(1-min(1,q/.2))**2)**.5
        skin.append(section(centre,side,over,w,h,1-make.get('box',.2)*smooth(q/.25),1+.6*(1-smooth(q/.35)),line(slant)*smooth(q)))
        middle.append(centre)
    # Shoulder: every line of the film leaves the filling in its direction and ends at the tie in the direction of the neck.
    side,over = frame(neck)
    throat = make.get('neck',(NECK,NECK))
    tight = section(knot,side,over,*throat)
    for q in np.linspace(0,1,24)[1:]:
        h1,h2,h3,h4 = 2*q**3-3*q*q+1,q**3-2*q*q+q,3*q*q-2*q**3,q**3-q*q
        ends = first*make['shoulder']*h2+neck*make.get('end',.12)*h4
        skin.append(skin[len(v)-1]*h1+tight*h3+ends)
        middle.append(middle[len(v)-1]*h1+knot*h3+ends)
    skin,middle = np.array(skin),np.array(middle)
    s = np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(skin,axis=0),axis=2).mean(1))])
    span,s = s[-1],s/s[-1]
    girth = np.linalg.norm(np.roll(skin,-1,1)-skin,axis=2).sum(1).max()
    pits = cells(rng,make.get('pits',46),np.broadcast_to(turn*girth,skin.shape[:2]),np.broadcast_to(s[:,None]*span,skin.shape[:2]),girth,span)
    rings = []
    for u,ring,centre,pit in zip(s,skin,middle,pits):
        r = np.linalg.norm(ring-centre,axis=1).mean()
        weight = line(smooth((u-1+reach+.08)/.14))[:,None]
        sink = min(.068/max(r,.02),.58)*depth*smooth((u-1+reach)/reach)**.55
        ring = ring*(1-weight)+facets(ring,centre,sink)*weight
        # Film: taut over the filling, loose above it.
        amount = .005+.013*smooth((u-make['fill']+.1)/.25)
        rings.append(push(ring,centre,amount*smooth(u/.12)*smooth((.97-u)/.12)*(pit-.75)))
    # Loose end: a crumpled puff. Every ridge has a course of its own; the mouth is drawn together, its edge is uneven.
    wide,thin = make['flare']
    steps = np.array([0,.25,.5,.75,1.])
    course = rng.uniform(.65,1.2,(5,n))
    course[0] = 1
    wander = rng.uniform(-.07,.07,(5,n))
    wander[0] = 0
    length = rng.uniform(.74,1.12,n)
    sinks = rng.uniform(.1,.6,(5,n))
    bend = rng.uniform(-.3,.3,2)
    rows = [(.06,.03,0),(.12,.16,0),(.19,.4,0),(.27,.66,0),(.36,.87,0),(.45,.98,0),(.54,1,0),(.63,.97,0),(.72,.9,0),(.8,.79,0),(.88,.64,0),(.95,.47,0),(1,.3,0),(.96,.17,1),(.85,.07,1)]
    pits = cells(rng,make.get('creases',30),np.broadcast_to(turn*4*wide,(len(rows),AROUND)),np.broadcast_to(np.array([[q[0]*size] for q in rows]),(len(rows),AROUND)),4*wide,size)
    for (u,open_,back),pit in zip(rows,pits):
        now = lambda table: np.array([np.interp(u,steps,table[:,i]) for i in range(n)])
        w,h = (wide*open_,thin*open_) if back else (throat[0]+(wide-throat[0])*open_,throat[1]+(thin-throat[1])*open_)
        centre = knot+neck*u*size+(side*bend[0]*wide+over*bend[1]*wide)*u*u*2
        ring = section(centre,side,over,w,h,shift=line(now(wander)))
        ring = facets(centre+(ring-centre)*line(now(course))[:,None],centre,now(sinks)*(.6+.4*smooth(u/.2)))
        if not back:
            ring = push(ring,centre,.014*smooth(u/.3)*open_*(pit-.75))
        rings.append(ring+neck*(u*size*smooth((u-.4)/.6)*line(length-1))[:,None])
    pts = np.array(rings)
    # The lower side lies flat, on the ground or at the height `rest` on the feet of a sign.
    rest = make.get('rest',0)
    z = pts[...,2]
    body = np.arange(len(pts)) < len(s)
    flush = (z+np.sqrt(z*z+.006**2))/2-(0. if up else .001)
    pts[...,2] = np.where(body[:,None],flush+rest,np.maximum(z+rest,.2*(z+rest)+.004))
    if up:
        pts[0,:,2] = 0
        pts[1,:,2] = np.minimum(pts[1,:,2],.004)
    return pts,(knot+np.array([0,0,rest]),neck,side,over,NECK)


def sandbag(o, kind, place, angle, mat='orange', rails=()):
    """One bag as linked meshes of its own below the object `o`. place: local point of the seam; angle: local direction of +X of the make.
    rails: bars it lies on, as (start, end, half width) with the height of their upper edge. They press into the underside,
    so such a bag has a mesh of its own. Everything added to `o` before must be finished."""
    assert not o.parts
    make = MAKES[kind]
    pts,(knot,neck,side,over,r) = surface(make)
    if rails:
        pts = press(pts,place,angle,rails,make['up'])
    m,n,_ = pts.shape
    faces = [tuple(reversed(range(n))),tuple(range((m-1)*n,m*n))]
    faces += [(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for k in range(m-1) for i in range(n)]
    o.add('sandbag',mat,pts.reshape(-1,3).tolist(),faces)
    o.smooth |= {'sandbag','tie'}
    if make.get('tied',True):
        tie(o,mat,knot,neck,side,over,r)
    before = set(o.obj.children)
    rot = Matrix.Rotation(angle,3,'Z')
    o.finish(rot)
    for child in set(o.obj.children)-before:
        child.location += Vector(place)


def press(pts, place, angle, rails, up):
    """The bars press a shallow groove into the underside; the rest of the bag keeps its shape. Only where it is thinner than the bar is high
    does the film pass over the bar."""
    c,s = cos(angle),sin(angle)
    x = place[0]+c*pts[...,0]-s*pts[...,1]
    y = place[1]+s*pts[...,0]+c*pts[...,1]
    z = pts[...,2]
    low,high = z.min(1,keepdims=True),z.max(1,keepdims=True)
    part = smooth(z/.12) if up else (z-low)/np.maximum(high-low,.001)
    lift = np.zeros_like(x)
    for a,b,half in rails:
        d = np.array(b)-np.array(a)
        size = d[:2]@d[:2]
        t = ((x-a[0])*d[0]+(y-a[1])*d[1])/size
        off = np.abs((x-a[0])*d[1]-(y-a[1])*d[0])/size**.5-half
        top = a[2]+np.clip(t,0,1)*d[2]-place[2]+.002
        ends = smooth((t+.03)/.06)*smooth((1.03-t)/.06)
        groove = np.maximum(top-(0 if up else low),0)*(1-smooth(off/.012))*(1-smooth(part/.3))
        over = 0 if up else np.maximum(top+.01-high,0)*(1-smooth(off/.06))*part
        lift = np.maximum(lift,(groove+over)*ends)
    out = pts.copy()
    out[...,2] += lift
    return out


def tie(o, mat, knot, neck, side, over, r):
    # Cord: two turns around the neck and two short ends.
    cord,e,g = 'iron' if mat == 'orange' else 'trim',24,8
    for shift in (-.0035,.0035):
        hoop = [Vector(knot+neck*(shift+.0032*sin(2*pi*j/g))+(r+.0012+.0032*cos(2*pi*j/g))*(cos(2*pi*i/e)*side+sin(2*pi*i/e)*over))
                for j in range(g) for i in range(e)]
        o.add('tie',cord,hoop,[(j*e+i,j*e+(i+1)%e,(j+1)%g*e+(i+1)%e,(j+1)%g*e+i) for j in range(g) for i in range(e)])
    for turn,bend in ((.6,.03),(1.2,.05)):
        out = cos(turn)*side+sin(turn)*over
        path = [knot+out*(r+q)-neck*(q*.35)-np.array([0,0,1])*bend*(q/.07)**2 for q in (.001,.02,.045,.07)]
        o.tube('tie',cord,[(*p[:2],max(p[2],.003)) for p in path],.0021,6)
