"""Common foundation and anchor geometry for surveyed roadside columns."""
from math import cos, pi, sin
from functools import lru_cache
from mathutils.bvhtree import BVHTree
from mcity.blender.parts import Matrix, ROOT, Vector, np
from components.roads.sidewalk.profile import height


@lru_cache(maxsize=1)
def finished_surface():
    # Use the same lifted, graded triangles as build_surfaces, including
    # ramps and the transition between grass and concrete at a walk.
    with np.load(ROOT/'work/site.npz') as data:
        tri = data['tri']
        vertices = data['xyz'][tri]
        vertices[:,:,2] += height(data,data['delta'][:,None],tri)
    faces = np.arange(tri.size).reshape(-1,3)
    return BVHTree.FromPolygons(vertices.reshape(-1,3).tolist(),faces.tolist(),all_triangles=True)


def grade(o):
    x,y,z = o.start
    hit = finished_surface().ray_cast((x,y,z+1),(0,0,-1),2)[0]
    if hit is None:
        raise ValueError(f'Missing foundation surface for {o.obj.name}')
    rise = max(0,hit.z-z)
    o.obj['finished_grade_m'] = rise
    return rise


def lean(o,shift,foot,head):
    """Move all parts sideways in proportion to their height above `foot`: by nothing there, by `shift` (MAP x and y) at `head`."""
    shift = o.inv @ Vector((*shift,0))
    at = lambda z: shift*max(z-foot,0)/(head-foot)
    for verts,_ in o.parts.values():
        verts[:] = [Vector(p)+at(p[2]) for p in verts]
    for child in o.obj.children:
        child.location += at(child.location.z)


def pier(o,height,radius,depth=.18,path=None,centre=(0,0)):
    bevel = .016
    o.smooth |= {'foot','chamfer'}
    o.post('foot','concrete',*centre,-depth,height-bevel,radius,n=48,path=path)
    o.post('chamfer','concrete',*centre,height-bevel,height,radius,radius-bevel,48,path)


def anchor(o,x,y,seat,top,r,mat='zinc',plate=.034,end=None):
    """Bolt through a raised plate. Lower nut supports the plate across the air gap. end: height of its tip above the plate."""
    o.post('stud',mat,x,y,seat-.014,top+(2.7*r if end is None else end),r,n=12)
    for z in (top+.32*r,top-plate-1.83*r):
        o.post('anchor_nut','metal',x,y,z,z+1.51*r,1.74*r,n=6)
    for z in (top,top-plate-.32*r):
        o.post('washer',mat,x,y,z,z+.32*r,1.96*r,n=20)


def flange(o,seat,r,sides=4,mat='metal',bearing=0):
    """Raised square or hexagonal plate with four or six exposed hold-downs."""
    size = r+.063
    reach = (size-.041)/cos(pi/sides)
    top = seat+.091
    if sides==4:
        o.box('flange',mat,(0,0,top-.017),(size*2,size*2,.034),
              Matrix.Rotation(bearing,3,'Z'))
    else:
        o.rod('flange',mat,(0,0,top-.034),(0,0,top),size/cos(pi/sides),
              n=sides,phase=pi/sides+bearing)
    for j in range(sides):
        a = (2*j+1)*pi/sides+bearing
        anchor(o,reach*cos(a),reach*sin(a),seat,top,.017)
    o.post('weld',mat,0,0,top,top+.017,r+.014,r,n=32)
    return top


def cast_base(o,label,material,profile,n=32,path=None):
    """Turn a solid section specified as ascending (height, radius) pairs."""
    vertices = [(r*cos(2*pi*i/n),r*sin(2*pi*i/n),h) for h,r in profile for i in range(n)]
    last = len(vertices)-n
    faces = [tuple(reversed(range(n))),tuple(range(last,last+n))]
    for k in range(0,last,n):
        for i in range(n):
            a,b = k+i,k+(i+1)%n
            faces.append((a,b,b+n,a+n))
    o.add(label,material,vertices,faces,path)
