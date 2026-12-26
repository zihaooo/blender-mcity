"""Temporary town scenery. Local -Y is the public side of every flat."""
import json
from math import radians

from components.structure.town_front.cladding import bar, sheet, trims
from mcity.blender import prints
from mcity.blender.parts import Instance, Matrix, Vector, angle, base, cos, ground, np, pi, placements, sin

layout = json.loads((placements/'facades.json').read_text())
# The layout names each tone after a real object. facade_002 has white siding with yellow casings.
EAST = {'cream':'trim','gold':'post_yellow'}
# Vertical grooves in the painted boards of facade_002, every 4 in: distance of one of them, by the end of the flat.
GROOVES = {12.3:.044,36.85:36.628}

# Sign lamp on the flats, as (distance from the wall, height above the foot).
ARM = [(0,0),(.12,0),(.2,0),(.235,.008),(.262,.028),(.285,.06),(.31,.097),(.345,.13),(.39,.148),(.43,.15),
       (.475,.138),(.515,.108),(.542,.068),(.556,.02),(.56,-.04),(.56,-.16)]
FOOT = [(0,.067),(.02,.067),(.034,.05),(.04,.02)]                       # distance, radius
SOCKET = [(-.155,.045),(-.168,.055),(-.285,.077),(-.3,.077)]            # height, radius
# Rings of the oblique shade: the point nearest to the wall, the farthest point, half the width.
SHADE = [((.483,-.3),(.637,-.3),.077),((.46,-.306),(.652,-.32),.09),((.435,-.318),(.665,-.35),.11),
         ((.413,-.337),(.675,-.4),.138),((.404,-.358),(.68,-.47),.164),((.402,-.376),(.683,-.54),.177),
         ((.41,-.39),(.683,-.603),.177)]


def tone(value,names):
    if isinstance(value,list):
        return [tone(v,names) for v in value]
    return names.get(value,value) if isinstance(value,str) else value


for part in ('openings','bands'):
    layout['east'][part] = tone(layout['east'][part],EAST)


class Front(Instance):
    """Row of flats. Some stand up to 14 cm in front of the common line: out is that of the flat being built.
    bend: (distances, offsets at the foot, offsets at the top, height of the foot, height of the top) of a flat that stands neither
    straight nor upright, all local; a positive offset lies in front of the line."""
    out = 0.
    bend = None

    def shift(self,x,z):
        if self.bend is None:
            return self.out
        at,foot,head,low,high = self.bend
        t = min(max((z-low)/(high-low),0),1)
        return self.out+(1-t)*np.interp(x,at,foot)+t*np.interp(x,at,head)

    def add(self,label,mat,verts,faces,path=None):
        super().add(label,mat,[(x,y-self.shift(x,z),z) for x,y,z in verts],faces,path)

    def box(self,label,mat,pos,size,rot=None,path=None):
        """A long bar of a bent flat gets a cross-section at every bend."""
        (x,y,z),(w,d,h) = pos,size
        inner = [] if self.bend is None or rot is not None else [u for u in self.bend[0] if x-w/2+.01<u<x+w/2-.01]
        if not inner:
            return super().box(label,mat,pos,size,rot,path)
        cuts = [x-w/2,*inner,x+w/2]
        n = 4*(len(cuts)-1)
        self.add(label,mat,[(u,y+a*d/2,z+c*h/2) for u in cuts for a,c in ((-1,-1),(1,-1),(1,1),(-1,1))],
                 [(3,2,1,0),(n,n+1,n+2,n+3),*[(j+i,j+(i+1)%4,j+(i+1)%4+4,j+i+4) for j in range(0,n,4) for i in range(4)]],path)


def brace(o,u,y,z,reach,bottom,size=(.069,.075),mat='metal'):
    """Brace from the frame, at (y, z), down to a block on the ground, with a runner between block and wall."""
    px,py,_=o.start+o.inv.transposed()@Vector((u,reach,0))
    foot=ground(px,py)-o.start.z+.062
    o.beam('runner','metal',(u,.14,bottom+.013),(u,reach+.11,foot),.082,.092)
    o.beam('brace',mat,(u,y,z),(u,reach,foot),*size)
    o.box('foot','plinth',(u,reach,foot-.072),(.196,.342,.149))
    o.rod('pivot','zinc',(u-.055,reach,foot),(u+.055,reach,foot),.02,n=6)


def rear(o,at,spec,start,end,bottom):
    """What the photos show behind the flat from start to end: rows of facades.json, rears."""
    z = lambda level: level-o.start.z
    face = spec['face']

    def pieces(rows):
        for d0,d1,*rest in rows:
            if min(d1,end)-max(d0,start)>.02:
                yield (at(max(d0,start)),at(min(d1,end)),*rest)

    def inside(ds):
        return [at(d) for d in ds if start<=d<end]

    for a,b,low,high,mat in pieces(spec['panels']):
        panel(o,'back_panel',mat,a,b,z(low),z(high),face+.006,.012)
    for a,b,level,high,mat,*behind in pieces(spec['rails']):
        near = behind[0] if behind else 0.
        panel(o,'rail',mat,a,b,z(level)-high/2,z(level)+high/2,face+near+.04,.04 if behind else .08)
    for ds,low,high,wide,mat in spec['studs']:
        for u in inside(ds):
            o.box('stud',mat,(u,face+.055,z((low+high)/2)),(wide,.09,high-low))
    for ds,low,high,wide,level,reach,mat in spec['posts']:
        for u in inside(ds):
            o.box('post',mat,(u,face+.15,z((low+high)/2)),(wide,.1,high-low))
            brace(o,u,face+.18,z(level),reach,bottom,size=(.055,.055),mat=mat)
    for a,b,level,boxes in pieces(spec['conduits']):
        o.rod('conduit','zinc',(a,face+.115,z(level)),(b,face+.115,z(level)),.012,n=8)
        for u in inside(boxes):
            o.box('junction_box','aluminium',(u,face+.13,z(level)),(.1,.06,.1))


def frame(o,x,width,bottom,top,plain):
    # Support feet follow the terrain behind the flats.
    mid=(bottom+top)/2
    height=top-bottom
    mat='metal' if plain else 'dark_ply'
    for z in (bottom+.053,top-1.021,top-.049):
        o.box('girt',mat,(x,.0785 if plain else .091,z),(width,.103 if plain else .079,.089))
    n=round(width/.61)
    for j in range(n+1):
        u=x+(.5-j/n)*(width-.071)
        o.box('stud',mat,(u,.147,mid),(.061,.06,height))
    count=round(width/1.94)
    for j in range(count):
        brace(o,x+((j+.5)/count-.5)*width,.145,top-.25,1.78,bottom)


def panel(o,label,mat,u0,u1,z0,z1,y,depth):
    o.box(label,mat,((u0+u1)/2,y,(z0+z1)/2),(u1-u0,depth,z1-z0))


def pictured(o,label,name,a,b,low,high,y,depth):
    """Board whose front, at y, is a panel of the print sheet of the shop windows (scripts/measure/prints.py)."""
    spot = prints.spot('window_print',name)
    ring = ((a,low,0,0),(b,low,1,0),(b,high,1,1),(a,high,0,1))
    o.picture(label,'window_print',[(u,v,w) for v in (y,y+depth) for u,w,*_ in ring],
              [(0,1,2,3),(7,6,5,4),*[(i+4,(i+1)%4+4,(i+1)%4,i) for i in range(4)]],[spot(*q[2:]) for q in ring*2])


def opening(o,at,z,row):
    """Flat casing around a pane. The flats have no projecting sills. The last field names the header, or the panel of a picture."""
    d0,d1,low,high,kind,trim,lit,*more = row
    header = more[0] if more else ''
    a,b,low,high = at(d0),at(d1),z(low),z(high)
    door = 'door' in kind or kind=='double'
    if lit:
        panel(o,'window_back','window_back',a,b,low,high,.058,.012)
    edge = .1
    for u,v in ((a-edge,a),(b,b+edge)):
        panel(o,'casing',trim,u,v,low,high+edge,-.02,.04)
    panel(o,'casing',trim,a,b,high,high+edge,-.02,.04)
    if not door:
        panel(o,'casing',trim,a,b,low-.05,low,-.02,.04)
    if header=='flared':
        o.add('header',trim,[(u,y,w) for y in (-.055,-.02) for u,w in ((a-.12,high+.06),(b+.12,high+.06),(b+.2,high+.14),(a-.2,high+.14))],
              [(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)])
    elif header=='arched':
        n = 12
        rise = [(a-.2+(b-a+.4)*i/n,high+.1+.1*(1-(2*i/n-1)**2)) for i in range(n+1)]
        for (u,w),(v,s) in zip(rise,rise[1:]):
            o.add('header',trim,[(q,y,h) for y in (-.055,-.02) for q,h in ((u,high+.03),(v,high+.03),(v,s),(u,w))],
                  [(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)])
    if kind.startswith('picture'):
        pictured(o,'pane',header,a,b,low,high,-.034,.016)
        if trim=='shop_slate':
            panel(o,'strip','trim',a-.02,b+.02,high,high+.04,-.032,.032)
    else:
        panel(o,'pane','sign_ink' if kind in ('door','double') else 'window',a,b,low,high,-.024,.012)
    if kind=='double':
        # Two dark leaves in a wooden frame.
        mid = (a+b)/2
        for u in (a,mid-.075,b-.1):
            panel(o,'leaf_frame','ochre',u,u+(.15 if u==mid-.075 else .1),low,high,-.033,.01)
        for w in (low,high-.09):
            panel(o,'leaf_frame','ochre',a,b,w,w+.09,-.033,.01)
    elif kind=='door':
        o.box('pull','zinc',(b-.07,-.05,low+1),(.03,.045,.22))


def shade(o,at,z,row):
    """Unlit sign lamp on a gooseneck. Its shade opens downwards and towards the wall."""
    o.smooth |= {'mount','neck','socket','shade'}
    d,level = row[:2]
    foot = Vector((at(d),0,z(level)))
    o.tube('mount','iron',[foot+Vector((0,-v,0)) for v,_ in FOOT],[r for _,r in FOOT],n=24)
    if len(row)==2:
        return
    d,reach,level,droop,swing = row[2:]
    turn = Matrix.Rotation(radians(swing),3,'Z') @ Matrix.Rotation(radians(droop),3,'X')
    start = Vector((at(d),-reach,z(level)))

    def place(a,v,w):
        return start+turn@Vector((a,-v,w))

    o.tube('neck','iron',[foot,*[place(0,*p) for p in ARM]],.0105,n=10)
    axis = ARM[-1][0]
    o.tube('socket','iron',[place(0,axis,w) for w,_ in SOCKET],[r for _,r in SOCKET],n=24)
    n = 32
    rings = []
    for thick,rows in ((0,SHADE),(.004,SHADE[::-1])):
        for (v0,w0),(v1,w1),half in rows:
            k = 1-thick/half
            for t in np.arange(n)*2*pi/n:
                a,c = k*half*cos(t),k*sin(t)
                rings.append(place(a,(v0+v1+c*(v1-v0))/2,(w0+w1+c*(w1-w0))/2-thick*(w0>-.31)))
    m = len(rings)
    o.add('shade','iron',rings,[tuple(range(n-1,-1,-1)),tuple(range(m-n,m)),
          *[(j+i,j+(i+1)%n,j+n+(i+1)%n,j+n+i) for j in range(0,m-n,n) for i in range(n)]])


class Cloth:
    """The printed cloth of the tall front: its outline and folds come with its picture. Distances from the west end."""
    def __init__(self,sheet='front_print',panel='front'):
        plan = json.loads((placements/'prints.json').read_text())[sheet]['panels'][panel]
        folds = json.loads((prints.FOLDER/f'{panel}_folds.json').read_text())
        self.sheet,self.spot = sheet,prints.spot(sheet,panel)
        (a,b),(self.low,self.high) = plan['line'],plan['height']
        self.length = (Vector(b)-Vector(a)).length
        self.lines = np.array(plan['foot']).T,np.array(plan['top']).T
        self.step,self.folds = folds['step'],np.array(folds['rows'])*1e-4
        loose = np.array(layout['historic']['loose']).T
        self.start = lambda z: np.interp(z,loose[0],loose[1])
        self.reach = lambda z: np.interp(z,loose[0],loose[2])

    def fold(self,d,z):
        """How far a fold stands out to the street."""
        i,j = d/self.step,(z-self.low)/self.step
        a,b = int(i),int(j)
        if a+1>=self.folds.shape[1] or b+1>=self.folds.shape[0]:
            return 0.
        i,j,f = i-a,j-b,self.folds
        return (1-j)*((1-i)*f[b,a]+i*f[b,a+1])+j*((1-i)*f[b+1,a]+i*f[b+1,a+1])

    def place(self,d,z):
        """Place on the picture."""
        return self.spot(d/self.length,(z-self.low)/(self.high-self.low))


def cloth(o):
    """The print in front, and the dark rear side of the cloth behind it and round its edges."""
    c = Cloth()
    fine = (c.folds.shape[1]-1)*c.step
    ds = [*np.arange(0,fine-.01,c.step),*np.linspace(fine,c.length,round((c.length-fine)/.5)+1)]
    n,m = len(ds),round((c.high-c.low)/c.step)
    front,places = [],[]
    for j in range(m+1):
        for d in ds:
            low,high = (np.interp(d,*line) for line in c.lines)
            z = low+(high-low)*j/m
            d += c.start(z)*max(0,1-d)      # the first metre gives way where the edge hangs loose
            front.append((d-c.length/2,-c.fold(d,z),z-o.start.z))
            places.append(c.place(d,z))
    o.smooth.add('print')
    o.picture('print',c.sheet,front,[(k,k+1,k+n+1,k+n) for j in range(m) for k in range(j*n,j*n+n-1)],places)
    # The rear side: foot and top of every column, and all rows of the two end columns.
    at,verts = {},[]
    for y in (None,.022):
        for k,(x,q,z) in enumerate(front):
            j,i = divmod(k,n)
            if i in (0,n-1) or j in (0,m):
                at[y is None,j,i] = len(verts)
                verts.append((x,q if y is None else y,z))
    f,r = (lambda j,i: at[True,j,i]),(lambda j,i: at[False,j,i])
    o.add('back','metal',verts,
          [*[(r(0,i),r(m,i),r(m,i+1),r(0,i+1)) for i in range(1,n-2)],
           (r(0,1),*[r(j,0) for j in range(m+1)],r(m,1)),(r(0,n-2),r(m,n-2),*[r(j,n-1) for j in range(m,-1,-1)]),
           *[(f(0,i),r(0,i),r(0,i+1),f(0,i+1)) for i in range(n-1)],*[(f(m,i),f(m,i+1),r(m,i+1),r(m,i)) for i in range(n-1)],
           *[(f(j,0),f(j+1,0),r(j+1,0),r(j,0)) for j in range(m)],*[(f(j,n-1),r(j,n-1),r(j+1,n-1),f(j+1,n-1)) for j in range(m)]])
    # Edge that was folded round the west end: loose in its lower part, still fast above.
    rows = [(z,c.start(z),c.reach(z)) for z in np.linspace(layout['historic']['loose'][0][0],layout['historic']['loose'][-1][0],16)]
    across = np.linspace(0,1,5)
    edge = lambda e: [(d+e+.12*w*t*t-c.length/2,-w*t,z-o.start.z) for z,d,w in rows for t in across]
    quads = [(k,k+1,k+6,k+5) for j in range(15) for k in range(j*5,j*5+4)]
    o.smooth.add('edge')
    o.picture('edge',c.sheet,edge(.004),[q[::-1] for q in quads],[c.place(d+w*t,z) for z,d,w in rows for t in across])
    o.add('back','metal',edge(0.),quads)
    fast = [(y,z) for y in (0,.08) for z in (rows[-1][0],np.interp(0,*c.lines[1]))]
    o.picture('edge',c.sheet,[(-c.length/2-.004,y,z-o.start.z) for y,z in fast],[(0,1,3,2)],[c.place(*q) for q in fast])


def scaffold(o,length):
    """Wall of timber posts behind the cloth, held by long braces. Each brace rests on a prop, and a tie holds the prop to the wall."""
    data = layout['historic']
    z = lambda level: level-o.start.z
    foot = lambda u,v: z(ground(*(o.start+o.inv.transposed()@Vector((u,v,0)))[:2])-.05)
    top = Cloth().lines[1]
    stations,each,girts = data['stations'],data['posts_per_bay'],data['girts']
    last = len(stations)-1
    wide = data['post_width']
    row = np.interp(np.arange(last*each+1)/each,range(last+1),stations)-length/2
    head = lambda u: z(np.interp(u+length/2,*top))-.012
    for level in girts:
        o.box('girt','wood',(0,.045,z(level)),(length-.02,.03,.05))
    for u,v in zip(row[::each],[*row[each:-1:each],length/2]):
        o.beam('girt','wood',(u,.045,head(u)-.02),(v,.045,head(v)-.02),.03,.04)
    o.box('boards','dark_ply',(0,.032,z(sum(data['boards'])/2)),(length-.02,.014,data['boards'][1]-data['boards'][0]))
    for k,u in enumerate(row):
        low = foot(u,.1) if k%each==0 else z(girts[0])-.025
        near,far = .05,.11
        if k==last*each:    # stands beside the cloth, flush with it
            u,wide = sum(data['last_post'])/2-length/2,data['last_post'][1]-data['last_post'][0]
            near,far = -.006,.075
        o.box('stud','wood',(u,(near+far)/2,(low+head(u))/2),(wide,far-near,head(u)-low))
    brace,prop,tie = data['braces'],data['props'],data['ties']
    for k,u in enumerate(row[::each]):
        o.box('plate','oxide' if k==last else 'iron',(u,.15,z(brace['head'])),(.1 if k in (0,last) else .3,.1,.12))
        o.rod('brace','metal',(u,.15,z(brace['head'])),(u,brace['reach'],foot(u,brace['reach'])),brace['size']/2)
        o.rod('end_post','metal',(u,prop['reach'],foot(u,prop['reach'])),(u,prop['reach'],z(prop['top'])),prop['size']/2)
        o.rod('end_rail','metal',(u,.1,z(tie['height'])),(u,prop['reach'],z(tie['height'])),tie['size']/2)


def shingles(o,mat,u0,u1,z0,z1):
    """Courses of shingles: each one leans out over the course below it."""
    n = round((z1-z0)/.2)
    for j in range(n):
        low,high = z0+(z1-z0)*j/n,z0+(z1-z0)*(j+1)/n
        side = [(0,low),(-.072,low),(-.05,high),(0,high)]
        o.add('band',mat,[(u,y,w) for u in (u0,u1) for y,w in side],
              [(0,1,2,3),(7,6,5,4),*[(i+4,(i+1)%4+4,(i+1)%4,i) for i in range(4)]])


def leg(o,x,top):
    """Punched steel leg under a flat, down into the ground."""
    o.box('leg','steel',(x,.05,top-.45),(.041,.041,.9))


def boards(o,at,mat,d0,d1,bottom,top,first):
    """Raised faces of grooved siding. first is the distance of one groove."""
    pitch,wide = .1016,.008
    k = np.arange(np.floor((d0-first)/pitch),np.ceil((d1-first)/pitch))
    for a in first+k*pitch:
        u,v = max(d0,a+wide/2),min(d1,a+pitch-wide/2)
        if v-u>.004:
            panel(o,'board',mat,at(u),at(v),bottom,top,-.004,.008)


def shopfront(o,at,spec,sections,bottom,top,start):
    """Everything on and behind the skin. bottom and top give the edges of the flat at a distance."""
    z = lambda level: level-o.start.z

    def stand(d):
        o.out = next(s[3] for s in sections if d<=s[0]+.01)

    def pieces(d0,d1):
        """The stretch d0 to d1, cut where one flat ends and the next begins."""
        cuts = [d0,*[s[0] for s in sections if d0+.02<s[0]<d1-.02],d1]
        for a,b in zip(cuts,cuts[1:]):
            stand((a+b)/2)
            yield a,b

    length = sections[-1][0]
    for row in spec['openings']:
        stand((row[0]+row[1])/2)
        opening(o,at,z,row)
    for d0,d1,low,high,mat,*cap in spec['base']:
        for a,b in pieces(d0,d1):
            panel(o,'plinth',mat,at(a),at(b),z(low),z(high),-.02,.04)
            if mat=='brick':
                panel(o,'cap',EAST[cap[0]] if cap else 'trim',at(a),at(b),z(high),z(high)+.03,-.025,.055)
    for d0,d1,low,high,mat in spec['bands']:
        for a,b in pieces(d0,min(d1,length)):
            if mat=='shingle':
                shingles(o,mat,at(a),at(b),z(low),z(high))
            else:
                panel(o,'band',mat,at(a),at(b),z(low),z(high),-.018,.036)
    for d0,d1,low,high,name in spec.get('signs',[]):
        stand((d0+d1)/2)
        pictured(o,'sign',name,at(d0),at(d1),z(low),z(high),-.012,.012)
    for row in spec['shades']:
        stand(row[0])
        if any(mat=='shingle' and d0<row[0]<d1 and low<row[1]<high for d0,d1,low,high,mat in spec['bands']):
            o.out += .06
        shade(o,at,z,row)
    # A thin board closes each open end.
    for d,mat in ((start,'trim'),(length-.012,EAST.get(sections[-1][2],sections[-1][2]))):
        stand(d+.006)
        panel(o,'end',mat,at(d),at(d+.012),bottom(d),top(d),.0375,.035)
    start += .012
    for end,mat in spec['sheathing']:
        for a,b in pieces(start,min(end,length-.012)):
            panel(o,'back',mat,at(a),at(b),bottom((a+b)/2),top((a+b)/2),.036,.032)
        start = end
    for d in spec.get('legs',[]):
        stand(d)
        leg(o,at(d),bottom(d)+.02)
    for d0,d1,low,high in spec['back_panels']:
        for a,b in pieces(d0,d1):
            panel(o,'window_back','window_back',at(a),at(b),z(low),z(high),.058,.012)
    o.out = 0.


def facade(a,b,h,style,sections):
    """One row of flats from a to b, distances counted from a. A section is its end, top (MAP), colour, distance in front of the
    line, height if it is not h, what runs below its sheet: distances, heights (MAP), colour, distances of its legs; and, for a flat that
    bends or leans, rows of a distance and how far foot and top of the sheet stand in front of the line there."""
    if style=='historic':
        a,b=b,a
    length=(Vector(a)-Vector(b)).length
    o=Front('facade',base((Vector(a)+Vector(b))/2),angle(a,b))
    o.obj['style']=style
    plain,tall=style=='plain',style=='historic'
    shop=layout.get(style) if style in ('west','east') else None
    sections=[(*s,*(0.,h,None,None)[len(s)-3:]) for s in sections]
    first=shop.get('start',0.) if shop else 0.
    def at(d):
        return d-length/2
    def top(d):
        return next(z for end,z,*_ in sections if d<=end+.01)-o.start.z
    def low(d):
        return top(d)-next(high for end,*_,high,_,_ in sections if d<=end+.01)+.08
    start=first
    for end,z,color,o.out,high,sill,bend in sections:
        t=z-o.start.z
        x=at((end+start)/2)
        w=end-start
        bottom=t-high+.08
        o.bend=bend and ([at(d) for d,*_ in bend],[f for _,f,_ in bend],[f for *_,f in bend],bottom,t)
        if tall:
            scaffold(o,length)
            cloth(o)
            break
        # The framing of a shop row stays 30 cm short of its open ends.
        lo,hi=(.3 if shop and here else 0. for here in (start==first,end==sections[-1][0]))
        behind=layout['rears'].get(o.obj.name)
        if behind:
            rear(o,at,behind,start,end,bottom)
        else:
            frame(o,x+(lo-hi)/2,w-lo-hi,bottom,t,plain)
        skin = EAST.get(color,color) if style=='east' else color
        if plain:
            # Ribbed steel sheet. The first high rib stands 5 cm from the start of each length.
            sheet(o,skin,x-w/2+.004,x+w/2-.004,bottom,t,x-w/2+.05,cuts=o.bend[0] if o.bend else ())
            trims(o,skin,x-w/2,x+w/2,bottom,t)
            if sill:
                d0,d1,z0,z1,mat,*legs=sill
                bar(o,'sill',mat,at(d0),at(d1),z0-o.start.z,z1-o.start.z,.004,.05)
                for d in legs:
                    leg(o,at(d),z1-o.start.z+.2)
        else:
            o.box('skin',skin,(x,.01,(bottom+t)/2),(w,.02,t-bottom))
            o.box('coping','metal',(x,.038,t),(w,.133,.041))
            if style=='east' and color!='trim':
                boards(o,at,skin,start,end,bottom,t,GROOVES[end])
        start=end
    o.out,o.bend=0.,None
    if shop:
        shopfront(o,at,shop,sections,low,top,first)
    o.finish()
