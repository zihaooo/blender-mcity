"""Misc / boulder. Dimensions in metres."""
from parts import Instance, base, site


def stones():
    for i,(x,y,r) in enumerate(site['stones']):
        o = Instance('boulder','misc',base((x,y)),i*1.82)
        o.post('stone','plinth' if i%2 else 'metal',0,0,-.08,r*.47,r,r*.83,n=7)
        o.post('crown','plinth' if i%2 else 'metal',0,0,r*.47,r*.87,r*.83,r*.35,n=7)
        o.finish()
