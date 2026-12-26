"""Lettering of the freeway guide signs, drawn from strokes of constant width.

Capitals of 1 unit, loops of lowercase letters 3/4 unit high and a stroke of about
1/5 unit follow the Series E Modified alphabet of the US sign standard. Every letter
takes its own width, as measured on the rectified photos of the boards.
"""
from math import cos, pi, sin
from components.shared.panel.model import panel

STROKE = {'EM':(.2,.18),'D':(.165,.155),'C':(.155,.145)}


def bar(x0, y0, x1, y1):
    return [(x0,y0),(x1,y0),(x1,y1),(x0,y1)],[]


def slant(a0, a1, y0, b0, b1, y1):
    """Straight stroke with level ends: from a0..a1 at y0 to b0..b1 at y1."""
    return [(a0,y0),(a1,y0),(b1,y1),(b0,y1)],[]


def ring(cx, cy, rx, ry, t, v, start=0, stop=360, square=2.3):
    """Oval stroke, whole or between two angles counted from the right."""
    def point(a, x, y):
        c, s = cos(a*pi/180), sin(a*pi/180)
        return (cx+x*abs(c)**(2/square)*(1 if c>=0 else -1),
                cy+y*abs(s)**(2/square)*(1 if s>=0 else -1))
    n = max(6,round(abs(stop-start)/9))
    steps = [start+(stop-start)*i/n for i in range(n+1)]
    if stop-start >= 360:
        return [point(a,rx,ry) for a in steps[:-1]],[[point(a,rx-t,ry-v) for a in steps[:-1]]]
    return [point(a,rx,ry) for a in steps]+[point(a,rx-t,ry-v) for a in reversed(steps)],[]


def shapes(ch, w, series='EM'):
    """Outlines with holes of one letter of width w, on the baseline y = 0."""
    t, v = STROKE[series]
    h = .75
    s, r = t*.95, v*.92          # lowercase strokes
    half = w/2
    if ch == 'B':
        rx = min(w*.5,.27)
        rows = [bar(t*.5,y,w-rx,y+v) for y in (0,.5-v/2,1-v)]
        return [bar(0,0,t,1),*rows,ring(w-rx,.75-v/4,rx*.95,.25+v/4,t,v,-90,90),ring(w-rx,.25+v/4,rx,.25+v/4,t,v,-90,90)]
    if ch == 'C':
        return [ring(half,.5,half,.51,t,v,42,318)]
    if ch == 'D':
        rx = min(w*.55,.34)
        return [bar(0,0,t,1),bar(t*.5,0,w-rx,v),bar(t*.5,1-v,w-rx,1),ring(w-rx,.5,rx,.5,t,v,-90,90)]
    if ch == '&':
        return [ring(w*.45,.775,w*.27,.235,t*.92,v),ring(w*.42,.26,w*.42,.27,t,v,62,372),
                slant(w-1.3*t,w,0,w*.24,w*.24+1.25*t,.66),slant(w*.2,w*.2+1.3*t,.42,w*.5,w*.5+1.2*t,.66)]
    if ch in 'O0':
        return [ring(half,.5,half,.51,t,v)]
    if ch == 'G':
        return [ring(half,.5,half,.51,t,v,36,352),bar(w*.5,.37,w-.01,.37+v)]
    if ch == 'S':
        ry = (1+v)/4
        return [ring(half,1-ry,half,ry,t,v,20,270),ring(half,ry,half,ry,t,v,-160,90)]
    if ch == 's':
        ry = (h+r)/4
        return [ring(half,h-ry,half,ry,s,r,20,270),ring(half,ry,half,ry,s,r,-160,90)]
    if ch in 'RP':
        ry = .29
        rx = min(w*.5,.33)
        loop = [bar(0,0,t,1),bar(t*.5,1-v,w-rx,1),bar(t*.5,1-2*ry,w-rx,1-2*ry+v),
                ring(w-rx,1-ry,rx,ry,t,v,-90,90)]
        return loop+([slant(w-1.2*t,w+.01,0,w*.36,w*.36+1.15*t,.46)] if ch=='R' else [])
    if ch == 'A':
        return [slant(0,1.1*t,0,half-.6*t,half+.5*t,1),slant(w-1.1*t,w,0,half-.5*t,half+.6*t,1),
                bar(w*.22,.19,w*.78,.19+.85*v)]
    if ch == 'M':
        return [bar(0,0,t*.95,1),bar(w-t*.95,0,w,1),slant(half-.5*t,half+.5*t,.16,0,1.15*t,1),
                slant(half-.5*t,half+.5*t,.16,w-1.15*t,w,1)]
    if ch == 'N':
        return [bar(0,0,t,1),bar(w-t,0,w,1),slant(w-1.2*t,w,0,0,1.2*t,1)]
    if ch == 'W':
        q = w*.27
        return [slant(q-.52*t,q+.52*t,0,0,1.02*t,1),slant(q-.52*t,q+.52*t,0,half-.5*t,half+.5*t,1),
                slant(w-q-.52*t,w-q+.52*t,0,half-.5*t,half+.5*t,1),slant(w-q-.52*t,w-q+.52*t,0,w-1.02*t,w,1)]
    if ch == 'X':
        return [slant(0,1.2*t,0,w-1.2*t,w,1),slant(w-1.2*t,w,0,0,1.2*t,1)]
    if ch == 'T':
        return [bar(0,1-v,w,1),bar(half-t/2,0,half+t/2,1)]
    if ch == 'H':
        return [bar(0,0,t,1),bar(w-t,0,w,1),bar(t*.5,.5-v/2,w-t*.5,.5+v/2)]
    if ch == 'I':
        return [bar(0,0,w,1)]
    if ch == 'L':
        return [bar(0,0,t,1),bar(0,0,w,v)]
    if ch in 'EF':
        rows = [(1-v,w),(.5-v*.45,w*.86)]+([(0,w)] if ch=='E' else [])
        return [bar(0,0,t,1),*(bar(t*.5,y,x,y+v) for y,x in rows)]
    if ch == 'c':
        return [ring(half,h/2,half,h/2+.01,s,r,45,315)]
    if ch == 'o':
        return [ring(half,h/2,half,h/2+.01,s,r)]
    if ch == 'b':
        return [ring(half,h/2,half,h/2+.01,s,r),bar(0,0,s,1)]
    if ch == 'p':
        return [ring(half,h/2,half,h/2+.01,s,r),bar(0,-.24,s,h)]
    if ch == 'y':
        return [slant(half-.55*s,half+.55*s,.1,0,1.1*s,h),slant(w*.24,w*.24+1.1*s,-.24,w-1.1*s,w,h)]
    if ch == 'i' and series == 'C':
        return [bar(0,0,w,h),([(half+.095*cos(i*pi/10),.905+.095*sin(i*pi/10)) for i in range(20)],[])]
    if ch == 'l' and series == 'C':
        return [bar(0,0,w,1)]
    if ch == 'i':
        return [bar(0,0,w,h),bar(0,.83,w,1)]
    if ch == 'l':
        return [bar(0,.18,s,1),ring(.24,.22,.24,.22,s,r,180,270),bar(.24,0,max(w,.26),r)]
    if ch == 't':
        x = w*.16
        return [bar(x,.2,x+s,.99),bar(0,h-r,w,h),ring(x+.27,.24,.27,.24,s,r,180,270),bar(x+.26,0,w*.95,r)]
    if ch == 'd':
        return [ring(half,h/2,half,h/2+.01,s,r),bar(w-s,0,w,1)]
    if ch == 'g':
        return [ring(half,h/2,half,h/2+.01,s,r),bar(w-s,-.05,w,h),ring(half,-.05,half,.28,s,r,-88,0)]
    if ch == 'a':
        return [bar(w-s,0,w,.48),ring(half,h-.27,half,.28,s,r,0,158),ring(half,.23,half,.24,s,r*.8)]
    if ch == 'e':
        return [ring(half,h/2,half,h/2+.01,s,r,0,318),bar(s*.5,h/2-.07,w-.012,h/2+.06)]
    if ch == 'r':
        return [bar(0,0,s,h),ring(w*.82,h-.33,w*.82,.34,s,r,68,180)]
    if ch == 'n':
        return [bar(0,0,s,h),ring(half,h-.34,half,.35,s,r,0,180),bar(w-s,0,w,h-.33)]
    if ch == 'v':
        return [slant(half-.58*s,half+.5*s,0,0,1.12*s,h),slant(half-.5*s,half+.58*s,0,w-1.12*s,w,h)]
    if ch == '1':
        x = w-t
        return [bar(x,0,w,1),([(0,.7),(x+.01,.8),(x+.01,1),(w-t*.7,1),(0,.86)],[])]
    if ch == '2':
        return [ring(half,.69,half,.32,t,v,-28,165),bar(0,0,w,v),
                slant(0,1.35*t,v*.8,w*.62,w*.97,.56)]
    if ch == '5':
        return [bar(w*.1,1-v,w*.95,1),bar(w*.1,.5,w*.1+t,1),ring(half,.325,half,.335,t,v,-158,142)]
    if ch == '6':
        return [ring(half,.315,half,.325,t,v),ring(half*1.25,.34,half*1.25,.67,t,v,82,180)]
    if ch == '9':
        return [([(w-x,1-y) for x,y in outer],[[(w-x,1-y) for x,y in hole] for hole in holes])
                for outer,holes in shapes('6',w,series)]
    if ch == '7':
        return [bar(0,1-v,w,1),slant(w*.2,w*.2+1.12*t,0,w-1.12*t,w,1-v*.5)]
    if ch == '8':
        return [ring(half,.735,half*.93,.275,t,v),ring(half,.285,half,.295,t,v)]
    raise ValueError(ch)


def letters(o, x, base, height, row, mat='white', series='EM', label='legend', side=1, rotation=None, low=.75, tall=1):
    """Row of (character, centre, width) in metres on the sign face.

    `low` and `tall` are the heights of the lowercase loops and of the stems above them, in capitals. Newer boards have larger ones."""
    for ch,centre,width in row:
        rise = (lambda v: v*low/.75 if v<.75 else low+(v-.75)*(tall-low)/.25) if ch.islower() else (lambda v: v)
        # Strokes overlap, so each lies a hair above the one before.
        for k,(outer,holes) in enumerate(shapes(ch,width/height,series)):
            def place(loop):
                return [(centre-width/2+u*height,rise(v)*height) for u,v in loop]
            panel(o,label,mat,x+.0004*k,base,place(outer),side,holes=[place(loop) for loop in holes],rotation=rotation)
