"""Traffic signs / channelizer. Dimensions in metres."""
from mcity.blender.parts import Instance, base, site, cos, sin, pi
from .cone import cones
from .drum import drums
from components.road_protection.crash_cushion.sand_barrel import impact_barrels


def ballast(o,dx,dy):
    # Bag of ballast with a broad seam, gathered neck and tied ends.
    # The third bag lies across the grass, with the knot beside the body.
    low = dx>.1
    section = [(0,.097),(.036,.143),(.126,.155),(.203,.132),(.314,.074),
               (.409,.031),(.426,.03),(.484,.09),(.53,.075)]
    verts, faces = [], []
    n=24
    for j,(h,r) in enumerate(section):
        t = max(0,(h-.117)/.413)
        for k in range(n):
            a = 2*pi*k/n
            x = r*cos(a)
            y = r*sin(a)*(.68 if j>5 else .88)
            verts.append((x+dx*t,y+dy*t,h*(.51 if low else 1.)))
            if j:
                i=(j-1)*n
                b=(k+1)%n
                faces.append((i+k,i+b,i+n+b,i+n+k))
    faces += [tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))]
    o.add('bag','orange',verts,faces)
    z=.417*(.51 if low else 1.)
    o.post('tie','iron',dx*.73,dy*.73,z-.006,z+.006,.033)
    o.finish()


def channelizers():
    cones()
    drums()
    impact_barrels()
    for xy,offset in zip(site['ballast'],site['ballast_knot_offsets_m'],strict=True):
        o = Instance('sandbag',base(xy))
        ballast(o,*offset)
