"""Traffic lights / pole. Dimensions in metres."""
from components.street_lamps.pole.foundation import flange, grade, pedestal, pier
from parts import Instance, Matrix, Vector, base, cos, direction, np, pi, sin, site


POLE = 'traffic_light/pole'
WIRE = 'traffic_light/wire'


def hardware(heads,supports,poles,position,top,heights,used):
    for k,ids in supports['arms']:
        row = supports['mast_arms'][k]
        yaw = direction(next(h['facing_deg'] for h in heads if h['id']==ids[0]))
        o = Instance('mast_arm',POLE,Vector((*poles[k].xy,row['root_z'])))
        mast_arm(o,row,yaw,[o.local(position[i]) for i in ids])
        o.finish()
        used.extend(ids)
    for a,ids in supports['mounted']:
        k = a if isinstance(a,str) else 'local_%02d'%ids[0]
        if k not in poles:
            poles[k] = base(a)
            heights[k] = max(top[i].z for i in ids)+.055
        o = Instance('bracket',POLE,poles[k])
        for i in ids:
            q = o.local(position[i])
            kind=next(row['kind'] for row in heads if row['id']==i)
            if kind=='plate':
                # Backplate fixed to a channel with two bands.
                for dz in (-.314,.314):
                    z=q.z+dz
                    o.rod('seat','metal',(0,0,z),q+Vector((0,0,dz)),.036)
                o.post('channel','metal',q.x,q.y,q.z-.41,q.z+.41,.039)
            else:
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
                    o.box('relay','zinc',rot@Vector((-.139,0,q.z+.064)),(.165,.208,.361),rot,'misc')
                    o.box('cover','aluminium',rot@Vector((-.23,0,q.z+.064)),(.023,.224,.37),rot,'misc')
                    o.post('conduit','metal',-.109*cos(yaw),-.109*sin(yaw),q.z-.317,q.z-.089,.016)
        o.finish()
        used.extend(ids)
    assert sorted(used)==list(range(73))
    for k,p in poles.items():
        o = Instance('signal_pole',POLE,p)
        o.obj['support'] = k
        ht = heights[k]-p.z
        if k in supports["sensor_arms"]:
            bearing,mount,tip=supports["sensor_arms"][k]
            instrument_arm(o,direction(bearing),mount,tip)
            ht=mount
        if k in supports["tops"]:
            # MAP z of the top, less the cap of the steel poles.
            ht=supports["tops"][k]-p.z-(0 if timber(k) else .043)
        pole(o,k,ht)
        for post,anchor in site['guy_anchors']:
            if post!=k:
                continue
            start = o.local(base(anchor,.05))
            end = Vector((0,0,ht-.56))
            o.rod('guy','wire',start,end,.012,n=8,path=WIRE)
            o.rod('sleeve','yellow',start.lerp(end,.06),start.lerp(end,.48),.025,path=WIRE)
            o.rod('anchor','metal',start-Vector((0,0,.15)),start.lerp(end,.062),.034,path=WIRE)
        for post,bearing,z,words in site['mast_blades']:
            if post!=k:
                continue
            path = 'traffic_sign/guide'
            yaw = direction(bearing)
            along = Vector((-sin(yaw),cos(yaw),0))
            mid = along*.723+Vector((0,0,z))
            o.box('blade','street_green',mid,(.032,1.21,.272),Matrix.Rotation(yaw,3,'Z'),path)
            for side in (-1,1):
                pivot = mid+side*.022*Vector((cos(yaw),sin(yaw),0))
                text = o.text(words,pivot,.149,'white',path,side)
                text.rotation_euler.z += yaw
            for side in (-1,1):
                o.box('relay','zinc',(0,.179*side,3.16),(.241,.186,.391),path='misc')
                o.rod('conduit','slate',(.109,.124*side,.242),(.109,.124*side,3.04),.021,path='misc')
        o.finish()


def mast_arm(o, row, yaw, heads):
    """Tapered arm on a bolted box clamp, with its camera. The origin is where its axis meets the pole."""
    root, tip = .13, .045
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
        o.box('clamp_plate','zinc',level*d,(.028,.54,.54),turn)
    o.rod('weld','metal',axis*.212,axis*.23,root+.012,root+.002,28)
    for s in (-1,1):
        o.box('clamp_side','zinc',level*-.008+side*s*.135,(.39,.014,.47),turn)
        for v in (-.226,.226):
            c = side*s*.226+Vector((0,0,v))
            o.rod('clamp_bolt','metal',c-level*.275,c+level*.26,.013,n=8)
            for d in (-.24,.225):
                o.rod('clamp_nut','iron',c+level*(d-.011),c+level*(d+.011),.026,n=6)
    front = Vector((cos(yaw),sin(yaw),0))
    for q in heads:
        # A level stub at the arm holds the upright tube behind the head.
        d = q.dot(axis)
        pt = axis*d
        q = q-front*.11
        o.rod('bracket','metal',pt,Vector((q.x,q.y,pt.z)),.03,n=14)
        o.rod('clamp','metal',pt-.045*axis,pt+.045*axis,radius(d)+.014,n=20)
        o.post('stiffener','metal',*q.xy,q.z-.46,max(q.z+.3,pt.z+.09),.025)
    # Detection camera on a post, strapped to the arm. Its spare cable hangs in a loop.
    path = 'misc'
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


def timber(key):
    return key.startswith(('gate_','cluster_','east_')) or key in ('west_n','west_s')


def pole(o,key,h):
    """Measured post families. Local posts use the first mounted head ID."""
    if timber(key):
        o.obj['variant']='timber'
        o.post('shaft','wood',0,0,-.24,h,.147,.101,20)
        # Timber uprights are directly buried. The conduits run to grade.
        if key not in ('gate_w','gate_s','gate_n','west_n'):
            o.post('riser','aluminium',.165,0,-.052,h-.55,.021)
            o.post('coupling','metal',.165,0,.22,.285,.026,n=16)
            for z in (.344,1.05):
                o.box('clip','metal',(.154,0,z),(.072,.056,.015))
        for z in np.arange(.4,h-.55,1.38):
            o.post('band','metal',0,0,z,z+.021,float(.152-.044*z/h),n=20)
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
    r=.168 if mast else .146
    exposure = {'west_lower':.074,'west_sw':.052,'west_se':.046,
                'bridge_sw':.057,'mast_1':.021,'mast_2':.057,'mast_3':.053,
                'local_16':.053,'local_39':.105,'local_40':.017}
    slab = grade(o)+exposure.get(key,.112 if mast else .087)
    pier(o,slab,.446 if mast else .422)
    o.obj['base_style']='hex' if mast else 'square'
    z=flange(o,slab,r,6 if mast else 4,'zinc')
    o.post('shaft','zinc',0,0,z,h,r,.094,24)
    o.post('cap','metal',0,0,h,h+.043,.106,n=24)
    if key!='west_lower':
        # Raised inspection cover and two cap screws.
        o.rod('gasket','metal',(0,-r+.018,.553),(0,-r-.008,.553),.105,n=32)
        o.rod('access','zinc',(0,-r-.008,.553),(0,-r-.018,.553),.102,n=32)
        for x in (-.078,.078):
            o.rod('screw','metal',(x,-r-.018,.553),(x,-r-.026,.553),.009,n=6)
    if key in ('mast_1','mast_4'):
        o.rod("view_camera","aluminium",(0,0,h-.227),(-.245,0,h-.227),.046,path="misc")
        o.rod("optic","iron",(-.245,0,h-.227),(-.276,0,h-.227),.039,path="misc")
    if key=='west_lower':
        for a in (.539,.824):
            o.post('strap','aluminium',0,0,a,a+.026,r+.004,n=24)
        o.box('switch_box','zinc',(0,-.243,.69),(.226,.211,.411),path='misc')
        o.box('cover','aluminium',(0,-.355,.69),(.241,.023,.423),path='misc')
        o.box('latch','metal',(.101,-.373,.69),(.025,.02,.079),path='misc')
        for x in (-.054,.054):
            arc=[(x,-.215-.094*cos(a),.497-.172*sin(a)) for a in np.linspace(0,2.35,13)]
            for p,q in zip(arc,arc[1:]):
                o.rod('flex','wire',p,q,.012,n=8,path='misc')
    elif mast:
        o.box('handhole','metal',(r-.01,0,.558),(.025,.111,.219))


def instrument_arm(o,yaw,h,tip):
    """Four narrow trusses over the town intersection, with sensor bars."""
    axis=Vector((cos(yaw),sin(yaw),0))
    along=Vector((-axis.y,axis.x,0))
    def at(x,z):
        return axis*x+Vector((0,0,z))
    for offset in (0,.409):
        z=h-.232-offset
        o.rod('spar','metal',at(0,z),at(3.38,tip-.106),.046,.031)
        o.post('clamp','aluminium',0,0,z-.069,z+.071,.134,n=20)
    o.rod('web','metal',at(1.79,h-.663+.53*(tip-h+.55)),at(1.79,h-.232+.53*(tip-h+.126)),.024)
    o.rod('extension','zinc',at(3.38,tip-.106),at(4.81,tip-.106),.032)
    o.rod('rack','zinc',at(4.58,tip-.104)-along*.473,at(4.58,tip-.104)+along*.473,.031)
    for y in (-.327,.327):
        center=at(4.58,tip)+along*y
        o.beam('monitor','aluminium',center-axis*.126,center+axis*.126,.127,.131,path='misc')
        o.rod('lens','iron',center+axis*.126,center+axis*.151,.041,path='misc')
    o.post('receiver','slate',*(axis*3.38).xy,tip-.096,tip+.118,.063)
    o.post('antenna','trim',0,0,h,h+.23,.034)
