"""Misc / hydrant. Dimensions in metres."""
from parts import Instance, Vector, base, cos, pi, sin, site


def hydrants():
    for x,y,h in site['hydrants']:
        o = Instance('hydrant','misc',base((x,y),h))
        if h==0:
            o.box('pad','concrete',(0,0,-.003),(.737,.775,.059))
            o.box('grate','bronze',(0,0,.028),(.648,.693,.016))
        # Three-way hydrant, ground flange, break ring, curved bonnet and pentagonal nut.
        sections=[(-.03,.047,.159,.159),(.047,.061,.164,.149),(.061,.113,.118,.118),
                  (.113,.139,.155,.155),(.139,.482,.119,.119),(.482,.516,.125,.143),
                  (.516,.554,.158,.158),(.554,.588,.139,.139),(.588,.64,.139,.122),
                  (.64,.685,.122,.082),(.685,.706,.082,.054),(.706,.724,.057,.056)]
        for z0,z1,a,b in sections:
            o.post('bonnet' if z0>=.554 else 'barrel','vermilion',0,0,z0,z1,a,b,32)
        o.post('operating_nut','vermilion',0,0,.724,.764,.025,n=5)
        for j in range(8):
            a=j*pi/4+pi/8
            for z in (.048,.138,.552):
                o.post('stud','oxide',.143*cos(a),.143*sin(a),z,z+.017,.011,n=6)
        for i in range(3):
            a=i*pi/2
            axis=Vector((cos(a),-sin(a),0))
            tangent=Vector((sin(a),cos(a),0))
            center=Vector((0,0,.383))
            r=.092 if i==1 else .068
            for label,d,e,ra,rb in [('neck',.074,.176,1,.93),('rim',.165,.181,1.15,1.15),
                                    ('cap',.181,.219,1.04,.91),('nut',.219,.251,.36,.36)]:
                o.rod(label,'vermilion',center+d*axis,center+e*axis,r*ra,r*rb,5 if label=='nut' else 24)
            def chain(t):
                return center+(.21-.1*t)*axis+.05*tangent+Vector((0,0,-.054-.13*t-.39*t*(1-t)))
            for k in range(12):
                o.rod('chain','oxide',chain(k/12),chain((k+1)/12),.005,n=6)
        # Narrower barrel in the two pad installations, measured against
        # the reference grating. Preserve the grating itself.
        if h==0:
            for (_,label,_),(verts,_) in o.parts.items():
                if label not in ('pad','grate'):
                    verts[:]=[(u*.84,v*.84,.027+w*.891) for u,v,w in verts]
        o.finish()
