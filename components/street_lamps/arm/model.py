"""The two short rectangular fixture mounts on the site."""
def arm(o,long_arm,rise=0,face=.0595):
    path='street_lamp/arm'
    length=.48 if long_arm else .133
    o.box('cleat','iron',((face+.108)/2,0,9.196+rise),(.112-face,min(.117,2*face),.20),path=path)
    o.box('arm','slate',(.096+length/2,0,9.211+rise),(length,.076,.094),path=path)
    for z in (9.148+rise,9.263+rise):
        o.rod('bolt','zinc',(.094,0,z),(.126,0,z),.011,n=6,path=path)
