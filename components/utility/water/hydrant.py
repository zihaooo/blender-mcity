"""Misc / hydrant. Dimensions in metres.

Three models stand on the site, each drawn from close views of both drives:
  flanged  two on the town walks: ribbed bonnet bolted on above the nozzles
  fluted   an ornate one on an iron grate: ribbed barrel, neck and dome
  round    helmet bonnet on a barrel with cast nozzles, on a flange above the lower barrel. Profile fitted to its outline in
           11 views; maker unknown. round_ribbed has flutes on the barrel, round_tall, behind the yard fence, a longer nut
All have two hose nozzles, one pumper nozzle and pentagonal nuts.
"""
from mcity.blender.parts import Instance, Vector, base, cos, direction, ground, pi, sin, site

RED = 'hydrant_red'


def revolve(o, label, profile, mat=RED, n=48, ribs=0, depth=0., axis=None, level=0.):
    """Solid of revolution from (height, radius) pairs; `ribs` flutes of the given depth.
    It stands upright, or lies along the horizontal `axis` at the height `level`."""
    if ribs:
        n = ribs*2
    verts = []
    for z,r in profile:
        for j in range(n):
            rr = r-(depth if ribs and j%2 else 0)
            verts.append((rr*cos(2*pi*j/n),rr*sin(2*pi*j/n),z))
    if axis:
        verts = [(w*axis.x-u*axis.y,w*axis.y+u*axis.x,level+v) for u,v,w in verts]
    faces = [tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))]
    for i in range(len(profile)-1):
        a,b = i*n,(i+1)*n
        faces += [(a+j,a+(j+1)%n,b+(j+1)%n,b+j) for j in range(n)]
    o.add(label,mat,verts,faces)


def dome(z0, z1, r0, r1, steps=8, square=2.):
    """Quarter-oval profile from radius r0 at z0 to r1 at z1. Below 2 the sides are flatter."""
    e = 2/square
    return [(z0+(z1-z0)*sin(pi/2*i/steps)**e,r1+(r0-r1)*max(0,cos(pi/2*i/steps))**e) for i in range(steps+1)]


def bolts(o, z0, z1, r, n, size=.011):
    for j in range(n):
        a = 2*pi*(j+.5)/n
        o.post('stud',RED,r*cos(a),r*sin(a),z0,z1,size,n=6)


def nozzle(o, z, axis, barrel, neck, cap, face, tip, boss):
    """Boss, neck, ribbed cap with its rim and the pentagonal nut."""
    c = Vector((0,0,z))
    at = lambda d: c+axis*d
    o.rod('boss',RED,at(barrel*.55),at(barrel+boss),neck*1.5,neck*1.08,24)
    o.rod('neck',RED,at(barrel*.55),at(face-.045),neck,n=24)
    o.rod('rim',RED,at(face-.062),at(face-.05),cap*1.05,n=28)
    o.rod('cap',RED,at(face-.05),at(face-.012),cap,cap*.97,28)
    o.rod('cap',RED,at(face-.012),at(face),cap*.97,cap*.72,28)
    for j in range(16):
        a = 2*pi*j/16
        side = Vector((-axis.y,axis.x,0))*cos(a)+Vector((0,0,1))*sin(a)
        o.rod('grip',RED,at(face-.049)+side*cap*.985,at(face-.013)+side*cap*.955,.0035,n=6)
    o.rod('nut',RED,at(face-.001),at(face+.012),cap*.42,cap*.36,20)
    o.rod('nut',RED,at(face+.01),at(tip),.018,.0155,5)


def chain(o, z, axis, reach, drop, back):
    """Chain from the cap nut, hanging free and returning to the barrel."""
    side = Vector((-axis.y,axis.x,0))*.03
    start, stop = Vector((0,0,z))+axis*reach, Vector((0,0,z-.05))+axis*back+side
    def point(t):
        return start.lerp(stop,t)-Vector((0,0,drop*(1-(2*t-1)**4)))
    n = 18
    for k in range(n):
        o.rod('chain',RED,point(k/n),point((k+1)/n),.005,n=6)


def loose_chain(o, z, axis, reach, length, down, mat='oxide'):
    """Chain that hangs from the cap nut. `down` is the plumb line in the frame of the leaning hydrant."""
    p = Vector((0,0,z))+axis*reach
    for k in range(int(length/.024)):
        q = p+down*(.018+.024*k)
        o.rod('chain',mat,q,q+down*.026,.0065 if k%2 else .0045,n=6)


FLUTED = dict(barrel=.1,nozzle=.29,pumper=(.05,.066,.205,.235),hose=(.036,.05,.19,.222))
FLANGED = dict(barrel=.1,nozzle=.425,pumper=(.052,.067,.235,.268),hose=(.036,.048,.185,.215))
# Width and height of the two older models against the close photos.
SCALE = dict(flanged=(.92,.92),fluted=(.9,.93))
# Heights above the underside of the flange, distances from the middle of the barrel, radii.
ROUND = dict(barrel=.12,nozzle=.1765,
             pumper=dict(body=[(.06,.1),(.1,.099),(.112,.092),(.122,.0842),(.133,.078),(.146,.0737),(.16,.0722),(.176,.0718)],
                         gasket=(.175,.184,.066),cap=[(.183,.0675),(.213,.0675),(.2185,.0655),(.2205,.06),(.2215,.046),(.227,.0355)],
                         hub=[(.226,.0346),(.255,.034),(.261,.031),(.2643,.024)],nut=(.264,.283,.0165)),
             hose=dict(body=[(.06,.082),(.1,.081),(.112,.0735),(.122,.0653),(.132,.058),(.142,.0535),(.1425,.0555),(.149,.0555),
                             (.1495,.0515),(.156,.051)],
                       gasket=(.155,.164,.046),cap=[(.1625,.0478),(.194,.0478),(.199,.046),(.2015,.041),(.2025,.032),(.206,.0245)],
                       hub=[(.205,.0235),(.2165,.0228),(.2195,.019)],nut=(.219,.2405,.0155)))

# The older ribbed one: shorter pumper nozzle, hose nozzles 1.5 cm higher.
RIBBED = ROUND | dict(hose_nozzle=.19,pumper=dict(
    body=[(d,r) for d,r in ROUND['pumper']['body'] if d<.16]+[(.166,.0718)],gasket=(.165,.173,.066),
    cap=[(.172,.0675),(.202,.0675),(.2075,.0655),(.2095,.06),(.2105,.046),(.212,.0355)],
    hub=[(.211,.0346),(.217,.033),(.219,.026)],nut=(.218,.234,.0165)))


def flanged(o):
    revolve(o,'barrel',[(-.06,.1),(0,.1),(0,.186),(.024,.186),(.03,.178),(.03,.112),(.045,.104),(.18,.1),(.183,.108),
                        (.195,.108),(.198,.1),(.57,.1),(.578,.112),(.578,.152),(.596,.155)])
    revolve(o,'bonnet',[(.597,.155),(.612,.155),(.616,.148),(.616,.112),(.63,.106),(.66,.105)]
            +dome(.66,.765,.105,.034)[1:]+[(.768,.03),(.775,.03)])
    for j in range(8):
        # Raised ribs run down the bonnet.
        a = pi*j/4
        for (z0,r0),(z1,r1) in zip(dome(.66,.76,.107,.036,4),dome(.66,.76,.107,.036,4)[1:]):
            o.rod('rib',RED,(r0*cos(a),r0*sin(a),z0),(r1*cos(a),r1*sin(a),z1),.007,n=8)
    o.post('operating_nut',RED,0,0,.775,.803,.021,.018,n=5)
    bolts(o,.56,.63,.134,8)
    bolts(o,.03,.045,.158,8)
    return FLANGED


def fluted(o):
    revolve(o,'barrel',[(-.05,.106),(.052,.106),(.055,.115),(.072,.115),(.076,.101)])
    revolve(o,'barrel',[(.075,.103),(.47,.103)],ribs=28,depth=.006)
    revolve(o,'collar',[(.468,.106),(.478,.128),(.492,.132),(.506,.128),(.51,.118),(.52,.124),(.53,.122),(.538,.095)])
    revolve(o,'neck',[(.536,.09),(.628,.088)],ribs=24,depth=.005)
    revolve(o,'collar',[(.627,.09),(.632,.097),(.643,.097),(.648,.088)])
    revolve(o,'bonnet',dome(.647,.735,.087,.03),ribs=24,depth=.005)
    o.post('hub',RED,0,0,.733,.745,.03,n=20)
    o.post('operating_nut',RED,0,0,.745,.785,.019,.016,n=5)
    return FLUTED


def round_nozzle(o, z, axis, size, capped=True):
    """Boss that grows out of the barrel and neck, dark gasket, ribbed cap with its hub and the pentagonal nut."""
    turn = lambda label,profile,mat=RED,n=32: revolve(o,label,profile,mat,n,axis=axis,level=z)
    turn('neck',size['body'],n=40)
    if not capped:
        return
    a,b,r = size['gasket']
    turn('gasket',[(a,r),(b,r)],'iron')
    turn('cap',size['cap'],n=40)
    (d0,r),(d1,_) = size['cap'][:2]
    for j in range(20):
        c = 2*pi*j/20
        side = Vector((-axis.y,axis.x,0))*cos(c)+Vector((0,0,1))*sin(c)
        foot = Vector((0,0,z))+side*r*.985
        o.rod('grip',RED,foot+axis*(d0+.004),foot+axis*(d1+.002),r*.055,r*.045,6)
    turn('hub',size['hub'],n=24)
    a,b,r = size['nut']
    o.rod('nut',RED,Vector((0,0,z))+axis*a,Vector((0,0,z))+axis*b,r,r*.93,5)


def round_top(o, foot, ribbed, nut=0.):
    """Heights count from the underside of the flange; the lower barrel goes down to `foot`.
    `nut` is added to the length of the operating nut."""
    if ribbed:
        # Slimmer lower barrel with a bead above the gravel.
        revolve(o,'lower_barrel',[(foot,.113),(-.312,.1128),(-.309,.117),(-.299,.117),(-.296,.1127),(.002,.1115)],RED)
    else:
        revolve(o,'lower_barrel',[(foot,.1185),(.002,.1172)],RED if nut else 'hydrant_worn')
        if not nut:
            # The faded paint has kept its red in two bands.
            for a,b in ((-.128,-.117),(-.185,-.157)):
                revolve(o,'band',[(a,.1187),(b,.1184)],'hydrant_faded')
    revolve(o,'flange',[(0,.151),(.003,.155),(.0175,.155),(.0185,.152),(.0215,.152),(.0225,.155),(.036,.155),(.039,.152),
                        (.039,.1385),(.053,.1383),(.0565,.135)],n=64)
    # The barrel runs out into the flange in a wide curve.
    foot_curve = [(.056,.1325),(.062,.1262),(.071,.1212),(.083,.1184),(.097,.1176)]
    top = .277
    if ribbed:
        revolve(o,'upper_barrel',foot_curve[:4])
        revolve(o,'upper_barrel',[(.082,.121),(top,.1225)],ribs=36,depth=.006)
    else:
        revolve(o,'upper_barrel',[*foot_curve,(top,.1204)])
    # Helmet with a thin lip, nearly straight sides and a slightly drawn-up top.
    revolve(o,'bonnet',[(.2755,.12),(.2758,.1255),(.278,.1277),(.2825,.128),(.287,.1268),(.2935,.1225),(.3035,.1151),(.313,.1073),
            (.3225,.0985),(.332,.0888),(.341,.0785),(.349,.0675),(.3555,.0565),(.3605,.0455),(.364,.0355),(.3655,.0285),
            (.367,.0262),(.3735,.0252),(.3745,.0235)],n=64)
    o.post('operating_nut',RED,0,0,.374,.391+nut,.019,.0165,n=5)
    bolts(o,-.009,.0465,.1445,8,.009)
    return RIBBED if ribbed else ROUND


def valve(o, z, axis):
    """Grey gate valve and outlet pipe on one hose nozzle. The far end rests on a concrete block."""
    side = Vector((-axis.y,axis.x,0))
    # It points 7 degrees to the left of the nozzle and drops slightly.
    run = (axis+side*.121).normalized()
    at = lambda d: Vector((0,0,z-.013*(d-.15)))+axis*.15+run*(d-.15)
    for label,mat,a,b,r0,r1 in (('coupling','metal',.14,.23,.046,.046),
                               ('stem','metal',.23,.45,.03,.03),('collar','metal',.45,.48,.05,.05),
                               ('body','slate',.48,.78,.046,.052),('collar','metal',.78,.81,.056,.056),
                               ('outlet','metal',.81,1.17,.033,.033),('mouth','metal',1.15,1.23,.035,.035)):
        o.rod(label,mat,at(a),at(b),r0,r1,24)
    o.rod('bore','iron',at(1.22),at(1.232),.026,n=24)
    top = at(.6)+Vector((0,0,.09))
    o.rod('yoke','slate',at(.6),top,.015,n=12)
    o.rod('handle','slate',top-side*.06,top+side*.06,.01,n=10)


def hydrants():
    for (x,y,h,*lean),bearing,kind in zip(site['hydrants'],site['hydrant_nozzle_bearings'],
                                          site['hydrant_types'],strict=True):
        o = Instance('hydrant',base((x,y),h))
        o.obj['variant'] = kind
        low = ground(x,y)-o.start.z-.08
        if kind == 'fluted':
            # Tread plate in a steel frame on a concrete collar.
            o.box('pad','concrete',(-.1,.085,-.03),(.94,.91,.12))
            o.box('grate','rust',(-.06,.08,.032),(.78,.76,.016))
            o.box('seam','iron',(-.06,.08,.041),(.65,.63,.003))
            for x in (-1,1):
                o.box('grate','rust',(-.06+x*.162,.08,.042),(.318,.62,.006))
        lift = 0
        if kind == 'flanged':
            size = flanged(o)
        elif kind == 'fluted':
            size = fluted(o)
            lift = .044
        else:
            o.smooth |= {'lower_barrel','upper_barrel','band','flange','bonnet','neck','cap','hub'}
            # The underside of the flange stands this far above the grass or gravel.
            lift = .344 if kind=='round_ribbed' else .165
            size = round_top(o,low-lift-.12,kind=='round_ribbed',.022 if kind=='round_tall' else 0.)
        tilt, azimuth = (angle*pi/180 for angle in lean or (0,0))
        down = Vector((sin(tilt),0,-cos(tilt)))
        for i in range(3):
            # The pumper nozzle faces `bearing`; one hose nozzle on each side.
            yaw = direction(bearing)+(i-1)*pi/2-(direction(lean[1]) if lean else 0)
            axis = Vector((cos(yaw),sin(yaw),0))
            shape = size['pumper'] if i==1 else size['hose']
            if kind.startswith('round'):
                valved = kind=='round_ribbed' and i==0
                level = size['nozzle'] if i==1 else size.get('hose_nozzle',size['nozzle'])
                round_nozzle(o,level,axis,shape,not valved)
                reach = shape['hub'][0][0]+.02
                if valved:
                    valve(o,level,axis)
                    # Open drain pipe near the foot, below the valve.
                    foot = Vector((0,0,-.257))
                    out = (axis+Vector((-axis.y,axis.x,0))*.17).normalized()
                    o.rod('drain','rust',foot+out*.09,foot+out*.15,.038,n=20)
                    o.rod('bore','iron',foot+out*.149,foot+out*.1505,.029,n=20)
                elif kind=='round_tall':
                    chain(o,level,axis,reach,.17,size['barrel']+.01)
                elif i<2:
                    loose_chain(o,level-shape['hub'][0][1]*.6,axis,reach,.23 if i else .27,down)
                continue
            neck,cap,face,tip = shape
            nozzle(o,size['nozzle'],axis,size['barrel'],neck,cap,face,tip,.03)
            chain(o,size['nozzle'],axis,(face+tip)/2,.17 if kind!='flanged' else .3,size['barrel']+.01)
        wide,tall = SCALE.get(kind,(1,1))
        if lift or tall!=1:
            for (_,label,_),(verts,_) in o.parts.items():
                if label not in ('pad','grate','seam'):
                    verts[:] = [(u*wide,v*wide,w*tall+lift) for u,v,w in verts]
        o.finish()
        if lean:
            o.obj.rotation_euler.y = tilt
            o.obj.rotation_euler.z = pi/2 - azimuth
