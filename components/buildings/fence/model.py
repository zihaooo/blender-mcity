"""Perimeter fence with screens, banners and gates. The chain-link pattern is deferred."""
import json
from mcity.blender.parts import Instance, Vector, angle, ground, np, placements

UP = Vector((0,0,1))
FACE = 2.36   # top rail above the bottom edge
RUNS = json.loads((placements/'fences.json').read_text())


def fences():
    for name,run in RUNS.items():
        if name!='frame':
            fence(name,run)


def fence(name,run):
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

    gates = run.get('gates',[])
    cloth,bare = run.get('cloth',[]),run.get('bare',[])
    # Posts stand on their own ground, which may lie below the screen.
    for q,(x,y),z in zip(s,xy,top):
        if any(a+.2<q<b-.2 for a,b,*_ in gates):
            continue
        foot = min(z-FACE-.05,ground(x,y)-.12)
        p = o.local((x,y,z))
        o.rod('post','metal',p-UP*(z-foot),p+.03*UP,.03)
        o.rod('cap','zinc',p+.03*UP,p+.07*UP,.036,.02)
    breaks = sorted({*s.tolist(),*(v for g in [*gates,*cloth,*bare] for v in g[:2] if 0<v<s[-1])})
    for a,b in zip(breaks,breaks[1:]):
        if b-a<.02:
            continue
        mid = (a+b)/2
        if inside(mid,gates):
            continue
        p,q = at(a+1e-4),at(b-1e-4)
        o.rod('rail','metal',p+FACE*UP,q+FACE*UP,.021)
        o.rod('rail','metal',p+1.18*UP,q+1.18*UP,.021)
        if inside(mid,bare):
            continue
        # Loose cloth hangs on the road side and hides the posts.
        n = (q-p).cross(UP).normalized()*-side
        shift = (.055 if inside(mid,cloth) else .0)*n
        o.beam('screen','cloth' if inside(mid,cloth) else 'fence',p+shift+(FACE/2-.05)*UP,q+shift+(FACE/2-.05)*UP,.01,FACE+.08)   # the foot stands in the grass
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
    for a,b,kind,*tail in gates:
        leaf(o,at,a,b,kind,*tail)
    o.finish()


def leaf(o,at,a,b,kind,tail=0):
    """Welded pipe leaves with their braces, as photographed closed."""
    low,high = .1,FACE-.04
    if kind=='pair':
        # Two leaves with a cloth infill; their free stiles meet in the middle.
        for u,v in ((a,(a+b)/2-.05),((a+b)/2+.05,b)):
            for h in (low,high):
                o.rod('gate_frame','metal',at(u,h),at(v,h),.024)
            for q in (u,v):
                o.rod('gate_frame','metal',at(q,low),at(q,high),.03)
            o.beam('screen','cloth',at(u,(low+high)/2),at(v,(low+high)/2),.01,high-low)
        for q in (a-.09,b+.09):
            o.rod('gate_post','metal',at(q,-.25),at(q,FACE+.05),.044)
        o.box('latch','zinc',(at((a+b)/2,.95)),(.09,.09,.16))
        return
    for q in (a-.06,b+.06):
        o.rod('gate_post','metal',at(q,-.25),at(q,FACE+.12),.044)
        o.rod('gate_cap','zinc',at(q,FACE+.12),at(q,FACE+.17),.048,.02)
    if kind=='open':
        # The leaf stands open towards the road, about the post at a.
        w = b-a
        for h in (low,1.2,high):
            o.rod('gate_frame','metal',at(a,h),at(a+.25,h,w),.024)
        for u,v in ((a,0.),(a+.25,w)):
            o.rod('gate_frame','metal',at(u,low,v),at(u,high,v),.024)
        o.beam('gate_plate','white',at(a+.11,1.62,w*.44),at(a+.18,1.62,w*.7),.012,.22)
        return
    for h in (low,high):
        o.rod('gate_frame','metal',at(a,h),at(b,h),.024)
    bays = dict(foot=1,slide=5).get(kind,2)
    q = np.linspace(a,b,bays+1)
    for x in q:
        o.rod('gate_frame','metal',at(x,low),at(x,high),.024)
    o.beam('screen','fence',at(a,(low+high)/2),at(b,(low+high)/2),.01,high-low)
    if kind=='slide':
        o.rod('gate_rail','metal',at(a-1.4,1.62,.05),at(b,1.62,.05),.024)
        for u,v in zip(q,q[1:]):
            o.rod('gate_brace','metal',at(u,high,.03),at(v,low,.03),.02)
        if tail:
            # Counterbalance of the leaf, in front of the fence, with a roller post at each end.
            q = np.linspace(b,b+tail,4)
            for h in (low,high):
                o.rod('gate_frame','metal',at(b,h,.2),at(b+tail,h,.2),.03)
            for x in q:
                o.rod('gate_frame','metal',at(x,low,.2),at(x,high,.2),.024)
            for u,v in zip(q,q[1:]):
                o.rod('gate_brace','metal',at(v,high,.23),at(u,low,.23),.02)
            for x in (b+.12,b+tail-.24):
                o.rod('roller_post','metal',at(x,-.25,.08),at(x,FACE+.12,.08),.044)
                for h in (low-.02,high+.06):
                    p = at(x,h,.2)
                    o.rod('roller','iron',p-.07*UP,p+.07*UP,.075)
    elif kind=='foot':
        o.beam('gate_plate','white',at(a+.08,.8,.05),at(b-.08,.8,.05),.012,.55)
    else:
        o.rod('gate_frame','metal',at(a,1.2),at(b,1.2),.021)
        m = q[1]
        hinge,far = (a,m) if kind=='pair_a' else (b,m)
        for h in (low,high):
            o.rod('gate_brace','metal',at(hinge,h,.03),at(far,1.2,.03),.018)
