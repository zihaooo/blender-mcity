"""Modular low separator and the three two-sided flexible delineators."""
from math import cos, sin, pi, dist

from parts import Instance, angle, base, ground, site


def blade(obj, x, y, z):
    # The two black collars capture the neck below the white blade.
    obj.post('socket','rubber',x,y,z+.057,z+.114,.094,.082,24)
    obj.post('neck','rubber',x,y,z+.107,z+.208,.067,.054,24)
    obj.box('collar','rubber',(x,y,z+.206),(.085,.190,.067))
    obj.box('blade','white',(x,y,z+.64),(.039,.19,.818))
    obj.rod('cap','white',(x,y-.095,z+1.049),(x,y+.095,z+1.049),.0195,n=16)
    obj.post('pin','white',x,y,z+1.06,z+1.087,.013,n=16)
    for sign in (-1,1):
        obj.box('panel_yellow','warning_yellow',(x+.020*sign,y,z+.667),(.0015,.172,.728))
    # Flush separate parts so repeated blades share one set of meshes.
    obj.finish()


def divider():
    spec = site['divider']
    a,b = spec['ends']
    yaw = angle(a,b)
    obj = Instance('divider','traffic_sign/channelizer',base(a),yaw)
    obj.obj['variant'] = 'raised_separator'
    n = spec['modules']
    pitch = dist(a,b)/n
    w = spec['width']/2

    def height(s,t):
        return ground(a[0]+cos(yaw)*s-sin(yaw)*t,
                      a[1]+sin(yaw)*s+cos(yaw)*t)-obj.start.z

    # Rounded longitudinal ribs sit on a thin flange. Each short section
    # follows both the grade and the crossfall of the approach.
    profile = [(-w,-.012),(w,-.012),(w,.018),(.122,.024)]
    profile += [(.118*cos(i*pi/12),.025+.068*sin(i*pi/12)) for i in range(13)]
    profile += [(-.122,.024),(-w,.018)]
    m = len(profile)
    for j in range(n):
        lo,hi = j*pitch+.004,(j+1)*pitch-.004
        rings = [(lo,.69),(lo+.018,1),(hi-.018,1),(hi,.69)]
        verts = [(s,t,height(s,t)+h*scale) for s,scale in rings for t,h in profile]
        faces = [tuple(reversed(range(m))),tuple(range(3*m,4*m))]
        for r in range(3):
            for i in range(m):
                u,v = r*m+i,r*m+(i+1)%m
                faces.append((u,v,v+m,u+m))
        obj.add('curb_modules','divider_yellow',verts,faces)
        for t in (-.136,.136):
            s = lo+.073
            z = height(s,t)
            obj.post('anchor','zinc',s,t,z+.016,z+.026,.012,n=8)
    obj.finish()
    for xy in spec['posts']:
        blade(obj,*obj.local(base(xy)))
