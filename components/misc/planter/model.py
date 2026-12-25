"""Misc / planter. Dimensions in metres."""
from components.street_lamps.pole.foundation import grade
from mcity.blender.parts import Instance, base, np, pi, site

HIGH, WALL = .909, .056
SIDE = (.333,.391,.452,.493,.513)     # radii at equal steps from foot to rim, fitted to the outlines at g3631/2, g4175/2, g4997/2


def pot(o, z, n=48):
    """Pot with curved sides and a thick flat rim. The soil lies below the rim."""
    curve = np.polyfit(np.linspace(0,1,5),SIDE,3)
    rim = SIDE[-1]
    rings = [(float(np.polyval(curve,t)),t*HIGH) for t in np.linspace(0,1,9)]+[(rim-WALL,HIGH),(rim-WALL-.004,HIGH-.09)]
    turn = [2*pi*i/n for i in range(n)]
    verts = [(r*np.cos(t),r*np.sin(t),z+h) for r,h in rings for t in turn]
    sides = [(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for k in range(len(rings)-1) for i in range(n)]
    o.add('pot','slate',verts,sides+[tuple(range(n))[::-1],tuple(range((len(rings)-1)*n,len(rings)*n))])


def planters():
    for x,y in site['planters']:
        o = Instance('planter',base((x,y)))
        z = grade(o)
        pot(o,z)
        o.post('soil','soil',0,0,z+HIGH-.1,z+HIGH-.05,.45,.452,40)
        for j in range(28):
            t=2.4*j
            radius=.079*np.sqrt(j)
            a,b=radius*np.cos(t),radius*np.sin(t)
            tip=z+HIGH+.05+.25*(1-radius/.44)
            o.rod('leaves','hedge',(a*.78,b*.78,z+HIGH-.06),(a,b,tip),.106,.05,7,'vegetation/shrub')
            o.post('flowers',['gold','vermilion','trim'][j%3],a,b,tip,tip+.058,.063,.044,7,'vegetation/shrub')
        o.finish()
