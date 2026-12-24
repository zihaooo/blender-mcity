"""Traffic controllers and the east service rack. Local +X faces the door."""
from mcity.blender.parts import Instance, base, direction, site
from .crossing import crossing_cabinet


def rack(o):
    o.obj['variant']='service_rack'
    o.box('pad','concrete',(.19,0,.04),(2.33,1.28,.23))
    # The switch frame stands close to the meter cabinet.
    for x in (-.461,.17):
        o.post('strut','zinc',x,0,.15,1.96,.034)
        o.post('flange','metal',x,0,.151,.19,.085)
    for z in (.817,1.56,1.907):
        o.box('channel','metal',(-.14,0,z),(.943,.088,.068))
    for x,z,w,h in ((-.28,1.48,.477,.524),(.131,1.332,.275,.502),(-.409,.905,.213,.277)):
        o.box('switch','zinc',(x,-.136,z),(w,.207,h))
        o.box('cover','aluminium',(x,-.245,z),(w+.012,.026,h+.012))
        o.post('conduit','metal',x,-.114,.14,z,.023)
    o.box('meter','zinc',(.812,0,.606),(.682,.516,.901))
    o.box('door','aluminium',(.812,-.264,.596),(.63,.026,.817))
    o.box('hood','metal',(.812,0,1.073),(.719,.593,.052))


def controller(o,top,w,d,h,variant):
    o.obj['variant']=variant
    z=top-o.start.z
    b=z-h
    o.box('pad','plinth',(0,0,(b-.144)/2),(d+.215,w+.124,b+.144))
    o.box('sill','metal',(0,0,b+.022),(d+.017,w+.019,.044))
    o.box('case','zinc',(0,0,b+h/2-.014),(d,w,h-.083))
    o.box('drip_edge','metal',(.009,0,z-.079),(d+.042,w+.036,.024))
    o.box('hood','aluminium',(.015,0,z-.034),(d+.066,w+.047,.068))
    for x in (-1,1):
        for y in (-1,1):
            o.post('anchor','metal',x*(d/2+.041),y*(w/2-.051),b,b+.034,.022,n=6)
    x=d/2
    mid=b+h/2-.018
    o.box('seal','iron',(x+.005,0,mid),(.014,w-.069,h-.196))
    o.box('door','aluminium',(x+.019,0,mid),(.027,w-.087,h-.212))
    o.box('lock','metal',(x+.043,w/2-.13,mid),(.016,.078,.216))
    o.box('handle','iron',(x+.073,w/2-.13,mid),(.044,.034,.176))
    for v in (.19,h/2,h-.22):
        o.post('hinge','metal',x+.033,-w/2+.042,b+v-.066,b+v+.066,.014)
    if variant=='small':
        return
    for i in range(7):
        o.box('louver','metal',(x+.042,-.16,z-.385+i*.026),(.022,.344,.012))
    o.box('rain_lip','zinc',(x+.063,-.16,z-.194),(.082,.393,.026))
    if variant in ('radio','distribution','relay'):
        width,height=(.443,.658) if variant=='distribution' else (.315,.397)
        y=w/2
        o.box('relay','zinc',(-.029,y+.124,z-.486),(width,.251,height))
        o.box('lid','aluminium',(-.029,y+.262,z-.486),(width+.018,.03,height+.014))
        o.post('feeder','metal',-.063,y+.073,b,z-.472,.016)
    if variant in ('radio','distribution','service'):
        o.post('antenna_mount','metal',-.105,-.28,z,z+.041,.067,path='roadside_unit/antenna')
        o.post('receiver','trim',-.105,-.28,z+.041,z+.126,.054,.048,20,path='roadside_unit/antenna')
    if variant=='receiver':
        # Satellite antenna on a bent arm beside the door corner; the arm starts under the hood.
        x,y = d/2-.005,-w/2-.097
        o.rod('antenna_mount','trim',(x-.01,-w/2+.01,z-.17),(x-.01,y,z-.1),.013,path='roadside_unit/antenna')
        o.post('antenna_mount','trim',x-.01,y,z-.108,z+.105,.013,path='roadside_unit/antenna')
        o.post('receiver','trim',x-.01,y,z+.1,z+.19,.026,n=16,path='roadside_unit/antenna')
        for h in (.112,.146):
            o.post('receiver','trim',x-.01,y,z+h,z+h+.014,.05,n=20,path='roadside_unit/antenna')


def cabinets():
    for i,(x,y,*extra) in enumerate(site['cabinets'],1):
        if extra:
            crossing_cabinet(x,y,extra[0])
            continue
        if i==8:
            o=Instance('cabinet',base((x,y)))
            rack(o)
        else:
            top,face,w,d,h,variant=site['controllers'][str(i)]
            o=Instance('cabinet',base((x,y)),direction(face))
            controller(o,top,w,d,h,variant)
        o.finish()
