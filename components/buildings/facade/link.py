"""Ribbed wall that closes the corner between the shop flat and the townscape."""
from mcity.blender.parts import Instance, Vector, angle, base, np, site


def end_wall():
    row = site['facade_link']
    height = row['height']
    for a,b,door in row['panels']:
        o = Instance('end_wall',base(a),angle(a,b))
        length = (Vector(b)-Vector(a)).length
        o.box('sill','steel',(length/2,0,.07),(length,.09,.08))
        if door:
            lo,hi = door
            for u,v in ((0,lo),(hi,length)):
                if v-u > .02:
                    o.box('sheet','white',((u+v)/2,0,.1+height/2),(v-u,.03,height))
            o.box('sheet','white',((lo+hi)/2,0,(2.12+height)/2+.05),(hi-lo,.03,height-2.02))
            o.box('door','white',((lo+hi)/2,-.012,1.07),(hi-lo-.03,.045,2.04))
            o.box('glass','window',((lo+hi)/2,-.036,1.52),((hi-lo)*.66,.012,.86))
            o.box('rail','white',((lo+hi)/2,-.044,1.5),((hi-lo)*.66,.012,.04))
            for u in (lo,hi):
                o.box('jamb','trim',(u,-.02,1.09),(.05,.06,2.1))
            o.box('head','trim',((lo+hi)/2,-.02,2.13),(hi-lo+.06,.06,.05))
            o.rod('knob','bronze',(hi-.08,-.03,1.02),(hi-.08,-.09,1.02),.028)
        else:
            o.box('sheet','white',(length/2,0,.1+height/2),(length,.03,height))
        for u in np.arange(.02,length,.228):
            if not door or not door[0]-.03<u<door[1]+.03:
                o.box('rib','trim',(u,-.026,.1+height/2),(.03,.026,height))
        o.box('coping','metal',(length/2,0,.1+height),(length+.04,.07,.05))
        o.finish()
