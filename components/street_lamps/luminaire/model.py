"""Rounded aluminium fixture on a short neck, and dark deep-body fixture on a long arm, each with a photocell."""
import numpy as np
from components.traffic_signs.panel.model import rectangle, panel, Matrix, pi


# The short fixture, fitted to its outline in 850 photos of 22 lamps: length, width, width at the back, length of the
# taper at the back, length of the round front, height of the back and of the front half.
LENGTH, WIDTH, BACK, TAPER, ROUND, REAR, FRONT = .53, .25, .12, .10, .09, .10, .07
BASE = 9.148     # underside above the foot of the column
CELL = .22       # photocell, from the back
# Half of a cross-section, bottom to top, as shares of the half width and of the height.
SECTION = (.86,0), (1,.14), (1,.5), (.86,.84), (.5,1)


def shell(o,x,z,mat,path):
    """Closed housing: narrow at the back, round at the front, higher over the driver than over the lamps."""
    s = np.unique(np.concatenate([TAPER*np.linspace(0,1,5),np.linspace(TAPER,LENGTH-ROUND,9),
                                  LENGTH-ROUND*(1-np.sin(np.linspace(0,pi/2,7)))]).round(5))
    end = np.clip((s-LENGTH+ROUND)/ROUND,0,1)
    half = np.where(s<TAPER,BACK+(WIDTH-BACK)*np.sin(np.clip(s/TAPER,0,1)*pi/2),WIDTH)/2
    half = half*np.sqrt(np.clip(1-end**2.4,.03,1))
    m = np.clip((s/LENGTH-.42)/.16,0,1)
    height = (REAR+(FRONT-REAR)*m*m*(3-2*m))*(1-.35*end**2)*np.minimum(1,.75+5*s)
    ring = [*SECTION,*((-a,b) for a,b in reversed(SECTION))]
    n = len(ring)
    verts = [(x+a,y*w,z+b*h) for a,w,h in zip(s,half,height) for y,b in ring]
    last = len(verts)-n
    faces = [(i+j,i+(j+1)%n,i+n+(j+1)%n,i+n+j) for i in range(0,last,n) for j in range(n)]
    o.add('housing',mat,verts,[tuple(reversed(range(n))),tuple(range(last,last+n)),*faces],path)
    o.smooth.add('housing')
    return z+float(np.interp(CELL,s,height))


def short(o,x,rise):
    path = 'lighting/luminaire'
    z = BASE+rise
    top = shell(o,x,z,'aluminium',path)
    o.post('photocell','zinc',x+CELL,0,top-.01,top+.075,.04,.036,path=path)
    o.box('door','aluminium',(x+.168,0,z-.002),(.17,.2,.008),path=path)
    for y in (-.056,.056):
        o.box('diffuser','trim',(x+.382,y,z-.003),(.21,.078,.01),path=path)
        o.box('clip','zinc',(x+.268,y,z-.005),(.014,.05,.014),path=path)
        for j in range(5):
            o.box('optic','pane',(x+.302+.04*j,y,z-.01),(.032,.06,.006),path=path)


def luminaire(o,long_arm,rise=0,x=.13):
    """x: back of the short fixture, from the axis of the column."""
    if not long_arm:
        return short(o,x,rise)
    path='lighting/luminaire'
    rot=Matrix.Rotation(-pi/2,3,'Y')
    x,length,wide,mat=.905,.69,.33,'iron'
    for label,h,w,l,r,d in [('door',9.161,wide,length,.049,.025),
                            ('housing',9.186,wide+.004,length+.012,.06,.083),
                            ('cap',9.269,wide-.026,length-.033,.054,.018)]:
        panel(o,label,mat,h+rise,0,rectangle(w,l,r),depth=d,path=path,rotation=rot,origin=(x,0,0))
    cap=9.287+rise
    o.post('socket','slate',x-.063,0,cap,cap+.04,.046,path=path)
    o.post('photocell','zinc',x-.063,0,cap+.04,cap+.092,.04,.037,path=path)
    for j in range(6):
        o.box('fin',mat,(x+.029+.026*j,0,cap+.009),(.009,.211,.018),path=path)
    for y in (-.063,.063):
        o.box('diffuser','trim',(x+.042,y,9.155+rise),(.281,.109,.013),path=path)
        for j in range(5):
            o.box('optic','pane',(x-.06+.051*j,y,9.146+rise),(.037,.082,.006),path=path)
