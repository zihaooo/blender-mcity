"""Portable base of slotted steel channel under a 2 inch post. Dimensions in metres."""
from mcity.blender.parts import base, site
from components.traffic_signs.panel.model import IN, Matrix, Vector, pi, sin, cos
from .support import perforated

PATH = 'traffic_control/sign/post'
S = 1.625*IN        # channel, square outside
GAUGE = .0027
PLATE = .006        # fitting plates


def channel(o,a,b,up):
    """Channel from a to b along its underside, open side up, with 1 1/8 inch slots on 2 inch pitch in its back."""
    t = (b-a).normalized()
    n = (up-up.dot(t)*t).normalized()
    w = n.cross(t)
    h,g,lip,s = S/2,GAUGE,.011,.0071
    ring = [(-h,0),(-s,0),(s,0),(h,0),(h,S),(lip,S),(lip,S-.0095),(lip+g,S-.0095),(lip+g,S-g),(h-g,S-g),
            (h-g,g),(s,g),(-s,g),(-h+g,g),(-h+g,S-g),(-lip-g,S-g),(-lip-g,S-.0095),(-lip,S-.0095),(-lip,S),(-h,S)]
    length,m = (b-a).length,len(ring)
    count = round(length/(2*IN))
    pitch = length/count
    stations = [0]
    for i in range(count):
        c = (i+.5)*pitch
        stations += [c-.5625*IN,c+.5625*IN]
    stations.append(length)
    verts = [a+t*d+w*u+n*v for d in stations for u,v in ring]
    faces = [tuple(reversed(range(m))),tuple(range(len(verts)-m,len(verts)))]
    for i in range(len(stations)-1):
        p,q = i*m,(i+1)*m
        slot = i%2==1
        faces += [(p+j,p+(j+1)%m,q+(j+1)%m,q+j) for j in range(m) if not (slot and j in (1,11))]
        if slot:
            faces += [(p+11,p+2,q+2,q+11),(p+1,p+12,q+12,q+1),(p+2,p+11,p+12,p+1),(q+11,q+2,q+1,q+12)]
    o.add('channel','zinc',verts,faces,PATH)


def tee(o,at,along,out,up):
    """Flat fitting on the channels, with three holes along the bar and two over the arm."""
    size,n = 1.75*IN,12
    cells = [(-1,0),(0,0),(1,0),(0,1),(0,2)]
    verts,faces,ids = [],[],{}
    def vertex(u,v,z):
        key = tuple(round(c,7) for c in at+along*u+out*v+up*z)
        if key not in ids:
            ids[key] = len(verts)
            verts.append(key)
        return ids[key]
    for i,j in cells:
        rings = []
        for z in (0,PLATE):
            outer,inner = [],[]
            for k in range(n):
                u,v = cos((k+.5)*2*pi/n),sin((k+.5)*2*pi/n)
                d = max(abs(u),abs(v))
                outer.append(vertex((i+.5*u/d)*size,(j+.5*v/d)*size,z))
                inner.append(vertex(i*size+.0071*u,j*size+.0071*v,z))
            rings.append((outer,inner))
        (a,b),(c,d) = rings
        for k in range(n):
            l = (k+1)%n
            faces += [(c[k],c[l],d[l],d[k]),(a[l],a[k],b[k],b[l]),(b[l],b[k],d[k],d[l])]
            x,y = ((1,0),(0,1),(-1,0),(0,-1))[(k+2)//3%4]
            if (i+x,j+y) not in cells:
                faces.append((a[k],a[l],c[l],c[k]))
    if along.cross(out).dot(up)<0:
        faces = [tuple(reversed(f)) for f in faces]
    o.add('tee_plate','zinc',verts,faces,PATH)


def frame(x,y):
    """The base of the sign at (x,y), or None."""
    return next((row for row in site['portable_bases'] if row['sign']==[x,y]),None)


def axes(o,row):
    b = row['bearing']*pi/180
    u,v = Vector((sin(b),cos(b),0)),Vector((cos(b),-sin(b),0))
    p = Vector((*row['post'],0))
    ends = [o.local(base((p+s*u).xy,-row['sink'])) for s in row['bar']]
    at = lambda s: ends[0].lerp(ends[1],(s-row['bar'][0])/(row['bar'][1]-row['bar'][0]))
    return p,u,v,at


def upright(o,z,rise,row):
    """Post with its bolted foot, standing straight on the bar. Lean it with the sign afterwards."""
    foot = axes(o,row)[3](0)+Vector((0,0,S))
    low = z-(Vector((0,0,z))-foot).length
    count = round((z+rise-low)/IN)
    perforated(o,low+count*IN,count,IN)
    along = o.inv @ axes(o,row)[1]
    M = Matrix.Rotation(pi/2 if abs(along.y)>abs(along.x) else 0,3,'Z')
    face = IN+PLATE
    for s in (-1,1):
        o.box('post_base','zinc',M @ Vector((s*(face-PLATE/2),0,low+.052)),(PLATE,S,.104),M,PATH)
        o.box('post_base','zinc',M @ Vector((s*(face+.014),0,low+PLATE/2)),(.028,S,PLATE),M,PATH)
    for h in (.028,.083):
        o.rod('bolt','zinc',M @ Vector((-face-.018,0,low+h)),M @ Vector((face+.012,0,low+h)),.0063,n=12,path=PATH)
        for a,b in ((-face-.010,-face),(face,face+.010)):
            o.rod('nut','zinc',M @ Vector((a,0,low+h)),M @ Vector((b,0,low+h)),.0108,n=6,path=PATH)
    return foot


def stand(o,row):
    """One 48 inch bar and two 24 inch arms at their measured stations along it."""
    up = Vector((0,0,1))
    p,u,v,at = axes(o,row)
    U,V = o.inv @ u,o.inv @ v
    channel(o,at(row['bar'][0]),at(row['bar'][1]),up)
    for name,side in (('right',1),('left',-1)):
        s = row[name]
        a = at(s)+side*V*S/2
        b = o.local(base((p+s*u+side*(S/2+24*IN)*v).xy))+up*row['lift'][name=='left']
        channel(o,a,b,up)
        tee(o,at(s)+up*S,U,side*V,up)
        if row['rods']:
            t = (b-a).normalized()
            n = (up-up.dot(t)*t).normalized()
            top = b-.04*t+n*S
            o.box('rod_washer','zinc',top+n*.003,(S,S,.006),o.inv @ Matrix.Rotation(-row['bearing']*pi/180,3,'Z'),PATH)
            o.rod('threaded_rod','zinc',top-n*.03,top+n*.105,.0063,path=PATH)
            o.rod('nut','zinc',top+n*.006,top+n*.017,.0108,n=6,path=PATH)
