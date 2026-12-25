"""Perimeter fence: galvanised pipe frame, chain-link mesh, cloth, banners and gates. Dimensions in metres.

Pipe sizes are standard sizes, matched to edge-to-edge widths in close July views: line posts 2 7/8 in, corner, end and gate
posts 4 in, rails 1 5/8 in. The mesh is 9-gauge wire in 2 in diamonds. Seen from the road the order is post, rail, mesh, cloth."""
import json
from mcity.blender.parts import Instance, Vector, angle, ground, np, placements

UP = Vector((0,0,1))
FACE = 2.36       # top rail above the bottom edge
MID = 1.18        # middle rail
LINE,END = .0365,.0508
RAIL,STILE = .021,.024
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

    gates = run.get('gates',[])
    cloth,bare = run.get('cloth',[]),run.get('bare',[])
    closed = [(s[i],s[j]) for i,j,*_ in gates]
    bays = [*closed,*((s[i],s[i+1]) for i in run.get('open',[]))]       # no rails and no mesh here
    ends = {*run.get('ends',[]),*(k for g in gates for k in g[:2])}
    high = {k for g in gates for k in g[:2]}
    for i,(q,(x,y),z) in enumerate(zip(s,xy,top)):
        if any(a+.01<q<b-.01 for a,b in closed) or any(np.hypot(x-u,y-v)<.1 for u,v in standing):
            continue
        standing.append((x,y))
        # Posts stand on their own ground, which may lie below the screen.
        post(o,at(q),min(z-FACE-.05,ground(x,y)-.12)-(z-FACE),i in ends,.12 if i in high else .06)
    for i,j in run.get('braces',[]):
        # A thin truss rod from the foot of an end post to the middle rail at the next post.
        bay = Bay(at(s[i]),at(s[j]),side if j>i else -side)
        o.rod('brace','metal',bay(END,.07),bay(bay.w-LINE,MID-.07),.0055,n=8)
    seams = [v for g in run.get('gaps',[]) for v in (g-.03,g+.03)]
    breaks = sorted({*s.tolist(),*seams,*(v for g in [*cloth,*bare] for v in g if 0<v<s[-1])})
    for a,b in zip(breaks,breaks[1:]):
        mid = (a+b)/2
        if b-a<.02 or inside(mid,bays):
            continue
        bay = Bay(at(a+1e-4),at(b-1e-4),side)
        for h in (FACE,MID):
            o.rod('rail','metal',bay(0,h),bay(bay.w,h),RAIL)
        mesh(o,bay,-.05,FACE+.045,a)
        if inside(mid,bare):
            continue
        if any(abs(mid-g)<.03 for g in run.get('gaps',[])):
            # Two lengths of cloth part at the top only and meet at the middle rail.
            sheet(o,bay.part(-.01,bay.w+.01),-.09,MID,CLOTH-.009)
            wedge = [(-.01,MID),(bay.w+.01,MID),(-.01,FACE-.01)]
            v = [bay(u,h,CLOTH-.009+d) for d in (-.004,.004) for u,h in wedge]
            f = [(2,1,0),(3,4,5),*[(i,(i+1)%3,(i+1)%3+3,i+3) for i in range(3)]]
            o.add('screen','cloth',v,f if bay.t.cross(UP).dot(bay.n)>0 else [q[::-1] for q in f])
            continue
        # Loose cloth hangs on the road side and hides the posts.
        out = .062 if inside(mid,cloth) else CLOTH
        first = lap(a,out)
        panel = bay.part(-first,bay.w+lap(b,out))
        fallen = [g for g in run.get('sag',[]) if g[0]<b and a<g[1]]
        if fallen:
            u,v,deep = fallen[0]
            hang(o,panel,-.09,lambda q: FACE-.01-deep*np.sin(np.pi*np.clip((a-first+q-u)/(v-u),0,1))**2,out)
        else:
            sheet(o,panel,-.09,FACE-.01,out)
    for a,h,w,tall,*tone in run.get('banners',[]):
        cuts = [a,*[v for v in s if a+.05<v<a+w-.05],a+w]
        for u,v in zip(cuts,cuts[1:]):
            p,q = at(u,h,.05),at(v,h,.05)
            o.beam('banner','banner_blue' if tone else 'banner',p+tall/2*UP,q+tall/2*UP,.008,tall)
    for shape in run.get('torn',[]):
        front = [at(q,h,.07) for q,h in shape]
        back = [at(q,h,.06) for q,h in shape]
        n = len(shape)
        o.add('loose_banner','banner',front+back,[tuple(range(n)),tuple(range(2*n-1,n-1,-1)),
              *[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]])
    for i,j,kind,*more in gates:
        kinds[kind](o,at,s[i],s[j],side,inside((s[i]+s[j])/2,bare),*more)
    o.finish()
    for part in o.obj.children:
        if part.name.split('.')[0].endswith('_mesh'):
            part['hide_in_measurement_passes'] = True      # the scores measure the cloth behind the wire


def post(o,p,foot,end,rise):
    """Pipe with a cap. End posts carry the bands that hold the mesh."""
    r = END if end else LINE
    top = FACE+(rise if end else .01)
    o.rod('post','metal',p+UP*foot,p+UP*top,r,n=16)
    o.rod('cap','zinc',p+UP*(top-.03),p+UP*top,r+.005,n=16)
    o.rod('cap','zinc',p+UP*top,p+UP*(top+.028),r+.005,r*.45,16)
    if end:
        for h in np.linspace(.2,FACE-.2,7):
            o.rod('band','zinc',p+UP*(h-.011),p+UP*(h+.011),r+.004,n=16)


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
        if lean<0:
            shape = [f[::-1] for f in shape]
        o.add('mesh','zinc',verts.tolist(),[tuple(8*k+i for i in f) for k in range(len(v)) for f in shape])


def sheet(o,bay,low,high,out=CLOTH):
    """Cloth with plumb ends, also where the rails slope, so that the lengths meet without a wedge between them."""
    hang(o,bay,low,lambda u: high,out,1)


def hang(o,bay,low,high,out,steps=12):
    """Cloth that has come off the top rail: high(u) is its upper edge."""
    u = np.linspace(0,bay.w,steps+1)
    verts = [bay(q,h,out+d) for q in u for h,d in ((low,-.004),(high(q),-.004),(high(q),.004),(low,.004))]
    faces = [(3,2,1,0),tuple(4*steps+i for i in range(4))]
    faces += [(4*k+i,4*k+(i+1)%4,4*k+4+(i+1)%4,4*k+4+i) for k in range(steps) for i in range(4)]
    if bay.t.cross(UP).dot(bay.n)<0:
        faces = [f[::-1] for f in faces]
    o.add('screen','cloth',verts,faces)


def leaf(o,bay,low=.04,high=FACE-.04,mid=1.16,bare=False,braces=1,front=False,pivot=None):
    """Welded gate leaf, hinged at u = 0: two stiles, an upright in the middle and braces from the corners at the hinge.
    With `front` the cloth hangs on the road side between the stiles. pivot is the lower end of the gate post."""
    for h in (low,mid,high):
        o.rod('gate_frame','metal',bay(0,h),bay(bay.w,h),RAIL)
    for u in (0,bay.w):
        o.rod('gate_frame','metal',bay(u,low-.05),bay(u,high+.04),STILE)
        o.rod('gate_cap','zinc',bay(u,high+.04),bay(u,high+.06),STILE+.004,.012)
    if braces:
        o.rod('gate_frame','metal',bay(bay.w/2,low),bay(bay.w/2,high),RAIL)
        for h in (low,high):
            o.rod('gate_brace','metal',bay(0,h),bay(bay.w/2,mid),.018)
    for h in (low+.16,high-.16):
        o.rod('hinge','zinc',bay(0,h-.045),bay(0,h+.045),STILE+.008)
        o.beam('hinge','zinc',(bay(-.12,0) if pivot is None else pivot)+UP*h,bay(0,h),.03,.05)
    mesh(o,bay,low,high,out=-.03)
    if front:
        sheet(o,bay.part(.05,bay.w-.05),low+.06,high,.034)
    elif not bare:
        sheet(o,bay,low,high,-.041)


def pair(o,at,a,b,side,bare,meet=.5,tops=(FACE-.04,FACE-.04),front=False,gap=.15):
    """Two closed leaves with a fork latch between their free stiles. gap: distance between the axes of these."""
    m = a+(b-a)*meet
    for (u,v),top,face in zip(((a+.15,m-gap/2),(b-.15,m+gap/2)),tops,(side,-side)):
        leaf(o,Bay(at(u),at(v),face),high=top,bare=bare,front=front)
    latch = Bay(at(m-gap/2-.015),at(m+gap/2+.015),side)
    for h,tall in ((.98,.05),(1.12,.05)):
        o.beam('latch','zinc',latch(-.02,h,.03),latch(latch.w+.02,h,.03),.02,tall)
    o.beam('latch','zinc',latch(.03,.94,.035),latch(latch.w-.03,1.08,.035),.012,.05)
    o.rod('drop_rod','zinc',latch(latch.w+.02,-.06,.035),latch(latch.w+.02,1.22,.035),.009,n=8)


def swung(o,at,a,b,side,end):
    """A leaf that stands open: the gate post at a and the plane of the leaf. end gives the place of the free end and,
    if it hangs lower than the hinge, how much."""
    p = at(a)
    hinge = p+(at(b)-p).normalized()*.1
    e = o.local((*end[:2],0))
    e.z = p.z-(end[2] if len(end)>2 else 0)
    return p,Bay(hinge,e,side)


def drive(o,at,a,b,side,bare,near,far):
    """Two leaves that stand open into the yard."""
    for q,r,end,face in ((a,b,near,side),(b,a,far,-side)):
        p,bay = swung(o,at,q,r,face,end)
        leaf(o,bay,.06,FACE+.02,1.18,bare,pivot=p)


def foot(o,at,a,b,side,bare,bar='iron'):
    """Pedestrian gate: a low leaf under two transoms, with a kick plate and a push bar."""
    frame = Bay(at(a),at(b),side)
    for h in (FACE-.02,2.23):
        o.rod('transom','metal',frame(0,h),frame(frame.w,h),RAIL)
    mesh(o,frame,2.23,FACE+.03)
    bay = Bay(at(a+.1),at(b-.1),side)
    leaf(o,bay,.02,2.10,1.22,bare,braces=0)
    o.beam('gate_plate','aluminium' if bare else 'white',bay(-.03,.92,.03),bay(bay.w+.03,.92,.03),.012,.6)
    o.beam('push_bar',bar,bay(bay.w*.18,1.0,.075),bay(bay.w*.94,1.0,.075),.05,.055)
    o.beam('push_bar',bar,bay(bay.w*.9,1.0,.06),bay(bay.w*1.04,1.0,.06),.07,.13)


def ajar(o,at,a,b,side,bare,end):
    """The leaf of a narrow gate, standing open about the post at a, with a sign on its mesh."""
    p,bay = swung(o,at,a,b,side,end)
    leaf(o,bay,.06,FACE,1.27,bare,braces=0,pivot=p)
    o.beam('gate_plate','white',bay(bay.w/2-.13,1.64,-.045),bay(bay.w/2+.13,1.64,-.045),.008,.22)


def slide(o,at,a,b,side,bare,tail,near,far):
    """Cantilever gate of five bays; three open bays of `tail` metres hang behind the opening as a counterweight.

    The leaf runs in front of the fence, `near` metres at the latch and `far` metres at its other end."""
    low,high = .04,FACE
    leaf_end = b+tail
    whole = Bay(at(a,0,near),at(leaf_end,0,far),side)
    w = whole.w*(b-a)/(leaf_end-a)
    q = [*np.linspace(.03,w,6),*np.linspace(w,whole.w,4)[1:]]
    for h in (low,high):
        o.rod('gate_frame','aluminium',whole(q[0],h),whole(q[-1],h),.03)
    for u in q:
        o.rod('gate_frame','metal',whole(u,low),whole(u,high),STILE)
    for i,(u,v) in enumerate(zip(q,q[1:])):
        o.rod('gate_brace','metal',whole(u,high if i<5 else low),whole(v,low if i<5 else high),.018)
    o.rod('gate_rail','metal',whole(q[1]-.15,1.745,.05),whole(w+2.48,1.745,.05),RAIL)
    mesh(o,whole.part(0,w),low,high,out=-.03)
    sheet(o,whole.part(0,w),low,high,-.041)
    for u in (w,whole.w-.33):
        # Rubber covers over the rollers, on the gate post beside them.
        o.rod('roller','iron',whole(u,low-.08),whole(u,low+.04),.1,n=16)
        o.rod('roller','iron',whole(u,high-.01),whole(u,high+.12),.115,n=16)
        o.rod('roller','iron',whole(u,high+.12),whole(u,high+.18),.115,.07,16)


kinds = dict(pair=pair,drive=drive,foot=foot,ajar=ajar,slide=slide)
