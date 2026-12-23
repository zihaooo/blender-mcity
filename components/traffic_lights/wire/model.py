"""Traffic lights / wire. Dimensions in metres."""
from parts import Instance, Vector, cos, np, pi, sin


WIRE = 'traffic_light/wire'


def spans(supports,poles,position,top,heights,used):
    for k,l,ids in supports['spans']:
        a,b = poles[k].copy(),poles[l].copy()
        a.z,b.z,rise = supports['cables'][k+'--'+l]
        for key,z in ((k,a.z),(l,b.z)):
            heights[key] = max(heights[key],z+.92)
        o = Instance('span',WIRE,a)
        def sag(t):
            pt = a.lerp(b,t)
            pt.z -= 4*t*(1-t)*rise
            return pt
        points = [o.local(sag(t)) for t in np.linspace(0,1,41)]
        for p,q in zip(points,points[1:]):
            o.rod('messenger','wire',p,q,.015,n=8)
        axis=(b-a).normalized()
        up=Vector((0,0,1))
        for side,pt in [(1,a),(-1,b)]:
            p=o.local(pt)
            o.rod('terminal','zinc',p,p+axis*(side*.23),.03)
            ring=[p+axis*(side*(.41+.241*cos(t)))-up*(.32+.32*sin(t))
                  for t in np.linspace(0,2*pi,25)]
            for start,end in zip(ring,ring[1:]):
                o.rod('service_loop','wire',start,end,.012,n=7)
        if k=='cluster_w':
            # Opposing CROSSWALK STOP ON RED plates on the beacon span.
            for side,t in [(1,.243),(-1,.692)]:
                p=o.local(sag(t))
                path='traffic_sign/regulatory'
                o.post('clip','metal',p.x,p.y,p.z-.265,p.z+.04,.019)
                o.box('back','gold',p-up*.572,(.637,.214,.763),path=path)
                o.box('plate','white',p-up*.572+Vector((0,side*.113,0)),(.582,.014,.711),path=path)
                o.box("rule","iron",p+Vector((0,side*.122,-.363)),(.575,.003,.01),path=path)
                for text,h,size in [('CROSSWALK',.293,.078),('STOP',.454,.168),('ON RED',.617,.11)]:
                    word=o.text(text,p+Vector((0,side*.122,-h)),size,'iron',path)
                    word.rotation_euler.z=pi if side>0 else 0
                o.rod('roundel','vermilion',p+Vector((0,side*.122,-.799)),
                      p+Vector((0,side*.126,-.799)),.081,n=24,path=path)
        for i in ids:
            t = np.clip((position[i]-a).dot(b-a)/(b-a).length_squared,0,1)
            p=o.local(sag(t))
            o.post('clevis','zinc',p.x,p.y,p.z-.065,p.z+.041,.042)
            # Service loop visible beside the suspension clamp.
            ring=[p+(.142+.145*cos(k))*axis+(-.15+.145*sin(k))*up for k in np.linspace(0,2*pi,21)]
            for start,end in zip(ring,ring[1:]):
                o.rod('loop','wire',start,end,.008,n=6)
            o.rod('hanger','metal',o.local(sag(t)),o.local(top[i]),.024)
        o.finish()
        used.extend(ids)
