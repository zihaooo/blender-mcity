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


def slab(o, seat, x, y, r, depth, broken=(), path=None):
    """Round slab with a rounded rim, and round shading of it and of the post that will stand on it. broken: pieces missing at the rim, as direction, half angle and depth of the break."""
    o.smooth |= {'foot','collar','shaft'}
    n = 72
    def reach(a):
        out = r
        for way,half,deep in broken:
            off = abs((a-way*pi/180+pi)%(2*pi)-pi)/(half*pi/180)
            if off < 1:
                # Uneven break: the rim steps back within a few centimetres of its ends.
                out -= deep*min(1,(1-off)*3)*(.8+.2*sin(9*a+deep*400))
        return out
    way = [2*pi*i/n for i in range(n)]
    rim = [reach(a) for a in way]
    at = lambda inner,z: [(x+(q-inner)*cos(a),y+(q-inner)*sin(a),z) for a,q in zip(way,rim)]
    rings(o,'foot','concrete',[at(0,seat-depth),at(0,seat-.014),at(.003,seat-.007),at(.007,seat-.003),at(.014,seat)],path)
