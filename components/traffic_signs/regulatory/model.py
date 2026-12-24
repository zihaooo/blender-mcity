"""Traffic signs / regulatory. Dimensions in metres."""
from mcity.blender.parts import Instance, Matrix, base, cos, direction, pi, sin, site
from components.traffic_signs.panel.model import IN, INK, blank, board, fillet, panel, rectangle, stroke, walker
from components.traffic_signs.panel.alphabet import legend
from components.traffic_signs.post.support import grade, perforated
from mathutils import Vector


def yield_marker(o):
    # Two-sided plastic paddle. The long side of its rubber base runs along the road.
    o.box('base','marker_base',(0,0,.023),(.84,.33,.046))
    o.box('boot','rubber',(0,0,.075),(.30,.20,.06))
    o.post('spring','rubber',0,0,.098,.29,.065,n=20)
    for side in (-1,1):
        panel(o,'paddle','white',0,.692,rectangle(.225,.824,.05),side,.021)
        panel(o,'border','lime',.021,.71,rectangle(.215,.715,.012),side)
        panel(o,'face','white',.021+INK,.716,rectangle(.172,.405,.012),side)
        x = .021+2*INK
        panel(o,'keyline','iron',x,.716,rectangle(.166,.399,.01),side,holes=[rectangle(.156,.389,.008)])
        panel(o,'yield','vermilion',x,.836,[(-.068,.052),(.068,.052),(0,-.066)],side,
              holes=[[(-.042,.037),(.042,.037),(0,-.036)]])
        walker(o,x,.612,side,.29)
        o.text('TO',(side*(x+INK),0,.741),.036,'iron',side=side)
        o.text('WITHIN / CROSSWALK',(side*(x+INK),0,.435),.03,'iron',side=side)


def stop_marker(o, pointed=False, cross=None, turn=0, lean=(0,0)):
    # R1-6a, 12 x 36 in, on a perforated post that stands on a steel cross.
    # The older plate is taller, tapers to a point and carries the STATE LAW line.
    # cross is its finish, turn its bearing relative to the plate, lean the offset of the plate top.
    path = 'traffic_control/sign/post'
    cross = cross or ('zinc' if pointed else 'red_dark')
    z = grade(o)
    span = .88 if cross=='zinc' else .7
    w = 1.25*IN
    for i in range(2):
        rot = Matrix.Rotation(-turn*pi/180+i*pi/2,3,'Z')
        # The second bar is cut in two, so that it butts against the first.
        gap = w/2 if i else 0
        for side in ((-1,1) if i else (0,)):
            size = span/2-gap if i else span
            mid = side*(gap+size/2)
            if cross=='zinc':
                o.box('foot',cross,rot @ Vector((mid,0,z+w/2)),(size,w,w),rot,path)
                for s in ((side,) if i else (-1,1)):   # open end of the square tube
                    o.box('mouth','iron',rot @ Vector((s*(span/2+.0004),0,z+w/2)),(.0008,w-.006,w-.006),rot,path)
            else:                                      # angle iron, one flange flat on the road
                o.box('foot',cross,rot @ Vector((mid,0,z+.0025)),(size,w,.005),rot,path)
                o.box('foot',cross,rot @ Vector((mid,.0025-w/2,z+(w+.005)/2)),(size,.005,w-.005),rot,path)
    # The post slips over a stub that is welded to the cross.
    low = w if cross=='zinc' else .005
    o.box('stub',cross,(0,0,z+(low+.184)/2),(.043,.043,.184-low),path=path)
    top = 1.095 if pointed else 1.175
    perforated(o,z+top,int((top-.085)/IN))
    # Layout read from the faces resampled at g3426/3 and g2129/3, and g4129/2 and g2131/5.
    outline = rectangle(12*IN,36*IN,1.5*IN)
    if pointed:
        w = 6*IN
        outline = fillet([(-w,-.44),(-.035,-.608),(.035,-.608),(w,-.44),(w,.482),(-w,.482)],.02)
    x = blank(o,z+.743,outline,'lime',IN)
    middle,wide,high = (z+.762,.255,.613) if pointed else (z+.75,.241,.61)
    panel(o,'face','white',x,middle,rectangle(wide,high,.018))
    x += INK
    if pointed:
        panel(o,'keyline','iron',x,middle,rectangle(wide,high,.018),holes=[rectangle(wide-.016,high-.016,.011)])
    level,r = (.935,.083) if pointed else (.905,.0895)
    r /= cos(pi/8)
    panel(o,'octagon','vermilion',x,z+level,[(r*cos(pi/8+k*pi/4),r*sin(pi/8+k*pi/4)) for k in range(8)])
    legend(o,'STOP',x+INK,z+level,.058 if pointed else .064,'white',width=.155)
    lines = [('FOR',.77,.046,.124),('WITHIN',.398,.045,.16),('CROSSWALK',.343,.036,.245),
             ('STATE',1.178,.05,.19),('LAW',1.118,.046,.127)] if pointed else [
             ('FOR',.755,.036,.093),('WITHIN',.405,.035,.135),('CROSSWALK',.348,.035,.24)]
    for line,h,size,width in lines:
        legend(o,line,x,z+h,size,width=width)
    walker(o,x,z+(.615 if pointed else .6),scale=.385 if pointed else .355)
    for h in ((1.075,.47) if pointed else (1.17,.33)):
        o.rod('bolt','zinc',(x,0,z+h),(x+.006,0,z+h),.0085,.006,n=16)
    if pointed:
        panel(o,'slot','iron',x-INK,z+.195,rectangle(.012,.055,.005))
    # The cross lies flat and everything above it leans.
    for verts,_ in o.parts.values():
        verts[:] = [(a+lean[0]*max(0,c-z-.05)/1.15,b+lean[1]*max(0,c-z-.05)/1.15,c) for a,b,c in verts]


def markers():
    for x,y,bearing,kind,*extra in site['yield_posts']:
        o = Instance('pedestrian_marker',base((x,y)),direction(bearing))
        o.obj['variant'] = kind
        if kind=='yield':
            yield_marker(o)
        else:
            # The lean is given east and north, the bearing of the cross on the map.
            finish,turn,(e,n) = extra or (None,bearing,(0,0))
            a = bearing*pi/180
            stop_marker(o,kind=='stop_pointed',finish,turn-bearing,(e*sin(a)+n*cos(a),-e*cos(a)+n*sin(a)))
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


def no_parking(o,z):
    # R8-3, 12 in square. Measured at g4113/2, g4115/2, N24 4731/2 and 4747/4.
    x = board(o,z,12*IN,12*IN,offset=IN,inset=.012,border=.0075,r=1.4*IN)
    legend(o,'P',x,z,.150,series='E',y=.016)
    def circle(r):
        return [(r*cos(i*pi/36),r*sin(i*pi/36)) for i in range(72)]
    panel(o,'ring','vermilion',x,z,circle(.1225),holes=[circle(.1015)])
    d = .102*.70711
    stroke(o,x+INK,z,[(-d,d),(d,-d)],.02,mat='vermilion')
    for s in (-1,1):
        o.rod('bolt','zinc',(x,0,z+s*.112),(x+.006,0,z+s*.112),.0085,.006,n=16)


def buses_only(o,z):
    # On the back of the speed sign at (53.4,95.2). Measured at g4656/5, g4659/5, g4662/5 and N24 558/4, 561/4, 564/4.
    x = board(o,z,12*IN,18*IN,side=-1,offset=IN,inset=.008,border=.0055,r=1.5*IN,ink='vermilion')
    for word,h,width in (('SCHOOL',.115,.225),('BUSES',0,.195),('ONLY',-.123,.150)):
        legend(o,word,x,z+h,3*IN,mat='vermilion',series='B',side=-1,width=width)
    for h in (.183,-.190):
        o.rod('bolt','zinc',(-x,0,z+h),(-x-.006,0,z+h),.0085,.006,n=16)


def runner(o,x,z):
    """Running child, in millimetres from the plate centre. A thin gap parts the head and shoulders."""
    head,r = (-49.3,76.7),33.9
    body = [(-56.5,26),(-70.4,-10),(-112.7,-.5),(-113.4,-14),(-64.6,-35.7),(-39.4,1.7),(-8,-27),
            (-55.8,-82.6),(-66,-156),(-47.2,-163.4),(-29.7,-94.7),(17.9,-56),(42,-112),(121.9,-92.4),
            (113.6,-73.7),(58,-79.5),(43.9,-21),(13.3,25),(45.7,26.6),(89.9,4.4),(92.7,17.2),(53,44.9)]
    neck = [(head[0]+(r+1.8)*cos(a*pi/180),head[1]+(r+1.8)*sin(a*pi/180)) for a in range(-38,-77,-4)]
    panel(o,'figure','iron',x,z,[(.001*u,.001*v) for u,v in body+neck])
    panel(o,'figure','iron',x,z,[(.001*(head[0]+r*cos(i*pi/32)),.001*(head[1]+r*sin(i*pi/32)))
                                for i in range(64)])


def children(o,z):
    # Measured in the close side views at g1115/2, g1117/2, g4349/2 and N24 12704/2, 12707/4.
    # The real sheet is also creased along the post, with both sides bent back about 3 degrees.
    x = board(o,z,18*IN,24*IN,offset=.875*IN,inset=.5*IN,border=.375*IN)
    runner(o,x,z)
    legend(o,'SLOW',x,z+.192,4*IN,series='D',spacing=.8)
    legend(o,'CHILDREN',x,z-.2165,2*IN,series='D')
    for s in (-1,1):
        h = z+s*10.5*IN
        o.rod('bolt','zinc',(x,0,h),(x+.007,0,h),.0105,.006,n=16)


def weight(o,z):
    x=board(o,z,24*IN,18*IN)
    for h,line,size in [(.13,'5 TON',.137),(.02,'LIMIT',.137),(-.076,'ON NON-TRUCK',.075),(-.15,'ROUTES',.082)]:
        o.text(line,(x+.002,0,z+h),size,'iron')
