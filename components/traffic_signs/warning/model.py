"""Traffic signs / warning. Dimensions in metres."""
from mcity.blender.parts import cos, pi, sin
from components.traffic_signs.panel.model import IN, INK, Vector, arrow, blank, board, diamond, fillet, panel, pedestrian, rectangle
from .crossing import solar_crossings


def ped(o,z,hand,side=1,size=30):
    # A 30 in or 24 in crossing sign above a 24 x 12 in arrow plaque.
    # '30s' is the plain yellow 30 in sign above the small plaque.
    if size=='30s':
        x = diamond(o,z,'crossing_yellow',30*IN,side)
        pedestrian(o,x,z,side)
        fasteners(o,x+INK,z,.86)
        low = z-.674
        x = board(o,low,24*IN,12*IN,'crossing_yellow',side)
        arrow(o,x,low,(-hand*.145,.09),(hand*.15,-.09),.062,side)
        return
    # The large one is fluorescent above a faded plaque.
    x = diamond(o,z,'crossing_yellow' if size==30 else 'warning_yellow',size*IN,side)
    pedestrian(o,x,z,side,size)
    if size==24:
        fasteners(o,x+INK,z,.61)
    low = z-(.68 if size==30 else .576)
    x = board(o,low,24*IN,12*IN,'pale_yellow' if size==30 else 'warning_yellow',side)
    if size==30:        # plaque measured at N24 2817/2 and 2813/2
        arrow(o,x,low,(-hand*.15,.09),(hand*.15,-.095),.062,side)
    else:
        arrow(o,x,low,(-hand*.168,.0824),(hand*.168,-.0896),.0624,side)


def fasteners(o,x,z,spacing):
    for h in (z-spacing/2,z+spacing/2):
        o.rod('washer','aluminium',(x,0,h),(x+.002,0,h),.013,n=20)
        o.rod('hex_head','zinc',(x+.002,0,h),(x+.009,0,h),.0085,n=6)
        o.rod('nut','zinc',(-.036,0,h),(-.0254,0,h),.009,n=6)


def two_direction(o,z):
    # W1-7, SHS 2012 sheet. Mcity has rounded, swept-back shoulders.
    x = board(o,z,48*IN,24*IN,'warning_yellow',inset=.5*IN,border=.75*IN,r=1.875*IN,ink='sign_ink')
    # One continuous ink surface. Mirror the tangent arc and the notch in
    # both axes, leaving a 6.5 inch shaft and no coplanar overlap.
    q = [(19.75,0)]
    for i in range(19):
        a = (53+141*i/18)*pi/180
        q.append((6.7+cos(a),7.75+sin(a)))
    q.append((6.8,3.25))
    upper = q+[(-u,v) for u,v in reversed(q)]
    outline = upper+[(u,-v) for u,v in reversed(upper[1:-1])]
    panel(o,'two_direction_arrow','sign_ink',x,z,[(u*IN,v*IN) for u,v in outline])
    fasteners(o,x+INK,z,15*IN)


def chevron(o,z,width,faded=False):
    """faded: the print is bleached to orange and the plate is creased along its post."""
    # W1-8. The three smaller boards have wider margins than the 24 in panels.
    height,margin,spacing = {18:(24,1,18), 24:(30,.875,24)}[width]
    o.obj['width_in'] = width
    w = width*IN/2
    h = (height/2-margin)*IN
    x = blank(o,z,rectangle(2*w,height*IN,IN),'faded_yellow' if faded else 'warning_yellow',IN)
    tip = w-margin*IN
    if faded:
        panel(o,'crease','sign_ink',x+INK,z,[(-.0012,-.29),(.0018,-.29),(.0035,-.12),(.0012,.03),(.0015,.17),(.003,.285),(-.001,.285),(-.0012,.03)])
    panel(o,'chevron','faded_arrow' if faded else 'sign_ink',x,z,[(-tip,0),(0,h),(tip,h),(0,0),(tip,-h),(0,-h)])
    fasteners(o,x+INK,z,spacing*IN)


def advisory(o,z):
    # W13-1P, 18 in square, on the ramp side of the reeds. The number is read in g2057/1 to g2066/1; MPH stands behind the reeds.
    from components.traffic_signs.panel.alphabet import legend
    x = board(o,z,18*IN,18*IN,'warning_yellow',inset=.375*IN,border=.5*IN,r=1.5*IN)
    legend(o,'1',x,z+.068,8*IN,series='D',y=-.115)
    legend(o,'O',x,z+.068,8*IN,series='D',y=.065,width=.145)
    legend(o,'MPH',x,z-.130,4*IN)
    fasteners(o,x+INK,z,15*IN)


def circulate(o,x,z):
    # Three arrows on one ring, fitted in the rectified plates of g4569/2, g4579/2, g6036/1 and N24 2771/0 to 2786/2.
    # Each head is a straight triangle whose base and tip both lie on the ring.
    ring,width,base,tip,half = .289,.085,1.303,1.923,.133
    center = Vector((.018,-.012))
    for k in range(3):
        def p(t,r=ring):
            return center+r*Vector((cos(1.033+k*2*pi/3+t),sin(1.033+k*2*pi/3+t)))
        u = (p(tip)-p(base)).normalized()
        out = Vector((u.y,-u.x))
        head = fillet([p(base)+half*out,p(tip),p(base)-half*out],.012)
        m = len(head)//3
        outer = [p((base+.041)*i/16,ring+width/2) for i in range(17)]
        inner = [p((base-.055)*i/16,ring-width/2) for i in range(17)]
        panel(o,'arrow','iron',x,z,[*outer,*head[:m],p(tip),*head[2*m:],*reversed(inner)])


# Symbols of the diamonds in mm from the plate centre, registered on the border lines of the plates in July.
# W1-2 to the left, in three makes: level at g3161/2 to 3167/2 and mirrored at g3912/2 to 3919/2, tilted at g2283/2 to 2291/2, low at g5185/2 to 5192/2.
CURVE = {
    'level': [(-222,228),(-118,14),(-109,1),(-96,-5),(-84,-2),(-76,6),(-70,28),(-63,50),(-56,60),(-20,38),(16,16),(46,-6),(67,-32),(82,-60),(90,-90),(93,-122),
              (93,-258),(200,-258),(200,-98),(196,-62),(186,-26),(168,14),(138,56),(98,93),(55,122),(5,153),(5,161),(38,192),(46,206),(43,219),(32,228)],
    'tilted': [(-221,225),(-119,42),(-99,8),(-88,1),(-78,2),(-69,11),(-57,70),(-50,79),(-16,67),(19,50),(46,28),(73,-6),(85,-42),(89,-75),(90,-259),(198,-259),
               (198,-62),(190,-14),(176,27),(157,62),(119,108),(80,138),(3,180),(3,188),(42,238),(43,249),(37,258),(27,261),(4,259)],
    'low': [(-226,187),(-172,96),(-102,-17),(-93,-27),(-81,-33),(-70,-30),(-61,-18),(-51,36),(-44,43),(-14,39),(13,27),(38,8),(67,-25),(84,-58),(92,-92),(95,-221),
            (202,-221),(202,-103),(197,-61),(184,-14),(152,47),(117,84),(74,115),(14,149),(13,157),(39,208),(40,222),(33,234),(18,240),(-3,239),(-96,214)]}
# W1-5 at g1777/2 to 1783/2.
WINDING = [(39,369),(-86,194),(-95,178),(-94,165),(-84,156),(-61,157),(-17,169),(-14,150),(-18,128),(-31,118),(-60,106),(-87,93),(-107,75),(-126,50),(-138,16),
           (-141,-15),(-137,-45),(-125,-73),(-104,-99),(-72,-121),(-30,-137),(8,-148),(28,-158),(38,-173),(38,-187),(30,-200),(-9,-225),(-33,-250),(-46,-280),
           (-51,-313),(-51,-364),(45,-364),(45,-318),(50,-305),(63,-291),(95,-270),(112,-252),(126,-229),(134,-201),(136,-170),(131,-143),(121,-119),(106,-99),
           (88,-82),(66,-69),(20,-53),(-31,-35),(-41,-25),(-44,-13),(-42,1),(-34,11),(-5,25),(27,40),(45,53),(60,71),(74,96),(82,126),(84,167),(149,154),(160,157),
           (167,167),(167,178),(160,189)]
# W3-1 at g0873/2 and g5735/2: its arrow; the red octagon has a white rim.
AHEAD = [(0,520),(-222,313),(-230,303),(-226,294),(-214,293),(-76,309),(-76,178),(76,178),(76,309),(214,293),(226,294),(230,303),(222,313)]


def warning(o,z,kind,make=None):
    """make: width of the board in inches, or the make of the curved arrow."""
    if kind.startswith('walk'):
        ped(o,z,1 if kind=='walk_right' else -1,size=make)
    elif kind=='chevron':
        chevron(o,z,*make)
    elif kind=='both':
        two_direction(o,z)
    elif kind=='advisory':
        advisory(o,z)
    else:
        x = diamond(o,z,size=.9144 if kind in ('roundabout','stop_ahead') else .762)
        ink = lambda label,q,s=1: panel(o,label,'iron',x,z,[(.001*s*u,.001*v) for u,v in q])
        if kind in ('left','right'):
            ink('curved_arrow',CURVE[make],-1 if kind=='right' else 1)
        elif kind=='winding':
            ink('winding_arrow',WINDING)
        elif kind=='roundabout':
            circulate(o,x,z)
        elif kind=='stop_ahead':
            ink('arrow',AHEAD)
            for mat,across,lift in (('white',.4826,0),('vermilion',.447,INK)):
                r = across/2/cos(pi/8)
                panel(o,'octagon_'+mat,mat,x+lift,z-.150,[(r*cos(pi/8+k*pi/4),r*sin(pi/8+k*pi/4)) for k in range(8)])
            o.rod('hex_head','zinc',(x+INK,0,z+.043),(x+INK+.007,0,z+.043),.0085,n=6)
        elif kind=='freeway':
            from components.traffic_signs.panel.alphabet import legend
            # Read on the plate at g1921/2, g1917/2 and N24 6676/3.
            legend(o,'PAVEMENT',x,z+.045,5*IN,y=-.013,width=.707)
            legend(o,'ENDS',x,z-.154,5*IN,y=-.004,width=.341)
        if kind in ('left','right','winding','freeway'):
            fasteners(o,x+INK,z+.004,.765)


def cross_ahead(o,z):
    x=diamond(o,z,'warning_yellow',.762)      # against the plaque, g470/2 and g5481/2
    pedestrian(o,x,z,size='work')
    x=board(o,z+1.165,30*IN,18*IN,'marker_base')
    arrow(o,x,z+1.165,(-.162,-.135),(.171,.131),.085)


def share(o,z):
    from components.traffic_signs.panel.alphabet import legend
    x=board(o,z,18*IN,24*IN,'warning_yellow')
    for delta,line in [(.166,'SHARE'),(0,'THE'),(-.166,'ROAD')]:
        legend(o,line,x,z+delta,.102)
