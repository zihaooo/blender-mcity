"""Photo-measured freeway guide signs. Front +X, driver’s right +Y."""
from math import pi
from parts import Instance
from components.traffic_signs.panel.model import rectangle, panel, arrow


def sign(o,w,h):
    panel(o,'substrate','aluminium',-.044,0,rectangle(w,h,.146),depth=.047)
    panel(o,'border','white',.003,0,rectangle(w-.018,h-.018,.136))
    panel(o,'face','shield',.004,0,rectangle(w-.116,h-.116,.094))
    for i in range(int(h/.3)):
        o.box('rib','metal',(-.063,0,-h/2+.18+.3*i),(.04,w-.1,.032))
    for u in (-w*.31,w*.31):
        o.box('mount','zinc',(-.124,u,0),(.104,.083,h-.06))
        for v in (-h*.395,h*.395):
            o.rod('stud','iron',(-.12,u,v),(-.20,u,v),.025,n=6)


def interstate(o,y,z,num):
    shape=[(-.33,.334),(-.137,.309),(0,.352),(.137,.309),(.33,.334),
           (.391,.179),(.38,-.043),(.281,-.235),(0,-.398),
           (-.281,-.235),(-.38,-.043),(-.391,.179)]
    for inset,mat,x in [(1,'white',.006),(.92,'navy',.0065)]:
        panel(o,'route',mat,x,z,[(y+u*inset,v*inset) for u,v in shape])
    panel(o,'badge','vermilion',.007,z,[(y-.31,.306),(y+.31,.306),(y+.346,.126),(y-.346,.126)])
    o.text('INTERSTATE',(.01,y,z+.215),.098)
    o.text(num,(.01,y,z-.057),.424)


def state(o,y,z,num):
    panel(o,'route','white',.006,z,[(y-.386,0),(y,.372),(y+.386,0),(y,-.372)])
    o.text(num,(.009,y,z),.327,'iron')


def turn(o,y,z,up):
    # One bent shaft, with the arrowhead cut to the road direction.
    if up:
        shape=[(-.28,-.35),(-.28,0),(-.11,.17),(-.233,.293),(.284,.343),(.22,-.158),
               (.103,-.046),(-.111,-.242),(-.111,-.35)]
    else:
        shape=[(-.34,-.29),(-.34,.122),(-.001,.122),(-.001,.259),(.337,.041),
               (-.001,-.182),(-.001,-.046),(-.17,-.046),(-.17,-.29)]
    panel(o,'turn','white',.006,z,[(y+u,v) for u,v in shape])


def guide_boards(y,top):
    # g409/cam5 reads westbound I-96 on the driver's left, looking south.
    if y<100:
        boards=[(118.83,3.05,2.74,'Lansing'),(114.65,3.65,2.59,'7 Mile')]
        facing=1
    else:
        boards=[(116.16,4.76,1.96,'Gd River Ave'),(123.0,3.91,1.96,'Flint')]
        facing=-1
    for x,w,h,place in boards:
        o=Instance('guide_board','traffic_sign/overhead',
                   (x,y+1.28*facing,top-(1.08 if facing==1 else 1.13)),facing*pi/2)
        o.obj['variant']=place
        sign(o,w,h)
        if place=='Lansing':
            interstate(o,-.83,.78,'96')
            o.text('WEST',(.009,.493,.9),.44)
            o.box('rule','white',(.008,.493,.59),(.002,1.27,.032))
            o.text(place,(.009,0,-.035),.612)
            arrow(o,.007,-.756,(0,.265),(0,-.298),.157,mat='white')
        elif place=='7 Mile':
            o.text('EXIT 12',(.009,.58,.88),.483)
            o.box('rule','white',(.008,0,.54),(.002,w-.08,.04))
            o.text('7 Mile',(.009,-.31,-.014),.594)
            o.text('Rd',(.009,-.31,-.733),.594)
            arrow(o,.006,-.193,(.93,-.327),(1.393,.308),.168,mat='white')
        elif place=='Gd River Ave':
            state(o,-.403,.289,'5')
            o.text(place,(.009,-.33,-.505),.553)
            turn(o,1.79,.004,True)
        else:
            interstate(o,-1.245,.32,'75')
            o.text('NORTH',(.009,.09,.51),.404)
            o.text('Flint',(.009,-.466,-.454),.61)
            turn(o,1.3,0,False)
        o.finish()


def exit_board(x,y,z):
    o=Instance('exit_board','traffic_sign/overhead',(x+5.79,y+.233,z-.914),pi/2)
    sign(o,4.03,2.57)
    state(o,-1.19,.65,'102')
    o.text('EAST',(.009,.182,.813),.47)
    o.box('rule','white',(.008,.182,.53),(.002,1.20,.04))
    o.text('8 Mile Rd',(.009,-.378,-.158),.57)
    turn(o,1.372,.154,False)
    o.box('advisory','gold',(.008,0,-.936),(.006,3.91,.57))
    o.text('RAMP 15 MPH',(.015,0,-.932),.375,'iron')
    o.finish()
