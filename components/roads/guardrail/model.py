"""Galvanized W beam, W6x9 steel posts and hollow plastic blockouts along surveyed runs. Dimensions in metres."""
from math import cos, pi, sin
import numpy as np
from .layout import PITCH, centreline, post_stations
from mathutils import Matrix, Vector
from mcity.blender.parts import Instance, angle, base, site

UP = Vector((0,0,1))
# W beam, 12 gauge. The face is 7 mm wider than the nominal 12 1/4 in, as measured in both drives.
FACE,DEPTH,SHEET = .318,.0826,.0027
CREST_Z,CREST_R,VALLEY_R = .0587,.026,.024
BLOCK = .19         # back of the beam to the post flange, median of 78 splices in both drives
POST = (.150,.100)  # depth and flange width
POST_TOP = .037     # above the rail top
LAP = .16           # half length of a splice


def beam_front(crest=9, valley=6):
    """Front face of the beam as (depth, distance below the rail top)."""
    c = np.array([DEPTH-CREST_R,CREST_Z])
    edge = np.array([SHEET,0.])
    q = c-edge
    a = np.arctan2(q[1],q[0])-np.arcsin(CREST_R/np.hypot(*q))
    # The outer web leaves the edge at 61 degrees, the inner web falls at 60 degrees to the flat channel.
    start,stop = a-pi/2,pi/3
    dz = (CREST_R+VALLEY_R+.5*(c[0]-SHEET-VALLEY_R))/sin(pi/3)
    v = np.array([SHEET+VALLEY_R,CREST_Z+dz])
    turn = lambda t: np.array([cos(t),sin(t)])
    half = [edge]+[c+CREST_R*turn(t) for t in np.linspace(start,stop,crest)]+[v-VALLEY_R*turn(t) for t in np.linspace(stop,0,valley)]
    return np.array(half+[(u,FACE-z) for u,z in half[::-1]])


def inward(line, thickness):
    """The other side of a sheet with the given face."""
    d = np.diff(line,axis=0)
    n = np.c_[-d[:,1],d[:,0]]/np.linalg.norm(d,axis=1)[:,None]
    m = np.r_[n[:1],n]+np.r_[n,n[-1:]]
    m /= (1+(np.r_[n[:1],n]*np.r_[n,n[-1:]]).sum(1))[:,None]
    return line+m*thickness


FRONT = beam_front()


def sheet(face, thickness=SHEET):
    """Closed outline of a sheet: front face from the top down, back face up again."""
    return np.vstack([face,inward(face,thickness)[::-1]])


def loft(o, label, mat, rings, strip=False):
    """Closed skin over rings of equal length. strip closes the ends of a thin sheet with quads."""
    n = len(rings[0])
    v = [p for ring in rings for p in ring]
    a,last = v[0],len(v)-n
    if strip:
        pairs = [(i,i+1,n-2-i,n-1-i) for i in range(n//2-1)]
        faces = [f[::-1] for f in pairs]+[tuple(last+i for i in f) for f in pairs]
    else:
        faces = [tuple(range(n-1,-1,-1)),tuple(range(last,len(v)))]
    for k in range(0,len(v)-n,n):
        for i in range(n):
            j = (i+1)%n
            faces.append((k+i,k+j,k+j+n,k+i+n))
    # Newell normal of the first ring tells which way the outline turns.
    normal = Vector((0,0,0))
    for p,q in zip(v[:n],v[1:n]+v[:1]):
        normal += (p-a).cross(q-a)
    if normal.dot(sum(rings[1],Vector((0,0,0)))/n-sum(rings[0],Vector((0,0,0)))/n)<0:
        faces = [f[::-1] for f in faces]
    o.add(label,mat,v,faces)


class Run:
    """A run in the frame of its instance. Points take a station, a depth towards traffic and a height below the rail top."""
    def __init__(self, knots, spec):
        self.length,self.at = centreline(knots,spec)
        self.o = Instance('guardrail',base(knots[0]),angle(*knots[:2]))
        self.side = spec['traffic_side']

    def frame(self, s):
        p = self.at([s-.02,s,s+.02])
        a,q,b = (self.o.local(Vector(v)) for v in p)
        t = (b-a).normalized()
        return q,t,UP.cross(t).normalized()*self.side

    def ring(self, s, outline):
        q,_,n = self.frame(s)
        return [q+float(u)*n-float(z)*UP for u,z in outline]


def beam(run, a, b):
    count = max(1,round((b-a)/(PITCH/4)))
    outline = sheet(FRONT)
    loft(run.o,'w_beam','zinc',[run.ring(s,outline) for s in np.linspace(a,b,count+1)],True)


def splice_bolts(o, q, t, n):
    """Eight low bolt heads: two columns on each of the four sloped webs."""
    for x in (-.108,.108):
        for u,z,up in ((.043,.0215,1),(.041,FACE-.2135,-1),(.041,.2135,1),(.043,FACE-.0215,-1)):
            axis = .5*n+up*.866*UP
            p = q+x*t+u*n-z*UP+.003*axis
            o.rod('splice_bolt','metal',p-.012*axis,p+.006*axis,.0165,.0125,14)


def splice(run, s, downstream):
    """The upstream beam laps over the next one. Only its end shows as a step."""
    def lifted(d):
        return inward(FRONT,-d)
    steps = [(-LAP,.0003),(-LAP+.05,.0012),(LAP-.04,.003),(LAP,.003)]
    rings = []
    for x,d in steps:
        rings.append(run.ring(s+downstream*x,np.vstack([lifted(d),inward(FRONT,.0005)[::-1]])))
    loft(run.o,'lap','zinc',rings,True)
    splice_bolts(run.o,*run.frame(s))


def terminal(run, s, out, rise=0., above=.05, below=.038):
    """Rounded end section: laps over the beam, flattens, widens and turns back in a half circle.
    rise lifts the tip above the line of the beam, above and below widen its face."""
    radius = .17
    q,t,n = run.frame(s)
    t = t*out
    nose = .285          # station of the centre of the half circle, beyond the splice
    t = (t+rise/(nose+radius)*UP).normalized()
    ease = lambda x: x*x*(3-2*x)
    skin = inward(FRONT,-.003)
    rings = []
    def section(x, filled=True):
        grow = ease(min(1,max(0,(x-.08)/.19)))
        ring = []
        for u,z in skin:
            channel = CREST_Z<z<FACE-CREST_Z
            keep = 1-filled if channel else 1-grow
            ring.append((DEPTH+.003-(DEPTH+.003-u)*keep,z-grow*(above*(1-z/FACE)-below*z/FACE)))
        return ring
    def place(ring, point, normal, slide=None):
        front = [point+(float(u)-DEPTH)*normal-float(z)*UP for u,z in ring]
        back = [p-.0032*normal for p in front]
        if slide:
            front,back = ([p-float(slide(u,z))*t for p,(u,z) in zip(row,ring)] for row in (front,back))
        rings.append(front+back[::-1])
    start = q+DEPTH*n
    # The end of the plate follows the beam. In the channel it reaches further and ramps up to a flat face.
    tongue = lambda u,z: .065*(1-(u-.003)/DEPTH) if CREST_Z<z<FACE-CREST_Z else 0.
    place(section(-LAP-.01,False),start-(LAP+.01)*t,n,tongue)
    for x in (-LAP-.008,0,.08,*np.linspace(.0875,.2775,27),nose):
        place(section(x),start+float(x)*t,n)
    centre = start+nose*t-radius*n
    for a in np.linspace(0,pi,37)[1:]:
        normal = cos(a)*n+sin(a)*t
        place(section(1.),centre+radius*normal,normal)
    # The free end curls in a little.
    point = centre-radius*n
    for a in np.linspace(pi,pi*1.17,5)[1:]:
        normal = cos(a)*n+sin(a)*t
        point = point+.028*(cos(a)*t-sin(a)*n)
        place(section(1.),point,normal)
    loft(run.o,'end_return','zinc',rings,True)
    splice_bolts(run.o,q,t,n)


def blockout(run, s):
    """Hollow plastic spacer, 7 1/2 in deep. The top falls from the post to the beam, with a pocket beside the post.
    Its front fits the hollows behind the two crests."""
    o = run.o
    q,t,n = run.frame(s)
    half,wall = .044,.01
    lobe = [(-.001,.001),(-.001,.014),(.03,.044),(.045,.0587),(.03,.074),(-.001,.108)]
    face = lobe+[(u,FACE-z) for u,z in lobe[:0:-1]]+[(-.001,FACE-.006)]
    outline = face+[(-BLOCK,FACE+.008),(-BLOCK,-.036)]
    slope = .037/(BLOCK-.001)
    height = lambda u: .001+(u+.001)*slope      # below the rail top
    ring = lambda line,y: [q+u*n+y*t-z*UP for u,z in line]
    for side in (-1,1):
        loft(o,'blockout','slate',[ring(outline,side*half),ring(outline,side*(half-wall))])
    inner = half-wall-.0002
    low = FACE-.012
    pocket = -.105
    for line in ([(-BLOCK+.0002,height(-BLOCK)+.0004),(-BLOCK+.0002,low),(-BLOCK+wall,low),(-BLOCK+wall,height(-BLOCK+wall)+.0004)],
                 [(pocket,height(pocket)+.004),(pocket,low),(pocket+wall,low),(pocket+wall,height(pocket)+.022),(-.0012,height(0)+.02),(-.0012,height(0)+.004)]):
        loft(o,'blockout','slate',[ring(line,-inner),ring(line,inner)])


def support(run, s, downstream, plate=False):
    """W6x9 post behind the blockout, with one bolt beside the web. On a deck it stands on a welded plate."""
    o = run.o
    blockout(run,s)
    q,t,n = run.frame(s)
    depth,width = POST
    middle = -BLOCK-.0005-depth/2
    world = o.start+o.inv.transposed() @ (q+middle*n)
    foot = world.z-base(world.xy).z+(-.0155 if plate else .08)
    centre = q+middle*n+(POST_TOP-foot)/2*UP
    height = POST_TOP+foot
    for side in (-1,1):
        a = centre+side*(depth-.0055)/2*n
        o.beam('flange','metal',a-width/2*t,a+width/2*t,.0055,height)
    o.beam('web','metal',centre-(depth/2-.0055)*n,centre+(depth/2-.0055)*n,.0045,height)
    if plate:
        o.box('base_plate','metal',q+middle*n-(foot+.006)*UP,(width+.06,depth+.05,.0118),Matrix((t,n,t.cross(n))).transposed())
    # The bolt sits in the slot of the beam, on the upstream side of the web.
    p = q-.028*downstream*t-FACE/2*UP
    o.rod('through_bolt','metal',p-(BLOCK+.03)*n,p+.006*n,.008)
    o.rod('nut','metal',p-(BLOCK+.022)*n,p-(BLOCK+.007)*n,.016,n=6)
    o.rod('button','metal',p+(SHEET-.001)*n,p+(SHEET+.009)*n,.018,.012,16)
    o.box('slot','iron',p+(SHEET+.0002)*n-.022*downstream*t,(.03,.012,.018),Matrix((t,n,t.cross(n))).transposed())


def guardrails():
    for idx,knots in enumerate(site['guardrails'],1):
        spec = site['guardrail_profiles'][str(idx)]
        run = Run(knots,spec)
        run.o.smooth |= {'w_beam','lap','end_return'}
        posts = post_stations(knots,spec)
        # Traffic keeps the rail on its right. The end of each lap points away from the approaching cars.
        downstream = spec['traffic_side']
        first,last = posts[0],posts[-1]
        shift = spec['splice_shift_cm']      # measured places of the splices beside their posts
        for end in spec['terminals']:
            place,beyond,rise,*_ = (*end.split(':'),0,0)
            out = -1 if place=='start' else 1
            s = (first if out<0 else last)+out*float(beyond)
            terminal(run,s,out,float(rise))
            first,last = (s,last) if out<0 else (first,s)
        beam(run,first-.1,last+.1)
        for j,s in enumerate(posts):
            if j not in spec.get('no_post',()):
                support(run,s,downstream,j in spec.get('base_plate',()))
            if j%2==0 and 0<j<len(posts)-1:
                splice(run,s-.028*downstream+.01*shift[j//2-1],downstream)
        run.o.finish()
