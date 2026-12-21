"""32 inch New Jersey profile with 3 and 13 inch breaks and separate joints."""
from parts import Vector,site
from components.roads.surface.sweep import run,sweep


def barriers():
    for pts in site['barriers']:
        o,samples,sides=run('barrier','road/barrier',pts,3.048)
        half=[(12,-1),(12,3),(5,13),(3,31.55),(2.55,32)]
        profile=[(x*.0254,z*.0254) for x,z in half+[(-x,z) for x,z in half[::-1]]]
        for a,b,u,v in zip(samples,samples[1:],sides,sides[1:]):
            gap=.005*(b-a).normalized()
            sweep(o,'concrete','concrete',profile,[a+gap,b-gap],[u,v])
            for t in (.2,.8):
                p=a.lerp(b,t)+Vector((0,0,.574))
                n=u.lerp(v,t).normalized()
                o.rod('form_tie','slate',p-.104*n,p+.104*n,.016)
        o.finish()
