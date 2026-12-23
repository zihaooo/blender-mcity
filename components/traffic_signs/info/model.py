"""Mcity shuttle stop board and pictogram."""
from components.traffic_signs.panel.model import INK, board, disc, panel, rectangle, stroke


def shuttle(o,z):
    # A 12 x 18 in white board: the bus above, the words on navy below, a thin navy rim.
    u = board(o,z,.305,.457,'white',inset=.005,border=.005,ink='navy')
    panel(o,'band','navy',u,z-.113,rectangle(.281,.209,.02))
    stroke(o,u,z+.1,[(-.112,-.03),(-.108,.015),(-.085,.05),(-.05,.064),(.05,.064),(.085,.05),(.108,.015),(.112,-.03)],.008,mat='navy')
    for y in (-.035,.035):
        panel(o,'window_post','navy',u,z+.125,[(y-.003,-.04),(y+.003,-.04),(y+.003,.04),(y-.003,.04)])
    panel(o,'bus','navy',u,z+.065,rectangle(.232,.05,.01))
    for y in (-.072,.072):
        disc(o,u+INK,y,z+.042,.021,'navy')
        disc(o,u+2*INK,y,z+.042,.014,'white')
    o.text('city',(u+2*INK,.028,z+.066),.028,'white')
    o.text('M',(u+2*INK,-.022,z+.066),.032,'logo')
    o.text('SHUTTLE / STOP',(u+2*INK,0,z-.112),.078,'logo')
