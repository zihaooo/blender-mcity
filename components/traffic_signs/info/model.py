"""Mcity shuttle stop board and pictogram."""
from components.traffic_signs.panel.model import board, disc


def shuttle(o,z):
    u = board(o,z,.446,.705,'navy')
    o.box('badge','white',(u,0,z+.15),(.014,.382,.302))
    o.box('bus','navy',(u+.012,0,z+.145),(.012,.273,.139))
    o.box('window','white',(u+.021,0,z+.17),(.012,.235,.06))
    for side in (-1,1):
        disc(o,u+.018,side*.093,z+.066,.033,'navy')
    o.text('SHUTTLE / STOP',(u+.007,0,z-.154),.078,'logo')
