"""Vegetation / tree. Dimensions in metres."""
from parts import Instance, base, np, pi
from components.backgrounds.tree_line.model import bands


def foliage():
    import json
    from parts import ROOT
    plan = json.loads((ROOT/'work/foliage.json').read_text())
    trees(plan)
    bands(plan)


def crown(o,x,y,z,w,h,mat,n=10):
    rings = [(-.96,.17),(-.64,.78),(-.16,1),(.36,.94),(.78,.63),(.99,.14)]
    v = []
    for j,(a,r) in enumerate(rings):
        for i in range(n):
            t = 2*pi*i/n+j*.16
            v.append((x+w*r*np.cos(t),y+w*r*np.sin(t),z+h*a))
    f = []
    for j in range(len(rings)-1):
        for i in range(n):
            a,b = j*n+i,j*n+(i+1)%n
            f.extend([(a,b,a+n),(b,b+n,a+n)])
    f.extend([tuple(range(n-1,-1,-1)),tuple(range(len(v)-n,len(v)))])
    o.add('canopy',mat,v,f)


def trees(plan):
    for x,y,h in plan['trees']:
        o = Instance('tree','vegetation/tree',base((x,y)))
        o.post('trunk','bark',0,0,-.22,h*.63,.132,.065)
        for i in range(3):
            t = i*2*pi/3
            u,v = .14*h*np.cos(t),.14*h*np.sin(t)
            o.rod('branch','bark',(0,0,h*.34),(u,v,h*.6),.045,.025)
            crown(o,u,v,h*.63,.241*h,.263*h,'hedge' if i==2 else 'leaf')
        crown(o,0,0,h*.79,.235*h,.23*h,'leaf')
        o.finish()
