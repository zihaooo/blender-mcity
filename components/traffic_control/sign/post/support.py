"""Perforated sign post and anchor socket."""
import math
import bmesh
from mcity.blender.parts import bpy, materials, mesh_library, site, uv_map
from components.shared.surface import grade
from components.shared.panel.model import IN, Matrix, Vector, pi, sin, cos


STEP = 6        # inches: the hidden end of a buried tube runs on to the next full step, so that many posts share one mesh


def pierced(half,count):
    """Square tube with hollow walls and 7/16 inch holes on 1 inch pitch, upright, its upper end at height 0. Half is half its width."""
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
            center=-(i+.5)*IN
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
    return verts,faces


def perforated(o,top,count,half=IN,path='traffic_control/sign/post',buried=False,own=False):
    """Tube with `count` holes on each side below the height top. Tubes of one width and length share a straight mesh with its origin at
    the upper end; a lean belongs to the object. buried: the lower end is in the ground, so the length may grow to the next STEP.
    own: a mesh of its own among the parts, for a caller that shears them."""
    if own:
        verts,faces = pierced(half,count)
        o.add('perforated_post','metal',[(x,y,z+top) for x,y,z in verts],faces,path)
        return
    if buried:
        count = math.ceil(count/STEP)*STEP
    key = 'perforated_post',round(half/IN,4),count
    mesh = mesh_library.get(key)
    if mesh is None:
        verts,faces = pierced(half,count)
        mesh = bpy.data.meshes.new(f'perforated_post_{2*half/IN:g}x{count}_inch')
        mesh.from_pydata(verts,[],faces)
        if mesh.validate():
            raise ValueError(mesh.name)
        mesh.update()
        uv_map(mesh)
        mesh.materials.append(materials[o.made_of(path,'perforated_post','metal')])
        mesh_library[key] = mesh
    before = sum('_perforated_post' in child.name for child in o.obj.children)
    o.attach('perforated_post'+(f'_{before+1}' if before else ''),mesh,path).location = 0,0,top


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
    perforated(o,top,math.ceil(top/IN)+3,half,buried=True)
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


def crease(o,bend):
    """Fold the plate along the post: both sides go back by this angle in degrees. Outlines that cross the fold are cut there."""
    slope = math.tan(math.radians(bend))
    for (path,*_),(verts,faces) in o.parts.items():
        if path=='traffic_control/sign/post':
            continue
        bm = bmesh.new()
        points = [bm.verts.new(v) for v in verts]
        for face in faces:
            bm.faces.new([points[i] for i in face])
        bmesh.ops.bisect_plane(bm,geom=[*bm.verts,*bm.edges,*bm.faces],dist=1e-6,plane_co=(0,0,0),plane_no=(0,1,0))
        bm.verts.index_update()
        verts[:] = [Vector((v.co.x-abs(v.co.y)*slope,v.co.y,v.co.z)) for v in bm.verts]
        faces[:] = [tuple(v.index for v in face.verts) for face in bm.faces]
        bm.free()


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
    perforated(o,top,math.ceil((top-z-.012)/IN),half,buried=True)
    footing(o,z,half,sleeve)


def coupled(o,top,half=.75*IN):
    """Square post that breaks away: it stands on a short stub, and each of the two ends in a plate with a collar. Four bolts hold the plates."""
    path = 'traffic_control/sign/post'
    z = grade(o)
    perforated(o,z+.105,8,half,buried=True)
    perforated(o,top,math.floor((top-z-.137)/IN),half)
    for a,b,w in ((.095,.115,half+.008),(.115,.130,.066),(.136,.151,.066),(.151,.170,half+.008)):
        o.box('coupling','zinc',(0,0,z+(a+b)/2),(2*w,2*w,b-a),path=path)
    for x in (-.049,.049):
        for y in (-.049,.049):
            o.post('coupling_bolt','metal',x,y,z+.107,z+.162,.007,n=6,path=path)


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
    perforated(o,low,math.ceil(low/IN)+3,lower*IN/2,buried=True)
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
    perforated(o,sleeve,math.ceil(sleeve/IN)+1,wide,buried=True)
    bolt = z-(drop-1.5)*IN
    o.rod('bolt','zinc',(wide,0,bolt),(wide+.007,0,bolt),.0105,.006,n=16,path=path)
