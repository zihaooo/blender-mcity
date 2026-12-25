"""Misc / utility pole. Dimensions in metres."""
from components.lighting.pole.foundation import flange, pier
from mcity.blender.parts import Instance, base, cos, direction, np, pi, sin, site

RSU = 'roadside_unit/'


def poles():
    for x,y,az,height,style in site['utility_poles']:
        o = Instance('utility_pole',base((x,y)),direction(az))
        if style=='camera':
            pier(o,.098,.299)
            start = flange(o,.098,.101,mat='iron')
            o.post('shaft','iron',0,0,start,height,.101,.075,24)
            o.post('flex','metal',.21,0,.26,1.05,.018)
        else:
            o.post('shaft','wood',0,0,-.18,height,.139,.093,20)
        if style=='camera':
            o.box('cabinet','zinc',(.271,0,1.42),(.284,.532,.74),path=RSU+'edge_device')
            # The camera pipe rises from the cabinet, bends over and drops.
            x,y = .67,-.26
            o.post('gooseneck','metal',.15,0,1.79,3.05,.026,path=RSU+'mount')
            arc = [(.15+(x-.15)*(1-cos(a))/2,y*(1-cos(a))/2,3.05+.24*sin(a)) for a in np.linspace(0,pi,11)]
            for p,q in zip(arc,arc[1:]):
                o.rod('gooseneck','metal',p,q,.026,path=RSU+'mount')
            o.box('relay','trim',(.2,.02,2.92),(.13,.17,.24),path=RSU+'edge_device')
            o.post('camera','trim',x,y,2.86,3.05,.07,.045,path=RSU+'sensor/camera_dome')
            o.post('dome','trim',x,y,2.72,2.86,.075,.11,path=RSU+'sensor/camera_dome')
            o.box('sensor','metal',(.167,0,5.51),(.16,.22,.16),path=RSU+'antenna')
            for x,y in ((-.17,-.17),(-.24,.05)):
                o.box('antenna','trim',(x,y,4.2),(.09,.13,1.6),path=RSU+'antenna')
        if style=='antenna':
            o.post('conduit','zinc',.164,0,-.026,height-.28,.025)
            o.box('junction','zinc',(.178,0,.938),(.151,.248,.321))
            o.post('coupling','metal',.164,0,.64,.689,.029)
            for side in (-1,1):
                o.beam('support','metal',(0,0,height-.46),(0,side*.405,height-.46),.049,path=RSU+'mount')
                o.box('antenna','aluminium',(0,side*.409,height-.298),(.098,.112,.54),path=RSU+'antenna')
            o.box('radio','trim',(.194,0,height-.776),(.187,.26,.517),path=RSU+'antenna')
            o.post('whip','slate',.195,0,height-.56,height+.13,.013,path=RSU+'antenna')
        o.finish()
