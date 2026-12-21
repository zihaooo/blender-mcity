"""Buildings / pavilion. Dimensions in metres."""
from parts import Instance, Matrix, base, np, site


def pavilion():
    o = Instance('pavilion','building',base(site['pavilion']),-.63)
    for k in (-1,1):
        for x in (-3.42,0,3.42):
            o.post('post','bronze',x,k*2.84,-.28,3.05,.092)
            o.beam('rafter','wood',(x,0,4.13),(x,k*3.28,2.94),.175)
        o.box('roof','slate',(0,1.64*k,3.57),(7.92,3.53,.14),Matrix.Rotation(-.348*k,3,'X'))
        o.box('rail','wood',(0,k*2.81,2.88),(7.8,.15,.22))
    for x in np.linspace(-3.67,3.67,13):
        for side in (-1,1):
            o.beam('purlin','wood',(x,0,4.082),(x,side*3.28,2.89),.068,.095)
    for side in (-1,1):
        o.box('fascia','trim',(0,3.295*side,2.94),(7.94,.081,.201))
    o.finish()
