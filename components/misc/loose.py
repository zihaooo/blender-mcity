"""Things that lie loose on the ground: block, board, bowl, drain pipes and hoses. Dimensions in metres."""
from components.shared.surface import finished_surface
from components.shared.turned import turned
from mcity.blender.parts import Vector, base, np


def loose_block(o, top, length, width, height):
    """Concrete block that lies loose on the ground; top is the MAP height of its upper face."""
    z = top-o.start.z
    o.box('block','concrete',(0,0,z-height/2),(length,width,height))


def loose_board(o, stations):
    """Dark sheet with turned-down edges on the ground, one end bent up. stations: front and back point of its top, each x, y (m, MAP) and
    height above the ground."""
    top = finished_surface()
    def at(x,y,h):
        z = base((x,y)).z
        return o.local((x,y,(top.ray_cast((x,y,z+1),(0,0,-1),2)[0] or Vector((0,0,z))).z+h))
    n = len(stations)
    high = [at(*p) for pair in stations for p in pair]
    low = [at(p[0],p[1],-.02) for pair in stations for p in pair]
    faces = []
    for k in range(n-1):
        a,b,c,d = 2*k,2*k+1,2*k+3,2*k+2
        faces += [(a,d,b),(d,c,b)]+[(2*n+a,2*n+b,2*n+c,2*n+d),(a,2*n+a,2*n+d,d),(c,2*n+c,2*n+b,b)]
    e = 2*n-2
    faces += [(0,1,2*n+1,2*n),(e+1,e,2*n+e,2*n+e+1)]
    o.add('board','rail',high+low,faces)


def bowl(o):
    """Red plastic bowl on a wide foot, like a drinking bowl for dogs: 16.5 cm wide, 7 cm high."""
    turned(o,'bowl','hydrant_red',[(0,.080),(.004,.0825),(.066,.071),(.070,.068),(.069,.064),(.020,.054)],n=40)


def pipes(o, ends):
    """Loose white drain pipes lying in the grass."""
    for a,b in ends:
        p,q = (o.local(base(end,.05)) for end in (a,b))
        o.rod('pipe','white',p,q,.055,n=16)
        t = (q-p).normalized()
        o.rod('bell','white',p-.02*t,p+.12*t,.064,n=16)


def hose(o, r, mat, points):
    """Hose or cable on the ground. points: x, y (m, MAP) and how high its lower side lies above the ground."""
    rows = np.array([[*p,0][:3] for p in points],float)
    knots = np.r_[0,np.cumsum(np.hypot(*np.diff(rows[:,:2],axis=0).T))]
    pad = np.vstack([2*rows[0]-rows[1],rows,2*rows[-1]-rows[-2]])
    line = []
    for i,(a,b,c,d) in enumerate(zip(pad,pad[1:],pad[2:],pad[3:])):
        n = max(2,int((knots[i+1]-knots[i])/.06))
        for t in np.arange(n)/n:
            line.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t**2+(3*b-a-3*c+d)*t**3))
    line.append(rows[-1])
    top = finished_surface()
    at = []
    for x,y,h in line:
        z = base((x,y)).z
        hit = top.ray_cast((x,y,z+1),(0,0,-1),2)[0]
        at.append(o.local((x,y,max(z,hit.z if hit else z)+max(h,0)+r)))
    o.smooth.add('hose')
    o.tube('hose',mat,at,r,12)
