"""Misc / hydrant. Dimensions in metres."""
from parts import Instance, Vector, base, cos, direction, pi, sin, site


def hydrants():
    for (x,y,h,*lean),bearing in zip(site['hydrants'],site['hydrant_nozzle_bearings'],strict=True):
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
            a=(i-1)*pi/2-direction(bearing)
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
            if i==1 and x < -30:
                # The western service outlet has an elbow and hose running
                # down to the pad. Its orientation differs from the grate.
                a0 = center+.221*axis
                b0 = center+.354*axis
                o.rod('coupling','metal',a0,b0,.074,.059,24)
                o.rod('collar','zinc',a0,a0+.035*axis,.086,n=16)
                last = b0
                for step in range(1,13):
                    t=step*pi/24
                    p=b0+.12*(sin(t)*axis+Vector((0,0,cos(t)-1)))
                    o.rod('elbow','metal',last,p,.048,n=20)
                    last=p
                o.rod('hose','iron',last,Vector((last.x,last.y,0)),.045,n=20)
        # Narrower barrel in the two pad installations, measured against
        # the reference grating. Preserve the grating itself.
        if h==0:
            for (_,label,_),(verts,_) in o.parts.items():
                if label not in ('pad','grate'):
                    verts[:]=[(u*.84,v*.84,.027+w*.891) for u,v,w in verts]
        elif not lean:
            # The walk units have a short exposed lower barrel.
            for verts,_ in o.parts.values():
                verts[:] = [(u,v,w-.082*max(0,min(1,(w-.14)/.16))) for u,v,w in verts]
        o.finish()
        if lean:
            # July g5185 and g1414 show the splitter hydrant tipped east.
            # November confirms its socket location after it was straightened.
            tilt, azimuth = (angle*pi/180 for angle in lean)
            o.obj.rotation_euler.y = tilt
            o.obj.rotation_euler.z = pi/2 - azimuth
