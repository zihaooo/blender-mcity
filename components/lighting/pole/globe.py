"""Town walk lights: globe on a slim tapered pole with a cast shoe. `globe_tops` are MAP heights of the globes."""
from components.lighting.pole.foundation import cast_base, lean, pier
from components.lighting.pole.model import weather_cover
from math import asin, radians
from mcity.blender.parts import Instance, Matrix, Vector, base, cos, pi, sin, site
from components.shared.panel.model import panel
from components.shared.turned import ring, turned


def banner(o,crown,inner):
    """Cloth of 61 x 120 cm between two staffs. `inner` is the distance of its near edge from the pole axis."""
    arm,cloth = 'lighting/arm','lighting/banner'
    x,mid = inner+.305,crown-1.29
    for z in (crown-.69,crown-1.89):
        for dz in (-.034,.034):
            o.post('strap','zinc',0,0,z+dz-.008,z+dz+.008,.067,n=32)
        o.box('bracket','zinc',(.082,0,z),(.04,.034,.084))
        o.rod('staff','iron',(.09,0,z),(inner+.635,0,z),.012,path=arm)
        o.rod('button','zinc',(inner+.63,0,z),(inner+.65,0,z),.016,path=arm)
    o.box('banner','navy',(x,0,mid),(.61,.028,1.215),path=cloth)
    # Block M on the two sides of the cloth.
    half=[(0,.034),(-.071,.14),(-.195,.14),(-.195,.083),(-.159,.083),
          (-.159,-.083),(-.195,-.083),(-.195,-.14),(-.047,-.14),(-.047,-.083),
          (-.084,-.083),(-.084,.017),(0,-.094)]
    for side in (-1,1):
        panel(o,'block_m','logo',.0146,crown-1.09,half+[(-u,v) for u,v in half[-2:0:-1]],
              rotation=Matrix.Rotation(side*pi/2,3,'Z'),origin=(x,0,0),path=cloth)
        for words,z,size in (('city',crown-1.44,.3),('UNIVERSITY OF MICHIGAN',crown-1.62,.042)):
            text=o.text(words,(x,side*.0155,z),size,'white',cloth)
            text.rotation_euler.z=pi if side==1 else 0


# Radius of the globe (outline above the band in 14 views per lamp and drive: 0.243 m in July, 0.247 m in November),
# and of the tapered pole at its foot and at its head.
RADIUS = .245
POLE = .071,.053
PATH = 'lighting/luminaire'
# Outline of the cast shoe as (height, radius), read from its silhouette in close views of lamps 1, 6 and 9.
SHOE = [(0,.206),(.034,.208),(.036,.201),(.044,.201),(.046,.212),(.058,.216),(.072,.214),(.078,.205),(.086,.203),(.1,.19),
        (.115,.166),(.145,.141),(.17,.122),(.185,.113),(.198,.112),(.2,.125),(.212,.129),(.226,.126),(.242,.119),(.252,.12),(.259,.112),(.262,.096)]
# Lamp 10 stands on another one: a drum with a round shoulder, a waist, and a bell that ends in a ring.
DRUM = [(0,.2),(.006,.205),(.075,.205),(.08,.201),(.1,.199),(.12,.192),(.14,.178),(.16,.158),(.18,.138),(.2,.118),(.212,.107),
        (.222,.107),(.23,.118),(.242,.127),(.262,.128),(.28,.118),(.31,.096),(.34,.082),(.37,.072),(.41,.063),(.435,.06),(.44,.068),
        (.46,.068),(.465,.058)]




def globe(o,label,mat,z,low,n=64):
    """The cover: one closed skin, cut off flat at the height `low` below its centre, inside the seat."""
    start = asin(low/RADIUS)
    steps = [start+(pi/2-start)*k/26 for k in range(26)]+[pi/2-.008]
    turned(o,label,mat,[(z+RADIUS*sin(a),RADIUS*cos(a)) for a in steps],n=n,path=PATH)


def bar(o,z,azimuth,line,width):
    """Rib of the cage in the plane of `azimuth`. line: (outer radius, height, inner radius, height) from top to bottom, about the globe centre."""
    c,s = cos(azimuth),sin(azimuth)
    verts = []
    for r1,h1,r2,h2 in line:
        for r,h,side in ((r1,h1,-1),(r1,h1,1),(r2,h2,1),(r2,h2,-1)):
            t = side*width/2
            verts.append((r*c-t*s,r*s+t*c,z+h))
    last = len(verts)-4
    faces = [(0,1,2,3),tuple(range(last+3,last-1,-1))]
    faces += [(k+i,k+4+i,k+4+(i+1)%4,k+(i+1)%4) for k in range(0,last,4) for i in range(4)]
    o.add('rib','iron',verts,faces,PATH)
    o.smooth.add('rib')


def cage(o,z,phase):
    """Band, six ribs with square lugs, seat and collar of the ten milky globes. The ribs stand 1 cm off the globe.
    Read in the close views n24 g05286/4, g08452/4, g02575/2, g03322/4 and fns g04973/2, g05057/2 (5 to 6 m away)."""
    turned(o,'cast_iron','iron',[(z-.362,.067),(z-.36,.069),(z-.264,.069),(z-.262,.067)],n=32)
    turned(o,'seat','iron',[(z-.27,.066),(z-.258,.082),(z-.238,.108),(z-.219,.131),(z-.213,.138),(z-.204,.138)],n=48,path=PATH)
    ring(o,'belt','iron',[(.249,z-.03),(.259,z-.03),(.259,z+.014),(.249,z+.014)],64,PATH)
    arc = [radians(-75*k/14) for k in range(15)]
    for j in range(6):
        a = phase+j*pi/3
        o.box('lug','iron',(.281*cos(a),.281*sin(a),z-.007),(.044,.044,.044),Matrix.Rotation(a,3,'Z'),PATH)
        bar(o,z,a,[(.276*cos(t),.276*sin(t),.256*cos(t),.256*sin(t)) for t in arc],.024)
        # Bolt through the foot of the rib.
        o.post('bolt','iron',.097*cos(a),.097*sin(a),z-.275,z-.25,.009,n=8,path=PATH)
    # Upright part inside, seen as a bright shape with streaks behind the lower half. Measured: on the axis, streaks within 8 cm of
    # it from the seat up to the band. Guessed: a fluted glass cylinder around the lamp, its twelve flutes and its closed top.
    flutes = [1-.05*(k%4==0) for k in range(48)]
    turned(o,'refractor','trim',[(z-.212,.074),(z-.03,.077),(z+.012,.074),(z+.03,.062),(z+.038,.04)],ribs=flutes,path=PATH)


# Lamp 10, a make of its own: outline of its four broad ribs, about the globe centre (fns g01504/2 and g00025/2, 15 m away).
CRADLE = [(.276,.036),(.276,0),(.27,-.05),(.259,-.09),(.231,-.15),(.192,-.215),(.135,-.272),(.075,-.306)]


def cradle(o,z,phase):
    """Cast cradle of lamp 10: four broad ribs that hug the glass, two flat rings, a round bowl, and the lamp under its cap."""
    turned(o,'cast_iron','iron',[(z-.36,.056),(z-.325,.056),(z-.312,.07),(z-.292,.108),(z-.264,.143),(z-.238,.166),(z-.218,.176),(z-.213,.17)],n=48)
    for h in (.024,-.029):
        r = (RADIUS**2-h*h)**.5
        ring(o,'belt','iron',[(r+.002,z+h-.013),(r+.016,z+h-.013),(r+.016,z+h+.013),(r+.002,z+h+.013)],64,PATH)
    for j in range(4):
        bar(o,z,phase+j*pi/2,[(r,h,r-.026*r/(r*r+h*h)**.5,h-.026*h/(r*r+h*h)**.5) for r,h in CRADLE],.064)
    o.post('lamp','trim',0,0,z-.23,z+.03,.05,n=24,path=PATH)
    turned(o,'lamp_cap','iron',[(z+.022,.07),(z+.026,.075),(z+.066,.075),(z+.072,.068)],n=32,path=PATH)


def globes():
    for i,((x,y),top,shift) in enumerate(zip(site['globes'],site['globe_tops'],site['globe_lean'],strict=True),1):
        o=Instance('globe',base((x,y)),pi/2 if i in site['north_globes'] else -pi/2)
        z=top-o.start.z-RADIUS
        clear = i in site['clear_globes']
        h = site['globe_footings'][i-1]-o.start.z
        pier(o,h,.215 if clear else .23,depth=.3)
        shoe = DRUM if clear else SHOE
        cast_base(o,'shoe','iron',[(h+a,r) for a,r in shoe],48)
        o.smooth.add('shoe')
        foot,head = (.058,.05) if clear else POLE
        o.post('pole','iron',0,0,h+shoe[-1][0]-.02,z-.34,foot,head,32)
        o.smooth.add('pole')
        if not clear:   # the socket faces the road; some lamps have a second one on the other side
            q = h+site['globe_outlets'][i-1]
            o.box('outlet','iron',(.099,0,q),(.078,.076,.108))
            o.box('outlet_cover','metal',(.143,0,q),(.014,.08,.115))
            if str(i) in site['globe_sockets']:
                z2,colour = site['globe_sockets'][str(i)]
                weather_cover(o,h+z2,.062,.195,colour)
        # Direction of the first rib, in MAP degrees from east. Both drives gave the same one within 1.5 degrees.
        phase = radians(site['globe_ribs'][i-1])-o.obj.rotation_euler.z
        if clear:
            cradle(o,z,phase)
            globe(o,'glass','clear',z,-.224)
        else:
            cage(o,z,phase)
            globe(o,'opal','trim',z,-.207)
        if str(i) in site['banner_lamps']:
            banner(o,z+RADIUS,site['banner_lamps'][str(i)])
        lean(o,shift,h,z)
        o.finish()
