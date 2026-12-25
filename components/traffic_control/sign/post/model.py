"""Traffic signs / post. Dimensions in metres."""
from mcity.blender.parts import Matrix, Vector, Instance, base, direction, pi, site
from components.traffic_control.sign.info.model import shuttle
from components.traffic_control.sign.regulatory.stop import stop
from components.traffic_control.sign.regulatory.model import bike_lane, buses_only, give_way, keep, speed, one_way_sign, parking, no_parking, weight, children
from components.traffic_control.sign.guide.model import HEIGHT, IN, blade, bracket, cap
from components.shared.panel.model import INK, panel
from components.traffic_control.sign.warning.model import warning, cross_ahead, share
from .strut import frame, stand, upright
from .support import bolted, footing, grade, joint, lean, mount, nested, plate_top, seat, slide, telescoped, width


def posted():
    feet = {(x,y):foot for x,y,*foot in site['leaning_posts']}
    backs = {(x,y):h for x,y,h in site['buses_only']}
    ends = {(x,y):h for x,y,h in site['post_ends']}
    marks = {(x,y):q for x,y,q in site['sign_marks']}
    reds = {(x,y):red for x,y,red in site['faded_yields']}
    aside = {(x,y):d for x,y,d in site['plates_aside']}
    # White inventory labels on the back: right and up from the plate centre, size.
    labels = {(x,y):q for x,y,*q in site['back_labels']}
    # Empty perforated uprights. top is their height above the bare ground.
    for x,y,az,top,*foot in site['bare_sign_posts']:
        o = Instance('bare_post',base((x,y)),direction(az))
        if foot==['sleeve']:        # the post is gone
            footing(o,grade(o),.875*.0254,top-grade(o))
        else:
            (bolted if foot==['bolted'] else mount)(o,top,width(x,y))
        if (x,y) in feet:
            lean(o,top,o.local(base(feet[x,y])))
        for x0,y0,h in site['post_antennas']:      # white stick on the open end of the post, with the cut cable at its cap
            if [x0,y0]==[x,y]:
                o.post('antenna','white',0,0,top-.02,top+h-.025,.017,n=20,path='roadside_unit/antenna')
                o.post('antenna_cap','iron',0,0,top+h-.025,top+h,.013,n=16,path='roadside_unit/antenna')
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
    curves = {(x,y):make for x,y,make in site['curve_makes']}
    warnings = {'chevron','both','walk_left','walk_right','roundabout','left','right','winding','stop_ahead','freeway','advisory'}
    faded = [tuple(q) for q in site['faded_chevrons']]
    for x,y,az,z,kind in site['posted_signs']:
        category = ('stop' if kind.startswith('stop') and kind!='stop_ahead'
                    else 'warning' if kind in warnings or kind in ('share','cross_ahead') else
                    'info' if kind=='shuttle' else 'regulatory')
        o = Instance(kind+'_sign',base((x,y)),direction(az))
        made = {'stop':'regulatory/stop','regulatory':'regulatory/model','warning':'warning/model','info':'info/model'}[category]
        o.obj['source'] = f'components/traffic_control/sign/{made}.py'
        size = (next(chevrons),(x,y) in faded) if kind=='chevron' else next(walkers) if kind.startswith('walk') else curves.get((x,y),'level')
        half = width(x,y)
        if kind=='stop' and [x,y]==site['portable_stop']:
            # Freestanding post on the highway shoulder between two bags.
            for angle in (0,pi/2):
                o.box('skid','iron',(0,0,.019),(1.37,.051,.038),
                      Matrix.Rotation(angle,3,'Z'),'traffic_control/sign/post')
            o.post('socket','iron',0,0,.035,.188,.045,n=8,path='traffic_control/sign/post')
        if category=='stop':
            stop(o,z,kind=='stop_reverse')
            if kind=='stop_keep':
                keep(o,z-.84,'low')
        elif kind=='one_way':
            one_way_sign(o,z)
        elif kind=='cross_ahead':
            cross_ahead(o,z)
        elif 'yield' in kind:
            give_way(o,z,kind=='one_way_yield',reds.get((x,y),'vermilion'))
            if kind=='yield_keep':
                keep(o,z-.945,'tall')
        elif kind=='keep':
            keep(o,z,'slim' if [x,y] in site['slim_keep_right'] else 'broad',[x,y] in site['folded_keep_right'])
        elif kind in warnings:
            warning(o,z,kind,size)
        elif kind.startswith('speed'):
            speed(o,z,kind[-2:])
        elif kind=='bike_lane':
            bike_lane(o,z)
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
        if (x,y) in labels:
            y0,h,w = labels[x,y]
            o.box('back_label','white',(.0249,y0,z+h),(.001,w,w))
        # Stickers, labels, tape and paint: 1 = front, -1 = back; outline in mm from the plate centre, right and up as seen from that side.
        for k,(side,mat,outline,*holes) in enumerate(marks.get((x,y),())):
            at = IN+.00254+(5+.3*k)*INK if side>0 else -IN+.3*k*INK
            panel(o,'mark',mat,at,z,[(.001*u,.001*v) for u,v in outline],side,holes=[[(.001*u,.001*v) for u,v in h] for h in (holes[0] if holes else ())])
        if (x,y) in aside:
            slide(o,aside[x,y])
        # The post ends at the upper edge of its highest plate, or as measured on the back of the sign.
        end = plate_top(o)+ends.get((x,y),-.015)
        if kind=='children':
            telescoped(o,z,36,76)
        elif frame(x,y):
            foot = upright(o,z,end-z,frame(x,y))
        elif joint(x,y):
            nested(o,end,*joint(x,y)[2:])
        else:
            (bolted if [x,y] in site['bolted_posts'] else mount)(o,end,half)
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
            # Its front lies behind the plate, 19 mm from the axis.
            o.box('extension','metal',(-.0032,0,(z+.24+low-.03)/2),(1.75*IN,1.75*IN,low-.27-z),path='traffic_control/sign/post')
            cap(o,low)
            bracket(o,low,Matrix.Rotation(pi/2,3,'Z'))
            blade(o,z+h,'Spence Rd' if spence else 'Carrier & Gable Dr',pi/2)
        if frame(x,y):
            lean(o,z,foot)
            stand(o,frame(x,y))
        elif (x,y) in feet:
            lean(o,z,o.local(base(feet[x,y])))
        o.finish()
    assert next(parking_types,None) is None
