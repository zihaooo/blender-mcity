"""Roads / crossing. Dimensions in metres."""
from mcity.blender.parts import Instance, Vector, base, np, site
from .signal import signal


def crossing():
    for row,details in zip(site['crossing_signals'],site['crossing_details'],strict=True):
        signal(*row,details)
    o = Instance('track',base((-18.7,133.06)),-.156)
    for side in (-.7175,.7175):
        pts = []
        for dx in np.linspace(-6.1,6.2,26):
            x,y,_ = o.start+o.inv.transposed() @ Vector((dx,side,0))
            pts.append(o.local(base((x,y),-.005)))
        for p,q in zip(pts,pts[1:]):
            o.beam('rail','rail',p,q,.069,.024)
            for hand in (-1,1):
                d=Vector((0,hand*.054,-.002))
                o.beam('flangeway','iron',p+d,q+d,.037,.017)
    o.finish()
