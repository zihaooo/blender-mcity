"""Traffic lights / wire. Dimensions in metres."""
from parts import Instance, Vector, cos, np, pi, sin


WIRE = 'traffic_light/wire'


def spans(supports,poles,position,top,heights,used):
    for k,l,ids in supports['spans']:
        a,b = poles[k].copy(),poles[l].copy()
        rise = min(.8,(b-a).length*.025)
        a.z = b.z = max(top[i].z for i in ids)+.36+rise
        for key in (k,l):
            heights[key] = max(heights[key],a.z+.76)
        o = Instance('span',WIRE,a)
        def sag(t,lower=False):
            pt = a.lerp(b,t)
            pt.z -= 4*t*(1-t)*rise + (1.26 if lower else 0)
            return pt
        for lower in (False,True):
            points = [o.local(sag(t,lower)) for t in np.linspace(0,1,27)]
            for p,q in zip(points,points[1:]):
                o.rod('tether' if lower else 'wire','wire',p,q,.009 if lower else .017,n=7)
        for i in ids:
            t = np.clip((position[i]-a).dot(b-a)/(b-a).length_squared,0,1)
            p=o.local(sag(t))
            o.post('clevis','zinc',p.x,p.y,p.z-.065,p.z+.041,.042)
            # Service loop visible beside the suspension clamp.
            axis=(b-a).normalized()
            up=Vector((0,0,1))
            ring=[p+(.142+.145*cos(k))*axis+(-.15+.145*sin(k))*up for k in np.linspace(0,2*pi,21)]
            for start,end in zip(ring,ring[1:]):
                o.rod('loop','wire',start,end,.008,n=6)
            o.rod('hanger','metal',o.local(sag(t)),o.local(top[i]),.024)
            o.rod('clamp','metal',o.local(sag(t,True)),o.local(position[i]),.012)
        o.finish()
        used.extend(ids)
