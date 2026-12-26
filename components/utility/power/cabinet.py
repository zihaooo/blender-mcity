"""Cabinets of the power supply on slabs, feet and poles. Dimensions in metres."""
from components.shared.curves import smooth


def steel_cabinet(o, foot, w=.90, d=1.45):
    """White case with a low hipped lid and four lifting lugs. Local +X is the plain front, foot the MAP height of its lower edge.

    Read on unrolled photos of both drives; the back and the left side are not visible in any of them."""
    z,h = foot-o.start.z,1.470
    o.box('case','white',(-d/2,0,z+h/2-.10),(d,w,h+.20))
    o.box('door_seam','iron',(-.002,-.010,z+.142),(.010,w-.030,.016))
    for v in (1.170,.490):
        o.rod('lock','iron',(-.001,-.410,z+v),(.005,-.410,z+v),.011,n=14)
    # Raised panels in the middle of the right side, with a seam between the upper and the lower one and a lever at the rear.
    for low,high in ((.012,.285),(.301,1.425)):
        o.box('side_panel','white',(-.730,w/2+.012,z+(low+high)/2),(.800,.030,high-low))
    o.box('panel_seam','iron',(-.730,w/2+.006,z+.293),(.794,.016,.020))
    o.rod('lever_hub','aluminium',(-1.095,w/2+.026,z+.825),(-1.095,w/2+.058,z+.825),.020,n=16)
    o.box('lever','iron',(-1.095,w/2+.052,z+.625),(.024,.014,.380))
    x0,x1,y,low,edge = -d-.040,.040,w/2+.040,z+h,z+h+.070
    o.box('lid','white',((x0+x1)/2,0,(low+edge)/2),(x1-x0,2*y,edge-low))
    ridge = [(-d/2-.28,0,edge+.026),(-d/2+.28,0,edge+.026)]
    o.add('lid_top','white',[(x0,-y,edge),(x1,-y,edge),(x1,y,edge),(x0,y,edge),*ridge],[(3,2,1,0),(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4)])
    for x in (-.030,-d+.030):
        for s in (-1,1):
            o.box('lug','white',(x,s*.395,edge+.030),(.010,.090,.070))
            o.rod('lug_hole','iron',(x-.0056,s*.395,edge+.040),(x+.0056,s*.395,edge+.040),.010,n=14)


def pole_box(o, w, d, h, low):
    """Plain steel case of the south gate on two round posts, below it five conduits that sweep aside into the ground.

    low is the MAP height of the lower edge of the case. The front is one cover with rounded edges, hinged on the left
    and held by four screws; there is no lid, no latch and no handle. Read on unrolled photos of both drives."""
    z = low-o.start.z
    x0,x1 = .025,.025+d
    pipe,grip = .024,.031
    for y,top in ((-.567,.980),(.547,1.030)):
        o.post('post','zinc',0,y,-.35,z+top,pipe,n=20)
        o.post('cap','zinc',0,y,z+top,z+top+.015,pipe,.012,20)
        # Tee fittings hold the two pipes that carry the case.
        for a,b in ((.845,.935),(-.035,.06)):
            o.post('tee','metal',0,y,z+a,z+b,grip,n=20)
    for v in (.905,.018):
        o.rod('rail','zinc',(0,-.567,z+v),(0,.547,z+v),.021,n=16)
    o.box('case','case_white',((x0+x1-.040)/2,0,z+h/2),(x1-.040-x0,w-.006,h-.006))
    # Cover: its bent edges are rounded. The last ring lies in the front already, so that the front itself is shaded flat.
    rings = [(x1-.040,0),(x1-.012,0),(x1-.0035,.0035),(x1,.012),(x1,.014)]
    v = [(x,a*(w/2-e),z+h/2+b*(h/2-e)) for x,e in rings for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
    f = [(3,2,1,0),(16,17,18,19)]+[(4*j+i,4*j+(i+1)%4,4*j+4+(i+1)%4,4*j+4+i) for j in range(4) for i in range(4)]
    o.add('cover','case_white',v,f)
    for y,v in ((0,.855),(.402,.778),(.402,.128),(0,.058)):
        o.rod('cover_screw','metal',(x1-.002,y,z+v),(x1+.005,y,z+v),.011,n=12)
    # Dark pane in the side beside the screws.
    o.box('pane_frame','rubber',(x0+.170,w/2,z+.790),(.178,.006,.182))
    o.box('pane','iron',(x0+.170,w/2+.002,z+.790),(.160,.008,.164))
    # Conduits, strapped to a slotted channel between the posts.
    o.box('channel','zinc',(.045,-.010,z-.245),(.041,1.114,.041))
    for x,path in ((.092,[(-.417,0),(-.417,-.35),(-.417,-1)]),
                   (.092,[(-.330,0),(-.330,-.30),(-.326,-.46),(-.285,-.66),(-.250,-.80),(-.23,-1)]),
                   (.092,[(-.252,0),(-.252,-.28),(-.240,-.42),(-.175,-.58),(-.085,-.72),(.02,-.84),(.09,-1)]),
                   (.115,[(-.175,0),(-.175,-.20),(-.155,-.34),(-.085,-.49),(.005,-.64),(.08,-.78),(.13,-1)]),
                   (.075,[(-.097,0),(-.097,-.28),(-.080,-.44),(-.030,-.60),(.035,-.74),(.09,-.86),(.12,-1)])):
        y = path[0][0]
        o.tube('conduit','aluminium',smooth([(.092 if v>-.2 else x,u,z+v) for u,v in path]),.0185,12)
        o.box('strap','metal',(.092,y,z-.245),(.044,.046,.022))
    o.smooth |= {'post','rail','conduit','tee','cover'}


def pad_cabinet(o, w, d, h, top, kind='cabinet'):
    """Closed cabinet on its own slab or a dry transformer on feet. h counts from the bottom of the case at height top."""
    z = top-o.obj.location.z
    if kind=='transformer':
        return transformer(o,w,d,h,z)
    o.box('pad','concrete',(0,0,z-.25),(d+.07,w+.07,.5))
    o.box('case','aluminium',(0,0,z+(h-.083)/2),(d-.024,w-.012,h-.083))
    o.box('hood','aluminium',(0,0,z+h-.040),(d,w,.080))
    o.box('door','aluminium',(d/2-.006,0,z+(h-.083)/2),(.012,w-.1,h-.101))


def transformer(o, w, d, h, z):
    o.box('case','zinc',(0,0,z+(h-.032)/2),(d,w,h-.032))
    o.box('hood','zinc',(0,0,z+h-.016),(d+.012,w+.012,.032))
    for x in (-1,1):
        for y in (-1,1):
            o.box('foot','zinc',(x*(d/2-.05),y*(w/2-.04),z-.12),(.09,.06,.25))
        # Sloping rain hood above the air slots at the front and at the back.
        side = [(d/2-.004,h-.034),(d/2+.095,h-.125),(d/2+.095,h-.150),(d/2+.055,h-.187),(d/2-.004,h-.187)]
        v = [(x*a,y*(w/2+.004),z+b) for y in (-1,1) for a,b in side]
        n = len(side)
        f = [tuple(range(n)),tuple(range(2*n-1,n-1,-1)),*[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]]
        o.add('rain_hood','zinc',v,f if x>0 else [q[::-1] for q in f])
    o.box('maker_plate','divider_yellow',(d/2+.001,0,z+h-.200),(.002,.34,.018))
    for width,low,high in ((.150,.405,.225),(.095,.540,.430)):
        o.box('notice','trim',(d/2+.001,0,z+h-(low+high)/2),(.002,width,low-high))
    o.tube('conduit','trim',[(0,-w/2+.02,z+.135),(.03,-w/2-.08,z+.125),(.10,-w/2-.26,z+.050),(.17,-w/2-.44,z-.060)],.034,16)
    o.smooth |= {'conduit'}
