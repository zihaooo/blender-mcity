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
    for x in (-3.42,0,3.42):
        o.box("tie","bronze",(x,0,2.97),(.153,5.8,.159))
        o.box("king_post","wood",(x,0,3.57),(.114,.112,1.082))
        for k in (-1,1):
            o.post("pier","concrete",x,k*2.84,-.21,.487,.268,n=12)
            o.beam("knee","wood",(x,k*2.84,2.26),(x,k*2.14,2.99),.117)
            if x:
                o.beam("verge","trim",(3.921*k,0,4.183),(3.921*k,3.299*(1 if x<0 else -1),2.951),.09,.164)
    o.box("ridge","metal",(0,0,4.218),(7.951,.155,.099))
    o.box("slab","concrete",(0,0,-.019),(7.86,6.36,.19))
    o.finish()
