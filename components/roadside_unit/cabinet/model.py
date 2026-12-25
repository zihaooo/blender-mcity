"""Traffic controllers and the east service rack. Local +X faces the door."""
from components.utility.power.service_rack import rack
from mcity.blender.parts import Instance, base, direction, site
from .crossing import crossing_cabinet
from .shell import fit, leaned, shell


def controller(o,row):
    """Bare controller cabinet. Its sill, the top of the concrete base, was measured in MAP height. slope: how much the base
    rises towards the door and towards +Y, in metres per metre; the cabinet leans with it."""
    s = row['sill']-o.start.z
    shell(o,s,row.get('base',(.071,.024,.053,.053)))
    fit(o,s,row.get('fittings',()))
    o.obj['variant'] = 'controller'
    return leaned(row['slope']) if 'slope' in row else None


def cabinets():
    for i,(x,y,*extra) in enumerate(site['cabinets'],1):
        if extra:
            crossing_cabinet(x,y,extra[0])
            continue
        row = site['controllers'][str(i)]
        o = Instance('cabinet',base((x,y)),direction(row['face']))
        if i==8:
            o.obj['source'] = 'components/utility/power/service_rack.py'
            turn = rack(o,row['sill']-o.start.z)
        else:
            turn = controller(o,row)
        o.finish(turn)
