"""Misc / boulder. Dimensions in metres."""
from mcity.blender.parts import Instance, base, site


def stones():
    for i,(x,y,r) in enumerate(site['stones']):
        o = Instance('boulder',base((x,y)),i*1.82)
        o.post('stone','boulder',0,0,-.08,r*.47,r,r*.83,n=7)
        o.post('crown','boulder',0,0,r*.47,r*.87,r*.83,r*.35,n=7)
        o.finish()
