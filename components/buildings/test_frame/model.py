"""Buildings / test frame. Dimensions in metres.

Two lines of four square galvanized columns carry round timber beams, one per
bay. Steel ropes with strings of clips and insulator rods brace the column heads
against each other and against anchors in the ground. Loose cords hang from the
beams, and every column has a hand winch for its beam on the road side.
"""
from mcity.blender.parts import Instance, Vector, angle, cos, ground, np, pi, sin, site

BEAM = 6.24
TOP = BEAM+.61
EYE = BEAM+.42            # ropes end at the head plates
AXIS = BEAM-.09           # middle of the timbers
WINCH = BEAM-5.31
UP = Vector((0,0,1))


def column(o, x, foot, road, bays, row):
    """road is the side of the winch, which row describes; bays are the directions in which a beam leaves."""
    o.box('column','zinc',(x,0,(TOP+foot)/2),(.155,.155,TOP-foot))
    o.box('cap','metal',(x,0,TOP+.004),(.17,.17,.008))
    # Two crossing head plates with cut lower corners.
    side = [(-.26,TOP-.03),(-.26,TOP-.24),(-.1,TOP-.42),(.1,TOP-.42),(.26,TOP-.24),(.26,TOP-.03)]
    faces = [(5,4,3,2,1,0),(6,7,8,9,10,11),*[(i,(i+1)%6,(i+1)%6+6,i+6) for i in range(6)]]
    o.add('head_plate','zinc',[(x+t,v,z) for t in (-.007,.007) for v,z in side],faces)
    o.add('head_plate','zinc',[(x+v,t,z) for t in (.007,-.007) for v,z in side],faces)
    for s in bays:
        o.box('end_plate','zinc',(x+s*.086,0,AXIS+.01),(.016,.52,.51))
        for y in (-.118,.118):
            for z in (-.09,.09):
                o.box('cleat','metal',(x+s*.234,y,AXIS+z),(.28,.045,.07))
    winch(o,x,road,row)


def solid(o, label, mat, verts, faces):
    """Closed part whose faces look outwards whichever way its outline runs."""
    volume = sum(verts[f[0]].dot(verts[a].cross(verts[b])) for f in faces for a,b in zip(f[1:],f[2:]))
    o.add(label,mat,verts,faces if volume>0 else [f[::-1] for f in faces])


def winch(o, x, road, row):
    """Red hand winch with its rope drum, and what is fixed to the column above it.

    Seen from the road, a runs to the right from the middle of the column, b towards the road from
    its face, and c up from the reference height. The gear stands on the right.
    """
    lift = row['lift']
    def fixed(a,b,c):
        return Vector((x-road*a,road*(.0775+b),WINCH+c))
    def at(a,b,c):
        return fixed(a,b,c+lift)
    def prism(label,mat,a0,a1,shape):
        n = len(shape)
        solid(o,label,mat,[at(a,b,c) for a in (a0,a1) for b,c in shape],
              [tuple(range(n)),tuple(range(2*n-1,n-1,-1)),*[((i+1)%n,i,i+n,(i+1)%n+n) for i in range(n)]])
    def bar(label,mat,a0,a1,b0,b1,c0,c1):
        prism(label,mat,a0,a1,[(b0,c0),(b1,c0),(b1,c1),(b0,c1)])
    def turned(label,mat,a0,a1,b,c,r,r2=None,n=28):
        o.rod(label,mat,at(a0,b,c),at(a1,b,c),r,r2,n=n)
    # Frame: two side plates astride the column, tied at the back and along the lower front edge.
    low,high,front = -.145,.172,.181
    prism('winch_frame','hydrant_faded',-.124,-.118,[(-.012,low),(front-.012,low),(front,low+.012),(front,high-.02),(front-.02,high),(-.012,high)])
    prism('winch_frame','hydrant_faded',.119,.126,[(-.012,low),(front,low),(front,-.06),(.16,-.02),(.12,.1),(.1,high),(-.012,high)])
    bar('winch_frame','hydrant_faded',-.118,.119,0,.006,.128,high)
    bar('winch_frame','hydrant_faded',-.118,.119,0,.006,low,-.1)
    bar('winch_frame','hydrant_faded',-.118,.119,.006,front-.007,low,low+.006)
    bar('winch_frame','hydrant_faded',-.118,.119,front-.007,front,low,-.107)
    # Drum between a plain flange and the ring gear. The rope lies on it in turns.
    axle,pinion = (.132,.071),(.147,-.064)
    drum = .073
    turned('flange','hydrant_faded',-.101,-.089,*axle,.113)
    turned('drum','hydrant_faded',-.089,.055,*axle,.05,n=20)
    turned('ring_gear','hydrant_faded',.055,.119,*axle,.123,n=32)
    turned('ring_teeth','iron',.053,.055,*axle,.112,n=32)
    turned('ring_web','hydrant_faded',.05,.053,*axle,.104,n=32)
    full = row.get('wound',1)
    for a0,a1 in ((-.088,.049),) if full==1 else ((.049-.137*full,.049),(-.084,-.06)):
        turns = round((a1-a0)/.0055)
        stations = [a0+(a1-a0)*i/turns for i in range(turns+1)]
        o.tube('drum_rope','bronze',[at(a,*axle) for a in stations],[drum-.004*(i%2) for i in range(turns+1)],20)
    # Shafts, brake disc with its pale faces, and the hub of the removed crank.
    turned('shaft','metal',-.136,-.124,*axle,.02,n=12)
    turned('washer','iron',-.127,-.124,*pinion,.022,n=16)
    turned('spindle','metal',-.134,.128,*pinion,.012,n=12)
    turned('boss','hydrant_faded',.126,.2,*axle,.032,n=16)
    turned('disc','cream',.128,.152,*pinion,.115,n=36)
    turned('disc_rim','hydrant_faded',.152,.186,*pinion,.128,n=36)
    turned('disc_teeth','iron',.186,.1875,*pinion,.113,n=36)
    turned('disc_face','cream',.1875,.189,*pinion,.108,n=36)
    bar('crank_arm','aluminium',.195,.212,axle[0]-.022,axle[0]+.03,-.085,axle[1])
    turned('hub','aluminium',.2,.235,*axle,.052,n=18)
    turned('hub','aluminium',.235,.27,*axle,.036,.03,n=18)
    turned('crank_end','rust',.27,.298,*axle,.016,n=12)
    o.rod('bolt','metal',at(.108,front,-.1),at(.108,front+.02,-.1),.01,n=10)
    # Hoist rope over a small pulley under the head plates. Four columns keep its other end, clipped to a loop.
    a,b = row['rope']
    gap = b-axle[0]
    leave = fixed(a,b,lift+axle[1]+(drum*drum-gap*gap)**.5-.01)
    top = BEAM+.12-WINCH
    if 'tail' in row:
        c,d = row['tail']
        middle,r = ((a+c)/2,(b+d)/2),Vector((a-c,b-d)).length/2
        arc = [(middle[0]+(a-c)/2*cos(t),middle[1]+(b-d)/2*cos(t),top+r*sin(t)) for t in np.linspace(0,pi,9)]
        *upper,last = row['clips']
        loop = [(0,0),(-.012,-.03),(-.022,-.07),(-.012,-.105),(.007,-.118),(.026,-.105),(.036,-.07),(.026,-.03),(.014,0)]
        path = [*arc,*[(c+u,d,last+w) for u,w in loop],(c+.014,d,upper[0]+.06)]
        for z in row['clips']:
            for u in (-.004,.018):
                o.rod('clip','slate',fixed(c+u,d-.016,z),fixed(c+u,d+.016,z),.013,n=8)
            o.rod('clip','slate',fixed(c-.024,d,z),fixed(c+.036,d,z),.008,n=8)
    else:
        r = min(.045,(b-.01)/2)
        middle = (a,b-r)
        arc = path = [(a,b-r+r*cos(t),top+r*sin(t)) for t in np.linspace(0,pi/2,5)]
    o.tube('hoist_rope','bronze',[leave,*[fixed(*map(float,p)) for p in path]],.006,8)
    across = Vector((arc[0][1]-middle[1],middle[0]-arc[0][0])).normalized()*.011
    o.rod('pulley','iron',fixed(middle[0]-across.x,middle[1]-across.y,top),fixed(middle[0]+across.x,middle[1]+across.y,top),r-.007,n=16)
    o.rod('pulley_hanger','metal',fixed(*middle,top),fixed(0,middle[1],top+.12),.009,n=8)
    # Two columns carry a timber on the road side, tied on with two black straps.
    if 'board' in row:
        c,high = row['board']
        o.box('board','driftwood',(fixed(c,.019,(high+.2)/2)),(.089,.038,high-.2))
        around = [(-.0775,-.155),(.0775,-.155),(.0775,0),(c+.0445,.038),(c-.0445,.038),(-.0775,0)]
        n = len(around)
        centre = Vector((0,-.06))
        for z in row['straps']:
            verts = [fixed(*(centre+(Vector(p)-centre)*k),z+h) for k in (1.004,1.045) for h in (-.012,.012) for p in around]
            faces = []
            for i in range(n):
                m = (i+1)%n
                faces += [(i,m,n+m,n+i),(2*n+m,2*n+i,3*n+i,3*n+m),(n+i,n+m,3*n+m,3*n+i),(m,i,2*n+i,2*n+m)]
            solid(o,'strap','iron',verts,faces)


def rope(o, p, q, sag=0., strings=(True,True)):
    """Steel rope from p to q. A string holds two groups of clips with an insulator rod between them."""
    p,q = Vector(p),Vector(q)
    n = 13 if sag else 2
    pts = [p.lerp(q,t)-UP*(4*sag*t*(1-t)) for t in np.linspace(0,1,n)]
    for a,b in zip(pts,pts[1:]):
        o.rod('rope','iron',a,b,.0085,n=6)
    reach = (q-p).length
    for end,wanted in zip((p,q),strings):
        if not wanted:
            continue
        def at(d):
            t = d/reach if end is p else 1-d/reach
            return p.lerp(q,t)-UP*(4*sag*t*(1-t))
        short = reach<5
        for a,b in ((.12,.6),) if short else ((.12,.66),(1.5,2.05)):
            for d in np.arange(a,b,.108):
                o.rod('clip','slate',at(d),at(d+.032),.034,.026,8)
        if not short:
            o.rod('insulator','bronze',at(.8),at(1.4),.017,n=8)


def guy(o, head, ground_point, eye):
    """Rope from a column head to an anchor. eye is the distance from the ground to the eye of the anchor rod.

    From there up: two groups of clips, a turnbuckle between two loops and a third group.
    Where the anchor lies deep, only the upper part is above the ground.
    """
    head,low = Vector(head),Vector(ground_point)
    line = (head-low).normalized()
    side = line.cross(UP).normalized()
    at = lambda d,s=0.: low+line*(eye+d)+side*s
    deep = -.3-eye               # nothing is built further down than 30 cm below the ground
    def bar(label,mat,a,b,r,s=0.,n=8):
        if b>deep+.05:
            o.rod(label,mat,at(max(a,deep),s),at(b,s),r,n=n)
    def ring(d,length,width):
        if d>deep:
            o.tube('eye','metal',[at(d+length*(1-cos(t))/2,width*sin(t)) for t in np.linspace(0,2*pi*.985,17)],.009,8)
    bar('anchor_rod','metal',-3.,-.4,.022,n=12)
    bar('anchor_rod','metal',-.42,.0,.013,n=10)
    ring(-.01,.1,.032)
    # The rope runs through the eye and back along itself.
    bar('rope','iron',.05,1.24,.0085)
    bar('rope','iron',.08,.6,.0085,.018)
    bar('rope','iron',.82,1.24,.0085,.018)
    ring(1.2,.17,.034)
    bar('turnbuckle','metal',1.35,1.52,.011)
    for s in (-.017,.017):
        bar('turnbuckle','metal',1.5,1.86,.009,s)
    for d in (1.49,1.84):
        bar('turnbuckle','metal',d,d+.03,.026,n=10)
    bar('turnbuckle','metal',1.86,2.02,.011)
    ring(2.0,.17,.034)
    bar('rope','iron',2.14,(head-low).length-eye,.0085)
    bar('rope','iron',2.14,2.72,.0085,.018)
    for d in (.2,.3,.42,.53,.86,.96,1.06,1.16,2.2,2.3,2.4,2.5,2.6):
        if d>deep:
            o.rod('clip','slate',at(d,.009),at(d+.03,.009),.032,.026,8)
    # The string at the head, with an insulator rod in the middle.
    top = (head-low).length-eye
    for a,b in ((.12,.66),(1.5,2.05)):
        for d in np.arange(a,b,.108):
            o.rod('clip','slate',at(top-float(d)),at(top-float(d)-.032),.034,.026,8)
    bar('insulator','bronze',top-1.4,top-.8,.017)


def slack(o, p, q, drop, sag):
    """Loose rope: a string of clips falls steeply from each head, and the rope between them hangs freely."""
    p,q = Vector(p),Vector(q)
    level = Vector((q.x-p.x,q.y-p.y,0)).normalized()*1.3
    a,b = p+level-UP*drop[0],q-level-UP*drop[1]
    pts = [p,*[a.lerp(b,t)-UP*(4*sag*t*(1-t)) for t in np.linspace(0,1,25)],q]
    o.tube('rope','iron',pts,.0085,6)
    for s,e in ((p,a),(q,b)):
        axis = (e-s).normalized()
        for d in np.arange(.14,1.25,.14):
            o.rod('clip','slate',s+axis*float(d),s+axis*float(d+.032),.034,.026,8)


def frames():
    lines,beams = site['frames'],site['frame_beams']
    slopes = [(high-low)/(Vector(b)-Vector(a)).length for (a,b),(low,high) in zip(lines,beams,strict=True)]
    for k,((a,b),(low,high)) in enumerate(zip(lines,beams,strict=True)):
        # The beam climbs with the road. Build it level at its low end, then
        # shear the assembly, so that the columns stay plumb.
        o = Instance('test_frame',(*a,low-BEAM),angle(a,b))
        length = (Vector(a)-Vector(b)).length
        slope = slopes[k]
        road = 1 if k else -1
        stations = (0,*site['frame_inner'][k],length)
        for i,x in enumerate(stations):
            grade = ground(*Vector(a).lerp(Vector(b),x/length))-o.start.z
            column(o,x,grade-.4-slope*x,road,(1,) if i==0 else (-1,) if i==3 else (-1,1),site['frame_winches'][k][i])
            ax,ay,along,back,eye = site['frame_guys'][k][i]
            end = o.local((ax,ay,ground(ax,ay)))
            guy(o,(x+along,-road*back,EYE),end-UP*slope*end.x,eye)
        for u,v in zip(stations,stations[1:]):
            o.rod('beam','wood',(u+.095,0,AXIS),(v-.095,0,AXIS),.131,n=20)
            rope(o,(u+.24,0,EYE),(v-.24,0,EYE),strings=(v-u>5,v-u>5))
        for run in site['frame_strands'][k]:
            # Loose cords, given as station and height against the beam.
            pts = [Vector((s,-road*.02*(-1)**i,BEAM+z)) for i,(s,z) in enumerate(run)]
            pts[0].z = AXIS-.1
            for p,q in zip(pts,pts[1:]):
                o.rod('cord','bronze',p,q,.0055,n=6)
        if k==0:
            # Ropes across the road: straight ones at the ends, a crossing pair in each bay and two slack ones.
            (c,d),(l2,h2) = lines[1],beams[1]
            span = (Vector(c)-Vector(d)).length
            opposite = (0,*site['frame_inner'][1],span)
            def far(i,z):
                p = Vector(c).lerp(Vector(d),opposite[i]/span)
                p = o.local((*p,l2+(h2-l2)*opposite[i]/span+z-BEAM))
                p.y += .24
                return p-UP*slope*p.x
            for i,j in ((0,0),(3,3),(0,1),(1,0),(1,2),(2,1),(2,3),(3,2)):
                rope(o,(stations[i],-.24,EYE),far(j,EYE),.05)
            for row in site['frame_slack']:
                i,(near,away) = row['at'],row['rise']
                slack(o,(stations[i],-.24,BEAM+near),far(i,BEAM+away),row['drop'],row['sag'])
        for verts,_ in o.parts.values():
            verts[:] = [(u,v,w+slope*u) for u,v,w in verts]
        o.finish()
