"""Perimeter fence: galvanised pipe frame, chain-link mesh, cloth, banners and gates. Dimensions in metres.

Pipe sizes are standard sizes, matched to edge-to-edge widths in close July views: line posts 2 7/8 in, corner, end and gate
posts 4 in, rails 1 5/8 in. The mesh is 9-gauge wire in 2 in diamonds. Seen from the road the order is post, rail, mesh, cloth."""
import json
from mcity.blender import prints
from mcity.blender.parts import Instance, Matrix, Vector, angle, ground, np, placements
from components.enclosure.gate.swing_gate import hinge, turned

UP = Vector((0,0,1))
FACE = 2.36       # top rail above the bottom edge
MID = 1.18        # middle rail
LINE,END = .0365,.0508
RAIL,STILE = .021,.024
BAR = .03         # from the skin of a gate post or stile to the flat bar that holds the end of the mesh
DIAMOND = .0718   # width of one diamond
WIRE = .0021
MESH,CLOTH = -.041,-.052     # behind the post axis, seen from the road
RUNS = json.loads((placements/'fences.json').read_text())


class Bay:
    """Upright rectangle over the lower edge from p to q: u along the edge, h up, out towards the road."""
    def __init__(self,p,q,side):
        self.p,self.w = p,(q-p).length
        self.t = (q-p)/self.w
        self.n = self.t.cross(UP).normalized()*-side

    def __call__(self,u,h,out=0.):
        return self.p+self.t*u+UP*h+self.n*out

    def part(self,a,b):
        """The piece from u = a to u = b."""
        piece = Bay(self(a,0),self(b,0),1)
        piece.n = self.n
        return piece


def fences():
    standing = []      # two runs that meet share their corner post
    for name,run in RUNS.items():
        if name!='frame':
            fence(name,run,standing)


def fence(name,run,standing):
    knots = np.array(run['posts'])
    xy,top = knots[:,:2],knots[:,2]
    s = np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
    o = Instance('fence',(*xy[0],top[0]-FACE),angle(xy[0],xy[1]))
    o.obj['run'] = name
    side = run['side']

    def at(q,h=0.,out=0.):
        """Point at station q, h above the bottom edge and out towards the road."""
        q = float(np.clip(q,0,s[-1]))
        k = min(int(np.searchsorted(s,q,side='right'))-1,len(s)-2)
        t = (xy[k+1]-xy[k])/(s[k+1]-s[k])
        z = np.interp(q,s,top)-FACE+h
        x,y = xy[k]+t*(q-s[k])+out*side*np.array([-t[1],t[0]])
        return o.local((x,y,z))

    def inside(q,spans):
        return any(a<=q<=b for a,b,*_ in spans)

    def lap(q,out):
        """How far cloth that hangs at `out` runs on past the post at station q, to meet the next length where the fence turns."""
        k = int(abs(s-q).argmin())
        if s[k]!=q or not 0<k<len(s)-1:
            return 0.
        t,v = ((xy[j+1]-xy[j])/(s[j+1]-s[j]) for j in (k-1,k))
        return max(0.,-out*side*(t[0]*v[1]-t[1]*v[0])/(1+t@v))

    o.smooth |= {'loose_cloth','banner','print','post','cap','rail','rail_end','transom','band','gate_frame','gate_brace','gate_cap','hinge','bolt','drop_rod','chain'}
    gates = run.get('gates',[])
    cloth,bare = run.get('cloth',[]),run.get('bare',[])
    closed = [(s[i],s[j]) for i,j,*_ in gates]
    bays = [*closed,*((s[i],s[i+1]) for i in run.get('open',[]))]       # no rails and no mesh here
    ends = {*run.get('ends',[]),*(k for g in gates for k in g[:2])}
    gated = {k for g in gates for k in g[:2]}

    def size(k):
        return END if k in ends and k not in run.get('slim',[]) else LINE

    for i,(q,(x,y),z) in enumerate(zip(s,xy,top)):
        if any(a+.01<q<b-.01 for a,b in closed) or any(np.hypot(x-u,y-v)<.1 for u,v in standing):
            continue
        standing.append((x,y))
        # Posts stand on their own ground, which may lie below the screen.
        cap = run.get('caps',{}).get(str(i),z+(.1 if i in gated else .088))
        post(o,at(q),min(z-FACE-.05,ground(x,y)-.25)-(z-FACE),i in ends,cap-z,size(i))
    fitted = {s[k]: k for k in ends}       # here the mesh ends at a flat bar beside the post
    trussed = {(i,j>i) for i,j in run.get('braces',[])}
    for i,j in run.get('braces',[]):
        # A thin truss rod from the foot of an end post to the middle rail at the next post, with a tightener at its lower end.
        bay = Bay(at(s[i]),at(s[j]),side if j>i else -side)
        a,b = bay(size(i)+.03,TRUSS),bay(bay.w-LINE,MID-.07)
        t = (b-a).normalized()
        o.beam('tightener','zinc',a-.004*t,a+.115*t,.006,.02)
        o.rod('brace','metal',a+.1*t,b,.0048,n=8)
    hem,crest = (np.array(run[k]).T if k in run else None for k in ('hem','crest'))
    breaks = sorted({*s.tolist(),*(v for g in [*cloth,*bare] for v in g if 0<v<s[-1])})
    for a,b in zip(breaks,breaks[1:]):
        mid = (a+b)/2
        if b-a<.02 or inside(mid,bays):
            continue
        bay = Bay(at(a+1e-4),at(b-1e-4),side)
        tips = [size(fitted[q]) if q in fitted else 0 for q in (a,b)]
        for h in (FACE,MID):
            o.rod('rail','metal',*(bay(q+way*(r+.06 if r else 0),h) for q,way,r in ((0,1,tips[0]),(bay.w,-1,tips[1]))),RAIL)
        for q,way,r,station in ((0,1,tips[0],a),(bay.w,-1,tips[1],b)):
            if r:
                k = fitted[station]
                # At a corner the bands of the two bays lie on each other in pairs.
                fittings(o,bay,q,way,r,run.get('bands',{}).get(str(k),BANDS),0 if k in gated else -.0125*way,(k,way>0) in trussed)
        u,v = (q+way*(r+BAR if r else 0) for q,way,r in ((0,1,tips[0]),(bay.w,-1,tips[1])))
        mesh(o,bay.part(u,v),-.05,FACE+.045,a+u)
        o.rod('tension_wire','zinc',bay(u,WIRE_LOW,MESH+.006),bay(v,WIRE_LOW,MESH+.006),.0023,n=6)
        # The cloth runs on behind the posts, but not across a gate.
        u,v = (q if station in fitted and fitted[station] in gated else edge for q,station,edge in ((u,a,0),(v,b,bay.w)))
        if inside(mid,bare):
            continue
        # Loose cloth hangs on the road side and hides the posts. Its lower and upper edge wave, and two lengths part at a gap.
        loose = inside(mid,cloth)
        out = .062 if loose else CLOTH
        cuts = [lambda h,q=u-lap(a,out): q,lambda h,q=v+lap(b,out): q]
        for g in run.get('gaps',[]):
            if min(g)<b and max(g)>a:
                near,far = (lambda h,q=g[i::2]: np.clip(q[1]+(q[0]-q[1])*h/FACE-a,0,b-a) for i in (0,1))
                cuts[1:1] = near,far
        low = lambda q: wave(hem,a+q,-.09) if loose else -.09
        high = lambda q: wave(crest,a+q,FACE-.01) if loose else FACE-.01
        for g in run.get('sag',[]):
            if g[0]<b and a<g[1]:
                high = lambda q,g=g: FACE-.01-g[2]*np.sin(np.pi*np.clip((a+q-g[0])/(g[1]-g[0]),0,1))**2
        for left,right in zip(cuts[::2],cuts[1::2]):
            if right(MID)-left(MID)>.01:
                hang(o,bay,low,high,out,max(1,round((right(0)-left(0))/.25)) if loose else 1,left,right)
    for rows in run.get('torn_cloth',[]):
        drape(o,at,**rows)
    for name,shape in run.get('banners',{}).items():
        banner(o,at,name,**shape)
    for name,pieces in run.get('torn_banners',{}).items():
        torn_banner(o,at,name,pieces)
    for i,j,kind,*more in gates:
        leaves = [(k,at(s[k]),size(k),run.get('leaves',{}).get(str(k))) for k in (i,j)]
        kinds[kind](o,at,s[i],s[j],side,inside((s[i]+s[j])/2,bare),leaves,*more)
    o.finish()
    for part in o.obj.children:
        if part.name.split('.')[0].endswith('_mesh'):
            part['hide_in_measurement_passes'] = True      # the scores measure the cloth behind the wire


def post(o,p,foot,end,rise,r=LINE):
    """Pipe with a pressed cap, whose top lies `rise` above the top rail."""
    top = p+UP*(FACE+rise)
    if not end:
        top = p+UP*(FACE+.038)
        o.rod('post','metal',p+UP*foot,top-UP*.028,r,n=16)
        o.rod('cap','zinc',top-UP*.058,top-UP*.028,r+.005,n=16)
        o.rod('cap','zinc',top-UP*.028,top,r+.005,r*.45,16)
        return
    o.rod('post','metal',p+UP*foot,top-UP*.021,r,n=20)
    flat = r/END
    turned(o,'cap','zinc',top,[(r+.002,-.045),(r+.002,-.0215),(r+.0055,-.0205),(r+.0045,-.0155),(.043*flat,-.008),(.026*flat,-.0028),(.01*flat,0)],20)


BANDS = (.2,.57,.92,1.27,1.58,1.9,2.23)      # tension bands above the lower edge, where the photos do not show those of a post
TRUSS,WIRE_LOW = .15,.09                     # band of the truss rod, wire along the lower edge of the mesh


def clip(o,bay,q,way,h,r,plane,reach,gap):
    """Pressed strap, 7/8 in high, round the post at u = q. Its two ears reach `reach` beyond the skin of the post in the vertical
    plane at `plane`, hold a part of thickness `gap` between them and are closed by one bolt."""
    thick,half = .0026,.011
    ring = r+.0004+thick/2
    level = float(np.clip(plane,-.8*ring,.8*ring))
    e = gap/2+thick/2
    a,b = np.arcsin((level+e)/ring),2*np.pi+np.arcsin((level-e)/ring)
    line = np.array([(r+reach,plane+e),*((ring*np.cos(v),ring*np.sin(v)) for v in np.linspace(a,b,20)),(r+reach,plane-e)])
    d = np.diff(line,axis=0)
    n = np.c_[-d[:,1],d[:,0]]/np.linalg.norm(d,axis=1)[:,None]
    x,y = np.r_[n[:1],n],np.r_[n,n[-1:]]
    m = (x+y)/(1+(x*y).sum(1))[:,None]*thick/2
    verts = [bay(q+way*float(u),h+z,float(v)) for p,k in zip(line,m) for (u,v),z in ((p+k,-half),(p+k,half),(p-k,half),(p-k,-half))]
    last = len(verts)-4
    faces = [(3,2,1,0),tuple(last+i for i in range(4)),*((k+i,k+(i+1)%4,k+4+(i+1)%4,k+4+i) for k in range(0,last,4) for i in range(4))]
    if bay.t.cross(UP).dot(bay.n)*way>0:
        faces = [f[::-1] for f in faces]
    o.add('band','zinc',verts,faces)
    u = q+way*(r+reach-.0085)
    o.rod('bolt','zinc',bay(u,h,plane+e),bay(u,h,plane+e+.0055),.0085,.005,8)
    o.rod('bolt','zinc',bay(u,h,plane-e-.012),bay(u,h,plane+e),.004,n=8)
    o.rod('bolt','zinc',bay(u,h,plane-e-.0075),bay(u,h,plane-e),.0078,n=6)


def rail_end(o,bay,q,way,h,r,shift=0.):
    """Cup on the end of a rail. Its tongue is bolted between the ears of a brace band."""
    at = lambda u: bay(q+way*(r+u),h)
    clip(o,bay,q,way,h+shift,r,0,.045,.005)
    o.beam('rail_end','zinc',at(.006),at(.05),.005,.02)
    o.rod('rail_end','zinc',at(.04),at(.048),.013,RAIL+.0025,12)
    o.rod('rail_end','zinc',at(.048),at(.095),RAIL+.0025,n=12)


def fittings(o,bay,q,way,r,heights,shift,trussed):
    """End of a fence bay at the post at u = q: cups on the rails, the flat bar in the mesh, the bands that hold it, and at the
    foot the bands of the truss rod and of the lower wire."""
    for h in (FACE,MID):
        rail_end(o,bay,q,way,h,r,shift)
    bar(o,bay,q+way*(r+BAR),-.03,FACE+.02,MESH)
    for h in heights:
        clip(o,bay,q,way,h+shift,r,MESH,.053,.0055)
    clip(o,bay,q,way,WIRE_LOW-.015+shift,r,MESH,.045,.005)
    if trussed:
        clip(o,bay,q,way,TRUSS+shift,r,0,.045,.006)


def bar(o,bay,u,low,high,out):
    o.box('tension_bar','zinc',bay(u,(low+high)/2,out),(.016,.005,high-low),Matrix((bay.t,bay.n,bay.t.cross(bay.n))).transposed())


def mesh(o,bay,low,high,start=0.,out=MESH):
    """Diamonds of two layers of straight wire that touch where they cross. start keeps the pattern in step from bay to bay."""
    for lean in (1,-1):
        first,last = (-high,bay.w-low) if lean>0 else (low,bay.w+high)
        v = np.arange(np.ceil((first+start)/DIAMOND),np.floor((last+start)/DIAMOND)+1)*DIAMOND-start
        a,b = (np.maximum(low,-v),np.minimum(high,bay.w-v)) if lean>0 else (np.maximum(low,v-bay.w),np.minimum(high,v))
        keep = b-a>.01
        v,a,b = v[keep],a[keep],b[keep]
        t,n = np.array(bay.t),np.array(bay.n)
        across = (t-lean*np.array(UP))/2**.5
        ring = np.array([n,across,-n,-across])*WIRE
        centre = np.array(bay.p)+n*(out+lean*WIRE*.7)
        rows = [centre+(v+lean*h)[:,None]*t+h[:,None]*np.array(UP) for h in (a,b)]
        verts = np.concatenate([r[:,None]+ring for r in rows],axis=1).reshape(-1,3)
        shape = [(3,2,1,0),(4,5,6,7),*((i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4))]
        if np.cross(n,across)@(lean*t+np.array(UP))<0:
            shape = [f[::-1] for f in shape]
        o.add('mesh','zinc',verts.tolist(),[tuple(8*k+i for i in f) for k in range(len(v)) for f in shape])


def wave(knots,q,level):
    """Height of a waving edge at station q: a smooth curve through the knots (station, height), `level` away from them."""
    if knots is None or not knots[0][0]<=q<=knots[0][-1]:
        return level
    x,y = knots
    k = int(np.clip(np.searchsorted(x,q),1,len(x)-1))
    slope = np.gradient(y,x)
    d = x[k]-x[k-1]
    t = (q-x[k-1])/d
    return (1+2*t)*(1-t)**2*y[k-1]+t*(1-t)**2*d*slope[k-1]+t*t*(3-2*t)*y[k]+t*t*(t-1)*d*slope[k]


def hang(o,bay,low,high,out,steps=12,left=None,right=None):
    """Cloth between two ends. low(u), high(u): its lower and upper edge. left(h), right(h): its ends, plumb if not given."""
    low,high = (e if callable(e) else (lambda u,h=e: h) for e in (low,high))
    left,right = left or (lambda h: 0.),right or (lambda h: bay.w)
    verts = []
    for k in range(steps+1):
        edge = []
        for rim,h in ((low,0.),(high,FACE)):
            u = left(h)+max(right(h)-left(h),.002)*k/steps     # a gap can end at a post: the edge keeps 2 mm
            edge.append((u,rim(u)))
        (a,h),(b,g) = edge
        verts += [bay(a,h,out-.004),bay(b,g,out-.004),bay(b,g,out+.004),bay(a,h,out+.004)]
    faces = [(3,2,1,0),tuple(4*steps+i for i in range(4))]
    faces += [(4*k+i,4*k+(i+1)%4,4*k+4+(i+1)%4,4*k+4+i) for k in range(steps) for i in range(4)]
    if bay.t.cross(UP).dot(bay.n)<0:
        faces = [f[::-1] for f in faces]
    o.add('screen','cloth',verts,faces)


def creased(p,folds):
    """How far the points p (station, height) of a cloth stand out towards the road in its creases: depth, half width and course of each."""
    out = np.zeros(p.shape[:-1])
    for depth,width,course in folds:
        course = np.array(course,float)
        near = np.full(out.shape,9.)
        for a,b in zip(course,course[1:]):
            t = np.clip(((p-a)@(b-a))/((b-a)@(b-a)),0,1)
            near = np.minimum(near,np.linalg.norm(p-a-t[...,None]*(b-a),axis=-1))
        out += depth*np.exp(-(near/width)**2)
    return out


def printed(o,name,front,back,faces,rim):
    """Cloth with its picture on the front, plain behind. front, back: the same points of both sides; faces look at the road."""
    n = len(front)
    a,b,c = (front[i] for i in faces[0][:3])
    if (b-a).cross(c-b).dot(front[0]-back[0])<0:
        faces,rim = [f[::-1] for f in faces],rim[::-1]
    o.picture('print','banner_print',front,faces,prints.onto('banner_print',name)([o.start+o.inv.transposed()@p for p in front]))
    m = len(rim)
    hem = [(n+(i+1)%m,n+i,rim[i],rim[(i+1)%m]) for i in range(m)]
    o.add('banner','banner',back+[front[i] for i in rim],[f[::-1] for f in faces]+hem)


OVER = .023         # where a banner runs over the middle rail; the mesh lies at -.041


def banner(o,at,name,corners,top,foot,sides,out,folds=()):
    """Banner tied to the mesh and stretched over the middle rail. corners: station and height, along the foot and back along the
    top. top, foot: how far the edge lies above the straight line between its corners, at even steps; sides: the same along the stations.
    out: how far foot and top stand in front of the line of the posts."""
    a,b,c,d = np.array(corners,float)
    n,m = (120,60) if folds else (24,12)
    u = np.linspace(0,1,n+1)[:,None]
    curve = lambda knots,q: np.array([wave((np.linspace(0,1,len(knots)+2),[0,*knots,0]),v,0) for v in q.ravel()]).reshape(q.shape)
    low,high = a+(b-a)*u,d+(c-d)*u
    low[:,1:] += curve(foot,u)
    high[:,1:] += curve(top,u)
    # Rows of points from the foot to the rail and on to the top, closest at the rail.
    k = m//4
    under,over = 1-np.linspace(1,0,k+1)**1.3,np.linspace(0,1,m-k+1)[1:]**1.3
    h = np.hstack([low[:,1:]+(MID-low[:,1:])*under,MID+(high[:,1:]-MID)*over])
    v = (h-low[:,1:])/(high[:,1:]-low[:,1:])
    q = low[:,:1]*(1-v)+high[:,:1]*v+(1-u)*curve(sides[0],v)+u*curve(sides[1],v)
    out = OVER+np.r_[(out[0]-OVER)*(1-under),(out[1]-OVER)*over][None]+creased(np.stack([q,h],-1),folds)
    front,back = ([at(*p) for p in np.stack([q,h,out+way*.001],-1).reshape(-1,3)] for way in (1,-1))
    w = h.shape[1]
    faces = [(i*w+j,(i+1)*w+j,(i+1)*w+j+1,i*w+j+1) for i in range(n) for j in range(w-1)]
    last = n*w
    printed(o,name,front,back,faces,[*range(0,last,w),*range(last,last+w-1),*range(last+w-1,w-1,-w),*range(w-1,0,-1)])


def torn_banner(o,at,name,pieces):
    """Banner that hangs by one side only. pieces: outlines of what still hangs and of the part folded over it, as station, height and out."""
    for piece in pieces:
        front,back = ([at(q,h,d+way*.001) for q,h,d in piece] for way in (1,-1))
        ring = tuple(range(len(piece)))
        printed(o,name,front,back,[ring],list(ring))


def drape(o,at,rows,folds=(),n=(96,40)):
    """Torn cloth. rows: station and height of the lower and the upper edge, and the distance of both from the posts, one row after
    the other along the piece. folds: depth, half width and the course (station, height) of creases that stand out towards the road."""
    rows = np.array(rows,float)
    x = np.r_[0,np.cumsum(np.maximum(np.linalg.norm(np.diff(rows[:,:4],axis=0),axis=1)/2**.5,.02))]
    edge = np.array([[wave((x,c),q,c[-1]) for c in rows.T] for q in np.linspace(0,x[-1],n[0]+1)])
    v = np.linspace(0,1,n[1]+1)[None,:,None]
    grid = edge[:,None,[0,1,4]]*(1-v)+edge[:,None,[2,3,5]]*v
    grid[...,2] += creased(grid[...,:2],folds)
    front = [at(q,h,d) for q,h,d in grid.reshape(-1,3)]
    back = [at(q,h,d-.008) for q,h,d in grid.reshape(-1,3)]
    w,m = n[1]+1,len(front)
    faces = [(i*w+j,(i+1)*w+j,(i+1)*w+j+1,i*w+j+1) for i in range(n[0]) for j in range(n[1])]
    rim = [*range(0,m,w),*range(m-w+1,m),*range(m-w-1,0,-w),*range(w-2,0,-1)]
    faces += [tuple(m+i for i in f[::-1]) for f in faces]+[(a,a+m,b+m,b) for a,b in zip(rim,[*rim[1:],rim[0]])]
    # The first row and the lower edge give the side that looks at the road.
    (a,b,c),d = (front[i] for i in (0,w,1)),at(rows[0][0],rows[0][1],1)-at(rows[0][0],rows[0][1],0)
    if (b-a).cross(c-a).dot(d)<0:
        faces = [f[::-1] for f in faces]
    o.add('loose_cloth','cloth',front+back,faces)


def leaf(o,support,side,bare=False,braces=True,front=False):
    """Gate leaf as measured: two stiles, three rails, with `braces` an upright in the middle and braces from the corners at the
    hinges. With `front` the cloth hangs on the road side between the stiles. support: number, foot and radius of the gate post
    and the row of the leaf. Returns the lower rail as a bay and the height of a MAP Z above it."""
    _,pole,radius,spec = support
    ends = [o.local((*spec[k],z)) for k,z in zip(('stile','free'),spec['low'])]
    bay = Bay(*ends,side)
    drop = o.local((*spec['stile'],0)).z
    top,mid = ([z-low for z,low in zip(spec[k],spec['low'])] for k in ('top','mid'))

    def on(u,h,out=0.):
        """h: heights at the hinge and at the free end."""
        return bay(u,h[0]+(h[1]-h[0])*u/bay.w,out)

    for h in ((0,0),mid,top):
        o.rod('gate_frame','metal',on(0,h),on(bay.w,h),RAIL,n=16)
    for p,tip in zip(ends,spec['tips']):
        tip = Vector((p.x,p.y,tip+drop))
        o.rod('gate_frame','metal',p-UP*.105,tip-UP*.02,STILE,n=16)
        turned(o,'gate_cap','zinc',tip,[(STILE+.001,-.034),(STILE+.001,-.019),(STILE+.0024,-.0178),(STILE+.0013,-.0115),(.0195,-.0048),(.011,-.001),(.004,0)],16)
        for h in (.28,.72,1.66):
            o.rod('band','zinc',p+UP*(h-.011),p+UP*(h+.011),STILE+.0035,n=12)
    if braces:
        half = bay.w/2
        o.rod('gate_frame','metal',on(half,(0,0)),on(half,top),RAIL,n=16)
        o.rod('gate_brace','metal',bay(STILE+.02,.056),on(half,[h-.03 for h in mid]),.018)
        o.rod('gate_brace','metal',on(STILE+.02,[h-.045 for h in top]),on(half,[h+.03 for h in mid]),.018)
    # The hinges: a strap round post and stile, or two clamps with a pin between them. The lower one sits just below the frame.
    stile = ends[0]
    if 'strap' in spec:
        for z in (spec['strap']+drop,stile.z-.035):
            hinge(o,pole,stile,z)
    else:
        for z in (spec['clamp']+drop,stile.z-.072):
            clamp(o,pole,stile,z,radius)
    high = min(top)
    inner = bay.part(BAR+STILE,bay.w-BAR-STILE)
    mesh(o,inner,0,high,out=-.03)
    for u in (0,inner.w):
        bar(o,inner,u,.0,high,-.028)
    if front or not bare:
        out = .034 if front else -.041
        low = .055 if front else 0
        cloth(o,inner,low,[h+(.025 if front else 0) for h in (top[0]+(top[1]-top[0])*(BAR+STILE)/bay.w,top[1]-(top[1]-top[0])*(BAR+STILE)/bay.w)],out)
    return bay,lambda z: z-spec['low'][0]


def cloth(o,bay,low,high,out):
    """Cloth of a leaf, whose upper edge need not run parallel to its lower one."""
    hang(o,bay,low,lambda u: high[0]+(high[1]-high[0])*u/bay.w,out,1)


def clamp(o,pole,stile,z,radius):
    """Hinge of two clamps: a pin on the clamp of the post carries the ear on the clamp of the stile."""
    p,q = Vector((pole.x,pole.y,z)),Vector((stile.x,stile.y,z))
    t = (q-p).normalized()
    n = t.cross(UP)
    o.rod('hinge','zinc',p-UP*.022,p+UP*.022,radius+.005,n=16)
    o.rod('hinge','zinc',q-UP*.032,q+UP*.032,STILE+.005,n=16)
    pin = p+t*(radius+.022)
    o.rod('hinge','zinc',pin-UP*.032,pin+UP*.026,.009,n=10)
    o.beam('hinge','zinc',pin-t*.02,pin+t*.006,.026,.03)
    o.beam('hinge','zinc',pin+UP*.004,q-t*(STILE-.004)+UP*.004,.022,.022)
    for c,r in ((p,radius),(q,STILE)):
        # The ears of the clamp on the road side, with their bolt.
        e = c+n*(r+.014)
        o.beam('hinge','zinc',e-n*.012-UP*.017,e-n*.012+UP*.017,.016,.024)
        o.rod('bolt','zinc',e-t*.02,e+t*.02,.0065,n=6)


def pair(o,at,a,b,side,bare,leaves,front=False):
    """Two closed leaves with a fork latch, a chain and a drop rod at their free stiles."""
    for support,face in zip(leaves,(side,-side)):
        leaf(o,support,face,bare,front=front)
    p,q = (o.local((*k[3]['free'],k[3]['low'][1])) for k in leaves)
    latch = Bay(p,q,side)
    q.z = p.z
    latch.t,latch.w = (q-p).normalized(),(q-p).length
    latch.n = latch.t.cross(UP).normalized()*-side
    if front:
        # A finger that ends in the air and a bar into the lock on the other stile.
        o.rod('latch','zinc',latch(.045,1.215),latch(latch.w,1.235),.011,n=10)
        o.beam('latch','zinc',latch(0,1.05),latch(latch.w,1.055),.03,.036)
        o.beam('latch','zinc',latch(-.038,1.055,.004),latch(.038,1.055,.004),.075,.075)
        o.rod('drop_rod','zinc',latch(latch.w+STILE+.012,-.14),latch(latch.w+STILE+.012,1.19),.009,n=8)
        return
    # The latch hangs on the first stile and lies on the second one with its lock.
    o.beam('latch','zinc',latch(-.03,.945,.036),latch(latch.w+.075,1.055,.036),.012,.058)
    o.beam('latch','zinc',latch(latch.w+.065,1.065,.042),latch(latch.w+.115,1.085,.042),.05,.062)
    for u,h in ((0,.945),(latch.w,1.02)):
        o.rod('latch','zinc',latch(u,h-.02),latch(u,h+.02),STILE+.005,n=12)
    links = [latch(u,h,.03) for u,h in ((-.05,1.19),(0,1.145),(latch.w*.5,1.13),(latch.w-.01,1.175),(latch.w+.04,1.225))]
    o.tube('chain','zinc',links,.0075,6)
    o.rod('drop_rod','iron',latch(latch.w-.06,-.13,-.045),latch(latch.w-.06,1.33,-.045),.011,n=8)
    for h in (.25,1.27):
        o.beam('drop_rod','iron',latch(latch.w-.06,h,-.045),latch(latch.w+.01,h,-.02),.02,.02)


def drive(o,at,a,b,side,bare,leaves):
    """Two leaves that stand open into the yard."""
    for support,face in zip(leaves,(side,-side)):
        leaf(o,support,face,bare)


def foot(o,at,a,b,side,bare,leaves,bar_colour='iron'):
    """Pedestrian gate: a low leaf under two transoms, with a kick plate and a push bar."""
    frame = Bay(at(a),at(b),side)
    u,v = leaves[0][2]+BAR,frame.w-leaves[1][2]-BAR
    for h in (FACE,FACE-.125):
        o.rod('transom','metal',frame(u+.03,h),frame(v-.03,h),RAIL)
        for q,way,r in ((0,1,leaves[0][2]),(frame.w,-1,leaves[1][2])):
            rail_end(o,frame,q,way,h,r)
    mesh(o,frame.part(u,v),FACE-.16,FACE+.045)
    hung = 0 if leaves[0][3] or not leaves[1][3] else 1
    support = leaves[hung]
    if support[3] is None:
        # Too far from the cameras to measure the leaf: it takes the usual place and heights.
        a,b = (o.start+o.inv.transposed()@frame(u,0) for u in (leaves[0][2]+.07,frame.w-leaves[1][2]-.06))
        rows = {k: [a.z+h,b.z+h] for k,h in (('tips',FACE-.18),('top',FACE-.235),('mid',1.25),('low',.05))}
        support = (*support[:3],dict(stile=a[:2],free=b[:2],clamp=a.z+1.9,**rows))
    bay,height = leaf(o,support,side if hung==0 else -side,bare,braces=False)
    spec = support[3]
    low,high = (height(z) for z in spec.get('plate',[spec['low'][0]+.6,spec['low'][0]+1.2]))
    o.beam('gate_plate','aluminium' if bare else 'white',bay(-.03,(low+high)/2,.03),bay(bay.w+.03,(low+high)/2,.03),.012,high-low)
    h = height(spec.get('bar',spec['low'][0]+.97))
    o.beam('push_bar',bar_colour,bay(bay.w*.18,h,.075),bay(bay.w*.94,h,.075),.05,.055)
    o.beam('push_bar',bar_colour,bay(bay.w*.9,h,.06),bay(bay.w*1.04,h,.06),.07,.13)


def ajar(o,at,a,b,side,bare,leaves):
    """The leaf of a narrow gate, standing open about the post at a, with a sign on its mesh."""
    bay,_ = leaf(o,leaves[0],side,bare,braces=False)
    o.beam('gate_plate','white',bay(bay.w/2-.13,1.535,-.045),bay(bay.w/2+.13,1.535,-.045),.008,.18)


def slide_leaf(o,whole,w,mat='metal',brace=.018):
    """Frame of a cantilever gate, five bays with mesh over the width w and three open bays behind them. mat: stiles and braces;
    brace: radius of the braces. Returns its lower and upper edge."""
    low,high = .04,2.24
    q = [*np.linspace(.03,w,6),*np.linspace(w,whole.w,4)[1:]]
    for h in (low,high):
        o.rod('gate_frame','aluminium',whole(q[0],h),whole(q[-1],h),.03)
    for u in q:
        o.rod('gate_frame',mat,whole(u,low),whole(u,high),STILE)
    for i,(u,v) in enumerate(zip(q,q[1:])):
        o.rod('gate_brace',mat,whole(u,high if i<5 else low),whole(v,low if i<5 else high),brace)
    mesh(o,whole.part(0,w),low,high,out=-.03)
    return low,high


def slide(o,at,a,b,side,bare,leaves,tail,near,far,latch_z,far_z):
    """Cantilever gate of five bays; three open bays of `tail` metres hang behind the opening as a counterweight.

    The leaf runs in front of the fence, `near` metres at the latch and `far` metres at its other end.
    It hangs nearly level: `latch_z` and `far_z` are the MAP heights of its upper rail at the two gate posts."""
    leaf_end = b+tail
    ends = at(a,0,near),at(leaf_end,0,far)
    for p,q in zip(ends,(a,leaf_end)):
        p.z = o.local((0,0,latch_z+(far_z-latch_z)*(q-a)/(b-a)-2.24)).z
    whole = Bay(*ends,side)
    w = whole.w*(b-a)/(leaf_end-a)
    low,high = slide_leaf(o,whole,w)
    o.rod('gate_rail','metal',whole(.03+(w-.03)/5-.15,1.64,.05),whole(w+2.48,1.64,.05),RAIL)
    hang(o,whole.part(0,w),low,high,-.041,1)
    for u in (w,whole.w-.33):
        # Rubber covers over the rollers, on the gate post beside them.
        o.rod('roller','iron',whole(u,low-.08),whole(u,low+.04),.1,n=16)
        o.rod('roller','iron',whole(u,high-.01),whole(u,high+.12),.115,n=16)
        o.rod('roller','iron',whole(u,high+.12),whole(u,high+.18),.115,.07,16)


kinds = dict(pair=pair,drive=drive,foot=foot,ajar=ajar,slide=slide)
