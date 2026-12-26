"""Ribbed steel sheet with its trims, and framed insect screens, for the corners and outer walls of the shop rows.

Local -Y is the public side; y=0 is the front of the trims. The sheet has a 19 mm rib every 9 in (22.86 cm) and
two 3 mm ribs between, measured on straightened photos of both drives.
"""
PITCH = .2286
DEEP = .019             # from the crest of a high rib to the pan
# Distance from a high rib, up to half a pitch, and the depth behind its crest.
HALF = [(0,0),(.0075,0),(.0225,DEEP),(.0688,DEEP),(.0718,.016),(.0858,.016),(.0888,DEEP)]


def depth(u):
    """Depth of the sheet at this distance from a high rib."""
    u = abs((u+PITCH/2)%PITCH-PITCH/2)
    for (a,c),(b,d) in zip(HALF,HALF[1:]):
        if u<=b:
            return c+(d-c)*(u-a)/(b-a)
    return DEEP


def sheet(o, mat, u0, u1, z0, z1, rib, front=.004, cuts=()):
    """Sheet from u0 to u1. rib is the place of any high rib. cuts: where the wall bends; its flat back needs corners there."""
    bends = {u0,u1}
    for k in range(int((u0-rib)/PITCH)-2,int((u1-rib)/PITCH)+3):
        bends |= {rib+k*PITCH+s*u for u,_ in HALF for s in (-1,1)}
    bends = sorted(u for u in bends if u0<=u<=u1)
    bends = [u for u,v in zip(bends,[u0-1,*bends]) if u-v>1e-5]
    back = [bends[-1],*sorted((u for u in cuts if u0+.01<u<u1-.01),reverse=True),bends[0]]
    line = [(u,front+depth(u-rib)) for u in bends]+[(u,front+DEEP+.003) for u in back]
    n = len(line)
    o.add('sheet',mat,[(u,y,z) for z in (z0,z1) for u,y in line],
          [tuple(reversed(range(n))),tuple(range(n,2*n)),*[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]])


def bar(o, label, mat, u0, u1, z0, z1, y0, y1):
    o.box(label,mat,((u0+u1)/2,(y0+y1)/2,(z0+z1)/2),(u1-u0,y1-y0,z1-z0))


def trims(o, mat, u0, u1, z0, z1, high=.048, low=.035, side=.022):
    """Channel trims around a sheet: along the top and the foot, and up both ends."""
    back = DEEP+.012
    bar(o,'trim',mat,u0,u1,z1-high,z1,0,back)
    bar(o,'trim',mat,u0,u1,z0,z0+low,0,back)
    for u in (u0,u1-side):
        bar(o,'trim',mat,u,u+side,z0+low,z1-high,0,back)


def border(o, label, mat, u0, u1, z0, z1, wide, y0, y1):
    """Rectangular frame of four bars."""
    for a,b,c,d in ((u0,u1,z0,z0+wide),(u0,u1,z1-wide,z1),(u0,u0+wide,z0+wide,z1-wide),(u1-wide,u1,z0+wide,z1-wide)):
        bar(o,label,mat,a,b,c,d,y0,y1)


def screen(o, u0, u1, z0, z1, mat, y=0., rail=None, wide=.024):
    """Insect screen in a frame, with an optional rail across it at the height rail."""
    border(o,'frame',mat,u0,u1,z0,z1,wide,y,y+.022)
    if rail is not None:
        bar(o,'frame',mat,u0+wide,u1-wide,rail-wide/2,rail+wide/2,y,y+.022)
    bar(o,'screen','screen_mesh',u0+wide/2,u1-wide/2,z0+wide/2,z1-wide/2,y+.01,y+.012)
