"""Stub of a fluted lantern post or light bollard without its head. Dimensions in metres."""
from components.street_lamps.pole.foundation import cast_base
from mcity.blender.parts import Instance, base, cos, pi, sin, site


def post_stubs():
    # Measured at g4334/0, g4334/2, g1117/5 and N24 12701/4: fluted shaft up to .345, a plain neck up to .437.
    for x,y in site['post_stubs']:
        o = Instance('post_stub',base((x,y)))
        n = 16
        ring = [(r*cos(a),r*sin(a)) for i in range(n) for r,a in
                (((.0375,(i-.28)*2*pi/n),(.0375,(i+.28)*2*pi/n),(.0335,(i+.5)*2*pi/n)))]
        m = len(ring)
        o.add('shaft','iron',[(u,v,h) for h in (-.10,.345) for u,v in ring],
              [tuple(reversed(range(m))),tuple(range(m,2*m))]+[(i,(i+1)%m,m+(i+1)%m,m+i) for i in range(m)])
        cast_base(o,'flange','iron',[(-.02,.050),(.008,.050),(.013,.042),(.014,.037)])
        cast_base(o,'neck','iron',[(.340,.030),(.425,.030),(.433,.027),(.437,.021)])
        o.finish()
