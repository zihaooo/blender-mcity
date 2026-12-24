"""Misc / planter. Dimensions in metres."""
from components.street_lamps.pole.foundation import grade
from mcity.blender.parts import Instance, base, np, pi, site

FOOT, RIM, HIGH, WALL = .342, .524, .83, .056     # radii and height, fitted to the outlines in both drives


def pot(o, z, n=48):
    """Smooth tapered pot with a thick flat rim. The soil lies below the rim."""
    slope = (RIM-FOOT)/HIGH
    rings = [(FOOT,0),(RIM,HIGH),(RIM-WALL,HIGH),(RIM-WALL-.09*slope,HIGH-.09)]
    turn = [2*pi*i/n for i in range(n)]
    verts = [(r*np.cos(t),r*np.sin(t),z+h) for r,h in rings for t in turn]
    sides = [(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for k in range(len(rings)-1) for i in range(n)]
    o.add('pot','slate',verts,sides+[tuple(range(n))[::-1],tuple(range((len(rings)-1)*n,len(rings)*n))])


def planters():
    for x,y in site['planters']:
        o = Instance('planter',base((x,y)))
        z = grade(o)
        pot(o,z)
        o.post('soil','soil',0,0,z+HIGH-.1,z+HIGH-.05,.445,.452,40)
        for j in range(28):
            t=2.4*j
            radius=.079*np.sqrt(j)
            a,b=radius*np.cos(t),radius*np.sin(t)
            tip=z+.91+.31*(1-radius/.44)
            o.rod('leaves','hedge',(a*.78,b*.78,z+HIGH-.06),(a,b,tip),.106,.05,7,'vegetation/shrub')
            o.post('flowers',['gold','vermilion','trim'][j%3],a,b,tip,tip+.058,.063,.044,7,'vegetation/shrub')
        o.finish()
