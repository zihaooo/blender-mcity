"""Misc / snow maker: a fan gun on a two-wheeled trailer with three jacks, measured in July g3616/2, g3641/2, g3650/2, g4169/1, g5030/2,
g5037/2 and g5057/5. Dimensions in metres. x = along the drawbar, y = to its left, z above the walk under the turret."""
from components.street_lamps.pole.foundation import grade
from mcity.blender.parts import Instance, Matrix, Vector, base, cos, direction, np, pi, sin, site

# Radius of the shell behind the mouth: distance along the axis, radius.
SHELL = [(0,.361),(0,.412),(.012,.428),(.05,.444),(.14,.462),(.30,.488),(.45,.497),(.70,.484),(.95,.467),(1.20,.442),(1.36,.418)]
# Seams of the painted panels, the same on both sides: angle from the top in degrees, distance from the mouth.
SILVER = [(0,.14),(15,.14),(40,.150),(55,.165),(64,.200),(72,.232),(104,.232),(113,.185),(120,.150),(150,.150),(165,.165),(180,.165)]
YELLOW = [(0,.58),(10,.585),(18,.615),(36,.725),(52,.80),(56,.99),(60,1.17),(65,1.355),(92,1.355),(100,1.26),(110,1.13),(113.5,.86),(116,.77),
          (125,.705),(135,.645),(147,.58),(155,.47),(162,.37),(166,.17),(180,.165)]
VENT = [(147,.58),(124,.67),(115,.745),(113.8,.85)],[(147,.58),(140,.68),(136,.745),(113.8,.85)]
WHEEL, RIM = .280,.160


def radius(s):
    return float(np.interp(s,[a for a,_ in SHELL[1:]],[r for _,r in SHELL[1:]]))


def grid(o, label, mat, rows, closed=False):
    """Skin over rows of points; with closed=True the last point of a row joins the first."""
    n = len(rows[0])
    m = n if closed else n-1
    o.add(label,mat,[Vector(p) for row in rows for p in row],
          [(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for k in range(len(rows)-1) for i in range(m)])


def slab(o, label, mat, outline, low, high, along=(0,1,0)):
    """Plate with this outline (x, z), from low to high along y."""
    n = len(outline)
    way = Vector(along)
    pts = [Vector((x,0,z))+way*q for q in (low,high) for x,z in outline]
    area = sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(outline,outline[1:]+outline[:1]))
    faces = [tuple(range(n)),tuple(range(2*n-1,n-1,-1)),*((i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n))]
    o.add(label,mat,pts,faces if area>0 else [f[::-1] for f in faces])


def moved(o, keys, change):
    """Move the parts that are not among these keys."""
    for key,(verts,_) in o.parts.items():
        if key not in keys:
            verts[:] = [change(Vector(p)) for p in verts]


def jack(o, x, y, foot, low, high, crank, stake=False):
    """Square jack: outer tube with a toothed rack, inner leg, plate and crank."""
    o.box('jack','zinc',(x,y,(low+high)/2),(.082,.082,high-low))
    for i in range(9):
        o.box('jack_slot','iron',(x+.0415,y,low+.10+i*(high-low-.16)/8),(.003,.040,.014))
    o.box('jack_cap','zinc',(x,y,high+.008),(.092,.092,.016))
    o.box('leg','zinc',(x,y,(foot+low)/2+.01),(.064,.064,low-foot))
    o.rod('jack_pin','zinc',(x,y-.07,low+.05),(x,y+.07,low+.05),.013)
    o.post('foot','zinc',x,y,foot,foot+.014,.088,n=8)
    for t in range(4):
        q = pi/4+t*pi/2
        o.beam('foot_rib','zinc',(x+.03*cos(q),y+.03*sin(q),foot+.045),(x+.082*cos(q),y+.082*sin(q),foot+.018),.012,.03)
    if stake:
        o.post('stake','iron',x,y,foot-.055,foot,.004,.022,8)
    dx,dy = crank
    top = high+.03
    o.post('crank','zinc',x,y,high,top,.012)
    o.beam('crank','zinc',(x,y,top),(x+dx,y+dy,top+.01),.022,.012)
    o.post('crank_grip','iron',x+dx,y+dy,top+.01,top+.105,.013)


def wheel(o, y, side):
    o.smooth |= {'tyre','rim'}
    c = Vector((-.45,y,.28))
    turn = [2*pi*i/36 for i in range(36)]
    ring = lambda r,w: [c+Vector((r*cos(t),side*w,r*sin(t))) for t in turn][::-side]
    grid(o,'tyre','rubber',[ring(r,w) for r,w in ((.150,-.075),(.185,-.096),(.235,-.098),(WHEEL-.016,-.084),(WHEEL-.012,0),(WHEEL-.016,.084),(.235,.098),(.185,.096),(.150,.075))],True)
    for i in range(18):         # tractor tread: two rows of slanted bars
        for half in (-1,1):
            t = 2*pi*(i+.25*half)/18
            at = lambda q,w,r: c+Vector((r*cos(q),side*w,r*sin(q)))
            o.beam('tread','rubber',at(t,.006*half,WHEEL-.012),at(t+.16,.088*half,WHEEL-.018),.024,.026)
    grid(o,'rim','zinc',[ring(r,w) for r,w in ((RIM,-.07),(RIM,.078),(RIM-.008,.082),(RIM-.018,.074),(RIM-.030,.030),(.060,.022),(.050,.040),(.001,.040))],True)
    for i in range(5):
        q = 2*pi*i/5
        p = c+Vector((.085*cos(q),side*.022,.085*sin(q)))
        o.rod('wheel_nut','zinc',p,p+Vector((0,side*.018,0)),.011,n=6)
    o.rod('hub','zinc',c+Vector((0,side*.03,0)),c+Vector((0,side*.085,0)),.036,.030,16)


def chassis(o):
    mid = .08
    for side in (-1,1):
        wheel(o,mid+side*.87,side)
        o.beam('frame','zinc',(1.02,mid+side*.03,.445),(-.30,mid+side*.66,.415),.060,.070)
        o.beam('frame','zinc',(-.30,mid+side*.66,.415),(-.52,mid+side*.70,.400),.060,.070)
        # Upright plate with an arch, from the axle up to the bracket at the top of the frame; a bent tube behind it carries the jack.
        a = lambda y,z: Vector((-1.10+.33*(1.12-z)/.66,mid+side*y,z))
        plate = [(.035,1.10),(.085,1.10),(.400,.78),(.300,.735),(.262,.66),(.275,.58),(.330,.52),(.420,.485),(.66,.465),(.66,.385),(.17,.385)]
        n = len(plate)
        front,back = [a(*p)+Vector((.004,0,0)) for p in plate],[a(*p)-Vector((.004,0,0)) for p in plate]
        # Triangles by hand, because the arch makes the outline concave.
        tris = [(0,1,10),(1,4,10),(1,2,3),(1,3,4),(4,5,10),(5,6,10),(6,7,10),(7,8,9),(7,9,10)]
        flip = side>0
        o.add('plate','zinc',front+back,[t[::-1] if flip else t for t in tris]+[tuple(n+i for i in (t if flip else t[::-1])) for t in tris]
              +[(i,(i+1)%n,(i+1)%n+n,i+n) if flip else (i+n,(i+1)%n+n,(i+1)%n,i) for i in range(n)])
        bend = [Vector((-1.12,mid+side*.03,1.13)),Vector((-1.215,mid+side*.44,.56))]
        corner = Vector((-1.235,mid+side*.53,.435)); end = Vector((-.90,mid+side*1.00,.40))
        for t in np.linspace(0,1,7)[1:]:
            t = float(t)
            bend.append((1-t)**2*bend[1]+2*t*(1-t)*corner+t*t*Vector((-1.13,mid+side*.68,.42)))
        o.tube('stay','zinc',[*bend,end],.024,12)
        jack(o,-.87,mid+side*1.05,.205,.36,1.07,(.02,side*.06),True)
        o.post('jack_sleeve','zinc',-.87,mid+side*1.05,.27,.46,.056,n=16)
    o.beam('axle','zinc',(-.45,mid-.80,.30),(-.45,mid+.80,.30),.06)
    o.beam('frame','zinc',(-.40,mid-.66,.415),(-.40,mid+.66,.415),.070,.055)
    o.box('apex','zinc',(-1.11,mid,1.135),(.05,.16,.09))
    o.box('apex_clamp','iron',(-1.13,mid,1.19),(.07,.10,.05))
    o.beam('crank','zinc',(-1.13,mid,1.21),(-1.13,mid+.20,1.21),.018)
    o.beam('crank_grip','iron',(-1.13,mid+.20,1.215),(-1.13,mid+.21,1.09),.022)
    # Drawbar with its joint, towing eye, castor and front jack.
    o.rod('drawbar','zinc',(.98,mid,.445),(1.66,mid,.490),.034,.031,16)
    o.box('drawbar_joint','zinc',(1.02,mid,.445),(.17,.13,.085))
    o.box('drawbar_joint','zinc',(.83,mid,.440),(.13,.17,.075))
    o.rod('drawbar_bolt','zinc',(1.04,mid-.10,.46),(1.04,mid+.10,.46),.016)
    o.rod('drawbar_neck','zinc',(1.66,mid,.490),(1.74,mid,.500),.031,.016,16)
    loop = [Vector((1.785+.040*cos(t),mid+.040*sin(t),.503)) for t in np.linspace(0,2*pi,17)]
    o.tube('towing_eye','zinc',loop,.012,8)
    o.box('jack_clamp','zinc',(1.319,mid,.475),(.12,.15,.09))
    jack(o,1.319,mid,-.015,.40,1.035,(-.06,.11))
    o.box('castor_plate','zinc',(.862,mid,.385),(.09,.09,.02))
    for q in (-1,1):
        o.beam('castor_fork','zinc',(.875,mid+q*.030,.385),(.862,mid+q*.030,.205),.045,.006)
    o.rod('castor_tyre','bark',(.862,mid-.020,.205),(.862,mid+.020,.205),.088,n=28)
    o.rod('castor_hub','slate',(.862,mid-.024,.205),(.862,mid+.024,.205),.070,n=24)
    o.post('drain','zinc',.13,mid,.27,.40,.045,n=16)
    o.post('drain','iron',.13,mid,.255,.27,.030,n=16)


def cabinet(o):
    """Machine box under the turret: hard side frames, a cloth cover between them, a door on both sides."""
    side = [(.585,.487),(.655,.575),(.655,1.005),(.640,1.055),(.595,1.080),(-.130,1.028),(-.185,1.003),(-.205,.945),(-.325,.555),(-.300,.485),(-.255,.465)]
    inner = [(.600,.510),(.638,.590),(.638,.990),(.600,1.058),(-.140,1.008),(-.180,.955),(-.290,.555),(-.250,.490)]
    slab(o,'case','iron',inner,-.330,.330)
    for q in (-1,1):
        slab(o,'case_frame','iron',side,.330*q if q>0 else -.425,.425 if q>0 else -.330)
        door = [(.43,.530),(.50,.600),(.50,.985),(.455,1.028),(-.125,.985),(-.165,.938),(-.265,.570),(-.215,.520)]
        slab(o,'door','iron',door,*sorted((q*.425,q*.431)))
        for x,z in door:
            o.rod('screw','zinc',(x*.94+.01,q*.430,z*.96+.03),(x*.94+.01,q*.4345,z*.96+.03),.006,n=8)
        o.beam('latch','rubber',(.10,q*.440,1.00),(.075,q*.445,.90),.020,.014)
        o.beam('grab','rubber',(.60,q*.446,.99),(.60,q*.446,.90),.018,.012)
    o.box('label','trim',(.15,.4325,.560),(.31,.003,.062))
    for i in range(3):
        o.box('label_print','print_slate',(.04+.10*i,.4345,.560),(.055,.002,.040))
    o.beam('sticker','trim',(-.03,-.433,.735),(.36,-.433,.765),.003,.026)
    # Cloth over the front and the top, slightly slack between the frames.
    path = [(.480,.470),(.592,.495),(.664,.580),(.670,.73),(.670,.88),(.664,1.005),(.640,1.062),(.585,1.090),(.35,1.078),(.16,1.064)]
    rows = []
    for k,(x,z) in enumerate(path):
        t = k/(len(path)-1)
        row = []
        for j in range(25):
            y = -.335+.67*j/24
            slack = sin(pi*j/24)
            fold = .010*slack*sin(9*t+5.2*y+1.3)+.007*slack*sin(17*t-11*y)
            push = Vector((x-.18,0,(z-.78)*1.2)).normalized()*(fold-.012*slack)
            row.append(Vector((x,y,z))+push)
        rows.append(row)
    o.smooth.add('cover')
    grid(o,'cover','cloth',rows)
    for q in (-1,1):
        o.tube('cover_seam','rubber',[Vector((x,q*.335,z)) for x,z in path],.008,6)


def turret(o):
    """Ribbed rubber boot between the machine box and the gun."""
    o.smooth.add('boot')
    n = 40
    def ring(r,z,shift=0):
        return [Vector((shift+r*.96*np.sign(cos(t))*abs(cos(t))**.75,-.02+r*np.sign(sin(t))*abs(sin(t))**.75,z)) for t in (2*pi*i/n for i in range(n))]
    rows = []
    for i in range(10):
        z = 1.06+.028*i
        rows += [ring(.285-.002*i,z),ring(.262-.002*i,z+.014)]
    grid(o,'boot','iron',rows,True)
    # Loose cloth from the boot up to the trunnions.
    grid(o,'boot_cloth','cloth',[ring(.27,1.32),ring(.285,1.36,.0),ring(.25,1.45,.03),ring(.18,1.55,.06)],True)


def gun(o, yaw, rise, mouth):
    axis = Vector((cos(rise)*cos(yaw),cos(rise)*sin(yaw),sin(rise)))
    left = Vector((-sin(yaw),cos(yaw),0))
    up = axis.cross(left)
    at = lambda s,phi,r: mouth-s*axis+r*(cos(phi*pi/180)*up+sin(phi*pi/180)*left)
    span = lambda a,b,n: [a+(b-a)*k/n for k in range(n+1)]
    knots = sorted({*np.arange(0,181,5.),*(p for p,_ in SILVER),*(p for p,_ in YELLOW)})
    phi = [-p for p in knots[:0:-1]]+knots[:-1]
    silver = lambda p: float(np.interp(abs(p),*zip(*SILVER)))
    yellow = lambda p: max(float(np.interp(abs(p),*zip(*YELLOW))),silver(p))
    o.smooth |= {'lip','collar','shroud','shell','tunnel','grille_ring','flange','chin'}
    edge = [a for a,_ in SHELL[2:5]]
    grid(o,'lip','aluminium',[[at(s,p,r) for p in phi] for s,r in ((.045,.352),(.004,.361),(0,.372),(0,.405),(.012,.428))],True)
    grid(o,'collar','aluminium',[[at(.012+(silver(p)-.012)*t,p,radius(.012+(silver(p)-.012)*t)+(.006 if t<1 else 0)) for p in phi] for t in span(0,1,8)],True)
    # Yellow and white share their seam. Where the yellow ends at the collar its strip has no width and is left out.
    def panel(label,mat,low,high,steps):
        run = [p for p in phi]
        for i in range(len(run)):
            a,b = run[i],run[(i+1)%len(run)]
            if high(a)-low(a)<1e-6 and high(b)-low(b)<1e-6:
                continue
            strips.setdefault((label,mat),[]).append((a,b,low,high,steps))
    strips = {}
    end = lambda p: SHELL[-1][0]
    panel('shroud','barrel_yellow',silver,yellow,14)
    panel('shell','trim',yellow,end,14)
    for (label,mat),cells in strips.items():
        verts,index,faces = [],{},[]
        def vertex(p,s):
            key = round(p%360,4),round(s,6)
            if key not in index:
                index[key] = len(verts)
                verts.append(at(s,p,radius(s)))
            return index[key]
        for a,b,low,high,steps in cells:
            for t0,t1 in zip(span(0,1,steps),span(0,1,steps)[1:]):
                q = [vertex(a,low(a)+(high(a)-low(a))*t0),vertex(b,low(b)+(high(b)-low(b))*t0),
                     vertex(b,low(b)+(high(b)-low(b))*t1),vertex(a,low(a)+(high(a)-low(a))*t1)]
                q = [k for i,k in enumerate(q) if k!=q[i-1]]
                if len(q)>2:
                    faces.append(tuple(q))
        o.add(label,mat,verts,faces)
    for q in (-1,1):
        rows = []
        for w in span(0,1,3):
            row = []
            for t in span(0,1,12):
                a,b = ([float(np.interp(t,[0,.4,.7,1],[v[k] for v in line])) for k in (0,1)] for line in VENT)
                p,s = a[0]+(b[0]-a[0])*w,a[1]+(b[1]-a[1])*w
                row.append(at(s,q*p,radius(s)+.004))
            rows.append(row[1:-1] if 0<w<1 else row[1:-1])
        grid(o,'vent','iron',rows if q>0 else rows[::-1])
    # Mouth: dark ring with the water nozzles, tunnel and fan.
    turn = [360*i/48 for i in range(48)]
    grid(o,'nozzle_ring','iron',[[at(s,p,r) for p in turn] for s,r in ((.045,.353),(.050,.350),(.085,.300),(.110,.292))],True)
    grid(o,'tunnel','slate',[[at(s,p,r) for p in turn] for s,r in ((.105,.292),(.40,.292),(.75,.292),(1.30,.292))],True)
    for i in range(36):
        p,r = 10*i+(3 if i%2 else 0),(.338 if i%2 else .315)
        s = .058+(.35-r)*.7
        o.rod('nozzle','zinc',at(s+.01,p,r),at(s-.032,p,r-.012),.012,.010,8)
    o.rod('fan_plate','slate',at(.80,0,0),at(.82,0,0),.291,n=48)
    o.rod('fan_hub','iron',at(.62,0,0),at(.80,0,0),.06,.10,24)
    for i in range(9):
        o.beam('fan_blade','slate',at(.74,40*i,.08),at(.76,40*i+12,.285),.09,.008)
    for i in range(4):          # flat ribs and bolts on the collar
        for p in (20+90*i,70+90*i):
            o.beam('collar_rib','aluminium',at(.055,p-11,radius(.055)+.004),at(.055,p+11,radius(.055)+.004),.026,.014)
        o.rod('collar_bolt','metal',at(.075,45+90*i,radius(.075)),at(.075,45+90*i,radius(.075)+.014),.010,n=8)
    # Rear: white flange, black wire guard.
    grid(o,'flange','trim',[[at(s,p,r) for p in turn] for s,r in ((1.335,.419),(1.385,.452),(1.415,.476),(1.440,.478),(1.462,.462),(1.462,.425),(1.36,.405))],True)
    grille = [(1.462,.440),(1.52,.385),(1.575,.285),(1.605,.170)]
    for i in range(24):
        o.tube('grille','iron',[at(s,15*i,r) for s,r in grille],.004,5)
    for s,r in grille[1:]:
        o.tube('grille','iron',[at(s,p,r) for p in (*turn,0)],.005,6)
    o.rod('grille_plate','iron',at(1.60,0,0),at(1.61,0,0),.172,n=32)
    o.rod('rear_plate','iron',at(1.30,0,0),at(1.31,0,0),.405,n=48)
    # Lifting eye on the spine.
    o.tube('lifting_eye','zinc',[at(.70,0,.48),at(.70,0,.525),at(.73,0,.545),at(.76,0,.525),at(.76,0,.48)],.009,8)
    # Black chin that joins the gun to the boot.
    rows = []
    for s,half,r,low in ((.165,.112,.470,.44),(.20,.118,.505,.44),(.30,.122,.560,.45),(.42,.126,.612,.46),(.52,.136,.640,.47),(.62,.165,.650,.47),(.74,.215,.648,.46),(.86,.245,.625,.44),(.98,.255,.580,.42),(1.08,.24,.50,.40)):
        flat = [(-half-.03,low-.04),(-half,r-.05),(-half+.03,r-.012),(-half+.07,r),(0,r+.004),(half-.07,r),(half-.03,r-.012),(half,r-.05),(half+.03,low-.04)]
        rows.append([mouth-s*axis+y*left-d*up for y,d in flat])
    grid(o,'chin','iron',rows)
    o.add('chin','iron',rows[0],[tuple(range(len(rows[0])))])
    # Letters on both flanks, read from the front on the left side and from the rear on the right side.
    for q in (-1,1):
        for words,s,size,mat in (('TR',.440 if q>0 else .635,.195,'iron'),('8',.645 if q>0 else .425,.195,'box_white'),('TECHNOALPIN',1.09,.055,'iron')):
            p = 80*q if len(words)<3 else 87*q
            out = cos(p*pi/180)*up+sin(p*pi/180)*left
            normal = (out+(radius(s+.1)-radius(s-.1))/.2*axis).normalized()
            along = -q*axis
            along = (along-along.dot(normal)*normal).normalized()
            place = at(s,p,radius(s)+.008)
            obj = o.text(words,place,size,mat)
            obj.data.shear, obj.data.offset = .25, .022*size      # bold and slanted, as printed
            obj.matrix_basis = Matrix.Translation(place) @ Matrix((along,normal.cross(along),normal)).transposed().to_4x4()


def fittings(o):
    """Trunnions with their handles, control box on the left, hoses hung up on the right. In the frame of the gun."""
    for q in (-1,1):
        o.rod('trunnion','metal',(-.235,q*.20,1.217),(-.235,q*.335,1.217),.034,n=20)
        o.rod('trunnion','iron',(-.235,q*.335,1.217),(-.235,q*.350,1.217),.042,n=20)
    o.tube('handle','zinc',[(-.215,.315,1.225),(-.33,.345,1.31),(-.43,.40,1.385)],.017,12)
    tilt = Matrix.Rotation(-.14,3,'Y')
    c = Vector((-.41,.52,1.49))
    o.box('control_box','case_white',c,(.25,.115,.31),tilt)
    o.box('control_lid','metal',c+Vector((0,.063,0)),(.235,.012,.295),tilt)
    o.box('control_lid','trim',c+Vector((0,.0575,0)),(.25,.004,.31),tilt)
    o.beam('control_latch','iron',c+Vector((.06,.074,-.06)),c+Vector((.05,.074,-.13)),.03,.014)
    o.post('beacon','lens_red',c.x-.02,c.y,c.z+.155,c.z+.20,.022,n=16)


def coil(o):
    """Handle and hook on the right with black hoses hung over them in long loops."""
    o.tube('handle','zinc',[(-.205,-.31,1.22),(-.255,-.49,1.35),(-.309,-.672,1.481)],.017,12)
    o.tube('coil_hook','zinc',[(-.235,-.44,1.315),(-.262,-.60,1.335),(-.285,-.76,1.350),(-.310,-.86,1.390),(-.333,-.897,1.445)],.016,12)
    rng = np.random.default_rng(8)
    along, across = Vector((.92,-.39,0)), Vector((.39,.92,0))      # the loops hang in the plane of the drawbar, turned by 23 degrees
    for k in range(10):
        wide,low,high = .085+.085*float(rng.random()),.21+.24*float(rng.random())**1.5,1.355+.018*(k%3)
        c = Vector((-.275,-.70,0))+(.045-.013*k)*across
        loop = []
        for t in np.linspace(0,2*pi,41):
            t = float(t)
            z = (low+high)/2+(high-low)/2*float(np.sign(cos(t)))*abs(cos(t))**.85
            sag = (high-z)/(high-low)
            loop.append(c+(wide*sin(t)*(.55+.55*sag)+(.10+.02*sin(2.1*k))*sag)*along+.02*sin(1.7*k)*sag*across+Vector((0,0,z)))
        o.tube('hose','rubber' if k%3 else 'iron',loop,.0125 if k%2 else .015,8)


def snow_maker():
    x,y,drawbar,gun_at,box_at = site['snow_maker']
    o = Instance('snow_maker',base((x,y)),direction(drawbar))
    lift = grade(o)
    # The walk rises to the left: the trailer leans with it, box and gun stand level.
    chassis(o)
    roll = Matrix.Rotation(.055,3,'X')
    pivot = Vector((0,.08,.28))
    moved(o,(),lambda p: pivot+roll@(p-pivot))
    done = set(o.parts)
    cabinet(o)
    moved(o,done,lambda p: Matrix.Rotation((drawbar-box_at)*pi/180,3,'Z')@p)
    done = set(o.parts)
    turret(o)
    fittings(o)
    moved(o,done,lambda p: Matrix.Rotation((drawbar-gun_at)*pi/180,3,'Z')@p)
    coil(o)
    gun(o,(drawbar-gun_at)*pi/180,43.8*pi/180,Vector((.355,.059,2.335)))
    moved(o,(),lambda p: p+Vector((0,0,lift)))
    for child in o.obj.children:
        child.location.z += lift
    o.finish()
