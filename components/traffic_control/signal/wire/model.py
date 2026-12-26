"""Traffic lights / wire: span wires, their signal cables and hangers. Dimensions in metres."""
from components.shared.turned import turned
from components.traffic_control.signal.head.model import twin
from components.traffic_control.signal.support.axis import offset as lean, radius as skin, timber
from mcity.blender.parts import Instance, Matrix, Vector, cos, direction, np, pi, sin


UP = Vector((0,0,1))
# Round hub between the arms of a pair or a group: height beside the arm axis and radius, from close views in both drives.
HUB = [(-.05,.024),(-.044,.041),(-.025,.056),(0,.06),(.022,.056),(.042,.041),(.055,.034)]


def curve(points, steps=8):
    """Smooth line through the given points."""
    p = [Vector(q) for q in points]
    p = [2*p[0]-p[1],*p,2*p[-1]-p[-2]]
    out = []
    for a,b,c,d in zip(p,p[1:],p[2:],p[3:]):
        for t in np.linspace(0,1,steps,endpoint=False):
            t = float(t)
            out.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return [*out,p[-2]]


def relax(points, rounds=12):
    """Take the kinks out of a hanging cable. The ends stay."""
    p = [Vector(q) for q in points]
    for _ in range(rounds):
        p = [p[0],*[(a+2*b+c)/4 for a,b,c in zip(p,p[1:],p[2:])],p[-1]]
    return p


def tube(o, label, mat, points, radius, n=8, path=None, closed=False):
    """One round cable along a line, without joints. Closed lines make a ring."""
    p = [Vector(q) for q in points]
    m = len(p)
    r = [radius]*m if isinstance(radius,(int,float)) else list(radius)
    side = None
    verts = []
    for i in range(m):
        a = p[i-1] if i or closed else p[0]
        b = p[(i+1)%m] if i < m-1 or closed else p[-1]
        d = (b-a).normalized()
        if side is None:
            side = d.cross(UP if abs(d.z) < .9 else Vector((1,0,0))).normalized()
        side = (side-d*side.dot(d)).normalized()
        other = d.cross(side)
        verts += [p[i]+r[i]*(cos(2*pi*j/n)*side+sin(2*pi*j/n)*other) for j in range(n)]
    faces = [(i*n+j,i*n+(j+1)%n,(i+1)%m*n+(j+1)%n,(i+1)%m*n+j) for i in range(m if closed else m-1) for j in range(n)]
    if not closed:
        faces += [tuple(reversed(range(n))),tuple(range((m-1)*n,m*n))]
    o.add(label,mat,verts,faces,path)


class Line:
    """The messenger: straight runs with a small sag between the measured points."""
    def __init__(self, points, sag, across):
        self.points,self.sag = points,sag
        self.along = (points[-1].xy-points[0].xy).normalized()
        self.at_node = [(q.xy-points[0].xy).dot(self.along) for q in points]
        self.u = Vector((*self.along,0))
        self.left = across

    def at(self, s):
        j = max(0,min(len(self.sag)-1,sum(s > x for x in self.at_node[1:])))
        a,b = self.at_node[j],self.at_node[j+1]
        t = (s-a)/(b-a)
        q = self.points[j].lerp(self.points[j+1],t)
        return q-UP*4*t*(1-t)*self.sag[j]


def coil(o, line, pole, s, inward, size, r, alone):
    """Spare cable tied in one big ring under the messenger. Returns where the cable leaves it, next to the pole."""
    reach,width,height,turn,drop,*more = size
    spare,deep,under = (*more,0,0,0)[:3]
    flat = line.u*inward*cos(turn)+line.left*sin(turn)
    centre = line.at(s+inward*reach)-UP*(height/2+drop)
    ring = lambda k,at: [at+flat*width/2*k*cos(a)+UP*height/2*k*sin(a) for a in np.linspace(0,2*pi,40,endpoint=False)]
    tube(o,'coil','wire',ring(1,centre),r,closed=True)
    across = flat.cross(UP)
    if r > .014:
        # A second turn lies against the first.
        tube(o,'coil','wire',ring(.965,centre+across*r*1.3),r*.7,closed=True)
    out = Vector((*(centre-pole).xy,0)).normalized()
    shaft = lambda z: Vector((*pole.xy,0))+out*.112+UP*z
    if spare:
        # Thin open loop under the big one: out, down and back to the pole.
        low = centre-UP*(height/2+spare*.35)
        tube(o,'coil','wire',curve([shaft(low.z+spare*.5),low+flat*width*.02+UP*spare*.12,low+flat*width*.3-UP*spare*.12,
                                    low+flat*width*.26-UP*spare*.42,low-flat*width*.05-UP*spare*.5,shaft(low.z-spare*.02)]),.0065)
    # The cable runs over the top of the ring and leaves it on the side of the pole.
    leave = [centre+flat*width/2*cos(a)+UP*height/2*sin(a)-across*r*1.6 for a in (pi*.55,pi*.75,pi*.93)]
    if not alone:
        return leave,r
    if under < 0:
        # The way down to the pole is listed with the devices.
        return None
    near = leave[-1]
    low = max(deep,height*.36)
    mid = near.lerp(shaft(near.z),.4)
    if under:
        # A narrow bight hangs under the ring and goes back up to the pole.
        bight = Vector((*centre.xy,centre.z-deep))
        side = bight.lerp(shaft(bight.z),.18)
        tube(o,'tail','wire',relax(curve([*leave[1:],near.lerp(bight,.5),bight+UP*.09,bight,side+UP*.05,
                                          bight.lerp(shaft(bight.z),.55)+UP*deep*.42,shaft(bight.z+deep*.82),shaft(bight.z+deep*1.05)]),3),r*.8)
        return None
    tube(o,'tail','wire',relax(curve([*leave,near.lerp(mid,.35)-UP*low*.6,mid-UP*low,shaft(near.z-low*.72),shaft(near.z-low*.35)] if deep else
                               [*leave,near-UP*height*.2+flat*.01,mid-UP*height*.42,shaft(centre.z-height*.47),shaft(centre.z-height*.8)]),6),r*.8)
    return None


def drip_loop(key, pole, ends, depth):
    """On a corner post the cable hangs in a U in front of the shaft between the coils of its two spans.
    depth: how far below the lower ring top, or that and the measured place of the lowest point."""
    o = Instance('span_loop',pole)
    (a,r),(b,q) = [([o.local(p) for p in line],r) for line,r in ends]
    depth,*spot = depth if isinstance(depth,list) else (depth,)
    z = min(a[0].z,b[0].z)-depth
    if depth < .6:
        # A shallow loop leaves the rings near their tops.
        a,b = a[:2],b[:2]
    axis = lean(key,pole.z+z)
    way = [Vector((*(p[0]-axis).xy,0)).normalized() for p in (a,b)]
    front = way[0]+way[1]
    front = front.normalized() if front.length > .3 else Vector((-way[0].y,way[0].x,0))
    # The lowest point stands in front of the shaft, or where it was measured.
    low = Vector((*spot,z)) if spot else Vector((*(axis+front*(.25 if depth < .6 else .19)).xy,z))
    flat = lambda p,t,h: Vector((*low.lerp(p,t).xy,h))
    path = [*a,flat(a[-1],.8,z+(a[-1].z-z)*.5),flat(a[-1],.42,z+(a[-1].z-z)*.1),low,
            flat(b[-1],.42,z+(b[-1].z-z)*.1),flat(b[-1],.8,z+(b[-1].z-z)*.5),*reversed(b)]
    path = relax(curve(path))
    n = len(path)-1
    tube(o,'drip_loop','wire',path,[r+(q-r)*i/n for i in range(n+1)])
    o.finish()


def traced(pole, rows):
    """Coils, loops and thin leads of one post as they hang, traced as lines in the photos: kind, radius and MAP points of each."""
    o = Instance('span_loop',pole)
    for kind,r,points in rows:
        ring = kind == 'ring'
        p = [o.local(q) for q in points]
        if kind in ('knob','nut'):
            # Round ends and dark nuts of the hardware on the post.
            o.rod(kind,{'knob':'zinc','nut':'iron'}[kind],p[0],p[1],r,n=16)
            continue
        # The curve closes through the first points of a ring again.
        run = curve([p[-1],*p,p[0],p[1]])[8:-9] if ring else relax(curve(p),4) if kind=='line' else curve(p)
        label,mat = {'ring':('coil','wire'),'line':('drip_loop','wire'),'lead':('lead','wire'),'strand':('strand','aluminium')}[kind]
        tube(o,label,mat,run,r,closed=ring)
    o.finish()


def wrapped(o, label, middle, way, r, rise=.04):
    """Strand laid once round a timber post. It is lowest on the side of the wire it holds, which lies in the level direction way."""
    side = UP.cross(way)
    tube(o,label,'wire',[middle+(r+.004)*(way*cos(a)+side*sin(a))+UP*rise*(1-cos(a))/2 for a in np.linspace(0,2*pi,28,endpoint=False)],.0055,closed=True)


def pole_band(o, middle, way, r, ears=True):
    """Steel band in two halves round a steel post. Their bolted ears stand on both sides, across the wire."""
    o.post('band','metal',*middle.xy,middle.z-.025,middle.z+.025,r+.006,n=28)
    side = UP.cross(way)
    turn = Matrix((way,side,UP)).transposed()
    for s in (-1,1) if ears else ():
        for t in (-1,1):
            o.box('band_ear','zinc',middle+side*s*(r+.024)+way*t*.012,(.009,.046,.05),turn)
        c = middle+side*s*(r+.03)
        o.rod('band_bolt','metal',c-way*.052,c+way*.045,.008,n=8)
        for a,b in ((-.03,-.017),(.017,.03)):
            o.rod('band_nut','metal',c+way*a,c+way*b,.015,n=6)


def clamp(o, q, u):
    """Bolted messenger clamp with two horns."""
    side = u.cross(UP)
    for s in (-1,1):
        o.beam('clevis','zinc',q-u*.05+side*s*.014,q+u*.05+side*s*.014,.012,.036)
        o.rod('horn','zinc',q+u*s*.028-UP*.02,q+u*s*.034+UP*.055,.0065,n=8)
    o.rod('hook','zinc',q-UP*.085,q-UP*.012,.013,n=10)


def entrance(o, a, b, u, inward, pipe='zinc'):
    """Gold wire entrance between the clamp and the head; its open elbow points at the service loop."""
    d = (b-a).normalized()
    low = a+d*min(.14,(b-a).length*.95)
    if (b-low).length > .05:
        # The low clusters hang on a galvanised pipe.
        o.rod('pipe',pipe,low-d*.01,b,.019,n=12)
        o.rod('coupling','gold',b-d*.045,b+d*.01,.034,n=14)
    else:
        low = b
    o.rod('entrance','gold',a,low,.021,.034,14)
    mouth = a.lerp(low,.62)
    end = mouth+u*inward*.085+UP*.032
    o.rod('elbow','gold',mouth,end,.027,.03,14)
    return end


def hanger(o, line, s, inward, tops, arch, loop, r):
    """Clamp, entrance, the arch of the signal cable over them, and the service loop beside them."""
    q = line.at(s)
    clamp(o,q,line.u)
    if len(tops) == 1:
        end = entrance(o,q-UP*.075,tops[0],line.u,inward)
    else:
        # One hub carries the heads: a gold arm to each top and a thin tie between the bottoms.
        hub = Vector((*q.xy,sum(t.z for t in tops)/len(tops)+.048))
        end = entrance(o,q-UP*.075,hub+UP*.05,line.u,inward)
        turned(o,'hub','gold',[(hub.z+z,r) for z,r in HUB],n=20,at=hub.xy)
        foot = hub-UP*1.17
        for t in tops:
            arm = Vector((*t.xy,hub.z))
            d = (arm-hub).normalized()*.025
            o.rod('spider','gold',hub+d,arm,.021,n=12)
            o.post('spider_elbow','gold',*arm.xy,t.z-.012,hub.z+.045,.036,n=14)
            o.rod('spider_tie','gold',foot+d*.1,Vector((*t.xy,foot.z)),.009,n=8)
            o.post('spider_bolt','gold',*t.xy,foot.z-.012,t.z-1.075,.016,n=10)
    along,drop,radius,turn,aside = loop
    flat = line.u*(1 if along > 0 else -1)*cos(turn)+line.left*sin(turn)
    centre = line.at(s+along)-UP*drop+line.left*aside
    tube(o,'loop','wire',[centre+radius*(flat*cos(a)+UP*sin(a)) for a in np.linspace(0,2*pi,28,endpoint=False)],.0095,closed=True)
    low = centre-flat*radius*.5-UP*radius*.866
    tube(o,'loop_tail','wire',curve([centre-UP*radius,low,low.lerp(end,.6)-UP*.012,end-line.u*inward*.02]),.0085)


def bundle(line, first, last, arches, widths):
    """Centre line and radius of the signal cable from one post to the other; None where the run is bare."""
    stops = set(np.linspace(first,last,max(2,int((last-first)/.4))).tolist())
    for s,(rise,lean,half,shift) in arches:
        stops |= set((s+shift+half*np.linspace(-1,1,21)).tolist())
    runs,run = [],[]
    for s in sorted(x for x in stops if first <= x <= last):
        q = line.at(s)
        over = False
        for c,(rise,lean,half,shift) in arches:
            t = (s-c-shift)/half
            if abs(t) <= 1:
                over = True
                q += rise*.5*(1+cos(pi*t))*(UP*cos(lean)+line.left*sin(lean))
        j = max(0,min(len(widths)-1,sum(s > x for x in line.at_node[1:])))
        r = widths[j]/2
        if over and not r:
            r = max(widths)/2*.8
        if r:
            run.append((q,max(r,.007)))
        elif run:
            runs.append(run)
            run = []
    return [x for x in [*runs,run] if len(x) > 1]


def spans(supports, poles, position, top, template, heights, used):
    group = {i:(k,ids) for k,ids in supports['groups'] for i in ids}
    leaves = {}
    for k,l,ids in supports['spans']:
        a,b = poles[k],poles[l]
        z,offset,sag,widths,coils = supports['cables'][k+'--'+l]
        for key,h in ((k,z[0]),(l,z[-1])):
            heights[key] = max(heights[key],h+.92)
        along = Vector((*(b-a).xy,0)).normalized()
        left = Vector((-along.y,along.x,0))
        hung = {}
        for i in ids:
            hung.setdefault(group.get(i,(i,[i]))[0],[]).append(i)
        # Pairs hang from the middle between their two tops, single heads and groups from their mean place.
        second = {i:twin(template,xyz,direction(bearing)) for i in ids if str(i) in supports['pairs']
                  for *xyz,bearing in [supports['pairs'][str(i)]]}
        middle = lambda key,g: (top[key]+second[key])/2 if key in second else sum((position[i] for i in g),Vector())/len(g)
        nodes = sorted(((middle(key,g),key,g) for key,g in hung.items()),
                       key=lambda n:(n[0]-a).dot(along))
        posts = [a+lean(k,z[0]),b+lean(l,z[-1])]
        moved = [(posts[0]-a).dot(along),(posts[1]-b).dot(along)]
        points = [Vector((*(p+left*d).xy,h)) for p,h,d in zip([a+along*moved[0],*[n[0] for n in nodes],b+along*moved[1]],z,offset)]
        o = Instance('span',points[0])
        shaft = [o.local(p) for p in posts]
        # Coils are measured from the listed position of the post.
        coils = [c and [c[0]-m*inward,*c[1:]] for c,m,inward in zip(coils,moved,(1,-1))]
        points = [o.local(p) for p in points]
        line = Line(points,sag,left)
        ends = line.at_node[0],line.at_node[-1]
        n = max(12,int(ends[1]/.4))
        stops = sorted({*np.linspace(*ends,n).tolist(),*line.at_node})
        tube(o,'messenger','metal',[line.at(s) for s in stops],.006)
        for i,(s,inward) in enumerate(zip(ends,(1,-1))):
            # The strand lies round a timber post; a steel post carries a band. Then the wound end of the messenger.
            key = (k,l)[i]
            middle = Vector((*shaft[i].xy,points[-i].z))
            r = skin(key,o.start.z+middle.z)
            if timber(key) or key=='west_lower':
                wrapped(o,'strand',middle,line.u*inward,r)
            else:
                pole_band(o,middle,line.u*inward,r,'knob' not in [row[0] for row in supports['traced'].get(key,())])
            o.rod('eye','zinc',line.at(s+inward*.1),line.at(s+inward*.2),.022,n=10)
            o.rod('terminal','zinc',line.at(s+inward*.19),line.at(s+inward*.47),.012,.009,8)
        arches = [(line.at_node[j+1],supports['hangers'][str(n[1])][0]) for j,n in enumerate(nodes)]
        if k == 'cluster_w':
            arches += [(row[1]-moved[0],row[4]) for row in supports['plates']]
        # The bundle ends above the coil; a traced cable goes on from the middle of its ring.
        first,last = [s+inward*(max(.16,c[0]-(0 if key in supports['traced'] else c[1]*.32)) if c else .2)
                      for s,inward,c,key in zip(ends,(1,-1),coils,(k,l))]
        for run in bundle(line,first,last,arches,widths):
            tube(o,'signal_cable','wire',[q for q,_ in run],[r for _,r in run])
        for i,(s,inward,c) in enumerate(zip(ends,(1,-1),coils)):
            key = (k,l)[i]
            if c and key not in supports['traced']:
                end = coil(o,line,shaft[i],s,inward,c,max(.0095,widths[-i]/2*.85),key not in supports['drip_loops'])
                if end:
                    leaves.setdefault(key,[]).append(([o.start+p for p in end[0]],end[1]))
        for j,(_,key,g) in enumerate(nodes):
            s = line.at_node[j+1]
            arch,loop = supports['hangers'][str(key)]
            tops = [o.local(top[i]) for i in g]
            if key in second:
                tops.append(o.local(second[key]))
            hanger(o,line,s,1 if loop[0] > 0 else -1,tops,arch,loop,max(widths)/2)
        for along,bearing in supports['messenger_cameras'].get(k+'--'+l,[]):
            camera_on_wire(o,line,along,direction(bearing))
        if k == 'cluster_w':
            plates(o,line,supports['plates'],moved[0])
        o.finish()
        used.extend(ids)
    for key,ends in leaves.items():
        drip_loop(key,poles[key],ends,supports['drip_loops'][key])
    for key,rows in supports['traced'].items():
        traced(poles[key],rows)


def camera_on_wire(o, line, s, yaw):
    """Camera clamped on top of the messenger, with its box below and the spare cable in two turns towards the post."""
    q = line.at(s)
    clamp(o,q,line.u)
    turn = Matrix((line.u,line.left,UP)).transposed()
    o.box('camera_box','white',q-UP*.16,(.11,.1,.25),turn,'roadside_unit/sensor/camera_detection')
    o.post('camera_neck','white',q.x,q.y,q.z-.03,q.z+.085,.02,n=12,path='roadside_unit/sensor/camera_detection')
    aim = Vector((cos(yaw),sin(yaw),-.35)).normalized()
    c = q+UP*.115
    o.rod('camera_body','white',c-aim*.1,c+aim*.12,.042,n=18,path='roadside_unit/sensor/camera_detection')
    o.rod('camera_lens','iron',c+aim*.12,c+aim*.13,.036,n=18,path='roadside_unit/sensor/camera_detection')
    o.box('camera_hood','white',c+aim*.02+UP*.045,(.24,.095,.012),aim.to_track_quat('X','Z').to_matrix(),'roadside_unit/sensor/camera_detection')
    for side,drop,r,width in ((.16,.07,.075,.009),(.19,.19,.12,.006)):
        c = q-line.u*side-UP*drop+line.left*(.012 if width > .007 else 0)
        tube(o,'loop','wire',[c+r*(line.u*cos(a)+UP*sin(a)) for a in np.linspace(0,2*pi,28,endpoint=False)],width,closed=True)


def plates(o, line, rows, start):
    """Opposing CROSSWALK STOP ON RED plates on the beacon span. Distances count from the listed position of the first post."""
    path = 'traffic_control/sign/regulatory'
    for side,along,z,turn,_ in rows:
        q = line.at(along-start)
        # Same clamp and wire entrance as the heads.
        clamp(o,q,line.u)
        yaw = np.arctan2(line.u.y,line.u.x)+turn*pi/180
        rot = Matrix.Rotation(yaw,3,'Z')
        p = Vector((*q.xy,z-o.start.z))
        at = lambda depth,h: p+rot@Vector((0,side*depth,-h))
        entrance(o,q-UP*.075,Vector((*q.xy,p.z-.185)),line.u,-1,'gold')
        o.box('back','gold',at(0,.572),(.65,.214,.763),rot,path)
        o.box('plate','white',at(.113,.572),(.594,.014,.711),rot,path)
        o.box('rule','iron',at(.122,.363),(.587,.003,.01),rot,path)
        for text,h,size in [('CROSSWALK',.293,.087),('STOP',.454,.172),('ON RED',.617,.122)]:
            word = o.text(text,at(.122,h),size,'iron',path)
            word.rotation_euler.z = yaw+(pi if side > 0 else 0)
        o.rod('roundel','vermilion',at(.122,.799),at(.126,.799),.081,n=24,path=path)
