"""Double-sided solar pedestrian crossing. Metres, MAP bearings clockwise from north.

Plate and bracket heights are measured separately. Each clamp rotates about the
same mast. Keep the ink in the reader's coordinate frame on *both* faces.
"""
from math import cos, sin, pi, radians
from parts import Instance, Matrix, Vector, direction, site
from components.traffic_signs.panel.model import INK, board, diamond, disc, panel, rectangle

from .graphics import ARROW

POST = 'traffic_sign/post'
YELLOW = 'crossing_yellow'


def mount(o, z, x, side):
    o.box('saddle', 'aluminium', (side*(x+.048)/2,0,z), (x-.048,.079,.052), path=POST)
    o.rod('rivet', 'zinc', (side*x,0,z), (side*(x+.008),0,z), .010, n=16, path=POST)


def walker(o, z, s):
    # W11-2 silhouette. Control points in mm from the centre of the rectified
    # diamond. Head, bend of the knee, open arm and tapered wrist stay separate.
    body = [(-228,67),(-110,141),(-63,253),(-53,274),(-34,284),(-11,282),
            (15,272),(183,174),(187,162),(182,21),(158,26),(144,147),
            (87,165),(106,49),(99,-22),(169,-333),(130,-358),(37,-71),
            (-28,-146),(-102,-341),(-158,-321),(-93,-107),(-14,19),
            (-48,111),(-94,79),(-211,49)]
    x = diamond(o,z,YELLOW,.9144,s,.071)
    disc(o,x,-.042,z+.355,.048,'sign_ink',s)
    panel(o,'pedestrian','sign_ink',x,z,[(u*.001,v*.001) for u,v in body],s)
    for dz in (-.457,.457):
        mount(o,z+dz,.071,s)


def arrow(o, z, hand, s):
    # W16-7P. Reverse only the arrow for drivers approaching from the far side.
    # scripts/fit_arrow.py. Both directions share the same print adjustment.
    outline = [(1.025*u+6,v-17) for u,v in ARROW]
    x = board(o,z,.9144,.4572,YELLOW,s,.086,.0127,.01905,.044)
    panel(o,'diagonal_arrow','sign_ink',x,z,[(-s*hand*u*.001,v*.001) for u,v in outline],s)
    for dz in (-.19,.19):
        mount(o,z+dz,.086,s)


def beacon(o, z):
    # Two rectangular arrays per face, with individual recessed optics. No emission.
    for s in (-1,1):
        o.box('bar_clamp','zinc',(s*.058,0,z),(.028,.08,.091),path=POST)
        panel(o,'rrfb_case','sign_ink',.068,z,rectangle(.610,.111,.011),s,.060)
        o.box('visor','iron',(s*.109,0,z+.055),(.098,.61,.006))
        for end in (-1,1):
            y = end*.202
            o.box('gasket','rubber',(s*.13,y,z),(.005,.153,.079))
            o.box('window','amber_dark',(s*.134,y,z),(.004,.138,.061))
            for j in range(4):
                for k in (-1,1):
                    center = (y+(j-1.5)*.032,z+.014*k)
                    o.rod('reflector','metal',(s*.136,*center),(s*.139,*center),.0125,n=16)
                    o.rod('unlit_optic','led_off',(s*.139,*center),(s*.142,*center),.010,n=16)


def mast(o):
    o.post('foundation','concrete',0,0,-.17,0,.319,.316,n=48,path=POST)
    # Cast stepped flange, fluted transition and neck. One continuous profile.
    profile = [(0,.228),(.037,.228),(.046,.217),(.051,.192),(.060,.190),
               (.073,.206),(.091,.205),(.105,.182),(.120,.148),(.145,.118),
               (.172,.099),(.308,.086),(.321,.092),(.349,.091),(.361,.073),(.393,.065)]
    n = 16
    verts = [(r*cos(2*pi*i/n),r*sin(2*pi*i/n),h) for h,r in profile for i in range(n)]
    last = len(verts)-n
    faces = [tuple(reversed(range(n))),tuple(range(last,last+n))]
    for k in range(0,last,n):
        for i in range(n):
            a,b = k+i,k+(i+1)%n
            faces.append((a,b,b+n,a+n))
    o.add('pedestal','cast_alloy',verts,faces,POST)
    for a in [pi/4+i*pi/2 for i in range(4)]:
        o.post('stud','metal',.202*cos(a),.202*sin(a),.04,.06,.013,n=6,path=POST)
    o.post('shaft','cast_alloy',0,0,.387,4.899,.05715,n=36,path=POST)
    for z in (.366,4.87,4.944):
        o.post('collar','metal',0,0,z,z+.018,.074,n=32,path=POST)
    o.post('socket','cast_alloy',0,0,4.884,5.014,.067,n=32,path=POST)
    o.finish()


def solar(o):
    # Positive tilt pitches the cells toward the south-facing side of the cap.
    rot = Matrix.Rotation(radians(46),3,'Y')
    def piece(label, material, pos, size):
        p = Vector((-.026,0,5.142))+rot @ Vector(pos)
        o.box(label,material,p,size,rot,POST)
    o.box('clevis','metal',(0,0,5.016),(.11,.114,.096),path=POST)
    piece('battery','aluminium',(0,0,-.052),(.306,.306,.08))
    piece('frame','cast_alloy',(0,0,.009),(.393,.345,.042))
    piece('pv_cells','navy',(0,0,.032),(.362,.312,.005))
    for i in range(-2,3):
        piece('busbar','zinc',(0,i*.052,.035),(.36,.002,.001))
    piece('divider','metal',(0,0,.035),(.002,.312,.001))
    for s in (-1,1):
        piece('rail','metal',(0,s*.134,-.096),(.286,.013,.014))
        piece('end_cap','cast_alloy',(s*.169,0,-.024),(.021,.328,.046))


def button(o):
    # The button faces the approaching pedestrian. The tiny legend is unresolved.
    o.box('button_saddle','zinc',(.07,0,1.184),(.041,.092,.391),path=POST)
    panel(o,'button_back','metal',.086,1.289,rectangle(.195,.39,.02),depth=.018)
    panel(o,'instruction','trim',.104,1.289,rectangle(.183,.378,.014))
    panel(o,'outline','iron',.104+INK,1.289,rectangle(.173,.367,.012),
          holes=[rectangle(.163,.357,.01)])
    for z in (1.213,1.309,1.406):
        o.box('rule','iron',(.105,0,z),(.001,.169,.004))
    o.rod('button_body','gold',(.065,0,1.022),(.144,0,1.022),.049,n=32)
    o.rod('push','metal',(.144,0,1.022),(.162,0,1.022),.027,n=32)


def solar_crossings():
    for x,y,az,hand,cfg in site['solar_crossings']:
        z = cfg['base_z']
        o = Instance('solar_crossing','traffic_sign/warning',(x,y,z),direction(az))
        # Small measured lean from the base-to-socket line in MAP coordinates.
        axis = Vector((*cfg['lean'],4.96)).normalized()
        tilt = Vector((0,0,1)).rotation_difference(axis).to_matrix()
        o.obj.rotation_euler = (tilt @ Matrix.Rotation(direction(az),3,'Z')).to_euler()
        o.obj['variant'] = 'rrfb_with_module' if cfg['radio'] else 'rrfb'
        def clamp(bearing):
            o.finish(Matrix.Rotation(radians(az-bearing),3,'Z'))
        mast(o)
        solar(o)
        clamp(cfg['solar_deg'])
        button(o)
        clamp(cfg['button_deg'])
        high, low = cfg['walker_z']-z, cfg['arrow_z']-z
        for i,s in enumerate((1,-1)):
            walker(o,high,s)
            clamp(az if s>0 else cfg['rear_axis'])
            arrow(o,low,hand,s)
            clamp(cfg['arrow_deg'][i])
        beacon(o,(high+low)/2-.199)
        clamp(cfg['bar_deg'])
        if cfg['radio']:
            # Visible only on the eastern mast (g03204/5 and g03179/0).
            o.box('module_bracket','metal',(.074,0,4.035),(.046,.086,.343),path=POST)
            o.box('module','aluminium',(.127,0,4.035),(.073,.151,.33),path='misc')
            o.box('module_cover','zinc',(.17,0,4.035),(.025,.133,.244),path='misc')
            for h in (3.90,4.17):
                o.post('strap','metal',0,0,h,h+.02,.062,n=24,path=POST)
            clamp(101)

