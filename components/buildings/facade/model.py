"""Temporary town scenery. Local -Y is the public side of every flat."""
import json

from mcity.blender.parts import Instance, Vector, angle, base, cos, ground, np, pi, placements, sin

layout = json.loads((placements/'facades.json').read_text())
# The layout names each tone after a real object. These are the tones measured on the flats:
# facade_002 has white siding with lemon casings, facade_003 is a faded print.
EAST = {'cream':'trim','gold':'pale_yellow'}
PRINT = {'oxide':'print_rose','banner_blue':'print_blue','window':'print_glass','bronze':'print_umber',
         'pane':'print_pale','driftwood':'print_taupe',
         'vermilion':'print_door','awning':'print_awning','plinth':'print_stone'}


def tone(value,names):
    if isinstance(value,list):
        return [tone(v,names) for v in value]
    return names.get(value,value) if isinstance(value,str) else value


for part in ('openings','bands'):
    layout['east'][part] = tone(layout['east'][part],EAST)
for part in ('print','arches'):
    layout['historic'][part] = tone(layout['historic'][part],PRINT)


def frame(o,x,width,bottom,top,plain,tall,backed=True):
    # Support feet follow the terrain behind the flats.
    mid=(bottom+top)/2
    height=top-bottom
    if backed:
        o.box('back','metal',(x,.036,mid),(width,.032,height))
    mat='metal' if plain or tall else 'dark_ply'
    for z in (np.linspace(bottom+.053,top-.049,5) if tall else [bottom+.053,top-1.021,top-.049]):
        o.box('girt',mat,(x,.091,z),(width,.079,.089))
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


def shade(o,x,z):
    # Gooseneck with a flared enamel shade, unlit.
    o.rod('mount','iron',(x,0,z),(x,-.076,z),.067)
    arc=[(x,-.065-.223*(1-cos(a)),z+.188*sin(a)) for a in np.linspace(0,pi,13)]
    for p,q in zip(arc,arc[1:]):
        o.rod('neck','iron',p,q,.017,n=8)
    o.post('socket','iron',x,-.51,z-.119,z,.058,n=16)
    o.post('shade','iron',x,-.51,z-.211,z-.117,.161,.063,n=24)
    o.post('bulb','trim',x,-.51,z-.237,z-.21,.044,.061)


def printed(o,length,bottom,top):
    """Two-storey townscape printed on a flat. Keep its relief shallow."""
    z = lambda level: level-o.start.z
    u = lambda d: length/2-d      # the layout counts from the east end
    for d0,d1,low,high,mat,layer in layout['historic']['print']:
        panel(o,'print',mat,u(d1),u(d0),max(bottom,z(low)),min(top,z(high)),-.004-.006*layer,.005)
    for d,half,sill,spring,trim in layout['historic']['arches']:
        for r,low,mat,y in ((half+.06,sill-.05,trim,-.013),(half,sill,'print_glass',-.019)):
            ring = [(u(d)+r*cos(a),z(spring)+r*sin(a)) for a in np.linspace(0,pi,13)]
            ring = [(u(d)+r,z(low)),*ring,(u(d)-r,z(low))]
            n = len(ring)
            o.add('arch',mat,[(q,y+k,w) for k in (-.0025,.0025) for q,w in ring],
                  [tuple(range(n)),tuple(range(2*n-1,n-1,-1)),*[(i+n,(i+1)%n+n,(i+1)%n,i) for i in range(n)]])


def shopfront(o,at,spec,length,bottom,top):
    z = lambda level: level-o.start.z
    for row in spec['openings']:
        opening(o,at,z,row)
    for d0,d1,low,high,mat in spec['base']:
        panel(o,'plinth',mat,at(d0),at(d1),z(low),z(high),-.02,.04)
        if mat=='brick':
            panel(o,'cap','trim',at(d0),at(d1),z(high),z(high)+.03,-.025,.055)
    for d0,d1,low,high,mat in spec['bands']:
        panel(o,'band',mat,at(d0),at(min(d1,length)),z(low),z(high),-.018,.036)
    for label,d,level,size in spec['text']:
        o.text(label,(at(d),-.045,z(level)),size,'white').rotation_euler.z=0
    for d,level in spec['shades']:
        shade(o,at(d),z(level))
    start = 0
    for end,mat in spec['sheathing']:
        panel(o,'back',mat,at(start),at(min(end,length)),bottom,top(end),.036,.032)
        start = end
    for d0,d1,low,high in spec['back_panels']:
        panel(o,'window_back','window_back',at(d0),at(d1),z(low),z(high),.058,.012)


def facade(a,b,h,style,sections):
    if style=='historic':
        a,b=b,a
    length=(Vector(a)-Vector(b)).length
    o=Instance('facade',base((Vector(a)+Vector(b))/2),angle(a,b))
    o.obj['style']=style
    plain,tall=style=='plain',style=='historic'
    shop=layout.get(style) if style in ('west','east') else None
    def at(d):
        return d-length/2
    def top(d):
        return next(z for end,z,_ in sections if d<=end+.01)-o.start.z
    start=low=0
    for j,(end,z,color) in enumerate(sections):
        if j==len(sections)-1:
            end=length
        t=z-o.start.z
        x=at((end+start)/2)
        w=end-start
        bottom=t-h+.08
        low=min(low,bottom) if j else bottom
        frame(o,x,w,bottom,t,plain,tall,not shop)
        skin = EAST.get(color,color) if style=='east' else color
        o.box('skin',skin,(x,.01,(bottom+t)/2),(w,.02,t-bottom))
        o.box('coping','metal',(x,.038,t),(w,.133,.041))
        if plain or style=='east' and color!='trim':
            for dx in np.arange(.07,w,.165):
                o.box('rib',skin,(at(start+dx),-.009,(bottom+t)/2),(.029,.019,t-bottom))
        start=end
    if tall:
        printed(o,length,bottom,t)
    elif shop:
        shopfront(o,at,shop,length,low,lambda d: top(min(d,sections[-1][0])))
    o.finish()
