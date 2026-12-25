"""Leaning frame of slotted channels with a cable box. Dimensions in metres."""
from components.shared.panel.model import panel
from mcity.blender.parts import Matrix, Vector, np


def strut(o, a, b, out):
    """Slotted steel channel, 41 mm square, open on the side out. a and b lie in the middle of the open side."""
    a,b = Vector(a),Vector(b)
    along = (b-a).normalized()
    n = (Vector(out)-along*along.dot(Vector(out))).normalized()
    turn = Matrix((n,along.cross(n),along)).transposed()
    length = (b-a).length
    slots = [[(-.0055,s),(.0055,s),(.0055,s+.021),(-.0055,s+.021)] for s in np.arange(.015,length-.04,.0508)]
    panel(o,'strut','zinc',-.041,0,[(-.0205,0),(.0205,0),(.0205,length),(-.0205,length)],depth=.0025,holes=slots,rotation=turn,origin=a)
    for s in (-1,1):
        o.box('strut','zinc',a+turn@Vector((-.0193,s*.01925,length/2)),(.0386,.0025,length),turn)
        o.box('strut','zinc',a+turn@Vector((-.00125,s*.0145,length/2)),(.0025,.007,length),turn)


def pipe_frame(o, top):
    """Leaning frame of slotted channels that carries a cable box, with a white pipe from the box into the ground.
    top is the MAP height of its upper edge in the middle. Local +X is the open side of the channels, +Y reads right from there."""
    h = top-o.start.z
    ground = -.02
    # Outer edge of the two legs at the ground and at the top: x, y. The rails rise to the right.
    feet,heads = ((.048,-.467),(.0235,.4905)),((-.003,-.487),(-.001,.4895))
    rise = lambda y: .0184*(y/.489)
    def edge(side, z):
        (x0,y0),(x1,y1) = feet[side],heads[side]
        t = (z-ground)/(h-ground)
        return Vector((x0+(x1-x0)*t,y0+(y1-y0)*t-(-1,1)[side]*.0205,z))
    for side in (0,1):
        strut(o,edge(side,-.30),edge(side,h+(-1,1)[side]*.0184),(1,0,0))
    for z in (h-.0205,h-.400,h-1.012):
        a,b = (edge(side,z+(-1,1)[side]*.0184) for side in (0,1))
        d = (b-a).normalized()
        strut(o,a+d*.0205,b-d*.0205,(1,0,0))
        # Plate and four bolts at each end.
        for side,p,q in ((0,a,d),(1,b,-d)):
            o.beam('strut_plate','zinc',p+Vector((.0015,0,0))-q*.018,p+Vector((.0015,0,0))+q*.105,.003,.038)
            low = Vector((.0015,0,-.075 if z>h-.1 else -.055))
            o.box('strut_plate','zinc',p+low,(.0028,.038,.11 if z>h-.1 else .15))
            for w in (Vector((.003,0,0)),q*.045+Vector((.003,0,0)),q*.088+Vector((.003,0,0)),Vector((.003,0,-.055))):
                o.rod('strut_bolt','rust',p+w,p+w+Vector((.007,0,0)),.0105,n=6)
    # Cable box behind the upper rails, its cables on the left side, and the pipe below it.
    o.box('cable_box','radio_grey',(-.095,-.040,h-.200),(.100,.175,.355))
    o.box('cable_box_lid','radio_grey',(-.043,-.040,h-.200),(.004,.183,.363))
    for y,z,k in ((-.155,h-.055,.030),(-.143,h-.100,.026)):
        o.box('cable_plug','iron',(-.080,y,z),(.030,.028,k))
    o.tube('box_cable','wire',[(-.080,-.160,h-.060),(-.080,-.156,h-.110),(-.082,-.143,h-.200),(-.082,-.146,h-.290),(-.085,-.136,h-.345),(-.090,-.120,h-.372)],.0045,8)
    o.tube('conduit','white',[(-.128,-.018,h-.370),(-.105,-.004,h-.90),(-.078,.012,ground),(-.066,.018,-.30)],.0225,16)
    o.tube('box_cable','wire',[(-.105,-.062,h-.370),(-.102,-.052,h-.50),(-.088,-.040,h-.95),(-.070,-.016,ground),(-.066,-.010,-.10)],.002,6)
