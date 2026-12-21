"""Traffic signs / construction. Dimensions in metres."""
from parts import Instance, Matrix, Vector, base, direction, site
from components.traffic_signs.panel.model import diamond, disc, panel, radians, walker


from components.traffic_signs.panel.alphabet import legend


def work_zone():
    for x,y,az,kind,z,size,roll in site['work_signs']:
        o = Instance('construction_'+kind,'traffic_sign/construction',base((x,y)),direction(az))
        for s in (-1,1):
            for t in (-1,1):
                o.beam('leg','oxide',(0,0,.124),(.41*s,.71*t,.025),.033,.036,'traffic_sign/post')
            o.box('ballast','orange',(-.17,.18*s,.087),(.35,.224,.14),Matrix.Rotation(.15*s,3,'X'))
        top = 1.04 if kind=='stand' else z+size*.67
        o.post('socket','iron',0,0,.066,.259,.052,path='traffic_sign/post')
        o.box('upright','oxide',(0,0,top/2+.104),(.036,.043,top-.208),path='traffic_sign/post')
        if kind=='stand':
            o.box('clamp','zinc',(0,0,1),(.054,.128,.06))
            o.box('fold','orange',(.075,.301,.041),(.38,.59,.066),Matrix.Rotation(.36,3,'Z'))
            o.finish()
            continue
        # The flexible sheet and its brace can cant independently of the stand.
        tilted = set(o.parts)
        o.box('brace','oxide',(.027,0,z),(.026,size*1.37,.036),path='traffic_sign/post')
        u = diamond(o,z,'work_orange',size,offset=.04)
        if kind in ('work','closed'):
            for h,line in zip((.235,0,-.235),['ROAD','WORK','AHEAD'] if kind=='work' else
                              ['RIGHT LANE','CLOSED','AHEAD']):
                height = (.119 if kind=='closed' else .1524)*size/1.14
                legend(o,line,u,z+h,height)
        elif kind=='flagger':
            walker(o,u,z,scale=1.34,flag=True)
            disc(o,u,-.304,z+.15,.125)
            o.rod('handle','iron',(u,-.30,z+.04),(u,-.3,z-.47),.015)
        elif kind=='merge':
            panel(o,'lane','iron',u,z,[(-.175,-.44),(-.104,-.44),(-.104,.44),(-.175,.44)])
            panel(o,'lane','iron',u,z,[(.121,-.44),(.192,-.44),(.192,-.095),(.065,.161),
                                         (.065,.44),(-.006,.44),(-.006,.144),(.121,-.112)])
            for h in (-.36,-.17,.02):
                o.box('dash','iron',(u,0,z+h),(.008,.026,.101))
        elif kind=='shift':
            panel(o,'arrow','iron',u,z,[(-.205,-.44),(-.205,-.171),(.066,.122),(.066,.209),
                                          (-.061,.209),(.118,.51),(.303,.209),(.179,.209),
                                          (.179,.085),(-.091,-.205),(-.091,-.44)])
        for s in (-1,1):
            for y,dz in [(0,.657*size),(.657*size,0)]:
                o.rod('grommet','iron',(.04,y*s,z+s*dz),(.047,y*s,z+s*dz),.017,n=16)
        if roll:
            origin = Vector((0,0,z))
            rotation = Matrix.Rotation(radians(roll),3,'X')
            for key,(verts,faces) in o.parts.items():
                if key not in tilted:
                    verts[:] = [origin+rotation @ (Vector(v)-origin) for v in verts]
            for child in o.obj.children:
                child.location = origin+rotation @ (child.location-origin)
                child.rotation_euler.rotate(rotation)
        o.finish()
