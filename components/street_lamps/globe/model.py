"""Town walk lights. Height is to the crown of the opal lens."""
from components.street_lamps.pole.foundation import cast_base, grade, pier
from parts import Instance, Matrix, base, cos, pi, sin, site
from components.traffic_signs.panel.model import panel


def banner(o):
    for z in (1.91,2.97):
        o.post('staff_clamp','iron',0,0,z-.028,z+.028,.082,n=20)
        o.rod('staff','iron',(0,0,z),(.677,0,z),.016,path='street_lamp/arm')
        o.rod('button','metal',(.662,0,z),(.684,0,z),.021,path='street_lamp/arm')
    o.box('banner','navy',(.369,0,2.44),(.51,.009,1.052),path='misc')
    # Block M on the two sides of the cloth.
    half=[(0,.028),(-.068,.116),(-.186,.116),(-.186,.069),(-.151,.069),
          (-.151,-.069),(-.186,-.069),(-.186,-.116),(-.045,-.116),(-.045,-.069),
          (-.08,-.069),(-.08,.014),(0,-.078)]
    for side in (-1,1):
        panel(o,'block_m','logo',.0046,2.624,half+[(-x,y) for x,y in half[-2:0:-1]],
              rotation=Matrix.Rotation(side*pi/2,3,'Z'),origin=(.369,0,0),path='misc')
        word=o.text('city',(.369,side*.006,2.372),.221,'white','misc')
        word.rotation_euler.z=pi if side==1 else 0
        o.box('rule','trim',(.369,side*.005,2.195),(.376,.0008,.007),path='misc')


def globes():
    for i,(x,y) in enumerate(site['globes'],1):
        o=Instance('globe','street_lamp/pole',base((x,y)),pi/2 if i<=4 else -pi/2)
        z=site['globe_crowns'][i-1]-.253
        # Stepped cast shoe, socket, access outlet and untapered pole.
        h = grade(o)+site['globe_exposure'][i-1]
        pier(o,h,.215)
        profile = [(0,.204),(.021,.204),(.029,.194),(.037,.188),(.048,.188),
                   (.056,.176),(.062,.166),(.074,.164),(.080,.155),(.093,.136),
                   (.119,.113),(.147,.102),(.158,.102),(.166,.111),(.179,.111),
                   (.187,.096),(.199,.088),(.206,.086),(.215,.069)]
        cast_base(o,'shoe','iron',[(h+a,r) for a,r in profile],48)
        o.post('cast_iron','iron',0,0,h+.215,z-.34,.064,n=32)
        for a,b,r,s in [(z-.34,z-.308,.078,.078),(z-.308,z-.256,.075,.113),
                        (z-.256,z-.226,.121,.121)]:
            o.post('cast_iron','iron',0,0,a,b,r,s,24)
        o.box('outlet','iron',(-.091,0,.612),(.094,.09,.138))
        o.box('outlet_cover','slate',(-.139,0,.612),(.014,.097,.133))
        path='street_lamp/luminaire'
        clear = i in site['clear_globes']
        if clear:   # the lamp shows through the glass
            o.post('lamp','trim',0,0,z-.2,z+.02,.045,n=16,path=path)
        for k in range(20):
            a,b=pi*(k/20-.5),pi*((k+1)/20-.5)
            o.post('glass' if clear else 'opal','clear' if clear else 'trim',0,0,z+.253*sin(a),z+.253*sin(b),
                   max(.002,.253*cos(a)),max(.002,.253*cos(b)),40,path)
        o.post('belt','iron',0,0,z-.021,z+.026,.271,n=40,path=path)
        o.post('lip','iron',0,0,z+.025,z+.037,.278,.26,40,path)
        for j in range(6):
            az=j*pi/3
            def rib(t):
                r=.257*cos(t)
                return r*cos(az),r*sin(az),z+.257*sin(t)
            for k in range(8):
                o.rod('rib','iron',rib(-1.12+.14*k),rib(-.98+.14*k),.011,n=8,path=path)
        if i in site['banner_lamps']:
            banner(o)
        o.finish()
