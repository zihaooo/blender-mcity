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
        o.box('seal','rubber',(face-.007,0,start+.602),(.004,w-.034,1.004))
        o.box('door','aluminium',(face+.0115,0,start+.602),(.034,w-.026,1.000))
        # Louvres and the shallow box with its lock slot, read on unrolled photos of cabinets 1 and 2.
        for y in (-.085,.125):
            for i in range(9):
                o.box('vent','aluminium',(face+.036,y,start+.216+.0275*i),(.022,.090,.014))
        o.box('access','aluminium',(face+.050,.010,start+.963),(.043,.350,.161))
        o.box('lock','iron',(face+.0715,-.145,start+.955),(.004,.030,.062))
        o.rod('pivot','metal',(face+.028,-.259,start+.603),(face+.079,-.259,start+.603),.033)
        o.post('handle','metal',face+.079,-.259,start+.443,start+.607,.012)
    else:
        o.obj['variant'] = 'crossing_strapped'
        # Pale patch where a sticker or strap was, with two bolt holes at its lower end.
        x = d/2-.0075
        v = [(x+c,y,start+z) for c in (.0008,-.003) for y,z in ((-.055,.020),(.105,.020),(.055,1.205),(-.070,1.205))]
        o.add('patch','case_white',v,[(0,1,2,3),(7,6,5,4),*((i+4,(i+1)%4+4,(i+1)%4,i) for i in range(4))])
        for y in (-.020,.070):
            o.rod('hole','iron',(x,y,start+.067),(x+.0016,y,start+.067),.007,n=12)
        # Upright channel bolted to the edge of the lid; it stands 3 cm above it.
        x,low,high = d/2+.010,start+1.186,start+1.342
        o.box('bracket','cast_alloy',(x+.003,-.004,(low+high)/2),(.006,.184,high-low))
        for y in (-.096,.088):
            o.box('bracket','cast_alloy',(x+.026,y,(low+high)/2),(.052,.005,high-low))
        for y in (-.052,.044):
            o.rod('bracket_bolt','iron',(x+.006,y,start+1.212),(x+.018,y,start+1.212),.013,n=6)
            o.rod('hole','iron',(x+.005,y+.004,start+1.246),(x+.0068,y+.004,start+1.246),.007,n=12)
            o.box('hole','iron',(x+.0058,y,start+1.326),(.002,.030,.008))
    o.finish()
