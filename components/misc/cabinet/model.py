"""Traffic controllers and the east service rack. Local +X faces the door."""
from math import cos, pi, sin
from mathutils import Matrix
from components.traffic_signs.panel.model import fillet, panel
from mcity.blender.parts import Instance, base, direction, site
from .crossing import crossing_cabinet
from .shell import fit, leaned, shell, smooth


def rack(o,s):
    """Supply of the east yard: a dry transformer and a board of tread plate with a switch and sockets, on one slab.
    Heights count from the top of the slab, s above the ground. Measured in both drives."""
    o.obj['variant'] = 'service_rack'
    z = lambda h: s+h
    o.box('pad','concrete',(0,0,s-.25),(1.816,2.116,.5))
    # Transformer: louvred front below a flat lid, open at the feet.
    x0,x1,y0,y1 = .218,.855,-.125,.445
    x,y,w,d = (x0+x1)/2,(y0+y1)/2,x1-x0,y1-y0
    o.box('transformer','zinc',(x,y,z(.490)),(w,d,.820))
    for a in (x0+.012,x1-.012):
        for b in (y0+.012,y1-.012):
            o.box('transformer_foot','zinc',(a,b,z(.040)),(.024,.024,.080))
    o.box('transformer_lid','zinc',(x,y-.006,z(.905)),(w+.018,d+.030,.022))
    o.box('louvre_field','slate',(x,y0-.002,z(.790)),(w-.040,.004,.128))
    for i in range(5):
        o.box('louvre','zinc',(x,y0-.010,z(.732+.029*i)),(w-.030,.024,.008),Matrix.Rotation(.5,3,'X'))
    o.box('maker_plate','divider_yellow',(x,y0-.001,z(.662)),(.318,.002,.050))
    text = o.text('SQUARE D',(x,y0-.003,z(.662)),.040,'iron')
    text.rotation_euler = (pi/2,0,0)
    o.box('notice','trim',(x,y0-.001,z(.575)),(.190,.002,.110))
    o.box('notice','trim',(x-.010,y0-.001,z(.500)),(.105,.002,.040))
    for q in (.42,.60):
        o.post('stub','trim',x0+q*w,y0+.10,s-.01,z(.085),.021,n=14)
    # Board on two slotted channels.
    o.box('board','metal',(-.400,.215,z(1.248)),(1.022,.008,1.240))
    for a in (-.797,.064):
        o.box('strut','steel',(a,.242,z(.934)),(.041,.041,1.868))
    for h in (.612,1.130,1.840):
        o.box('rail','steel',(-.400,.283,z(h)),(1.000,.041,.041))
    # Tall enclosure with a turning handle, and the switch beside it.
    o.box('enclosure','trim',(-.566,.141,z(1.496)),(.534,.132,.696))
    o.box('enclosure_door','trim',(-.566,.068,z(1.496)),(.530,.016,.690))
    o.rod('door_handle','metal',(-.766,.062,z(1.500)),(-.766,.035,z(1.500)),.017,n=14)
    o.box('door_handle','metal',(-.761,.034,z(1.455)),(.020,.012,.095))
    o.box('switch','aluminium',(-.040,.160,z(1.621)),(.210,.100,.470))
    outline = fillet([(-.112,1.500),(.025,1.500),(.025,1.810),(-.112,1.810)],.022)
    panel(o,'switch_cover','aluminium',-.110,s,outline,depth=.032,rotation=Matrix.Rotation(-pi/2,3,'Z'))
    o.box('switch_label','iron',(-.040,.077,z(1.715)),(.080,.002,.022))
    o.box('switch_label','trim',(-.040,.077,z(1.650)),(.080,.002,.070))
    o.beam('switch_lever','iron',(.072,.150,z(1.720)),(.082,.120,z(1.820)),.018,.014)
    # Sockets under grey covers.
    for a,h,w,t in ((-.498,1.051,.134,.150),(-.498,.888,.134,.150),(-.498,.729,.134,.150),(-.242,.930,.139,.155),(-.242,.693,.139,.155),(-.627,.975,.087,.125)):
        o.box('socket','cast_alloy',(a,.180,z(h)),(w*.8,.062,t*.8))
        o.box('socket_cover','cast_alloy',(a,.140,z(h+.006)),(w,.030,t))
    # Conduits from the slab.
    for a,b,top,r in ((-.397,.184,1.150,.024),(-.129,.175,1.390,.024),(.013,.186,1.390,.022)):
        o.post('conduit','trim',a,b,s-.02,z(top),r,n=18)
    o.tube('duct','slate',[(-.329,.500,s-.02),(-.329,.500,z(.240)),(-.325,.450,z(.560)),(-.325,.385,z(.840)),(-.325,.360,z(1.060))],.041,20)
    o.post('duct_collar','trim',-.329,.500,s-.02,z(.250),.052,n=24)
    o.box('rear_box','aluminium',(-.249,.360,z(1.355)),(.672,.232,.610))
    # Black supply cable, coiled on the board and led to the slab.
    ring = [(-.865+.055*cos(k*pi/9),.170-.006*(k%5),z(.955)+.150*sin(k*pi/9)) for k in range(55)]
    o.tube('cable','wire',ring,.010,8)
    o.tube('cable','wire',smooth([(-.820,.160,z(.980)),(-.800,.120,z(.700)),(-.840,.060,z(.350)),(-.800,-.060,z(.030)),(-.640,-.220,z(.010)),
                                  (-.480,-.160,z(.010)),(-.560,-.040,z(.010)),(-.720,-.120,z(.012)),(-.930,-.260,z(.010))]),.009,8)
    o.smooth |= {'cable','duct','conduit','duct_collar'}


def controller(o,row):
    """Bare controller cabinet. Its sill, the top of the concrete base, was measured in MAP height. slope: how much the base
    rises towards the door and towards +Y, in metres per metre; the cabinet leans with it."""
    s = row['sill']-o.start.z
    shell(o,s,row.get('base',(.071,.024,.053,.053)))
    fit(o,s,row.get('fittings',()))
    o.obj['variant'] = 'controller'
    return leaned(row['slope']) if 'slope' in row else None


def cabinets():
    for i,(x,y,*extra) in enumerate(site['cabinets'],1):
        if extra:
            crossing_cabinet(x,y,extra[0])
            continue
        row = site['controllers'][str(i)]
        o = Instance('cabinet',base((x,y)),direction(row['face']))
        if i==8:
            turn = rack(o,row['sill']-o.start.z)
        else:
            turn = controller(o,row)
        o.finish(turn)
