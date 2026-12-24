"""Misc / covered unit. Dimensions in metres."""
from mcity.blender.parts import Instance, base, direction, site


def covered_unit():
    x,y,az = site['blue_cover']
    o = Instance('covered_unit',base((x,y)),direction(az))
    for side in (-1,1):
        o.box('cover','tank',(0,.245*side,.399),(.608,.521,.861))
        o.rod('fold','tank',(-.301,.245*side,.805),(.301,.245*side,.805),.264,n=10)
    o.box('strap','navy',(0,0,.52),(.632,.032,1.024))
    o.finish()
