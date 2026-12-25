"""Misc / drain end. Flared concrete end of an oval pipe with a grate of rusty bars. Dimensions in metres.

Local frame: +X out of the pipe, the origin above the middle of the front edge. Read in photos of both drives 14 to 18 m
away; the width of the front, the bars and the crown of the pipe fit within about 3 cm in all of them.
"""
from mcity.blender.parts import Vector, np, pi

SPAN, RISE, WALL = .584, .36, .07       # opening and wall of the pipe
BACK, FRONT, TOE = .69, 1.10, .15       # length of the flare, its outer width and wall height at the front edge
BARREL = .9                             # length of the pipe that is built; its rear end stands in the bank
ROUND = .06
WET = .25                               # half width of the dark, dirty run on the floor: it looks like the hole itself, July g2806 cam1
STATIONS, STEPS = 8, 33


def arc(a, b, n):
    return np.linspace(a,b,n)


def pipe_section(angles, grow=0):
    return np.stack([(SPAN/2+grow)*np.cos(angles),RISE/2+(RISE/2+grow)*np.sin(angles)],-1)


def spread(points, n):
    """n points along a line of points, evenly spaced."""
    s = np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1))])
    t = np.linspace(0,s[-1],n)
    return np.stack([np.interp(t,s,points[:,k]) for k in (0,1)],-1)


def trough(half, top, floor):
    """Upright wall, rounded corner and floor, from the left top to the right top."""
    r = .10
    turn = arc(0,-pi/2,7)
    right = np.concatenate([[[half,top]],np.stack([half-r+r*np.cos(turn),floor+r+r*np.sin(turn)],-1),[[0,floor]]])
    left = right[::-1][1:]*[-1,1]
    return np.concatenate([right,left])[::-1]


def drain_end(o, floor, rod=.285, bars=7, pitch=.1016, shift=.02):
    """floor is the MAP height of the front edge."""
    z = floor-o.start.z
    # The walls of the flare rise from the front edge to the crown of the pipe, where it is .64 of a half circle open.
    side = np.arcsin(.6)
    around = arc(pi-side,2*pi+side,121)
    inner = [spread(pipe_section(around),STEPS),spread(trough(FRONT/2-WALL,TOE,0),STEPS)]
    outer = [spread(pipe_section(around,WALL),STEPS),spread(trough(FRONT/2,TOE,-WALL),STEPS)]
    points,faces,wet = [],[],[]
    n = 2*STEPS
    for i in range(STATIONS+1):
        t = i/STATIONS
        # Seen from the side the top of the wall is a straight slope that rounds off at the front.
        x = -BACK*(1-t)
        drop = ROUND*max(0,(t-.75)/.25)**2
        for shape in (inner,outer):
            line = shape[0]*(1-t)+shape[1]*t
            high = line[:,1]>line[0,1]-drop
            line[high,1] = line[0,1]-drop
            if drop:
                line = spread(line,STEPS)      # cut points would lie on one another
            points += [Vector((x,y,z+h)) for y,h in line]
            if shape is inner:
                floor_line = line[line[:,1]<RISE/2]
                wet += [Vector((min(x,-.02),y,z+.006+np.interp(y,*floor_line.T))) for y in arc(-WET,WET,9)]
    o.add('wet','shaft',wet,[(i*9+k,(i+1)*9+k,(i+1)*9+k+1,i*9+k+1) for i in range(STATIONS) for k in range(8)])
    for i in range(STATIONS):
        a,b = i*n,(i+1)*n
        for k in range(STEPS-1):
            faces.append((a+k,b+k,b+k+1,a+k+1))
            faces.append((a+STEPS+k,a+STEPS+k+1,b+STEPS+k+1,b+STEPS+k))
        faces.append((a,a+STEPS,b+STEPS,b))
        faces.append((a+STEPS-1,b+STEPS-1,b+n-1,a+n-1))
    end = STATIONS*n
    faces += [(end+k,end+STEPS+k,end+STEPS+k+1,end+k+1) for k in range(STEPS-1)]
    faces += [(k,k+1,STEPS+k+1,STEPS+k) for k in range(STEPS-1)]
    o.smooth |= {'flare','pipe','rod','bar'}
    o.add('flare','pipe_concrete',points,faces)
    # The pipe behind it: outer and inner face, joined by rings at both ends.
    m = 48
    circle = np.arange(m)*2*pi/m
    ring = lambda x,grow: [Vector((x,y,z+h)) for y,h in pipe_section(circle,grow)]
    front,rear = -BACK,-BACK-BARREL
    points = ring(front,WALL)+ring(rear,WALL)+ring(rear,0)+ring(front,0)
    faces = [(j*m+i,((j+1)%4)*m+i,((j+1)%4)*m+(i+1)%m,j*m+(i+1)%m) for j in range(4) for i in range(m)]
    o.add('pipe','pipe_concrete',points,faces)
    o.add('dark','sign_ink',ring(rear+.02,.004),[tuple(range(m))])
    # Grate: two rods across, and bars that lean back over the lower rod to the upper one.
    low,high = z+rod,z+rod+.075
    o.rod('rod','rust',(0,shift-.59,low),(0,shift+.59,low),.011,n=10)
    o.rod('rod','rust',(-.34,shift-.49,high),(-.34,shift+.49,high),.010,n=10)
    for i in range(bars):
        y = shift+(i-(bars-1)/2)*pitch
        o.tube('bar','rust',[(.017,y,z-.01),(.017,y,low-.03),(.012,y,low+.012),(-.02,y,low+.026),(-.34,y,high+.019),(-.40,y,high+.032)],.009,8)
