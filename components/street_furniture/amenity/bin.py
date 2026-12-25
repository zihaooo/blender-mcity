"""Pierced recycling bin of the town streets. Dimensions in metres."""
from components.shared.panel.model import panel
from mcity.blender.parts import Matrix, base, cos, pi, sin


def bin(o):
    # Pierced lower basket and a suspended, conical recycling hopper.
    # Roll the pierced blanks around their own axes, including hole walls.
    def wrap(label,r,h,base,tiles,offset,holes):
        pitch = 2*pi*r/tiles
        key = o.path,label,'iron'
        for i in range(tiles):
            verts,_ = o.parts[key]
            start = len(verts)
            corners = [(u*pitch/2,v*h/2) for u,v in ((1,1),(-1,1),(-1,-1),(1,-1))]
            panel(o,label,'iron',r,base+h/2,corners,depth=.003,holes=holes)
            def roll(x,y,z):
                a = (i+offset)*2*pi/tiles+y/r
                return x*cos(a),x*sin(a),z
            verts[start:] = [roll(*v) for v in verts[start:]]

    # Nine tapered rays per fan. Stagger alternate courses by half a pitch.
    slots = []
    for j in range(-4,5):
        slots.append([(r*sin(.235*j+d),r*cos(.235*j+d)-.032)
                      for r,d in ((.018,-.073),(.063,-.073),(.063,.073),(.018,.073))])
    # The lower rim, ten rows of slots and upper rim fill the 0.78 m
    # basket. The narrow opening under the funnel is visible from both sides.
    for row in range(10):
        wrap('basket',.281,.069,.079+.069*row,13,.5*(row%2),slots)
    o.post('floor','iron',0,0,.055,.08,.281,n=52)
    for z in (.052,.764,.925,1.190):
        ring(o,z)
    opening = [(.05*cos(j*pi/16),.058+.05*sin(j*pi/16)) for j in range(32)]
    for j in range(12):
        angle = j*pi/6
        # Four round apertures directly below the lid.
        half = .285*.26795
        outline = [(-half,-.133),(half,-.133),(half,.133),(-half,.133)]
        panel(o,'hopper','iron',.279,1.068,outline,depth=.006,
              rotation=Matrix.Rotation(angle,3,'Z'),holes=[opening] if j%3==0 else [])
    o.post('funnel','iron',0,0,.868,.932,.108,.282,n=48)
    for j in range(4):
        a = pi/4+j*pi/2
        rot = Matrix.Rotation(a,3,'Z')
        o.box('upright','iron',(.295*cos(a),.295*sin(a),.603),(.025,.03,1.208),rot)
        o.post('shoe','iron',.295*cos(a),.295*sin(a),-.004,.023,.022,n=16)
    for lo,hi,r,s in ((1.207,1.235,.327,.327),(1.235,1.248,.327,.233),
                      (1.248,1.264,.233,.202),(1.264,1.272,.202,.098),(1.272,1.288,.098,.046)):
        o.post('lid','iron',0,0,lo,hi,r,s,n=52)


def ring(o,z):
    for j in range(52):
        a,b = 2*pi*j/52,2*pi*(j+1)/52
        o.beam('rim','iron',(.286*cos(a),.286*sin(a),z+.012),
               (.286*cos(b),.286*sin(b),z+.012),.018,.024)
