"""Galvanized W beam, W6x9 steel posts and plastic offset blocks along surveyed runs. Dimensions in metres."""
from math import cos, pi, sin
import numpy as np
from . import block
from .layout import PITCH, centreline, post_stations
from mathutils import Matrix, Vector
from mcity.blender.parts import Instance, angle, base, site

UP = Vector((0,0,1))
# W beam, 12 gauge. The face is 7 mm wider than the nominal 12 1/4 in, as measured in both drives.
FACE,DEPTH,SHEET = .318,.0826,.0027
CREST_Z,CREST_R,VALLEY_R = .0587,.026,.024
BLOCK = .19         # back of the beam to the post flange, median of 78 splices in both drives
POST,PLATE = .150,.0055     # depth of the post, thickness of its flanges
GAUGE = .0285       # the bolt sits this far beside the web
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


def dome(o, label, p, axis, r, height, sides=12):
    """Round bolt head on p."""
    q = axis.to_track_quat('Z','Y')
    ring = lambda k,z: [p+q @ Vector((k*r*cos(2*pi*i/sides),k*r*sin(2*pi*i/sides),z*height)) for i in range(sides)]
    verts = ring(1,-.4)+ring(1,.25)+ring(.78,.72)+ring(.4,.95)+[p+height*axis]
    faces = [(j+i,j+(i+1)%sides,j+sides+(i+1)%sides,j+sides+i) for j in range(0,3*sides,sides) for i in range(sides)]
    faces += [(3*sides+i,3*sides+(i+1)%sides,4*sides) for i in range(sides)]+[tuple(range(sides-1,-1,-1))]
    o.add(label,'metal',verts,faces)


def splice_bolts(o, q, t, n, webs=range(4)):
    """Eight round bolt heads: two columns on each of the four sloped webs. Under an end section only the outer webs show."""
    rows = ((.043,.0215,1),(.041,FACE-.2135,-1),(.041,.2135,1),(.043,FACE-.0215,-1))
    for x in (-.108,.108):
        for u,z,up in (rows[i] for i in webs):
            axis = .5*n+up*.866*UP
            dome(o,'splice_bolt',q+x*t+u*n-z*UP+.003*axis,axis,.0165,.0125)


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


def terminal(run, s, out, rise, radius, sweep, nose, square=False, above=.0465, below=.039):
    """Rounded end section: laps over the beam, flattens, widens to 16 in and turns back in an arc of `sweep` degrees, whose
    centre lies `nose` beyond the splice. rise lifts the tip above the line of the beam, above and below widen its face.
    The free end has rounded corners, or sharp ones (square)."""
    q,t,n = run.frame(s)
    t = t*out
    ease = lambda x: x*x*(3-2*x)
    skin = inward(FRONT,-.003)
    rings = []
    def lift(x):
        """Height of the plate above the line of the beam: nothing up to the end of the beam, `rise` at the tip."""
        u = float(max(0.,(x-.105)/(nose+radius-.105)))
        return rise*u*u*(2-u)*UP
    def section(x, filled=True, cut=0.):
        """Face of the plate at station x. cut takes that much off its upper and lower edge."""
        grow = ease(min(1,max(0,(x-.105)/(nose-.11))))
        ring = []
        for u,z in skin:
            channel = CREST_Z<z<FACE-CREST_Z
            keep = 1-filled if channel else 1-grow
            ring.append((DEPTH+.003-(DEPTH+.003-u)*keep,z-grow*((above-cut)*(1-z/FACE)-(below-cut)*z/FACE)))
        return ring
    def place(ring, point, normal, slide=None):
        front = [point+(float(u)-DEPTH)*normal-float(z)*UP for u,z in ring]
        back = [p-.0032*normal for p in front]
        if slide:
            front,back = ([p-float(slide(u,z))*t for p,(u,z) in zip(row,ring)] for row in (front,back))
        rings.append(front+back[::-1])
    start = q+DEPTH*n
    # The end of the plate follows the beam. In the channel it reaches further and ramps up to a flat face.
    tongue = lambda u,z: .085*(1-(u-.003)/DEPTH) if CREST_Z<z<FACE-CREST_Z else 0.
    place(section(-LAP-.01,False),start-(LAP+.01)*t,n,tongue)
    for x in (-LAP-.008,0,*np.linspace(.105,nose,28)):
        place(section(x),start+float(x)*t+lift(x),n)
    centre = start+nose*t-radius*n
    end,corner = sweep*pi/180,0. if square else .045
    turns = [*np.linspace(0,end-corner/radius,38)[1:],*(end-corner/radius*(1-sin(a)) for a in np.linspace(0,pi/2,8)[1:] if corner)]
    for a in turns:
        normal = cos(a)*n+sin(a)*t
        left = max(0.,corner-(end-a)*radius)
        place(section(1.,cut=corner-max(0.,corner**2-left**2)**.5),centre+radius*normal+lift(nose+radius*sin(a)),normal)
    loft(run.o,'end_return','zinc',rings,True)
    splice_bolts(run.o,q,t,n,(0,3))


BLOCKS = {'hollow':block.hollow(),'plain':block.hollow(False),'solid':block.solid()}


def support(run, s, kind, bolt, slot=0., top=block.TOP, lift=None, high_holes=False, plate=False, lapped=False):
    """Plumb W6x9 post with its offset block and one bolt beside the web. On a deck it stands on a welded plate.
    bolt is the side of the web that holds the bolt, along the run. slot is the place of the slot in the beam beside the
    post, top the post top above the rail top.
    lift is the height of a block that does not hang on the post by its hook."""
    o = run.o
    q,t,n = run.frame(s)
    x = n.cross(UP)
    def place(points, lift=0.):
        return [q+a*x+(u-BLOCK)*n+(z+lift)*UP for a,u,z in points]
    verts,faces = BLOCKS[kind]
    o.add('blockout','slate',place(verts,top-block.TOP if lift is None else lift),faces)     # it hangs on the post
    middle = q-(BLOCK+POST/2)*n
    world = o.start+o.inv.transposed() @ middle
    foot = world.z-base(world.xy).z+(-.0155 if plate else .08)
    # Holes at the bolt and 20 cm below. The posts in the crushed stone have two more near the top.
    rows = [z for z in (-.36,-FACE/2,-.026) if z>.05-foot and (z<-.1 or high_holes)]
    for front in (0,PLATE-POST):
        verts,faces = block.flange(-foot,top,rows,front,front-PLATE)
        o.add('flange','metal',place(verts),faces)
    o.box('web','metal',middle+(top-foot)/2*UP,(POST-2*PLATE,.0045,top+foot),Matrix((n,-x,UP)).transposed())
    if plate:
        o.box('base_plate','metal',middle-(foot+.006)*UP,(.16,POST+.05,.0118),Matrix((x,n,UP)).transposed())
    p = q+bolt*GAUGE*t-FACE/2*UP
    o.rod('through_bolt','metal',p-(BLOCK+.03)*n,p+.006*n,.008)
    o.rod('nut','metal',p-(BLOCK+.022)*n,p-(BLOCK+.007)*n,.016,n=6)
    skin = SHEET+(.003 if lapped else 0.)
    dome(o,'button',p+skin*n,n,.0167,.011)
    # The post is driven where the slot of the beam allows the bolt, so the slot sticks out on one side of the button.
    line = [(side*(.0225+.0095*cos(a)),side*.0095*sin(a)) for side in (1,-1) for a in np.linspace(-pi/2,pi/2,6)]
    ring = lambda u: [q+(slot+a)*t+u*n+(b-FACE/2)*UP for a,b in line]
    loft(o,'slot','iron',[ring(skin-.002),ring(skin+.0007)])



def guardrails():
    for idx,knots in enumerate(site['guardrails'],1):
        spec = site['guardrail_profiles'][str(idx)]
        run = Run(knots,spec)
        run.o.smooth |= {'w_beam','lap','end_return','blockout','splice_bolt','button'}
        posts = post_stations(knots,spec)
        tops,bolts,slots = (spec.get(k) or [v]*len(posts) for k,v in (('post_top_mm',block.TOP*1000),('bolt_side',-spec['traffic_side']),('slot_mm',0)))
        # Traffic keeps the rail on its right. The end of each lap points away from the approaching cars.
        downstream = spec['traffic_side']
        first,last = posts[0],posts[-1]
        shift = spec['splice_shift_cm']      # measured places of the splices beside their posts
        for end in spec['terminals']:
            place,beyond,*arc = end.split(':')
            out = -1 if place=='start' else 1
            s = (first if out<0 else last)+out*float(beyond)
            terminal(run,s,out,*map(float,arc[:4]),arc[4:]==['square'])
            first,last = (s,last) if out<0 else (first,s)
        beam(run,first-.1,last+.1)
        for j,s in enumerate(posts):
            if j not in spec.get('no_post',()):
                plain = spec.get('plain_block',{}).get(str(j))
                kind = 'solid' if j in spec.get('solid_block',()) else spec.get('block','hollow') if plain is None else 'plain'
                support(run,s,kind,bolts[j],slots[j]*.001,tops[j]*.001,plain and plain*.001,spec.get('high_holes',False),j in spec.get('base_plate',()),j%2==0 and 0<j<len(posts)-1)
            if j%2==0 and 0<j<len(posts)-1:
                splice(run,s-.028*downstream+.01*shift[j//2-1],downstream)
        run.o.finish()
