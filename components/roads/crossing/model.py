"""Roads / crossing. Dimensions in metres."""
from parts import Instance, Vector, base, cos, direction, np, pi, sin, site
from components.traffic_signs.other.model import crossbuck

ARM = -.38   # raised gate arm beside the mast


def crossing():
    for x,y,az in site['crossing_signals']:
        o = Instance('crossing_signal','road/crossing',base((x,y)),direction(az))
        o.box('plinth','concrete',(0,0,-.041),(.45,.45,.19))
        o.box('foot','zinc',(0,0,.08),(.419,.419,.052))
        o.post('socket','metal',0,0,.106,.461,.122,.098,n=24)
        for s in (-1,1):
            for t in (-1,1):
                o.post('anchor','zinc',s*.166,t*.166,.106,.14,.024,n=6)
                o.beam('brace','metal',(s*.162,t*.101,.116),
                       (s*.078,t*.064,.407),.017,.045)
        o.box('junction','zinc',(0,-.131,.298),(.231,.142,.263))
        o.box('cover','metal',(0,-.207,.298),(.243,.015,.276))
        o.post('mast','zinc',0,0,.441,4.38,.068,n=24)
        o.post('finial','vermilion',0,0,4.38,4.49,.05,.03,16)
        o.rod('conduit','metal',(.13,-.12,.4),(.12,-.06,1.5),.03)
        o.box('drive','metal',(0,.2,1.76),(.44,.33,.68))
        o.box('drive_cover','zinc',(0,.37,1.76),(.38,.02,.6))
        # The counterweight arms run from the lifting bracket around the drive.
        o.box('bracket','zinc',(0,-.31,2.2),(.96,.085,.17))
        for s,low in ((-1,.8),(1,1.14)):
            path=[(s*.44,-.29,2.16),(s*.43,-.08,1.9),(s*.40,.14,1.55),(s*.39,.18,low)]
            for p,q in zip(path,path[1:]):
                o.beam('counter_arm','zinc',p,q,.05,.13)
            o.box('counterweight','metal',(s*.42,.17,low+.2),(.05,.17,.55))
        for i in range(12):
            o.box('gate','vermilion' if i%2 else 'white',(0,ARM-i*.012,2.3+(i+.5)*.405),(.05,.11,.405))
        o.beam('cradle','zinc',(-.05,0,4.0),(-.05,ARM+.05,4.3),.045)
        before={k:len(v[0]) for k,v in o.parts.items()}
        crossbuck(o,3.83)
        for key,(v,_) in o.parts.items():
            if key[0]=='traffic_sign/other':
                n=before.get(key,0)
                v[n:]=[p+Vector((.3,0,0)) for p in v[n:]]
        for z in (3.68,3.98):
            o.beam('sign_arm','zinc',(0,0,z),(.42,0,z),.04)
        for i in range(3):
            o.rod('gate_light','red_dark',(.03,ARM,2.74+i*1.59),(.10,ARM,2.74+i*1.59),.047)
        for side in (-1,1):
            y0=side*.44
            u=.25
            z=2.79
            o.rod('case','metal',(u-.203,y0,z),(u+.134,y0,z),.128,.186,32)
            o.rod('backplate','iron',(u+.127,y0,z),(u+.151,y0,z),.247,n=40)
            o.rod('ring','slate',(u+.151,y0,z),(u+.166,y0,z),.165,n=40)
            o.rod('lens','red_dark',(u+.166,y0,z),(u+.193,y0,z),.15,.139,40)
            # Rolled metal visor with the underside open to the approach.
            v=[(u+x,y0+r*cos(t),z+r*sin(t)) for t in np.linspace(-.17,pi+.17,29)
               for x,r in [(.155,.165),(.52,.165),(.52,.159),(.155,.159)]]
            f=[(3,2,1,0),(112,113,114,115)]
            for j in range(0,112,4):
                f.extend((j+i,j+(i+1)%4,j+4+(i+1)%4,j+4+i) for i in range(4))
            o.add('visor','iron',v,f)
            o.rod('drop','zinc',(u-.06,y0,z+.12),(u-.06,y0*.93,z+.26),.03)
        o.rod('support','zinc',(u-.06,-.42,z+.26),(u-.06,.42,z+.26),.033)
        o.rod('support','zinc',(0,0,z+.26),(u-.06,0,z+.26),.04)
        o.finish()
    o = Instance('track','road/crossing',base((-18.7,133.06)),-.156)
    for side in (-.7175,.7175):
        pts = []
        for dx in np.linspace(-6.1,6.2,26):
            x,y,_ = o.start+o.inv.transposed() @ Vector((dx,side,0))
            pts.append(o.local(base((x,y),-.005)))
        for p,q in zip(pts,pts[1:]):
            o.beam('rail','rail',p,q,.069,.024)
            for hand in (-1,1):
                d=Vector((0,hand*.054,-.002))
                o.beam('flangeway','iron',p+d,q+d,.037,.017)
    o.finish()
