"""Buildings / test frame. Dimensions in metres."""
from parts import Instance, Vector, angle, base, np, site


def frames():
    for a,b in site['frames']:
        o = Instance('test_frame','building',base(a),angle(a,b))
        length = (Vector(a)-Vector(b)).length
        for x in (0,length):
            o.post('column','steel',x,0,-.4,6.7,.15)
        o.rod('crossarm','wood',(0,0,6.24),(length,0,6.24),.131,n=16)
        for x in np.linspace(.28,length-.28,10):
            o.post('pin','iron',x,0,6.24,6.61,.019)
            for dz in (0,.044,.088):
                o.post('insulator','slate',x,0,6.464+dz,6.49+dz,.062,.043)
        if a==site['frames'][0][0]:
            c,d=site['frames'][1]
            for frac in (.08,.16,.32,.46,.52,.67,.75,.93):
                start=Vector((length*frac,0,6.606))
                end=o.local(base(Vector(c).lerp(Vector(d),frac),6.606))
                points=[start.lerp(end,t)-Vector((0,0,1.25*t*(1-t))) for t in np.linspace(0,1,13)]
                for p,q in zip(points,points[1:]):
                    o.rod('wire','iron',p,q,.01,n=6)
        o.finish()
