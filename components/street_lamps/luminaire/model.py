"""Cutoff LED head and door. Shape estimated from g2900 and lamp details."""
from components.traffic_signs.panel.model import rectangle, panel, Matrix, pi


def luminaire(o):
    path='street_lamp/luminaire'
    rot=Matrix.Rotation(-pi/2,3,'Y')
    for label,mat,h,w,l,r,d in [('door','iron',9.158,.316,.574,.046,.026),
                               ('housing','slate',9.184,.322,.602,.057,.068),
                               ('cap','iron',9.252,.289,.575,.052,.024)]:
        panel(o,label,mat,h,0,rectangle(w,l,r),depth=d,path=path,rotation=rot,origin=(.703,0,0))
    for j in range(9):
        o.box('fin','slate',(.47+.051*j,0,9.28),(.012,.246,.023),path=path)
    for y in (-.065,.065):
        o.box('diffuser','trim',(.776,y,9.154),(.354,.114,.011),path=path)
        for j in range(6):
            o.box('optic','pane',(.632+.057*j,y,9.147),(.041,.088,.004),path=path)
