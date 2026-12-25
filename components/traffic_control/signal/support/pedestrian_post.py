"""Aluminium post with a pedestrian head and a push button near the timber pole at (73.9, 195.3). Dimensions in metres."""
from components.shared.panel.model import panel, rectangle
from components.traffic_control.signal.head.pedestrian import TALL, pedestrian
from components.traffic_control.signal.support import cast_base
from mcity.blender.parts import Instance, Matrix, Vector, direction, pi, site
from .framing import GAP, frame


def pedestrian_post():
    """Aluminium post on an octagonal cast base, with one 16 in pedestrian head and a push button."""
    row = site['pedestrian_post']
    (x,y,seat),bearing = row['foot'],row['bearing']
    pole,face = 'traffic_control/signal/support','traffic_control/signal/head'
    o = Instance('pedestrian_post',(x,y,seat),direction(bearing))
    x,y,wide = row['slab']
    centre = o.local((x,y,seat))
    cast_base.slab(o,0,centre.x,centre.y,wide,.45)
    z = cast_base.octagon(o,0,row['turn']*pi/180-direction(bearing))
    head = o.local(row['head'])
    o.post('shaft','aluminium',0,0,z,head.z+TALL/2+GAP-.09,.057,n=32)
    # The post leans a little; the head and the button are measured where they are.
    lean = o.inv@Vector((*row['lean'],0))
    for verts,_ in o.parts.values():
        verts[:] = [Vector(v)+lean*max(0,v[2]) for v in verts]
    # The same head, cap and arms as at the signal posts.
    pedestrian(o,head,face)
    hold = head-Vector((.083,0,0))
    rise = Vector((0,0,TALL/2-.006))
    frame(o,lambda z: lean*z+Vector((0,0,z)),lambda z: .057,[(hold+rise,hold-rise)],'iron',capped=True)
    # Button and its instruction sign, turned to the crosswalk on the north side.
    yaw = direction(8)-direction(bearing)
    turn = Matrix.Rotation(yaw,3,'Z')
    place = lambda a,b,z: turn@Vector((a,b,0))+Vector((0,0,z-seat))+lean*(z-seat)
    centre = 6.305
    board = dict(rotation=turn,origin=place(0,0,centre),path='traffic_control/sign/regulatory')
    panel(o,'button_sign','white',.066,0,rectangle(.229,.381,.022),depth=.003,**board)
    panel(o,'button_edge','iron',.069,0,rectangle(.215,.367,.018),depth=.0008,holes=[rectangle(.206,.358,.015)],**board)
    for z in (.1,-.02,-.095):
        o.box('button_rule','iron',place(.0694,0,centre+z),(.0012,.205,.006),turn,'traffic_control/sign/regulatory')
    for z,m in ((.145,'iron'),(.068,'vermilion'),(.012,'vermilion'),(-.057,'vermilion')):
        o.box('button_symbol',m,place(.0694,-.075,centre+z),(.0012,.03,.04),turn,'traffic_control/sign/regulatory')
    for z,wide in ((.155,.11),(.133,.09),(.082,.12),(.06,.11),(.024,.12),(.002,.1),(-.057,.11),(-.117,.12),(-.145,.17)):
        o.box('button_text','slate',place(.0694,.03 if z>-.1 else 0,centre+z),(.0012,wide,.009),turn,'traffic_control/sign/regulatory')
    o.rod('button','gold',place(.05,0,6.05),place(.118,0,6.05),.043,n=24)
    o.rod('button_face','metal',place(.118,0,6.05),place(.123,0,6.05),.024,n=20)
    o.finish()
