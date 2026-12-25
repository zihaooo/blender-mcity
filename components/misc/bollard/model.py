"""Misc / bollard. Dimensions in metres."""
from components.street_lamps.pole.foundation import cast_base
from mcity.blender.parts import Instance, Matrix, Vector, base, cos, direction, pi, sin, site


def bollards():
    # Plastic sleeve with a rounded top and two blue bands. The rows give the height of the top;
    # the foot runs on below the ground, so that raised lawn beside a curb does not shorten it.
    # Some stand on a round concrete footing; sleeve_footings gives the height of its top by the number of the row.
    r = .092
    for i,(x,y,top,*sticker) in enumerate(site['sleeve_bollards'],1):
        o = Instance('bollard',base((x,y)))
        z = top-o.start.z
        dome = [(z-.05+.05*sin(a),r*(.58+.42*cos(a))) for a in (i*pi/12 for i in range(7))]
        cast_base(o,'post','post_yellow',[(-.25,r),*dome])
        for drop in (.092,.272):
            o.post('band','navy_band',0,0,z-drop-.008,z-drop+.008,r+.0015,n=32)
        foot = site['sleeve_footings'].get(str(i))
        if foot:
            o.post('footing','concrete',0,0,foot-o.start.z-.35,foot-o.start.z,.22,n=32)
        for bearing in sticker:
            a = direction(bearing)
            o.box('sticker','white',((r+.001)*cos(a),(r+.001)*sin(a),z-.175),(.006,.06,.06),Matrix.Rotation(a,3,'Z'))
        o.finish()
    gate_post()


def gate_post():
    # The post stands in a square concrete slab, which lies a little above the paving and follows its slope.
    o = Instance('gate_bollard',base(site['gate_post']))
    o.post('post','yellow',0,0,-.14,1.86,.079,n=32)
    o.post('cap','gold',0,0,1.86,1.906,.079,.024,n=32)
    slab = site['gate_post_slab']
    x,y = slab['centre']
    t = .3
    up = Vector(((base((x-t,y))-base((x+t,y))).z/(2*t),(base((x,y-t))-base((x,y+t))).z/(2*t),1)).normalized()
    tilt = Vector((0,0,1)).rotation_difference(up).to_matrix() @ Matrix.Rotation(slab['turn_deg']*pi/180,3,'Z')
    o.box('slab','collar',base((x,y))-o.start+up*(slab['rise']-.06),(slab['side'],slab['side'],.12),tilt)
    o.finish()
