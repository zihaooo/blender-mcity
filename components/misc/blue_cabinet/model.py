"""Misc / blue cabinet. Dimensions in metres."""
from parts import Instance, base, direction, site


def blue_cabinets():
    for x,y,az,h in site['blue_cabinets']:
        o = Instance('blue_cabinet','misc',base((x,y),h),direction(az))
        o.box('plinth','concrete',(0,0,.058),(.88,1.33,.236))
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
        o.box('side_box','metal',(0,-.715,1.09),(.521,.211,1.269))
        o.box('cover','zinc',(0,-.829,1.09),(.494,.036,1.218))
        o.post('conduit','metal',-.084,-.652,1.714,2.408,.019)
        o.box('aerial','trim',(-.084,-.652,2.258),(.127,.093,.304))
        for s in (-1,1):
            o.box('door_trim','navy',(.369,s*.585,1.122),(.012,.017,1.79))
            for h0 in (.42,1.09,1.744):
                o.post('hinge','zinc',.373,s*.589,h0-.06,h0+.06,.014)
            for j in range(7):
                o.box('louvre','navy',(.371,s*.347,.33+.027*j),(.019,.312,.011))
        o.box('drip_edge','navy',(.389,0,2.02),(.048,1.254,.024))
        o.finish()
