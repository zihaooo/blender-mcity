"""Modular low separator and the three two-sided flexible delineators."""
from math import cos, sin, pi, dist

from mcity.blender.parts import Instance, angle, base, ground, site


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
    obj = Instance('divider',base(a),yaw)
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


def delineators():
    """White tube on a short white curb block, with a black boot; it stands in the service yard in both drives."""
    for x,y,yaw in site['delineators']:
        o = Instance('delineator',base((x,y)),yaw)
        half,w = .24,.15
        rings = [(-half,.55,.3),(-half+.07,1,1),(half-.07,1,1),(half,.55,.3)]
        profile = [(-w,-.02),(w,-.02),(w,.012)]+[(.115*cos(a),.014+.05*sin(a)) for a in (i*pi/8 for i in range(9))]+[(-w,.012)]
        m = len(profile)
        o.add('curb_block','white',[(s,t*a,h*b if h > 0 else h) for s,a,b in rings for t,h in profile],
              [tuple(reversed(range(m))),tuple(range(3*m,4*m))]+[(r*m+i,r*m+(i+1)%m,(r+1)*m+(i+1)%m,(r+1)*m+i) for r in range(3) for i in range(m)])
        o.post('boot','rubber',0,0,.045,.09,.1,.085,20)
        o.post('boot','rubber',0,0,.09,.15,.062,n=20)
        o.post('boot','rubber',0,0,.15,.215,.09,.1,20)
        o.post('tube','box_white',0,0,.215,.86,.105,.075,24)
        o.post('tube_cap','white',0,0,.86,.885,.088,n=24)
        for z in (.66,.80):
            o.post('band','white',0,0,z-.045,z+.045,.0835-(z-.66)*.05,.0795-(z-.66)*.05,24)
        o.finish()
