"""Misc / pole hardware. The conduits, guy and pedestrian signal around the timber pole at (73.9,195.3).

Heights are absolute, and every foot runs below the ground, because the lawn is raised beside the curb.
Dimensions in metres.
"""
from components.street_lamps.pole.foundation import cast_base
from components.traffic_signs.panel.model import panel, rectangle
from mcity.blender.parts import Instance, Matrix, Vector, cos, direction, np, pi, sin, site


def swept(o, label, mat, path, r, n=10):
    for p,q in zip(path,path[1:]):
        o.rod(label,mat,p,q,r,n=n)


def curve(points, n=16):
    """Smooth path through the control points."""
    pts = [Vector(p) for p in points]
    pts = [2*pts[0]-pts[1],*pts,2*pts[-1]-pts[-2]]
    out = []
    for a,b,c,d in zip(pts,pts[1:],pts[2:],pts[3:]):
        for t in (i/n for i in range(n)):
            out.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return [*out,pts[-2]]


def risers():
    row = site['pole_risers']
    o = Instance('pole_risers',row['origin'])
    here = lambda p: o.local(p)
    mouths = []
    for plan,r,aim in row['pipes']:
        # The pipes bend with the pole.
        line = curve([here((*p,z)) for p,z in zip(plan,row['heights'],strict=True)],4)
        axis = (line[1]-line[0]).normalized()
        o.tube('conduit','trim',[line[0]-axis*.3,*line],r,24)
        def at(z):
            i = max(i for i,p in enumerate(line[:-1]) if p.z<=z)
            a,b = line[i:i+2]
            return a.lerp(b,(z-a.z)/(b.z-a.z))
        # Couplings near the ground, and strut clamps up the pipe.
        o.rod('coupling','trim',at(.17),at(.29),r+.008,n=24)
        for z in (.42,1.42,2.65):
            o.rod('clamp','metal',at(z),at(z+.022),r+.005,n=20)
        out = Vector((*aim,0)).normalized()
        head,hood = line[-1],r*1.28
        weatherhead(o,head,out,hood,r)
        mouths.append((head+out*hood*3.6+Vector((0,0,hood*1.5)),out,r))
    # Drip loops from the hoods to the grey guard on the pole.
    end = here(row['conduit'])
    o.beam('conduit_guard','aluminium',end,end+Vector((.05,-.072,3.9)),.062)
    for start,out,r in mouths:
        if r<.04:
            continue
        down = Vector((0,0,1))
        path = curve([start,start+out*.07-down*.13,start.lerp(end,.22)+out*.1-down*.3,start.lerp(end,.5)+out*.12-down*.38,
                      start.lerp(end,.8)+out*.05-down*.25,end+down*.03],6)
        swept(o,'cable','rubber',path,.009,8)
    guy(o,row)
    o.finish()


def guy(o, row):
    """Sidewalk guy: a strut carries the rope out from the pole, then it drops to the anchor."""
    a,b = (o.local(p) for p in row['strut'])
    way = (b-a).normalized()
    o.rod('strut','zinc',a,b,.03,n=16)
    o.rod('strut_foot','metal',a+way*.02,a+way*.1,.05,n=16)
    o.rod('strut_end','metal',b-way*.035,b+way*.03,.042,n=16)
    start,anchor = (o.local(p) for p in row['guy'])
    strain = o.local(row['strain'])
    axis = (b-start).normalized()
    for p,q in ((start,strain-axis*.09),(strain+axis*.09,b),(b,anchor)):
        o.rod('guy','wire',p,q,.0055,n=8)
    o.rod('strain_insulator','aluminium',strain-axis*.09,strain+axis*.09,.048,n=12)
    line = (anchor-b).normalized()
    t = (row['guard']-row['strut'][1][2])/line.z
    o.rod('guard','post_yellow',b+line*t,anchor-line*.12,.024,n=12)
    o.rod('anchor','metal',anchor-line*.14,anchor+line*.35,.015,n=10)


def weatherhead(o, head, out, r, pipe):
    """Cast hood of nominal size r over the end of a riser. Its mouth looks down."""
    across = Vector((-out.y,out.x,0))
    n,m = 14,6
    length,width,tall = r*5.4,r*1.95,r*3.
    verts = []
    for inner in (0,1):
        k = 1-.12*inner
        for i in range(n):
            u = i/(n-1)
            half = width*k*(max(0,1-(2*u-1)**4)**.5*.86+.14)*(1-.18*u)
            rise = tall*k*(max(0,1-(1.5*u-.55)**2)**.5*.92+.08)*(1-.25*u)
            for j in range(m+1):
                t = pi*j/m
                verts.append(head+out*(-r*1.25+length*(.5+(u-.5)*k))+across*half*cos(t)+Vector((0,0,r*1.1*u*u+rise*sin(t))))
    w = m+1
    top = lambda i,j: i*w+j
    low = lambda i,j: n*w+i*w+j
    faces = []
    for i in range(n-1):
        for j in range(m):
            faces.append((top(i,j),top(i+1,j),top(i+1,j+1),top(i,j+1)))
            faces.append((low(i,j),low(i,j+1),low(i+1,j+1),low(i+1,j)))
        faces.append((top(i,0),low(i,0),low(i+1,0),top(i+1,0)))
        faces.append((top(i,m),top(i+1,m),low(i+1,m),low(i,m)))
    for j in range(m):
        faces.append((top(0,j),top(0,j+1),low(0,j+1),low(0,j)))
        faces.append((top(n-1,j),low(n-1,j),low(n-1,j+1),top(n-1,j+1)))
    o.add('weatherhead','trim',verts,[f[::-1] for f in faces])
    o.rod('cap','trim',head-Vector((0,0,.02)),head+Vector((0,0,r*.9)),pipe+.008,n=24)


def pedestrian_post():
    """Aluminium post on an octagonal cast base, with one 16 in pedestrian head and a push button."""
    row = site['pedestrian_post']
    (x,y,seat),top,bearing = row['foot'],row['top'],row['bearing']
    pole,face = 'traffic_control/signal_support','traffic_control/signal_head'
    o = Instance('pedestrian_post',(x,y,seat),direction(bearing))
    top -= seat
    o.post('foot','concrete',0,0,-.45,-.014,.31,n=48)
    o.post('chamfer','concrete',0,0,-.014,0,.31,.295,48)
    profile = [(0,.236),(.04,.236),(.046,.226),(.078,.222),(.084,.2),(.1,.168),(.128,.13),(.17,.108),(.312,.097),
               (.318,.103),(.328,.103),(.33,.087),(.355,.087),(.358,.062)]
    cast_base(o,'pedestal','cast_alloy',profile,8)
    o.post('shaft','aluminium',0,0,.35,top,.054,n=28)
    # Clamshell bracket: a collar on the post top, a band lower down and two arms to the case.
    head = o.local(row['head'])
    mid = head.z
    o.post('collar','iron',0,0,top-.02,top+.15,.071,n=24)
    o.post('collar_cap','iron',0,0,top+.15,top+.175,.071,.05,n=24)
    for z in (7.965,8.075):
        o.post('strap','aluminium',0,0,z-seat-.011,z-seat+.011,.0565,n=28)
    # The post leans a little; the head and the button are measured where they are.
    lean = o.inv@Vector((*row['lean'],0))
    for verts,_ in o.parts.values():
        verts[:] = [Vector(v)+lean*max(0,v[2]) for v in verts]
    hx,hy = head.x-.01,head.y
    for z in (8.535,7.965):
        z -= seat
        o.rod('arm','iron',lean*z+Vector((0,.04,z)),(hx,hy+.03,z),.024,n=14)
        o.post('elbow','iron',hx,hy,min(z,mid),max(z,mid),.03,n=14)
        o.post('hub','iron',hx,hy,z-.035,z+.035,.04,n=16)
    w,h = .455,.405
    panel(o,'case','gold',-.165,0,rectangle(w-.006,h-.006,.05),depth=.163,rotation=Matrix.Identity(3),origin=head,path=face)
    panel(o,'lens','iron',-.002,0,rectangle(w-.03,h-.03,.035),depth=.015,rotation=Matrix.Identity(3),origin=head,path=face)
    panel(o,'shade','iron',-.006,0,rectangle(w,h,.048),depth=.05,rotation=Matrix.Identity(3),origin=head,path=face,
          holes=[rectangle(w-.036,h-.036,.032)])
    for z in np.linspace(-h/2+.035,h/2-.035,15):
        o.box('louvre','slate',head+Vector((.022,0,z)),(.036,w-.04,.002),path=face)
    # Button and its instruction sign, turned to the crosswalk on the north side.
    yaw = direction(8)-direction(bearing)
    turn = Matrix.Rotation(yaw,3,'Z')
    place = lambda a,b,z: turn@Vector((a,b,0))+Vector((0,0,z-seat))+lean*(z-seat)
    centre = 6.305
    board = dict(rotation=turn,origin=place(0,0,centre),path='traffic_control/sign/regulatory')
    panel(o,'button_sign','white',.066,0,rectangle(.229,.381,.022),depth=.003,**board)
    panel(o,'button_edge','iron',.069,0,rectangle(.215,.367,.018),depth=.0008,holes=[rectangle(.206,.358,.015)],**board)
    for z in (.1,-.02,-.095):
        o.box('button_rule','iron',place(.0694,0,centre+z),(.0012,.205,.006),turn,'traffic_control/sign/regulatory')
    for z,m in ((.145,'iron'),(.068,'vermilion'),(.012,'vermilion'),(-.057,'vermilion')):
        o.box('button_symbol',m,place(.0694,-.075,centre+z),(.0012,.03,.04),turn,'traffic_control/sign/regulatory')
    for z,wide in ((.155,.11),(.133,.09),(.082,.12),(.06,.11),(.024,.12),(.002,.1),(-.057,.11),(-.117,.12),(-.145,.17)):
        o.box('button_text','slate',place(.0694,.03 if z>-.1 else 0,centre+z),(.0012,wide,.009),turn,'traffic_control/sign/regulatory')
    o.rod('button','gold',place(.05,0,6.05),place(.118,0,6.05),.043,n=24)
    o.rod('button_face','metal',place(.118,0,6.05),place(.123,0,6.05),.024,n=20)
    o.finish()
