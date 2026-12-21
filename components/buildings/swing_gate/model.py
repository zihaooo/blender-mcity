"""Buildings / swing gate. Dimensions in metres."""
from parts import Instance, angle, base, np, site


def gates():
    for a,b in site['gates']:
        o = Instance('swing_gate','building',base(a),angle(a,b))
        length = np.linalg.norm(np.subtract(a,b))
        o.post('hinge_post','metal',0,0,-.15,1.41,.073)
        for z in (.31,1.242):
            o.post('hinge','zinc',0,0,z-.063,z+.063,.092)
            o.rod('rail','metal',(0,0,z),(length,0,z),.036)
        for x in (.159,length/2,length):
            o.post('picket','metal',x,0,.31,1.24,.032)
        o.rod('brace','metal',(.159,0,.31),(length,0,1.242),.029)
        o.finish()
