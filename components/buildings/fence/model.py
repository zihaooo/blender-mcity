"""Screened perimeter fence. The chain-link pattern is deferred."""
from parts import Vector,site
from components.roads.surface.sweep import run


def fences():
    for pts in site['fences']:
        o,samples,_=run('fence','building',pts,2.54)
        z=Vector((0,0,1))
        for p in samples:
            o.rod('post','metal',p-.15*z,p+2.51*z,.049)
            o.rod('cap','zinc',p+2.51*z,p+2.55*z,.054,.031)
        for p,q in zip(samples,samples[1:]):
            o.beam('screen','fence',p+1.22*z,q+1.22*z,.012,2.35)
            for h in (.074,2.43):
                o.rod('rail','metal',p+h*z,q+h*z,.028)
        o.finish()
