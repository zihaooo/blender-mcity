"""Misc / hydrant. Dimensions in metres.

Three models stand on the site, each drawn from close views of both drives:
  flanged  two on the town walks: ribbed bonnet bolted on above the nozzles
  fluted   an ornate one on an iron grate: ribbed barrel, neck and dome
  round    the EJ WaterMaster 5BR250 of the city standard and an older ribbed one:
           bonnet and nozzles in one casting, on a flange above the lower barrel;
           round_tall, behind the yard fence, has a longer upper barrel and a taller nut
All have two hose nozzles, one pumper nozzle and pentagonal nuts.
"""
from mcity.blender.parts import Instance, Vector, base, cos, direction, ground, pi, sin, site

RED = 'hydrant_red'


def revolve(o, label, profile, mat=RED, n=48, ribs=0, depth=0.):
    """Solid of revolution from (height, radius) pairs; `ribs` flutes of the given depth."""
    if ribs:
        n = ribs*2
    verts = []
    for z,r in profile:
        for j in range(n):
            rr = r-(depth if ribs and j%2 else 0)
            verts.append((rr*cos(2*pi*j/n),rr*sin(2*pi*j/n),z))
    faces = [tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))]
    for i in range(len(profile)-1):
        a,b = i*n,(i+1)*n
        faces += [(a+j,a+(j+1)%n,b+(j+1)%n,b+j) for j in range(n)]
    o.add(label,mat,verts,faces)


def dome(z0, z1, r0, r1, steps=8, square=2.):
    """Quarter-oval profile from radius r0 at z0 to r1 at z1. Below 2 the sides are flatter."""
    e = 2/square
    return [(z0+(z1-z0)*sin(pi/2*i/steps)**e,r1+(r0-r1)*max(0,cos(pi/2*i/steps))**e) for i in range(steps+1)]


def bolts(o, z0, z1, r, n):
    for j in range(n):
        a = 2*pi*(j+.5)/n
        o.post('stud',RED,r*cos(a),r*sin(a),z0,z1,.011,n=6)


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


def loose_chain(o, z, axis, reach, length, mat='oxide'):
    """Chain that hangs straight down from the cap nut."""
    p = Vector((0,0,z))+axis*reach
    for k in range(int(length/.024)):
        q = p-Vector((0,0,.018+.024*k))
        o.rod('chain',mat,q,q-Vector((0,0,.026)),.0065 if k%2 else .0045,n=6)


FLUTED = dict(barrel=.1,nozzle=.29,pumper=(.05,.066,.205,.235),hose=(.036,.05,.19,.222))
FLANGED = dict(barrel=.1,nozzle=.425,pumper=(.052,.067,.235,.268),hose=(.036,.048,.185,.215))
# Width and height of the two older models against the close photos.
SCALE = dict(flanged=(.92,.92),fluted=(.9,.93))
ROUND = dict(barrel=.118,nozzle=.165,pumper=(.055,.069,.228,.272),hose=(.036,.045,.205,.245))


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


def round_top(o, foot, ribbed, longer=0.):
    """Heights count from the middle of the flange; the lower barrel goes down to `foot`.
    `longer` lifts the bonnet on a longer upper barrel, half as much again for the nut."""
    revolve(o,'lower_barrel',[(foot,.121),(-.03,.121)],RED if ribbed or longer else 'hydrant_faded')
    revolve(o,'flange',[(-.031,.128),(-.031,.15),(-.026,.1535),(-.004,.1535),(-.004,.149),(.002,.149),(.002,.1535),
                        (.022,.1535),(.028,.148),(.034,.13),(.05,.119)])
    if ribbed:
        revolve(o,'upper_barrel',[(.045,.121),(.215,.121)],ribs=36,depth=.006)
    else:
        revolve(o,'upper_barrel',[(.045,.119),(.215+longer,.118)])
    revolve(o,'bonnet',[(z+longer,r) for z,r in [(.214,.118),(.221,.13),(.231,.13)]+dome(.235,.335,.126,.024,12,1.5)
            +[(.336,.029),(.343,.029)]])
    o.post('operating_nut',RED,0,0,.343+longer,.374+1.5*longer,.019,.016,n=5)
    bolts(o,-.045,.034,.139,6)
    return ROUND


def valve(o, z, axis):
    """Grey gate valve and outlet pipe on one hose nozzle. The far end rests on a concrete block."""
    side = Vector((-axis.y,axis.x,0))
    # It points 4 degrees to the right of the nozzle and drops slightly.
    run = (axis-side*.07).normalized()
    at = lambda d: Vector((0,0,z-.065*(d-.15)))+axis*.15+run*(d-.15)
    for label,mat,a,b,r0,r1 in (('neck',RED,.07,.15,.045,.045),('coupling','metal',.14,.23,.046,.046),
                               ('stem','metal',.23,.45,.03,.03),('collar','metal',.45,.48,.05,.05),
                               ('body','slate',.48,.78,.046,.052),('collar','metal',.78,.81,.056,.056),
                               ('outlet','metal',.81,1.13,.036,.036),('mouth','aluminium',1.11,1.19,.04,.04)):
        o.rod(label,mat,at(a),at(b),r0,r1,24)
    o.rod('bore','iron',at(1.18),at(1.192),.027,n=24)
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
            # The flange stands this far above the grass or gravel.
            lift = .4 if kind=='round_ribbed' else .165
            size = round_top(o,low-lift,kind=='round_ribbed',.04 if kind=='round_tall' else 0.)
        if kind == 'round_ribbed':
            size = size | dict(nozzle=.145)
        if kind == 'round_tall':
            size = size | dict(nozzle=.172)
        for i in range(3):
            # The pumper nozzle faces `bearing`; one hose nozzle on each side.
            yaw = direction(bearing)+(i-1)*pi/2-(direction(lean[1]) if lean else 0)
            axis = Vector((cos(yaw),sin(yaw),0))
            neck,cap,face,tip = size['pumper'] if i==1 else size['hose']
            if kind=='round_ribbed' and i==0:
                valve(o,size['nozzle'],axis)
                continue
            nozzle(o,size['nozzle'],axis,size['barrel'],neck,cap,face,tip,.03)
            if not kind.startswith('round') or kind=='round_tall':
                chain(o,size['nozzle'],axis,(face+tip)/2,.17 if kind!='flanged' else .3,size['barrel']+.01)
            elif i<2:
                loose_chain(o,size['nozzle'],axis,(face+tip)/2,.2 if i else .3)
        wide,tall = SCALE.get(kind,(1,1))
        if lift or tall!=1:
            for (_,label,_),(verts,_) in o.parts.items():
                if label not in ('pad','grate','seam'):
                    verts[:] = [(u*wide,v*wide,w*tall+lift) for u,v,w in verts]
        o.finish()
        if lean:
            tilt, azimuth = (angle*pi/180 for angle in lean)
            o.obj.rotation_euler.y = tilt
            o.obj.rotation_euler.z = pi/2 - azimuth
