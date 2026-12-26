"""Three controller cabinets wrapped in print: blue with a navy band, a photo print on the back.

The body is the one of the bare controllers. Positions on a wall are given to the right of its middle and up from
the concrete base; they were read on unrolled photos of the three cabinets in both drives."""
from math import cos, pi, sin
from components.roadside_unit.cabinet.shell import BACK, DEPTH, DOOR, EAVES, WIDTH, Sheet, fit, leaned, legend, shell
from components.traffic_control.sign.guide.overhead_lettering import letters
from components.shared.panel.model import panel
from mcity.blender.parts import Instance, base, direction, site

PRINT = .0005


def rect(u0, u1, z0, z1):
    return [(u0,z0),(u1,z0),(u1,z1),(u0,z1)]


def block_m(u0, u1, z0, z1):
    """Block M of the university, filling a rectangle."""
    half = [(0,.44),(-.32,1),(-1,1),(-1,.71),(-.85,.71),(-.85,.29),(-1,.29),(-1,0),(-.30,0),(-.30,.29),(-.45,.29),(-.45,.60),(0,-.03)]
    points = half+[(-u,v) for u,v in half[-2:0:-1]]
    return [((u0+u1)/2+u*(u1-u0)/2,z0+v*(z1-z0)) for u,v in points]


def pointed(middle, width, top, shoulder, tip):
    return [(middle-width/2,shoulder),(middle,tip),(middle+width/2,shoulder),(middle+width/2,top),(middle-width/2,top)]


def circle(u, z, r, n=32):
    return [(u+r*cos(2*pi*i/n),z+r*sin(2*pi*i/n)) for i in range(n)]


def strip(a, b, w):
    """Straight line of width w from a to b."""
    dx,dz = b[0]-a[0],b[1]-a[1]
    k = w/2/(dx*dx+dz*dz)**.5
    n = -dz*k,dx*k
    return [(a[0]-n[0],a[1]-n[1]),(b[0]-n[0],b[1]-n[1]),(b[0]+n[0],b[1]+n[1]),(a[0]+n[0],a[1]+n[1])]


def printed(sheet, s, layer, label, mat, outline, holes=()):
    panel(sheet,label,mat,layer*PRINT,s,outline,depth=PRINT,holes=holes)


def band(sheet, s, half, lo, hi):
    """Navy band between two thin gold lines."""
    printed(sheet,s,0,'band','navy',rect(-half,half,lo,hi))
    for z in (lo,hi-.014):
        printed(sheet,s,1,'band_line','divider_yellow',rect(-half,half,z,z+.014))


def front(o, s, turn):
    wall = (DEPTH/2+DOOR,0,0),(1,0,0)
    sheet = Sheet()
    band(sheet,s,.553,.685,1.062)
    printed(sheet,s,0,'board','white',rect(-.551,.555,1.442,1.813))
    printed(sheet,s,0,'band_line','divider_yellow',rect(-.551,.555,1.430,1.442))
    printed(sheet,s,1,'block_m','divider_yellow',block_m(-.270,-.050,1.575,1.730))
    printed(sheet,s,1,'divider_line','aluminium',rect(-.0115,-.0085,1.580,1.725))
    letters(sheet,PRINT,s+1.610,.125,[('c',.055,.056),('i',.108,.018),('t',.155,.048),('y',.222,.084)],'navy','C','city')
    printed(sheet,s,1,'poster_edge','divider_yellow',pointed(.012,.475,1.155,.610,.508))
    printed(sheet,s,2,'poster','white',pointed(.012,.447,1.141,.619,.524))
    # Site map between two columns of small type.
    printed(sheet,s,3,'poster_map','print_cream',[(-.10,.68),(-.03,.64),(.04,.70),(.07,.80),(.05,.92),(.08,1.03),(.03,1.09),(-.05,1.05),(-.07,.95),(-.04,.86),(-.10,.78)])
    printed(sheet,s,3,'poster_mark','orange',[(-.150,.655),(-.115,.630),(-.090,.655),(-.110,.690)])
    for i in range(13):
        printed(sheet,s,3,'small_type','print_stone',rect(-.180,-.115 if i%4 else -.135,1.095-.029*i,1.103-.029*i))
        printed(sheet,s,3,'small_type','print_stone',rect(.125,.195 if i%3 else .175,1.095-.029*i,1.103-.029*i))
    sheet.hang(o,wall)
    legend(o,'UNIVERSITY OF MICHIGAN',wall,.010,s+1.530,.570,.024,'navy',turn)


def notice(o, s, side, turn, shift=None):
    """Pointed poster on the band of an end wall. shift: its middle and its height, where it hangs differently."""
    n = 1 if side=='+' else -1
    wall = (0,n*WIDTH/2,0),(0,n,0)
    m,rise = shift or (-.025*n,0)       # as a rule both posters hang nearer to the door
    s += rise
    sheet = Sheet()
    printed(sheet,s,1,'poster_edge','divider_yellow',pointed(m,.475,1.165,.620,.535))
    printed(sheet,s,2,'poster','white',pointed(m,.447,1.151,.629,.551))
    printed(sheet,s,3,'block_m','divider_yellow',block_m(m-.180,m-.050,1.020,1.110))
    printed(sheet,s,3,'divider_line','aluminium',rect(m-.021,m-.018,1.020,1.105))
    letters(sheet,3*PRINT,s+1.040,.074,[('c',m+.021,.033),('i',m+.052,.011),('t',m+.080,.028),('y',m+.119,.050)],'navy','C','city')
    printed(sheet,s,3,'small_type','print_stone',rect(m-.190,m+.190,.928,.932))
    printed(sheet,s,3,'small_type','print_stone',rect(m-.025,m+.025,.888,.896))
    printed(sheet,s,3,'shield','shield',[(m-.145,.803),(m-.125,.822),(m-.125,.852),(m-.165,.852),(m-.165,.822)])
    printed(sheet,s,3,'triangle','iron',[(m-.125,.722),(m-.065,.722),(m-.095,.764)])
    printed(sheet,s,3,'diamond','print_rose',[(m+.110,.718),(m+.134,.742),(m+.110,.766),(m+.086,.742)])
    printed(sheet,s,3,'small_type','print_stone',rect(m-.165,m-.025,.690,.699))
    printed(sheet,s,3,'small_type','print_stone',rect(m+.050,m+.170,.690,.699))
    sheet.hang(o,wall)
    legend(o,'UNIVERSITY OF MICHIGAN',wall,m,s+.985,.350,.015,'navy',turn)
    legend(o,'ECONOLITE',wall,m+.035,s+.829,.300,.031,'navy_band',turn)


def back(o, s, turn):
    """Photo print: a tower above a crossroads at night."""
    wall = (-DEPTH/2,0,0),(-1,0,0)
    half = WIDTH/2-.004
    sheet = Sheet()
    printed(sheet,s,0,'print_sky','shop_blue',rect(-half,half,1.150,EAVES-.004))
    printed(sheet,s,0,'print_night','navy',rect(-half,half,.004,1.150))
    printed(sheet,s,1,'print_tower','print_stone',[(-.040,.870),(.050,.870),(.130,1.440),(-.120,1.440)])
    for i in range(13):
        z = .905+.040*i
        w = .040+.085*(z-.87)/.57
        printed(sheet,s,2,'print_floor','print_glass',rect(.005-w,.005+w,z,z+.012))
    # Kerbs and stop lines of the crossroads, and the four approach roads.
    lines = ((-.310,.440),(-.030,.735)),((-.030,.735),(.225,.560)),((.225,.560),(.000,.285)),((.000,.285),(-.310,.440)), \
            ((-.540,.920),(-.200,.560)),((-.420,.930),(-.120,.640)),((.080,.690),(.280,.900)),((.150,.620),(.420,.850)), \
            ((-.300,.440),(-.420,.300)),((.100,.400),(.330,.210))
    for a,b in lines:
        printed(sheet,s,1,'print_line','print_pale',strip(a,b,.007))
    printed(sheet,s,1,'print_corner','print_pale',[(.215,.640),(.300,.710),(.310,.600),(.545,.430),(.545,.400),(.270,.520)])
    printed(sheet,s,1,'print_block','shop_blue',[(.370,.700),(.540,.860),(.540,.620),(.440,.580)])
    for u,z in ((-.190,.780),(-.250,.655),(.050,.700),(.250,.395)):
        for r in (.066,.048):
            printed(sheet,s,2,'print_ring','divider_yellow',circle(u,z,r),[circle(u,z,r-.0025)])
        printed(sheet,s,2,'print_car','print_pale',rect(u-.022,u+.022,z-.013,z+.013))
    for u,z,r in ((-.410,1.150,.080),(-.150,1.150,.062),(.095,1.150,.062),(.335,1.145,.062)):
        printed(sheet,s,2,'icon_ring','white',circle(u,z,r),[circle(u,z,r-.010)])
        printed(sheet,s,2,'icon','white',rect(u-.42*r,u+.42*r,z-.30*r,z+.18*r))
    printed(sheet,s,1,'badge','white',[(-.360,1.640),(-.315,1.685),(-.315,1.758),(-.408,1.758),(-.408,1.685)],[circle(-.361,1.705,.030)])
    letters(sheet,PRINT,s+1.675,.070,[(c,u,w) for c,u,w in zip('ECONOLITE',(-.270,-.199,-.117,-.032,.053,.132,.178,.224,.284),
            (.055,.071,.077,.073,.077,.060,.017,.063,.055))],'white','EM','maker')
    sheet.hang(o,wall)
    x0 = wall[0][0]-.001
    # Printed edge of the roof above.
    roof = Sheet()
    printed(roof,s,0,'print_sky','shop_blue',rect(-half,half,EAVES+.003,BACK-.004))
    roof.hang(o,((-DEPTH/2-.002,0,0),(-1,0,0)))
    for words,u,z,width,height,mat in (('Group, Inc.',-.130,1.647,.345,.045,'white'),
            ('Are You Ready for the',-.125,1.450,.790,.080,'divider_yellow'),('Connected Vehicle Future?',-.050,1.360,.940,.075,'divider_yellow'),
            ('The Driving / Public',-.410,1.010,.215,.075,'divider_yellow'),('Data-Rich / Vehicle / Detection',-.150,1.020,.135,.085,'divider_yellow'),
            ('CV-Ready / ATC Traffic / Controllers',.095,1.020,.155,.085,'divider_yellow'),('Cloud / Systems / for the TMC',.335,1.028,.165,.080,'divider_yellow'),
            ("We've got you covered.",-.050,.232,.700,.062,'divider_yellow')):
        legend(o,words,((x0,0,0),(-1,0,0)),u,s+z,width,height,mat,turn)


def blue_cabinets():
    for (x,y,az,sill),row in zip(site['blue_cabinets'],site['blue_cabinet_details'],strict=True):
        o = Instance('blue_cabinet',base((x,y)),direction(az))
        s = sill-o.start.z
        turn = leaned(row['slope'])
        shell(o,s,row['base'],'wrap')
        front(o,s,turn)
        for side in '+-':
            n = 1 if side=='+' else -1
            sheet = Sheet()
            band(sheet,s,DEPTH/2,.705,1.080)
            sheet.hang(o,((0,n*WIDTH/2,0),(0,n,0)))
            if side in row['notices']:
                notice(o,s,side,turn,row.get('notice_shift',{}).get(side))
        back(o,s,turn)
        fit(o,s,row['fittings'])
        o.obj['variant'] = 'wrapped_controller'
        o.finish(turn)
