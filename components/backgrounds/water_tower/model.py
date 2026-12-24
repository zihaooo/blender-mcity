"""Backgrounds / water tower. Dimensions in metres."""
from mcity.blender.parts import Instance, base, site


def water_tower():
    x,y = site['water_tower']
    o = Instance('water_tower',base((x,y)))
    levels = [(o.start.z-.6,3.2),(o.start.z+3,1.9),(51,1.85),(54,2.12),(56,3.2),
              (59.5,7.24),(61.2,7.93),(65.6,7.9),(68,6.7),(69.9,4.6),(70.7,1.5),(70.94,.28)]
    for (z,r),(h,s) in zip(levels,levels[1:]):
        o.post('tank' if z>=54 else 'stem','tank',0,0,z-o.start.z,h-o.start.z,r,s,48)
    o.post('rim','trim',0,0,64-o.start.z,64.35-o.start.z,7.96,n=48)
    o.post('antenna','zinc',0,0,70-o.start.z,72.6-o.start.z,.09)
    o.finish()
