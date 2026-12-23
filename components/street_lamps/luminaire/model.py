"""Slim aluminium cutoff and dark deep-body fixtures with a photocell."""
from components.traffic_signs.panel.model import rectangle, panel, Matrix, pi


def luminaire(o,long_arm,rise=0):
    path='street_lamp/luminaire'
    rot=Matrix.Rotation(-pi/2,3,'Y')
    x=.905 if long_arm else .425
    length=.69 if long_arm else .431
    mat='iron' if long_arm else 'aluminium'
    wide=.33 if long_arm else .292
    for label,h,w,l,r,d in [('door',9.161,wide,length,.049,.025),
                            ('housing',9.186,wide+.004,length+.012,.06,.083 if long_arm else .048),
                            ('cap',9.269 if long_arm else 9.234,wide-.026,length-.033,.054,.018)]:
        panel(o,label,mat,h+rise,0,rectangle(w,l,r),depth=d,path=path,rotation=rot,origin=(x,0,0))
    cap=(9.287 if long_arm else 9.252)+rise
    o.post('socket','slate',x-.063,0,cap,cap+.04,.046,path=path)
    o.post('photocell','zinc',x-.063,0,cap+.04,cap+.092,.04,.037,path=path)
    for j in range(6):
        o.box('fin',mat,(x+.029+.026*j,0,cap+.009),(.009,.211,.018),path=path)
    for y in (-.063,.063):
        o.box('diffuser','trim',(x+.042,y,9.155+rise),(.281,.109,.013),path=path)
        for j in range(5):
            o.box('optic','pane',(x-.06+.051*j,y,9.146+rise),(.037,.082,.006),path=path)
