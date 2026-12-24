"""Radios, cameras and sensors hung on existing poles. Dimensions in metres."""
import json
from components.street_lamps.pole.model import TIMBER, half_width
from components.misc.cabinet import strapped
from components.traffic_lights.pole.axis import FEET, offset, radius
from components.traffic_lights.wire.model import curve, tube
from mcity.blender.parts import Instance, Matrix, Vector, atan2, cos, device_group, direction, ground, np, pi, placements, sin, site

rows = json.loads((placements/'devices.json').read_text())


def bracket(o, p, mount=(0,0), mat='metal'):
    """Two short standoffs from the pole or mast axis to the back of a device."""
    foot = Vector((*mount,p.z))
    if (p-foot).length > .01:
        for dz in (-.07,.07):
            o.rod('standoff',mat,foot+Vector((0,0,dz)),p+Vector((0,0,dz)),.017,n=8)


def camera(o, p, yaw, scale=1.):
    axis = Vector((cos(yaw),sin(yaw),-.22)).normalized()*scale
    up = Vector((0,0,.02*scale))
    o.rod('housing','aluminium',p-axis*.13,p+axis*.15,.052*scale,n=16)
    o.rod('sunshade','white',p-axis*.10+up,p+axis*.19+up,.058*scale,n=16)
    o.rod('lens','iron',p+axis*.15,p+axis*.195,.041*scale,n=16)


def detection_camera(o, body, yaw, foot):
    """Dark camera body under a rounded white hood, tipped down, on a swivel that stands at the foot height."""
    aim = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(.3,3,'Y')
    o.post('camera_swivel','iron',body.x,body.y,foot,body.z-.05,.042,.03,14)
    o.box('camera_body','iron',body-aim@Vector((.01,0,.01)),(.25,.1,.12),aim)
    o.rod('camera_lens','iron',body+aim@Vector((.11,0,-.01)),body+aim@Vector((.14,0,-.01)),.047,n=18)
    arch = [(.075*cos(a),.045+.04*sin(a)) for a in np.linspace(0,pi,9)]
    n = len(arch)
    points = [body+aim@Vector((x,y,z)) for x in (-.16,.2) for y,z in arch]
    o.add('camera_hood','white',points,[tuple(reversed(range(n))),tuple(range(n,2*n)),
          *[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)]])


def monitor(o, p, yaw, mount):
    """Detection camera on a white pipe that turns up at its end, with a loop of cable below."""
    foot = Vector((*mount,p.z-.22))
    out = Vector((*(p-foot).xy,0)).normalized()
    turn = Matrix.Rotation(atan2(out.y,out.x),3,'Z')
    o.box('plate','white',foot+out*.13+Vector((0,0,.05)),(.03,.07,.3),turn)
    tube(o,'arm','white',curve([foot+out*.1,foot.lerp(p-Vector((0,0,.22)),.5),p-out*.1-Vector((0,0,.21)),
                                p-out*.02-Vector((0,0,.17)),p-Vector((0,0,.1))]),.026,14)
    detection_camera(o,p,yaw,p.z-.13)
    rear = p-Vector((cos(yaw),sin(yaw),0))*.12-Vector((0,0,.03))
    end = foot.lerp(p,.45)-Vector((0,0,.02))
    tube(o,'cable','wire',curve([rear,rear.lerp(end,.35)-Vector((0,0,.24)),rear.lerp(end,.75)-Vector((0,0,.22)),end-Vector((0,0,.06))]),.007)


def dome(o, x, y, z, r):
    """Shade over a white bowl; z is the middle. The stem ends .24 of the shade's size above it."""
    o.post('stem','white',x,y,z+.09*r/.2,z+.24*r/.2,.03,n=12)
    o.post('shade','slate' if r > .15 else 'white',x,y,z-.02,z+.1*r/.2,r,r*.35,24)
    o.post('bowl','white',x,y,z-.11*r/.2,z-.02,r*.4,r*.85,24)


def straps(o, support, z, heights, half=.006):
    """Steel straps closed round a signal post, which may lean; z is the height above its foot."""
    for dz in heights:
        q = offset(support,z+dz+o.start.z)
        o.post('strap','aluminium',q.x,q.y,z+dz-half,z+dz+half,radius(support,z+dz+o.start.z)+.004,n=32)


def face(o, support, p):
    """Point on the skin of a signal post next to p, and the level direction towards p."""
    q = offset(support,p.z+o.start.z)
    way = Vector((*(p-q).xy,0)).normalized()
    return Vector((q.x,q.y,p.z))+way*radius(support,p.z+o.start.z),way


def turret(o, p, yaw, support):
    """Eyeball camera: white shell on a wedge bracket, tipped down, its dark window set back below the rim."""
    q,way = face(o,support,p)
    turn = Matrix.Rotation(atan2(way.y,way.x),3,'Z')
    back,front = q-way*.012,p-Vector((0,0,.004))
    pts = [back+turn@Vector((0,y,z)) for y,z in ((-.048,-.085),(.048,-.085),(.048,.06),(-.048,.06))]
    pts += [front+turn@Vector((0,y,z)) for y,z in ((-.04,-.02),(.04,-.02),(.04,.045),(-.04,.045))]
    o.add('bracket','white',pts,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    a = Vector((cos(yaw)*.62,sin(yaw)*.62,-.785)).normalized()
    o.rod('shell','white',p-a*.062,p-a*.04,.046,.066,24)
    o.rod('shell','white',p-a*.04,p+a*.034,.066,.071,24)
    o.rod('window','iron',p+a*.034,p+a*.052,.054,.044,24)
    o.rod('window','iron',p+a*.052,p+a*.064,.044,.02,24)
    straps(o,support,p.z-.012,(-.04,.035))


def small_camera(o, p, yaw, support, opts):
    """Light grey box camera with a dark front, on a white arm and a tall plate that two straps hold to the post."""
    q,way = face(o,support,p)
    turn = Matrix.Rotation(atan2(way.y,way.x),3,'Z')
    aim = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(.12,3,'Y')
    o.box('plate','white',q+way*.012,(.036,.075,.23),turn)
    straps(o,support,q.z,(-.075,.075))
    knee = Vector((p.x,p.y,q.z))-way*.03
    o.rod('arm','white',q+way*.02,knee,.022,n=16)
    o.rod('knuckle','white',knee-way*.03,knee+way*.035,.034,n=16)
    depth,width,height = opts.get('size',(.12,.115,.12))
    o.box('body',opts.get('mat','zinc'),p-aim@Vector((.006,0,0)),(depth,width,height),aim)
    o.box('front','iron',p+aim@Vector((depth/2-.002,0,0)),(.012,width-.007,height-.008),aim)
    # Thin cable: out of the body, down in a narrow loop, and into the plate.
    fall,wide = opts.get('loop',(.3,.055))
    fall,wide = fall*1.1,wide*1.3
    side = Vector((-way.y,way.x,0))
    low = Vector((p.x,p.y,p.z-.05))
    foot = q+way*.03
    if opts.get('open'):
        # Longer lead that turns once in a small ring before it goes to the post.
        ring = [low.lerp(foot,.55)-Vector((0,0,fall))+.055*(way*cos(a)+Vector((0,0,sin(a)))) for a in np.linspace(.25*pi,2.6*pi,14)]
        tube(o,'cable','wire',curve([low,low-Vector((0,0,fall*.6)),*ring,foot-Vector((0,0,fall*.45)),foot-Vector((0,0,.1))]),.006)
    else:
        tube(o,'cable','wire',curve([low+side*.02,low+side*wide*.7-Vector((0,0,fall*.5)),low+side*wide*.7-Vector((0,0,fall*.85)),low-Vector((0,0,fall)),
                                     low-side*wide*.7-Vector((0,0,fall*.85)),low-side*wide*.7-Vector((0,0,fall*.5)),low-side*.02]),.005)
    if 'tail' in opts:
        # Dark lead from the plate round the post to a small tied ring; the ring's place is given.
        x,y,z,*size = opts['tail']
        c = Vector((x,y,z-o.start.z))
        skin,out = face(o,support,c)
        side = Vector((-out.y,out.x,0))
        at,r = skin+out*.04,.05
        if size:
            # Measured ring: its radius and the bearing it faces.
            r = size[0]
            at,side = c,Vector((-sin(direction(size[1])),cos(direction(size[1])),0))
        tube(o,'tail','wire',[at+r*(side*cos(a)+Vector((0,0,sin(a)))) for a in np.linspace(0,2*pi,20,endpoint=False)],.0075,closed=True)
        start = q-Vector((0,0,.1))+way*.012
        mid,_ = face(o,support,start.lerp(at,.5)-Vector((0,0,.03)))
        tube(o,'tail','wire',curve([start,mid+(mid-Vector((*offset(support,mid.z+o.start.z).xy,mid.z))).normalized()*.01,at-Vector((0,0,r))]),.007)


def hook(o, foot, p, top, r, pipe, opts):
    """White pipe that turns over in round bends and carries a dome at its end. It may lean from its foot to its head."""
    head = Vector((*opts.get('head',foot.xy),0))
    reach = Vector((p.x-head.x,p.y-head.y,0))
    way,span = reach.normalized(),reach.length
    neck = p.z+.24*r/.2
    b = min(span/2,.2,top-foot.z)
    knee = Vector((head.x,head.y,top-b))
    arc = [foot,foot.lerp(knee,.5)]
    arc += [knee+way*b*(1-cos(a))+Vector((0,0,b*sin(a))) for a in np.linspace(0,pi/2,8)]
    far = min(b,top-neck)
    end = Vector((p.x,p.y,top-far))
    if far > .04:
        arc += [end-way*far*(1-sin(a))+Vector((0,0,far*cos(a))) for a in np.linspace(0,pi/2,8)]
        arc.append(Vector((p.x,p.y,neck-.02)))
    else:
        arc.append(Vector((p.x,p.y,top)))
        o.post('drop','trim',p.x,p.y,neck-.02,top+pipe,pipe,n=14)
    path = [arc[0]]
    for q in arc[1:]:
        if (q-path[-1]).length > .004:
            path.append(q)
    tube(o,'riser','trim',path,pipe,14)
    dome(o,p.x,p.y,p.z,r)
    if 'seat' in opts:
        # The pipe stands beside a mast arm; a saddle joins it to the arm's axis.
        x,y,z = opts['seat']
        z -= o.start.z
        c = foot.lerp(knee,min(max((z-foot.z)/(knee.z-foot.z),0),1))
        o.beam('saddle','zinc',(x,y,z),(c.x,c.y,z),.07,.05)
        o.post('clamp','zinc',c.x,c.y,z-.03,z+.03,pipe+.008,n=16)


def lamp_shaft(support):
    """Half width at height z, yaw of the faces and shape of a street-lamp column; None for other supports."""
    if not support.startswith('lamp_'):
        return None
    i = int(support[5:])
    top = 9.32+site['lamp_rise'][i-1]
    if i == 32:
        return lambda z: TIMBER[0]+(TIMBER[1]-TIMBER[0])*z/top, 0, True
    return lambda z: half_width(i,z,top), direction(site['street_lamps'][i-1][2]), i in site['round_lamps']


def bands(o, shaft, z, offsets, height=.018):
    """Steel bands closed around a lamp column."""
    half,yaw,circular = shaft
    for dz in offsets:
        w = half(z+dz)+.004
        if circular:
            o.post('band','aluminium',0,0,z+dz-height/2,z+dz+height/2,w,n=24)
        else:
            o.box('band','aluminium',(0,0,z+dz),(2*w,2*w,height),Matrix.Rotation(yaw,3,'Z'))


def flex(o, a, b, sag, mat='wire', r=.006, out=Vector((0,0,0)), n=8):
    """Loose cable from a to b, hanging down by sag and swinging towards out."""
    run = [a+(b-a)*t+(out-Vector((0,0,sag)))*sin(pi*t) for t in np.linspace(0,1,n+1)]
    for q,w in zip(run,run[1:]):
        o.rod('cable',mat,q,w,r,n=8)


def bullet(o, p, yaw, pitch):
    """Bullet camera with its hood; p is the middle of the housing."""
    turn = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(pitch,3,'Y')
    axis = turn@Vector((1,0,0))
    o.rod('housing','aluminium',p-axis*.08,p+axis*.07,.032,n=20)
    o.box('hood','white',p+turn@Vector((.006,0,.011)),(.166,.07,.052),turn)
    o.rod('lens','iron',p+axis*.07,p+axis*.084,.027,n=20)
    return p-axis*.08


def access_point(o, p, yaw, shaft, opts):
    """Small outdoor access point on two bands, its lower end tilted away from the column."""
    depth,width,height = opts.get('size',(.095,.15,.24))
    turn = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(-opts.get('tilt',13)*pi/180,3,'Y')
    bands(o,shaft,p.z,(-.075,.075))
    face = p.xy.normalized()*shaft[0](p.z)
    back = p-turn@Vector((depth/2,0,0))
    for dz in (-.075,.075):
        o.beam('bracket','iron',(*face*.8,p.z+dz),(*back.xy,p.z+dz*.8),.045,.03)
    o.box('clamp','iron',back+turn@Vector((-.012,0,0)),(.024,.09,.18),turn)
    o.box('access_point','white',p,(depth,width,height),turn)
    o.box('cover','trim',p+turn@Vector((depth/2+.004,0,0)),(.008,width-.016,height-.016),turn)
    for y in (-.045,.045):
        q = p+turn@Vector((-.01,y,-height/2))
        o.rod('gland','iron',q,q-turn@Vector((0,0,.035)),.013,n=10)
    if 'cable' in opts:
        x,y,z = opts['cable']
        q = p+turn@Vector((-.01,.045,-height/2-.03))
        flex(o,q,Vector((x,y,z-o.start.z)),.03,'trim',.005,Vector((*p.xy.normalized()*.03,0)))


def cameras(o, p, yaw, shaft, opts):
    """One or two bullet cameras on round junction boxes, on a plate banded to the column."""
    turn = Matrix.Rotation(yaw,3,'Z')
    face,side = turn@Vector((1,0,0)),turn@Vector((0,1,0))
    group = opts['cameras']
    # Distance from the axis to a plate on a face, or on a corner of a square column.
    a = yaw-shaft[1]
    reach = shaft[0](p.z)*(1 if shaft[2] else abs(cos(a))+abs(sin(a)))
    bands(o,shaft,p.z,(-.035,.035))
    o.box('mount','white',face*(reach+.022)+Vector((0,0,p.z)),(.05,.2 if len(group) > 1 else .11,.12),turn)
    for x,y,z,*pitch in group:
        q = Vector((x,y,z-o.start.z))
        offset = (q-face*q.dot(face)).dot(side)
        root = face*(reach+.055)+side*(.075*(1 if offset > 0 else -1) if len(group) > 1 else 0)+Vector((0,0,p.z))
        way = Vector((*(q-root).xy,0)).normalized()
        o.rod('junction','white',root-way*.035,root+way*.035,.056,n=24)
        o.rod('junction_lid','aluminium',root+way*.035,root+way*.047,.05,n=24)
        rear = bullet(o,q,atan2(way.y,way.x),(pitch[0] if pitch else 30)*pi/180)
        o.rod('knuckle','aluminium',root+way*.045,rear,.014,n=10)
    if 'loop' in opts:
        # Spare cable hangs in two loops below the mount.
        bearing,drop = opts['loop']
        b = direction(bearing)
        swing = Vector((cos(b),sin(b),0))
        for k,s in ((1,.05),(.72,-.05)):
            a = swing*(reach+.01)+Vector((0,0,p.z-.05))
            e = a+swing.cross(Vector((0,0,1)))*s-Vector((0,0,drop*.55*k))
            flex(o,a,e,drop*.5*k,'wire',.005,swing*.12*k,12)


def sight(o, p, yaw, shaft):
    """Dark detection camera that stands on a gooseneck from the column."""
    turn = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(.12,3,'Y')
    low = p.z-.19
    bands(o,shaft,low,(-.035,.035))
    way = p.xy.normalized()
    run = [Vector((*way*shaft[0](low)*.8,low)),Vector((*p.xy*.72,low+.005)),Vector((*p.xy*.9,low+.03)),Vector((*p.xy*.99,low+.075)),Vector((*p.xy,p.z-.045))]
    o.box('foot','iron',(*way*(shaft[0](low)+.012),low),(.03,.07,.12),Matrix.Rotation(atan2(way.y,way.x),3,'Z'))
    for a,b in zip(run,run[1:]):
        o.rod('gooseneck','iron',a,b,.018,n=12)
    o.box('body','slate',p,(.25,.115,.1),turn)
    o.box('visor','iron',p+turn@Vector((.02,0,.056)),(.3,.13,.012),turn)
    o.box('window','window',p+turn@Vector((.127,0,0)),(.006,.095,.08),turn)


def sector_panel(o, p, yaw, shaft, opts):
    """Large antenna panel on one arm, with cable loops back to the column."""
    depth,width,height = opts['size']
    turn = Matrix.Rotation(yaw,3,'Z')
    axis = Vector(opts.get('mount',(0,0)))
    back = p-turn@Vector((depth/2,0,0))
    o.box('radio_panel','trim',p,(depth,width,height),turn)
    o.box('face','white',p+turn@Vector((depth/2+.005,0,0)),(.01,width-.014,height-.014),turn)
    o.box('rail','iron',back-turn@Vector((.014,0,0)),(.028,.06,height*.62),turn)
    o.beam('arm','metal',(*axis,p.z-.06),back-Vector((0,0,.05)),.06,.06)
    o.box('swivel','iron',back-turn@Vector((.045,0,.05)),(.05,.1,.12),turn)
    way = (p.xy-axis).normalized()
    foot = Vector((*(axis+way*(shaft[0](p.z)+.02)),p.z-height/2-.14))
    for y in (-width*.25,width*.25):
        a = p+turn@Vector((0,y,-height/2))
        o.rod('gland','iron',a+Vector((0,0,.002)),a-Vector((0,0,.05)),.014,n=10)
        flex(o,a-Vector((0,0,.04)),foot+turn@Vector((0,y*.5,0)),.12,'wire',.008,Vector((0,0,0)),10)


def tapered(o, label, mat, p, turn, x0, x1, width, height, inset):
    """Shallow lid whose front, at x1, is smaller by the inset on every side."""
    v = [p+turn@Vector((x,sy*(width/2-d),sz*(height/2-d))) for x,d in ((x0,0),(x1,inset)) for sy,sz in ((-1,-1),(1,-1),(1,1),(-1,1))]
    o.add(label,mat,v,[(3,2,1,0),(4,5,6,7),*[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]])


def pole_face(shaft, z, yaw):
    """Point on the surface of a lamp column, seen from its axis in one direction."""
    half,turn,circular = shaft
    a = yaw-turn
    r = half(z) if circular else half(z)/max(abs(cos(a)),abs(sin(a)))
    return Vector((cos(yaw)*r,sin(yaw)*r,z))


def cabinet(o, p, yaw, shaft, opts):
    """Cream plastic cabinet strapped to a column on a slotted plate.

    The lid faces along the yaw. Seen from the front it has hinges on the left and two latches on the right,
    a raised square on each side, black cable boots on top and one gland below, whose cables enter the column.
    """
    depth,width,height = opts['size']
    turn = Matrix.Rotation(yaw,3,'Z')
    at = lambda x,y,z: p+turn@Vector((x,y,z))
    front,rim = depth/2,depth/2-.03
    small = width < .3
    body = rim-.026
    o.box('enclosure','box_white',at((body-depth/2)/2,0,0),(body+depth/2,width-.014,height-.012),turn)
    o.box('collar','box_white',at(rim-.014,0,0),(.026,width,height),turn)
    tapered(o,'lid','box_white',p,turn,rim+.001,front,width,height,.009)
    pad = .068 if small else .1
    middle = (body-depth/2)/2+.004
    for s in (-1,1):
        o.box('side_square','box_white',at(middle,s*(width/2-.004),0),(pad*.94,.014,pad),turn)
    for z in (-height*.26,height*.26):
        o.box('latch','box_white',at(rim-.022,width/2+.007,z),(.078,.014,.032),turn)
        o.box('latch_joint','slate',at(rim-.03,width/2+.012,z),(.003,.006,.032),turn)
    o.box('hasp','aluminium',at(rim,width/2+.004,0),(.018,.01,.02),turn)
    n = 9
    for k in range(n):
        o.box('hinge','box_white',at(rim-.002,-width/2-.003,(height-.04)*(k/(n-1)-.5)),(.024,.008,.02),turn)
    top = height/2-.006
    if small:
        for x in (-.035,.012):
            for y in (-.05,.05):
                q = at(x+middle*.5,y,0)
                o.post('cable_boot','rubber',q.x,q.y,p.z+top-.002,p.z+top+.02,.017,.016,n=14)
                o.post('cable_boot_tip','rubber',q.x,q.y,p.z+top+.018,p.z+top+.044,.016,.007,n=14)
    else:
        for y in (-.045,.045):
            for z0,z1,k in ((-.002,.024,1),(.023,.035,.82)):
                o.box('cable_boot','rubber',at(middle,y,top+(z0+z1)/2),(.105*k,.078*k,z1-z0),turn)
    # Mounting plate with eight slots on either side of the column, a little taller than the cabinet.
    plate = opts.get('plate','iron')
    thick,wide,tall = .006,width*.95,height+.05
    x = -depth/2-.008
    for y,w in ((0,.1),(-wide/2+.016,.032),(wide/2-.016,.032)):
        o.box('plate',plate,at(x,y,0),(thick,w,tall),turn)
    pitch = height*.66/8
    ends = height*.33
    for s in (-1,1):
        y0,y1 = .048,wide/2-.03
        for z,h in ((ends+(tall/2-ends)/2,tall/2-ends),(-ends-(tall/2-ends)/2,tall/2-ends),*[((k-3)*pitch,pitch*.45) for k in range(7)]):
            o.box('plate',plate,at(x,s*(y0+y1)/2,z),(thick*.96,y1-y0,h),turn)
    for dz in (-height*.47,height*.47):
        bands(o,shaft,p.z+dz,(0,),.018)
        o.beam('strap_ear','aluminium',pole_face(shaft,p.z+dz,yaw)*1-Vector((cos(yaw),sin(yaw),0))*.01,at(x,0,dz),.05,.02)
    # Cables leave through one gland and swing back into a hole in the column.
    low = at(middle,0,-height/2)
    o.post('gland','box_white',low.x,low.y,low.z-.022,low.z+.012,.019,n=14)
    drop = opts.get('drop',.15)
    way = direction(opts['hole']) if 'hole' in opts else yaw
    hole = pole_face(shaft,low.z-drop,way)
    out = Vector((cos(way),sin(way),0))
    o.rod('grommet','rubber',hole-out*.004,hole+out*.012,.022,n=14)
    side = Vector((-out.y,out.x,0))
    for k in (-1,0,1):
        a = low+side*.008*k-Vector((0,0,.015))
        b = hole+side*.007*k+out*.006
        tube(o,'cable','wire',curve([a,a+out*(.018+.012*k)-Vector((0,0,drop*(.42+.06*k))),
                                     a.lerp(b,.5)+out*(.02+.014*k)-Vector((0,0,drop*(.46+.09*k))),b+out*.03+Vector((0,0,.004*k)),b]),.0055,8)


def device(o, kind, p, opts, shaft=None):
    mount = opts.get('mount',(0,0))
    out = p.xy-Vector(mount)
    yaw = direction(opts['bearing']) if 'bearing' in opts else atan2(out.y,out.x) if out.length > .05 else 0
    turn = Matrix.Rotation(yaw,3,'Z')
    support = opts.get('support')
    if kind == 'turret':
        turret(o,p,yaw,support)
    elif kind == 'small_camera':
        small_camera(o,p,yaw,support,opts)
    elif kind in ('switch','small','enclosure'):
        # Box strapped to a signal post, with a rail that closes the gap.
        depth,width,height = opts['size']
        q,way = face(o,support,p)
        strapped.box(o,kind,p,opts['bearing'],opts['size'])
        o.beam('rail','zinc',q-way*.02,p,.06,height*.55)
        straps(o,support,p.z,(-height*.3,height*.3) if height > .25 else (0,))
        for x,y,z,*path in opts.get('cables',()):
            z -= o.start.z
            tube(o,'cable','wire',curve([Vector((x,y,z)),*[Vector((a,b,c-o.start.z)) for a,b,c in path]]),.007)
    elif kind == 'panorama':
        # White round unit with a dark band, on an arm that turns up at its end.
        q,way = face(o,support,Vector((p.x,p.y,p.z-.13)))
        foot = Vector((p.x,p.y,q.z))
        o.box('plate','white',q+way*.012,(.036,.075,.13),Matrix.Rotation(atan2(way.y,way.x),3,'Z'))
        straps(o,support,q.z,(-.045,.045))
        tube(o,'arm','white',curve([q+way*.02,q.lerp(foot,.55),foot-way*.05,foot-way*.008+Vector((0,0,.02)),foot+Vector((0,0,.07))]),.022,14)
        o.post('body','white',p.x,p.y,p.z-.07,p.z-.03,.045,.052,24)
        o.post('window','iron',p.x,p.y,p.z-.03,p.z+.022,.05,n=24)
        o.post('cap','white',p.x,p.y,p.z+.022,p.z+.06,.054,.04,24)
        if 'cable' in opts:
            # Thin lead: out of the foot of the unit, down in a loop and to a point on the post.
            low = Vector((p.x,p.y,p.z-.07))-way*.03
            end,_ = face(o,support,Vector(opts['cable'])-Vector((0,0,o.start.z)))
            tube(o,'cable','wire',curve([low,low-way*.05-Vector((0,0,.1)),low.lerp(end,.55)-Vector((0,0,.09)),end+way*.012]),.005)
    elif kind == 'rods':
        # Dark bar from the post with thin upright antennas; the distances count from the post's axis.
        axis = offset(support,p.z+o.start.z)
        way = turn@Vector((1,0,0))
        at = lambda r: Vector((*axis.xy,p.z))+way*r
        skin = radius(support,p.z+o.start.z)
        o.rod('bar','iron',at(skin-.01),at(max(opts['rods'])+.05),.016,n=12)
        o.box('bar_foot','iron',at(skin+.01),(.03,.05,.09),turn)
        for r in opts['rods']:
            q = at(r)
            o.post('antenna','iron',q.x,q.y,p.z,p.z+opts['length'],.0085,.007,10)
        straps(o,support,p.z,(-.02,.02))
        tube(o,'cable','wire',curve([at(skin+.06),at(skin+.05)-Vector((0,0,.12)),at(skin+.03)-Vector((0,0,.3)),at(skin+.02)-Vector((0,0,.55))]),.008)
    elif kind == 'mesh_radio':
        # Flat white radio with thin antennas above and below, each given by its place across the box and its length.
        depth,width,height = opts['size']
        o.box('radio','white',p,(depth,width,height),turn)
        o.box('radio_back','zinc',p-turn@Vector((depth/2+.012,0,0)),(.028,width*.6,height*.6),turn)
        for sign,rods in ((1,opts.get('up',())),(-1,opts.get('down',()))):
            for y,length in rods:
                q = p+turn@Vector((0,y,0))
                o.post('antenna','white',q.x,q.y,*sorted((q.z+sign*(height/2-.02),q.z+sign*(height/2+length))),.011,n=10)
        # Its arm ends inside the back plate; given as points from the post to the radio.
        run = [Vector((x,y,z-o.start.z)) for x,y,z in opts['arm']]
        tube(o,'arm','white',curve([*run,p-turn@Vector((depth/2+.01,0,0))]),opts.get('pipe',.018),12)
        if 'clamp' in opts:
            for z in opts['clamp']:
                c = min(run,key=lambda q: abs(q.z+o.start.z-z))
                t = Vector((c.x,c.y,z-o.start.z))
                q,way = face(o,support,t)
                o.beam('clamp','metal',q-way*.02,t+way*.02,.06,.09)
                straps(o,support,q.z,(-.03,.03))
        else:
            if 'brace' in opts:
                # Dark mount between the post and an upright pipe that stands off it.
                x,y,z = opts['brace']
                t = Vector((x,y,z-o.start.z))
                q,way = face(o,support,t)
                o.beam('brace','iron',q-way*.02,t+way*.03,.07,.1)
                straps(o,support,q.z,(-.03,.03))
            q,way = face(o,support,run[0])
            o.box('arm_foot','metal',q+way*.01,(.04,.06,.1),Matrix.Rotation(atan2(way.y,way.x),3,'Z'))
            straps(o,support,q.z,(-.03,.03))
    elif kind == 'dish':
        # Square flat antenna standing on its corner, with its radio behind and a short arm.
        q,way = face(o,support,p)
        side = opts['size']
        tip = turn@Matrix.Rotation(pi/4,3,'X')
        o.box('dish','white',p,(.03,side,side),tip)
        o.box('dish_radio','iron',p-turn@Vector((.045,0,0)),(.06,.11,.13),turn)
        o.rod('arm','iron',q-way*.02,p-turn@Vector((.05,0,0)),.018,n=12)
        o.box('arm_foot','iron',q+way*.008,(.03,.06,.1),Matrix.Rotation(atan2(way.y,way.x),3,'Z'))
        straps(o,support,p.z,(-.03,.03))
    elif kind == 'channel':
        # Pressed cable cover up the post.
        a,b = (Vector((x,y,z-o.start.z)) for x,y,z in opts['ends'])
        a,way = face(o,support,a)
        b,_ = face(o,support,b)
        run = (b-a).normalized()
        out = (way-run*way.dot(run)).normalized()
        wide,deep = opts['size']
        o.box('cover','zinc',(a+b)/2+out*(deep/2-.004),(deep,wide,(b-a).length),Matrix((out,run.cross(out),run)).transposed())
    elif kind == 'access_point':
        access_point(o,p,yaw,shaft,opts)
    elif kind == 'cameras':
        cameras(o,p,yaw,shaft,opts)
    elif kind == 'sight':
        sight(o,p,yaw,shaft)
    elif kind == 'sector_panel':
        sector_panel(o,p,yaw,shaft,opts)
    elif kind == 'whip':
        # Level arm from the column, small radio on its end and an upright whip antenna.
        x,y,z = opts['foot']
        root = Vector((x,y,z-o.start.z))
        bands(o,shaft,root.z,(-.04,.04))
        o.beam('arm','aluminium',root,(p.x,p.y,p.z-.04),.045,.045)
        o.box('radio','zinc',p,(.07,.085,.17),turn)
        o.post('antenna','trim',p.x,p.y,p.z+.085,opts['top']-o.start.z,.011,n=10)
        x,y,z = opts['cable']
        flex(o,p-Vector((0,0,.08)),Vector((x,y,z-o.start.z)),.05)
    elif kind == 'banner_arm':
        # Bare banner rod, clamped to the column.
        way = Vector((*p.xy.normalized(),0))
        half = shaft[0](p.z)
        bands(o,shaft,p.z,(-.037,.037))
        o.box('clamp','aluminium',way*(half+.02)+Vector((0,0,p.z)),(.05,.045,.13),Matrix.Rotation(atan2(way.y,way.x),3,'Z'))
        o.rod('banner_rod','aluminium',way*half+Vector((0,0,p.z)),p,.012,n=12)
        o.rod('cap','iron',p,p+way*.018,.016,n=12)
    elif kind == 'cross_tube':
        way = turn@Vector((opts['length']/2,0,0))
        o.rod('tube','iron',p-way,p+way,.03,n=16)
        o.beam('saddle','iron',(*opts.get('mount',(0,0)),p.z),p,.09,.07)
    elif kind == 'bundle':
        # Feeder cables that come together on the column.
        for k in range(10):
            a = k*pi/5
            r = shaft[0](p.z)+.014
            o.post('feeder','wire',p.x+r*cos(a),p.y+r*sin(a),p.z-opts['length']/2*(1-.12*(k%3)),p.z+opts['length']/2,.012,n=8)
    elif kind == 'box':
        depth,width,height = opts.get('size',(.17,.25,.33))
        if opts.get('bands'):
            bands(o,shaft,p.z,(-height*.3,height*.3))
        bracket(o,p,mount)
        shell = opts.get('mat','white')
        o.box('enclosure',shell,p,(depth,width,height),turn)
        o.box('cover',opts.get('mat','aluminium'),p+turn@Vector((depth/2+.005,0,0)),(.016,width+.01,height+.01),turn)
        if opts.get('loops'):
            # Spare cable hangs below in two turns and goes back to the pole.
            low = p-Vector((0,0,height/2))
            falls = opts['loops'] if isinstance(opts['loops'],list) else (.17,.24)
            for y,fall in zip((-width*.25,width*.12),falls):
                a = low+turn@Vector((0,y,0))
                back = Vector((a.x*.42,a.y*.42,a.z-.05))
                tube(o,'cable','wire',curve([a+Vector((0,0,.02)),a-Vector((0,0,fall*.6)),a.lerp(back,.35)-Vector((0,0,fall)),
                                             a.lerp(back,.8)-Vector((0,0,fall*.6)),back]),.0085)
        o.post('gland','iron',p.x,p.y,p.z-height/2-.065,p.z-height/2,.018,n=8)
    elif kind == 'cabinet':
        cabinet(o,p,yaw,shaft,opts)
    elif kind == 'service_box':
        # Equipment box strapped to the pole. Its cables leave below and bend back to the pole.
        depth,width,height = opts['size']
        lid = opts.get('lid',0)
        o.box('enclosure',opts.get('mat','white'),p-turn@Vector((lid/2,0,0)),(depth-lid,width,height),turn)
        if lid:
            # Deep plain lid behind a dark seal.
            o.box('seal','slate',p+turn@Vector((depth/2-lid,0,0)),(.008,width-.012,height-.012),turn)
            o.box('door',opts.get('mat','aluminium'),p+turn@Vector((depth/2-lid/2+.003,0,0)),(lid-.006,width+.008,height+.008),turn)
        else:
            o.box('door',opts.get('mat','aluminium'),p+turn@Vector((depth/2+.006,0,0)),(.012,width-.04,height-.04),turn)
        back = (p-turn@Vector((depth/2,0,0))).xy
        if 'ribs' in opts:
            # Cooling ribs on the back, level plates about 4 cm apart.
            n = round((height-.06)/.04)
            for k in range(n+1):
                z = p.z+(height-.06)*(k/n-.5)
                o.box('rib','iron',(*(p-turn@Vector((depth/2+opts['ribs']/2,0,0))).xy,z),(opts['ribs'],width*.84,.012),turn)
        for dz in (-height*.46,height*.46):
            # Bands around the pole, with a rail to the back of the box.
            if 'pole' in opts:
                side = opts['pole']+.008
                o.box('strap','aluminium',(0,0,p.z+dz),(side,side,.02))
            else:
                bands(o,shaft,p.z,(dz,),.02)
            o.beam('rail','metal',(0,0,p.z+dz),(*back,p.z+dz),.05,.03)
            if not lid:
                o.box('latch','iron',p+turn@Vector((depth/2+.016,width/2-.04,dz*.6)),(.012,.02,.04),turn)
        for y in (-.07,0,.07)[:opts.get('cables',3)]:
            a = p+turn@Vector((0,y,-height/2))
            if 'straight' in opts:
                # Heavy cables hang straight down to the ground.
                o.rod('cable','wire',a+Vector((0,0,.01)),(a.x*.97,a.y*.97,a.z-opts['straight']),.013,n=10)
                continue
            # Cables hang below the box in a shallow loop and return to the pole.
            foot = a.z-.03
            b = pole_face(shaft,foot,atan2(p.y,p.x)) if 'pole' not in opts else Vector((p.x*.42,p.y*.42,foot))
            run = [a+(b-a)*t-Vector((0,0,(.16+abs(y))*sin(pi*t)**.7)) for t in np.linspace(0,1,9)]
            for q,r in zip(run,run[1:]):
                o.rod('cable','wire',q,r,.008,n=8)
    elif kind == 'panel':
        depth,width,height = opts.get('size',(.16,.26,.57))
        bracket(o,p,mount)
        o.box('radio','white',p,(depth,width,height),turn)
        o.box('heatsink','aluminium',p-turn@Vector((depth/2+.015,0,0)),(.03,width*.8,height*.8),turn)
        low = Vector((*(p.xy*.35+Vector(mount)*.65),p.z-height/2-.45))
        for y in () if opts.get('bare') else (-.06,0,.06):
            o.rod('cable','wire',p+turn@Vector((0,y,-height/2)),low,.009,n=8)
    elif kind == 'camera':
        o.rod('standoff','metal',(*mount,p.z+.03),p+Vector((0,0,.03)),.02,n=10)
        camera(o,p+Vector((0,0,.03)),yaw,opts.get('scale',1.))
    elif kind == 'bullet':
        # Long white camera on a pole plate; p is the plate.
        axis = Vector((cos(yaw),sin(yaw),-.24)).normalized()
        side = turn@Vector((0,1,0))
        reach = opts.get('reach',.34)
        o.box('plate','white',p,(.05,.12,.13),turn)
        o.rod('standoff','white',(*mount,p.z),p,.03,n=12)
        o.rod('neck','white',p,p+axis*reach*.42,.026,n=12)
        o.post('knuckle','white',*(p+axis*reach*.42).xy,(p+axis*reach*.42).z-.035,(p+axis*reach*.42).z+.04,.036,n=14)
        a,b = p+axis*reach*.4+Vector((0,0,.02)),p+axis*reach+Vector((0,0,.02))
        o.rod('housing','white',a,b,.05,n=20)
        o.box('visor','white',(a+b)/2+axis*.02+Vector((0,0,.045)),(reach*.66,.09,.012),axis.to_track_quat('X','Z').to_matrix())
        o.rod('lens','iron',b,b+axis*.012,.043,n=20)
    elif kind == 'puck':
        # Rounded housing with its axis level.
        axis = turn@Vector((1,0,0))
        o.rod('housing','white',p-axis*.07,p+axis*.045,.068,n=24)
        o.rod('nose','white',p+axis*.045,p+axis*.075,.068,.048,24)
        o.rod('back','metal',p-axis*.095,p-axis*.07,.06,n=24)
        o.beam('mount','metal',(*mount,p.z),p-axis*.085,.05,.07)
    elif kind == 'coil':
        # Spare cable tied in two turns, or in a loose bundle of more.
        side = turn@Vector((0,1,0))
        turns = ((1,0),(.84,.02),(.93,-.016),(.74,.034),(.97,.036),(.86,-.03))[:opts.get('turns',2)]
        # Tape round the bundle at the top and at the bottom.
        far,low,high = min(s for _,s in turns),min(k for k,_ in turns),max(s for _,s in turns)
        for s in (-1,1):
            o.box('tape','wire',p+turn@Vector(((far+high)/2,0,0))+Vector((0,0,s*opts['radius']*(1+low)/2)),
                  (high-far+.018,.02,opts['radius']*(1-low)+.018),turn)
        for k,shift in turns:
            ring = [p+turn@Vector((shift,0,0))+opts['radius']*k*(side*cos(a)+Vector((0,0,sin(a)))) for a in np.linspace(0,2*pi,28,endpoint=False)]
            tube(o,'cable','wire',ring,.0065,closed=True)
        if 'tie' in opts:
            # Lead from the ring to the post or the box beside it.
            x,y,z = opts['tie']
            end = Vector((x,y,z-o.start.z))
            face_on = turn@Vector((1,0,0))
            near = end-p
            near = p+(near-face_on*near.dot(face_on)).normalized()*opts['radius']
            tube(o,'cable','wire',curve([near,near.lerp(end,.5)+Vector((0,0,.03)),end]),.0065)
    elif kind == 'cable':
        z = o.start.z
        tube(o,'cable','wire',curve([p,*[Vector((x,y,h-z)) for x,y,h in opts['path']]]),opts.get('radius',.009))
    elif kind == 'monitor':
        monitor(o,p,yaw,mount)
    elif kind == 'dome':
        top = p.z+.16
        o.rod('elbow','white',(*mount,top),(p.x,p.y,top),.026,n=12)
        o.post('drop','white',p.x,p.y,p.z+.09,top+.026,.028,n=12)
        dome(o,p.x,p.y,p.z,.09)
    elif kind == 'riser':
        # A pipe rises from its foot, turns over, and the dome hangs from the end.
        x,y,z = opts['foot']
        hook(o,Vector((x,y,z-o.start.z)),p,opts['top']-o.start.z,opts.get('radius',.09),opts.get('pipe',.028),opts)
    elif kind == 'radio':
        # Access point with upright antennas above and below.
        bracket(o,p,mount)
        o.box('access_point','white',p,(.09,.2,.24),turn)
        for y in (-.07,.07):
            q = p+turn@Vector((0,y,0))
            o.post('antenna','trim',q.x,q.y,q.z-.3,q.z+.3,.013,n=8)
    elif kind == 'tube':
        half = opts['length']/2
        o.post('antenna','trim',p.x,p.y,p.z-half,p.z+half,.03,n=12)
        bracket(o,p-Vector((0,0,half-.1)),mount)
    elif kind == 'pipe':
        half = opts['length']/2
        o.post('mast','zinc',p.x,p.y,p.z-half,p.z+half,.03,n=12)
        for z in opts.get('clamps',(p.z+o.start.z-half+.1,)):
            if out.length > .05:
                o.rod('standoff','metal',(*mount,z-o.start.z),(p.x,p.y,z-o.start.z),.022,n=8)
    elif kind == 'drum':
        r,half = opts.get('radius',.185),opts.get('height',.74)/2
        o.post('radome','white',p.x,p.y,p.z-half,p.z+half,r,n=28)
        o.post('cap','trim',p.x,p.y,p.z+half,p.z+half+.03,r,r*.7,28)
        o.post('neck','metal',p.x,p.y,p.z-half-opts.get('neck',.14),p.z-half,.07,n=16)
        if out.length > .07:
            o.rod('standoff','metal',(*mount,p.z-half-.07),(p.x,p.y,p.z-half-.07),.022,n=8)
    elif kind == 'flood':
        o.rod('arm','iron',(*mount,p.z-.17),(p.x,p.y,p.z-.17),.022,n=10)
        o.post('pivot','iron',p.x,p.y,p.z-.17,p.z,.022,n=10)
        o.box('lamp','iron',p,(.12,.3,.17),turn@Matrix.Rotation(.45,3,'Y'))
    else:
        raise ValueError(kind)


def pole_devices():
    for support,(x,y),parts in rows['pole_devices']:
        o = Instance('radio',(x,y,ground(x,y)))
        o.obj['support'] = support
        shaft = lamp_shaft(support)
        for kind,dx,dy,z,*opts in parts:
            # Brackets start at the axis of the post, which leans on timber poles.
            opts = {'mount':tuple(offset(support,z).xy),'support':support,**(opts[0] if opts else {})} if support in FEET else opts[0] if opts else {}
            o.path = device_group(kind,opts.get('class'))
            device(o,kind,Vector((dx,dy,z-o.start.z)),opts,shaft)
        o.finish()


def detector(o, seat, yaw, axis, end, fall, swing=None):
    """Detection camera on a white post above the arm, with its spare cable looped below the tip."""
    front = Vector((cos(yaw),sin(yaw),0))
    up = Vector((0,0,1))
    turn = Matrix.Rotation(atan2(axis.y,axis.x),3,'Z')
    o.box('saddle','white',seat+up*.036,(.17,.075,.03),turn)
    o.post('camera_post','white',seat.x,seat.y,seat.z+.04,seat.z+.165,.031,n=16)
    body = seat+up*.3
    detection_camera(o,body,yaw,seat.z+.16)
    # The spare cable leaves the back of the camera, crosses the pipe, turns once below it and enters the open end.
    lie = axis if swing is None else Vector((cos(direction(swing)),sin(direction(swing)),0))
    rear = body-front*.12-up*.03
    c = end-lie*(.02 if fall > .33 else .11)-front*.035-up*fall*.55
    wide,high = .155 if fall > .33 else .165,fall*.45
    turned = [c+lie*wide*cos(a)+up*high*sin(a) for a in np.linspace(pi*.93,pi*2.13,13)]
    path = [rear,rear-front*.04-up*.1,(rear-up*.1).lerp(turned[0],.6)-front*.02,*turned,end+axis*.05-up*fall*.13,end+axis*.004]
    tube(o,'camera_cable','wire',curve(path,5),.007)


def viewer(o, seat, yaw, c):
    """Large white camera housing, tipped down, on an elbow that reaches out from the pipe and turns up below it."""
    up = Vector((0,0,1))
    aim = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(.2,3,'Y')
    o.box('saddle','iron',seat,(.1,.1,.11))
    foot = Vector((*c.xy,seat.z-.01))
    tube(o,'camera_elbow','white',curve([seat,seat.lerp(foot,.5),seat.lerp(foot,.85)+up*.008,foot.lerp(c,.35),c-up*.06]),.024,14)
    o.rod('camera_body','aluminium',c-aim@Vector((.2,0,0)),c+aim@Vector((.2,0,0)),.075,n=20)
    o.box('camera_hood','white',c+aim@Vector((.02,0,.075)),(.48,.15,.018),aim)
    o.rod('camera_lens','iron',c+aim@Vector((.2,0,0)),c+aim@Vector((.215,0,0)),.062,n=20)


def equip(o, item, axis, tip, on_arm):
    """One device on a sensor arm. The second value is its distance from the tip, negative towards the pole."""
    kind,back,*more = item
    up = Vector((0,0,1))
    p = on_arm(back)
    turn = Matrix.Rotation(atan2(axis.y,axis.x),3,'Z')
    if kind == 'camera':
        detector(o,p,direction(more[0]),axis,tip,more[1],*more[2:])
    elif kind == 'coupling':
        o.rod('coupling','aluminium',p-axis*.018,p+axis*.018,.075,n=20)
        o.rod('coupling_bolt','metal',p-axis*.035+up*.055,p+axis*.035+up*.055,.01,n=8)
    elif kind == 'coil':
        tube(o,'cable','wire',[p-up*.1+.075*(axis*cos(a)+up*sin(a)) for a in np.linspace(0,2*pi,24,endpoint=False)],.007,closed=True)
        tube(o,'cable','wire',curve([p-up*.14+axis*.06,p.lerp(tip,.6)-up*.09,tip-up*.03,tip]),.007)
    elif kind == 'sensor':
        # Junction box round the tip with a small camera on top.
        o.box('sensor_box','aluminium',p,(.17,.13,.12),turn)
        o.post('camera_post','iron',p.x,p.y,p.z+.055,p.z+.15,.018,n=10)
        aim = Matrix.Rotation(direction(more[0]),3,'Z')@Matrix.Rotation(.2,3,'Y')
        c = p+up*.19
        o.rod('camera_body','iron',c-aim@Vector((.07,0,0)),c+aim@Vector((.09,0,0)),.045,n=16)
        o.box('camera_hood','white',c+aim@Vector((.01,0,.048)),(.2,.1,.012),aim)
        tube(o,'cable','wire',curve([p-axis*.05-up*.05,p-axis*.14-up*.13,p-axis*.3-up*.11,p-axis*.42-up*.03]),.007)
    elif kind == 'viewer':
        # The body's centre: distance from the tip, offset to the left of the arm, height above the pipe.
        along,left,high = more[1]
        viewer(o,p,direction(more[0]),on_arm(along)+Vector((-axis.y,axis.x,0))*left+up*high)
    elif kind == 'pod':
        # Clamp box with a sensor hanging below, turned down.
        aim = Matrix.Rotation(direction(more[0]),3,'Z')@Matrix.Rotation(.9,3,'Y')
        o.box('sensor_box','iron',p,(.15,.14,.14),turn)
        o.box('sensor','aluminium',p-up*.15+aim@Vector((.03,0,0)),(.2,.1,.1),aim)
    elif kind == 'panel':
        # Flat antenna facing out, with a second one below it turned to the ground.
        aim = Matrix.Rotation(direction(more[0]),3,'Z')
        out = aim@Vector((1,0,0))
        o.box('sensor_box','iron',p,(.15,.13,.13),turn)
        o.box('antenna','white',p+out*.12+up*.05,(.05,.3,.42),aim)
        o.box('antenna','white',p-out*.12-up*.11,(.05,.24,.24),aim@Matrix.Rotation(.8,3,'Y'))
    else:
        raise ValueError(kind)


def sensor_spars():
    """Arms of two pipes that close up at a bend; the upper one goes on almost level to the tip."""
    gap,tail = .066,.45
    for support,x,y,bearing,upper,lower,(knee,knee_z),(reach,tip_z),items in rows['sensor_spars']:
        o = Instance('sensor_spar',(x,y,ground(x,y)))
        o.obj['support'] = support
        yaw = direction(bearing)
        axis = Vector((cos(yaw),sin(yaw),0))
        turn = Matrix.Rotation(yaw,3,'Z')
        # Reaches count from the listed position; on a leaning post the root moves with the axis.
        lean = offset(support,(upper+lower)/2)
        root_r = lean.dot(axis)+.1
        def at(r,z):
            return axis*r+Vector((0,0,z-o.start.z))
        bend,tip = at(knee,knee_z),at(reach,tip_z)
        under = bend-Vector((0,0,gap))
        level = (tip-bend).normalized()
        for z,end,far in ((upper,bend,tip),(lower,under,under+level*tail)):
            # One bent pipe with a short radius at the bend.
            root = at(root_r,z)
            d = (end-root).normalized()
            pipe = [root,end-d*.16,end-d*.075-Vector((0,0,.004)),end-Vector((0,0,.009)),end+level*.075-Vector((0,0,.004)),end+level*.16,far]
            tube(o,'spar','zinc',pipe,.03,14)
            for dz in (-.09,.07):
                o.post('clamp','aluminium',*lean.xy,z-o.start.z+dz-.012,z-o.start.z+dz+.012,.121,n=24)
                o.rod('clamp_bolt','metal',at(root_r-.08,z)+Vector((-axis.y,axis.x,0))*.1+Vector((0,0,dz)),
                      at(root_r+.12,z)+Vector((-axis.y,axis.x,0))*.1+Vector((0,0,dz)),.009,n=8)
                o.rod('clamp_bolt','metal',at(root_r-.08,z)-Vector((-axis.y,axis.x,0))*.1+Vector((0,0,dz)),
                      at(root_r+.12,z)-Vector((-axis.y,axis.x,0))*.1+Vector((0,0,dz)),.009,n=8)
            o.box('bracket','metal',at(root_r+.05,z),(.06,.24,.2),turn)
        high,low = at(0,upper).lerp(bend,.47),at(0,lower).lerp(under,.47)
        o.rod('web','zinc',high,low,.018,n=10)
        o.rod('web','zinc',bend+level*.26,under+level*.26,.018,n=10)
        def on_arm(back):
            r = reach+back
            return bend.lerp(tip,(r-knee)/(reach-knee)) if r >= knee else at(0,upper).lerp(bend,r/knee)
        for item in items:
            o.path = device_group('detector' if item[0]=='camera' else item[0])
            equip(o,item,axis,tip,on_arm)
        o.finish()


def radios():
    pole_devices()
    sensor_spars()
