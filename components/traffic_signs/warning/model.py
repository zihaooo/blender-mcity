"""Traffic signs / warning. Dimensions in metres."""
from mcity.blender.parts import cos, pi, sin
from components.traffic_signs.panel.model import IN, INK, Vector, arrow, blank, board, diamond, fillet, panel, rectangle, stroke, walker
from .crossing import solar_crossings


def ped(o,z,hand,side=1,size=30):
    # A 30 in or 24 in crossing sign above a 24 x 12 in arrow plaque.
    # '30s' is the plain yellow 30 in sign above the small plaque.
    if size=='30s':
        x = diamond(o,z,'crossing_yellow',30*IN,side)
        walker(o,x,z,side)
        fasteners(o,x+INK,z,.86)
        low = z-.674
        x = board(o,low,24*IN,12*IN,'crossing_yellow',side)
        arrow(o,x,low,(-hand*.145,.09),(hand*.15,-.09),.062,side)
        return
    k = size/30
    # The large one is fluorescent above a faded plaque.
    x = diamond(o,z,'crossing_yellow' if size==30 else 'warning_yellow',size*IN,side,.095)
    walker(o,x,z,side,k)
    low = z-(.68 if size==30 else .576)
    x = board(o,low,24*IN,12*IN,'pale_yellow' if size==30 else 'warning_yellow',side,.095)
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


def chevron(o,z,width):
    # W1-8. The three smaller boards have wider margins than the 24 in panels.
    height,margin,spacing = {18:(24,1,18), 24:(30,.875,24)}[width]
    o.obj['width_in'] = width
    w = width*IN/2
    h = (height/2-margin)*IN
    x = blank(o,z,rectangle(2*w,height*IN,IN),'warning_yellow',IN)
    tip = w-margin*IN
    panel(o,'chevron','sign_ink',x,z,[(-tip,0),(0,h),(tip,h),(0,0),(tip,-h),(0,-h)])
    fasteners(o,x+INK,z,spacing*IN)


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


def warning(o,z,kind,width=None):
    if kind.startswith('walk'):
        ped(o,z,1 if kind=='walk_right' else -1,size=width)
    elif kind=='chevron':
        chevron(o,z,width)
    elif kind=='both':
        two_direction(o,z)
    else:
        x = diamond(o,z,size=.9144 if kind in ('roundabout','stop_ahead') else .762)
        if kind in ('left','right','winding'):
            s = -1 if kind=='left' else 1
            pts = [(-.126,-.32),(-.126,-.086),(-.087,.024),(0,.115),(.124,.147)]
            if kind=='winding':
                pts = [(-.082,-.331),(.105,-.194),(.083,-.112),(-.129,.019),(-.117,.09),(.053,.206)]
            for _ in range(3):
                pts = [pts[0]]+[(a+(c-a)*t,b+(d-b)*t) for (a,b),(c,d) in zip(pts,pts[1:])
                                  for t in (.25,.75)]+[pts[-1]]
            stroke(o,x,z,[(a*s,b) for a,b in pts],.085)
            if kind=='winding':
                arrow(o,x+INK,z,(-.036,.147),(.184,.297),.094)
            else:
                arrow(o,x+INK,z,((pts[-1][0]-.05)*s,pts[-1][1]),(.295*s,pts[-1][1]),.087)
        elif kind=='roundabout':
            circulate(o,x,z)
            small = diamond(o,z-.91,'warning_yellow',.361)
            walker(o,small,z-.91,scale=.44)
        elif kind=='stop_ahead':
            o.rod('octagon','vermilion',(x,0,z-.102),(x+.012,0,z-.102),.202,n=8,phase=pi/8)
            arrow(o,x,z,(0,.13),(0,.392),.081)
        elif kind=='freeway':
            from components.traffic_signs.panel.alphabet import legend
            # Read on the plate at g1921/2, g1917/2 and N24 6676/3.
            legend(o,'PAVEMENT',x,z+.045,5*IN,y=-.013,width=.707)
            legend(o,'ENDS',x,z-.154,5*IN,y=-.004,width=.341)


def cross_ahead(o,z):
    x=diamond(o,z,'gold',.762)
    walker(o,x,z)
    x=board(o,z+1.165,30*IN,18*IN,'marker_base')
    arrow(o,x,z+1.165,(-.162,-.135),(.171,.131),.085)


def share(o,z):
    from components.traffic_signs.panel.alphabet import legend
    x=board(o,z,18*IN,24*IN,'warning_yellow')
    for delta,line in [(.166,'SHARE'),(0,'THE'),(-.166,'ROAD')]:
        legend(o,line,x,z+delta,.102)
