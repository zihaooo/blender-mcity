"""Section sweeps along a grade. Offsets positive to the left of the run."""
from mathutils import Vector
from mcity.blender.parts import Instance, base, angle, np


def run(kind,points,pitch):
    o=Instance(kind,base(points[0]),angle(*points[:2]))
    samples=[]
    for a,b in zip(points,points[1:]):
        length=np.linalg.norm(np.subtract(a,b))
        intervals=max(1,round(length/pitch))
        samples.extend(o.local(base(p)) for p in np.linspace(a,b,intervals,endpoint=False))
    samples.append(o.local(base(points[-1])))
    up=Vector((0,0,1))
    normals=[up.cross(b-a).normalized() for a,b in zip(samples,samples[1:])]
    return o,samples,[(a+b)/(1+a.dot(b)) for a,b in zip(normals[:1]+normals,normals+normals[-1:])]


def sweep(o,label,mat,profile,points,normals):
    up=Vector((0,0,1))
    n=len(profile)
    if sum(a*d-b*c for (a,b),(c,d) in zip(profile,profile[1:]+profile[:1]))<0:
        profile=profile[::-1]
    v=[p+u*normal+z*up for p,normal in zip(points,normals) for u,z in profile]
    f=[tuple(range(n-1,-1,-1)),tuple(range(len(v)-n,len(v)))]
    for k in range(0,len(v)-n,n):
        for i in range(n):
            a,b=k+i,k+(i+1)%n
            f.extend([(a,b,b+n),(a,b+n,a+n)])
    o.add(label,mat,v,f)
