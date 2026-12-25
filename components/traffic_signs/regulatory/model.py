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


def mm(points):
    return [(.001*u,.001*v) for u,v in points]


def ring(r,n=72):
    return [(r*cos(i*2*pi/n),r*sin(i*2*pi/n)) for i in range(n)]


def bolts(o,x,*heights):
    for h in heights:
        o.rod('bolt','zinc',(x,0,h),(x+.006,0,h),.0085,.006,n=16)


def parking(o,z,style):
    """12 x 18 in parking plates:
    temporary, overnight   measured in the close side views at N24 8365/4, 647/4 and 14255/2
    tow_right, tow_left    no parking, tow-away zone; arrow in one piece, or worn down to flakes (_worn)"""
    o.obj['variant'] = style
    if style=='no_stopping':
        return no_stopping(o,z)
    if style in ('two_hours','four_hours'):
        return hours(o,z,style)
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
    if style.startswith('tow_'):
        return tow(o,x,z,*style.split('_')[1:])
    if style!='temporary':
        raise ValueError(style)
    frame(.082,.277,.266,'iron')
    legend(o,'P',x,z+.081,.137)
    panel(o,'ring',red,x,z+.082,ring(.111),holes=[ring(.091)])
    stroke(o,x+INK,z+.082,[(-.073,.073),(.073,-.073)],.021,mat=red)
    line('TEMPORARY',-.076,.047,.234)
    line('7AM – 5PM',-.115,.045,.196)
    panel(o,'band',red,x,z-.151,rectangle(.304,.034,.002))
    line('TOW AWAY ZONE',-.151,.033,.269,'white')
    for sign in (-1,1):
        panel(o,'direction',red,x,z-.194,[(sign*u,v) for u,v in
              [(0,-.008),(.061,-.008),(.061,-.021),(.093,0),(.061,.021),(.061,.008),(0,.008)]])


def tow(o,x,z,hand,worn=None):
    """Drawing of the tow-away plates. Measured on the plate at (62.2,108.3) at g5950/2 and N24 13155/4;
    the arrow without gaps on the plate at (172.6,163.0) at g1942/2."""
    red = 'vermilion'
    for h,w,height,colour in ((.0885,.277,.257,'iron'),(-.1035,.279,.101,red)):
        panel(o,'border',colour,x,z+h,rectangle(w,height,.018),holes=[rectangle(w-.013,height-.013,.0115)])
    legend(o,'P',x,z+.083,.122,series='E',y=.0035)
    panel(o,'ring',red,x,z+.0877,ring(.1125),holes=[ring(.093)])
    d = .094*.70711
    stroke(o,x+INK,z+.0877,[(-d,d),(d,-d)],.021,mat=red)
    # Raised car and tow truck, in millimetres from the plate centre.
    panel(o,'truck',red,x,z,mm([(-133.5,-101.7),(-101.5,-97.8),(-79.5,-93),(-48.5,-89.1),(-41.5,-105.6),(-26.5,-105.6),
          (-26.5,-109.5),(-41.5,-111.4),(-57,-115.7),(-61.2,-107),(-68.9,-101),(-78.5,-98.8),(-88.1,-101),(-95.8,-107),
          (-100,-115.7),(-101.5,-121.1),(-133.5,-124)]))
    panel(o,'truck',red,x,z,mm([(29.5,-94),(134.5,-94),(134.5,-126.9),(109.4,-126.8),(107.2,-115.4),(99,-106.8),
          (87.5,-103.7),(76,-106.8),(67.8,-115.4),(65.6,-126.8),(29.5,-126.9)]))
    for k,(points,w) in enumerate([([(-133.5,-82.4),(-105.5,-79.9),(-79.5,-94)],5),([(-27.5,-107.5),(14.5,-73.6)],4),
          ([(11.5,-72.7),(38.5,-72.7)],5),([(36.5,-71.7),(101.5,-94)],5.5),([(34.5,-74.6),(58.5,-94.9)],5),
          ([(51.5,-82.4),(84.5,-95.9)],4.5)]):
        stroke(o,x+INK*(1+.2*k),z,mm(points),.001*w,label='truck',mat=red)
    for u,v in mm([(-77.5,-121.1),(88.5,-125.9)]):
        panel(o,'wheel',red,x+INK,z,[(u+a,v+b) for a,b in ring(.0155,48)],holes=[[(u+a,v+b) for a,b in ring(.0075,48)]])
    side = {'right':1,'left':-1}[hand]
    if not worn:
        flakes = [[(-76,-198),(48,-198),(48,-209),(88,-190),(48,-171),(48,-182),(-76,-182)]]
    elif hand=='right':
        flakes = [[(-64.5,-198.6),(-64.5,-183.1),(-43.5,-180.2),(-33.5,-181.1),(-23.5,-198.6)],
                  [(-15.5,-194.7),(-15.5,-198.6),(21.5,-198.6),(16.5,-187),(1.5,-184.1)],
                  [(47.5,-182.1),(62.5,-184.1),(66,-173.5),(92.5,-188.9),(60.5,-209.2),(56.5,-196.6)]]
    else:       # g3285/2
        flakes = [[(66,-188),(38,-170),(36,-182),(8,-181),(-14,-195),(-22,-196),(12,-197),(38,-197),(40,-207)],
                  [(-49,-196),(-66,-189),(-71,-182),(-79,-195)]]
    for flake in flakes:
        panel(o,'direction',red,x,z,[(side*u,v) for u,v in mm(flake)])
    bolts(o,x,z+.1905,z-.1905)


def no_stopping(o,z):
    """No stopping, standing or parking, with an arrow to the left. Measured at g5930/2 and N24 13186/4."""
    red = 'vermilion'
    x = board(o,z,12*IN,18*IN,offset=IN,inset=.010,border=.0085,r=1.5*IN,ink=red)
    for word,h,width in (('NO',.138,.065),('STOPPING',.050,.239),('STANDING',-.040,.239),('PARKING',-.128,.207)):
        legend(o,word,x,z+h,2*IN,red,width=width)
    tail = [(.0665+.0095*cos(a),.0095*sin(a)) for a in (pi*(i/8-.5) for i in range(9))]
    panel(o,'direction',red,x,z-.184,[(-.076,0),(-.043,-.022),(-.043,-.0095),*tail,(-.043,.0095),(-.043,.022)])
    bolts(o,x,z+.1905,z-.1905)


def hours(o,z,style):
    """Parking for two or four hours, green on white. Measured at g4991/2 and g4993/2, and at g4984/2 and g4983/2."""
    green = 'street_green'
    two = style=='two_hours'
    x = blank(o,z,rectangle(12*IN,18*IN,1.5*IN),'white',IN)
    panel(o,'keyline',green,x,z,rectangle(.276,.430,.030),holes=[rectangle(.253,.407,.0185)])
    # The number stands white on a green field in the corner above the dividing line.
    def rounded(y0,y1,z0,z1,r):
        return [(y0+r-r*cos(a),z1-r+r*sin(a)) for a in (i*pi/16 for i in range(9))]+[(y1,z1),(y1,z0),(y0,z0)]
    panel(o,'field',green,x,z,rounded(-.1275,-.052,.053,.2045,.0195))
    panel(o,'divider',green,x,z,[(-.053,.053),(.1275,.053),(.1275,.0605),(-.053,.0605)])
    legend(o,'2' if two else '4',x+INK,z+.139,.102,'white',y=-.0925,width=.057 if two else .062)
    for word,h,height,centre,width in (('HR',.169,.052,.043,.070),('PARKING',.100,.050,.0385,.171),
            ('8AM',.0155,.045,-.063,.092),('6PM',.0155,.045,.065,.094),
            ('MON',-.047,.043,-.056,.092),('FRI',-.047,.043,.0725,.063)):
        legend(o,word,x,z+h,height,green,y=centre,width=width)
    for h,y0,y1 in ((.0165,-.014,.013),(-.048,.001,.025)):
        panel(o,'dash',green,x,z+h,[(y0,-.0025),(y1,-.0025),(y1,.0025),(y0,.0025)])
    if two:
        half = [(.063,-.007),(.063,-.022),(.096,0),(.063,.022),(.063,.007)]
        panel(o,'direction',green,x,z-.141,half+[(-u,-v) for u,v in half])
    else:
        panel(o,'direction',green,x,z-.128,[(-.081,0),(-.048,-.021),(-.048,-.0095),(.071,-.0095),(.071,.0095),(-.048,.0095),(-.048,.021)])
    bolts(o,x,z+.194,z-.181)


def no_parking(o,z):
    # R8-3, 12 in square. Measured at g4113/2, g4115/2, N24 4731/2 and 4747/4.
    x = board(o,z,12*IN,12*IN,offset=IN,inset=.012,border=.0075,r=1.4*IN)
    legend(o,'P',x,z,.150,series='E',y=.016)
    panel(o,'ring','vermilion',x,z,ring(.1225),holes=[ring(.1015)])
    d = .102*.70711
    stroke(o,x+INK,z,[(-d,d),(d,-d)],.02,mat='vermilion')
    bolts(o,x,z+.112,z-.112)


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
