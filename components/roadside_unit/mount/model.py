"""Radios, cameras and sensors hung on existing poles. Dimensions in metres."""
import json
from components.lighting.pole.model import TIMBER, column_top, follow, half_width, plumb
from components.roadside_unit.edge_device import strapped
from components.traffic_control.signal.support.axis import FEET, offset, radius, timber
from components.traffic_control.signal.wire.model import curve, tube
from mcity.blender.parts import Instance, Matrix, Vector, atan2, cos, device_group, direction, ground, np, pi, placements, sin, site

rows = json.loads((placements/'devices.json').read_text())


def bracket(o, p, mount=(0,0), mat='metal'):
    """Two short standoffs from the pole or mast axis to the back of a device."""
    foot = Vector((*mount,p.z))
    if (p-foot).length > .01:
        for dz in (-.07,.07):
            o.rod('standoff',mat,foot+Vector((0,0,dz)),p+Vector((0,0,dz)),.017,n=8)


def loft(o, label, mat, p, turn, rings, n=4):
    """Closed solid along the x axis of the turn, through rounded rectangles: x, width, height, corner radius and lift."""
    pts = []
    for x,width,height,r,*lift in rings:
        r = min(r,width/2-.0005,height/2-.0005)
        for k in range(4):
            y,z = (width/2-r)*(1 if k in (0,3) else -1),(height/2-r)*(1 if k < 2 else -1)
            for j in range(n+1):
                a = (k+j/n)*pi/2
                pts.append(p+turn@Vector((x,y+r*cos(a),z+r*sin(a)+(lift[0] if lift else 0))))
    m = 4*(n+1)
    last = m*(len(rings)-1)
    o.smooth.add(label)
    o.add(label,mat,pts,[tuple(reversed(range(m))),tuple(range(last,last+m)),
          *[(i+j,i+(j+1)%m,i+m+(j+1)%m,i+m+j) for i in range(0,last,m) for j in range(m)]])


def bowl(o, label, mat, c, r, down, n=24):
    """Half ball that hangs below c; down is its depth."""
    rows = [(cos(a),sin(a)) for a in np.linspace(0,.47*pi,6)]
    pts = [c+Vector((r*k*cos(t),r*k*sin(t),-down*h)) for k,h in rows for t in np.linspace(0,2*pi,n,endpoint=False)]
    last = n*(len(rows)-1)
    o.smooth.add(label)
    o.add(label,mat,pts,[tuple(range(n)),tuple(reversed(range(last,last+n))),
          *[(i+j,i+n+j,i+n+(j+1)%n,i+(j+1)%n) for i in range(0,last,n) for j in range(n)]])


def camera(o, p, yaw, scale=1.):
    axis = Vector((cos(yaw),sin(yaw),-.22)).normalized()*scale
    up = Vector((0,0,.02*scale))
    o.rod('housing','aluminium',p-axis*.13,p+axis*.15,.052*scale,n=16)
    o.rod('sunshade','white',p-axis*.10+up,p+axis*.19+up,.058*scale,n=16)
    o.rod('lens','iron',p+axis*.15,p+axis*.195,.041*scale,n=16)


def detection_camera(o, body, yaw, foot, lean=None):
    """Traffic camera under an arched white hood, tipped down, with a flat radar box hung below its front.

    body is the middle of the hood's axis; the white swivel stands at foot, a point below it. Sizes were read in
    photos of the units on the sensor arms and beside the signal posts, 7 to 12 m away.
    """
    aim = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(.3,3,'Y')
    if lean is not None:
        aim = lean@aim
    at = lambda x,y,z: body+aim@Vector((x,y,z))
    r,skirt = .058,-.028
    arch = [(r,skirt),*[(r*cos(a),r*sin(a)) for a in np.linspace(0,pi,13)],(-r,skirt)]
    n = len(arch)
    o.smooth.update(('camera_hood','camera_barrel'))
    # Folded sheet, 4 mm thick, open below and at both ends. The top reaches further forward than the sides.
    inner = [(y*(r-.004)/r,z if z < 0 else z*(r-.004)/r) for y,z in arch]
    slant = lambda z: (z-skirt)/(r-skirt)
    pts = [at(x+k*slant(z),y,z) for x,k in ((-.12,.02),(.078,.05)) for y,z in (*arch,*reversed(inner))]
    m = 2*n
    o.add('camera_hood','white',pts,[*[(j,(j+1)%m,(j+1)%m+m,j+m) for j in range(m)],
          *[(m-1-j,m-2-j,j+1,j) for j in range(n-1)],*[(j+m,j+1+m,m-2-j+m,m-1-j+m) for j in range(n-1)]])
    o.rod('camera_barrel','iron',at(-.105,0,-.003),at(.118,0,-.003),.051,n=24)
    o.rod('camera_rim','slate',at(.118,0,-.003),at(.123,0,-.003),.046,.04,24)
    o.rod('camera_lens','window',at(.1235,0,-.003),at(.1245,0,-.003),.034,n=20)
    o.box('camera_body','iron',at(-.005,0,-.08),(.11,.075,.08),aim)
    loft(o,'radar_box','slate',at(.085,0,-.112),aim,[(-.02,.094,.106,.008),(.014,.1,.112,.01),(.02,.092,.104,.01)])
    o.box('radar_arm','iron',at(.045,0,-.095),(.045,.045,.035),aim)
    o.rod('camera_swivel','white',foot,at(-.005,0,-.118),.029,.036,16)
    # Plugs at the rear and the short lead between the camera and the radar.
    o.rod('camera_plug','iron',at(-.045,0,-.11),at(-.095,0,-.145),.014,n=10)
    o.rod('camera_plug','iron',at(-.1,.004,-.13),at(-.115,.004,-.2),.02,.015,12)
    tube(o,'camera_lead','wire',curve([at(-.1,.012,-.02),at(-.135,.014,-.05),at(-.135,.014,-.1),at(-.105,.01,-.135)]),.005)


def monitor(o, p, yaw, mount):
    """Traffic camera on a white pipe that turns up at its end, with a loop of cable below."""
    foot = Vector((*mount,p.z-.265))
    out = Vector((*(p-foot).xy,0)).normalized()
    turn = Matrix.Rotation(atan2(out.y,out.x),3,'Z')
    o.box('plate','white',foot+out*.13+Vector((0,0,.05)),(.03,.07,.3),turn)
    tube(o,'arm','white',curve([foot+out*.1,foot.lerp(p-Vector((0,0,.265)),.5),p-out*.11-Vector((0,0,.262)),
                                p-out*.03-Vector((0,0,.235)),p-Vector((0,0,.165))]),.024,14)
    detection_camera(o,p,yaw,p-Vector((0,0,.17)))
    rear = p-Vector((cos(yaw),sin(yaw),0))*.1-Vector((0,0,.11))
    end = foot.lerp(p,.45)-Vector((0,0,.02))
    tube(o,'cable','wire',curve([rear,rear.lerp(end,.35)-Vector((0,0,.2)),rear.lerp(end,.75)-Vector((0,0,.2)),end-Vector((0,0,.06))]),.007)


def dome(o, x, y, z, r):
    """Shade over a white bowl; z is the middle. The stem ends .24 of the shade's size above it."""
    if r > .15:
        # Wide one: a white cone on a flat dark brim, and a shallow bowl that is set back below it.
        o.post('stem','white',x,y,z+.1,z+.24*r/.2,.034,n=20)
        for a,b,c,d in ((.03,.055,.115,.085),(.055,.085,.085,.055),(.085,.115,.055,.036)):
            o.post('cone','white',x,y,z+a,z+b,c,d,32)
        o.post('brim','slate',x,y,z-.012,z+.012,r,n=40)
        o.post('brim','slate',x,y,z+.012,z+.034,r*.985,.1,40)
        for a,b,c,d in ((-.012,-.045,.8,.74),(-.045,-.075,.74,.58),(-.075,-.092,.58,.34)):
            o.post('bowl','white',x,y,z+b,z+a,r*d,r*c,40)
        return
    o.post('stem','white',x,y,z+.09*r/.2,z+.24*r/.2,.03,n=12)
    o.post('shade','slate' if r > .15 else 'white',x,y,z-.02,z+.1*r/.2,r,r*.35,24)
    o.post('bowl','white',x,y,z-.11*r/.2,z-.02,r*.4,r*.85,24)


def bell(o, x, y, z, top):
    """Slim white bell with a dark open mouth; z is its rim. It hangs from the arm at the height `top`."""
    h = top-z
    outline = ((0,.03),(.2,.045),(.5,.068),(.72,.083),(.84,.093))
    for (a,r),(b,q) in zip(outline,outline[1:]):
        o.post('bell','white',x,y,top-b*h,top-a*h,q,r,28)
    o.post('mouth','slate',x,y,z,top-.84*h,.1,.096,28)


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


def turret(o, p, yaw, support, mount=(0,0), heights=(-.035,.035)):
    """Dome camera: a white drum at the end of a wall arm, with a small dark dome below its outer half.

    The post it hangs on gives the direction of the arm; the dome looks along the yaw.
    """
    if support in FEET:
        q,way = face(o,support,p)
        straps(o,support,p.z,heights)
    else:
        way = Vector((*(p.xy-Vector(mount)),0)).normalized()
        q = Vector((*mount,p.z))
    turn = Matrix.Rotation(atan2(way.y,way.x),3,'Z')
    reach = (p-q).dot(way)
    loft(o,'arm','white',q,turn,[(-.012,.1,.107,.012,-.03),(.012,.1,.107,.012,-.03),(.02,.092,.099,.014,-.028),(reach*.35,.098,.1,.016,-.02),(reach*.65,.11,.092,.016,-.007),(reach,.126,.08,.018,.003)])
    o.smooth.add('housing')
    for z0,z1,r0,r1 in ((-.036,-.03,.06,.065),(-.03,.034,.065,.065),(.034,.043,.065,.057),(.043,.046,.057,.046)):
        o.post('housing','white',p.x,p.y,p.z+z0,p.z+z1,r0,r1,28)
    look = Vector((cos(yaw),sin(yaw),0))
    bowl(o,'dome','iron',p+look*.012-Vector((0,0,.034)),.043,.044)


def small_camera(o, p, yaw, support, opts):
    """White box with a dark square front, on a white arm and a tall plate that two straps hold to the post."""
    q,way = face(o,support,p)
    turn = Matrix.Rotation(atan2(way.y,way.x),3,'Z')
    aim = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(.12,3,'Y')
    o.box('plate','white',q+way*.012,(.036,.075,.23),turn)
    straps(o,support,q.z,(-.075,.075))
    knee = Vector((p.x,p.y,q.z))-way*.03
    o.rod('arm','white',q+way*.02,knee,.022,n=16)
    o.rod('knuckle','white',knee-way*.03,knee+way*.035,.034,n=16)
    depth,width,height = opts.get('size',(.12,.115,.12))
    # The front stands off as a slab; its size and lift against the body differ between the two makes.
    thick,wide,tall,lift = opts.get('front',(.03,width-.003,height*.84,height*.09))
    loft(o,'body','white',p-aim@Vector((thick/2,0,0)),aim,[(-depth/2,width*.86,height*.86,.014),(-depth/2+.012,width,height,.016),(depth/2-thick/2,width,height,.012)])
    loft(o,'front','slate',p+aim@Vector((depth/2-thick/2,0,lift)),aim,[(-thick/2,wide,tall,.006),(thick/2-.004,wide,tall,.006),(thick/2,wide-.008,tall-.008,.005)])
    # Thin cable: out of the body, down in a narrow loop, and into the plate.
    fall,wide = opts.get('loop',(.3,.055))
    fall,wide = fall*1.1,wide*1.3
    # The loop hangs across the arm, or in the direction swing.
    a = direction(opts['swing']) if 'swing' in opts else atan2(way.x,-way.y)
    side = Vector((cos(a),sin(a),0))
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


def rounded(corners, radius):
    """Line through the corners, each of them replaced by an arc."""
    path = [corners[0]]
    for a,b,c in zip(corners,corners[1:],corners[2:]):
        u,v = (a-b).normalized(),(c-b).normalized()
        half = u.angle(v)/2
        cut = radius/np.tan(half)
        mid = b+(u+v).normalized()*float(radius/np.sin(half))
        side,turn = b+u*cut-mid,pi-2*half
        axis = u.cross(v)
        path += [mid+Matrix.Rotation(-turn*k/6,3,axis)@side for k in range(7)]
    return [*path,corners[-1]]


def hook(o, foot, p, top, r, pipe, opts):
    """White pipe that turns over in round bends and carries a dome at its end. It may lean from its foot to its head.

    bends: measured corners of a pipe that rises, slopes and runs level. bell: how far the arm of a hanging bell runs past it."""
    if 'bends' in opts:
        path = rounded([foot,*[Vector((x,y,z-o.start.z)) for x,y,z in opts['bends']],Vector((p.x,p.y,p.z+.1))],.07)
        tube(o,'riser','trim',path,pipe,16)
        dome(o,p.x,p.y,p.z,r)
        return
    head = Vector((*opts.get('head',foot.xy),0))
    reach = Vector((p.x-head.x,p.y-head.y,0))
    way,span = reach.normalized(),reach.length
    neck = p.z+.24*r/.2
    b = min(span/2,.2,top-foot.z)
    knee = Vector((head.x,head.y,top-b))
    arc = [foot,foot.lerp(knee,.5)]
    arc += [knee+way*b*(1-cos(a))+Vector((0,0,b*sin(a))) for a in np.linspace(0,pi/2,8)]
    if 'bell' in opts:
        # The level arm runs a little past the bell and ends in a black cap.
        end = Vector((p.x,p.y,top))+way*opts['bell']
        tube(o,'riser','trim',[*arc,end],pipe,16)
        o.rod('cap','iron',end-way*.012,end+way*.03,pipe+.012,n=20)
        bell(o,p.x,p.y,p.z,top)
        saddle(o,foot,knee,pipe,opts)
        return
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
    saddle(o,foot,knee,pipe,opts)


def saddle(o, foot, knee, pipe, opts):
    """Joins a pipe that stands beside a mast arm to the axis of the arm."""
    if 'seat' in opts:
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
    top = column_top(i)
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
    """Bullet camera with its hood; p is the middle of the housing. It ends in a short dark nose."""
    turn = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(pitch,3,'Y')
    axis = turn@Vector((1,0,0))
    o.rod('housing','aluminium',p-axis*.08,p+axis*.065,.032,n=20)
    o.box('hood','white',p+turn@Vector((-.003,0,.011)),(.15,.07,.052),turn)
    o.rod('nose','iron',p+axis*.065,p+axis*.09,.033,n=20)
    o.rod('lens','window',p+axis*.0905,p+axis*.0915,.024,n=20)
    return p-axis*.08


def access_point(o, p, yaw, shaft, opts):
    """Grey outdoor access point on two bands. p is the middle of its body.

    A front cover hangs 5.5 cm lower than the body behind it, so the underside is an open arch between the cover and the bracket.
    All sizes are fitted to the outlines of 17 of them in 286 photos of both drives, at half of the contrast against the sky;
    the columns, 11.9 cm wide, come out right in the same fit.
    """
    turn = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(-opts.get('tilt',5)*pi/180,3,'Y')
    at = lambda x,y,z: p+turn@Vector((x,y,z))
    bands(o,shaft,p.z,(-.065,.065),.011)
    skin = p.xy.normalized()*shaft[0](p.z)
    loft(o,'access_point','cast_grey',p,turn,[(-.0605,.116,.158,.02,.004),(-.05,.132,.184,.022,.003),(.004,.135,.188,.022,.003)])
    loft(o,'cover','cast_grey',p,turn,[(0,.141,.192,.022,.001),(.006,.149,.199,.024),(.024,.149,.201,.024,-.001),(.031,.149,.249,.024,-.025),
                                        (.049,.149,.255,.026,-.028),(.057,.140,.246,.025,-.028),(.0605,.122,.228,.02,-.028)])
    # The underside with its connectors is dark.
    o.box('underside','iron',at(-.012,0,-.0945),(.066,.112,.007),turn)
    for dz,r in ((-.074,.016),(.066,.011)):
        o.beam('bracket','iron',(*skin*.8,p.z+dz),(*at(-.056,0,dz).xy,at(-.056,0,dz).z),.05,2*r)
    # Round joint of the bracket at the lower rear edge and the cable gland behind the cover.
    o.rod('joint','iron',at(-.074,-.04,-.09),at(-.074,.04,-.09),.02,n=16)
    side = opts.get('gland',.045)
    o.rod('gland','iron',at(.008,side,-.095),at(.008,side,-.128),.012,n=10)
    if 'cable' in opts:
        x,y,z = opts['cable']
        flex(o,at(.008,side,-.123),Vector((x,y,z-o.start.z)),.03,'aluminium',.003,Vector((*p.xy.normalized()*.03,0)))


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
    o.box('body','iron',p-Vector((0,0,.008)),(.21,.115,.07),turn)
    o.box('visor','iron',p+turn@Vector((.012,0,.033)),(.26,.13,.012),turn)
    o.box('window','window',p+turn@Vector((.107,0,-.008)),(.006,.095,.056),turn)


def sector_panel(o, p, yaw, shaft, opts):
    """Antenna panel in three shells on arms that taper towards it, with two thin leads that hang to the column."""
    depth,width,height = opts['size']
    turn = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(opts.get('tilt',0)*pi/180,3,'Y')
    at = lambda x,y,z: p+turn@Vector((x,y,z))
    place = lambda q: Vector((q[0],q[1],q[2]-o.start.z))
    # The shells meet at narrow seams, behind which the core shows.
    o.box('core','radio_grey',p,(depth-.012,width-.012,height-.012),turn)
    seams = [-.5,*opts.get('seams',(-.25,.17)),.5]
    for low,high in zip(seams,seams[1:]):
        lo,hi = low*height+(.0025 if low > -.5 else 0),high*height-(.0025 if high < .5 else 0)
        o.box('radio_panel','trim',at(0,0,(lo+hi)/2),(depth,width,hi-lo),turn)
    o.box('foot','iron',at(0,0,-height/2-.004),(depth*.8,width*.86,.012),turn)
    if 'back' in opts:
        # Dark steel back that carries the shells.
        o.box('back',opts['back'],at(-depth/2-.012,0,0),(.024,width+.004,height*.98),turn)
    for root,end,deep in opts['arms']:
        a,b = place(root),place(end)
        way = (b-a).normalized()
        frame = way.to_track_quat('X','Z').to_matrix()
        reach = (b-a).length
        loft(o,'arm','iron',a,frame,[(0,.06,deep,.012),(reach*.55,.055,deep*.72,.012),(reach,.05,min(deep*.45,.07),.012)])
        # Knuckle between the arm and the rail on the back of the panel.
        o.rod('knuckle','iron',b-turn@Vector((0,.045,0)),b+turn@Vector((0,.045,0)),.026,n=14)
        rail = turn.transposed()@(b-p)
        o.box('rail','iron',at(-depth/2-.012,0,rail.z),(.028,.07,.13),turn)
        o.beam('clevis','iron',b,at(-depth/2-.01,0,rail.z),.04,.05)
    for y,drop,z in ((-width*.27,.15,opts.get('leads',(11.93,12.05))[0]),(width*.27,.055,opts.get('leads',(11.93,12.05))[1])):
        a = at(.01,y,-height/2)
        o.rod('gland','iron',a,a-Vector((0,0,.035)),.012,n=10)
        end = Vector((0,0,z-o.start.z))
        way = Vector((*(a.xy-end.xy).normalized(),0))
        end += way*(shaft[0](end.z)+.01)
        gap = a-end
        low = a.z-.035-drop
        run = [a-Vector((0,0,.03)),a-way*.012-Vector((0,0,.035+drop*.45)),end+Vector((*gap.xy*.62,low+.006-end.z)),end+Vector((*gap.xy*.33,(low-end.z)*.75)),end]
        tube(o,'cable','wire',curve(run,6),.0045,6)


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


def cabinet_shell(o, p, turn, size, mat='box_white', plugs=0, hinges=()):
    """Cream plastic cabinet; the lid faces along x.

    Seen from the front it has hinges on the left and two latches on the right, a raised square on each side and
    black cable boots on top. With `plugs` (their number, or their heights against the middle) the latches sit on the left,
    beside a column of black cable plugs. `hinges` are the heights of two large hinges on the right side.
    Returns the x of the middle of its body.
    """
    depth,width,height = size
    at = lambda x,y,z: p+turn@Vector((x,y,z))
    front,rim = depth/2,depth/2-.03
    side = -1 if plugs else 1
    small = width < .3
    body = rim-.026
    o.box('enclosure',mat,at((body-depth/2)/2,0,0),(body+depth/2,width-.014,height-.012),turn)
    o.box('collar',mat,at(rim-.014,0,0),(.026,width,height),turn)
    tapered(o,'lid',mat,p,turn,rim+.001,front,width,height,.009)
    pad = .068 if small else .1
    middle = (body-depth/2)/2+.004
    for s in (1,) if plugs else (-1,1):
        o.box('side_square',mat,at(middle,s*(width/2-.004),0),(pad*.94,.014,pad),turn)
    for z in (-height*.26,height*.26):
        o.box('latch',mat,at(rim-.022,side*(width/2+.007),z),(.078,.014,.032),turn)
        o.box('latch_joint','slate',at(rim-.03,side*(width/2+.012),z),(.003,.006,.032),turn)
    o.box('hasp','aluminium',at(rim,side*(width/2+.004),0),(.018,.01,.02),turn)
    n = 9
    for k in range(n):
        o.box('hinge',mat,at(rim-.002,-side*(width/2+.0005),(height-.04)*(k/(n-1)-.5)),(.024,.005,.02),turn)
    for z in hinges:
        o.box('hinge',mat,at(rim-.016,-side*(width/2+.01),z),(.034,.022,.044),turn)
        o.box('hinge_pin','slate',at(rim+.003,-side*(width/2+.01),z),(.006,.014,.05),turn)
    # Each plug is the boot of a cable and its first stiff centimetres.
    for z in plugs if isinstance(plugs,list) else [height*((.29-k*.15) if small else (.2625-k*.19)) for k in range(plugs)]:
        tube(o,'cable_plug','rubber',[at(middle-.02,-width/2+.01,z),at(middle-.02,-width/2-.032,z),at(middle-.02,-width/2-.034,z),at(middle-.02,-width/2-.066,z)],[.0125,.0125,.009,.009])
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
    return middle


def post_cabinet(o, p, yaw, support, opts):
    """The same cabinet on a dark plate that two steel straps hold to a signal post, with its cables looped below."""
    depth,width,height = size = opts['size']
    turn = Matrix.Rotation(yaw,3,'Z')
    at = lambda x,y,z: p+turn@Vector((x,y,z))
    middle = cabinet_shell(o,p,turn,size,'cabinet_cream',opts.get('plugs',0),opts.get('hinges',(.27*height,-.34*height) if 'plugs' in opts else ()))
    # Sticker at the lower right of the lid, a pale field and a larger orange one; or a small blue sign at its lower left.
    signs = {'orange':(('pale_yellow',.04,-.405,.045,.028),('warning_yellow',.28,-.385,.072,.05)),'blue':(('zinc',-.375,-.305,.042,.026),)}
    for mat,y,z,wide,high in signs.get(opts.get('label'),()):
        loft(o,'label',mat,at(depth/2,width*y,height*z),turn,[(-.002,wide,high,.01),(.001,wide,high,.01)])
    q,_ = face(o,support,p)
    o.box('plate','iron',at(-depth/2-.012,0,0),(.018,width*.9,height*.96),turn)
    o.beam('plate_mount','iron',q-(p-q).normalized()*.03,at(-depth/2-.012,0,0),.09,height*.8)
    straps(o,support,p.z,opts.get('straps',(-height*.33,height*.33)))
    # Two black glands across the bottom. Cables leave there and swing back to the post.
    low = at(middle,0,-height/2)
    for y in (-.066,.088):
        q = at(middle-.02,y,-height/2)
        o.post('gland','rubber',q.x,q.y,q.z-.026,q.z+.005,.011,n=12)
    if opts.get('loops'):
        for y,fall in ((-.066,.13),(.088,.08)):
            a = at(middle-.02,y,-height/2-.02)
            end,out = face(o,support,at(-depth/2-.05,y*.5,-height/2-.05))
            tube(o,'cable','wire',curve([a,a-Vector((0,0,fall*.65)),a.lerp(end,.45)-Vector((0,0,fall)),a.lerp(end,.85)-Vector((0,0,fall*.6)),end+out*.004]),.0045)


def cabinet(o, p, yaw, shaft, opts):
    """Cream plastic cabinet strapped to a lamp column on a slotted plate; the cables of its gland enter the column."""
    depth,width,height = opts['size']
    turn = Matrix.Rotation(yaw,3,'Z')
    at = lambda x,y,z: p+turn@Vector((x,y,z))
    middle = cabinet_shell(o,p,turn,opts['size'])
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
        turret(o,p,yaw,support,mount,opts.get('straps',(-.035,.035)))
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
        q,way = face(o,support,Vector((p.x,p.y,p.z-.125)))
        foot = Vector((p.x,p.y,q.z))
        o.box('plate','white',q+way*.012,(.036,.075,.13),Matrix.Rotation(atan2(way.y,way.x),3,'Z'))
        straps(o,support,q.z,(-.045,.045))
        tube(o,'arm','white',curve([q+way*.02,q.lerp(foot,.6)+Vector((0,0,.008)),foot-way*.03+Vector((0,0,.022)),foot+Vector((0,0,.055))]),.019,14)
        o.post('body','white',p.x,p.y,p.z-.09,p.z-.037,.03,.05,24)
        o.post('window','iron',p.x,p.y,p.z-.037,p.z+.025,.05,n=24)
        o.post('cap','white',p.x,p.y,p.z+.025,p.z+.05,.053,.045,24)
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
        # Tube across the column: from the listed end to the other, clamped where it passes.
        q = Vector(opts['end'])-Vector((0,0,o.start.z))
        way = (q-p).normalized()
        o.rod('tube','iron',p,q,opts.get('radius',.028),n=16)
        for e,s in ((p,-1),(q,1)):
            o.rod('tube_cap','iron',e,e+way*s*.006,.031,n=16)
        middle = (p+q)/2
        o.beam('saddle','iron',middle-way*.05,middle+way*.05,shaft[0](p.z)*1.7,.08)
    elif kind == 'bundle':
        # Feeders spread from the column below the arms and close on it further down.
        low,high = (z-o.start.z for z in opts['ends'])
        first,last = opts['sector']
        for k in range(opts.get('count',11)):
            b = direction(first+(last-first)*k/(opts.get('count',11)-1))
            way = Vector((cos(b),sin(b),0))
            wide = opts['spread']-.012*(k%2)
            foot = shaft[0](low)+.013
            run = [way*(foot+(wide-foot)*u)+Vector((0,0,low+(high-low)*t)) for t,u in ((0,0),(.25,.25),(.6,.85),(1,1))]
            tube(o,'feeder','wire',curve(run,5),.015,8)
    elif kind == 'loops':
        # Loose thin leads, each a smooth line through its points.
        for r,mat,run in opts['runs']:
            tube(o,'cable',mat,curve([Vector((x,y,z-o.start.z)) for x,y,z in run]),r,8)
    elif kind == 'stand_pipe':
        # Leaning pipe beside the column, held by short clamps.
        q = Vector(opts['end'])-Vector((0,0,o.start.z))
        o.rod('mast','zinc',p,q,.025,n=16)
        for z in opts['clamps']:
            c = p+(q-p)*((z-o.start.z-p.z)/(q.z-p.z))
            way = Vector((*c.xy.normalized(),0))
            o.beam('clamp','iron',way*shaft[0](c.z)*.8+Vector((0,0,c.z)),c+way*.02,.06,.05)
    elif kind == 'plate':
        # Thin cover plate held off the column by two short brackets.
        depth,width,height = opts['size']
        o.box('plate','trim',p,(depth,width,height),turn)
        o.box('hem','radio_grey',p+turn@Vector((0,0,height/2+.004)),(depth+.006,width,.014),turn)
        o.rod('screw','iron',p+turn@Vector((depth/2,0,height*.24)),p+turn@Vector((depth/2+.003,0,height*.24)),.012,n=12)
        for z in (-height*.42,height*.4):
            root = pole_face(shaft,p.z+z,yaw)
            o.beam('bracket','iron',root-turn@Vector((.02,0,0)),p+turn@Vector((-depth/2,0,z)),.05,.028)
    elif kind == 'box':
        depth,width,height = opts.get('size',(.17,.25,.33))
        if opts.get('bands'):
            bands(o,shaft,p.z,opts['bands'] if isinstance(opts['bands'],list) else (-height*.3,height*.3))
        bracket(o,p,mount)
        if 'back' in opts:
            # Dark mounting plate between the column and the box, seen above it; lowest and highest edge against the centre.
            low,high = opts['back']
            o.box('back_plate','iron',p-turn@Vector((depth/2+.014,0,0))+Vector((0,0,(low+high)/2)),(.028,.06,high-low),turn)
        if 'straps' in opts:
            straps(o,support,p.z,opts['straps'])
        shell = opts.get('mat','white')
        if opts.get('round'):
            loft(o,'housing',shell,p,turn,[(-depth/2,width*.9,height*.92,.03),(-depth/2+.012,width,height,.035),(depth/2-.03,width,height,.035),(depth/2-.008,width*.9,height*.93,.035),(depth/2,width*.75,height*.85,.03)])
            o.box('foot','iron',p-Vector((0,0,height/2+.012)),(depth*.6,width*.7,.034),turn)
        else:
            o.box('enclosure',shell,p,(depth,width,height),turn)
            o.box('cover',opts.get('mat','aluminium'),p+turn@Vector((depth/2+.005,0,0)),(.016,width+.01,height+.01),turn)
            for y,length,r in opts.get('antennas',()):
                # Upright antennas on the lid, each with its place to the left of the middle, length and radius.
                q = p+turn@Vector((0,y,height/2))
                o.post('antenna',shell,q.x,q.y,q.z-.01,q.z+length,r,r*.92,12)
            if opts.get('latch'):
                o.box('latch','slate',p+turn@Vector((depth*.12,width/2+.005,-height*.02)),(.03,.012,.018),turn)
            if opts.get('slot'):
                o.box('slot','iron',p+turn@Vector((depth/2+.013,0,height*.37)),(.002,.05,.012),turn)
            for h in opts.get('windows',()):
                # Dark square windows on both sides, at these heights against the centre.
                for side in (-1,1):
                    o.box('window','iron',p+turn@Vector((.008,side*(width/2+.001),h)),(.095,.004,.113),turn)
        if opts.get('loops'):
            # Spare cable hangs below in two turns and goes back to the pole.
            low = p-Vector((0,0,height/2))
            falls = opts['loops'] if isinstance(opts['loops'],list) else (.17,.24)
            for y,fall in zip((-width*.25,width*.12),falls):
                a = low+turn@Vector((0,y,0))
                back = Vector((a.x*.42,a.y*.42,a.z-.05))
                tube(o,'cable','wire',curve([a+Vector((0,0,.02)),a-Vector((0,0,fall*.6)),a.lerp(back,.35)-Vector((0,0,fall)),
                                             a.lerp(back,.8)-Vector((0,0,fall*.6)),back]),.0085)
        if 'leads' in opts:
            # Thin leads from the bottom, through further points down the post.
            for k,run in enumerate(opts['leads']):
                a = p+turn@Vector((0,(k-(len(opts['leads'])-1)/2)*.05,-height/2))
                tube(o,'cable',('wire','navy')[k%2],curve([a,*[Vector((x,y,z-o.start.z)) for x,y,z in run]]),
                     opts.get('lead_radii',(.0055,.0055))[k])
        else:
            for y in opts.get('glands',(0,)):
                q = p+turn@Vector((0,y,-height/2))
                o.post('gland','iron',q.x,q.y,q.z-.045 if 'glands' in opts else q.z-.065,q.z,.018,n=8)
    elif kind == 'cabinet':
        cabinet(o,p,yaw,shaft,opts) if shaft else post_cabinet(o,p,yaw,support,opts)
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
        if 'collar' in opts:
            # One dark arm from a ring round the post, and a thin lead that swings from the foot of the panel to the post.
            z = opts['collar']-o.start.z
            axis = Vector((*mount,z))
            hold = Vector((*(p-turn@Vector((depth/2,0,0))).xy,z))
            way = (hold-axis).normalized()
            o.post('ring','iron',*mount,z-.06,z+.06,opts['ring'],n=28)
            o.beam('arm','iron',axis+way*(opts['ring']-.01),hold,.06,.07)
            o.box('arm_head','iron',hold-turn@Vector((.012,0,0)),(.03,.1,.16),turn)
            loft(o,'radio','white',p,turn,[(-depth/2,width*.86,height,.02),(-depth/2+.03,width,height,.03),(depth/2-.035,width,height,.03),(depth/2-.01,width*.86,height*.985,.04),(depth/2,width*.68,height*.97,.04)])
            o.box('foot','iron',p-Vector((0,0,height/2+.012)),(depth*.75,width*.75,.03),turn)
            low = p-Vector((0,0,height/2+.02))
            for k,y in enumerate((-.03,.03)):
                a = low+turn@Vector((0,y,0))
                # The loop is as deep as wide and ends just below the ring.
                b = Vector((*(axis+way*opts['ring']*.8+turn@Vector((0,y,0))*.6).xy,z-.13-.035*k))
                tube(o,'cable','wire',curve([a,a-Vector((0,0,.07)),a.lerp(b,.3)-Vector((0,0,.13+.02*k)),a.lerp(b,.65)-Vector((0,0,.12+.02*k)),b+way*.03-Vector((0,0,.03)),b]),.005)
            return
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
        # White camera on a round junction box and a square plate; p is the plate. The front of the housing is dark.
        pitch = opts.get('pitch',13)*pi/180
        k = opts.get('scale',1)
        aim = turn@Matrix.Rotation(pitch,3,'Y')
        axis = aim@Vector((1,0,0))
        reach = opts.get('reach',.34)
        o.box('plate','white',p,(.024,*opts.get('plate',(.115,.12))),turn)
        o.rod('standoff','white',(*mount,p.z),p,.03,n=12)
        if support in FEET:
            straps(o,support,p.z,(-.04,.04))
        o.smooth.add('junction')
        o.rod('junction','white',p+turn@Vector((.01,0,-.012)),p+turn@Vector((.034,0,-.012)),.064*k,.058*k,24)
        o.rod('junction','white',p+turn@Vector((.034,0,-.012)),p+turn@Vector((.078,0,0)),.058*k,.021*k,24)
        root = p+turn@Vector((.07,0,0))
        a,b = root+axis*(reach-.07-.2*k),root+axis*(reach-.07)
        o.rod('neck','white',root,a+axis*.01,.018,n=12)
        o.smooth.add('housing')
        o.rod('housing','white',a,b-axis*.035*k,.05*k,n=28)
        o.rod('nose','iron',b-axis*.035*k,b-axis*.004*k,.05*k,n=28)
        o.rod('nose','iron',b-axis*.004*k,b,.05*k,.042*k,28)
        o.rod('lens','window',b+axis*.0005,b+axis*.0015,.028*k,n=20)
        o.box('visor','white',a.lerp(b,.42)+aim@Vector((0,0,.05*k)),(.168*k,.08*k,.008),aim)
    elif kind == 'black_camera':
        # Black rounded camera on a short arm from a pipe top, with its lead hanging free.
        foot = Vector((*mount,p.z-.075))
        way = Vector((*(p-foot).xy,0)).normalized()
        turn = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(.2,3,'Y')
        o.post('socket','iron',*mount,p.z-.14,p.z-.03,.042,n=16)
        tube(o,'arm','iron',curve([foot,foot+way*.05+Vector((0,0,.03)),foot.lerp(p,.8)+Vector((0,0,.02)),p]),.03,14)
        loft(o,'camera','iron',p,turn,[(-.1,.05,.04,.02),(-.085,.11,.09,.044),(-.045,.15,.125,.06),(.02,.16,.135,.066),(.07,.14,.12,.058),(.095,.1,.085,.042)],5)
        o.rod('lens','window',p+turn@Vector((.0955,0,0)),p+turn@Vector((.0965,0,0)),.032,n=20)
        tube(o,'cable','wire',curve([p+turn@Vector((-.03,.02,-.06)),p+Vector((0,0,-.13)),p+Vector((0,0,-.2))]),.005)
    elif kind == 'puck':
        # Antenna box on a small foot that one strap holds to the post: rounded white front, grey back with ribs.
        aim = turn@Matrix.Rotation(opts.get('pitch',0)*pi/180,3,'Y')
        axis = aim@Vector((1,0,0))
        shell = opts.get('mat','white')
        loft(o,'housing',shell,p,aim,[(-.006,.118,.142,.01),(.03,.118,.142,.01),(.048,.114,.136,.012),(.058,.104,.124,.014),(.063,.088,.104,.014)])
        loft(o,'back','aluminium',p,aim,[(-.062,.104,.126,.01),(-.056,.11,.132,.01),(-.008,.11,.132,.01)])
        for y in (-.045,-.015,.015,.045):
            o.box('rib','aluminium',p+aim@Vector((-.034,y,0)),(.05,.006,.138),aim)
        held = opts.get('straps',(-.035,))
        low = held[0]
        if support in FEET:
            straps(o,support,p.z,held)
            foot,_ = face(o,support,p+Vector((0,0,low)))
        else:
            foot = Vector((*mount,p.z+low))
        o.beam('mount','aluminium',foot,p-axis*.04+Vector((0,0,max(low,-.055))),.05,.04)
    elif kind == 'plug':
        # Yellow cable connector on the skin of the post. Its black half points down, the round yellow cap hangs open beside it.
        # A lead goes on down to a black plug. Two short tabs on a strap hold the cables above it.
        here = lambda q: Vector((q[0],q[1],q[2]-o.start.z))
        o.smooth.add('connector')
        o.post('connector','barrel_yellow',p.x,p.y,p.z-.052,p.z+.045,.021,n=16)
        o.post('connector','barrel_yellow',p.x,p.y,p.z+.045,p.z+.056,.021,.013,16)
        o.post('connector_plug','rubber',p.x,p.y,p.z-.115,p.z-.05,.0185,n=16)
        cap = here(opts['cap'])
        look = turn@Vector((cos(-1.2),sin(-1.2),0))
        o.rod('cap','barrel_yellow',cap-look*.012,cap+look*.012,.034,n=20)
        o.rod('cap_seal','warning_yellow',cap+look*.0125,cap+look*.0135,.02,n=16)
        o.rod('cap_strap','barrel_yellow',p-Vector((0,0,.045)),cap+Vector((0,0,.03)),.009,n=10)
        end = here(opts['end'])
        tube(o,'cable','wire',curve([p-Vector((0,0,.11)),(p-Vector((0,0,.11))).lerp(end,.5),end]),.006)
        o.post('plug','iron',end.x,end.y,end.z-.02,end.z+.045,.019,n=14)
        o.post('plug_tip','iron',end.x,end.y,end.z-.06,end.z-.03,.016,n=12)
        clip = here(opts['clip'])
        for s in (-1,1):
            o.box('clip','zinc',clip+turn@Vector((0,s*.02,0)),(.03,.014,.042),turn)
    elif kind == 'coil':
        # Spare cable tied in two turns, or in a loose bundle of more; loose turns hang from one peg.
        side = turn@Vector((0,1,0))
        if 'rings' in opts:
            # Loose turns, each measured: dx, dy, MAP z, radius and the bearing it faces.
            for x,y,z,r,bearing in opts['rings']:
                a = direction(bearing)
                across = Vector((-sin(a),cos(a),0))
                c = Vector((x,y,z-o.start.z))
                tube(o,'cable','wire',[c+r*(across*cos(t)+Vector((0,0,sin(t)))) for t in np.linspace(0,2*pi,32,endpoint=False)],opts['thick'],closed=True)
            return
        if 'hang' in opts:
            for n,k in enumerate(opts['hang']):
                ring = [p+turn@Vector((.004*n,0,-opts['radius']*(k-1)))+opts['radius']*(side*min(k,1.12)*cos(a)+Vector((0,0,k*sin(a)))) for a in np.linspace(0,2*pi,32,endpoint=False)]
                tube(o,'cable',opts.get('mat','wire'),ring,opts['thick'],closed=True)
            return
        turns = ((1,0),(.84,.02),(.93,-.016),(.74,.034),(.97,.036),(.86,-.03))[:opts.get('turns',2)]
        # Tape round the bundle at the top and at the bottom.
        far,low,high = min(s for _,s in turns),min(k for k,_ in turns),max(s for _,s in turns)
        for s in (-1,1):
            o.box('tape','wire',p+turn@Vector(((far+high)/2,0,0))+Vector((0,0,s*opts['radius']*(1+low)/2)),
                  (high-far+.018,.02,opts['radius']*(1-low)+.018),turn)
        for k,shift in turns:
            ring = [p+turn@Vector((shift,0,0))+opts['radius']*k*(side*cos(a)+Vector((0,0,sin(a)))) for a in np.linspace(0,2*pi,28,endpoint=False)]
            tube(o,'cable','wire',ring,opts.get('thick',.0065),closed=True)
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
        tube(o,'cable',opts.get('mat','wire'),curve([p,*[Vector((x,y,h-z)) for x,y,h in opts['path']]]),opts.get('radius',.009))
    elif kind == 'wrap':
        # Cable that lies on the skin of the post, through points given by their bearing and MAP z.
        r = opts.get('radius',.006)
        run = []
        for bearing,z in opts['path']:
            q = offset(support,z)
            a = direction(bearing)
            k = radius(support,z)+r+.002
            run.append(Vector((q.x+k*cos(a),q.y+k*sin(a),z-o.start.z)))
        tube(o,'cable','wire',curve(run),r)
    elif kind == 'monitor':
        monitor(o,p,yaw,mount)
    elif kind == 'globe':
        # Smoked, shiny globe of a small camera, held out from a black box that one strap ties to the post below it.
        q,way = face(o,support,p)
        size = opts.get('radius',.058)
        flat = Matrix.Rotation(atan2(way.y,way.x),3,'Z')
        low = Vector((0,0,.035))
        straps(o,support,p.z,(-.035,))
        o.box('mount','iron',q+way*.03-low,(.07,.105,.115),flat)
        o.rod('arm','iron',q+way*.05-low*.5,p-way*size*.6-low*.3,.03,n=16)
        o.smooth.add('globe')
        rows = [(cos(a),sin(a)) for a in np.linspace(-.48*pi,.48*pi,13)]
        n = 28
        pts = [p+size*Vector((k*cos(t),k*sin(t),h)) for k,h in rows for t in np.linspace(0,2*pi,n,endpoint=False)]
        o.add('globe','window',pts,[tuple(reversed(range(n))),tuple(range(12*n,13*n)),
              *[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(12) for j in range(n)]])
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
        # Radome with a dark ring at its foot, on a short stub and a pipe that stands beside the axis.
        r,half = opts.get('radius',.165),opts.get('height',.66)/2
        low = p.z-half
        o.smooth.update(('radome','cap'))
        o.post('radome','radome',p.x,p.y,low,p.z+half-.025,r,n=36)
        o.post('cap','radome',p.x,p.y,p.z+half-.025,p.z+half,r,r*.88,36)
        o.post('ring','iron',p.x,p.y,low-.05,low,r*.93,r*.96,36)
        neck = opts.get('neck',.14)
        px,py = opts.get('pipe',(p.x,p.y))
        o.post('neck','iron',p.x,p.y,low-.1,low-.05,.075,.1,20)
        o.post('neck','aluminium' if 'pipe' in opts else 'metal',px,py,low-neck,low-.045,opts.get('pipe_radius',.045),n=16)
        if 'pipe' in opts:
            # Bundle of plugs below the ring. The black feeders hang from it, bow out below the arms and close up at the channel.
            o.post('plugs','iron',p.x-.035,p.y+.01,low-.21,low-.09,.034,.058,14)
            for thick,*run in opts.get('feeders',()):
                tube(o,'cable','wire',curve([Vector((x,y,h-o.start.z)) for x,y,h in run]),thick)
        if out.length > .07:
            o.rod('standoff','metal',(*mount,low-.07),(p.x,p.y,low-.07),.022,n=8)
    elif kind == 'arm_camera':
        # Camera in a weather housing below a sunshield, on a curved pipe. p is the middle of the housing; it looks down along its bearing.
        body = turn@Matrix.Rotation(opts['tilt']*pi/180,3,'Y')
        at = lambda x,y,z: p+body@Vector((x,y,z))
        o.box('housing','iron',at(-.004,0,-.011),(.246,.136,.07),body)
        o.box('shield','iron',at(0,0,.0305),(.273,.166,.007),body)
        for side in (-1,1):
            o.box('shield','iron',at(0,side*.0795,.014),(.273,.007,.034),body)
        o.box('window','window',at(.1195,0,-.008),(.002,.1,.045),body)
        o.box('back','metal',at(-.1275,0,-.008),(.002,.095,.045),body)
        o.box('knuckle','iron',at(0,0,-.068),(.055,.045,.05),body)
        end = Vector((*mount,p.z-.224))
        foot = p+turn@Vector((-.06,0,-.219))
        tube(o,'arm','iron',curve([at(0,0,-.08),p+turn@Vector((-.004,0,-.15)),p+turn@Vector((-.02,0,-.195)),foot,foot.lerp(end,.5),end]),.013)
        bands(o,shaft,end.z,(0,),.03)
    else:
        raise ValueError(kind)


def pole_devices():
    for support,(x,y),parts in rows['pole_devices']:
        o = Instance('radio',(x,y,ground(x,y)))
        o.obj['support'] = support
        shaft = lamp_shaft(support)
        lamp = int(support[5:]) if shaft else 0
        if lamp:
            parts = plumb(lamp,x,y,parts)
        for kind,dx,dy,z,*opts in parts:
            # Brackets start at the axis of the post, which leans on timber poles.
            opts = {'mount':tuple(offset(support,z).xy),'support':support,**(opts[0] if opts else {})} if support in FEET else opts[0] if opts else {}
            o.path = device_group(kind,opts.get('class'))
            device(o,kind,Vector((dx,dy,z-o.start.z)),opts,shaft)
        if lamp:
            follow(o,lamp)
        o.finish()


def detector(o, seat, yaw, axis, end, fall, swing=None, lean=0):
    """Traffic camera on a white post above the arm, with its spare cable looped below the tip.

    lean turns the post and the camera about the arm, in degrees towards the right of the arm.
    """
    front = Vector((cos(yaw),sin(yaw),0))
    up = Vector((0,0,1))
    turn = Matrix.Rotation(atan2(axis.y,axis.x),3,'Z')
    over = Matrix.Rotation(lean*pi/180,3,axis)
    at = lambda v: seat+over@v
    o.box('saddle','white',at(up*.036),(.22,.07,.024),over@turn)
    for r in (-.085,.085):
        o.rod('saddle_strap','aluminium',seat+axis*(r-.009),seat+axis*(r+.009),.034,n=16)
    o.rod('camera_post','white',at(up*.045),at(up*.22),.026,n=16)
    body = at(up*.42)
    detection_camera(o,body,yaw,at(up*.21),over if lean else None)
    # The spare cable leaves the back of the camera, crosses the pipe, turns once below it and enters the open end.
    rear = body-front*.12-up*.19
    if swing is None:
        lie = axis
        c = end-lie*(.02 if fall > .33 else .11)-front*.035-up*fall*.55
        wide,high = .155 if fall > .33 else .165,fall*.45
    else:
        # One open loop that hangs to the side of the arm.
        lie = -Vector((cos(direction(swing)),sin(direction(swing)),0))
        c = end-lie*.21-up*fall*.32
        wide,high = .2,fall*.4
    turned = [c+lie*wide*cos(a)+up*high*sin(a) for a in np.linspace(pi*.93,pi*2.13,13)]
    path = [rear,rear-front*.04-up*.05,(rear-up*.06).lerp(turned[0],.6)-front*.02,*turned,end+axis*.05-up*fall*.13,end+axis*.004]
    tube(o,'camera_cable','wire',curve(path,5),.007)


def small_bullet(o, c, yaw, pitch, length=.2):
    """Small camera with a white hood over a dark barrel; c is the middle of the housing."""
    aim = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(pitch*pi/180,3,'Y')
    axis = aim@Vector((1,0,0))
    o.rod('camera_body','iron',c-axis*length*.4,c+axis*length*.5,.038,n=20)
    loft(o,'camera_hood','white',c,aim,[(-length*.5,.07,.05,.024,.02),(-length*.44,.09,.066,.03,.018),(length*.32,.09,.066,.03,.018),(length*.38,.084,.05,.024,.024)])
    o.rod('camera_lens','window',c+axis*(length*.5+.0005),c+axis*(length*.5+.0015),.026,n=20)
    return c-axis*length*.4
def viewer(o, seat, yaw, c):
    """Large white camera housing, tipped down, on an elbow that reaches out from the pipe and turns up below it."""
    up = Vector((0,0,1))
    aim = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(.2,3,'Y')
    o.box('saddle','iron',seat,(.1,.1,.11))
    foot = Vector((*c.xy,seat.z-.01))
    tube(o,'camera_elbow','white',curve([seat,seat.lerp(foot,.5),seat.lerp(foot,.85)+up*.008,foot.lerp(c,.35),c-up*.06]),.024,14)
    o.rod('camera_body','aluminium',c-aim@Vector((.18,0,0)),c+aim@Vector((.15,0,0)),.066,n=24)
    loft(o,'camera_hood','white',c,aim,[(-.19,.12,.1,.035,.014),(-.18,.145,.13,.045,.012),(.15,.145,.13,.045,.012),(.156,.138,.122,.042,.012)])
    o.rod('camera_nose','iron',c+aim@Vector((.15,0,0)),c+aim@Vector((.195,0,0)),.064,n=24)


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
        # Dark junction box on the tip with a small camera on top.
        o.box('sensor_box','iron',p,(.17,.11,.1),turn)
        o.rod('sensor_nut','iron',p+axis*.07,p+axis*.13,.034,n=16)
        o.post('camera_post','iron',p.x,p.y,p.z+.045,p.z+.13,.018,n=10)
        yaw = direction(more[0])
        small_bullet(o,p+up*.145+Vector((cos(yaw),sin(yaw),0))*.07,yaw,8,.22)
        tube(o,'cable','wire',curve([p-axis*.05-up*.05,p-axis*.14-up*.13,p-axis*.3-up*.11,p-axis*.42-up*.03]),.007)
    elif kind == 'viewer':
        # The body's centre: distance from the tip, offset to the left of the arm, height above the pipe.
        along,left,high = more[1]
        viewer(o,p,direction(more[0]),on_arm(along)+Vector((-axis.y,axis.x,0))*left+up*high)
    elif kind == 'pod':
        # Dark clamp with a small camera that stands out to one side.
        yaw = direction(more[0])
        way = Vector((cos(yaw),sin(yaw),0))
        o.box('sensor_box','iron',p,(.15,.12,.13),turn)
        o.rod('sensor_joint','iron',p+way*.03,p+way*.14,.028,n=14)
        small_bullet(o,p+way*.24-up*.06,yaw,12,.22)
    elif kind == 'panel':
        # Square flat antenna standing on its corner beside the arm, facing up by rise degrees. Its middle is given
        # like that of the viewer; its radio stands behind it and a short bar goes to the arm.
        yaw,side,rise,(along,left,high) = direction(more[0]),*more[1:]
        aim = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(-rise*pi/180,3,'Y')
        way = aim@Vector((1,0,0))
        c = on_arm(along)+Vector((-axis.y,axis.x,0))*left+up*high
        o.box('sensor_box','iron',p,(.13,.1,.11),turn)
        o.rod('dish_arm','iron',p,c-way*.06,.02,n=12)
        o.box('dish','white',c,(.03,side,side),aim@Matrix.Rotation(pi/4,3,'X'))
        o.box('dish_radio','iron',c-way*.045,(.06,.13,.17),aim)
    else:
        raise ValueError(kind)


# One arm in its own plane, measured on both drives as distance from the pole axis and height above the root of the
# upper pipe: bends and ends of the two pipes, and the places of the two uprights between them.
SPAR = {'upper':((0,0),(3.73,1.217),(4.74,1.262)),'lower':((0,-.486),(3.755,1.129),(4.26,1.152)),'webs':((1.83,.021),(4.11,.025))}


def clamp_steel(o, c, axis):
    """Bracket on a steel post: a plate with two flanges that rest on the post, and two U-bolts. c is on the post's axis."""
    left = Vector((-axis.y,axis.x,0))
    turn = Matrix((axis,left,Vector((0,0,1)))).transposed()
    r = c[1]
    at = lambda x,y,z: c[0]+axis*x+left*y+Vector((0,0,z))
    o.box('plate','zinc',at(r+.069,0,0),(.012,.335,.205),turn)
    for z in (-.0975,.0975):
        outline = [(r+.065,.125),(.055,r*.87),(.055,-r*.87),(r+.065,-.125)]
        verts = [at(x,y,z+h) for h in (-.005,.005) for x,y in outline]
        o.add('flange','zinc',verts,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    k = r+.0085
    for z in (-.075,.075):
        bow = [at(-k*sin(t),k*cos(t),z) for t in np.linspace(0,pi,17)]
        o.tube('u_bolt','metal',[at(r+.125,k,z),*bow,at(r+.125,-k,z)],.0085,10)
        for s in (-1,1):
            o.rod('nut','metal',at(r+.075,s*k,z),at(r+.092,s*k,z),.017,n=6)


def clamp_timber(o, c, axis):
    """Cast seat on a timber post, with a bolt above the pipe and a strap below it."""
    turn = Matrix((axis,Vector((-axis.y,axis.x,0)),Vector((0,0,1)))).transposed()
    at = lambda x,z: c[0]+axis*(c[1]+x)+Vector((0,0,z))
    o.box('seat','zinc',at(0,0),(.03,.105,.13),turn)
    o.box('seat','zinc',at(.02,0),(.02,.08,.08),turn)
    o.rod('seat_bolt','metal',at(.01,.053),at(.055,.053),.008,n=8)
    o.rod('nut','metal',at(.015,.053),at(.029,.053),.015,n=6)
    o.post('seat_band','iron',*c[0].xy,c[0].z-.095,c[0].z-.073,c[1]+.004,n=32)


def sensor_spars():
    """Arms of two pipes that close up at a bend; the upper one goes on almost level to the tip."""
    up = Vector((0,0,1))
    for support,x,y,bearing,(along,left,high),pitch,items in rows['sensor_spars']:
        o = Instance('sensor_spar',(x,y,ground(x,y)))
        o.obj['support'] = support
        yaw = direction(bearing)
        axis = Vector((cos(yaw),sin(yaw),0))
        root = axis*along+Vector((-axis.y,axis.x,0))*left+up*(high-o.start.z)
        place = lambda q: root+axis*(q[0]*cos(pitch)-q[1]*sin(pitch))+up*(q[0]*sin(pitch)+q[1]*cos(pitch))
        def height(run,q):
            a,b,c = run
            return a[1]+(b[1]-a[1])*(q-a[0])/(b[0]-a[0]) if q < b[0] else b[1]+(c[1]-b[1])*(q-b[0])/(c[0]-b[0])
        wood = timber(support)
        for run in (SPAR['upper'],SPAR['lower']):
            start,bend,end = (place(q) for q in run)
            d,level = (bend-start).normalized(),(end-bend).normalized()
            # The bracket stands on the axis of the post, which may lean; the pipe is welded to its front.
            c = place((.2,height(run,.2)))+Vector((0,0,o.start.z))
            shaft = offset(support,c.z)
            c = Vector((shaft.x,shaft.y,c.z-o.start.z)),radius(support,c.z)
            (clamp_timber if wood else clamp_steel)(o,c,axis)
            first = start+d*(((c[0]-start).dot(axis)+c[1]+(.02 if wood else .072))/d.dot(axis))
            # One bent pipe with a short radius at the bend.
            pipe = [first,bend-d*.16,bend-d*.075-up*.004,bend-up*.009,bend+level*.075-up*.004,bend+level*.16,end]
            tube(o,'spar','zinc',pipe,.03,14)
        for q,r in SPAR['webs']:
            o.rod('web','zinc',place((q,height(SPAR['upper'],q))),place((q,height(SPAR['lower'],q))),r,n=12)
        tip = place(SPAR['upper'][2])
        on_arm = lambda back: place((SPAR['upper'][2][0]+back,height(SPAR['upper'],SPAR['upper'][2][0]+back)))
        for item in items:
            o.path = device_group('detector' if item[0]=='camera' else item[0])
            equip(o,item,axis,tip,on_arm)
        o.finish()


def radios():
    pole_devices()
    sensor_spars()
