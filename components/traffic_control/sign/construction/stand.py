"""Folding steel stands and tied ballast. +X points toward oncoming traffic."""
from math import cos, pi, sin
from mcity.blender.parts import Matrix, Vector, ground

POST = 'traffic_control/sign/post'


def folding_stand(o,offset,reach,angle,spread):
    # Four narrow, telescoping rails. Follow the grade independently at each tip.
    yaw = o.obj.rotation_euler.z
    center = Vector((*offset,.079))
    for s in (-1,1):
        for t in (-1,1):
            a = angle+s*t*spread
            end = Vector((s*reach*cos(a),s*reach*sin(a),0))
            end.x += center.x
            end.y += center.y
            world = o.start+Matrix.Rotation(yaw,3,'Z') @ end
            end.z = ground(world.x,world.y)-o.start.z+.013
            joint = center.lerp(end,.515)
            o.beam('leg','red_dark',center,joint,.032,.031,POST)
            o.beam('extension','oxide',joint,end,.025,.024,POST)
            o.beam('cap','iron',end.lerp(joint,.019),end,.026,.026,POST)
            pin = center.lerp(end,.073)
            o.post('lock','zinc',pin.x,pin.y,pin.z+.015,pin.z+.021,.008,n=8,path=POST)
    o.box('hinge','iron',center,(.135,.117,.074),path=POST)
    o.post('socket','iron',*offset,.106,.198,.046,n=20,path=POST)
    for h in (.117,.134,.151,.168,.185):
        o.post('spring','wire',*offset,h,h+.011,.052,n=24,path=POST)
    return Vector((*offset,.191))


def ballast(o,x,y,angle,lift=0,scale=1,tilt=0,draped=False,mat='orange'):
    # Irregular flattened section, gathered neck and flared loose end.
    sections = [(-.211,.053,.021,.042),(-.18,.102,.058,.067),(-.086,.134,.089,.092),
                (.018,.131,.08,.086),(.096,.102,.067,.085),(.149,.067,.048,.098),
                (.191,.027,.023,.123),(.207,.027,.024,.129),(.242,.068,.035,.141),
                (.319,.093,.044,.159)]
    if draped:
        # Broad flat contact patch and a tied tail. Only the rear tie
        # is propped up. Positions and inclinations come from four views.
        sections = [(-.205,.075,.018,.040),(-.165,.126,.044,.059),
                    (-.075,.143,.076,.077),(.033,.151,.077,.078),
                    (.105,.134,.061,.063),(.168,.086,.034,.037),
                    (.209,.028,.022,.026),(.222,.026,.019,.024),
                    (.261,.063,.028,.032),(.324,.087,.036,.041)]
    n = 32 if draped else 20
    verts = []
    for i,(d,w,h,z) in enumerate(sections):
        for j in range(n):
            a = 2*pi*j/n
            ripple = 1+(.055 if i<7 else .26)*sin(5*a+i*.57)
            u,v = d,w*cos(a)*ripple
            height = z+h*sin(a)*ripple
            if draped:
                ripple = 1+(.07+.14*max(0,1-abs(i-7)*.23))*sin(7*a+.55*i)
                v = w*cos(a)*ripple+.011*sin(15*d)
                u += .013*cos(3*a)*min(1,abs(i-6)/3)
                height = max(.001,z+h*sin(a)*ripple)
                if tilt:
                    height += max(0,d-.042)*.14
            verts.append((x+scale*(cos(angle)*u-sin(angle)*v),
                          y+scale*(sin(angle)*u+cos(angle)*v),
                          lift+scale*height))
    last = len(verts)-n
    faces = [tuple(reversed(range(n))),tuple(range(last,last+n))]
    for i in range(0,last,n):
        for j in range(n):
            k = (j+1)%n
            faces.append((i+j,i+k,i+k+n,i+j+n))
    # One sack leans against the back of the flagger stand.
    axis = Vector((-sin(angle),cos(angle),0))
    rot = Matrix.Rotation(-tilt,3,axis)
    pivot = Vector((x,y,lift))
    shift = pivot-rot @ pivot
    if tilt:
        shift.z += lift-min((rot @ Vector(v)+shift).z for v in verts)
        verts = [rot @ Vector(v)+shift for v in verts]
    o.add('sandbag',mat,verts,faces)
    def knot(d,z):
        return rot @ Vector((x+scale*d*cos(angle),y+scale*d*sin(angle),lift+scale*z))+shift
    if draped:
        a,b = [sum((Vector(v) for v in verts[i*n:(i+1)*n]),Vector())/n for i in (6,7)]
        o.rod('tie','oxide',a,b,.031*scale,n=16)
    else:
        o.rod('tie','oxide',knot(.192,.123),knot(.205,.129),.03*scale)


def support(o,kind,pivot,joint):
    o.beam('mast','red_dark',pivot,joint,.035,.035,POST)
    o.box('clamp','iron',joint,(.058,.106,.054),path=POST)
    o.rod('bolt','zinc',joint-Vector((0,.062,0)),joint+Vector((0,.062,0)),.011,n=6,path=POST)
    if kind=='stand':
        o.beam('upright','oxide',joint,joint+Vector((0,0,.391)),.026,.026,POST)
        o.box('catch','iron',joint+Vector((0,.066,0)),(.048,.055,.083),path=POST)
