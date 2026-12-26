"""Wrought-iron console table of the town street, without its top plate. Dimensions in metres.

Read on photos of November from 5 to 10 m, unrolled onto its four sides; July shows it at the same place. Local +Y is the front:
square legs stand at the back, scrolls carry the front. Heights count from the walk."""
from components.shared.curves import smooth

LONG, REAR, FRONT, HIGH = .476, -.174, .157, .772      # outer edges of the frame and its top
SHELF = .078                    # top of the lower frame
END = .470                      # plane of the scrolls
UPPER = [(-.130,.383),(-.080,.400),(-.020,.424),(.040,.460),(.085,.505),(.117,.560),(.132,.620),(.142,.680),(.145,.720),(.137,.742),(.110,.750),
         (.082,.745),(.067,.725),(.070,.700),(.088,.685),(.112,.687),(.124,.703),(.118,.718)]
LOWER = [(-.130,.387),(-.080,.368),(-.020,.335),(.035,.300),(.075,.250),(.100,.200),(.112,.140),(.118,.080),(.118,.030),(.108,.009),(.085,.005),
         (.060,.012),(.050,.035),(.052,.052)]
WIDE = [(.058,.437),(.044,.447),(.050,.472),(.080,.483),(.108,.468),(.122,.435),(.123,.385),(.122,.335),(.110,.300),(.080,.284),(.048,.297),
        (.036,.322),(.046,.340),(.060,.338)]
SMALL = [(-.100,.415),(-.083,.418),(-.077,.437),(-.090,.462),(-.115,.474),(-.131,.455),(-.133,.385),(-.131,.315),(-.115,.296),(-.090,.308),
         (-.080,.333),(-.087,.350),(-.102,.350)]


def frame(o, top):
    """Four angle irons. The lower flange points inwards, to carry a plate."""
    t,h,w = .004,.030,.028
    middle = (REAR+FRONT)/2
    for s,y in ((-1,REAR),(1,FRONT)):
        o.box('rail','iron',(0,y-s*t/2,top-h/2),(2*LONG,t,h))
        o.box('rail','iron',(0,y-s*(t+(w-t)/2),top-h+t/2),(2*(LONG-t),w-t,t))
    for s in (-1,1):
        o.box('rail','iron',(s*(LONG-t/2),middle,top-h/2),(t,FRONT-REAR-2*t,h))
        o.box('rail','iron',(s*(LONG-t-(w-t)/2),middle,top-h+t/2),(w-t,FRONT-REAR-2*w,t))


def console_table(o):
    for s in (-1,1):
        o.box('leg','iron',(s*(LONG-.0231),REAR+.0231,(HIGH-.002)/2),(.038,.038,HIGH-.002))
        for line in (UPPER,LOWER,WIDE,SMALL):
            o.tube('scroll','iron',smooth([(s*(END-.006),y,z) for y,z in line],3),.0048,8)
    frame(o,HIGH)
    frame(o,SHELF)
    for x in (-.155,.170):
        o.box('shelf_bar','iron',(x,(REAR+FRONT)/2,SHELF-.0235),(.022,FRONT-REAR-.010,.005))
