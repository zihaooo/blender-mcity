"""Folding steel stands and the bags on their feet. +X points toward oncoming traffic."""
from math import cos, pi, sin
from mcity.blender.parts import Matrix, Vector, ground
from components.traffic_control.channelizer.sandbag import sandbag

POST = 'traffic_control/sign/post'


def folding_stand(o,offset,reach,angle,spread):
    """Returns the foot of the mast and the four rails as (start, end, half width), heights at their upper edge."""
    # Four narrow, telescoping rails. Follow the grade independently at each tip.
    rails = []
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
            rails.append(((center.x,center.y,center.z+.016),(end.x,end.y,end.z+.013),.016))
            o.beam('leg','red_dark',center,joint,.032,.031,POST)
            o.beam('extension','oxide',joint,end,.025,.024,POST)
            o.beam('cap','iron',end.lerp(joint,.019),end,.026,.026,POST)
            pin = center.lerp(end,.073)
            o.post('lock','zinc',pin.x,pin.y,pin.z+.015,pin.z+.021,.008,n=8,path=POST)
    o.box('hinge','iron',center,(.135,.117,.074),path=POST)
    o.post('socket','iron',*offset,.106,.198,.046,n=20,path=POST)
    for h in (.117,.134,.151,.168,.185):
        o.post('spring','wire',*offset,h,h+.011,.052,n=24,path=POST)
    return Vector((*offset,.191)),rails


def ballast(o,x,y,angle,scale=1,draped=True,mat='gold'):
    """The woven bags on the feet of the tables. `scale` and `draped` belonged to the shape before v28."""
    sandbag(o,'woven',(x,y,0),angle,mat)


def support(o,kind,pivot,joint):
    o.beam('mast','red_dark',pivot,joint,.035,.035,POST)
    o.box('clamp','iron',joint,(.058,.106,.054),path=POST)
    o.rod('bolt','zinc',joint-Vector((0,.062,0)),joint+Vector((0,.062,0)),.011,n=6,path=POST)
    if kind=='stand':
        o.beam('upright','oxide',joint,joint+Vector((0,0,.391)),.026,.026,POST)
        o.box('catch','iron',joint+Vector((0,.066,0)),(.048,.055,.083),path=POST)
