"""Buildings / pavilion. Dimensions in metres. Local +X points at the road along the ridge."""
from components.street_lamps.pole.foundation import finished_surface
from mcity.blender.parts import Instance, Matrix, Vector, np, site

HALF = 2.68       # post rows off the ridge line
ROWS = (-2.395,0,2.395)
FRONT, REAR, SIDE = 2.53, -2.80, 3.0     # edges of the floor slab. Its front edge lies behind the faces of the front piers, July g1229/2 and g1249/2.


def post_gear(o):
    """What hangs on the posts, from July g1160/2, g1229/2, g1236/2, g1249/2, g1267/5 and g4397/2."""
    face = .0625
    for k in (-1,1):
        o.box('tag','ply',(ROWS[2]+face+.004,k*HALF,2.65),(.008,.065,.13))
        # Rain pipe from the gutter to the back of the rear post.
        y = k*(HALF+.09)
        o.tube('rain_pipe','iron',[(-2.98,k*3.06,2.93),(-2.98,k*3.06,2.87),(-2.93,k*3.02,2.82),(-2.66,k*2.81,2.72),(-2.56,y,2.66),(-2.53,y,2.58),(-2.53,y,.35)],.033,12)
    # Notice on the left front post: only its heading can be read.
    x = ROWS[2]+face+.006
    o.box('notice','white',(x,-2.71,2.335),(.008,.375,.275))
    o.box('notice_band','route_blue',(x+.005,-2.71,2.42),(.003,.35,.075))
    o.text('NOTICE',(x+.008,-2.71,2.42),.062)
    for z,w in ((2.335,.27),(2.285,.31),(2.235,.17)):
        o.box('notice_print','print_ink',(x+.005,-2.71,z),(.002,w,.022))
    o.box('switch_box','white',(2.42,HALF-face-.035,1.60),(.10,.07,.15))
    o.box('gauge_plate','case_grey',(face+.006,HALF,2.17),(.012,.105,.50))
    o.box('outlet_box','radio_grey',(-.03,HALF+face+.045,1.645),(.16,.09,.23))
    o.tube('conduit','zinc',[(-.03,HALF+face+.02,1.76),(-.03,HALF+face+.02,2.90)],.012,8)
    o.box('sensor','white',(ROWS[0]+face+.02,HALF,2.545),(.04,.07,.08))
    o.box('sensor','white',(face+.02,-HALF-.02,2.38),(.04,.07,.09))
    # Dark box on an arm at the left rear post, and the loose cable that hangs down behind it.
    o.beam('arm','iron',(ROWS[0],-HALF,2.53),(-2.31,-2.20,2.53),.03)
    o.box('speaker','slate',(-2.30,-2.305,2.415),(.16,.30,.28))
    o.tube('cable','rubber',[(-2.34,-2.76,2.62),(-2.33,-2.77,2.40),(-2.31,-2.80,2.15),(-2.31,-2.80,1.85),(-2.33,-2.77,1.50),(-2.32,-2.79,1.20),(-2.29,-2.85,1.02),(-2.29,-2.90,.94)],.016,8)


def pavilion():
    x,y,z = site['pavilion']
    o = Instance('pavilion',(x,y,z),-.634)
    turn = Matrix.Rotation(-.634,3,'Z')
    def level(u,v):
        """Top of the slab, 2 cm above the ground."""
        p = Vector((x,y,z+40))+turn@Vector((u,v,0))
        return finished_surface().ray_cast(p,(0,0,-1),80)[0].z-z+.02
    eave,ridge,run = 2.96,4.55,3.11
    slope = (ridge-eave)/run
    for k in (-1,1):
        for u in ROWS:
            o.post('pier','concrete',u,k*HALF,-.3,.78,.3,n=28)
            o.box('post','driftwood' if u>1 else 'bronze',(u,k*HALF,1.87),(.125,.125,2.2))
        o.box('plate','bronze',(0,k*HALF,2.98),(5.0,.14,.2))
        o.box('roof','roofing',(0,run*k/2,(eave+ridge)/2-.05),(5.35,run*(1+slope*slope)**.5+.05,.09),
              Matrix.Rotation(-k*.4726,3,'X'))
    # Scissor trusses. The two gables carry king posts, webs and a collar.
    for u in (-2.6,*ROWS,2.6):
        gable = abs(u)>2.5
        for k in (-1,1):
            o.beam('verge' if gable else 'rafter','bronze' if not gable else 'driftwood',
                   (u,0,ridge-.12),(u,k*run,eave-.12),.06,.2)
            o.beam('scissor','driftwood',(u,k*HALF,3.02),(u,0,3.86),.06,.14)
            for w in (.36,.68):
                low,high = 3.86-(.84*w),ridge-.12-w*HALF*slope
                o.beam('web','driftwood',(u,k*HALF*w,low),(u,k*HALF*w,high),.05,.09)
        o.box('king_post','driftwood',(u,0,4.14),(.06,.12,.6))
        o.beam('collar','driftwood',(u,-1.35,3.79),(u,1.35,3.79),.05,.1)
    o.box('ridge','roofing',(0,0,ridge+.01),(5.36,.24,.05))
    # Roadside units hang on the front gable.
    x0 = 2.7
    o.box('radio','white',(x0+.05,.45,4.07),(.1,.2,.4),path='roadside_unit/antenna')
    for v in (-.57,-.41):
        o.box('antenna','cream',(x0+.02,v,3.69),(.07,.1,.62),path='roadside_unit/antenna')
    o.box('junction','white',(x0-.1,-.12,3.85),(.16,.25,.2))
    # The slab follows the ground, which is not a plane.
    us,vs = np.linspace(REAR,FRONT,15),np.linspace(-SIDE,SIDE,15)
    n,m = len(us),len(us)*len(vs)
    top = [(i*n+j,(i+1)*n+j,(i+1)*n+j+1,i*n+j+1) for i in range(n-1) for j in range(n-1)]
    rim = [*range(0,m,n),*range(m-n+1,m),*range(m-n-1,0,-n),*range(n-2,0,-1)]
    o.add('slab','concrete',[Vector((u,v,level(u,v)+h)) for h in (0,-.26) for u in us for v in vs],
          [*top,*(tuple(m+i for i in f[::-1]) for f in top),*((a,a+m,b+m,b) for a,b in zip(rim,[*rim[1:],rim[0]]))])
    # Rack of six frames of square tube beside the front piers, and what stands under the roof.
    for i in range(6):
        w = -2.42+i*.372
        for u in (2.15,1.24,.34):
            foot = level(u,w)
            o.box('rack','iron',(u,w,(foot+.79)/2),(.055,.055,.79-foot))
        front,back = level(2.15,w),level(.34,w)
        for h in (.05,.40,.765):
            o.beam('rack','iron',(2.12,w,front+(.79-front)*h/.79),(.37,w,back+(.79-back)*h/.79),.045,.05)
    o.post('cylinder','zinc',1.10,-.62,level(1.1,0),1.25,.145,n=24)
    o.post('cylinder_neck','zinc',1.10,-.62,1.25,1.42,.12,.03,20)
    o.box('red_chest','oxide',(1.37,2.6,.36),(1.5,.6,.72))
    o.box('chest_lid','oxide',(1.37,2.6,.75),(1.54,.64,.06))
    o.post('heater_base','zinc',-2.68,-1.64,level(-2.68,0)-.05,1.06,.22,n=20)
    o.post('heater_stem','zinc',-2.68,-1.64,1.06,2.2,.035)
    o.post('heater_cap','metal',-2.68,-1.64,2.17,2.29,.45,.30,28)
    o.post('heater_cap','metal',-2.68,-1.64,2.29,2.40,.30,.08,28)
    post_gear(o)
    o.finish()
