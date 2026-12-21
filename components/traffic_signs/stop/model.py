"""R1-1, 30 inch conventional road size. See the FHWA dimensions in the catalogue."""
from components.traffic_signs.panel.model import IN, INK, blank, panel, sin, cos, pi, disc, rectangle
from components.traffic_signs.panel.alphabet import legend


def stop(o,z,reverse=False):
    def octagon(across):
        r = across*IN/(2*cos(pi/8))
        return [(r*cos(pi/8+i*pi/4),r*sin(pi/8+i*pi/4)) for i in range(8)]
    x=blank(o,z,octagon(30),'white',IN)
    panel(o,'stop_red','vermilion',x,z,octagon(28.5))
    legend(o,'STOP',x+INK,z,10*IN,'white',spacing=.6,width=2*12.335*IN)
    for s in (-1,1):
        o.rod('washer','zinc',(x,0,z+s*12*IN),(x+.003,0,z+s*12*IN),.014,n=20)
        o.rod('bolt','metal',(x+.003,0,z+s*12*IN),(x+.009,0,z+s*12*IN),.008,n=6)
    if reverse:
        # R5-1 shares the post, with its own square back and red disc.
        x=blank(o,z,rectangle(30*IN,30*IN),'white',IN,-1)
        disc(o,x,0,z,15*IN,'vermilion',-1)
        panel(o,'bar','white',x+INK,z,[(-.315,-.067),(.315,-.067),(.315,.067),(-.315,.067)],-1)
        for line,h in [('DO NOT',.175),('ENTER',-.175)]:
            legend(o,line,x+INK,z+h,.107,'white',side=-1)
