"""Traffic signs / channelizer. Dimensions in metres."""
from parts import Instance, base, site


def channelizers():
    for i,xy in enumerate(site['cones']):
        o = Instance('cone','traffic_sign/channelizer',base(xy))
        # Cone on the highway gore is plain, the smaller cone by the fallen stand has one band.
        small = i==1
        height=.4572 if small else .7112
        o.obj['variant']='short' if small else 'plain' if i==0 else 'two_band'
        w=.274 if small else .36
        o.box('base','orange' if i==0 else 'rubber',(0,0,.016),(w,w,.032))
        def radius(z):
            return .024+(.083 if small else .115)*(1-z/height)
        o.post('foot','orange',0,0,.032,.068,radius(0)+.016,radius(.068),32)
        o.post('shell','orange',0,0,.068,height,radius(.068),.024,32)
        o.post('opening','iron',0,0,height,height+.0005,.017,n=20)
        bands=[(.195,.322)] if small else [] if i==0 else [(.3175,.4191),(.4699,.6223)]
        for lo,hi in bands:
            o.post('reflector','white',0,0,lo,hi,radius(lo)+.001,radius(hi)+.001,32)
        o.finish()
    for i,xy in enumerate(site['drums']):
        o=Instance('drum','traffic_sign/channelizer',base(xy))
        o.post('base','rubber',0,0,-.013,.034,.393,.393,40)
        o.post('rim','rubber',0,0,.034,.066,.393,.348,40)
        o.post('foot','orange',0,0,.065,.116,.298,.266,40)
        o.post('body','orange',0,0,.116,.906,.266,.2286,40)
        for j in range(4):
            lo=.207+j*.173
            r=.266-.0374*(lo-.116)/.79
            o.post('band','white' if j%2==0 else 'orange',0,0,lo,lo+.1524,r+.002,r-.0052,40)
            o.post('bead','orange',0,0,lo-.012,lo-.003,r+.004,r+.005,40)
        o.post('lid','orange',0,0,.906,.94,.231,.18,40)
        for s in (-1,1):
            o.post('grip','orange',s*.072,0,.936,1.008,.018,n=12)
        o.rod('handle','orange',(-.077,0,1.007),(.077,0,1.007),.018)
        if i==1:
            # Taller closed-top trailer drum at the north pad (g2432, camera 2).
            o.obj['variant']='tall'
            for verts,_ in o.parts.values():
                verts[:]=[(u*1.094,v*1.094,w*1.068) for u,v,w in verts]
        o.finish()
    for xy in site['crash_barrels']:
        o=Instance('impact_barrel','traffic_sign/channelizer',base(xy))
        o.post('shell','yellow',0,0,-.012,.86,.344,.394,n=40)
        for h,r in [(.036,.355),(.803,.397)]:
            o.post('rib','gold',0,0,h,h+.029,r,n=40)
        o.post('lid','rubber',0,0,.86,.912,.405,.393,n=40)
        o.post('lid','rubber',0,0,.912,.988,.393,.087,n=40)
        o.post('bung','iron',0,0,.988,1.009,.075,n=20)
        o.finish()
    for xy in site['ballast']:
        o = Instance('sandbag','traffic_sign/channelizer',base(xy))
        o.post('bag','orange',0,0,0,.15,.139,.147,n=8)
        o.post('bag','orange',0,0,.15,.38,.147,.038,n=8)
        o.post('tie','iron',0,0,.38,.41,.046)
        o.post('knot','orange',0,0,.406,.474,.044,.079,n=8)
        o.finish()
