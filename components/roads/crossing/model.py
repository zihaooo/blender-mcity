"""Roads / crossing. Dimensions in metres."""
from parts import Instance, Vector, base, cos, direction, np, pi, sin, site
from components.traffic_signs.other.model import crossbuck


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
        o.post('mast','zinc',0,0,.441,4.29,.068,n=24)
        o.box('drive','metal',(0,.24,1.1),(.46,.48,.59))
        for i in range(12):
            o.box('gate','vermilion' if i%2 else 'white',(0,.32,1.5+i*.405),(.104,.137,.405))
        crossbuck(o,3.887)
        o.rod('axle','metal',(-.31,.32,1.22),(.31,.32,1.22),.115,n=24)
        for i in range(3):
            o.rod('gate_light','red_dark',(.053,.32,2.74+i*1.59),(.125,.32,2.74+i*1.59),.047)
        for side in (-1,1):
            y0=side*.297
            o.rod('case','metal',(-.203,y0,2.91),(.134,y0,2.91),.128,.186,32)
            o.rod('backplate','iron',(.127,y0,2.91),(.151,y0,2.91),.247,n=40)
            o.rod('ring','slate',(.151,y0,2.91),(.166,y0,2.91),.165,n=40)
            o.rod('lens','red_dark',(.166,y0,2.91),(.193,y0,2.91),.15,.139,40)
            # Rolled metal visor with the underside open to the approach.
            v=[(x,y0+r*cos(t),2.91+r*sin(t)) for t in np.linspace(-.17,pi+.17,29)
               for x,r in [(.155,.165),(.52,.165),(.52,.159),(.155,.159)]]
            f=[(3,2,1,0),(112,113,114,115)]
            for j in range(0,112,4):
                f.extend((j+i,j+(i+1)%4,j+4+(i+1)%4,j+4+i) for i in range(4))
            o.add('visor','iron',v,f)
        o.box('support','zinc',(0,0,2.91),(.08,.82,.09))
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
