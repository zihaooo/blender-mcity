"""Common foundation and anchor geometry for surveyed roadside columns."""
from math import cos, pi, sin
from functools import lru_cache
from mathutils.bvhtree import BVHTree
from mcity.blender.parts import Matrix, ROOT, np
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


def pier(o,height,radius,depth=.18,path=None):
    bevel = .016
    o.post('foot','concrete',0,0,-depth,height-bevel,radius,n=48,path=path)
    o.post('chamfer','concrete',0,0,height-bevel,height,radius,radius-bevel,48,path)


def anchor(o,x,y,seat,top,r,mat='zinc'):
    """Bolt through a raised plate. Lower nut supports the plate across the air gap."""
    o.post('stud',mat,x,y,seat-.014,top+2.7*r,r,n=12)
    for z in (top+.32*r,top-.034-1.83*r):
        o.post('anchor_nut','metal',x,y,z,z+1.51*r,1.74*r,n=6)
    for z in (top,top-.034-.32*r):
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


# Shared by the pedestrian signals and solar warning assemblies.
def pedestal(o,base,mat,path=None):
    profile = [(0,.228),(.037,.228),(.046,.217),(.051,.192),(.060,.190),
               (.073,.206),(.091,.205),(.105,.182),(.120,.148),(.145,.118),
               (.172,.099),(.308,.086),(.321,.092),(.349,.091),(.361,.073),(.393,.065)]
    cast_base(o,'pedestal',mat,[(base+h,r) for h,r in profile],16,path)
    for j in range(4):
        a = pi/4+j*pi/2
        x,y = .202*cos(a),.202*sin(a)
        o.post('washer','zinc',x,y,base+.038,base+.043,.019,n=16,path=path)
        o.post('stud','metal',x,y,base+.043,base+.061,.013,n=6,path=path)
    for j in range(8):
        a = pi*j/4
        o.rod('rib',mat,(.143*cos(a),.143*sin(a),base+.12),
              (.086*cos(a),.086*sin(a),base+.31),.012,.006,n=8,path=path)
    o.post('collar',mat,0,0,base+.358,base+.373,.079,n=32,path=path)
