"""Single and double parking meters on 2 inch perforated posts. Dimensions in metres.

Local +X faces the walker who pays, +Y reads right, heights are above the walk. The shape was read from
views unrolled at the axis of each meter: the blue one at g4981/2, g4974/2 and N24 3307/4, the black one
at g4987/2 and N24 3318/2, the double one at N24 3332/4 and 3318/2.
"""
from math import cos, pi, sin
from components.street_lamps.pole.foundation import cast_base
from components.traffic_signs.panel.model import INK, IN, disc, panel, rectangle, stroke
from components.traffic_signs.post.support import footing, grade
from mcity.blender.parts import Instance, Matrix, Vector, base, direction, site


def loft(o, label, mat, sections, n=5):
    """Closed solid through rounded rectangles: height, half depth, half width, corner radius."""
    verts = []
    for z,hx,hy,r in sections:
        for k,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            verts += [(sx*(hx-r)+r*cos((k+i/n)*pi/2),sy*(hy-r)+r*sin((k+i/n)*pi/2),z) for i in range(n+1)]
    m,last = 4*(n+1),len(verts)-4*(n+1)
    o.add(label,mat,verts,[tuple(reversed(range(m))),tuple(range(last,last+m))]+
          [(j+i,j+(i+1)%m,j+m+(i+1)%m,j+m+i) for j in range(0,last,m) for i in range(m)])


def cover(o, label, mat, centre, radii, axis, n=32, rings=8):
    """Half ellipsoid on a flat base. axis 2 bulges upwards, axis 0 forwards."""
    a,b = (axis+1)%3,(axis+2)%3
    verts = []
    for k in range(rings):
        t = k/rings*pi/2
        for i in range(n):
            p = list(centre)
            p[a] += radii[a]*cos(t)*cos(2*pi*i/n)
            p[b] += radii[b]*cos(t)*sin(2*pi*i/n)
            p[axis] += radii[axis]*sin(t)
            verts.append(tuple(p))
    tip = list(centre)
    tip[axis] += radii[axis]
    verts.append(tuple(tip))
    top = (rings-1)*n
    o.smooth.add(label)
    o.add(label,mat,verts,[tuple(reversed(range(n)))]+
          [(j+i,j+(i+1)%n,j+n+(i+1)%n,j+n+i) for j in range(0,top,n) for i in range(n)]+
          [(top+i,top+(i+1)%n,len(verts)-1) for i in range(n)])


def cap(o, y, z, r, rim, clear):
    """Round window housing above a head: a flat rim and the bulging cover inside it, both cut off at height z."""
    panel(o,'rim',rim,-.026,z,[(y+r*cos(i*pi/32),r*sin(i*pi/32)) for i in range(33)],depth=.052)
    cover(o,'cover',clear,(0,y,z),(.064,r-.013,r-.013),2)


def ears(o, y, z, r, mat):
    """Lower half of the round housing, which stands out on both sides of the head."""
    panel(o,'ears',mat,-.040,z,[(y-r*cos(i*pi/32),-r*sin(i*pi/32)) for i in range(33)],depth=.080)


def dial(o, x, y, z, mat, slot):
    """Coin dial: a dished disc, with a silver crescent above the slot on the blue meter."""
    ring = [(y+.0625*cos(i*pi/32),.0625*sin(i*pi/32)) for i in range(64)]
    panel(o,'dial_ring',mat,x,z,ring,depth=.006)
    cover(o,'dial',mat,(x+.006,y,z),(.026,.054,.054),0)
    if slot:
        arc = [pi*(.06+.88*i/24) for i in range(25)]
        panel(o,'crescent','aluminium',x+.006,z,[(y+.050*cos(a),.050*sin(a)) for a in arc]+
              [(y+.030*cos(a),.030*sin(a)) for a in reversed(arc)],depth=.021)
        panel(o,'slot','iron',x+.006,z,[(y+.027*cos(a),.006+.020*sin(a)) for a in arc],depth=.0245)


def sticker(o, x, y, z):
    """White label with the wheelchair symbol."""
    panel(o,'label','white',x,z,[(y+u,v) for u,v in rectangle(.055,.055,.003)])
    x += INK
    disc(o,x,y,z+.017,.0035,'meter_blue')
    stroke(o,x,z,[(y,.012),(y+.001,0),(y+.010,-.001),(y+.014,-.013)],.0035,label='symbol',mat='meter_blue')
    stroke(o,x,z,[(y+.011*cos(a)-.001,.011*sin(a)-.007) for a in (pi*(.75+i/12) for i in range(13))],.003,label='symbol',mat='meter_blue')


def single(o, z, blue):
    """Meter with one head above height z. The lower casting of the blue one has lost most of its paint."""
    upper,lower = ('meter_blue','meter_worn') if blue else ('iron','iron')
    loft(o,'collar',lower,[(z+h,x,y,.010) for h,x,y in ((.790,.030,.030),(.812,.034,.034),(.822,.050,.044))])
    loft(o,'casting',lower,[(z+h,x,y,.013) for h,x,y in
         ((.814,.052,.045),(.822,.060,.052),(.845,.064,.0585),(.900,.066,.067),(.945,.067,.075),(.965,.067,.0755),(.985,.067,.073),(1.021,.066,.061))])
    loft(o,'head',upper,[(z+h,.064,.0525,.008) for h in (1.019,1.156)])
    ears(o,0,z+1.150,.093,upper)
    cap(o,0,z+1.150,.093,'aluminium','aluminium')
    panel(o,'window','rubber',.064,z+1.119,[(y-.010,h) for y,h in rectangle(.053,.050,.003)])
    if blue:
        sticker(o,.064,-.009,z+1.059)
    dial(o,.067,.006,z+.952,upper,blue)


def double(o, z, caps=True):
    """Housing with two heads on one yoke above height z, without the round window housings when they are broken off."""
    half = [(.034,.660),(.047,.676),(.062,.775),(.078,.820),(.105,.860),(.135,.893),(.149,.920),(.1535,.955),
            (.1535,1.106),(.041,1.106),(.041,.970)]
    panel(o,'casting','iron',-.064,z,half+[(-u,v) for u,v in reversed(half)],depth=.128)
    for y in (-.097,.097):
        if caps:
            ears(o,y,z+1.100,.0895,'iron')
            cap(o,y,z+1.100,.0895,'iron','aluminium')
        else:
            panel(o,'mouth','rubber',-.054,z+1.106,[(y-.046,0),(y+.046,0),(y+.046,.0005),(y-.046,.0005)],depth=.108)
        panel(o,'window','rubber',.064,z+1.063,[(y-.034,-.022),(y+.019,-.022),(y+.019,.022),(y-.034,.022)])
    panel(o,'label','metal',.064,z,[(-.119,.949),(-.077,.892),(.085,.892),(.125,.949)][::-1])
    for h,w in ((.935,.150),(.921,.130),(.907,.105)):
        panel(o,'small_type','slate',.064+INK,z+h,[(-w/2,-.0025),(w/2,-.0025),(w/2,.0025),(-w/2,.0025)])
    dial(o,.064,0,z+.805,'iron',False)
    o.rod('dial_hub','rust',(.095,0,z+.805),(.0975,0,z+.805),.011,n=20)


def lay(o, before, axis, face, hold, at):
    """Turn the parts added since before, so that their +Z points along axis and their +X along face (MAP
    directions, made square to each other), and put the local point hold at the MAP point at."""
    up = Vector(axis).normalized()
    front = Vector(face)
    front = (front-front.dot(up)*up).normalized()
    turn = o.inv @ Matrix((front,up.cross(front),up)).transposed()
    shift = o.local(at)-turn @ Vector(hold)
    for key,(verts,_) in o.parts.items():
        n = before.get(key,0)
        verts[n:] = [turn @ Vector(v)+shift for v in verts[n:]]


def parking_meters():
    for x,y,bearing,kind in site['parking_meters']:
        o = Instance('parking_meter',base((x,y)),direction(bearing))
        o.obj['variant'] = kind
        z = grade(o)
        height = .82
        if kind=='double_broken':
            # In July the housing lies on its back beside the post, its open heads towards the road, and one
            # window housing beside it. Placed on the views g4994/2, g4992/2 and g4989/2, resampled at walk level.
            walk = o.start.z+z
            double(o,0,caps=False)
            lay(o,{},(-.42,-.91,0),(0,0,1),(-.064,0,1.106),(46.765,174.99,walk))
            before = {key:len(verts) for key,(verts,_) in o.parts.items()}
            cover(o,'cover','metal',(0,0,.022),(.060,.080,.072),2)
            cast_base(o,'rim','iron',[(0,.0895),(.022,.0895)])
            o.tube('clasp','iron',[(.045*sin(a),.045*cos(a),-.001-.040*sin(a)) for a in (i*pi/12 for i in range(13))],.007,8)
            lay(o,before,(.55,-.45,-.55),(0,0,1),(0,0,.030),(47.130,175.200,walk+.064))
            height = .70
        elif kind=='double':
            double(o,z)
            height = .67
        else:
            single(o,z,kind=='blue')
        footing(o,z,.875*IN,height,o.path)
        o.finish()
