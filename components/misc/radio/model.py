"""Radios, cameras and sensors hung on existing poles. Dimensions in metres."""
import json
from parts import Instance, Matrix, Vector, atan2, cos, direction, ground, np, pi, placements, sin

rows = json.loads((placements/'devices.json').read_text())


def bracket(o, p, mount=(0,0), mat='metal'):
    """Two short standoffs from the pole or mast axis to the back of a device."""
    foot = Vector((*mount,p.z))
    if (p-foot).length > .12:
        for dz in (-.07,.07):
            o.rod('standoff',mat,foot+Vector((0,0,dz)),p+Vector((0,0,dz)),.017,n=8)


def camera(o, p, yaw, scale=1.):
    axis = Vector((cos(yaw),sin(yaw),-.22)).normalized()*scale
    up = Vector((0,0,.02*scale))
    o.rod('housing','aluminium',p-axis*.13,p+axis*.15,.052*scale,n=16)
    o.rod('sunshade','white',p-axis*.10+up,p+axis*.19+up,.058*scale,n=16)
    o.rod('lens','iron',p+axis*.15,p+axis*.195,.041*scale,n=16)


def monitor(o, p, yaw):
    """Detection camera: dark body under a long white hood, on a pivot."""
    turn = Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(.2,3,'Y')
    o.box('hood','white',p+Vector((0,0,.05)),(.34,.14,.05),turn)
    o.box('body','iron',p-Vector((0,0,.025)),(.25,.11,.1),turn)
    o.post('pivot','iron',p.x,p.y,p.z-.2,p.z-.06,.035,n=12)


def dome(o, x, y, z, r):
    """Shade over a white bowl; z is the middle."""
    o.post('stem','white',x,y,z+.1*r/.2,z+.24*r/.2,.03,n=12)
    o.post('shade','slate' if r > .15 else 'white',x,y,z-.02,z+.1*r/.2,r,r*.35,24)
    o.post('bowl','white',x,y,z-.11*r/.2,z-.02,r*.4,r*.85,24)


def device(o, kind, p, opts):
    mount = opts.get('mount',(0,0))
    out = p.xy-Vector(mount)
    yaw = direction(opts['bearing']) if 'bearing' in opts else atan2(out.y,out.x) if out.length > .05 else 0
    turn = Matrix.Rotation(yaw,3,'Z')
    if kind == 'box':
        depth,width,height = opts.get('size',(.17,.25,.33))
        bracket(o,p,mount)
        o.box('enclosure','white',p,(depth,width,height),turn)
        o.box('cover','aluminium',p+turn@Vector((depth/2+.005,0,0)),(.016,width+.01,height+.01),turn)
        o.post('gland','iron',p.x,p.y,p.z-height/2-.065,p.z-height/2,.018,n=8)
    elif kind == 'service_box':
        # Equipment box strapped to the pole. Its cables leave below and bend back to the pole.
        depth,width,height = opts['size']
        o.box('enclosure','white',p,(depth,width,height),turn)
        o.box('door','aluminium',p+turn@Vector((depth/2+.006,0,0)),(.012,width-.04,height-.04),turn)
        side = opts['pole']+.008
        back = (p-turn@Vector((depth/2,0,0))).xy
        for dz in (-height*.46,height*.46):
            # Bands around the pole, with a rail to the back of the box.
            o.box('strap','aluminium',(0,0,p.z+dz),(side,side,.02))
            o.beam('rail','metal',(0,0,p.z+dz),(*back,p.z+dz),.05,.03)
            o.box('latch','iron',p+turn@Vector((depth/2+.016,width/2-.04,dz*.6)),(.012,.02,.04),turn)
        for y in (-.07,0,.07):
            # Cables hang below the box in a shallow loop and return to the pole.
            a = p+turn@Vector((0,y,-height/2))
            b = Vector((p.x*.42,p.y*.42,p.z-height/2-.03))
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
        bracket(o,p,mount)
        camera(o,p+Vector((0,0,.03)),yaw,opts.get('scale',1.))
    elif kind == 'monitor':
        o.rod('arm','trim',(*mount,p.z-.2),(p.x,p.y,p.z-.2),.025,n=10)
        monitor(o,p,yaw)
    elif kind == 'dome':
        top = p.z+.16
        o.rod('elbow','white',(*mount,top),(p.x,p.y,top),.026,n=12)
        dome(o,p.x,p.y,p.z,.09)
    elif kind == 'riser':
        # A pipe rises from its foot, turns over, and the dome hangs from the end.
        x,y,z = opts['foot']
        z -= o.start.z
        top = opts['top']-o.start.z
        reach = Vector((p.x-x,p.y-y,0))
        bend = reach.normalized()*min(.18,reach.length/2)
        path = [Vector((x,y,z)),Vector((x,y,top-.18)),Vector((x,y,top-.05))+bend*.3,Vector((x,y,top))+bend,Vector((p.x,p.y,top))]
        for a,b in zip(path,path[1:]):
            o.rod('riser','trim',a,b,opts.get('pipe',.028),n=12)
        r = opts.get('radius',.09)
        o.post('drop','trim',p.x,p.y,p.z+.2*r/.2,top+.02,.024,n=12)
        dome(o,p.x,p.y,p.z,r)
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
        o.post('neck','metal',p.x,p.y,p.z-half-.14,p.z-half,.07,n=16)
    elif kind == 'flood':
        o.rod('arm','iron',(*mount,p.z-.17),(p.x,p.y,p.z-.17),.022,n=10)
        o.post('pivot','iron',p.x,p.y,p.z-.17,p.z,.022,n=10)
        o.box('lamp','iron',p,(.12,.3,.17),turn@Matrix.Rotation(.45,3,'Y'))
    else:
        raise ValueError(kind)


def pole_devices():
    for support,(x,y),parts in rows['pole_devices']:
        o = Instance('radio','misc',(x,y,ground(x,y)))
        o.obj['support'] = support
        for kind,dx,dy,z,*opts in parts:
            device(o,kind,Vector((dx,dy,z-o.start.z)),*(opts or [{}]))
        o.finish()


def sensor_spars():
    """Arms of two pipes that close up at a bend; the upper one goes on level to the tip."""
    for support,x,y,bearing,upper,lower,(knee,knee_z),(reach,tip_z),head in rows['sensor_spars']:
        o = Instance('sensor_spar','traffic_light/pole',(x,y,ground(x,y)))
        o.obj['support'] = support
        yaw = direction(bearing)
        axis = Vector((cos(yaw),sin(yaw),0))
        def at(r,z):
            return axis*r+Vector((0,0,z-o.start.z))
        bend,tip = at(knee,knee_z),at(reach,tip_z)
        under = bend-Vector((0,0,.085))
        for z,end in ((upper,bend),(lower,under)):
            o.rod('spar','metal',at(0,z),end,.036,n=12)
            o.post('clamp','aluminium',0,0,z-o.start.z-.06,z-o.start.z+.06,.16,n=20)
            o.box('bracket','metal',at(.2,z),(.12,.1,.12),Matrix.Rotation(yaw,3,'Z'))
        o.rod('extension','metal',bend,tip,.033,n=12)
        o.rod('extension','metal',under,under.lerp(tip-Vector((0,0,.085)),.55),.033,n=12)
        o.rod('web','metal',at(0,upper).lerp(bend,.52),at(0,lower).lerp(under,.52),.02,n=8)
        if head == 'monitor':
            p = tip-axis*.12
            o.post('hanger','trim',p.x,p.y,p.z,p.z+.16,.035,n=12)
            monitor(o,p+Vector((0,0,.33)),yaw)
        o.finish()


def radios():
    pole_devices()
    sensor_spars()
