"""Traffic signs / post. Dimensions in metres."""
from parts import Matrix, Instance, base, direction, pi, site
from components.traffic_signs.info.model import shuttle
from components.traffic_signs.stop.model import stop
from components.traffic_signs.regulatory.model import give_way, keep, speed, one_way_sign, parking, weight, children
from components.traffic_signs.guide.model import blade
from components.traffic_signs.warning.model import warning, cross_ahead, share
from .support import mount, telescoped


def posted():
    # Empty perforated upright by the west stop line in both surveys.
    for x,y,az,top in site['bare_sign_posts']:
        o = Instance('bare_post','traffic_sign/post',base((x,y)),direction(az))
        mount(o,top)
        o.finish()
    chevrons = iter(site['chevron_width_in'])
    walkers = iter(site['walk_width_in'])
    parking_types = iter(site['parking_panels'])
    warnings = {'chevron','both','walk_left','walk_right','roundabout','left','right','winding','stop_ahead','freeway'}
    for x,y,az,z,kind in site['posted_signs']:
        category = ('stop' if kind.startswith('stop') and kind!='stop_ahead'
                    else 'warning' if kind in warnings or kind in ('share','cross_ahead') else
                    'info' if kind=='shuttle' else 'regulatory')
        o = Instance(kind+'_sign','traffic_sign/'+category,base((x,y)),direction(az))
        o.obj['source'] = 'components/traffic_signs/'+category+'/model.py'
        width = next(chevrons) if kind=='chevron' else next(walkers) if kind.startswith('walk') else None
        top = {'one_way_yield':.45, 'one_way':.115, 'parking':.19, 'parking_main':.19}
        if kind=='children':
            telescoped(o,z,36,76)
        else:
            mount(o,z+top.get(kind,.33 if kind=='chevron' and width==24 else .24))
        if kind=='stop' and [x,y]==site['portable_stop']:
            # Freestanding post on the highway shoulder between two bags.
            for angle in (0,pi/2):
                o.box('skid','iron',(0,0,.019),(1.37,.051,.038),
                      Matrix.Rotation(angle,3,'Z'),'traffic_sign/post')
            o.post('socket','iron',0,0,.035,.188,.045,n=8,path='traffic_sign/post')
        if category=='stop':
            stop(o,z,kind=='stop_reverse')
            if kind=='stop_keep':
                keep(o,z-.84)
            elif kind in ('stop_street','stop_spencer'):
                spence = kind=='stop_spencer'  # Retain the original assembly ID.
                h = .537 if spence else .585
                o.post('clamp','metal',0,0,z+.22,z+h,.024,path='traffic_sign/post')
                blade(o,z+h,'Spence Rd' if spence else 'Carrier & Gable Dr',pi/2,badge=not spence)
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
            warning(o,z,kind,width)
        elif kind.startswith('speed'):
            speed(o,z,kind[-2:])
        elif kind.startswith('parking'):
            parking(o,z,next(parking_types))
            if kind=='parking_main':
                o.post('clamp','metal',0,0,z+.16,z+.354,.024,path='traffic_sign/post')
                blade(o,z+.36,'Main St',pi/2,blank_back=True,badge=False)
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
        o.finish()
    assert next(parking_types,None) is None
