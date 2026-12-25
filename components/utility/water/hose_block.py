"""Concrete block beside a hydrant. Dimensions in metres."""



def hose_block(o):
    """Concrete block beside the hydrant. The valve that rests on it belongs to the hydrant."""
    o.box('block','concrete',(0,0,.155),(.2,.21,.45))
    o.box('cap','concrete',(0,0,.4025),(.17,.18,.045))
    for z in (.12,.29):
        # Hollow cores of the block, which stands on its end.
        o.box('core','slate',(0,-.1055,z),(.12,.004,.13))
