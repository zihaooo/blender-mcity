"""The two short rectangular fixture mounts on the site."""
def arm(o,long_arm):
    path='street_lamp/arm'
    length=.432 if long_arm else .133
    o.box('cleat','iron',(.088,0,9.196),(.044,.117,.20),path=path)
    o.box('arm','slate',(.096+length/2,0,9.211),(length,.076,.094),path=path)
    for z in (9.148,9.263):
        o.rod('bolt','zinc',(.094,0,z),(.126,0,z),.011,n=6,path=path)
