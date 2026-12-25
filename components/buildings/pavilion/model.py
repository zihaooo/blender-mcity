"""Buildings / pavilion. Dimensions in metres. Local +X points at the road along the ridge."""
from mcity.blender.parts import Instance, Matrix, Vector, ground, site

HALF = 2.68       # post rows off the ridge line
ROWS = (-2.395,0,2.395)


def pavilion():
    x,y,z = site['pavilion']
    o = Instance('pavilion',(x,y,z),-.634)
    floor = ground(x,y)-z+.03
    eave,ridge,run = 2.96,4.55,3.11
    slope = (ridge-eave)/run
    for k in (-1,1):
        for u in ROWS:
            o.post('pier','concrete',u,k*HALF,-.3,.78,.3,n=28)
            o.box('post','bronze',(u,k*HALF,1.87),(.11,.11,2.2))
            o.beam('knee','wood',(u,k*HALF,2.35),(u,k*2.02,3.08),.1)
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
    o.box('slab','concrete',(0,0,floor-.12),(5.6,6.4,.24))
    # Cycle rack beside the front piers, and what stands under the roof.
    for i in range(9):
        w = -2.2+i*.23
        for v in (0,.55):
            o.rod('rack','iron',(2.15-v,w,floor),(2.15-v,w,.82),.022)
        o.rod('rack','iron',(2.15,w,.82),(1.6,w,.82),.022)
    for h in (floor+.12,.82):
        for v in (0,.55):
            o.rod('rack','iron',(2.15-v,-2.2,h),(2.15-v,-.36,h),.022)
    o.post('cylinder','zinc',1.15,-.67,floor,1.25,.12,n=20)
    o.post('cylinder_neck','zinc',1.15,-.67,1.25,1.42,.1,.03,20)
    o.box('red_chest','oxide',(1.37,2.6,.36),(1.5,.6,.72))
    o.box('chest_lid','oxide',(1.37,2.6,.75),(1.54,.64,.06))
    o.post('heater_base','zinc',-2.6,-1.61,floor,.95,.22,n=20)
    o.post('heater_stem','zinc',-2.6,-1.61,.95,2.1,.035)
    o.post('heater_cap','metal',-2.6,-1.61,2.1,2.26,.45,.08,28)
    o.finish()
