"""Misc / planter. Dimensions in metres."""
from parts import Instance, base, np, site


def planters():
    for x,y in site['planters']:
        o = Instance('planter','misc',base((x,y),.13))
        o.post('pot','slate',0,0,-.015,.766,.323,.515,20)
        o.post('rim','iron',0,0,.765,.815,.52,n=20)
        o.post('soil','soil',0,0,.814,.82,.49,n=20)
        o.post('foot','slate',0,0,-.019,.056,.341,.341,n=32)
        for i in range(6):
            z=.09+.108*i
            r=.326+.251*z
            o.post('rib','slate',0,0,z,z+.014,r,r+.007,n=32)
        for j in range(28):
            t=2.4*j
            radius=.079*np.sqrt(j)
            a,b=radius*np.cos(t),radius*np.sin(t)
            z=.895+.31*(1-radius/.44)
            o.rod('leaves','hedge',(a*.78,b*.78,.816),(a,b,z),.106,.05,7,'vegetation/shrub')
            o.post('flowers',['gold','vermilion','trim'][j%3],a,b,z,z+.058,.063,.044,7,'vegetation/shrub')
        o.finish()
