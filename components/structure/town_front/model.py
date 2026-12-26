"""Temporary town scenery. Local -Y is the public side of every flat."""
import json
from math import radians

from components.structure.town_front.cladding import bar, sheet, trims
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


def frame(o,x,width,bottom,top,plain,tall,backed=True):
    # Support feet follow the terrain behind the flats.
    mid=(bottom+top)/2
    height=top-bottom
    if backed:
        o.box('back','metal',(x,.036,mid),(width,.032,height))
    mat='metal' if plain or tall else 'dark_ply'
    for z in (np.linspace(bottom+.053,top-.049,5) if tall else [bottom+.053,top-1.021,top-.049]):
        o.box('girt',mat,(x,.0785 if plain else .091,z),(width,.103 if plain else .079,.089))
    n=round(width/(.85 if tall else .61))
    for j in range(n+1):
        u=x+(.5-j/n)*(width-.071)
        o.box('stud',mat,(u,.147,mid),(.061,.06,height))
    count=round(width/(2.4 if tall else 1.94))
    for j in range(count):
        u=x+((j+.5)/count-.5)*width
        reach=2.91 if tall else 1.78
        px,py,_=o.start+o.inv.transposed()@Vector((u,reach,0))
        foot=ground(px,py)-o.start.z+.062
        o.beam('runner','metal',(u,.14,bottom+.013),(u,reach+.11,foot),.082,.092)
        o.beam('brace','metal',(u,.145,top-.25),(u,reach,foot),.069,.075)
        o.box('foot','plinth',(u,reach,foot-.072),(.196,.342,.149))
        if tall:
            o.beam('knee','zinc',(u,.133,mid),(u,reach,foot),.058)
        o.rod('pivot','zinc',(u-.055,reach,foot),(u+.055,reach,foot),.02,n=6)
    if tall:
        # Each end closes with a narrow framed panel at a right angle.
        for side in (-1,1):
            u=x+side*(width/2-.04)
            for v in (.7,1.38):
                o.box('end_post','metal',(u,v,bottom+1.45),(.06,.06,2.9))
            for z in (.05,1.45,2.88):
                o.box('end_rail','metal',(u,.72,bottom+z),(.05,1.32,.06))
            o.rod('end_brace','metal',(u,.1,bottom+.1),(u,1.36,bottom+1.42),.018,n=8)
            o.rod('end_brace','metal',(u,1.36,bottom+1.48),(u,.1,bottom+2.85),.018,n=8)


def panel(o,label,mat,u0,u1,z0,z1,y,depth):
    o.box(label,mat,((u0+u1)/2,y,(z0+z1)/2),(u1-u0,depth,z1-z0))


def opening(o,at,z,row):
    """Flat casing around a pane. The flats have no projecting sills."""
    d0,d1,low,high,kind,trim,lit = row[:7]
    header = row[7] if len(row)>7 else ''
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
    panel(o,'pane','sign_ink' if kind in ('door','double') else 'window',a,b,low,high,-.024,.012)
    if kind=='double':
        # Two dark leaves in a wooden frame.
        mid = (a+b)/2
        for u in (a,mid-.075,b-.1):
            panel(o,'leaf_frame','ochre',u,u+(.15 if u==mid-.075 else .1),low,high,-.033,.01)
        for w in (low,high-.09):
            panel(o,'leaf_frame','ochre',a,b,w,w+.09,-.033,.01)
    elif kind.startswith(('poster','print')):
        panel(o,'graphic','window_back',a+.02,b-.02,low+.02,high-.02,-.033,.006)
        if kind=='poster_door':
            panel(o,'strip','vermilion',a+.02,b-.02,low+.83,low+1.14,-.038,.006)
        elif kind=='poster':
            panel(o,'strip','vermilion',a+.02,b-.02,low+.02,low+.32,-.038,.006)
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


def flat(o,label,mat,shape,layer):
    """Printed shape in front of the wall, one step per layer. The outline runs counter-clockwise as seen."""
    y,n = -.004-.006*layer,len(shape)
    o.add(label,mat,[(q,y+k,w) for k in (-.0025,.0025) for q,w in shape],
          [tuple(range(n)),tuple(range(2*n-1,n-1,-1)),*[(i+n,(i+1)%n+n,(i+1)%n,i) for i in range(n)]])


def printed(o,length,bottom,top):
    """Two-storey townscape printed on a flat. Keep its relief shallow."""
    z = lambda level: level-o.start.z
    u = lambda d: length/2-d      # the layout counts from the east end
    data = layout['historic']
    for d0,d1,low,high,mat,layer in data['print']:
        panel(o,'print',mat,u(d1),u(d0),max(bottom,z(low)),min(top,z(high)),-.004-.006*layer,.005)
    for d,half,sill,spring,frame,pane,hood in data['arches']:
        def arch(r,low):
            return [(u(d)-r,z(low)),(u(d)+r,z(low)),*[(u(d)+r*cos(a),z(spring)+r*sin(a)) for a in np.linspace(0,pi,13)]]
        if hood:
            flat(o,'arch',hood,arch(half+.16,spring-.05),1)
        flat(o,'arch',frame,arch(half+.055,sill-.04),2)
        flat(o,'arch',pane,arch(half,sill),3)
    for d,level,r,mat,layer in data['discs']:
        flat(o,'disc',mat,[(u(d)+r*cos(a),z(level)+r*sin(a)) for a in np.arange(20)*pi/10],layer)
    for shape,mat,layer in data['shapes']:
        shape = [(u(d),z(level)) for d,level in shape]
        area = sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(shape,shape[1:]+shape[:1]))
        flat(o,'shape',mat,shape if area>0 else shape[::-1],layer)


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
    for label,d,level,size in spec['text']:
        stand(d)
        o.text(label,(at(d),-.045-o.out,z(level)),size,'white').rotation_euler.z=0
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
        # The framing of a shop row stays 30 cm short of its open ends.
        lo,hi=(.3 if shop and here else 0. for here in (start==first,end==sections[-1][0]))
        frame(o,x+(lo-hi)/2,w-lo-hi,bottom,t,plain,tall,tall)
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
    if tall:
        printed(o,length,bottom,t)
    elif shop:
        shopfront(o,at,shop,sections,low,top,first)
    o.finish()
