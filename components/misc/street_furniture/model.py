"""Furniture along the two return walls of the town streets."""
from components.traffic_signs.panel.model import panel
from parts import Matrix, Instance, base, cos, direction, pi, sin, site


def bench(o):
    for i in range(6):
        o.box('slat','iron',(0,.181-i*.072,.396),(1.195,.058,.026))
    for i in range(5):
        o.box('back','iron',(0,-.207-.015*i,.448+.059*i),(1.195,.025,.047))
    for x in (-.558,.558):
        for y in (-.19,.19):
            o.post('leg','iron',x,y,0,.545,.018)
            o.post('shoe','iron',x,y,-.009,.014,.032,n=16)
        o.rod('arm','iron',(x,-.192,.545),(x,.199,.545),.019)
        o.rod('spine','iron',(x,-.19,.375),(x,-.275,.718),.021)
        o.box('tie','iron',(x,0,.37),(.039,.451,.039))


def bin(o):
    # Pierced lower basket and a suspended, conical recycling hopper.
    # Roll the pierced blanks around their own axes, including hole walls.
    def wrap(label,r,h,base,tiles,offset,holes):
        pitch = 2*pi*r/tiles
        key = o.path,label,'iron'
        for i in range(tiles):
            verts,_ = o.parts[key]
            start = len(verts)
            corners = [(u*pitch/2,v*h/2) for u,v in ((1,1),(-1,1),(-1,-1),(1,-1))]
            panel(o,label,'iron',r,base+h/2,corners,depth=.003,holes=holes)
            def roll(x,y,z):
                a = (i+offset)*2*pi/tiles+y/r
                return x*cos(a),x*sin(a),z
            verts[start:] = [roll(*v) for v in verts[start:]]

    # Nine tapered rays per fan. Stagger alternate courses by half a pitch.
    slots = []
    for j in range(-4,5):
        slots.append([(r*sin(.235*j+d),r*cos(.235*j+d)-.032)
                      for r,d in ((.018,-.073),(.063,-.073),(.063,.073),(.018,.073))])
    # The lower rim, ten rows of slots and upper rim fill the 0.78 m
    # basket. The narrow opening under the funnel is visible from both sides.
    for row in range(10):
        wrap('basket',.281,.069,.079+.069*row,13,.5*(row%2),slots)
    o.post('floor','iron',0,0,.055,.08,.281,n=52)
    for z in (.052,.764,.925,1.190):
        ring(o,z)
    opening = [(.05*cos(j*pi/16),.058+.05*sin(j*pi/16)) for j in range(32)]
    for j in range(12):
        angle = j*pi/6
        # Four round apertures directly below the lid.
        half = .285*.26795
        outline = [(-half,-.133),(half,-.133),(half,.133),(-half,.133)]
        panel(o,'hopper','iron',.279,1.068,outline,depth=.006,
              rotation=Matrix.Rotation(angle,3,'Z'),holes=[opening] if j%3==0 else [])
    o.post('funnel','iron',0,0,.868,.932,.108,.282,n=48)
    for j in range(4):
        a = pi/4+j*pi/2
        rot = Matrix.Rotation(a,3,'Z')
        o.box('upright','iron',(.295*cos(a),.295*sin(a),.603),(.025,.03,1.208),rot)
        o.post('shoe','iron',.295*cos(a),.295*sin(a),-.004,.023,.022,n=16)
    for lo,hi,r,s in ((1.207,1.235,.327,.327),(1.235,1.248,.327,.233),
                      (1.248,1.264,.233,.202),(1.264,1.272,.202,.098),(1.272,1.288,.098,.046)):
        o.post('lid','iron',0,0,lo,hi,r,s,n=52)


def ring(o,z):
    for j in range(52):
        a,b = 2*pi*j/52,2*pi*(j+1)/52
        o.beam('rim','iron',(.286*cos(a),.286*sin(a),z+.012),
               (.286*cos(b),.286*sin(b),z+.012),.018,.024)


def furniture():
    for x,y,az,kind in site['furniture']:
        o=Instance(kind,'misc',base((x,y),.127),direction(az)-pi/2)
        if kind=='bench':
            bench(o)
        elif kind=='bin':
            bin(o)
        elif kind=='rack':
            for x0 in (-.441,.441):
                o.post('tube','iron',x0,0,0,.721,.023)
                o.post('foot','iron',x0,0,0,.024,.081)
            for z in (.078,.708):
                o.rod('rail','iron',(-.441,0,z),(.441,0,z),.022)
        elif kind=='dispenser':
            o.box('case','green_dark',(0,0,.503),(.491,.448,1.006))
            o.box('lid','slate',(0,0,1.028),(.506,.463,.055))
            o.box('door','iron',(0,.229,.643),(.411,.014,.614))
            o.box('display','trim',(0,.239,.164),(.377,.012,.191))
            o.box('handle','metal',(0,.257,.858),(.173,.046,.053))
        elif kind=='chair':
            for a in (-1,1):
                for b in (-1,1):
                    o.rod('leg','aluminium',(a*.239,b*.227,0),(a*.183,b*.178,.46),.014)
                o.post('back','aluminium',a*.199,-.185,.44,.864,.014)
            for j in range(5):
                o.box('seat','metal',(0,.163-j*.08,.459),(.415,.069,.018))
            for z in (.668,.772,.846):
                o.rod('rail','aluminium',(-.19,-.185,z),(.19,-.185,z),.023)
        elif kind=='table':
            o.post('top','aluminium',0,0,.718,.751,.383,n=32)
            o.post('stem','metal',0,0,.037,.727,.043)
            for dx,dy in ((0,.341),(.341,0)):
                o.rod('base','metal',(-dx,-dy,.03),(dx,dy,.03),.026)
        else:
            raise ValueError(kind)
        if kind in ('dispenser','rack'):
            for verts,_ in o.parts.values():
                verts[:] = [(u,v,w*(.91 if kind=='dispenser' else .97)) for u,v,w in verts]
        o.finish()
