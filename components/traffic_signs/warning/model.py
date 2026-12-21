"""Traffic signs / warning. Dimensions in metres."""
from parts import cos, pi, sin
from components.traffic_signs.panel.model import INK, arrow, board, diamond, panel, stroke, walker
from .crossing import solar_crossings


def ped(o,z,hand,side=1):
    x = diamond(o,z,'yellow',.762,side,.095)
    walker(o,x,z,side)
    low = z-.77
    x = board(o,low,.68,.33,'yellow',side,.095)
    arrow(o,x,low,(-hand*.21,.103),(hand*.21,-.112),.078,side)


def warning(o,z,kind):
    if kind.startswith('walk'):
        ped(o,z,1 if kind=='walk_right' else -1)
    elif kind=='chevron':
        width,height = (.487,.627) if o.start.x<0 else (.565,.706)
        x = board(o,z,width,height,'yellow')
        panel(o,'chevron','iron',x,z,[(a*width,b*height) for a,b in
              [(.42,.48),(-.02,0),(.42,-.48),(-.04,-.48),(-.458,0),(-.04,.48)]])
    elif kind=='both':
        x = board(o,z,1.17,.61,'yellow')
        for s in (-1,1):
            arrow(o,x,z,(-.04*s,0),(.50*s,0),.115)
    else:
        x = diamond(o,z,size=.9144 if kind in ('roundabout','stop_ahead') else .762)
        if kind in ('left','right','winding'):
            s = -1 if kind=='left' else 1
            pts = [(-.126,-.32),(-.126,-.086),(-.087,.024),(0,.115),(.124,.147)]
            if kind=='winding':
                pts = [(-.06,-.315),(.067,-.194),(.051,-.08),(-.088,.04),(-.081,.14),(.042,.211)]
            for _ in range(3):
                pts = [pts[0]]+[(a+(c-a)*t,b+(d-b)*t) for (a,b),(c,d) in zip(pts,pts[1:])
                                  for t in (.25,.75)]+[pts[-1]]
            stroke(o,x,z,[(a*s,b) for a,b in pts],.085)
            arrow(o,x+INK,z,((pts[-1][0]-.05)*s,pts[-1][1]),(.295*s,pts[-1][1]),.087)
        elif kind=='roundabout':
            for k in range(3):
                a = k*2*pi/3
                def p(t):
                    return (.247*cos(t),.247*sin(t))
                stroke(o,x,z,[p(a+j*.06) for j in range(21)],.06)
                arrow(o,x+INK,z,p(a+1),p(a+1.8),.068)
            small = diamond(o,z-.91,'yellow',.361)
            walker(o,small,z-.91,scale=.44)
            o.post('lower_mount','metal',0,0,z-1.08,z-.68,.035,path='traffic_sign/post')
        elif kind=='stop_ahead':
            o.rod('octagon','vermilion',(x,0,z-.102),(x+.012,0,z-.102),.202,n=8,phase=pi/8)
            arrow(o,x,z,(0,.13),(0,.392),.081)
        elif kind=='freeway':
            o.text('FREEWAY / ENDS',(x+.005,0,z),.15,'iron')


def cross_ahead(o,z):
    x=diamond(o,z,'gold',.762)
    walker(o,x,z)
    o.post('mount','metal',0,0,z+.16,z+.92,.025,path='traffic_sign/post')
    x=board(o,z+.886,.68,.434,'gold')
    arrow(o,x,z+.886,(-.162,-.135),(.171,.131),.085)


def share(o,z):
    from components.traffic_signs.panel.alphabet import legend
    x=board(o,z,.649,.69,'yellow')
    for delta,line in [(.164,'SHARE'),(0,'THE'),(-.164,'ROAD')]:
        legend(o,line,x,z+delta,.119)
