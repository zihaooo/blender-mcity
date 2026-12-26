"""Traffic controller cabinet of one make: twelve stand on the site, bare or wrapped in print.

Local frame: origin on the ground below the centre, +X faces the door, +Y right as seen from there.
Heights below count from the top of the concrete base. The body was measured at four cabinets in both drives
and agrees within 1 cm; the fronts of six cabinets carry the same door."""
from components.shared.curves import smooth
from math import cos, pi, sin
import bpy
from mathutils import Matrix, Vector

DEPTH,WIDTH,LIP,DOOR = .66,1.116,.052,.032     # LIP and DOOR: how far roof and door stand out in front
EAVES,BACK,FRONT = 1.844,1.921,1.958    # lower edge of the roof, its top at the back and at the front
_extent = {}


def leaned(slope):
    """Rotation of a cabinet that stands out of plumb: rise of its base towards +X and +Y."""
    a,b = slope
    x,y = Vector((1,0,a)).normalized(),Vector((0,1,b))
    y = (y-x*y.dot(x)).normalized()
    return Matrix((x,y,x.cross(y))).transposed()


class Sheet:
    """Collects flat pieces drawn as if they faced +X, to be hung on any wall."""
    def __init__(self):
        self.parts = []

    def add(self, label, mat, verts, faces, path=None):
        self.parts.append((label,mat,verts,faces))

    def hang(self, o, wall):
        """wall: a point and the outward direction. The drawing's Y runs to the right as seen from outside."""
        at,out = (Vector(p) for p in wall)
        right = Vector((0,0,1)).cross(out)
        for label,mat,verts,faces in self.parts:
            o.add(label,mat,[at+out*d+right*u+Vector((0,0,h)) for d,u,h in verts],faces)


def legend(o, words, wall, u, z, width, height, mat, turn=None):
    """Line of type, stretched to a measured size. u, z: its middle on the wall."""
    at,out = (Vector(p) for p in wall)
    right = Vector((0,0,1)).cross(out)
    obj = o.text(words,(0,0,0),.1,mat)
    if words not in _extent:
        mesh = bpy.data.meshes.new_from_object(obj)
        xs,ys = zip(*((v.co.x,v.co.y) for v in mesh.vertices))
        bpy.data.meshes.remove(mesh)
        _extent[words] = min(xs),max(xs),min(ys),max(ys)
    x0,x1,y0,y1 = _extent[words]
    a,b = width/(x1-x0),height/(y1-y0)
    turn = turn or Matrix.Identity(3)
    obj.scale = a,b,1
    obj.rotation_euler = (turn @ Matrix((right,Vector((0,0,1)),out)).transposed()).to_euler()
    obj.location = turn @ (at+right*(u-a*(x0+x1)/2)+Vector((0,0,z-b*(y0+y1)/2))+out*.0016)


def pad(o, s, margins):
    """Concrete base with a worn upper edge. margins: how far it reaches past the body at back, front, -Y and +Y."""
    back,front,left,right = margins
    verts = []
    for inset,z in ((0,s-.5),(0,s-.018),(.016,s)):
        x0,x1 = -DEPTH/2-back+inset,DEPTH/2+front-inset
        y0,y1 = -WIDTH/2-left+inset,WIDTH/2+right-inset
        verts += [(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)]
    faces = [(3,2,1,0),(8,9,10,11)]+[(j+i,j+(i+1)%4,j+4+(i+1)%4,j+4+i) for j in (0,4) for i in range(4)]
    o.add('pad','concrete',verts,faces)


def shell(o, s, margins, paint='aluminium'):
    """Base, body, sloping roof and door with its fittings."""
    pad(o,s,margins)
    o.box('case',paint,(0,0,s+EAVES/2),(DEPTH,WIDTH,EAVES))
    o.box('roof_seam','iron',(0,0,s+EAVES-.003),(DEPTH+.002,WIDTH+.002,.005))
    x0,x1 = -DEPTH/2-.002,DEPTH/2+LIP
    v = [(x,y*(WIDTH/2+.002),s+z) for y in (-1,1) for x,z in ((x0,EAVES),(x1,EAVES),(x1,FRONT),(x0,BACK))]
    o.add('roof',paint,v,[(0,1,2,3),(7,6,5,4),*((i+4,(i+1)%4+4,(i+1)%4,i) for i in range(4))])
    # One door over the whole front, on a dark seal. It ends 10 cm above the base.
    x = DEPTH/2
    o.box('door_seal','rubber',(x+.003,0,s+.960),(.008,WIDTH-.030,1.702))
    o.box('door',paint,(x+DOOR/2+.0015,.002,s+.9575),(DOOR-.003,1.110,1.715))
    x += DOOR
    # Shallow box with its own lock, above the middle of the door.
    o.box('door_pocket',paint,(x+.015,.001,s+1.2665),(.032,.369,.181))
    o.rod('pocket_lock','zinc',(x+.030,-.130,s+1.260),(x+.033,-.130,s+1.260),.008,n=14)
    # Four columns of pressed louvres and the screw above them.
    for y in (-.153,-.051,.051,.153):
        for i in range(12):
            z = s+.190+.0262*i
            v = [(x-.001,y-.038,z),(x+.010,y-.038,z),(x-.001,y-.038,z+.019),(x-.001,y+.038,z),(x+.010,y+.038,z),(x-.001,y+.038,z+.019)]
            o.add('louvre',paint,v,[(0,1,2),(5,4,3),(1,4,5,2),(3,4,1,0),(0,2,5,3)])
    o.rod('door_screw','metal',(x-.002,-.005,s+.555),(x+.003,-.005,s+.555),.007,n=10)
    # Key lock beside the handle, between two small screws.
    for d,r in ((-.058,.005),(0,.012),(.058,.005)):
        o.rod('key_lock','metal',(x-.002,-.420,s+.965+d),(x+.004,-.420,s+.965+d),r,n=12)
    # Handle: a lock plate with two arms and a bar that hangs down in front of it.
    y = -.480
    o.box('lock_plate',paint,(x+.004,y,s+.900),(.010,.036,.150))
    o.tube('door_handle','aluminium',[(x+.005,y,s+.955),(x+.052,y,s+.955),(x+.062,y,s+.945),(x+.062,y,s+.735)],.009,10)
    o.rod('door_handle','aluminium',(x+.005,y,s+.850),(x+.062,y,s+.850),.005,n=10)
    o.smooth |= {'door_handle','wall_pole','radome','radome_cap','conduit','horn_driver','camera'}


def side_box(o, s, side, place, z, depth, handles=(), paint='aluminium', gap=0):
    """Steel box on an end wall. place: its two ends in X, the first one with the lock. z: bottom and top.
    depth: from the wall to the face of the door. handles: heights of the two turning handles of the tall box; the small one has a
    plain lock. gap: room between wall and box, which then hangs on four spacers."""
    a,b = place
    lo,hi = z
    n = 1 if side=='+' else -1
    wall = WIDTH/2
    mid,width = (a+b)/2,abs(b-a)
    y = lambda d: n*(wall+d)
    less = .040 if gap else .008        # the door of a box on spacers overlaps its body by 2 cm at top and bottom
    o.box('side_box',paint,(mid,y((gap+depth-.034)/2),s+(lo+hi)/2),(width-.008,depth-.034-gap,hi-lo-less))
    if gap:
        for e in (-1,1):
            for h in (lo+.12,hi-.12):
                o.box('side_box_spacer','zinc',(mid+e*(width/2-.09),y(gap/2),s+h),(.04,gap,.04))
    o.box('side_box_seal','rubber',(mid,y(depth-.030),s+(lo+hi)/2),(width-.012,.008,hi-lo-.012))
    o.box('side_box_door',paint,(mid,y(depth-.013),s+(lo+hi)/2),(width,.026,hi-lo))
    d = 1 if b>a else -1
    for h in handles:
        x = a+d*.055
        o.rod('box_handle','aluminium',(x,y(depth),s+h),(x,y(depth+.030),s+h),.014,n=12)
        o.beam('box_handle','aluminium',(x,y(depth+.026),s+h+.008),(x+d*.010,y(depth+.026),s+h-.095),.016,.012)
    if handles:
        # Drip cap over the door. A box that stands off the wall has it only there.
        inner = depth-.045 if gap else -.002
        o.box('box_eave',paint,(mid,y((inner+depth+.018)/2),s+hi+.004),(width+.006,depth+.018-inner,.008))
    else:
        # Lock and two screws of the plain door.
        for h,r in ((-.062,.006),(0,.010),(.062,.006)):
            o.rod('box_lock','metal',(a+d*.070,y(depth),s+(lo+hi)/2+h),(a+d*.070,y(depth+.006),s+(lo+hi)/2+h),r,n=10)
        # Hinge: a dark slot with three knuckles.
        o.box('box_slot','iron',(b+d*.001,y(depth-.030),s+(lo+hi)/2),(.004,.014,.74*(hi-lo)))
        for h in (-.335,0,.335):
            z = s+(lo+hi)/2+h*(hi-lo)
            o.post('box_hinge','zinc',b+d*.004,y(depth-.030),z-.012,z+.012,.007,n=10)


def pipe(o, side, path, r):
    """Conduit beside an end wall. path: X, distance from the wall, height over the ground."""
    n = 1 if side=='+' else -1
    o.tube('conduit','aluminium',smooth([(x,n*(WIDTH/2+d),z) for x,d,z in path]),r,14)


def wall_mount(o, s, side, x, reach, top):
    """Bracket on an end wall with a bent pole that rises past the roof."""
    n = 1 if side=='+' else -1
    y = lambda d: n*(WIDTH/2+d)
    where = 'roadside_unit/mount'
    for z in (1.675,1.822):
        o.box('mount_plate','zinc',(x,y(.004),s+z),(.106,.008,.024),path=where)
        for e in (-1,1):
            o.rod('mount_bolt','zinc',(x+e*.042,y(.006),s+z),(x+e*.042,y(.018),s+z),.009,n=6,path=where)
    o.box('mount_plate','zinc',(x,y(.004),s+1.7485),(.052,.008,.124),path=where)
    for e in (-1,1):
        o.box('mount_cheek','zinc',(x+e*.024,y(.030),s+1.742),(.005,.052,.105),path=where)
    pts = [(.020,1.715),(.045,1.735),(reach-.050,1.795),(reach-.018,1.835),(reach-.003,1.885),(reach,1.94),(reach,top)]
    o.tube('wall_pole','trim',smooth([(x,y(d),s+z) for d,z in pts]),.017,14,path=where)


def flat_antenna(o, s, side, x, face, z=2.148):
    """White sector antenna. face: distance of its front from the wall."""
    n = 1 if side=='+' else -1
    y = lambda d: n*(WIDTH/2+d)
    pole = face-.085
    wall_mount(o,s,side,x,pole,z+.03)
    where = 'roadside_unit/antenna'
    o.box('antenna','trim',(x,y(face-.017),s+z),(.178,.034,.336),path=where)
    for h in (-.062,-.022):
        o.box('antenna_clamp','metal',(x,y(face-.066),s+z+h),(.060,.075,.012),path=where)
        for e in (-1,1):
            o.rod('antenna_bolt','metal',(x+e*.024,y(pole+.02),s+z+h),(x+e*.024,y(pole-.055),s+z+h),.004,n=6,path=where)


def radio(o, s, side, x):
    """Outdoor radio with two rod antennas on a bent pole."""
    n = 1 if side=='+' else -1
    y = lambda d: n*(WIDTH/2+d)
    wall_mount(o,s,side,x,.145,2.13)
    where = 'roadside_unit/antenna'
    o.box('radio','trim',(x,y(.180),s+2.100),(.146,.040,.196),path=where)
    o.box('antenna_clamp','metal',(x,y(.152),s+2.110),(.060,.040,.050),path=where)
    for e in (-1,1):
        o.post('rod_antenna','trim',x+e*.050,y(.180),s+2.19,s+2.36,.008,n=10,path=where)


def pot_radio(o, s, side, x):
    """White pot under a vented cap on a wall arm."""
    n = 1 if side=='+' else -1
    y = lambda d: n*(WIDTH/2+d)
    where = 'roadside_unit/antenna'
    o.box('arm_plate','trim',(x,y(.004),s+1.750),(.070,.008,.170),path=where)
    v = [(x+e*.022,y(d),s+z) for e in (-1,1) for d,z in ((.006,1.808),(.245,1.808),(.245,1.788),(.110,1.770),(.006,1.700))]
    o.add('pot_arm','trim',v,[f[::n] for f in ((0,1,2,3,4),(9,8,7,6,5),*((i+5,(i+1)%5+5,(i+1)%5,i) for i in range(5)))],path=where)
    c = y(.245)
    o.post('radome_cap','trim',x,c,s+1.700,s+1.752,.125,.120,32,path=where)
    o.post('radome_cap','trim',x,c,s+1.752,s+1.778,.120,.098,32,path=where)
    o.post('radome','trim',x,c,s+1.542,s+1.700,.092,.099,32,path=where)
    for i in range(28):
        a = 2*pi*i/28
        p = Vector((x+.1215*cos(a),c+.1215*sin(a),s+1.729))
        o.box('radome_vent','slate',p,(.006,.009,.028),Matrix.Rotation(a,3,'Z'),path=where)
    q = [(x,y(d),z) for d,z in ((.050,1.720),(.085,1.640),(.120,1.550),(.160,1.505),(.200,1.500),(.235,1.518),(.245,1.550))]
    o.tube('radio_cable','wire',smooth([(a,b,s+z) for a,b,z in q]),.0035,6,path=where)


def horn(o, s, side, x):
    """Small horn loudspeaker on an end wall, turned down and a little towards the door."""
    n = 1 if side=='+' else -1
    back,mouth = Vector((x-.069,n*.663,s+1.552)),Vector((x-.020,n*.820,s+1.420))
    d = (mouth-back).normalized()
    right = d.cross(Vector((0,0,1))).normalized()
    up = right.cross(d)
    o.rod('horn_driver','trim',back-d*.020,back+d*.060,.040,.044,20)
    v = []
    for k,w,h in ((.030,.040,.040),(.090,.047,.040),(.150,.062,.044),(.190,.082,.050),(.205,.090,.055)):
        v += [back+d*k+right*a*w+up*b*h for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
    m = len(v)
    f = [(0,1,2,3)[::-1]]+[(j+i,j+(i+1)%4,j+4+(i+1)%4,j+4+i) for j in range(0,m-4,4) for i in range(4)]
    v += [v[m-4+i].lerp(back+d*.205,.10) for i in range(4)]+[back+d*.120+right*a*.030+up*b*.026 for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
    f += [(m-4+i,m-4+(i+1)%4,m+(i+1)%4,m+i) for i in range(4)]+[(m+i,m+(i+1)%4,m+4+(i+1)%4,m+4+i) for i in range(4)]+[(m+4,m+5,m+6,m+7)]
    o.add('horn','trim',v,[q[::-1] for q in f])
    o.rod('horn_phase','trim',back+d*.118,back+d*.165,.014,.020,14)
    o.box('horn_foot','trim',(x,n*(WIDTH/2+.006),s+1.480),(.050,.012,.080))
    o.rod('horn_foot','trim',(x,n*(WIDTH/2+.008),s+1.480),(x-.052,n*(WIDTH/2+.100),s+1.505),.011,n=10)


def camera(o, s, side, foot, look):
    """Bullet camera with a sun shield on top of the side box. foot: X, distance from the wall, height. look: where its lens points."""
    n = 1 if side=='+' else -1
    where = 'roadside_unit/sensor/camera_bullet'
    x,d,z = foot
    c = Vector((x,n*(WIDTH/2+d),s+z))
    v = Vector((look[0],n*look[1],0)).normalized()
    o.box('camera_foot','trim',c+Vector((0,0,.022)),(.092,.056,.044),path=where)
    o.rod('camera_foot','trim',c+Vector((0,0,.040)),c+Vector((0,0,.075)),.020,n=14,path=where)
    p = c+Vector((0,0,.098))
    o.rod('camera','trim',p-v*.055,p+v*.085,.037,n=24,path=where)
    o.rod('camera_lens','iron',p+v*.085,p+v*.088,.030,n=24,path=where)
    ring = [Vector((0,0,1))*cos(a)+v.cross(Vector((0,0,1)))*sin(a) for a in (pi*(i/16-.5)*1.1 for i in range(17))]
    pts = [p+v*k+r*q for k in (-.040,.112) for r in (.042,.039) for q in ring]
    f = []
    for i in range(16):
        a,b,e,g = i,17+i,34+i,51+i
        f += [(a,a+1,e+1,e),(b,g,g+1,b+1),(a,b,b+1,a+1),(e,e+1,g+1,g)]
    f += [(0,34,51,17),(16,33,67,50)]
    o.add('camera_shield','trim',pts,f,path=where)


def puck(o, s, side, x, y):
    """Small white antenna on the roof."""
    top = s+BACK+(FRONT-BACK)*(x+DEPTH/2)/(DEPTH+LIP)
    o.post('puck','trim',x,y,top-.004,top+.022,.029,.024,20,path='roadside_unit/antenna')


def ground_box(o, s, side, x, d, z, size):
    """Small box on a stub beside the base. z: bottom and top."""
    n = 1 if side=='+' else -1
    y = n*(WIDTH/2+d)
    w,depth = size
    o.box('ground_box','aluminium',(x,y,s+(z[0]+z[1])/2),(w,depth,z[1]-z[0]))
    o.rod('ground_stub','metal',(x,n*(WIDTH/2-.02),s+z[1]-.030),(x,y,s+z[1]-.030),.022,n=14)
    o.tube('ground_stub','metal',[(x,y,s+z[0]+.01),(x,y,s+z[0]-.03),(x,y-n*.05,s+z[0]-.09),(x,y-n*.06,s+z[0]-.30)],.018,12)


def strut(o, s, side, x, z, width):
    """Channel that holds a conduit off the wall."""
    n = 1 if side=='+' else -1
    o.box('strut','iron',(x,n*(WIDTH/2+.012),s+z),(width,.024,.041))
    o.box('conduit_strap','iron',(x,n*(WIDTH/2+.055),s+z),(.066,.070,.022))


def receiver(o, s, side, x):
    """Satellite antenna on a bent arm beside the door corner; the arm starts under the roof."""
    n = 1 if side=='+' else -1
    y = lambda d: n*(WIDTH/2+d)
    where = 'roadside_unit/antenna'
    z = s+FRONT
    o.rod('antenna_mount','trim',(x,y(-.010),z-.17),(x,y(.097),z-.1),.013,path=where)
    o.post('antenna_mount','trim',x,y(.097),z-.108,z+.105,.013,path=where)
    o.post('receiver','trim',x,y(.097),z+.1,z+.19,.026,n=16,path=where)
    for h in (.112,.146):
        o.post('receiver','trim',x,y(.097),z+h,z+h+.014,.05,n=20,path=where)


def cord(o, s, side, pts, r=.006, mat='wire'):
    """Loose cable. Points: X, distance outwards from the middle of the cabinet, height."""
    n = 1 if side=='+' else -1
    o.tube('cord',mat,smooth([(x,n*d,s+z) for x,d,z in pts]),r,8)


def label(o, s, side, x, z, w, h):
    """Pale sticker on an end wall or on the edge of the roof above it."""
    n = 1 if side=='+' else -1
    d = WIDTH/2+(.002 if z>EAVES else 0)
    o.box('label','print_pale',(x,n*(d+.0008),s+z),(w,.0016,h))


def plug(o, s, side, x, d, z, r):
    """Flat plug in the end face of a side box. x: that face, d: distance from the wall."""
    y = (1 if side=='+' else -1)*(WIDTH/2+d)
    o.rod('box_plug','case_grey',(x,y,s+z),(x+(.003 if x>0 else -.003),y,s+z),r,n=24)


FITTINGS = {'plug':plug,'puck':puck,'strut':strut,'receiver':receiver,'ground_box':ground_box,'cord':cord,'label':label,'box':side_box,'antenna':flat_antenna,'radio':radio,'pot':pot_radio,'horn':horn,'camera':camera}


def fit(o, s, rows):
    """Everything that hangs on the two end walls, from the layout."""
    for kind,side,*rest in rows:
        if kind=='pipe':
            path,r = rest
            pipe(o,side,[(x,d,s+z) for x,d,z in path],r)
        else:
            FITTINGS[kind](o,s,side,*rest)
