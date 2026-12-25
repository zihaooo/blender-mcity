"""Sand barrel arrays at the two ends of the north highway median. Dimensions in metres.

Two sizes with the same lid. Outlines, lids and drain slots were measured in both drives on the barrels
whose foot is free, independent of the ground.
"""
from math import asin, cos, pi, radians, sin
from mcity.blender.parts import Instance, base, site

TONE = {'yellow':'barrel_yellow','white':'trim','pale':'barrel_pale'}
# Radius and height of the outline below the lid. The drums at the back are straight and taller.
STEPPED = (.335,0),(.350,.020),(.366,.335),(.398,.356),(.438,.870)
TALL = (.362,0),(.378,.020),(.452,1.108)
# Three drain slots at the foot: width and depth. The height depends on the size.
SLOT = .065,.035
# Lid above the top of the tub: skirt, bead, inner band, cone and knob.
LID = ((.452,0),(.463,.003),(.466,.010),(.466,.030),(.460,.038),(.447,.040),(.447,.054),(.440,.060),
       (.030,.185),(.026,.193))


def cone(r):
    return .060+.125*(.440-r)/.410


def turned(o, label, mat, outline, slots=()):
    """Closed solid of revolution, with a notch over its full height at each of the slot directions."""
    def ring(r):
        if not slots:
            return [(r*cos(i*pi/36),r*sin(i*pi/36)) for i in range(72)]
        width,depth = SLOT
        half,step = asin(width/2/r),2*pi/len(slots)
        points = []
        for s in slots:
            u = r*cos(half)-depth
            points += [(r*cos(s-half),r*sin(s-half))]
            points += [(u*cos(s)-v*sin(s),u*sin(s)+v*cos(s)) for v in (-width/2,width/2)]
            points += [(r*cos(a),r*sin(a)) for a in (s+half+(step-2*half)*i/23 for i in range(23))]
        return points
    rings = [[(x,y,z) for x,y in ring(r)] for r,z in outline]
    n,m = len(rings[0]),len(rings)
    faces = [tuple(reversed(range(n))),tuple(range(n*(m-1),n*m))]
    faces += [(k+i,k+(i+1)%n,k+n+(i+1)%n,k+n+i) for k in range(0,n*(m-1),n) for i in range(n)]
    o.add(label,mat,sum(rings,[]),faces)
    o.smooth.add(label)


def rib(o, a, start, end, low, high, width):
    """Fin on the cone of the lid. low and high: its height above the cone at the two ends."""
    c,s = cos(a),sin(a)
    verts = [(r*c-v*s,r*s+v*c,z) for r,h in ((start,low),(end,high)) for z in (cone(r)-.008+o.lid,cone(r)+h+o.lid)
             for v in (-width/2,width/2)]
    o.add('rib','rubber',verts,[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)])


def impact_barrels():
    for row,yaw,turn in zip(site['crash_barrels'],site['crash_lid_yaw_deg'],site['crash_slot_yaw_deg'],strict=True):
        x,y,tone,*tall = row
        o = Instance('impact_barrel',base((x,y)))
        o.obj['variant'] = 'tall' if tall else 'stepped'
        o.obj['lid_yaw_deg'] = yaw
        outline = TALL if tall else STEPPED
        notch = .145 if tall else .110
        (r0,z0),(r1,z1) = outline[1:3]
        edge = r0+(r1-r0)*(notch-z0)/(z1-z0),notch
        slots = [radians(turn+120*i) for i in range(3)]
        turned(o,'foot',TONE[tone],[*outline[:2],edge],slots)
        turned(o,'tub',TONE[tone],[edge,*outline[2:]])
        # The lid turns independently of the tub. Six high ribs reach its edge, six low ones lie between them.
        o.lid = outline[-1][1]
        turned(o,'cover','rubber',[(r,o.lid+z) for r,z in LID])
        for i in range(6):
            a = radians(yaw)+i*pi/3
            rib(o,a,.022,.430,.004,.028,.022)
            rib(o,a+pi/6,.100,.370,.006,.010,.014)
        o.finish()
