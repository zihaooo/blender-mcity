"""Traffic signs / regulatory. Dimensions in metres."""
from parts import Instance, base, direction, site
from components.traffic_signs.panel.model import IN, INK, blank, board, fillet, panel, rectangle, walker
from components.traffic_signs.panel.alphabet import legend


def markers():
    for x,y,bearing in site['yield_posts']:
        o = Instance('pedestrian_marker','traffic_sign/regulatory',base((x,y)),direction(bearing))
        o.box('base','logo',(0,0,.023),(.386,.93,.046))
        o.box('boot','rubber',(0,0,.069),(.202,.306,.06))
        o.post('spring','iron',0,0,.098,.302,.045)
        for side in (-1,1):
            panel(o,'border','lime',0,.728,rectangle(.286,.906,.07),side,.023)
            panel(o,'face','white',.023,.728,rectangle(.241,.545,.036),side)
            panel(o,'yield','vermilion',.024,.881,[(-.09,.075),(.09,.075),(0,-.084)],side,
                  holes=[[(-.056,.055),(.056,.055),(0,-.045)]])
            walker(o,.025,.614,side,.437)
            o.text('STATE LAW',(side*.027,0,1.068),.044,'iron',side=side)
            o.text('TO',(side*.027,0,.768),.052,'iron',side=side)
        o.finish()


def give_way(o,z,one_way=False):
    # R1-2, nominal 36-inch equilateral blank. Offsets normal to each edge.
    def triangle(d,r):
        a=18*IN-d*3**.5
        return fillet([(-a,a/3**.5),(0,-2*a/3**.5),(a,a/3**.5)],r)
    x=blank(o,z,triangle(0,2*IN),'white',IN)
    panel(o,'border','vermilion',x,z,triangle(.75*IN,1.25*IN),
          holes=[triangle(5.75*IN,1.25*IN)])
    legend(o,'YIELD',x+INK,z+(18/3**.5-5.75-2-1.5)*IN,3*IN,'vermilion')
    if one_way:
        one_way_sign(o,z+.455,1)


def one_way_sign(o,z,hand):
    x = board(o,z,36*IN,12*IN,'iron',border=.0095)
    panel(o,'arrow','white',x,z,[(hand*u,v) for u,v in
          [(-.405,.078),(.196,.078),(.196,.121),(.41,0),(.196,-.121),(.196,-.078),(-.405,-.078)]])
    legend(o,'ONE WAY',x+INK,z,.099,y=-.093*hand,width=.545)


def speed(o,z,number):
    x=board(o,z,24*IN,30*IN)
    legend(o,'SPEED',x,z+9*IN,4*IN,series='E',width=18.806*IN)
    legend(o,'LIMIT',x,z+3*IN,4*IN,series='E',width=14.642*IN)
    legend(o,number,x,z-6*IN,10*IN,series='E',spacing=.75)


def keep(o,z):
    x = board(o,z,24*IN,30*IN)
    panel(o,'island','iron',x,z,[(-.246,.307),(-.079,.307),(-.087,.076),
                                  (-.116,.021),(-.165,-.012),(-.216,.021),(-.24,.076)])
    panel(o,'arrow','iron',x,z,[(-.092,-.309),(-.079,-.18),(.052,.044),(.062,.145),
                                 (-.039,.145),(.107,.325),(.253,.145),(.151,.145),
                                 (.14,.018),(.02,-.189),(.011,-.309)])


def parking(o,z):
    from math import cos, sin, pi
    x=board(o,z,18*IN,24*IN)
    legend(o,'P',x,z+.035,.24)
    def circle(r):
        return [(r*cos(i*pi/32),r*sin(i*pi/32)) for i in range(64)]
    panel(o,'ring','vermilion',x+INK,z+.035,circle(.195),holes=[circle(.163)])
    panel(o,'slash','vermilion',x+2*INK,z+.035,[(-.142,.121),(-.121,.142),(.142,-.121),(.121,-.142)])


def children(o,z):
    x=board(o,z,24*IN,32*IN)
    walker(o,x,z,scale=.80)
    for h,line in [(.302,'SLOW'),(-.302,'CHILDREN')]:
        legend(o,line,x,z+h,.083)


def weight(o,z):
    x=board(o,z,.649,.69)
    o.text('5 TON / LIMIT / ON NON-TRUCK / ROUTES',(x+.002,0,z),.085,'iron')
