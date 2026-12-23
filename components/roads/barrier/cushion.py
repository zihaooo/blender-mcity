"""Short and long corrugated crash cushions at the highway divider ends."""
from math import cos, pi, sin
from parts import Instance, Matrix, Vector, angle, base, site
from components.roads.surface.sweep import sweep
from components.traffic_signs.panel.model import panel


def cushion(o,length,nose,bays):
    # The rear diaphragm is fixed to the end of the concrete segment.
    d = length-nose
    rail = Vector((1,0,0))
    left = Vector((0,1,0))
    o.beam('runner','iron',(.01,0,.042),(d+.05,0,.042),.161,.081)
    for i in range(bays+1):
        x = .091+(d-.091)*i/bays
        o.box('diaphragm','zinc',(x,0,.483),(.048,.552,.573))
        o.box('shoe','metal',(x,0,.103),(.087,.611,.066))
        for s in (-1,1):
            y = s*.241
            o.beam('strut','metal',(x,y,.126),(x,y,.772),.058,.052)
            o.box('anchor','zinc',(x,s*.283,.019),(.114,.135,.03))
            o.post('nut','iron',x,s*.317,.034,.049,.014,n=6)
    # Four corrugations. Successive overlapping bays slide along the runner.
    section = [(.276,.19)]
    for i in range(4):
        section.extend((r,.19+.145*(i+t)) for r,t in
                       ((.278,.16),(.317,.39),(.317,.61),(.278,.84),(.276,1)))
    profile = section+[(u-.004,h) for u,h in reversed(section)]
    for s in (-1,1):
        for i in range(bays):
            a,b = d*i/bays,d*(i+1)/bays
            off = .006*(i%2)
            sweep(o,'fender','zinc',[(s*(u+off),h) for u,h in profile],
                  [rail*(a+.009),rail*(b+.023)],[left,left])
            o.beam('upper_rail','metal',(a+.01,s*.249,.762),(b,s*.249,.762),.033,.034)
            for j in range(1,4):
                z = .19+.145*j
                o.box('guide','metal',((a+b)/2,s*.281,z),(.49,.008,.036))
                for x in (a+.141,b-.105):
                    o.rod('pin','aluminium',(x,s*.276,z),(x,s*.305,z),.015,n=8)
    wrap(o,length,d,nose>1)


def wrap(o,length,d,long):
    """Open-ended folded sheet. Corrugations die out before the two corners."""
    low,high = (.266,.788) if long else (.146,.802)
    lip = .013
    r = .119 if long else .153
    width = .294 if long else .306
    last = length-r
    # Each row is a fraction of a corrugation, protrusion into the
    # adjacent bay, and outward displacement of the sheet.
    if long:
        pitch = (high-low)/3
        fold = [(0,0,0),(.19,0,0),(.42,.113,0),(.58,.113,0),(.81,0,0)]
        count = 3
    else:
        pitch = (high-low)/4
        fold = [(0,.0,0),(.14,.0,0),(.34,.005,.034),(.42,.005,.038),
                (.58,.005,.038),(.66,.005,.034),(.86,0,0)]
        count = 4
    sections = [(low+(i+t)*pitch,extension,depth) for i in range(count)
                for t,extension,depth in fold]+[(high,0,0)]
    # Parameterize both quadrants with an explicit transverse front span.
    # This keeps the sheet thickness even at the curved corners.
    def course(z,extension,depth,inset):
        side = [(d-extension,-width-depth+inset,z),
                (d+.175,-width-depth+inset,z),
                (d+.259,-width-depth*.74+inset,z),
                (d+.334,-width+inset,z)]
        side += [(last+(r-inset)*sin(a),-width+r-(r-inset)*cos(a),z)
                 for a in (pi*j/32 for j in range(17))]
        return side+[(x,-y,h) for x,y,h in reversed(side)]
    verts,faces = [],[]
    # Perimeter of the vertical section, then connect neighboring rows.
    for inset,rows in ((0,sections),(lip,reversed(sections))):
        for row in rows:
            path = course(*row,inset)
            verts.extend(path)
    n = len(path)
    for lo in range(0,len(verts),n):
        hi = (lo+n)%len(verts)
        for j in range(n-1):
            faces.append((lo+j,lo+j+1,hi+j+1,hi+j))
    # Close the two cut edges between the outer and inner skin.
    for j in (0,n-1):
        m = len(sections)
        for i in range(m-1):
            a,b = i*n+j,(2*m-i-1)*n+j
            face = (a,a+n,b-n,b)
            faces.append(face if j==0 else face[::-1])
    o.add('nose','yellow',verts,faces)
    for s in (-1,1):
        for z in ((.36,.511,.666) if long else (.318,.642)):
            x = d+.109 if long else d+.142
            y = s*width
            o.rod('washer','zinc',(x,y,z),(x,y+s*.004,z),.024,n=16)
            o.rod('fastener','metal',(x,y,z),(x,y+s*.014,z),.018,n=6)
        o.box('top_return','yellow',((d+last)/2,s*(width-.012),high-.005),
              (last-d,.024,.01))
        if long:
            o.box('tab','yellow',(last-.068,s*(width-.029),high-.017),(.123,.057,.019))
            # The printed emblem reads to the right from *either* side.
            for outline in [[(.36,.476),(.327,.367),(.739,.422),(.756,.438),
                             (.748,.455),(.646,.504),(.651,.476)],
                            [(.365,.491),(.374,.513),(.587,.513),(.626,.491)],
                            [(.378,.528),(.409,.607),(.579,.528)]]:
                panel(o,'graphic','sign_ink',width+.001,0,
                      [(-s*(d+.542)+x-.542,z+.035) for x,z in outline],
                      side=s,rotation=Matrix.Rotation(pi/2,3,'Z'))
            o.beam('brace','zinc',(d-.146,s*.263,.029),(d+.016,s*.263,.245),.042,.033)
    if long:
        profile = [(d-.01,.071),(length-.13,.173),(length-.088,.21),
                   (length-.088,low+.026),(d-.01,low+.026)]
        panel(o,'nose_support','iron',-.242,0,[(-x,z) for x,z in profile],
              depth=.484,rotation=Matrix.Rotation(pi/2,3,'Z'))
    else:
        o.box('tray','metal',((d+last)/2,0,low+.012),(last-d,.541,.018))


def cushions():
    for start,end,nose,bays in site['crash_cushions']:
        xyz = base(start)
        o = Instance('impact_cushion','road/barrier',xyz,angle(start,end))
        o.obj['variant'] = f'{bays}_bay'
        delta = base(end)-xyz
        length = delta.xy.length
        cushion(o,length,nose,bays)
        # Follow the grade along the divider.
        for verts,_ in o.parts.values():
            verts[:] = [(x,y,z+delta.z*x/length) for x,y,z in verts]
        o.finish()
