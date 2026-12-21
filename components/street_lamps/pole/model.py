"""Street lamps / pole. Dimensions in metres."""
from parts import Instance, base, direction, site
from components.street_lamps.arm.model import arm
from components.street_lamps.luminaire.model import luminaire


def lamps():
    for x,y,az in site['street_lamps']:
        o = Instance('lamp','street_lamp/pole',base((x,y)),direction(az))
        o.post('foot','concrete',0,0,-.16,.246,.284,n=24)
        o.box('plate','iron',(0,0,.262),(.293,.293,.032))
        o.box('shoe','slate',(0,0,.34),(.259,.259,.132))
        for dx in (-.116,.116):
            for dy in (-.116,.116):
                o.post('anchor','metal',dx,dy,.277,.324,.016,n=6)
        o.post('pole','iron',0,0,.39,9.32,.107,.058,12)
        o.post('collar','slate',0,0,.392,.456,.119,.108,16)
        o.post('cap','iron',0,0,9.319,9.354,.065,.061)
        o.box('handhole','slate',(.097,0,1.1),(.023,.097,.211))
        for z in (1.02,1.18):
            o.rod('screw','zinc',(.107,0,z),(.113,0,z),.006,n=6)
        arm(o)
        luminaire(o)
        if [x,y] in site['instrumented_lamps']:
            o.post('conduit','metal',-.096,0,1.5,7.33,.014)
            for h in (1.62,1.96,3.2,5,7.31):
                o.post('strap','metal',0,0,h,h+.023,.115-.005*h)
            o.box('enclosure','zinc',(-.115,0,1.79),(.182,.316,.431),path='misc')
            o.box('bracket','metal',(0,0,7.32),(.14,.78,.046),path='misc')
            for s in (-1,1):
                o.box('camera','trim',(0,.315*s,7.4),(.22,.118,.12),path='misc')
                o.rod('lens','iron',(.11,.315*s,7.4),(.147,.315*s,7.4),.047,path='misc')
        o.finish()
