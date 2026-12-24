"""Traffic lights / pole. Dimensions in metres."""
from components.misc.cabinet.strapped import strapped
from components.street_lamps.pole.foundation import flange, grade, pedestal, pier
from components.traffic_signs.guide.mast import mast_signs
from components.traffic_lights.pole.axis import offset, supports as rows, taper, tilt, timber
from components.traffic_lights.wire.model import curve, tube
from mcity.blender.parts import Instance, Matrix, Vector, base, cos, direction, np, pi, sin, site


WIRE = 'traffic_control/signal_wire'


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
        for i in ids:
            q = o.local(position[i])
            kind=next(row['kind'] for row in heads if row['id']==i)
            reach=top[i].z-position[i].z
            mat='iron' if kind=='pedestrian' else 'gold'
            for side in (-1,1):
                z=q.z+side*(reach+.052)
                o.rod('arm',mat,(0,0,z),(q.x,q.y,z),.024)
                o.post('hub',mat,0,0,z-.046,z+.046,.077,n=16)
                o.post('elbow',mat,q.x,q.y,z-.078,z+.078,.039,n=16)
                o.post('washer','metal',q.x,q.y,z-.011,z+.011,.047,n=16)
                if i in (46,66):
                    yaw=next(direction(r['facing_deg']) for r in heads if r['id']==i)
                    rot=Matrix.Rotation(yaw,3,'Z')
                    o.box('relay','zinc',rot@Vector((-.1235,0,q.z+.064)),(.137,.208,.361),rot,'roadside_unit/edge_device')
                    o.box('cover','aluminium',rot@Vector((-.198,0,q.z+.064)),(.014,.224,.37),rot,'roadside_unit/edge_device')
                    o.post('conduit','metal',-.109*cos(yaw),-.109*sin(yaw),q.z-.317,q.z-.089,.016)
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
        if k in supports["tops"]:
            # MAP z of the top, less the cap of the steel poles.
            ht=supports["tops"][k]-p.z-(0 if timber(k) else .043)
        pole(o,k,ht,p)
        for post,anchor,high,guard,drop,*strut in site['guy_anchors']:
            if post==k:
                guy(o,o.local(base(anchor,.05)),high-p.z,guard,drop-p.z,*[o.local(q) for q in strut])
        # The street names hang about 8.5 m up; their brackets close round the post there.
        mast_signs(k,p+offset(k,8.5),ht)
        strapped(k,p,ht)
        o.finish()


def guy(o, foot, high, guard, drop, strut=None):
    """Guy wire with its insulator at height drop. The guard covers the lower end, where there is one.
    A strut carries the wire down almost upright where space is short."""
    head = Vector((0,0,high))
    line = [head,strut,foot] if strut else [head,foot]
    o.post('guy_band','metal',0,0,high-.03,high+.03,.122,n=24,path=WIRE)
    for a,b in zip(line,line[1:]):
        o.rod('guy','wire',a,b,.0065,n=8,path=WIRE)
    d = (line[1]-head).normalized()
    mid = head+d*((drop-high)/d.z)
    o.rod('insulator','iron',mid-d*.08,mid+d*.08,.036,n=12,path=WIRE)
    for t in (-.1,.1):
        o.rod('guy_grip','zinc',mid+d*(t-.05),mid+d*(t+.05),.013,n=8,path=WIRE)
    last = line[-2]
    up = (last-foot).normalized()
    if guard:
        o.rod('guard',guard,foot+up*.12,foot+up*min(2.6,(last-foot).length-.39 if strut else (last-foot).length*.8),.024,n=12,path=WIRE)
    else:
        o.rod('guy_grip','zinc',foot+up*.28,foot+up*.5,.011,n=8,path=WIRE)
    # The eye of a bare wire stands clear of the ground; a guard hides the other ones.
    eye = .05 if guard else .15
    o.rod('anchor','metal',foot-up*.2,foot+up*(eye+.11),.013,n=8,path=WIRE)
    o.rod('anchor_eye','metal',foot+up*eye,foot+up*(eye+.07),.03,n=10,path=WIRE)
    if strut:
        out = Vector((*strut.xy,0)).normalized()
        root = Vector((*(out*.1).xy,strut.z))
        o.rod('strut','zinc',root,strut+out*.03,.03,n=16,path=WIRE)
        o.box('strut_plate','zinc',out*.125+Vector((0,0,strut.z)),(.02,.12,.2),
              Matrix.Rotation(np.arctan2(out.y,out.x),3,'Z'),WIRE)
        o.rod('strut_cap','metal',strut+out*.02,strut+out*.045,.036,n=16,path=WIRE)


def mast_arm(o, row, yaw, heads):
    """Tapered arm on a bolted box clamp, with its camera. The origin is where its axis meets the pole."""
    root, tip = .096, .046
    end = o.local(row['tip'])
    axis, reach = end.normalized(), end.length
    level = Vector((axis.x,axis.y,0)).normalized()
    side = Vector((-level.y,level.x,0))
    turn = Matrix((level,side,Vector((0,0,1)))).transposed()
    radius = lambda d: root+(tip-root)*d/reach
    o.rod('arm','zinc',axis*.2,end,radius(.2),tip,28)
    o.rod('arm_cap','metal',end-axis*.012,end+axis*.014,tip+.008,n=20)
    # Two plates squeeze the pole; the arm is welded to the front one.
    for d in (.2,-.215):
        o.box('clamp_plate','zinc',level*d,(.028,.45,.515),turn)
    o.rod('weld','metal',axis*.212,axis*.23,root+.012,root+.002,28)
    for s in (-1,1):
        o.box('clamp_side','zinc',level*-.008+side*s*.158,(.39,.014,.45),turn)
        for v in (-.218,.218):
            c = side*s*.193+Vector((0,0,v))
            o.rod('clamp_bolt','metal',c-level*.275,c+level*.26,.013,n=8)
            for d in (-.24,.225):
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
    path = 'roadside_unit/camera_detection'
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


def pole(o,key,h,foot):
    """Measured post families. Local posts use the first mounted head ID."""
    if timber(key):
        o.obj['variant']='timber'
        # Timber uprights are directly buried. The conduits run to grade.
        r,crown = taper(key)
        o.post('shaft','wood',0,0,-.24,h,r,crown,20)
        if key in rows['risers']:
            risers(o,foot,key,h,rows['risers'][key])
        for z in np.arange(.4,h-.55,1.38):
            o.post('band','metal',0,0,z,z+.021,float(r+.005+(crown-r)*z/h),n=20)
        return
    if key in ('local_46','local_66','local_67','local_68'):
        o.obj['variant']='breakaway'
        pier(o,.114,.274)
        for j in range(8):
            a = j*pi/4
            o.rod('edge','plinth',(.219*cos(a),.219*sin(a),.145),
                  (.186*cos(a),.186*sin(a),.386),.008,.006)
            o.rod('edge','plinth',(.186*cos(a),.186*sin(a),.386),
                  (.069*cos(a),.069*sin(a),.474),.006,.004)
        o.post('base','plinth',0,0,.114,.145,.224,n=8)
        o.post('housing','store',0,0,.145,.386,.219,.186,n=8)
        o.post('shoulder','store',0,0,.386,.474,.186,.069,n=8)
        o.post('neck','zinc',0,0,.474,.505,.079,n=16)
        o.post('shaft','aluminium',0,0,.505,h,.054,n=20)
        o.post('cap','gold',0,0,h,h+.048,.067,.051,n=16)
        return
    if key in ('local_02','local_12','local_13','local_19','local_53','local_59','local_61'):
        o.obj['variant']='pedestal'
        seat = grade(o)+.08
        pier(o,seat,.285)
        pedestal(o,seat,'cast_alloy')
        o.post('shaft','aluminium',0,0,seat+.387,h,.057,n=28)
        o.post('cap','metal',0,0,h,h+.045,.071,.055,n=20)
        return
    mast=key.startswith('mast')
    o.obj['variant']='galvanized'
    r,crown = taper(key)
    exposure = {'west_lower':.074,'west_sw':.052,'west_se':.046,
                'bridge_sw':.057,'mast_1':.021,'mast_2':.057,'mast_3':.053,
                'local_16':.053,'local_39':.105,'local_40':.017}
    slab = grade(o)+exposure.get(key,.112 if mast else .087)
    pier(o,slab,.446 if mast else .422)
    o.obj['base_style']='hex' if mast else 'square'
    z=flange(o,slab,r,6 if mast else 4,'zinc')
    o.post('shaft','zinc',0,0,z,h,r,crown,24)
    o.post('cap','metal',0,0,h,h+.043,crown+.012,n=24)
    if key!='west_lower':
        # Raised inspection cover and two cap screws.
        o.rod('gasket','metal',(0,-r+.018,.553),(0,-r-.008,.553),.105,n=32)
        o.rod('access','zinc',(0,-r-.008,.553),(0,-r-.018,.553),.102,n=32)
        for x in (-.078,.078):
            o.rod('screw','metal',(x,-r-.018,.553),(x,-r-.026,.553),.009,n=6)
    if key=='west_lower':
        for a in (.539,.824):
            o.post('strap','aluminium',0,0,a,a+.026,r+.004,n=24)
        o.box('switch_box','zinc',(0,-.243,.69),(.226,.211,.411),path='roadside_unit/edge_device')
        o.box('cover','aluminium',(0,-.355,.69),(.241,.023,.423),path='roadside_unit/edge_device')
        o.box('latch','metal',(.101,-.373,.69),(.025,.02,.079),path='roadside_unit/edge_device')
        for x in (-.054,.054):
            arc=[(x,-.215-.094*cos(a),.497-.172*sin(a)) for a in np.linspace(0,2.35,13)]
            for p,q in zip(arc,arc[1:]):
                o.rod('flex','wire',p,q,.012,n=8,path='roadside_unit/edge_device')
    elif mast:
        o.box('handhole','metal',(r-.01,0,.558),(.025,.111,.219))
