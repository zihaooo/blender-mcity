"""Picnic table and bar box. Dimensions in metres."""
from components.shared.surface import grade


def picnic_table(o):
    """Local Y runs along the boards."""
    for x in (-.29,-.1,.1,.29):
        o.box('top','aluminium',(x,0,.76),(.18,2.44,.04))
    for x in (-.74,.74):
        o.box('bench','aluminium',(x,0,.45),(.25,2.44,.04))
    for y in (-.87,.87):
        o.beam('bench_rail','zinc',(-.8,y,.41),(.8,y,.41),.045)
        o.beam('top_rail','zinc',(-.36,y,.72),(.36,y,.72),.045)
        for s in (-1,1):
            o.rod('leg','zinc',(.3*s,y,.72),(.74*s,y,0),.024,n=10)
        o.rod('stay','zinc',(0,y,.44),(0,y*.35,.73),.016,n=8)


def bar_box(o):
    """Weathered hollow box of seven boards on four legs, open at the top inside a flat frame. Heights from the pavement."""
    z0 = grade(o)
    low,high,half,out = z0+.22,z0+1.205,.31,.40
    pitch = (high-low)/7
    for k in range(7):
        z = low+(k+.5)*pitch
        for s in (-1,1):
            o.box('board','driftwood',(s*(half-.0125),0,z),(.025,2*half,pitch-.006))
            o.box('board','driftwood',(0,s*(half-.0125),z),(2*half-.05,.025,pitch-.006))
    o.box('core','bark',(0,0,(low+high)/2-.05),(2*half-.055,2*half-.055,high-low-.12))
    for x in (-1,1):
        o.box('top','driftwood',(x*(out-.08),0,high+.021),(.16,2*out,.042))
        o.box('top','driftwood',(0,x*(out-.08),high+.021),(2*out-.32,.16,.042))
        for y in (-1,1):
            o.box('leg','driftwood',(x*(half-.07),y*(half-.07),(z0-.03+low+.1)/2),(.09,.09,low+.13-z0))
