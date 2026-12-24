"""Rusty steel sheets lying on the asphalt behind the grey house. The second one overlaps the first."""
from mcity.blender.parts import Instance, Vector, base, ground, site

THICK = .019


def steel_plates():
    first = site['steel_plates'][0][0]
    o = Instance('steel_plate',base(first))
    for k,outline in enumerate(site['steel_plates']):
        n = len(outline)
        level = [ground(*p)+THICK*k+.002 for p in outline]
        pts = [o.local(Vector((*p,z+t))) for t in (0,THICK) for p,z in zip(outline,level)]
        o.add('sheet','rust',pts,[tuple(range(n-1,-1,-1)),tuple(range(n,2*n)),*[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]])
    o.finish()
