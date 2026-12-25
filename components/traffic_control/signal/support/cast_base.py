"""Cast aluminium bases of the 4 in signal posts and the round concrete slabs below them. Dimensions in metres.

Both shapes are fitted to the edges in the photos of both drives, over ten signal posts; the profiles hold for all of them.
The turn is the direction of one flat side, counter-clockwise from east.
"""
from mcity.blender.parts import Vector, cos, np, pi, sin

# Square base: half width at the foot and at the shoulder, height of the shoulder, of the neck and of the ring.
FOOT, SHOULDER, SHOULDER_Z, NECK_Z, RING_Z = .164, .140, .287, .352, .380
NECK, RING = .063, .068
# Dull castings, against their slabs and shafts in July. The square ones are a little darker.
METAL = {'square':'radio_grey','octagon':'case_grey'}
# A band down the middle of each side and the lower lip stand out from the four panels.
BAND, PROUD, LIP = .026, .0045, .019

# Octagonal base: height and distance of the corners from the axis. Two steps, the hollow flare, the neck and the collar.
OCTAGON = [(0,.225),(.043,.225),(.047,.206),(.087,.205),(.091,.194),
           (.103,.189),(.1059,.1821),(.1103,.1725),(.1161,.1615),(.1234,.15),(.1324,.139),(.1433,.1289),(.156,.1204),
           (.1704,.1137),(.1862,.1087),(.2031,.1053),(.2206,.1031),(.2384,.1015),(.2562,.1002),(.2928,.0973),(.313,.096),
           (.317,.079),(.354,.079),(.358,.076)]


def rings(o, label, mat, sections, path=None):
    """Closed casting through sections of equal point count, from the lowest one up."""
    n = len(sections[0])
    m = len(sections)*n
    sides = [(k+i,k+(i+1)%n,k+n+(i+1)%n,k+n+i) for k in range(0,m-n,n) for i in range(n)]
    o.add(label,mat,[Vector(p) for s in sections for p in s],[tuple(reversed(range(n))),tuple(range(m-n,m)),*sides],path)


def square(o, seat, turn, path=None):
    """Square tapered base with a pyramid shoulder. Returns the height at which the post leaves it."""
    def outline(half, sunk, band=BAND, corner=.018):
        """One side after the other, each with its round corner, panel, band and panel."""
        a = half-sunk
        side = [(a-.29*corner,-a+.29*corner),(a,-a+corner),(a,-band-.002),(half,-band),(half,band),(a,band+.002),(a,a-corner)]
        return [(x*cos(t)-y*sin(t),x*sin(t)+y*cos(t)) for t in (turn+j*pi/2 for j in range(4)) for x,y in side]
    half = lambda h: FOOT+(SHOULDER-FOOT)*h/SHOULDER_Z
    at = lambda points,h: [(x,y,seat+h) for x,y in points]
    neck = []
    for j in range(4):
        for a,r in ((-pi/4,NECK),(-.62,NECK),(-.3,NECK),(-.27,NECK+.002),(.27,NECK+.002),(.3,NECK),(.62,NECK)):
            neck.append((r*cos(turn+j*pi/2+a),r*sin(turn+j*pi/2+a)))
    rings(o,'pedestal',METAL['square'],[at(outline(half(0),0),0),at(outline(half(LIP),0),LIP),at(outline(half(LIP),PROUD),LIP+.003),
                            at(outline(SHOULDER,PROUD),SHOULDER_Z-.004),at(outline(SHOULDER-.004,PROUD,BAND-.001),SHOULDER_Z),
                            at(neck,NECK_Z-.004),at(neck,NECK_Z+.002)],path)
    # Loose ring round the post on top of the neck.
    o.post('collar',METAL['square'],0,0,seat+NECK_Z,seat+RING_Z-.006,RING,n=32,path=path)
    o.post('collar',METAL['square'],0,0,seat+RING_Z-.006,seat+RING_Z,RING,RING-.006,32,path)
    return seat+NECK_Z


def octagon(o, seat, turn, path=None):
    """Eight-sided base: two steps at the foot, a hollow flare, a tapered neck and a collar."""
    corner = [turn+pi/8+j*pi/4 for j in range(8)]
    rings(o,'pedestal',METAL['octagon'],[[(r*cos(a),r*sin(a),seat+h) for a in corner] for h,r in OCTAGON],path)
    return seat+OCTAGON[-1][0]-.03


def slab(o, seat, x, y, r, depth, broken=(), wear=1, edge=.012, seed=0, path=None):
    """Round slab cast in a tube: a little out of round, its upper edge worn and spalled, with air holes in the side.

    broken: larger pieces missing at the rim as direction, half angle in degrees and depth of the break, measured in the photos.
    wear: 1 for a slab with a whole edge, more for a rough one. edge: radius of the worn upper edge.
    The small marks stand at free places, but the same seed always gives the same slab.
    """
    o.smooth |= {'foot','collar','shaft'}
    rnd = np.random.default_rng(seed)
    n = 160
    way = np.arange(n)*2*pi/n
    def wave(low, high, k=4):
        """Smooth closed curve, mostly between -1 and 1."""
        return sum(m*np.cos(q*way+p) for q,m,p in zip(rnd.integers(low,high,k),rnd.uniform(.6,1,k),rnd.uniform(0,2*pi,k)))/k**.5
    def off(to, half):
        """0 in the middle of a mark, 1 at its ends."""
        return abs((way-to*pi/180+pi)%(2*pi)-pi)/(half*pi/180)
    radius = r+.0016*wave(2,5)+.0006*wear*wave(9,30)
    edge = (edge*(1+.2*wear*wave(4,20))).clip(.005,.03)
    for to,half,deep in broken:
        # Steep ends and an uneven face.
        radius = radius-deep*np.minimum(1,(1-off(to,half)).clip(0)*3)*(.86+.14*np.sin(9*way+to)+.1*np.sin(31*way))
    # Spalls of the edge, 2 to 6 cm long, twice as long on a rough slab: the edge steps back and reaches lower there.
    spall = np.zeros(n)
    for to,half,deep in zip(rnd.uniform(0,360,int(4+3*wear)),rnd.uniform(2,6,99)*wear**.8,rnd.uniform(.004,.008,99)):
        spall = np.maximum(spall,deep*min(wear,1.8)*np.minimum(1,(1-off(to,half)).clip(0)*2.5))
    low = edge+1.6*spall
    levels = [(radius+.0015*(wear-1)*wave(8,40),np.full(n,q)) for q in (depth,.13,.09,.065)]
    levels += [(radius,low+.004),(radius-.12*edge-.35*spall,low*.62),(radius-.4*edge-.8*spall,low*.25),(radius-edge-spall,low*0),(radius-edge-spall-.02,low*0)]
    rings(o,'foot','concrete',[[(x+q*cos(a),y+q*sin(a),seat-d) for a,q,d in zip(way,side,drop)] for side,drop in levels],path)
    # Air holes: flat dark spots, 4 to 15 mm wide, just proud of the side.
    for _ in range(60):
        k,h,s = int(rnd.integers(n)),rnd.uniform(.022,.14),rnd.uniform(.002,.0045)
        long = rnd.uniform(1,1.7)
        a,q = way[k],radius[k]+.0004+.0015*(wear-1)
        out,side = Vector((cos(a),sin(a),0)),Vector((-sin(a),cos(a),0))
        middle = Vector((x,y,seat-h))+out*q
        spot = [middle+side*(s*long*cos(b))+Vector((0,0,s*(.8+.2*cos(3*b+k))*sin(b))) for b in (j*pi/4 for j in range(8))]
        o.add('air_hole','bronze',spot,[tuple(range(8))],path)
