"""Misc / bollard. Dimensions in metres."""
from parts import Instance, base, site


def bollards():
    for x,y in [(74.82,198.83),(86.5,199.7)]:
        o = Instance('bollard','misc',base((x,y)))
        o.post('boot','iron',0,0,-.049,.08,.177)
        o.post('post','yellow' if x<80 else 'white',0,0,.081,1.06,.066)
        o.post('cap','slate',0,0,1.06,1.09,.07)
        o.finish()
    o = Instance('gate_bollard','misc',base(site['gate_post']))
    o.post('post','yellow',0,0,-.14,1.86,.079)
    o.post('cap','gold',0,0,1.86,1.906,.079,.024)
    o.finish()
