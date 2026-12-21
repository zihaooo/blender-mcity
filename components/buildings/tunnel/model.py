"""Buildings / tunnel. Dimensions in metres."""
from parts import Instance, Vector, angle, base, ground, np, site


def tunnel():
    a,b = site['tunnel']
    h = max(ground(*a),ground(*b))+4.35
    o = Instance('tunnel','building',base(a),angle(a,b))
    length = (Vector(b)-Vector(a)).length
    top = h-o.start.z
    for k in (-1,1):
        y = 4.23*k
        o.box('foundation','concrete',(length/2,y,.20),(length,.45,1.47))
        o.box('cladding','metal',(length/2,y,top/2+.31),(length,.19,top-.55))
        for z in np.arange(1,top,.18):
            o.box('ribs','zinc',(length/2,y-.10*k,z),(length,.064,.057))
    o.box('roof','zinc',(length/2,0,top+.15),(length+.28,8.84,.23))
    for x in np.linspace(.03,length-.03,8):
        for k in (-1,1):
            o.box('column','steel',(x,k*4.06,top/2),(.19,.21,top))
            o.beam('brace','steel',(x,k*4,top-.72),(x,k*3.19,top),.125)
        o.box('rafter','steel',(x,0,top-.07),(.19,8.23,.21))
    for dx in np.arange(.12,length,.195):
        o.box('roof_ribs','metal',(dx,0,top+.01),(.057,8.36,.081))
    for side,x in [(-1,-.13),(1,length+.13)]:
        y=2.09*side
        for dy in (-.64,.64):
            o.box('bracket','metal',(x,y+dy,top+.265),(.057,.068,.59))
        o.box('blank','iron',(x,y,top+.571),(.076,1.922,.614))
        o.box('clearance','gold',(x+side*.041,y,top+.571),(.012,1.855,.55))
        o.text("13 FT  9 IN",(x+side*.049,y,top+.571),.342,'iron',side=side)
    o.finish()
