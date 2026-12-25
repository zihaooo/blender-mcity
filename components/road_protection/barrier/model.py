"""32 inch New Jersey profile with 3 and 13 inch breaks and separate joints."""
from mcity.blender.parts import Vector,np,site,source
from components.road_protection.crash_cushion.cushion import cushions
from components.shared.sweep import run,sweep


def barriers():
    cushions()
    for index,pts in enumerate(site['barriers'],1):
        spec = site['barrier_profiles'].get(str(index),{})
        o,samples,sides=run('barrier',pts,spec.get('unit_m',3.048))
        o.obj['source']=source()
        half=[(12,-1),(12,3),(5,13),(3,31.55),(2.55,32)]
        profile=[(x*.0254,z*.0254) for x,z in half+[(-x,z) for x,z in half[::-1]]]
        if 'section' in spec:       # cast wall with a plain batter, half widths in metres
            profile=[(x,z) for x,z in spec['section']+[[-x,z] for x,z in spec['section'][::-1]]]
        if 'top_z' in spec:
            # MAP height of the top against the northing. The lawn behind the wall does not set its height.
            north,tops = zip(*spec['top_z'])
            for p in samples:
                p.z = float(np.interp((o.obj.matrix_basis@p).y,north,tops))-32*.0254-o.start.z
        for j,(a,b,u,v) in enumerate(zip(samples,samples[1:],sides,sides[1:])):
            gap=spec.get('joint_m',.01)*.5*(b-a).normalized()
            if 'tops' in spec:
                # Two short freestanding units beside the north pad. Top
                # edges triangulated from g02486/2, g02233/2 and g02246/2.
                a = a+gap if j else a
                b = b-gap if j+2<len(samples) else b
                dh = sum(spec['tops'][j:j+2])*.5-32*.0254
                section = [(x,z+dh if z>.34 else z) for x,z in profile]
            else:
                a,b,section = a+gap,b-gap,profile
            sweep(o,'concrete','concrete',section,[a,b],[u,v])
            tie=spec.get('tie_m',.104)
            for t in (.2,.8):
                p=a.lerp(b,t)+Vector((0,0,.574))
                n=u.lerp(v,t).normalized()
                o.rod('form_tie','slate',p-tie*n,p+tie*n,.016)
        o.finish()
