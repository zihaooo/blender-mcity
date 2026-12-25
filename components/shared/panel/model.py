"""Thin sign blanks and printed graphics. +X faces the observer, +Y reads right."""
from math import cos, sin, pi, radians, tan, acos
from mathutils import Vector, Matrix, geometry
from mcity.blender.parts import Instance, direction, base, site

IN = .0254
INK = .00035


def _simple_caps(points):
    """Clip ears on a counterclockwise outline, preserving every edge."""
    def turn(a,b,c):
        return (points[b]-points[a]).cross(points[c]-points[a])
    remaining = list(range(len(points)))
    caps = []
    while len(remaining)>2:
        for i,b in enumerate(remaining):
            a,c = remaining[i-1],remaining[(i+1)%len(remaining)]
            if turn(a,b,c)<=1.e-12:
                continue
            if any(min(turn(a,b,j),turn(b,c,j),turn(c,a,j))>=-1.e-12
                   for j in remaining if j not in (a,b,c)):
                continue
            caps.append((a,b,c))
            del remaining[i]
            break
        else:
            raise ValueError('Invalid sign outline')
    return caps


def panel(o, label, material, x, z, outline, side=1, depth=INK, holes=(), path=None,
          rotation=None, origin=(0,0,0)):
    """Closed prism, including the inner walls of letter counters."""
    loops = []
    walls = []
    flat = []
    for j,loop in enumerate([outline,*holes]):
        pts = [Vector(p) for p in loop]
        area = sum(a.x*b.y-b.x*a.y for a,b in zip(pts,pts[1:]+pts[:1]))
        if (area<0) != (j>0):
            pts.reverse()
        k = len(flat)
        walls.extend((k+i,k+(i+1)%len(pts)) for i in range(len(pts)))
        loops.append(pts)
        flat.extend(pts)
    n = len(flat)
    caps = []
    for i,j,k in geometry.tessellate_polygon(loops):
        a,b,c = flat[i],flat[j],flat[k]
        cross = (b-a).cross(c-a)
        if abs(cross)<1.e-12:
            continue
        caps.append((i,j,k) if cross>0 else (k,j,i))
    # Blender can bridge disconnected collinear segments on concave outlines
    # such as a Y or an arrowhead, leaving a zero-area triangle and a seam.
    if not holes and len(caps)!=n-2:
        caps = _simple_caps(flat)
    faces = [f[::-1] for f in caps]+[tuple(n+i for i in f) for f in caps]
    faces += [(a,b,n+b,n+a) for a,b in walls]
    v = [(side*u,side*y,z+h) for u in (x,x+depth) for y,h in flat]
    if rotation is not None:
        pivot = Vector((0,0,z))
        v = [rotation @ (Vector(p)-pivot) + pivot + Vector(origin) for p in v]
    o.add(label,material,v,faces,path)


def fillet(points,radius,steps=7):
    """Circular tangent fillets at corners of a convex sheet."""
    result = []
    pts = [Vector(p) for p in points]
    for a,b,c in zip(pts[-1:]+pts[:-1],pts,pts[1:]+pts[:1]):
        u,v = (a-b).normalized(),(c-b).normalized()
        half = acos(max(-1,min(1,u.dot(v))))/2
        r = min(radius,.49*min((a-b).length,(c-b).length)*tan(half))
        center = b+(u+v).normalized()*(r/sin(half))
        p,q = b+u*(r/tan(half))-center,b+v*(r/tan(half))-center
        result += [center+p.lerp(q,i/steps).normalized()*r for i in range(steps+1)]
    return result


def rectangle(w,h,r=.03):
    return fillet([(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)],r)


def blank(o,z,outline,mat,offset,side=1,path=None):
    panel(o,'aluminium_blank','aluminium',offset,z,outline,side,.00254,path=path)
    panel(o,'face',mat,offset+.00254,z,outline,side,path=path)
    return offset+.00254+INK


def board(o,z,w,h,mat='white',side=1,offset=.0254,inset=.009525,border=.015875,r=.0381,ink=None):
    x = blank(o,z,rectangle(w,h,r),mat,offset,side)
    def line(d):
        return rectangle(w-2*d,h-2*d,max(.006,r-d))
    panel(o,'keyline',ink or ('white' if mat=='iron' else 'iron'),x,z,line(inset),side,holes=[line(inset+border)])
    return x+INK


def diamond(o,z,mat='warning_yellow',size=.762,side=1,offset=.0254):
    def outline(inset):
        a = (size-2*inset)*.707106781
        return fillet([(-a,0),(0,-a),(a,0),(0,a)],max(.01,.047-inset))
    x = blank(o,z,outline(0),mat,offset,side)
    panel(o,'keyline','iron',x,z,outline(.0127),side,holes=[outline(.0127+.01905)])
    return x+INK


def arrow(o,x,z,tail,tip,width=.07,side=1,mat='iron'):
    a,b = Vector(tail),Vector(tip)
    u = (b-a).normalized()
    v = Vector((-u.y,u.x))
    h = b-min(2.15*width,.78*(b-a).length)*u
    wing=h-.13*width*u
    panel(o,'arrow',mat,x,z,[tuple(p+w*width*v) for p,w in
          [(a,-.5),(h,-.5),(wing,-1.4),(b,0),(wing,1.4),(h,.5),(a,.5)]],side)


def disc(o,x,y,z,r,mat='iron',side=1):
    o.rod('symbol',mat,(side*x,side*y,z),(side*(x+INK),side*y,z),r,n=48)


def stroke(o, x, z, points, width, side=1, label='stroke', mat='iron'):
    """Flat round-ended ink stroke, with mitred joints."""
    spine = [Vector(p) for p in points]
    normals = [Vector((a.y-b.y,b.x-a.x)).normalized() for a,b in zip(spine,spine[1:])]
    vec = [(a+b)*(.5*width/(1+a.dot(b))) for a,b in zip(normals[:1]+normals,normals+normals[-1:])]
    edges = [p+v for p,v in zip(spine,vec)]+[p-v for p,v in zip(spine,vec)][::-1]
    panel(o,label,mat,x,z,edges,side)


# Walking figure of W11-2 in mm from the plate centre: head (y, z, radius) and body. The 24 in plate has other proportions than the 30 in one.
# Outlines of the figures, registered on the border lines of the plates: g3012/2 to 3019/2 and g4033/2 to 4037/2; N24 2813/2 to 2816/2 and g4060/3 to 4064/3.
PEDESTRIAN = {
    24: ((-39.6,236,38),[(-19,188),(-36,176),(-50,155),(-77,80),(-151,29),(-144,14),(-58,40),(-38,60),(-29,50),(-18,9),(-18,-4),(-62,-81),(-99,-228),
         (-64,-243),(-17,-110),(13,-73),(24,-75),(98,-250),(124,-231),(77,-36),(81,27),(62,104),(72,108),(87,103),(100,10),(119,5),(121,118),(88,146),(36,175),(3,187)]),
    30: ((-56,297.5,46),[(-2,243),(-24,240),(-48,227),(-68,205),(-82,180),(-99,120),(-190,54),(-179,27),(-77,64),(-50,101),(-42,100),(-13,40),(-15,30),
         (-55,-42),(-69,-72),(-113,-262),(-64,-281),(-11,-112),(28,-66),(38,-74),(135,-287),(173,-256),(90,12),(97,45),(95,73),(72,148),(75,154),(100,154),
         (106,149),(121,36),(153,28),(149,170),(140,179),(78,211)]),
    # Orange sign at the works, g0470/2 to 0474/2.
    'work': ((-85,293,46),[(-45,235),(-76,216),(-103,183),(-113,162),(-127,112),(-137,96),(-165,73),(-224,31),(-212,4),(-119,36),(-103,47),(-77,75),(-58,56),(-38,14),
         (-48,-14),(-78,-66),(-96,-107),(-141,-316),(-89,-328),(-47,-183),(-36,-148),(-6,-108),(8,-104),(22,-118),(43,-162),(110,-327),(155,-303),(76,-32),(82,41),
         (60,109),(58,130),(66,139),(80,135),(90,112),(108,8),(138,6),(134,144),(125,162),(95,180),(27,213)])}


def pedestrian(o,x,z,side=1,size=30):
    (u,v,r),body = PEDESTRIAN[size]
    disc(o,x,u*.001,z+v*.001,r*.001,side=side)
    panel(o,'figure','iron',x,z,[(a*.001,b*.001) for a,b in body],side)


def walker(o,x,z,side=1,scale=1,flag=False):
    def shape(coords):
        panel(o,'figure','iron',x,z,[(a*scale,b*scale) for a,b in coords],side)
    if flag:
        disc(o,x,0,z+.247*scale,.06*scale,side=side)
        shape([(-.045,.18),(.043,.18),(.18,.175),(.18,.135),(.057,.12),(.057,-.045),
               (.132,-.30),(.055,-.30),(0,-.09),(-.052,-.30),(-.13,-.30),(-.057,-.045),
               (-.057,.12),(-.21,.1),(-.21,.144)])
        shape([(.165,.17),(.325,.22),(.32,.085),(.165,.042)])
        return
    disc(o,x,-.04*scale,z+.247*scale,.054*scale,side=side)
    shape([(-.037,.174),(.001,.19),(.037,.175),(.155,.09),(.16,-.018),
           (.11,-.023),(.092,.067),(.035,.097),(.053,-.03),(.157,-.228),
           (.13,-.255),(.09,-.252),(-.005,-.103),(-.074,-.248),(-.14,-.262),
           (-.157,-.237),(-.048,-.032),(-.055,.071),(-.095,.022),(-.18,-.021),
           (-.199,.016),(-.118,.079)])
