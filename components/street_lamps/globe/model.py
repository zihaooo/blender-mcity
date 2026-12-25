"""Town walk lights: globe on a slim tapered pole with a cast shoe. `globe_tops` are MAP heights of the globes."""
from components.street_lamps.pole.foundation import cast_base, grade, pier
from mcity.blender.parts import Instance, Matrix, Vector, base, cos, pi, sin, site
from components.traffic_signs.panel.model import panel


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


# Radius of the globe, and of the tapered pole at its foot and at its head.
RADIUS = .246
POLE = .071,.053
# Outline of the cast shoe as (height, radius), read from its silhouette in close views of lamps 1, 6 and 9.
SHOE = [(0,.206),(.034,.208),(.036,.201),(.044,.201),(.046,.212),(.058,.216),(.072,.214),(.078,.205),(.086,.203),(.1,.19),
        (.115,.166),(.145,.141),(.17,.122),(.185,.113),(.198,.112),(.2,.125),(.212,.129),(.226,.126),(.242,.119),(.252,.12),(.259,.112),(.262,.096)]
# Lamp 10 stands on another one: a drum with a round shoulder, a waist, and a bell that ends in a ring.
DRUM = [(0,.2),(.006,.205),(.075,.205),(.08,.201),(.1,.199),(.12,.192),(.14,.178),(.16,.158),(.18,.138),(.2,.118),(.212,.107),
        (.222,.107),(.23,.118),(.242,.127),(.262,.128),(.28,.118),(.31,.096),(.34,.082),(.37,.072),(.41,.063),(.435,.06),(.44,.068),
        (.46,.068),(.465,.058)]


def lean(o,shift,foot,head):
    """Move all parts sideways in proportion to their height, by `shift` at the height `head`."""
    shift = o.inv @ Vector((*shift,0))
    at = lambda z: shift*max(z-foot,0)/(head-foot)
    for verts,_ in o.parts.values():
        verts[:] = [Vector(p)+at(p[2]) for p in verts]
    for child in o.obj.children:
        child.location += at(child.location.z)


def globes():
    for i,((x,y),top,shift) in enumerate(zip(site['globes'],site['globe_tops'],site['globe_lean'],strict=True),1):
        o=Instance('globe',base((x,y)),pi/2 if i<=4 else -pi/2)
        z=top-o.start.z-RADIUS
        clear = i in site['clear_globes']
        h = grade(o)+site['globe_exposure'][i-1]
        pier(o,h,.215 if clear else .23)
        shoe = DRUM if clear else SHOE
        cast_base(o,'shoe','iron',[(h+a,r) for a,r in shoe],48)
        o.smooth.add('shoe')
        foot,head = (.058,.05) if clear else POLE
        o.post('pole','iron',0,0,h+shoe[-1][0]-.02,z-.34,foot,head,32)
        for a,b,r,s in [(z-.34,z-.308,.078,.078),(z-.308,z-.256,.075,.113),
                        (z-.256,z-.226,.121,.121)]:
            o.post('cast_iron','iron',0,0,a,b,r,s,24)
        if not clear:
            o.box('outlet','iron',(-.091,0,h+.51),(.094,.09,.138))
            o.box('outlet_cover','slate',(-.139,0,h+.51),(.014,.097,.133))
        path='lighting/luminaire'
        if clear:   # the lamp shows through the glass
            o.post('lamp','trim',0,0,z-.2,z+.02,.045,n=16,path=path)
        for k in range(20):
            a,b=pi*(k/20-.5),pi*((k+1)/20-.5)
            o.post('glass' if clear else 'opal','clear' if clear else 'trim',0,0,z+RADIUS*sin(a),z+RADIUS*sin(b),
                   max(.002,RADIUS*cos(a)),max(.002,RADIUS*cos(b)),40,path)
        o.post('belt','iron',0,0,z-.021,z+.026,.264,n=40,path=path)
        o.post('lip','iron',0,0,z+.025,z+.037,.271,.253,40,path)
        for j in range(6):
            az=j*pi/3
            def rib(t):
                r=(RADIUS+.004)*cos(t)
                return r*cos(az),r*sin(az),z+(RADIUS+.004)*sin(t)
            for k in range(8):
                o.rod('rib','iron',rib(-1.12+.14*k),rib(-.98+.14*k),.011,n=8,path=path)
        if str(i) in site['banner_lamps']:
            banner(o,z+RADIUS,site['banner_lamps'][str(i)])
        lean(o,shift,h,z)
        o.finish()
