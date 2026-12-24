"""Fixture mounts: a thin stub on the square columns, a block on the round ones, a long arm at four places."""


def arm(o,long_arm,rise=0,face=.0595,circular=False):
    """Returns where the back of the fixture stands, from the axis of the column."""
    path='lighting/arm'
    if long_arm:
        length=.48
        o.box('cleat','iron',((face+.108)/2,0,9.196+rise),(.112-face,min(.117,2*face),.20),path=path)
        o.box('arm','slate',(.096+length/2,0,9.211+rise),(length,.076,.094),path=path)
        for z in (9.148+rise,9.263+rise):
            o.rod('bolt','zinc',(.094,0,z),(.126,0,z),.011,n=6,path=path)
        return None
    if circular:
        back = face+.12
        o.box('arm','slate',((face+back)/2-.01,0,9.194+rise),(back-face+.03,.085,.1),path=path)
        return back
    back = .13
    o.rod('arm','slate',(face-.01,0,9.193+rise),(back+.02,0,9.193+rise),.015,n=16,path=path)
    return back
