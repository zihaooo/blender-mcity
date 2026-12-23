"""Temporary town scenery. Local -Y is the public side of every flat."""
from parts import Instance, Vector, angle, base, cos, ground, np, pi, sin


def frame(o,x,width,bottom,top,plain,tall):
    # Support feet follow the terrain behind the flats.
    mid=(bottom+top)/2
    height=top-bottom
    o.box('back','metal' if plain or tall else 'ply',(x,.036,mid),(width,.032,height))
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


def opening(o,u,w,b,t,door=False,trim='trim',pane='window',poster=False):
    v=(b+t)*.5
    o.box('window_back','window_back',(u,.058,v),(w,.012,t-b))
    o.box('casing',trim,(u,-.026,v),(w+.143,.076,t-b+.104))
    o.box('inset',pane,(u,-.071,v),(w,.024,t-b))
    o.box('drip',trim,(u,-.069,t+.048),(w+.194,.112,.049))
    if door:
        o.box('pull','zinc',(u+.353,-.114,b+.947),(.031,.063,.25))
        o.box('kick','metal',(u,-.087,b+.085),(w,.013,.163))
    else:
        o.box('sill','store',(u,-.063,b-.055),(w+.184,.165,.075))
    if poster:
        o.box('graphic','window_back',(u,-.085,v),(w-.086,.006,t-b-.098))
        o.box('strip','vermilion',(u,-.091,b+.227),(w-.089,.007,.214))
        o.box('rule','slate',(u,-.091,t-.202),(w-.16,.006,.024))


def shade(o,x,z):
    # Gooseneck with a flared enamel shade, unlit.
    o.rod('mount','iron',(x,0,z),(x,-.076,z),.067)
    arc=[(x,-.065-.223*(1-cos(a)),z+.188*sin(a)) for a in np.linspace(0,pi,13)]
    for p,q in zip(arc,arc[1:]):
        o.rod('neck','iron',p,q,.017,n=8)
    o.post('socket','iron',x,-.51,z-.119,z,.058,n=16)
    o.post('shade','iron',x,-.51,z-.211,z-.117,.161,.063,n=24)
    o.post('bulb','trim',x,-.51,z-.237,z-.21,.044,.061)


def west(o,at,top):
    for d,w,door in [(5.91,1.32,0),(7.94,.97,1),(9.48,1.18,0),
                     (11.65,1.35,0),(14.22,.93,1),(15.95,1.29,0),(17.65,1.35,0),
                     (20.82,1.23,0),(22.58,.93,1),(24.61,1.22,0),
                     (26.67,1.11,0),(28.06,1.1,0),(29.46,1.09,0),(30.74,.94,1),
                     (32.64,1.12,0),(34.12,1.12,0),(35.68,1.12,0)]:
        t=top(d)
        state=10.7<d<19.85
        b=t-(2.93 if door else 2.57 if d>25.7 else 2.13)
        opening(o,at(d),w,b,t-(1.034 if door else .91 if d>25.7 else .51),
                door,'iron' if state else 'trim','window',state or d>25.7)
    o.box('panel','vermilion',(at(14.19),-.053,top(14.19)-.47),(2.24,.093,.573))
    for label,d,sz in [('State Farm',14.19,.303),('verizon',30.78,.46)]:
        o.text(label,(at(d),-.104,top(d)-.47),sz,'white').rotation_euler.z=0
    for d in (1.13,7.31,14,22.56,26.54,30.64,37.34):
        shade(o,at(d),top(d)-.222)


def east(o,at,top):
    for d,w,door in [(2,1.89,0),(4.88,1.84,0),(7.92,1.89,0),(10.59,.97,1),
                     (13.24,1.14,0),(14.76,1.12,0),(16.44,1.09,0),(17.91,1.12,0),
                     (19.55,.93,1),(20.98,1.13,0),(22.61,1.14,0),(24.07,1.08,0),(26.33,1.14,0),
                     (29.53,1.17,0),(31.63,.96,1),(33.28,1.18,0),(35.67,1.15,0)]:
        t=top(d)
        opening(o,at(d),w,t-(2.989 if door else 2.224),t-(.944 if door else .895 if d<12 else .57),
                door,'gold' if d>27.9 else 'trim','sign_ink' if door else 'window')
    for d in (1.06,5.98,10.29,14.12,19.6,25.33,31.51,36.48):
        shade(o,at(d),top(d)-.285)


def historic(o,length,h):
    # The two-storey townscape is printed on a flat. Keep its relief shallow.
    edges=[0,3.96,7.61,11.17,15.26,19.17,22.61,26.49,length]
    colors=['cream','trim','siding','store','cream','pane','store','cream']
    for j,(a,b) in enumerate(zip(edges,edges[1:])):
        w=b-a
        u=(a+b-length)/2
        z=9.5-o.start.z-h+.14*u/length
        def print_box(label,mat,x,level,width,height,layer=0):
            o.box(label,mat,(x,-.006-.005*layer,z+level),(width,.005,height))
        print_box('printed_front',colors[j],u,h/2,w,h)
        print_box('walk','oxide',u,.245,w,.49,1)
        print_box('cornice','trim',u,3.25,w,.134,1)
        print_box('fascia','awning' if j%3 else 'slate',u,2.82,w-.19,.56,1)
        print_box('belt','plinth',u,5.827,w,.104,1)
        for k in range(3):
            x=u+w*(k-1)*.297
            door=(k==(j+1)%3)
            print_box('trim','trim',x,1.512,w*.298,2.124,1)
            print_box('shop','window',x,1.52,w*.264,1.95,2)
            print_box('rail','slate',x,2.119,w*.264,.072,3)
            if door:
                print_box('door',['navy','oxide','green_dark','bronze'][j%4],x,1.405,w*.267,2.005,3)
                print_box('pane','window',x,1.59,w*.191,1.184,4)
            r=w*.1
            print_box('upper_trim','trim',x,4.223,2*r+.097,1.422,1)
            print_box('upper','window',x,4.223,2*r,1.263,2)
            print_box('rail','plinth',x,4.29,2*r,.055,3)
            if j!=2:
                for k2 in range(16):
                    print_box('arch','window',x,4.855+r*(k2+.5)/16,
                              2*r*(1-((k2+.5)/16)**2)**.5,r/16,2)
                for k2 in range(12):
                    def point(a):
                        return x+(r+.024)*cos(a),-.023,z+4.855+(r+.024)*sin(a)
                    o.beam('voussoir','trim',point(k2*pi/12),point((k2+1)*pi/12),.012,.051)


def facade(a,b,h,style,sections):
    if style=='historic':
        a,b=b,a
    length=(Vector(a)-Vector(b)).length
    o=Instance('facade','building',base((Vector(a)+Vector(b))/2),angle(a,b))
    o.obj['style']=style
    plain,tall=style=='plain',style=='historic'
    def at(d):
        return d-length/2
    def top(d):
        return next(z for end,z,_ in sections if d<=end)-o.start.z
    start=0
    for j,(end,z,color) in enumerate(sections):
        if j==len(sections)-1:
            end=length
        t=z-o.start.z
        x=at((end+start)/2)
        w=end-start
        bottom=t-h+.08
        frame(o,x,w,bottom,t,plain,tall)
        o.box('skin',color,(x,.01,(bottom+t)/2),(w,.02,t-bottom))
        o.box('coping','metal',(x,.038,t),(w,.133,.041))
        if plain or style=='east':
            for dx in np.arange(.07,w,.165):
                o.box('rib',color,(at(start+dx),-.009,(bottom+t)/2),(.029,.019,t-bottom))
        if not (plain or tall):
            mat='trim' if style=='east' and start<27 else 'brick' if start>24 or style=='west' and start<5 else 'slate'
            height=.65 if style=='east' else .36
            # The brick course behind bin_002 follows the descending walk
            # to the south corner. Keep the top level with the window sill.
            drop = .22 if style=='west' and j==0 else 0.
            o.box('plinth',mat,(x,-.024,bottom+(height-drop)/2),(w,.048,height+drop))
            if style=='east' and 12<start<27:
                o.box('parapet','wood',(x,-.038,t-.272),(w,.076,.538))
        start=end
    if tall:
        historic(o,length,h)
    elif style=='west':
        west(o,at,top)
    elif style=='east':
        east(o,at,top)
    o.finish()
