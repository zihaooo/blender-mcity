"""Buildings / gantry. Dimensions in metres."""
from parts import Instance, cos, ground, np, pi, sin
from components.traffic_signs.overhead.model import guide_boards


def gantry(x1,x2,y,top):
    o = Instance('gantry','building',(x1,y,top))
    span = x2-x1
    for x in (0,span):
        bottom = ground(x+x1,y)-top
        for dy in (-1.08,1.08):
            o.post('column','metal',x,dy,bottom-.18,0,.143,n=16)
            o.post('footing','concrete',x,dy,bottom-.25,bottom+.34,.32)
        for h in np.arange(-2,bottom,-2):
            o.rod('tie','steel',(x,-1.08,h),(x,1.08,h),.078)
            o.rod('truss','metal',(x,-1.08,h),(x,1.08,h+1.92),.067)
    steps = round(span/1.42)
    for x in np.linspace(0,span,steps+1):
        for h in (0,-1.93):
            o.rod('cross_member','metal',(x,-1.08,h),(x,1.08,h),.048)
    for x in (0,span):
        bottom=ground(x1+x,y)-top
        for dy in (-1.08,1.08):
            o.post('base_plate','zinc',x,dy,bottom+.34,bottom+.38,.26,n=20)
            for a in np.arange(6)*pi/3:
                o.post('anchor','metal',x+.202*cos(a),dy+.202*sin(a),bottom+.38,bottom+.435,.021,n=6)

    for k in (-1,1):
        dy = k*1.08
        for z in (0,-1.93):
            o.rod('chord','metal',(0,dy,z),(span,dy,z),.097)
        for i,x in enumerate(np.linspace(0,span,steps+1)):
            o.rod('vertical','metal',(x,dy,0),(x,dy,-1.93),.06)
            o.rod('tie','metal',(x,dy,0),(x,-dy,-1.93),.046)
            if i<steps:
                o.rod('diagonal','metal',(x,dy,-1.93*(i%2)),(x+span/steps,dy,-1.93*((i+1)%2)),.062)
    o.finish()
    guide_boards(y,top)
