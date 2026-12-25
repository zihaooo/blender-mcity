"""Perforated sign post and anchor socket."""
import math
from mcity.blender.parts import site
from components.street_lamps.pole.foundation import grade
from components.traffic_signs.panel.model import IN, Matrix, Vector, pi, sin, cos


def perforated(o,top,count,half=IN,path='traffic_control/sign/post'):
    """Square tube with hollow walls and 7/16 inch holes on 1 inch pitch. Half is half its width."""
    # Build four pierced sheet walls. Use a regular grid around each opening
    # so each hole has a connected inner wall and the post remains hollow.
    n=12
    r=7/32*IN
    thick=.0027
    verts,faces,ids=[],[],{}
    def vertex(x,y,z):
        key=tuple(round(value,7) for value in rot @ Vector((x,y,z)))
        if key not in ids:
            ids[key]=len(verts)
            verts.append(key)
        return ids[key]
    for side in range(4):
        rot=Matrix.Rotation(side*pi/2,3,'Z')
        for i in range(count):
            center=top-(i+.5)*IN
            loops=[]
            for x in [half,half-thick]:
                outer,inner=[],[]
                for j in range(n):
                    a=(j+.5)*2*pi/n
                    u,v=cos(a),sin(a)
                    d=max(abs(u),abs(v))
                    outer.append(vertex(x,x*u/d,center+IN*.5*v/d))
                    inner.append(vertex(x,r*u,center+r*v))
                loops.append((outer,inner))
            (a,b),(c,d)=loops
            for j in range(n):
                k=(j+1)%n
                faces.extend([(a[j],a[k],b[k],b[j]),(c[k],c[j],d[j],d[k]),
                              (b[j],b[k],d[k],d[j])])
                if (i==0 and j in (1,2,3)) or (i==count-1 and j in (7,8,9)):
                    faces.append((a[k],a[j],c[j],c[k]))
    o.add('perforated_post','metal',verts,faces,path)


def joint(x,y):
    """Post of two nested tubes: x, y, joint above the ground, widths of the upper and lower tube in inches, true for a bolt at the joint."""
    return next((row for row in site['tube_joints'] if row[:2]==[x,y]),None)


def width(x,y):
    """Half the width of the tube at a sign: 1 1/2 inch, or 2 inch on the posts listed in site.json."""
    if row := joint(x,y):
        return row[3]*IN/2
    return IN if [x,y] in site['two_inch_posts'] else .75*IN


def mount(o,top,half=.75*IN):
    """Square post in a ground anchor that ends level with the finished verge."""
    path='traffic_control/sign/post'
    perforated(o,top,math.ceil(top/IN)+3,half)
    z = grade(o)
    r = half+.0036
    for s in (-1,1):
        o.box('socket','zinc',(s*r,0,z-.095),(.004,2*r+.004,.20),path=path)
        o.box('socket','zinc',(0,s*r,z-.095),(2*r-.004,.004,.20),path=path)


def slide(o,right):
    """Move the plates sideways on the post, to the right of the reader."""
    for (path,*_),(verts,_) in o.parts.items():
        if path!='traffic_control/sign/post':
            verts[:] = [Vector((v[0],v[1]+right,v[2])) for v in verts]


def plate_top(o):
    """Height of the upper edge of the highest plate built so far."""
    return max(v[2] for (path,*_),(verts,_) in o.parts.items() if path!='traffic_control/sign/post' for v in verts)


def seat(o,half):
    """Move the plates and bolts that lie on the faces of a 2 inch post onto the faces of a slimmer one."""
    d = IN-half
    shift = lambda x: x-math.copysign(d,x) if .02<abs(x)<.06 else x
    for (path,*_),(verts,_) in o.parts.items():
        if path!='traffic_control/sign/post':
            verts[:] = [Vector((shift(v[0]),v[1],v[2])) for v in verts]
    for child in o.obj.children:
        if child.type=='FONT':
            child.location.x = shift(child.location.x)


def bolted(o,top,half=.75*IN,sleeve=.30):
    """Square post in a perforated sleeve on a plate that is bolted to the walk."""
    z = grade(o)
    perforated(o,top,math.ceil((top-z-.012)/IN),half)
    footing(o,z,half,sleeve)


def footing(o,z,half=.75*IN,sleeve=.30,path='traffic_control/sign/post'):
    """Bolted plate at height z with its sleeve, for a post whose half width is given."""
    perforated(o,z+sleeve,math.floor((sleeve-.012)/IN),half+.125*IN,path)
    w,c = .075,.022
    ring = [(-w,-w+c),(-w+c,-w),(w-c,-w),(w,-w+c),(w,w-c),(w-c,w),(-w+c,w),(-w,w-c)]
    n = len(ring)
    o.add('foot_plate','zinc',[(x,y,z+h) for h in (0,.012) for x,y in ring],
          [tuple(reversed(range(n))),tuple(range(n,2*n))]+
          [(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],path)
    for x in (-.048,.048):
        for y in (-.048,.048):
            o.post('anchor','zinc',x,y,z+.012,z+.034,.006,n=10,path=path)
            o.post('anchor_nut','metal',x,y,z+.012,z+.021,.011,n=6,path=path)


def nested(o,top,at,upper,lower,bolt=False):
    """Two tubes on one hole grid. The slimmer one runs on inside the other, which ends at the joint."""
    path='traffic_control/sign/post'
    n = round((top-at)/IN)
    at = top-n*IN
    wide = lower>upper
    perforated(o,top,n+(12 if wide else 0),upper*IN/2)
    low = at if wide else at+6*IN
    perforated(o,low,math.ceil(low/IN)+3,lower*IN/2)
    if bolt:
        y,z = lower*IN/2,at-.5*IN
        for s in (-1,1):
            o.rod('bolt','zinc',(0,s*y,z),(0,s*(y+.007),z),.0105,.006,n=16,path=path)


def lean(o,z,foot):
    """Turn the finished post and plates about the axis at height z, so that the axis runs through the foot."""
    pivot = Matrix.Translation((0,0,z))
    turn = Vector((0,0,1)).rotation_difference(Vector((0,0,z))-Vector(foot)).to_matrix().to_4x4()
    M = pivot @ turn @ pivot.inverted()
    for verts,_ in o.parts.values():
        verts[:] = [M @ Vector(v) for v in verts]
    for child in o.obj.children:
        child.matrix_basis = M @ child.matrix_basis


def telescoped(o,z,drop,ground_joint):
    """Three nested tubes on one hole grid, in inches from the plate centre z.

    The 1 3/4 inch upper tube carries the plate on two bolts 21 inches apart and ends drop inches
    below its centre. A 1 1/2 inch tube slides out of it into a 1 3/4 inch ground sleeve.
    """
    path='traffic_control/sign/post'
    wide,slim = .875*IN,.75*IN
    perforated(o,z+11*IN,11+drop,wide)
    perforated(o,z-(drop-6)*IN,ground_joint-drop+12,slim)
    sleeve = z-ground_joint*IN
    perforated(o,sleeve,math.ceil(sleeve/IN)+1,wide)
    bolt = z-(drop-1.5)*IN
    o.rod('bolt','zinc',(wide,0,bolt),(wide+.007,0,bolt),.0105,.006,n=16,path=path)
