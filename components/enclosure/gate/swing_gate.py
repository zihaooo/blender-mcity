"""Buildings / swing gate: a tapered pipe leaf whose stile hangs beside a post in two strap hinges. Dimensions in metres."""
from mcity.blender.parts import Instance, Vector, angle, cos, ground, np, pi, sin, site

UP = Vector((0,0,1))
POST,STILE,RAIL,BRACE = .0508,.0242,.0252,.0212      # pipe sizes as in the photos: 4 in, 1 7/8 in, 2 in, 1 5/8 in
STRAP,TALL = .0035,.075       # pressed strap


def turned(o, label, mat, p, profile, n=24):
    """Closed round part on the vertical axis through p. profile: (radius, height) from the bottom to the top."""
    verts,faces = [],[]
    for r,z in profile:
        verts += [p+Vector((r*cos(2*pi*i/n),r*sin(2*pi*i/n),z)) for i in range(n)]
    last = len(verts)-n
    faces += [(j+i,j+(i+1)%n,j+n+(i+1)%n,j+n+i) for j in range(0,last,n) for i in range(n)]
    o.add(label,mat,verts,[tuple(range(n-1,-1,-1)),tuple(range(last,last+n)),*faces])


def strap(o, line, thick=STRAP):
    """Upright steel strap along a plan line of (x, y, bottom, top)."""
    line = np.array(line,float)
    d = np.diff(line[:,:2],axis=0)
    n = np.c_[-d[:,1],d[:,0]]/np.linalg.norm(d,axis=1)[:,None]
    a,b = np.r_[n[:1],n],np.r_[n,n[-1:]]
    m = (a+b)/(1+(a*b).sum(1))[:,None]*thick/2
    verts = []
    for (x,y,low,high),(u,v) in zip(line,m):
        verts += [(x+u,y+v,low),(x+u,y+v,high),(x-u,y-v,high),(x-u,y-v,low)]
    last = len(verts)-4
    faces = [(k+(i+1)%4,k+(i+1)%4+4,k+i+4,k+i) for k in range(0,last,4) for i in range(4)]
    o.add('hinge','zinc',[Vector(p) for p in verts],[(3,2,1,0),(last,last+1,last+2,last+3),*faces])


def hinge(o, post, stile, top, curled=False):
    """Two halves of a strap, bolted together at their ears beside the post. The front half runs on round the stile.
    Flat ears lie on each other and take two bolts; curled ears bend away from one long bolt."""
    post = Vector((*post[:2],0))
    e = Vector((*stile[:2],0))-post
    gap = e.length
    e = e/gap
    f = Vector((e.y,-e.x,0))
    ring,loop = POST+STRAP/2,STILE+STRAP/2
    low,mid = top-TALL,top-TALL/2
    def at(u,v,cut=0.):
        q = post+u*f+v*e
        return q.x,q.y,low+cut,top-cut
    def ear(side,back):
        if curled:
            row = [(.034,.022,.03),(.031,.014,.021),(.023,.009,.015),(.013,.0085,.012),(.004,.007,.006)]
        else:
            row = [(.036,.0024,.011),(.0335,.0024,.003),(.029,.0024,0),(.004,.0024,0)]
        return [at(side*(ring+u),back*v,cut) for u,v,cut in row]
    bend = np.arccos(loop/ring)
    turn = [at(ring*cos(a),ring*sin(a)) for a in np.linspace(.14,bend,5)]
    nose = [at(loop*cos(a),gap+loop*sin(a)) for a in np.linspace(0,pi,11)]
    other = [at(-ring*cos(a),ring*sin(a)) for a in np.linspace(bend,.14,5)]
    strap(o,ear(1,1)+turn+nose+other+ear(-1,1)[::-1])
    strap(o,ear(1,-1)+[at(ring*cos(a),ring*sin(a)) for a in np.linspace(-.14,.14-pi,13)]+ear(-1,-1)[::-1])
    def bolt(p,q,r):
        t = (q-p).normalized()
        o.rod('bolt','zinc',p-.009*t,q,.006,n=8)
        o.rod('bolt','zinc',q,q+.007*t,r,r*.6,10)
        o.rod('bolt','zinc',p-.006*t,p,r,n=6)
    for side in (-1,1):
        for dz in (0,) if curled else (-.021,.021):
            p,reach = post+side*(ring+.0165)*f+(mid+dz)*UP,.0115 if curled else .0045
            bolt(p-reach*e,p+reach*e,.0105)
    # Two bolts between post and stile pinch the strap.
    for dz in (-.019,.019):
        p = post+((ring*sin(bend)+gap)/2-.002)*e+(mid+dz)*UP
        bolt(p-(loop+STRAP/2)*f,p+(loop+STRAP/2)*f,.0085)


def latch(o, p, out, kind, drop=0.):
    """Latch at the free stile. p: axis of the stile at the top rail, out: direction away from the leaf.
    plates: two square plates beside the stile. fork: two long blades on a pivot, turned up against the stile or lying out,
    drop metres below the usual place."""
    p = p-drop*UP
    side = Vector((out.y,-out.x,0))
    at = lambda u,v,h: p+u*out+v*side+h*UP
    deep = -.243 if kind=='plates' else -.24
    turned(o,'collar','zinc',at(0,0,deep),[(STILE+.001,-.011),(STILE+.006,-.008),(STILE+.006,.008),(STILE+.001,.011)],16)
    if kind=='plates':
        for v in (-.034,.034):
            o.beam('latch','zinc',at(-.05,v,-.178),at(.032,v,-.178),.005,.087)
        o.rod('bolt','zinc',at(-.036,-.039,-.152),at(-.036,.039,-.152),.006,n=8)
        o.beam('latch','zinc',at(.0295,0,-.2215),at(.0295,0,-.1345),.063,.005)
        return
    pivot = at(.04,0,-.195)
    along = (.16*UP-.043*out).normalized() if kind=='fork_up' else out
    for v in (-.032,.032):
        o.beam('latch','zinc',pivot-.02*along+v*side,pivot+(.245 if kind=='fork_up' else .19)*along+v*side,.005,.05)
    last = pivot+(.2475 if kind=='fork_up' else .1925)*along
    o.beam('latch','zinc',last-.0345*side,last+.0345*side,.05,.005)
    o.rod('bolt','zinc',pivot-.043*side,pivot+.043*side,.0085,n=8)
    o.beam('latch','zinc',at(0,0,-.195),pivot,.055,.04)


def gates():
    # post, stile, free (the stile at the free end): x, y and the MAP Z of their tops. rails: MAP Z of the axis of the top rail
    # at the stile and at the free end, then of the low rail. straps: MAP Z of the upper edges of both strap hinges.
    # ears "curled": hinges with one bolt on each side. cap "flat": a flat cap on the stile. latch: what the free end carries.
    for spec in site['gates']:
        a,edge = spec['post'][:2],spec['post'][2]-.0195
        b,(head,top,low,rise) = spec['free'][:2],spec['rails']
        foot = ground(*a)
        o = Instance('swing_gate',(*a,foot),angle(a,b))
        o.smooth |= {'hinge_post','cap','hinge','stile','stile_cap','rail','picket','brace','bolt','collar'}
        length = (Vector(b)-Vector(a)).length
        z = lambda v: v-foot
        stile = o.local(Vector((*spec['stile'][:2],foot)))
        tip_z = z(spec['stile'][2])

        def at(t,upper):
            u,v = (head,top) if upper else (low,rise)
            return Vector((stile.x+(length-stile.x)*t,stile.y*(1-t),z(u+(v-u)*t)))

        o.post('hinge_post','metal',0,0,min(-.25,z(spec['straps'][1])-.3),z(edge)-.01,POST,n=24)
        # A pressed cap: a skirt and a shallow dome that stands out over it.
        turned(o,'cap','zinc',z(edge)*UP,[(POST+.002,-.026),(POST+.002,-.002),(POST+.0055,-.001),(POST+.0045,.004),(.043,.0115),(.026,.0167),(.01,.0192)])
        for v in spec['straps']:
            hinge(o,(0,0),stile,z(v),spec.get('ears')=='curled')
        dome = [(STILE+.001,-.034),(STILE+.001,-.019),(STILE+.0024,-.0178),(STILE+.0013,-.0115),(.0195,-.0048),(.011,-.001),(.004,0)]
        o.post('stile','metal',*stile.xy,z(spec['straps'][1])-TALL+.001,tip_z-.02,STILE,n=20)
        turned(o,'stile_cap','zinc',stile+tip_z*UP,[(STILE+.0012,-.024),(STILE+.0012,-.0025),(STILE-.0015,0)] if spec.get('cap')=='flat' else dome,20)
        end = at(1,0)
        o.post('stile','metal',end.x,end.y,end.z-.047,z(spec['free'][2])-.02,STILE,n=20)
        turned(o,'stile_cap','zinc',Vector((end.x,end.y,z(spec['free'][2]))),dome,20)
        latch(o,Vector((end.x,end.y,z(top))),(end-at(0,0)).to_2d().normalized().to_3d(),spec['latch'],spec.get('drop',0.))
        for s in (0,1):
            # The rails are welded to the side of the stile; the weld rounds their ends.
            p,q = at(0,s),at(1,s)
            d = (q-p).normalized()
            o.tube('rail','metal',[p-.002*d,p+.002*d,p+.01*d,q],[RAIL*.72,RAIL*.92,RAIL,RAIL],16)
        for t in (.33,.665):
            o.rod('picket','metal',at(t,0),at(t,1),STILE,n=16)
        # The brace stands on the low rail beside the stile.
        o.rod('brace','metal',at(0,0)+Vector((.036,0,.05)),at(.33,1),BRACE,n=16)
        o.finish()
