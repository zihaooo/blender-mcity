"""Buildings / facade. Dimensions in metres."""
from parts import Instance, Vector, angle, base, cos, ground, np, pi, sin


def facade(a,b,h,style):
    if style == 'historic':
        a,b = b,a
    length = (Vector(a)-Vector(b)).length
    origin = (Vector(a)+Vector(b))/2
    o = Instance('facade','building',base(origin),angle(a,b))
    o.obj['style'] = style
    tall = style=='historic'
    n = max(1,round(length/(4.86 if tall else 6.3)))
    width = length/n
    for i in range(n):
        x = (i+.5)*width-length/2
        z = ground(*(Vector(a).lerp(Vector(b),(i+.5)/n)))-o.start.z
        color = {'plain':'metal','west':['slate','siding','store','ochre','slate','metal'][i%6],
                 'east':['brick','store','brick','siding','siding','store'][i%6],
                 'historic':['store','siding','trim','store','plinth','store'][i%6]}[style]
        o.box('wall',color,(x,.06,z+h/2-.11),(width,.17,h+.22))
        o.box('cap','trim',(x,.05,z+h),(width+.012,.28,.1))
        for dx in (-width*.47,width*.47):
            o.box('upright','metal',(x+dx,.21,z+h*.5),(.09,.13,h))
            o.beam('brace','metal',(x+dx,.22,z+h*.77),(x+dx,1.6,z+.02),.082)
        if style=='plain':
            for rib in np.arange(-width/2,width/2,.24):
                o.box('rib','zinc',(x+rib,-.04,z+h/2),(.036,.03,h-.12))
            continue
        o.box('plinth','plinth',(x,-.042,z+.24),(width,.05,.38))
        for floor in range(2 if tall else 1):
            for j in range(3):
                door = j==1 and floor==0
                if style=='east':
                    door=j==2
                u = x+(j-1)*width*.302
                w = .96 if door else width*(.205 if floor else .25)
                top = z+2.34+floor*3
                height = 2.18 if door else 1.51
                v = top-height*.5
                o.box('trim','trim',(u,-.06,v),(w+.16,.09,height+.15))
                o.box('glazing','window',(u,-.115,v),(w,.045,height))
                o.box('sill','plinth',(u,-.165,top-height-.056),(w+.173,.156,.087))
                for dx in (-w/2,w/2):
                    o.box('jamb','slate',(u+dx,-.142,v),(.047,.068,height+.08))
                if not floor and style=='west' and not door:
                    o.box('display_strip','vermilion',(u,-.175,top-height+.182),(w-.04,.012,.23))
                if floor and i%3!=1:
                    # Arched second-storey transoms across the historic frontage.
                    for k in range(12):
                        def arch(t):
                            return u+.49*w*cos(t),-.165,top-.31+.335*sin(t)
                        o.beam('arch','trim',arch(k*pi/12),arch((k+1)*pi/12),.059)
                    o.box('keystone','plinth',(u,-.175,top+.034),(.106,.13,.182))
                if door:
                    o.box('kick_plate','slate',(u,-.158,top-height+.129),(w,.02,.248))
                    o.box('transom','metal',(u,-.151,top-.287),(w,.04,.05))
                    o.box('pull','zinc',(u+.35,-.172,z+1.11),(.035,.062,.31))
                else:
                    o.box('mullion','slate',(u,-.146,v),(.038,.04,height))
                    o.box('transom','slate',(u,-.15,top-.38),(w,.045,.036))
        if tall or (style=='west' and i%2==0):
            o.box('fascia','navy' if tall else 'vermilion',(x,-.105,z+2.73),
                  (width*(.91 if tall else .46),.15,.39))
            if tall:
                for side in (-1,1):
                    o.box('pilaster','plinth',(x+side*width*.455,-.209,z+.372),(.235,.211,.663))
                for j in range(2):
                    o.box('belt','trim',(x,-.195,z+2.495+j*.454),(width,.054,.044))
        if tall:
            o.box('cornice','trim',(x,-.12,z+3.17),(width,.35,.13))
            for j in range(13):
                o.box('dentil','trim',(x+width*((j+.5)/13-.5),-.097,z+h-.128),(.123,.173,.164))
            o.box('entablature','plinth',(x,-.117,z+3.034),(width,.227,.062))
            o.box('column','trim',(x-width*.47,-.11,z+h/2),(.15,.22,h))
        if style=='east':
            o.box('parapet','brick',(x,-.065,z+h-.293),(width,.094,.516))
            for j in range(3):
                o.box('course','oxide',(x,-.117,z+h-.118-j*.158),(width,.015,.021))
        if style=='west':
            for j in range(4):
                o.box('course','slate',(x,-.081,z+.132+j*.109),(width,.071,.029))
    o.finish()
