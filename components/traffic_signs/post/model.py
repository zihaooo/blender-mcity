"""Traffic signs / post. Dimensions in metres."""
from mcity.blender.parts import Matrix, Vector, Instance, base, direction, pi, site
from components.traffic_signs.info.model import shuttle
from components.traffic_signs.stop.model import stop
from components.traffic_signs.regulatory.model import buses_only, give_way, keep, speed, one_way_sign, parking, no_parking, weight, children
from components.traffic_signs.guide.model import HEIGHT, IN, blade, bracket, cap
from components.traffic_signs.warning.model import warning, cross_ahead, share
from .strut import frame, stand, upright
from .support import bolted, footing, grade, joint, lean, mount, nested, seat, telescoped, width


def posted():
    feet = {(x,y):foot for x,y,*foot in site['leaning_posts']}
    backs = {(x,y):h for x,y,h in site['buses_only']}
    # Empty perforated uprights. top is their height above the bare ground.
    for x,y,az,top,*foot in site['bare_sign_posts']:
        o = Instance('bare_post',base((x,y)),direction(az))
        if foot==['sleeve']:        # the post is gone
            footing(o,grade(o),.875*.0254,top-grade(o))
        else:
            (bolted if foot==['bolted'] else mount)(o,top,width(x,y))
        if (x,y) in feet:
            lean(o,top,o.local(base(feet[x,y])))
        o.finish()
    # Light green U post with its anchor plate: foot xy, bearing of the plate, top in MAP metres. Measured at g4204/2, g4203/2, g3583/5.
    for x,y,az,top in site['green_posts']:
        o = Instance('bare_post',base((x,y)),direction(az))
        x1,y1,h = o.local(Vector(top))
        slab = lambda name,u,v,w,t,a,b: o.add(name,'green_dark',[(u+p*t/2+x1*z/h,v+q*w/2+y1*z/h,z) for z in (a,b) for p,q in ((-1,-1),(1,-1),(1,1),(-1,1))],
                                              [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
        slab('post',0,0,.016,.003,-.15,h)
        for q in (-1,1):
            slab('post',.0045,q*.0095,.003,.012,-.15,h)
            slab('post',.0110,q*.0120,.008,.003,-.15,h)
        slab('plate',-.003,0,.07,.003,-.06,.23)
        o.finish()
    chevrons = iter(site['chevron_width_in'])
    walkers = iter(site['walk_width_in'])
    parking_types = iter(site['parking_panels'])
    warnings = {'chevron','both','walk_left','walk_right','roundabout','left','right','winding','stop_ahead','freeway'}
    for x,y,az,z,kind in site['posted_signs']:
        category = ('stop' if kind.startswith('stop') and kind!='stop_ahead'
                    else 'warning' if kind in warnings or kind in ('share','cross_ahead') else
                    'info' if kind=='shuttle' else 'regulatory')
        o = Instance(kind+'_sign',base((x,y)),direction(az))
        o.obj['source'] = 'components/traffic_signs/'+category+'/model.py'
        size = next(chevrons) if kind=='chevron' else next(walkers) if kind.startswith('walk') else None
        top = {'no_parking':.13, 'one_way_yield':.45, 'one_way':.115, 'parking':.19, 'parking_main':.478, 'cross_ahead':1.36}
        half = width(x,y)
        if kind=='children':
            telescoped(o,z,36,76)
        else:
            rise = top.get(kind,.33 if kind=='chevron' and size==24 or (x,y) in backs else
                           .5 if size=='30s' or [x,y] in site['posts_to_tip'] else .24)
        if frame(x,y):
            foot = upright(o,z,rise,frame(x,y))
        elif joint(x,y):
            nested(o,z+rise,*joint(x,y)[2:])
        elif kind!='children':
            (bolted if [x,y] in site['bolted_posts'] else mount)(o,z+rise,half)
        if kind=='stop' and [x,y]==site['portable_stop']:
            # Freestanding post on the highway shoulder between two bags.
            for angle in (0,pi/2):
                o.box('skid','iron',(0,0,.019),(1.37,.051,.038),
                      Matrix.Rotation(angle,3,'Z'),'traffic_control/sign/post')
            o.post('socket','iron',0,0,.035,.188,.045,n=8,path='traffic_control/sign/post')
        if category=='stop':
            stop(o,z,kind=='stop_reverse')
            if kind=='stop_keep':
                keep(o,z-.84)
        elif kind=='one_way':
            one_way_sign(o,z,1)
        elif kind=='cross_ahead':
            cross_ahead(o,z)
        elif 'yield' in kind:
            give_way(o,z,kind=='one_way_yield')
            if kind=='yield_keep':
                keep(o,z-.945)
        elif kind=='keep':
            keep(o,z)
        elif kind in warnings:
            warning(o,z,kind,size)
        elif kind.startswith('speed'):
            speed(o,z,kind[-2:])
        elif kind=='no_parking':
            no_parking(o,z)
        elif kind.startswith('parking'):
            parking(o,z,next(parking_types))
        elif kind=='shuttle':
            shuttle(o,z)
        elif kind=='children':
            children(o,z)
        elif kind=='weight':
            weight(o,z)
        elif kind=='share':
            share(o,z)
        else:
            raise ValueError(kind)
        if (x,y) in backs:
            buses_only(o,backs[x,y])
        if kind!='children':
            seat(o,half)
        if kind=='parking_main':
            blade(o,z+.36,'Main St',pi/2,back='both')
        elif kind in ('stop_street','stop_spencer'):
            spence = kind=='stop_spencer'  # Retain the original assembly ID.
            h = .537 if spence else .585
            low = z+h-HEIGHT/2
            o.box('extension','metal',(0,0,(z+.24+low-.03)/2),(1.75*IN,1.75*IN,low-.27-z),path='traffic_control/sign/post')
            cap(o,low)
            bracket(o,low+.002,Matrix.Rotation(pi/2,3,'Z'))
            blade(o,z+h,'Spence Rd' if spence else 'Carrier & Gable Dr',pi/2)
        if frame(x,y):
            lean(o,z,foot)
            stand(o,frame(x,y))
        elif (x,y) in feet:
            lean(o,z,o.local(base(feet[x,y])))
        o.finish()
    assert next(parking_types,None) is None
