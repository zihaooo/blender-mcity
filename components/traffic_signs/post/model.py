"""Traffic signs / post. Dimensions in metres."""
from parts import Instance, base, direction, pi, site
from components.traffic_signs.info.model import shuttle
from components.traffic_signs.stop.model import stop
from components.traffic_signs.regulatory.model import give_way, keep, speed, one_way_sign, parking, weight, children
from components.traffic_signs.guide.model import blade
from components.traffic_signs.warning.model import warning, cross_ahead, share
from .support import mount


def posted():
    warnings = {'chevron','both','walk_left','walk_right','roundabout','left','right','winding','stop_ahead','freeway'}
    for x,y,az,z,kind in site['posted_signs']:
        category = ('stop' if kind.startswith('stop') and kind!='stop_ahead'
                    else 'warning' if kind in warnings or kind in ('share','cross_ahead') else
                    'info' if kind=='shuttle' else 'regulatory')
        o = Instance(kind+'_sign','traffic_sign/'+category,base((x,y)),direction(az))
        o.obj['source'] = 'components/traffic_signs/'+category+'/model.py'
        mount(o,z+(.45 if kind=='one_way_yield' else .24))
        if category=='stop':
            stop(o,z,kind=='stop_reverse')
            if kind=='stop_keep':
                keep(o,z-.84)
            elif kind in ('stop_street','stop_spencer'):
                o.post('clamp','metal',0,0,z+.22,z+.61,.024,path='traffic_sign/post')
                blade(o,z+.585,'Spencer Rd' if kind=='stop_spencer' else 'Carrier & Gable Dr',pi/2)
        elif kind=='one_way':
            one_way_sign(o,z,-1)
        elif kind=='cross_ahead':
            cross_ahead(o,z)
        elif 'yield' in kind:
            give_way(o,z,kind=='one_way_yield')
            if kind=='yield_keep':
                keep(o,z-.945)
        elif kind=='keep':
            keep(o,z)
        elif kind in warnings:
            warning(o,z,kind)
        elif kind.startswith('speed'):
            speed(o,z,kind[-2:])
        elif kind.startswith('parking'):
            parking(o,z)
            if kind=='parking_main':
                o.post('clamp','metal',0,0,z+.22,z+.46,.024,path='traffic_sign/post')
                blade(o,z+.438,'Main St',pi-.19,blank_back=True)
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
