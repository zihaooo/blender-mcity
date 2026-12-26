"""Modular low separator and the three two-sided flexible delineators."""
from math import cos, sin, pi, dist

from mcity.blender.parts import Instance, Matrix, Vector, angle, base, ground, site


WIDE,THICK = .214,.05


def oval(y, wide=WIDE, thick=THICK):
    """Half thickness of the flat oval section at the distance y from its middle."""
    return thick/2*max(0,1-abs(2*y/wide)**2.6)**.6


def skin(o, label, mat, rings, n=36):
    """Closed body from flat oval rings: (width, thickness, height)."""
    half = [cos(pi*i/(n//2)) for i in range(n//2+1)]
    verts = []
    for w,t,z in rings:
        verts += [(oval(q*w/2,w,t),q*w/2,z) for q in half]+[(-oval(q*w/2,w,t),q*w/2,z) for q in half[-2:0:-1]]
    last = len(verts)-n
    o.add(label,mat,verts,[tuple(range(n)),tuple(range(last+n-1,last-1,-1))]+
          [(k+i,k+n+i,k+n+(i+1)%n,k+(i+1)%n) for k in range(0,last,n) for i in range(n)])
    o.smooth.add(label)


def blade(o, place, turn, lean):
    """Flexible post on the separator. Width across the curb 0.214, thickness 0.05, yellow sheet from 0.311 to 1.03 above the road, read in
    eight close views (fns g04057/1, g04061/1, g04063/1, g04070/3, g04073/3, g04076/3). turn: degrees off the curb; lean: metres per metre, MAP."""
    skin(o,'blade','white',[(.226,.056,.177),(.226,.056,.27),(WIDE,THICK,.314),(WIDE,THICK,1.04)])
    skin(o,'cap','white',[(WIDE+.006,THICK+.006,1.034),(WIDE+.006,THICK+.006,1.05),(WIDE-.004,THICK-.004,1.061),(WIDE-.03,THICK-.02,1.067)])
    o.post('pin','white',0,0,1.06,1.091,.0125,n=16)
    # Reflective sheet on both faces, bent with them.
    ys = [.098*(i/8-1) for i in range(17)]
    for s in (-1,1):
        verts = [(s*(oval(y)+d),y,z) for z in (.311,1.03) for d in (-.001,.0012) for y in ys]
        m = len(ys)
        faces = []
        for i in range(m-1):
            faces += [(m+i,m+i+1,3*m+i+1,3*m+i),(i+1,i,2*m+i,2*m+i+1),(i,i+1,m+i+1,m+i),(2*m+i+1,2*m+i,3*m+i,3*m+i+1)]
        faces += [(0,m,3*m,2*m),(2*m-1,m-1,3*m-1,4*m-1)]
        o.add('panel_yellow','warning_yellow',verts,faces if s > 0 else [f[::-1] for f in faces])
    o.smooth.add('panel_yellow')
    # Rubber foot: collar with a ledge, waist, and two round feet that reach down the sides of the curb.
    half = [(0,.208),(.106,.208),(.107,.18),(.118,.178),(.118,.163),(.1,.155),(.083,.14),(.077,.118),(.083,.097),(.1,.084),(.108,.076),(.108,.05),(.07,.05),(.055,.075),(0,.082)]
    line = half[:-1]+[half[-1]]+[(-y,z) for y,z in half[-2:0:-1]]
    m = len(line)
    verts = [(x,y,z) for x in (.036,-.036) for y,z in line]
    o.add('foot','rubber',verts,[tuple(range(m))[::-1],tuple(range(m,2*m))]+[(i,(i+1)%m,m+(i+1)%m,m+i) for i in range(m)])
    for y in (-.074,.074):
        o.post('round_foot','rubber',0,y,.044,.082,.053,.049,24)
    o.smooth.add('round_foot')
    for y in (-.075,-.025,.025,.075):
        o.rod('bolt','zinc',(-.039,y,.192),(.039,y,.192),.005,n=8)
    # Flushed apart, so that the posts share one set of meshes.
    before = set(o.obj.children)
    tip = o.inv @ Vector((*lean,0))+Vector((0,0,1))
    rot = Vector((0,0,1)).rotation_difference(tip).to_matrix() @ Matrix.Rotation(turn*pi/180,3,'Z')
    o.finish(rot)
    for child in set(o.obj.children)-before:
        child.location += Vector(place)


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
    # How each post stands: height against the usual one (m), turn off the curb (degrees), lean (m per m, MAP x and y).
    for xy,(rise,turn,*lean) in zip(spec['posts'],spec['posts_stand'],strict=True):
        blade(obj,obj.local(base(xy,rise)),turn,lean)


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
