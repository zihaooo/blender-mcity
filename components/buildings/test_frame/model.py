"""Buildings / test frame. Dimensions in metres.

Two lines of four square galvanized columns carry a round timber beam. The
insulated wires between the lines end in strain-insulator chains.
"""
from parts import Instance, Vector, angle, ground, np, site

BEAM = 6.24
INNER = (12.25,15.6)      # stations of the two middle columns


def column(o, x, foot):
    o.box('column','zinc',(x,0,(BEAM+.06+foot)/2),(.2,.2,BEAM+.06-foot))
    for side in (-1,1):
        # Saddle plates clamp the timber on both faces.
        o.box('saddle','metal',(x,.145*side,BEAM-.02),(.34,.016,.46))
        o.rod('bolt','iron',(x-.11,.165*side,BEAM-.19),(x+.11,.165*side,BEAM-.19),.014,n=6)
    o.box('seat','metal',(x,0,BEAM-.16),(.36,.36,.02))
    o.box('head','zinc',(x,0,BEAM+.31),(.16,.16,.46))
    for dz in (.42,.58):
        o.box('yoke','iron',(x,0,BEAM+dz),(.3,.3,.045))


def frames():
    lines,beams = site['frames'],site['frame_beams']
    for (a,b),(low,high) in zip(lines,beams,strict=True):
        # The beam climbs with the road. Build it level at its low end, then
        # shear the assembly, so that the columns stay plumb.
        o = Instance('test_frame','building',(*a,low-BEAM),angle(a,b))
        length = (Vector(a)-Vector(b)).length
        slope = (high-low)/length
        stations = (0,*INNER,length)
        for x in stations:
            grade = ground(*Vector(a).lerp(Vector(b),x/length))-o.start.z
            column(o,x,grade-.4-slope*x)
        o.rod('crossarm','wood',(-.18,0,BEAM),(length+.18,0,BEAM),.131,n=16)
        if a==lines[0][0]:
            for x in stations:
                far = Vector(lines[1][0]).lerp(Vector(lines[1][1]),x/length)
                wires(o,Vector((x,0,BEAM+.5)),o.local((*far,beams[1][0]+.5)))
        for verts,_ in o.parts.values():
            verts[:] = [(u,v,w+slope*u) for u,v,w in verts]
        o.finish()


def wires(o, start, end):
    """A pair of sagging wires with a strain-insulator chain at each end."""
    for y in (-.12,.12):
        side = Vector((y,0,0))
        points = [start.lerp(end,t)+side-Vector((0,0,1.25*t*(1-t))) for t in np.linspace(0,1,13)]
        for p,q in zip(points,points[1:]):
            o.rod('wire','iron',p,q,.01,n=6)
        for s,e in ((points[0],points[1]),(points[-1],points[-2])):
            axis = (e-s).normalized()
            for k in range(6):
                p = s+axis*(.28+.075*k)
                o.rod('insulator','slate',p,p+axis*.045,.058,.03,10)
