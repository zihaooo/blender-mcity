"""Buildings / tunnel. Dimensions in metres."""
from parts import Instance, Vector, angle, base, ground, np, site


def tunnel():
    a,b = site['tunnel']
    rise = ground(*b) - ground(*a)
    o = Instance('tunnel','building',base(a),angle(a,b))
    length = (Vector(b)-Vector(a)).length
    # The roof follows the approach grade. The median soffit in both
    # surveys is about 4.4 m above the road along the whole span.
    top = 4.43
    length = np.hypot(length, rise)
    o.obj.rotation_euler.y = -np.arcsin(rise/length)
    for k in (-1,1):
        y = 4.36*k
        o.box('foundation','concrete',(length/2,y,.20),(length,.62,1.47))
        o.box('cladding','metal',(length/2,y,top/2+.31),(length,.19,top-.55))
        for x in np.linspace(.035,length-.035,9):
            o.box("seam","slate",(x,y+.121*k,2.72),(.041,.054,3.566))
        for z in np.arange(1.02,top,.154):
            o.box("fold","zinc",(length/2,y+.104*k,z),(length,.033,.063))
        o.box("sill","slate",(length/2,y+.142*k,.964),(length,.119,.072))
        for z in np.arange(1,top,.18):
            o.box('ribs','zinc',(length/2,y-.10*k,z),(length,.064,.057))
    o.box('roof','zinc',(length/2,0,top+.15),(length+.28,9.10,.23))
    for x in np.linspace(.03,length-.03,8):
        for k in (-1,1):
            o.box('column','steel',(x,k*4.19,top/2),(.19,.21,top))
            o.beam('brace','steel',(x,k*4,top-.72),(x,k*3.19,top),.125)
        o.box('rafter','steel',(x,0,top-.07),(.19,8.58,.21))
    for dx in np.arange(.12,length,.195):
        o.box('roof_ribs','metal',(dx,0,top+.01),(.057,8.6,.081))
    for side,x in [(-1,-.13),(1,length+.13)]:
        y=2.09*side
        for dy in (-.64,.64):
            o.box('bracket','metal',(x,y+dy,top+.265),(.057,.068,.59))
        o.box('blank','iron',(x,y,top+.571),(.076,1.922,.614))
        o.box('clearance','gold',(x+side*.041,y,top+.571),(.012,1.855,.55))
        o.text("13 FT  9 IN",(x+side*.049,y,top+.571),.342,'iron',side=side)
    o.finish()
