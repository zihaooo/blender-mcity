"""Traffic lights / pole. Dimensions in metres."""
from components.roadside_unit.edge_device.strapped import box, strapped
from components.shared.surface import grade
from components.traffic_control.sign.guide.mast import mast_signs
from components.traffic_control.signal.support import cast_base
from components.traffic_control.signal.support.axis import offset, radius, supports as rows, taper, tilt, timber
from components.traffic_control.signal.support.framing import frame
from components.traffic_control.signal.wire.model import curve, tube, wrapped
from mcity.blender.parts import Instance, Matrix, Vector, base, cos, direction, np, pi, sin, site


WIRE = 'traffic_control/signal/wire'


def hardware(heads,supports,poles,position,top,heights,used):
    for k,ids in supports['arms']:
        row = supports['mast_arms'][k]
        yaw = direction(next(h['facing_deg'] for h in heads if h['id']==ids[0]))
        o = Instance('mast_arm',Vector((*poles[k].xy,row['root_z']))+offset(k,row['root_z']))
        kinds = {h['id']:h['kind'] for h in heads}
        mast_arm(o,row,yaw,[(o.local(position[i]),kinds[i]) for i in ids])
        o.finish()
        used.extend(ids)
    for a,ids in supports['mounted']:
        k = a if isinstance(a,str) else 'local_%02d'%ids[0]
        if k not in poles:
            poles[k] = base(a)
            heights[k] = max(top[i].z for i in ids)+.055
        o = Instance('bracket',poles[k]+offset(k,sum(position[i].z for i in ids)/len(ids)))
        ends = []
        for i in ids:
            row = next(h for h in heads if h['id']==i)
            yaw = direction(row['facing_deg'])
            # The arms meet the housing over its middle.
            q = o.local(position[i])+.037*Vector((cos(yaw),sin(yaw),0))
            reach = Vector((0,0,top[i].z-position[i].z-.006))
            ends.append((q+reach,q-reach))
            if i in (46,66):
                rot = Matrix.Rotation(yaw,3,'Z')
                o.box('relay','zinc',rot@Vector((-.1235,0,q.z+.064)),(.137,.208,.361),rot,'roadside_unit/edge_device')
                o.box('cover','aluminium',rot@Vector((-.198,0,q.z+.064)),(.014,.224,.37),rot,'roadside_unit/edge_device')
                o.post('conduit','metal',-.109*cos(yaw),-.109*sin(yaw),q.z-.317,q.z-.089,.016)
        axis = lambda z: o.inv@(poles[k]+offset(k,z+o.start.z)-o.start)*Vector((1,1,0))+Vector((0,0,z))
        cast = k in supports['pedestals']
        end = frame(o,axis,lambda z: radius(k,z+o.start.z),ends,'iron' if row['kind']=='pedestrian' else 'gold',cast,timber(k),
                    o.local((*riser,o.start.z)) if (riser:=supports['pedestals'].get(k,{}).get('riser')) else None)
        if cast:
            heights[k] = o.start.z+end
        o.finish()
        used.extend(ids)
    assert sorted(used)==list(range(73))
    for k,p in poles.items():
        o = Instance('signal_pole',p+offset(k,p.z))
        o.obj['support'] = k
        if k in rows['lean']:
            turn = tilt(k)
            o.obj.rotation_euler = turn.to_euler()
            o.inv = turn.transposed()
        ht = heights[k]-p.z
        if k in supports["tops"] and k not in supports['pedestals']:
            # MAP z of the top, less the cap of the steel poles.
            ht=supports["tops"][k]-p.z-(0 if timber(k) else .043)
        pole(o,k,ht,p)
        for post,anchor,high,guard,drop,*strut in site['guy_anchors']:
            if post==k:
                # Most insulators are of one size; a longer one is listed with its length.
                drop,size = drop if isinstance(drop,list) else (drop,.115)
                if guard:
                    guard = [guard[0],guard[1],o.local(guard[2]),*guard[3:]]
                guy(o,o.local(base(anchor,.05)),high-p.z,guard,drop-p.z,size,radius(k,high),*[o.local(q) for q in strut])
        # The street names hang about 8.5 m up; their brackets close round the post there.
        mast_signs(k,p+offset(k,8.5),ht)
        strapped(k,p,ht)
        o.finish()


def insulator(o, mid, d, length):
    """Porcelain strain insulator: the two halves of the wire pass through it in loops that cross."""
    r = .02+.136*length
    o.rod('insulator','trim',mid-d*length*.5,mid-d*length*.42,r*.86,r,16,WIRE)
    o.rod('insulator','trim',mid-d*length*.42,mid+d*length*.42,r,n=16,path=WIRE)
    o.rod('insulator','trim',mid+d*length*.42,mid+d*length*.5,r,r*.86,16,WIRE)
    level = d.cross(Vector((0,0,1))).normalized()
    # Short free end of the wire, next to the upper loop.
    o.rod('guy','wire',mid-d*(length*.5+.125),mid+level*(r+.025)+d*length*.15,.0055,n=8,path=WIRE)
    for s,out in ((-1,level),(1,level.cross(d))):
        # The groove of each loop is dark. The loop opens towards its own end of the guy.
        for t in (-1,1):
            o.beam('groove','slate',mid+out*t*(r-.004)-d*s*length*.1,mid+out*t*(r-.004)+d*s*length*.44,.014,.012,path=WIRE)
            o.rod('guy','wire',mid+out*t*(r+.002)-d*s*length*.12,mid+out*t*(r+.002)+d*s*length*.55,.006,n=8,path=WIRE)
            o.rod('guy','wire',mid+out*t*(r+.002)+d*s*length*.55,mid+d*s*(length*.5+.125),.006,n=8,path=WIRE)


GUARD = .0165       # radius of the plastic tube over the lower end of a guy


def guy(o, foot, high, guard, drop, size, r, strut=None):
    """Guy wire with its insulator at the MAP height drop above the foot. The guard covers the lower end, where there is one.
    high is where the line of the wire meets the axis of the post; r is the radius of the post there.
    A strut carries the wire down almost upright where space is short. guard: colour, start along the wire, place of the
    upper end; some are made of two pieces side by side, then the start of the upper and the end of the lower one follow."""
    head = Vector((0,0,high))
    line = [head,strut,foot] if strut else [head,foot]
    if guard:
        # Long wires sag a little: the measured top of the guard lies up to 5 cm off the straight line.
        line.insert(-1,guard[2])
    d = (line[1]-head).normalized()
    # The wire leaves the skin of the timber a little lower, from a strand round the post with a dark bolt.
    way = Vector((*d.xy,0)).normalized()
    leave = head+d*(r/d.dot(way))
    shaft_path,o.path = o.path,WIRE
    wrapped(o,'guy_strand',Vector((0,0,leave.z)),way,r)
    o.path = shaft_path
    o.rod('guy_bolt','iron',leave-way*.02,leave+way*.03,.02,n=12,path=WIRE)
    o.rod('guy_grip','wire',leave,leave+d*.32,.0095,n=8,path=WIRE)
    # Many of the posts lean, so that MAP heights do not run along their axis.
    plumb = o.inv @ Vector((0,0,1))
    mid = head+d*((drop-head.dot(plumb))/d.dot(plumb))
    gap = size*.5+.12
    for a,b in [(head,mid-d*gap),(mid+d*gap,line[1]),*zip(line[1:],line[2:])]:
        o.rod('guy','wire',a,b,.0065,n=8,path=WIRE)
    insulator(o,mid,d,size)
    last = line[-2]
    up = (last-foot).normalized()
    if guard:
        paint,low,_,*two = guard
        tall = (last-foot).length
        o.rod('guard',paint,foot+up*low,foot+up*(two[1] if two else tall),GUARD,n=14,path=WIRE)
        if two:
            side = up.cross(Vector((0,0,1))).normalized()*.017
            o.rod('guard',paint,foot+up*two[0]+side,last+side,GUARD+.002,n=14,path=WIRE)
    else:
        o.rod('guy_grip','zinc',foot+up*.28,foot+up*.5,.011,n=8,path=WIRE)
    if guard:
        # Socket of the anchor rod under the guard.
        o.rod('anchor_socket','metal',foot+up*(guard[1]-.125),foot+up*(guard[1]-.03),.011,.017,n=10,path=WIRE)
        o.rod('anchor_socket','metal',foot+up*(guard[1]-.03),foot+up*guard[1],.017,.012,n=10,path=WIRE)
    # The eye of a bare wire stands clear of the ground.
    eye = guard[1]-.1 if guard else .03
    o.rod('anchor','metal',foot-up*.2,foot+up*(eye+.11),.009 if guard else .013,n=8,path=WIRE)
    if not guard:
        o.rod('anchor_eye','metal',foot+up*eye,foot+up*(eye+.09),.022,n=10,path=WIRE)
    if strut:
        out = Vector((*strut.xy,0)).normalized()
        # The tube is level, also at a post that leans.
        root = Vector((*(out*.1).xy,0))
        root.z = (strut-root).dot(plumb)/plumb.z
        way = (strut-root).normalized()
        o.rod('strut','zinc',root,strut-way*.05,.03,n=16,path=WIRE)
        o.rod('strut_socket','zinc',root,root+way*.27,.036,n=16,path=WIRE)
        o.box('strut_plate','zinc',out*.121+Vector((0,0,root.z)),(.012,.09,.2),
              Matrix.Rotation(np.arctan2(out.y,out.x),3,'Z'),WIRE)
        # Cast head: it widens towards the wire and holds it in a hook below.
        o.rod('strut_head','iron',strut-way*.085,strut-way*.02,.031,.05,16,WIRE)
        o.rod('strut_head','iron',strut-way*.02,strut+way*.045,.05,.03,16,WIRE)
        o.beam('strut_hook','iron',strut-Vector((0,0,.03)),strut-Vector((0,0,.095)),.03,.045,path=WIRE)


def mast_arm(o, row, yaw, heads):
    """Tapered arm on a bolted box clamp, with its camera. The origin is where its axis meets the pole."""
    root, tip = .096, .046
    end = o.local(row['tip'])
    axis, reach = end.normalized(), end.length
    level = Vector((axis.x,axis.y,0)).normalized()
    side = Vector((-level.y,level.x,0))
    turn = Matrix((level,side,Vector((0,0,1)))).transposed()
    radius = lambda d: root+(tip-root)*d/reach
    o.rod('arm','zinc',axis*.19,end,radius(.19),tip,28)
    o.rod('arm_cap','metal',end-axis*.012,end+axis*.014,tip+.008,n=20)
    # Two plates squeeze the pole; the arm is welded to the front one, a little below its middle.
    lift = Vector((0,0,.029))
    ahead, behind = .198, -.169
    for d in (ahead,behind):
        o.box('clamp_plate','zinc',level*d+lift,(.028,.455,.457),turn)
    o.rod('weld','metal',axis*(ahead+.012),axis*(ahead+.03),root+.012,root+.002,28)
    middle, inside = (ahead+behind)/2, ahead-behind-.028
    for s in (-1,1):
        # Each side is as high as the plates at its ends and lower between them.
        o.box('clamp_side','metal',level*middle+side*s*.17+lift,(inside,.014,.395),turn)
        for e,long in ((-1,.14),(1,.09)):
            for v in (-1,1):
                o.box('clamp_side','metal',level*(middle+e*(inside-long)/2)+side*s*.17+lift+Vector((0,0,v*.2125)),(long,.014,.03),turn)
        # Three upright ribs, and four oval slots near the corners.
        for d in (-.04,0,.04):
            o.box('clamp_rib','metal',level*(middle+d)+side*s*.18+lift,(.012,.01,.35),turn)
        for d in (-.09,.09):
            for v in (-.145,.145):
                rim = [level*(middle+d+.045*cos(t))+side*s*.1775+lift+Vector((0,0,v+.022*sin(t))) for t in np.linspace(0,2*pi,16,endpoint=False)]
                o.add('clamp_slot','iron',rim,[tuple(range(16)) if s < 0 else tuple(reversed(range(16)))])
        for v in (-.192,.192):
            c = side*s*.193+lift+Vector((0,0,v))
            o.rod('clamp_bolt','slate',c+level*(behind-.075),c+level*(ahead+.075),.0135,n=8)
            for d in (behind-.025,ahead+.025):
                o.rod('clamp_nut','iron',c+level*(d-.011),c+level*(d+.011),.026,n=6)
    for d in row.get('bands',()):
        o.rod('arm_band','iron',axis*(d-.01),axis*(d+.01),radius(d)+.003,n=28)
    front = Vector((cos(yaw),sin(yaw),0))
    across = Vector((-front.y,front.x,0))
    for q,kind in heads:
        # An upright tube is clamped to the face of the arm. Short arms run from its ends to the housing.
        d = q.dot(across)/axis.dot(across)
        pt = axis*d
        o.rod('clamp','metal',pt-.045*axis,pt+.045*axis,radius(d)+.014,n=20)
        tube = Vector((pt.x,pt.y,0))+front*(radius(d)+.024)
        seat = Vector((q.x,q.y,0))+front*.05
        up = lambda z: Vector((0,0,z))
        o.box('saddle','metal',tube+up(pt.z)-front*.016,(.05,.075,.11),Matrix.Rotation(yaw,3,'Z'))
        if kind=='five':
            low, high = q.z-.553, q.z+.176
            o.post('tube','metal',*tube.xy,low-.02,max(high,pt.z+radius(d)+.05),.021)
            for z,end in ((low,.206),(high,.15)):
                for s in (-1,1):
                    o.rod('fork','metal',tube+up(z),seat+across*s*end+up(z),.019,n=14)
                    o.post('foot','metal',*(seat+across*s*end).xy,z-.024,z+.026,.028,n=14)
        else:
            low, high = q.z-.565, q.z+.565
            o.post('tube','metal',*tube.xy,low-.025,high+.025,.021)
            for z,s in ((low,1),(high,-1)):
                o.rod('fork','iron',tube+up(z),seat+up(z),.02,n=14)
                o.post('foot','iron',*seat.xy,z-.026,z+.026,.03,n=14)
    # Detection camera on a post, strapped to the arm. Its spare cable hangs in a loop.
    path = 'roadside_unit/sensor/camera_detection'
    body = o.local(row['camera'])
    d = body.dot(level)/axis.dot(level)
    seat = axis*d+Vector((0,0,radius(d)))
    o.box('camera_seat','white',seat+Vector((0,0,.008)),(.18,.1,.018),turn,path)
    for e in (-.055,.055):
        o.rod('camera_strap','aluminium',axis*(d+e-.007),axis*(d+e+.007),radius(d)+.004,n=24,path=path)
    o.post('camera_post','white',*seat.xy,seat.z+.01,body.z-.05,.024,n=14,path=path)
    aim = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(.12,3,'Y')
    o.box('camera_body','slate',body-Vector((0,0,.012)),(.28,.09,.095),aim,path)
    o.box('camera_hood','white',body+Vector((0,0,.05))+front*.02,(.36,.115,.022),aim,path)
    for s in (-1,1):
        o.box('camera_hood','white',body+aim@Vector((.02,s*.053,.012)),(.34,.009,.075),aim,path)
    o.rod('camera_lens','iron',body+aim@Vector((.135,0,-.012)),body+aim@Vector((.15,0,-.012)),.038,n=16,path=path)
    c = axis*(d+.06)-Vector((0,0,radius(d)+.12))
    loop = [c+level*.11*sin(a)+Vector((0,0,.15*cos(a))) for a in np.linspace(-pi*.88,pi*.88,23)+pi]
    back = body-front*.13-Vector((0,0,.03))
    drop = [back,back-Vector((0,0,.1))-front*.03,seat+level*.09-front*(radius(d)+.01)-Vector((0,0,radius(d)))]
    for run in (loop,[*drop,loop[0]]):
        for p,q in zip(run,run[1:]):
            o.rod('camera_cable','wire',p,q,.007,n=8,path=path)


def risers(o, p, key, h, pipes):
    """Conduits up a timber pole at p: foot, top, radius, bearing of the open end and cables, all measured.

    A pipe ends in a cast hood, or in a box when the bearing is missing. Cables start in the mouth of the hood.
    """
    r0,r1 = taper(key)
    place = lambda x,y,z: o.local((p.x+x,p.y+y,z))
    for foot,top,r,mouth,cables in pipes:
        ends = []
        for q in (o.local(base((p.x+foot[0],p.y+foot[1]),-.15)),place(*top)):
            # The pipe stands against the shaft or off it on clips, never inside it.
            far = max(Vector((q.x,q.y)).length,r0+(r1-r0)*max(q.z,0)/h+r+.001)
            ends.append(Vector((*(Vector((q.x,q.y)).normalized()*far),q.z)))
        a,b = ends
        run = (b-a).normalized()
        mat = 'trim' if r > .04 else 'aluminium'
        o.rod('conduit',mat,a,b,r,n=20)
        o.rod('coupling',mat,a.lerp(b,.4),a.lerp(b,.4)+run*.1,r+.006,n=20)
        for t in (.16,.5,.88):
            c = a.lerp(b,t)
            out = Vector((*c.xy,0)).normalized()
            o.rod('clamp','metal',c-run*.011,c+run*.011,r+.004,n=20)
            o.beam('clip','metal',out*(r0+(r1-r0)*c.z/h-.02)+Vector((0,0,c.z)),c-out*(r-.004),.035,.02)
        if mouth is None:
            continue
        way = o.inv @ Vector((cos(direction(mouth)),sin(direction(mouth)),0))
        up = Vector((0,0,1))
        w = max(1.2*r,.026)
        o.rod('hood','trim',b-way*w*1.3+up*w*.6,b+way*w*1.1+up*w*1.2,w*1.25,w*1.75,20)
        o.rod('hood','trim',b+way*w*1.1+up*w*1.2,b+way*w*4.1+up*w*.45,w*1.75,w*1.25,20)
        o.rod('hood_mouth','iron',b+way*w*4.08+up*w*.46,b+way*w*4.2+up*w*.43,w*1.08,w*1.04,20)
        lip = b+way*w*4+up*w*.4
        for i,(thick,points) in enumerate(cables):
            tube(o,'cable','wire',curve([lip-up*w*.35*i,*[place(*q) for q in points]]),thick)


def outward(o, bearing):
    """Level direction of a compass bearing in the frame of a post."""
    a = direction(bearing)
    return o.inv @ Vector((cos(a),sin(a),0))


def base_plate(o, slab, r, mast, turn):
    """Plate on levelling nuts, clear of the concrete: square with four bolts, or hexagonal with six under a mast arm.
    The corners of the hexagon point east and west before the turn, and the bolts stand next to them."""
    top = slab+.142
    thick = .046
    size,ring,bolt = (.345,.31,.019) if mast else (.2286,.215,.019)
    if mast:
        o.rod('flange','zinc',(0,0,top-thick),(0,0,top),size/cos(pi/6),n=6,phase=turn)
    else:
        o.box('flange','zinc',(0,0,top-thick/2),(size*2,size*2,thick),Matrix.Rotation(turn,3,'Z'))
    for j in range(6 if mast else 4):
        a = turn+(j*pi/3 if mast else pi/4+j*pi/2)
        x,y = ring*cos(a),ring*sin(a)
        o.post('stud','zinc',x,y,slab-.014,top+(.115 if mast else .074),bolt,n=12)
        for low,tall in ((top+.007,.044),(top-thick-.067,.06)):
            o.post('anchor_nut','metal',x,y,low,low+tall,.042,n=6)
        for low in (top,top-thick-.007):
            o.post('washer','zinc',x,y,low,low+.007,.044,n=20)
    o.post('weld','zinc',0,0,top,top+.012,r+.012,r,n=32)
    return top


def oval(half, tall, n=10):
    """Outline with straight sides and round ends, counter-clockwise."""
    ends = [(half*cos(a),tall-half+half*sin(a)) for a in np.linspace(0,pi,n)]
    return ends+[(-u,-v) for u,v in ends]


def hand_hole(o, low, skin, bearing, z, half, tall, proud, kind='cover'):
    """Oval frame welded into a post, with its cover on two screws, or open and dark, or with the cover hanging out at the bottom.
    z is a MAP height; proud is the distance of the front from the skin of the post."""
    out = outward(o,bearing)
    side = Vector((0,0,1)).cross(out)
    middle = Vector((0,0,z-low))
    face = skin(z-low)+proud
    point = lambda u,v,d: middle+side*u+Vector((0,0,v))+out*d
    def slab(label,mat,shape,back,front,tilt=0.):
        n = len(shape)
        lean = lambda v: tilt*(tall-v)
        o.add(label,mat,[point(u,v,d+lean(v)) for d in (back,front) for u,v in shape],
              [tuple(reversed(range(n))),tuple(range(n,2*n)),*[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]])
    outer = oval(half,tall)
    if kind=='open':
        inner = oval(half-.012,tall-.012)
        n = len(outer)
        ring = [point(u,v,d) for d in (face-.07-proud,face) for shape in (outer,inner) for u,v in shape]
        faces = []
        for i in range(n):
            j = (i+1)%n
            faces += [(i,j,2*n+j,2*n+i),(n+j,n+i,3*n+i,3*n+j),(2*n+i,2*n+j,3*n+j,3*n+i),(j,i,n+i,n+j)]
        o.add('hand_hole','zinc',ring,faces)
        slab('hand_hole_dark','iron',inner,face-.03-proud,min(face-.006,face-proud+.004))
        return
    if kind=='loose':
        slab('hand_hole_dark','iron',oval(half-.012,tall-.012),face-.03-proud,face-proud+.003)
        slab('cover','metal',outer,face-.007,face,.22)
        return
    slab('hand_hole','zinc',oval(half-.006,tall-.006),face-.1-proud,face-.008)
    slab('cover','zinc',outer,face-.008,face)
    for v in (-1,1) if half<.072 else (0,):
        q = point(0,v*(tall-.025),0)
        o.rod('screw','rust',q+out*face,q+out*(face+.005),.009,n=6)


def pole(o,key,h,foot):
    """Measured post families. Local posts use the first mounted head ID."""
    if timber(key):
        o.obj['variant']='timber'
        # Timber uprights are directly buried. The conduits run to grade.
        r,crown = taper(key)
        o.post('shaft','wood',0,0,-.24,h,r,crown,20)
        if key in rows['risers']:
            risers(o,foot,key,h,rows['risers'][key])
        return
    if key in rows['pedestals']:
        row = rows['pedestals'][key]
        o.obj['variant'] = row['base']
        seat = row['seat']-foot.z
        x,y,wide,*broken = row['slab']
        centre = o.local((x,y,foot.z))
        cast_base.slab(o,seat,centre.x,centre.y,wide,seat+.35,broken,row.get('wear',1),row.get('edge',.012),int(key[-2:]))
        z = getattr(cast_base,row['base'])(o,seat,row['turn']*pi/180)
        o.post('shaft','aluminium',0,0,z,h,taper(key)[0],n=32)
        return
    mast=key.startswith('mast')
    o.obj['variant']='galvanized'
    r,crown = taper(key)
    x,y,wide,turn,hand,drain,level = rows['feet'][key]
    # The top of the slab as measured, or a usual height above the ground where it is hidden in the photos. A slab that slopes with the walk
    # has its own height and slopes; the plate stays level.
    level,*lie = level if isinstance(level,list) else [level]
    slab = level-foot.z if lie else max(level-foot.z,grade(o)+.012) if level else grade(o)+(.112 if mast else .087)
    centre = o.local((x,y,foot.z))
    if lie:
        high,east,north = lie
        up = (o.inv @ Vector((-east,-north,1))).normalized()
        middle = Vector((centre.x,centre.y,high-foot.z))
        o.rod('foot','concrete',middle-up*(high-foot.z+.18),middle-up*.016,wide,n=48)
        o.rod('chamfer','concrete',middle-up*.016,middle,wide,wide-.016,48)
    else:
        o.post('foot','concrete',centre.x,centre.y,-.18,slab-.016,wide,n=48)
        o.post('chamfer','concrete',centre.x,centre.y,slab-.016,slab,wide,wide-.016,48)
    o.obj['base_style']='hex' if mast else 'square'
    z = base_plate(o,slab,r,mast,turn*pi/180)
    o.post('shaft','zinc',0,0,z,h,r,crown,40)
    o.post('cap','metal',0,0,h,h+.043,crown+.012,n=24)
    skin = lambda q: r+(crown-r)*(q-z)/(h-z)
    if hand:
        hand_hole(o,foot.z,skin,*hand)
    if drain:
        # Small round opening for the ground wire.
        at,q = drain[0],drain[1]-foot.z
        out = outward(o,at)
        o.rod('drain','iron',out*(skin(q)-.02)+Vector((0,0,q)),out*(skin(q)+.0015)+Vector((0,0,q)),.025,n=20)
    if key=='west_lower':
        # Junction box on two straps; its MAP height does not follow the ground.
        up = lambda q: q-foot.z
        for q in (3.883,4.217):
            o.post('strap','aluminium',0,0,up(q)-.007,up(q)+.007,skin(up(q))+.0025,n=32)
        shaft_path,o.path = o.path,'roadside_unit/edge_device'
        box(o,'junction',Vector((0,-.3,up(4.053))),180,(.22,.38,.415))
        for line in ([(-.06,-.3,3.85),(-.058,-.3,3.76),(-.04,-.28,3.67),(-.015,-.225,3.615),(0,-.15,3.6)],
                     [(.05,-.3,3.85),(.048,-.295,3.77),(.038,-.27,3.68),(.02,-.22,3.63),(.008,-.15,3.612)]):
            tube(o,'flex','wire',curve([(x,y,up(q)) for x,y,q in line]),.012)
        o.path = shaft_path
