"""Capitals of the crossbuck, drawn with one stroke width. Each glyph is a list of loops, the outline and then its holes,
in units of the letter height: u from the left edge, v from the baseline."""
from math import cos, hypot, pi, sin

STROKE = .147


def bezier(start, *curves, n=10):
    pts = [start]
    for a,b,c in curves:
        p = pts[-1]
        for i in range(1,n+1):
            t = i/n
            s = 1-t
            pts.append(tuple(s**3*p[k]+3*s*s*t*a[k]+3*s*t*t*b[k]+t**3*c[k] for k in (0,1)))
    return pts


def ribbon(line, t):
    """Outline of a stroke of width t along an open line, with square ends."""
    steps = [(b[0]-a[0],b[1]-a[1]) for a,b in zip(line,line[1:])]
    steps = [(x/hypot(x,y),y/hypot(x,y)) for x,y in steps]
    left,right = [],[]
    for p,a,b in zip(line,steps[:1]+steps,steps+steps[-1:]):
        # The offset lines of the two pieces meet on the bisector.
        nx,ny = -a[1]-b[1],a[0]+b[0]
        k = t/(nx*nx+ny*ny)*hypot(nx,ny)/(hypot(nx,ny)/2)
        left.append((p[0]+nx*k/2,p[1]+ny*k/2))
        right.append((p[0]-nx*k/2,p[1]-ny*k/2))
    return left+right[::-1]


def oval(w, h, c, flat, n=20):
    """Upright oval around c: two half ellipses joined by straight sides of length flat."""
    a,b = w/2,(h-flat)/2
    top = [(c[0]+a*cos(pi*i/n),c[1]+flat/2+b*sin(pi*i/n)) for i in range(n+1)]
    return top+[(2*c[0]-x,2*c[1]-y) for x,y in top]


def bowl(x0, x1, y0, y1, r):
    """Outline with a square left side and round corners of radius r on the right, from the top left clockwise."""
    k = .45*r
    pts = bezier((x0,y1),*[((x0,y1),)*2+((x1-r,y1),)],n=1)+bezier((x1-r,y1),((x1-k,y1),(x1,y1-k),(x1,y1-r)))[1:] \
        +bezier((x1,y0+r),((x1,y0+k),(x1-k,y0),(x1-r,y0)))+[(x0,y0)]
    # The straight side vanishes where the two corners meet.
    return [p for p,q in zip(pts,pts[1:]+pts[:1]) if hypot(p[0]-q[0],p[1]-q[1])>1e-6]


def glyph(ch, w, t=STROKE):
    m,over = w-t,.012       # width of the centre line, overshoot of round letters
    low,high = t/2-over,1-t/2+over
    if ch=='I':
        return [[(0,0),(w,0),(w,1),(0,1)]]
    if ch=='L':
        return [[(0,0),(w,0),(w,t*.95),(t,t*.95),(t,1),(0,1)]]
    if ch=='N':
        d = 1.18*t
        return [[(0,0),(t,0),(t,.72),(w-d,0),(w,0),(w,1),(w-t,1),(w-t,.28),(d,1),(0,1)]]
    if ch=='A':
        d,b,q = 1.14*t,.24,.24+.9*t
        inner = lambda v: d+(w/2-d)*v/(1-1.75*t)
        return [[(0,0),(d,0),(inner(b),b),(w-inner(b),b),(w-d,0),(w,0),(w/2+.6*t,1),(w/2-.6*t,1)],
                [(inner(q),q),(w-inner(q),q),(w/2,1-1.75*t)]]
    if ch=='D':
        return [bowl(0,w,0,1,.40),bowl(t,w-t,t,1-t,.27)]
    if ch=='R':
        mid = .435
        outer = bowl(0,w,mid,1,(1-mid)/2)[:-1]
        # The leg leaves the round of the bowl.
        while outer[-1][0]<.78*w:
            outer.pop()
        x,y = outer[-1]
        inner = x+(w-x)*(y-mid)/y-1.12*t
        return [outer+[(w,0),(w-1.12*t,0),(inner,mid),(t,mid),(t,0),(0,0)],
                bowl(t,w-t,mid+.92*t,1-t,(1-mid-1.92*t)/2)]
    if ch=='O':
        return [oval(w,1+2*over,(w/2,.5),.30),oval(w-2*t,1+2*over-2*t,(w/2,.5),.34)]
    if ch in 'CG':
        x0,x1,c = t/2,w-t/2,w/2+.02
        upper = [((x1-.03,.90),(x1-.13,high),(c,high)),((c-.18,high),(x0,.86),(x0,.62)),((x0,.62),(x0,.38),(x0,.38)),
                 ((x0,.14),(c-.18,low),(c,low))]
        if ch=='C':
            return [ribbon(bezier((x1+.015,.755),*upper,((x1-.13,low),(x1-.03,.10),(x1+.015,.245))),t)]
        return [ribbon(bezier((x1+.01,.755),*upper,((x1-.12,low),(x1,.12),(x1,.27)))+[(x1,.44-t/2),(w*.50,.44-t/2)],t)]
    if ch=='S':
        x0,x1,c = t/2,w-t/2,w/2
        return [ribbon(bezier((x1-.005,.765),((x1-.05,.88),(c+.14,high),(c,high)),((c-.17,high),(x0+.015,.89),(x0+.015,.735)),
                              ((x0+.015,.60),(c-.15,.575),(c,.515)),((c+.16,.455),(x1,.40),(x1,.265)),((x1,.10),(c+.16,low),(c,low)),
                              ((c-.15,low),(x0+.04,.11),(x0,.245))),t)]
    raise KeyError(ch)
