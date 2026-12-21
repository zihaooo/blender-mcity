"""Misc / cabinet. Dimensions in metres."""
from parts import Instance, Matrix, base, site
from .crossing import crossing_cabinet


def cabinets():
    for x,y,*extra in site['cabinets']:
        if extra:
            crossing_cabinet(x,y,extra[0])
            continue
        o = Instance('cabinet','misc',base((x,y)))
        o.box('pad','concrete',(0,0,.053),(.92,.77,.27))
        o.box('case','zinc',(0,0,.888),(.737,.587,1.406))
        o.box('lid','metal',(0,0,1.621),(.78,.634,.063))
        o.box('door','aluminium',(0,-.303,.9),(.68,.043,1.321))
        o.box('handle','iron',(.242,-.338,.905),(.034,.04,.165))
        for i in range(6):
            o.box('vent','steel',(-.12,-.33,1.307+i*.033),(.278,.013,.012))
        for h in (.37,.902,1.445):
            o.post('hinge','steel',-.339,-.321,h-.058,h+.058,.012)
        o.box('door_seal','iron',(0,-.299,.902),(.702,.009,1.35))
        o.box('lock','metal',(.242,-.329,.904),(.081,.013,.222))
        o.box('hood','zinc',(-.12,-.349,1.514),(.313,.061,.025),Matrix.Rotation(.24,3,'X'))
        for x0 in (-.305,.305):
            for y0 in (-.227,.227):
                o.post('anchor','metal',x0,y0,.125,.203,.02,n=6)
        o.finish()
