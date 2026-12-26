"""Wooden lattice panels. Dimensions in metres."""
from components.shared.surface import grade
from mcity.blender.parts import Vector, base, np


def lattice(o, a, b, front):
    """Diagonal lattice between two rails from a to b. Local X runs along the panel, heights from the pavement.

    front says which way the laths on the street side run as seen from there, to the right: rising or falling."""
    length = (Vector(b)-Vector(a)).length
    start = grade(o)
    slope = (base(b).z-base(a).z)/length
    low,high = .425,1.072
    at = lambda x,y,z: (x,y,start+slope*x+z)
    for z in (low,high):
        o.beam('rail','driftwood',at(0,0,z),at(length,0,z),.09,.14)
    span = high-low
    near = -.012 if front=='rising' else .012
    for s,y in ((1,near),(-1,-near)):
        for u in np.arange(-span,length,.16):
            p,q = max(u,0),min(u+span,length)
            if q-p < .03:
                continue
            z = [low+(v-u) if s>0 else high-(v-u) for v in (p,q)]
            o.beam('lath','driftwood',at(p,y,z[0]),at(q,y,z[1]),.012,.04)
