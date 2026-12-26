"""Traffic signs / regulatory. Dimensions in metres."""
from mcity.blender.parts import Instance, Matrix, base, cos, direction, pi, sin, site
from components.shared.panel.model import IN, INK, blank, board, fillet, panel, rectangle, stroke, walker
from components.shared.panel.alphabet import curve, legend, spaced
from components.traffic_control.sign.post.support import grade, perforated
from components.traffic_control.sign.regulatory.paddle import yield_marker
from mathutils import Vector


def stop_marker(o, pointed=False, cross=None, turn=0, lean=(0,0), tape=None):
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
    perforated(o,z+top,int((top-.085)/IN),own=any(lean))     # sheared with the plate at the end, which no rotation can do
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
    if tape:        # blue tape on the bare back: right, up from the base and size, seen from behind
        u,h,w,t = tape
        panel(o,'tape','wrap',-IN,z+h,[(u+a*w/2,b*t/2) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))],-1)
    # The cross lies flat and everything above it leans.
    for verts,_ in o.parts.values():
        verts[:] = [(a+lean[0]*max(0,c-z-.05)/1.15,b+lean[1]*max(0,c-z-.05)/1.15,c) for a,b,c in verts]


def markers():
    tapes = {(x,y):q for x,y,*q in site['marker_tapes']}
    for x,y,bearing,kind,*extra in site['yield_posts']:
        o = Instance('pedestrian_marker',base((x,y)),direction(bearing))
        o.obj['variant'] = kind
        if kind=='yield':
            e,n = extra[0] if extra else (0,0)     # lean of the paddle to the east and north, metres per metre
            a = bearing*pi/180
            yield_marker(o,(e*sin(a)+n*cos(a),-e*cos(a)+n*sin(a)))
        else:
            # The lean is given east and north, the bearing of the cross on the map.
            finish,turn,(e,n) = extra or (None,bearing,(0,0))
            a = bearing*pi/180
            stop_marker(o,kind=='stop_pointed',finish,turn-bearing,(e*sin(a)+n*cos(a),-e*cos(a)+n*sin(a)),tapes.get((x,y)))
        o.finish()


def give_way(o,z,one_way=False,red='vermilion'):
    # R1-2, nominal 36-inch equilateral blank. Offsets normal to each edge.
    def triangle(d,r):
        a=18*IN-d*3**.5
        return fillet([(-a,a/3**.5),(0,-2*a/3**.5),(a,a/3**.5)],r)
    x=blank(o,z,triangle(0,2*IN),'white',IN)
    panel(o,'border',red,x,z,triangle(.75*IN,1.25*IN),
          holes=[triangle(5.75*IN,1.25*IN)])
    legend(o,'YIELD',x+INK,z+(18/3**.5-5.75-2-1.5)*IN,3*IN,'marker_base' if red=='vermilion_pale' else red)
    bolts(o,x+INK,z+.194,z-.311)
    if one_way:
        one_way_sign(o,z+.455)


# Letters in mm from the plate centre, at g4012/2 to g4015/2.
ONE_WAY = [('O',-346,-274),('N',-261,-192),('E',-175,-112),('W',-61,27),('A',32,113),('Y',104,179)]


def one_way_sign(o,z):
    # R6-1. The white line runs along the edge of the plate and the head of the arrow has rounded barbs, measured in the same views.
    x = blank(o,z,rectangle(36*IN,12*IN,1.5*IN),'white',IN)
    panel(o,'field','iron',x,z,rectangle(.8844,.2748,.024))
    x += INK
    barb = fillet([(.211,.067),(.195,.144),(.404,0)],.014)
    barb = barb[len(barb)//3:2*len(barb)//3]
    panel(o,'arrow','white',x,z,[(-.380,-.067),*((u,-v) for u,v in [(.211,.067),*barb]),(.404,0),*reversed([(.211,.067),*barb]),(-.380,.067)])
    spaced(o,x+INK,z,.099,ONE_WAY,'D')
    bolts(o,x,z+.112,z-.112)


# Measured on the rectified faces of all four plates in both drives: letters in mm from the plate centre, and the middle of the number.
SPEED = [('S',-243,-163),('P',-138,-56),('E',-35,41),('E',63,139),('D',162,244)]
LIMIT = [('L',-188,-112),('I',-93,-75),('M',-49,46),('I',72,90),('T',111,187)]
NUMBER = {'25':(-6*IN,[('2',-223,-21),('5',18,222)]), '35':(-7*IN,[('5',19,222)]), '45':(-6*IN,[('4',-242,-12),('5',46,247)])}
# What is left of the worn 3 of the plate at (-27.7,89.6), in mm from the plate centre. Same flakes in July (g1382/2) and November.
WORN_3 = [curve((-216,-84),(-193,-60,-164,-46,-130,-46),(-105,-46,-85,-51,-71,-60),(-75,-71),(-67,-68),(-51,-78,-41,-96,-41,-117),
                (-41,-137,-49,-154,-65,-165),(-43,-178,-29,-201,-29,-226),(-29,-239,-33,-251,-39,-261),
                (-46,-250),(-60,-225),(-77,-206),(-93,-193,-108,-187,-130,-186),(-130,-144),(-112,-143),(-93,-136),(-76,-131),(-71,-120),
                (-65,-109),(-76,-107),(-84,-112),(-94,-97,-110,-88.5,-130,-88.5),(-152,-88.5,-172,-98,-188,-113)),
          curve((-229,-256),(-196,-231),(-180,-251,-159,-265,-130,-265),(-116,-265,-103,-262,-90,-256),(-84,-265),(-80,-275),(-71,-279),
                (-63,-266),(-50,-280),(-63,-291),(-72,-286),(-80,-287),(-82,-296),(-96,-305,-112,-309,-130,-309),(-147,-309,-163,-304,-175,-297),
                (-179,-281),(-183,-268),(-200,-265),(-212,-274)),
          [(-200,-285),(-192,-274),(-185,-275),(-187,-285),(-195,-289)]]


def speed(o,z,number):
    x = board(o,z,24*IN,30*IN)
    spaced(o,x,z+9*IN,4*IN,SPEED)
    spaced(o,x,z+3*IN,4*IN,LIMIT)
    low,digits = NUMBER[number]
    spaced(o,x,z+low,10*IN,digits)
    if number=='35':
        for flake in WORN_3:
            panel(o,'legend','iron',x,z,mm(flake))
    for s in (-1,1):
        h = z+s*12*IN
        o.rod('washer','zinc',(x,0,h),(x+.002,0,h),.0125,n=20)
        o.rod('bolt','zinc',(x+.002,0,h),(x+.008,0,h),.0085,.006,n=16)


# R4-7 in four makes, in mm from the plate centre: island (axis, half widths from its flat top down to the round foot), tip of the arrow,
# half width and height of the base of its head, half width of its shaft and the axis of the shaft down to the foot.
# broad at N24 14071/3, slim at N24 4522/3, tall at N24 12592/2 to 12596/2, low at g4315/1 to 4321/3.
KEEP = {
    'broad': (-155,[(101,265),(100,220),(97.5,180),(92,140),(84,100),(74,60),(61,20),(46,-20),(29,-40),(0,-50)],(101,331),169,111,49,
              [(102,150),(102,100),(100,60),(92,20),(77,-20),(54,-60),(34,-100),(16,-140),(8,-180),(4.5,-220),(2,-308)]),
    'slim': (-143,[(104,266),(103.5,220),(102,180),(97.5,140),(91,100),(82.5,60),(69,20),(43,-20),(25,-33),(0,-39)],(126,320),159,98,41,
             [(133,137),(133,100),(129,60),(121,20),(106,-20),(83,-60),(55,-100),(30,-140),(13,-180),(4.5,-220),(.5,-305)]),
    'tall': (-146.5,[(102,257),(101.5,220),(98.5,180),(93.5,140),(86.5,100),(77.5,60),(66,20),(52.5,-20),(33,-53),(0,-66)],(118.5,313.5),170,46,50,
             [(114,84),(113,40),(107,0),(92,-40),(68.5,-80),(41.5,-120),(17,-160),(1,-200),(-7.5,-240),(-9.5,-318)]),
    'low': (-133.5,[(100,247),(99.5,220),(97,180),(92.5,140),(85.5,100),(78,60),(66.5,20),(53,-20),(34,-54),(0,-68)],(133,301.5),175,33,48,
            [(126,73),(124.5,40),(120,0),(107,-40),(85,-80),(57,-120),(30,-160),(10,-200),(1,-240),(-4,-322)])}


def smooth(points,steps=5):
    """Curve through all the points, straight on at both ends."""
    pts = [Vector(p) for p in points]
    pts = [2*pts[0]-pts[1],*pts,2*pts[-1]-pts[-2]]
    out = []
    for a,b,c,d in zip(pts,pts[1:],pts[2:],pts[3:]):
        for i in range(steps):
            t = i/steps
            out.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return [*out,pts[-2]]


def folded(o,z):
    """24 x 30 in plate whose lower left corner is folded forward and up. Fold line and tip measured at g3165/1, g3169/3 and g3983/1."""
    a,b = Vector((-.305,-.215)),Vector((-.095,-.381))       # ends of the fold on the left and the lower edge
    x0 = IN+.00254
    def cut(points):
        """Open chain of a counterclockwise outline that stays above the fold line, from the lower edge round to the left edge."""
        side = lambda p:(b-a).cross(p-a)
        pts = [Vector(p) for p in points]
        k = next(i for i in range(len(pts)) if side(pts[i-1])<0<=side(pts[i]))
        chain = [p for p in pts[k:]+pts[:k] if side(p)>=0]
        ends = [p+(q-p)*(side(p)/(side(p)-side(q))) for p,q in ((pts[k],pts[k-1]),(chain[-1],pts[(pts.index(chain[-1])+1)%len(pts)]))]
        return [ends[0],*chain,ends[1]]
    line = lambda d:cut(rectangle(24*IN-2*d,30*IN-2*d,max(.006,.0381-d)))
    x = blank(o,z,line(0),'white',IN)
    panel(o,'keyline','iron',x,z,[*line(.009525),*reversed(line(.0254))])
    tip = (x0+.046,-.150,z-.207)
    ring3 = [(x0,a.x,z+a.y),(x0,b.x,z+b.y),tip]
    n = (Vector(ring3[1])-Vector(ring3[0])).cross(Vector(ring3[2])-Vector(ring3[0])).normalized()
    if n.x<0:
        ring3,n = ring3[::-1],-n
    under = [Vector(p)-.0025*n for p in ring3]
    o.add('fold','aluminium',[*ring3,*under],[(0,1,2),(5,4,3),(0,3,4,1),(1,4,5,2),(2,5,3,0)])
    return x+INK


def keep(o,z,make='broad',fold=False):
    x = folded(o,z) if fold else board(o,z,24*IN,30*IN)
    axis,side,tip,half,base,w,shaft = KEEP[make]
    outline = smooth([*side,*((-u,v) for u,v in reversed(side[:-1]))])
    panel(o,'island','iron',x,z,mm([(axis+u,v) for u,v in outline]))
    # Edges of the shaft at right angles to its axis.
    line = smooth(shaft)
    edges = [],[]
    for a,b,c in zip([line[0],*line],line,[*line[1:],line[-1]]):
        d = (c-a).normalized()
        n = Vector((-d.y,d.x)) if b not in (line[0],line[-1]) else Vector((1,0))
        edges[0].append(b+w*n)
        edges[1].append(b-w*n)
    foot,top = shaft[-1][1],shaft[0][1]
    ring_ = []
    for s in (1,-1):
        inner = (shaft[0][0]+s*w,top)
        barb = fillet([inner,(tip[0]+s*half,base),tip],15)
        barb = barb[len(barb)//3:2*len(barb)//3]
        ring_.append([inner,*barb])
    right,left = ring_
    panel(o,'arrow','iron',x,z,mm([*reversed(edges[0]),*right[1:],tip,*reversed(left[1:]),*edges[1]]))
    bolts(o,x,z+.350,z-.350)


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
    if style=='taped':
        return taped(o,z)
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


def taped(o,z):
    """Parking plate with its text covered by three black tapes. Measured at g5877/2, g5879/2 and N24 1673/2."""
    x = blank(o,z,rectangle(12*IN,18*IN,1.5*IN),'white',IN)
    panel(o,'keyline','street_green',x,z,rectangle(.278,.432,.030),holes=[rectangle(.256,.410,.0185)])
    # Upper left, upper right, lower right, lower left corner in mm. The left ends lie on the border.
    for k,q in enumerate((((-148,125),(122,121),(121,76),(-148,79)),((-147,24),(127,22),(125,-29),(-147,-24)),((-150,-79),(122,-82),(121,-129),(-150,-125)))):
        panel(o,'tape','sign_ink',x+INK,z,mm(q))
    bolts(o,x,z+.194,z-.188)


def bike_lane(o,z):
    """R3-17, 30 x 24 in. Bicycle and lettering measured at N24 8314/2 and 8316/2, seen in July at g4294/1 and g4309/3."""
    from components.shared.panel.model import disc
    x = blank(o,z,rectangle(30*IN,24*IN,1.5*IN),'iron',IN)
    panel(o,'field','white',x,z-.176,rectangle(.715,.210,.012))
    legend(o,'BIKE',x+INK,z-.178,5*IN,width=.262,y=-.192)
    legend(o,'LANE',x+INK,z-.178,5*IN,width=.316,y=.166)
    for u in (-.152,.123):
        panel(o,'wheel','white',x,z+.075,[(u+a,b) for a,b in ring(.087)],holes=[[(u+a,b) for a,b in ring(.069)]])
    # Millimetres from the plate centre: fork with the handlebar, top tube, down tube, seat tube, seat stay, chain stay, crank with pedals.
    for k,(points,w) in enumerate((([(-152,75),(-129,99),(-111,127),(-98,173),(-88,217)],12),([(-96,229),(-85,238),(-54,238)],11),([(-94,179),(36,178)],14),
            ([(-100,158),(-5,58)],13),([(39,192),(0,63)],13),([(39,176),(121,76)],13),([(-2,54),(121,75)],13),([(-11,91),(3,12)],7),([(-21,91),(-1,91)],8),([(-7,12),(13,12)],8))):
        stroke(o,x+INK*(1+.1*k),z,mm(points),.001*w,label='frame',mat='white')
    panel(o,'saddle','white',x+INK*2,z,mm([(-2,207),(75,216),(62,203),(41,192),(23,195)]))
    for u,v,r in ((-152,75,9),(-4,57,11),(121,75,8)):
        disc(o,x+INK,.001*u,z+.001*v,.001*r,'white')
    bolts(o,x,z+.279,z-.279)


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
            ('MON',-.047,.043,*((-.056,.092) if two else (-.066,.102))),('FRI',-.047,.043,*((.0725,.063) if two else (.075,.071)))):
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


WEIGHT = [(.135,.1016,[('5',-187,-122),('T',-30,27),('O',42,104),('N',122,189)]),
          (.019,.1016,[('L',-139,-83),('I',-68,-54),('M',-37,39),('I',55,69),('T',83,139)]),
          (-.077,.0635,[('O',-241,-208),('N',-194,-161),('N',-119,-84),('O',-74,-41),('N',-31,4),('T',45,73),('R',81,112),('U',122,155),('C',166,197),('K',206,238)]),
          (-.153,.0635,[('R',-121,-86),('O',-74,-42),('U',-30,3),('T',13,41),('E',46,73),('S',81,119)])]


def weight(o,z):
    # Letters in mm from the plate centre, at g2050/2 to 2052/2 and g4934/2 to 4937/2.
    x=board(o,z,24*IN,18*IN,border=.0127)
    for h,cap,line in WEIGHT:
        spaced(o,x,z+h,cap,line,'C')
    panel(o,'legend','iron',x,z,[(.013,-.081),(.039,-.081),(.039,-.073),(.013,-.073)])
    for s in (-1,1):
        o.rod('bolt','zinc',(x,0,z+s*.193),(x+.007,0,z+s*.193),.0085,.006,n=16)
