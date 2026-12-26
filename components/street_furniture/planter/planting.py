"""Flowers in the town planters: canna lilies above orange marigolds, purple verbena and yellow creeping jenny. Dimensions in metres.

Each planting type of layout/placements/site.json is one set of meshes. Heights count from the rim of the pot, z = 0. The jenny grows thickest towards +X.
"""
from functools import lru_cache

from mcity.blender.parts import np, pi

SOIL = -.05                 # surface of the soil below the rim
UP = np.array([0,0,1.])


def unit(v):
    return v/np.linalg.norm(v)


class Mesh:
    """Points and faces by part and material."""
    def __init__(self):
        self.parts = {}

    def add(self, label, mat, points, faces):
        v,f = self.parts.setdefault((label,mat),([],[]))
        n = len(v)
        v.extend(np.round(p,4) for p in points)         # so that the same planting gives the same mesh in every pot
        f.extend(tuple(n+i for i in face) for face in faces)

    def tube(self, label, mat, line, r, n=6):
        line = np.array(line,float)
        rings = []
        for i,p in enumerate(line):
            t = unit(line[min(i+1,len(line)-1)]-line[max(i-1,0)])
            a = unit(np.cross(t,[.3,.95,.1]))
            b = np.cross(t,a)
            rings += [p+r*(np.cos(q)*a+np.sin(q)*b) for q in np.arange(n)*2*pi/n]
        m = len(line)
        self.add(label,mat,rings,[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(m-1) for i in range(n)]+[tuple(range(n))[::-1],tuple(range((m-1)*n,m*n))])

    def blade(self, label, mat, root, way, length, width, droop, fold, n=7):
        """Leaf or petal: a sheet that is folded along its middle and bends away from `way` towards the ground. Broad near the root, with a pointed tip."""
        way = unit(way)
        side = np.cross(way,UP)
        side = unit(side) if np.linalg.norm(side) > .05 else np.array([1.,0,0])
        out = unit(np.array([way[0],way[1],0])+1e-6)
        points = []
        for t in np.linspace(0,1,n+1):
            p = root+length*(t*way+droop*t*t*(.5*out-.6*UP))
            tangent = unit(way+2*droop*t*(.5*out-.6*UP))
            top = np.cross(side,tangent)
            w = max(width/2*1.93*t**.55*(1-t)**.8,.001)
            points += [p+side*s*w+top*abs(s)*w*fold for s in (-1,-.5,0,.5,1)]
        self.add(label,mat,points,[(5*j+i,5*j+i+1,5*j+i+6,5*j+i+5) for j in range(n) for i in range(4)])


def canna(m, spike, leaves, rng):
    """Four shoots with broad leaves. The first one carries the flower."""
    for k in range(4):
        turn = pi*k/2+rng.uniform(-.4,.4)
        foot = np.array([(.02 if k == 0 else .095)*np.cos(turn),(.02 if k == 0 else .095)*np.sin(turn),SOIL])
        high = spike-.11 if k == 0 else leaves*rng.uniform(.5,.6)
        top = np.array([*foot[:2]*1.35,high])
        m.tube('canna_stems','leaf_planter',[foot,(foot+top)/2,top],.0085)
        for j in range(4):
            a = turn+(pi*j if k == 0 else 1.9*(j%2)-.95)+rng.uniform(-.7,.7)
            z = leaves*(-.02+.16*j)
            root = foot+(top-foot)*(z-SOIL)/(high-SOIL)
            steep = rng.uniform(.45,.95)-.13*j          # tangent of the angle from upright
            length = min((leaves*rng.uniform(.88,1.06)-z)*np.hypot(1,steep),leaves*rng.uniform(.56,.70))
            m.blade('canna_leaves','leaf_planter',root,np.array([steep*np.cos(a),steep*np.sin(a),1]),length,length*rng.uniform(.50,.62),rng.uniform(.05,.30),rng.uniform(.10,.45))
        if k == 0:
            for j in range(9):                          # withered flowers below the fresh ones
                a = 2.4*j
                m.blade('canna_withered','rust',top+[.004*np.cos(a),.004*np.sin(a),.02-.012*j],np.array([np.cos(a),np.sin(a),rng.uniform(-1.6,.2)]),rng.uniform(.03,.045),.02,.4,.3,3)
            for j in range(6):
                a = 2.4*j+1
                heart = top+np.array([.026*np.cos(a),.026*np.sin(a),.012+.013*j])
                for q in range(4):
                    b = a+(q-1.5)*1.2
                    m.blade('canna_flowers','petal_cream',heart,np.array([np.cos(b),np.sin(b),rng.uniform(.1,2.2)]),rng.uniform(.045,.063),rng.uniform(.032,.044),rng.uniform(.3,1.1),rng.uniform(-.5,.6),3)


def leaflets(m, mat, centre, reach, z0, z1, count, size, rng):
    """Bushy foliage: small folded leaves round a centre, the lower ones reach further out."""
    for _ in range(count):
        a,t = rng.uniform(0,2*pi),rng.uniform(0,1)
        r = reach*np.sqrt(rng.uniform(.02,1))*(1-.45*t*t)
        p = np.array([centre[0]+r*np.cos(a),centre[1]+r*np.sin(a),z0+(z1-z0)*t])
        b = a+rng.uniform(-1.1,1.1)
        way = unit(np.array([np.cos(b),np.sin(b),rng.uniform(-.25,.9)]))
        side = unit(np.cross(way,UP))
        up = np.cross(side,way)
        l,w = size*rng.uniform(.7,1.25),size*rng.uniform(.20,.30)
        m.add('bedding_leaves',mat,[p,p+.45*l*way+w*side+.3*w*up,p+l*way-.12*l*UP,p+.45*l*way-w*side+.3*w*up],[(0,1,2,3)])


def marigold(m, centre, rng, heads):
    """Bushy plant with a few ruffled round flowers."""
    height = rng.uniform(.085,.135)
    leaflets(m,'leaf_planter',centre,.115,SOIL,height-.005,125,.050,rng)
    turn = rng.uniform(0,2*pi)
    for k in range(heads):
        a = turn+2*pi*k/heads+rng.uniform(-.4,.4)
        r = rng.uniform(.02,.085)
        p = np.array([centre[0]+r*np.cos(a),centre[1]+r*np.sin(a),height+rng.uniform(-.03,.02)])
        size = rng.uniform(.017,.025)
        tilt = np.array([.35*np.cos(a),.35*np.sin(a)])
        points,n = [],10
        for share,h in ((.3,-.45),(1.,0),(.84,.55),(.45,.95)):
            for i in range(n):
                q = 2*pi*(i+.5*share)/n
                rr = size*share*(1+(.15 if i%2 else -.15)*(share > .35)+rng.uniform(-.06,.06))
                x,y = rr*np.cos(q),rr*np.sin(q)
                points.append(p+[x,y,size*(h+(.13 if i%2 else -.13)*(share > .35))-tilt@[x,y]])
        m.add('marigold_heads','petal_orange',points,[tuple(range(n))[::-1],tuple(range(3*n,4*n))]+[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(3) for i in range(n)])


def verbena(m, centre, rng, heads):
    """Low plant with domes of small five-petalled flowers, some of them with pale edges."""
    height = rng.uniform(.045,.085)
    leaflets(m,'leaf_planter',centre,.105,SOIL,height,85,.044,rng)
    turn = rng.uniform(0,2*pi)
    for k in range(heads):
        a = turn+2*pi*k/heads
        c = np.array([centre[0]+.05*np.cos(a),centre[1]+.05*np.sin(a),height+rng.uniform(-.02,.015)])
        size,pale = rng.uniform(.034,.046),rng.uniform() < .35
        for j in range(13):
            t,q = np.arccos(1-.8*(j+.5)/13),2.4*j
            normal = np.array([np.sin(t)*np.cos(q),np.sin(t)*np.sin(q),np.cos(t)])
            u = unit(np.cross(normal,[.2,.9,.3]))
            v = np.cross(normal,u)
            p = c+size*normal*[1,1,.75]
            ring = [p+.0115*s*(np.cos(b)*u+np.sin(b)*v)+.003*(s > .7)*normal for s,b in zip((1,.62)*5,np.arange(10)*pi/5+rng.uniform(0,1))]
            m.add('verbena_flowers','petal_cream' if pale and j%3 == 0 else 'petal_purple',[p,*ring],[(0,(2*i+9)%10+1,2*i+1,2*i+2) for i in range(5)])


def jenny(m, share, rng):
    """Yellow creeping shoots with small round leaves, heaped along the rim on one side. A few reach over it."""
    for k in range(round(60*share)):
        a = rng.normal(0,.8) if rng.uniform() < .8 else rng.uniform(0,2*pi)
        over = k%6 == 0
        r,z = (.44,-.012) if over else (.445-.12*rng.uniform()**1.8,SOIL+rng.uniform(.005,.045))
        way = rng.choice([-1,1])*rng.uniform(.6,1.2)
        for i in range(13):
            t = i/12
            q,rr = a+way*t*.11/.42,r+(.066*t if over else rng.uniform(-.012,.012))
            zz = z+(.020*min(1.,2*t) if over else rng.uniform(-.006,.010))
            normal = np.array([rng.normal(0,.6),rng.normal(0,.6),1])
            jenny_leaf(m,np.array([rr*np.cos(q),rr*np.sin(q),zz])+rng.uniform(-.003,.003,3),rng.uniform(.006,.0095),normal)


def jenny_leaf(m, p, r, normal):
    normal = unit(normal)
    u = unit(np.cross(normal,[.31,.9,.2]))
    v = np.cross(normal,u)
    m.add('jenny_leaves','leaf_planter_yellow',[p+r*(np.cos(q)*u+np.sin(q)*v) for q in np.arange(6)*pi/3],[tuple(range(6))])


@lru_cache(None)
def planting(name, seed, spike, leaves, marigolds, verbenas, creeping):
    """Parts of one planting type: {(label, material): (points, faces)}."""
    m,rng = Mesh(),np.random.default_rng(seed)
    if spike:
        canna(m,spike,leaves,rng)
    count = marigolds+verbenas
    low = {round((i+.5)*count/verbenas) for i in range(verbenas)} if verbenas else set()       # the verbena stands evenly between the marigolds
    for i in range(count):
        a = 2*pi*i/count+rng.uniform(-.12,.12)
        purple = i in low
        r = (.36 if purple else (.22,.33)[i%2])+rng.uniform(-.03,.03) if spike else (.36,.12,.27)[i%3]+rng.uniform(-.03,.03)
        (verbena if purple else marigold)(m,(r*np.cos(a),r*np.sin(a)),rng,3 if purple else int(rng.integers(3,6)))
    jenny(m,creeping,rng)
    return m.parts


@lru_cache(None)
def boxwood():
    """Clipped ball of small leaves in the tall pot, .25 m high."""
    m,rng = Mesh(),np.random.default_rng(6)
    for reach,low,high,count in ((.180,.002,.165,1500),(.125,.10,.235,700)):
        leaflets(m,'leaf',(0,0),reach,low,high,count,.024,rng)
    return m.parts
