"""Misc / planter. Dimensions in metres."""
from components.shared.surface import grade
from components.shared.turned import turned
from mcity.blender.parts import Instance, base, np, pi, site
from .planting import SOIL, boxwood, planting

HIGH, WALL = .909, .056
SIDE = (.333,.391,.452,.493,.513)     # radii at equal steps from foot to rim, fitted to the outlines at g3631/2, g4175/2, g4997/2


def pot(o, z, n=48):
    """Pot with curved sides and a thick flat rim. The soil lies below the rim. Narrow rings along the edges of the rim let the pot be shaded round."""
    curve = np.polyfit(np.linspace(0,1,5),SIDE,3)
    rim = SIDE[-1]
    inner = rim-WALL
    rings = [(float(np.polyval(curve,t)),t*HIGH) for t in np.r_[np.linspace(0,1,9)[:-1],1-.005/HIGH]]
    rings += [(rim-.0015,HIGH-.0015),(rim-.005,HIGH),(rim-.007,HIGH),(inner+.004,HIGH),(inner+.002,HIGH),(inner,HIGH-.002),(inner,HIGH-.005),(inner-.004,HIGH-.09)]
    turn = [2*pi*i/n for i in range(n)]
    verts = [(r*np.cos(t),r*np.sin(t),z+h) for r,h in rings for t in turn]
    sides = [(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for k in range(len(rings)-1) for i in range(n)]
    o.add('pot','slate',verts,sides+[tuple(range(n))[::-1],tuple(range((len(rings)-1)*n,len(rings)*n))])
    o.smooth.add('pot')


def tall_pot(o):
    """Slim white pot with a clipped box ball, fitted to its outlines in four July views (g3715 to g3726, camera 2)."""
    high = .600
    turned(o,'tall_pot','white',[(0,.121),(.004,.125),(high-.004,.1655),(high,.1635),(high,.156),(high-.05,.152)],n=48)
    for (label,mat),(points,faces) in boxwood().items():
        o.add(label,mat,[(x,y,high+z) for x,y,z in points],faces,'vegetation/shrub')


def planters():
    for x,y,kind,turn in site['planters']:
        o = Instance('planter',base((x,y)),turn*pi/180)
        z = grade(o)
        pot(o,z)
        o.post('soil','soil',0,0,z+HIGH-.1,z+HIGH+SOIL,.45,.452,40)
        for (label,mat),(points,faces) in planting(kind,**site['plantings'][kind]).items():
            o.add(label,mat,[(px,py,z+HIGH+pz) for px,py,pz in points],faces,'vegetation/shrub')
            if label.startswith('canna'):
                o.smooth.add(label)
        o.finish()
    for x,y in site['tall_pots']:
        o = Instance('planter',base((x,y),.115))
        tall_pot(o)
        o.finish()
