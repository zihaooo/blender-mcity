"""Small cabinets: two at the ends of the signalized pedestrian path and one beside the north signals."""
from mcity.blender.parts import Instance, direction, ground


def crossing_cabinet(x,y,cfg):
    z = ground(x,y)
    o = Instance('cabinet',(x,y,z),direction(cfg['face']))
    w,d,h = (cfg[k] for k in ('width','depth','height'))
    start = cfg['sill']-z
    # How far the concrete reaches past the body at back, front, -Y and +Y.
    back,front,left,right = cfg.get('slab',(.155,.155,.24,.24))
    o.box('slab','concrete',((front-back)/2,(right-left)/2,start-.25),(d+back+front,w+left+right,.5))
    o.box('housing','aluminium',(0,0,start+h/2-.029),(d-.015,w-.022,h-.062))
    o.box('cap','aluminium',(0,0,start+h-.048),(d+.02,w+.025,.096))
    o.box('drip','metal',(0,0,start+h-.099),(d+.012,w+.014,.009))
    if 'arrow' in cfg:
        # Reflective arrow on the back.
        y,z = cfg['arrow']
        for a,b in (((0,0),(.205,0)),((.205,0),(.130,.052)),((.205,0),(.130,-.052))):
            o.beam('arrow','trim',(-d/2+.0070,y-a[0],z-o.start.z+a[1]),(-d/2+.0070,y-b[0],z-o.start.z+b[1]),.002,.014)
    face = d/2
    if cfg['door']:
        o.obj['variant'] = 'crossing_vented'
        o.box('seal','rubber',(face,0,start+.622),(.016,w-.031,1.086))
        o.box('door','zinc',(face+.016,0,start+.622),(.025,w-.046,1.08))
        for side in (-1,1):
            for i in range(8):
                o.box('vent','aluminium',(face+.036,.12*side,start+.211+.027*i),(.022,.093,.014))
        o.box('access','aluminium',(face+.042,0,start+.919),(.049,.339,.161))
        o.box('lock','iron',(face+.071,-.132,start+.919),(.014,.027,.054))
        o.rod('pivot','metal',(face+.028,-.259,start+.603),(face+.079,-.259,start+.603),.033)
        o.post('handle','iron',face+.079,-.259,start+.443,start+.607,.012)
    else:
        o.obj['variant'] = 'crossing_strapped'
        o.box('strap','cast_alloy',(face,0,start+.651),(.022,.123,1.294))
        for h0 in (start+.045,start+h-.072):
            o.box('hasp','zinc',(face+.025,0,h0),(.052,.144,.102))
            for s in (-1,1):
                o.rod('bolt','metal',(face+.051,.05*s,h0),(face+.066,.05*s,h0),.009,n=6)
    o.finish()
