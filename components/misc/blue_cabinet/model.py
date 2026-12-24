"""Misc / blue cabinet. Dimensions in metres."""
from mcity.blender.parts import Instance, base, direction, site


def blue_cabinets():
    for i,(x,y,az,h) in enumerate(site['blue_cabinets'],1):
        o = Instance('blue_cabinet',base((x,y),h),direction(az))
        o.box('plinth','concrete',(0,0,.035),(.88,1.33,.282))
        o.box('case','wrap',(0,0,1.11),(.733,1.226,1.886))
        o.box('lid','wrap',(0,0,2.067),(.78,1.268,.074))
        o.box('back','navy',(-.377,0,1.113),(.029,1.217,1.868))
        o.text('ECONOLITE',(-.397,0,1.81),.137,'trim',side=-1)
        o.box('band','navy',(.373,0,1.012),(.022,1.221,.338))
        o.box('placard','white',(.378,0,1.815),(.025,1.087,.286))
        o.text('M',(.396,-.136,1.811),.222,'gold')
        o.text('city',(.396,.137,1.811),.175,'navy')
        o.box('placard','trim',(.391,0,.957),(.024,.45,.563))
        o.box('latch','metal',(.405,.509,1.024),(.049,.036,.21))
        o.obj['variant']='side_meter' if i!=2 else 'side_box'
        # The two narrow ends with exposed service disconnects are blue.
        if i==2:
            o.box('side_box','metal',(0,-.715,1.09),(.461,.211,1.174))
            o.box('cover','zinc',(0,-.829,1.09),(.448,.036,1.122))
        else:
            o.box('notice','trim',(0,-.622,1.021),(.488,.016,.472))
            o.box('switch','metal',(.071,-.704,1.311),(.351,.182,.418))
            o.box('switch_lid','zinc',(.071,-.806,1.311),(.369,.032,.425))
            o.box('latch','slate',(.216,-.842,1.272),(.042,.061,.108))
            o.post('feed','metal',-.173,-.632,1.01,2.09,.018)
        for side in (-1,1):
            o.rod('outline','trim',(-.398,0,1.169),(-.398,side*.49,.782),.006)
            o.rod('outline','trim',(-.398,0,.412),(-.398,side*.49,.782),.006)
        for y in (-.326,0,.326):
            o.rod('badge','pane',(-.395,y,1.301),(-.401,y,1.301),.109,n=24)
            o.rod('badge','navy',(-.402,y,1.301),(-.407,y,1.301),.098,n=24)
        o.text('Are You Ready',(-.398,0,1.567),.112,'trim',side=-1)
        o.post('conduit','metal',-.084,-.652,1.714,2.408,.019)
        if i!=3:
            o.box('aerial','trim',(-.084,-.652,2.258),(.127,.093,.304),path='roadside_unit/antenna')
        else:
            o.post('aerial','metal',-.084,-.652,2.408,2.473,.024,path='roadside_unit/antenna')
        for s in (-1,1):
            o.box('door_trim','navy',(.369,s*.585,1.122),(.012,.017,1.79))
            for h0 in (.42,1.09,1.744):
                o.post('hinge','zinc',.373,s*.589,h0-.06,h0+.06,.014)
            for j in range(7):
                o.box('louvre','navy',(.371,s*.347,.33+.027*j),(.019,.312,.011))
        o.box('drip_edge','navy',(.389,0,2.02),(.048,1.254,.024))
        if i==3:
            # The controller on the town sidewalk has a shallower top.
            for (_,label,_),(verts,_) in o.parts.items():
                if label!='plinth':
                    verts[:] = [(u,v,.167+(w-.167)*.932) for u,v,w in verts]
            for text in o.obj.children:
                text.location.z = .167+(text.location.z-.167)*.932
        o.finish()
