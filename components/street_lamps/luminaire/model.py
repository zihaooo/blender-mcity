"""Two street-lamp heads: a slim aluminium roadway light with a tall photocell, and a dark rectangular area light.

`top` is the height of the column in the frame of the lamp."""
import numpy as np
from components.traffic_signs.panel.model import panel
from mcity.blender.parts import Matrix, Vector, pi

PATH = 'lighting/luminaire'

# The roadway light, fitted to its outline in 850 photos of 22 lamps: length, width, width at the back, length of the
# taper at the back, length of the round front, height of the back and of the front half.
LENGTH, WIDTH, BACK, TAPER, ROUND, REAR, FRONT = .53, .25, .11, .12, .09, .10, .07
UNDERSIDE = .172     # below the end of the column
CELL = .2            # photocell, from the back
# Half of a cross-section, bottom to top, as shares of the half width and of the height.
SECTION = (.86,0), (1,.14), (1,.5), (.86,.84), (.5,1)

# The area light: length, width, height, distance of its back from the axis of the column, tilt against its arm in degrees.
AREA = .65, .34, .08, .6, 2.


def loft(o,label,mat,x,z,stations,section):
    """Closed shell through cross-sections at the stations (distance from the back, half width, height)."""
    ring = [*section,*((-a,b) for a,b in reversed(section))]
    n = len(ring)
    verts = [(x+a,y*w,z+b*h) for a,w,h in stations for y,b in ring]
    last = len(verts)-n
    faces = [(i+j,i+(j+1)%n,i+n+(j+1)%n,i+n+j) for i in range(0,last,n) for j in range(n)]
    o.add(label,mat,verts,[tuple(reversed(range(n))),tuple(range(last,last+n)),*faces],PATH)
    o.smooth.add(label)


def plate(o,label,mat,outline,z,depth):
    """Flat piece below z with an outline in (x, y)."""
    # panel() draws the outline as (its -y, height); this turn lays it flat.
    turn = Matrix(((0,0,1),(0,1,0),(-1,0,0)))
    panel(o,label,mat,0,0,[(y,x) for x,y in outline],depth=depth,path=PATH,rotation=turn,origin=(0,0,z))


def tip(o,tilt,pivot,paths=(PATH,)):
    """Turn the finished parts of these collections up by tilt degrees about the pivot."""
    turn, pivot = Matrix.Rotation(-tilt*pi/180,3,'Y'), Vector(pivot)
    for key,(verts,_) in o.parts.items():
        if key[0] in paths:
            verts[:] = [pivot+turn @ (Vector(p)-pivot) for p in verts]


def roadway_light(o,x,top):
    """Narrow at the back, round at the front, higher over the driver than over the lamps. x: its back, from the axis of the column."""
    z = top-UNDERSIDE
    s = np.unique(np.concatenate([TAPER*np.linspace(0,1,5),np.linspace(TAPER,LENGTH-ROUND,9),
                                  LENGTH-ROUND*(1-np.sin(np.linspace(0,pi/2,7)))]).round(5))
    end = np.clip((s-LENGTH+ROUND)/ROUND,0,1)
    half = np.where(s<TAPER,BACK+(WIDTH-BACK)*np.clip(s/TAPER,0,1)**.85,WIDTH)/2
    half = half*np.sqrt(np.clip(1-end**2.4,.03,1))
    m = np.clip((s/LENGTH-.42)/.16,0,1)
    height = (REAR+(FRONT-REAR)*m*m*(3-2*m))*(1-.35*end**2)*np.minimum(1,.75+5*s)
    loft(o,'housing','aluminium',x,z,list(zip(s,half,height)),SECTION)
    cell = z+float(np.interp(CELL,s,height))
    o.post('photocell','trim',x+CELL,0,cell-.01,cell+.028,.041,n=20,path=PATH)
    o.post('photocell','trim',x+CELL,0,cell+.028,cell+.085,.036,.034,20,PATH)
    o.post('photocell','trim',x+CELL,0,cell+.085,cell+.1,.034,.018,20,PATH)
    o.box('door','metal',(x+.18,0,z-.002),(.2,.2,.008),path=PATH)
    # The lens fills the front half of the underside: a U that is closed at the front, with a dark strip in its middle.
    a,b,c,d,e = x+.285,x+.512,x+.455,.112,.032
    plate(o,'lens','trim',[(a,-d),(b-.062,-d),(b-.02,-d+.03),(b,-d+.068),(b,d-.068),(b-.02,d-.03),(b-.062,d),(a,d),
                           (a,e),(c,e),(c,-e),(a,-e)],z+.002,.012)
    o.box('slot','metal',((a+c)/2,0,z-.001),(c-a,2*e,.008),path=PATH)


def area_light(o,top):
    """Flat box with chamfered rear corners and a round front edge, a square window of five lens strips, and wattage labels."""
    length,width,height,back,tilt = AREA
    z = top-.075
    bend = np.linspace(0,pi/2,6)[1:]
    stations = [(0,.125,height*.85),(.045,width/2,height),(length-.075,width/2,height)]
    stations += [(length-.075+.075*np.sin(t),width/2-.012*(1-np.cos(t)),height*(.4+.6*np.cos(t))) for t in bend]
    loft(o,'housing','iron',back,z,stations,((.97,0),(1,.1),(1,.88),(.95,1)))
    w0,w1 = back+.295,back+.605
    o.box('window','slate',((w0+w1)/2,0,z),(w1-w0,.262,.012),path=PATH)
    for j in range(5):
        o.box('lens','trim',(w0+.033+.061*j,0,z-.005),(.05,.236,.01),path=PATH)
    for s in (-1,1):
        o.box('label','white',(back+.36,s*(width/2+.0005),z+.046),(.1,.003,.055),path=PATH)
    o.box('label','white',(back+length-.004,0,z+.02),(.012,.1,.03),path=PATH)
    tip(o,tilt,(back,0,z))
