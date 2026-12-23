"""Buildings / bus stop. Dimensions in metres."""
from parts import Instance, base, site


def shelter():
    o = Instance('bus_stop','building',base(site['bus_stop']))
    for x in (-2.32,-1.17,0,1.17,2.32):
        o.box('support','iron',(x,-.92,1.23),(.068,.068,2.55))
    for x in (-2.32,2.32):
        o.box('support','iron',(x,.92,1.23),(.068,.068,2.55))
        for z in (.28,1.17,2.35):
            o.box('rail','iron',(x,0,z),(.048,1.87,.056))
    for z in (.28,1.17,2.35):
        o.box('rail','iron',(0,-.92,z),(4.7,.05,.055))
    o.box('canopy','iron',(0,0,2.54),(4.95,2.31,.155))
    for j in range(6):
        o.box('seat_slat','bronze',(0,-.64+.084*j,.512),(3.45,.072,.054))
    for j in range(4):
        o.box('backrest','bronze',(0,-.69,.673+j*.083),(3.45,.052,.062))
    for x in (-2.32,-1.17,0,1.17,2.32):
        o.box('rafter','iron',(x,0,2.43),(.058,2.22,.081))
        o.box('shoe','metal',(x,-.92,.048),(.162,.153,.096))
    for x in (-1.17,1.17):
        o.box('entry','iron',(x,.92,1.23),(.053,.053,2.46))
    for y in (-.92,.92):
        o.box('header','iron',(0,y,2.395),(4.68,.08,.107))
    # Each glass pane is a separate thin sheet, kept transparent in Stage 1.
    for x in (-1.746,-.585,.585,1.746):
        o.box('rear_glass','clear',(x,-.92,1.318),(1.096,.01,2.052))
    for x in (-2.32,2.32):
        o.box('side_glass','clear',(x,0,1.318),(.01,1.774,2.052))
    for x in (-1.38,0,1.38):
        o.box('stanchion','iron',(x,-.687,.712),(.06,.054,.462))
        o.box('bench','iron',(x,-.42,.25),(.06,.34,.5))
    for x in (-1.17,1.17):
        o.box("timetable","trim",(x,.956,1.657),(.212,.027,.373))
        for i in range(5):
            o.box("schedule","slate",(x,.972,1.76-.039*i),(.161,.004,.009))
    for x in (-1.746,1.746):
        o.box("front_glass","clear",(x,.92,1.318),(1.096,.01,2.052))
        o.box("rail","iron",(x,.92,.282),(1.133,.064,.063))
    for x in (-2.32,-1.17,1.17,2.32):
        o.box("shoe","metal",(x,.92,.048),(.155,.155,.096))
    for x in (-2.32,2.32):
        o.box("mullion","iron",(x,0,1.318),(.064,.059,2.052))
    o.box("reveal","iron",(0,0,2.422),(4.91,2.284,.045))
    o.finish()
