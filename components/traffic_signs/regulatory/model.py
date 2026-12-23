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


def parking(o,z,style):
    # Measured in the close side views at N24 8365/4, 647/4 and 14255/2.
    from math import cos, sin, pi
    from components.traffic_signs.panel.model import disc, stroke
    o.obj['variant'] = style
    x = blank(o,z,rectangle(12*IN,18*IN,IN),'white',IN)
    red = 'vermilion'

    def frame(h,w,height,colour):
        panel(o,'border',colour,x,z+h,rectangle(w,height,.016),
              holes=[rectangle(w-.016,height-.016,.008)])

    def line(text,h,size,width,colour=red):
        label = o.text(text,(x+.0016,0,z+h),size,colour)
        label.scale.x = width/(len(text)*size*.62)

    if style=='overnight':
        frame(0,.282,.435,red)
        for i,(word,w) in enumerate([('NO',.077),('CAMPING',.213),('OR',.071),
                                      ('OVERNIGHT',.249),('PARKING',.214)]):
            line(word,.157-.079*i,.074,w)
        return

    frame(.082,.277,.266,'iron')
    legend(o,'P',x,z+.081,.137)
    def circle(r):
        return [(r*cos(i*pi/32),r*sin(i*pi/32)) for i in range(64)]
    panel(o,'ring',red,x,z+.082,circle(.111),holes=[circle(.091)])
    stroke(o,x+INK,z+.082,[(-.073,.073),(.073,-.073)],.021,mat=red)
    if style=='temporary':
        line('TEMPORARY',-.076,.047,.234)
        line('7AM – 5PM',-.115,.045,.196)
        panel(o,'band',red,x,z-.151,rectangle(.304,.034,.002))
        line('TOW AWAY ZONE',-.151,.033,.269,'white')
    elif style=='tow':
        frame(-.111,.277,.1,red)
        # Outline of the towed car and recovery truck on the lower panel.
        panel(o,'truck',red,x,z-.111,[(.008,-.01),(.035,-.01),(.035,.019),
              (.069,.019),(.087,.002),(.116,-.002),(.116,-.023),(.008,-.023)])
        stroke(o,x+INK,z-.111,[(-.041,-.002),(.018,.032),(.081,-.004)],.009,mat=red)
        stroke(o,x,z-.111,[(-.121,-.004),(-.084,.012),(-.058,.007),(-.039,-.013)],.013,mat=red)
        for y in (-.091,.071):
            disc(o,x+INK,y,z-.134,.017,red)
            disc(o,x+2*INK,y,z-.134,.008,'white')
    else:
        raise ValueError(style)
    for sign in (-1,1):
        panel(o,'direction',red,x,z-.194,[(sign*u,v) for u,v in
              [(0,-.008),(.061,-.008),(.061,-.021),(.093,0),(.061,.021),(.061,.008),(0,.008)]])


def children(o,z):
    x=board(o,z,24*IN,32*IN)
    walker(o,x,z,scale=.80)
    for h,line in [(.302,'SLOW'),(-.302,'CHILDREN')]:
        legend(o,line,x,z+h,.083)


def weight(o,z):
    x=board(o,z,.649,.69)
    o.text('5 TON / LIMIT / ON NON-TRUCK / ROUTES',(x+.002,0,z),.085,'iron')
