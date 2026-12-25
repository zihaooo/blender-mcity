"""Framing that holds the signal heads at their posts: post-top caps, strapped brackets and arms. Dimensions in metres.

All of it is one kit in the photos: 1.5 in pipes with a cross fitting at the head. The arms leave a cap that closes the post,
or a small bracket on two straps. Vehicle signals have it in yellow, pedestrian signals in black.
"""
from mcity.blender.parts import Matrix, Vector, atan2, pi

PIPE = .0225
GAP = .05       # from the housing to the axis of its arm
UP = Vector((0,0,1))


def cross(o, mat, q, way, end):
    """Fitting at the housing: an upright through the end of the arm, with a plug above and one beyond the arm.
    end is 1 above the head and -1 below it."""
    o.rod('fitting',mat,q-UP*end*(GAP+.004),q+UP*end*.034,.029,n=20)
    o.rod('washer',mat,q-UP*end*(GAP+.002),q-UP*end*(GAP-.012),.041,n=20)
    o.rod('plug',mat,q+UP*end*.034,q+UP*end*.052,.024,n=8)
    o.rod('fitting',mat,q-way*.052,q+way*.036,.029,n=20)
    o.rod('plug',mat,q+way*.036,q+way*.054,.024,n=8)


def arm(o, mat, a, b):
    """Pipe with a sleeve at the post."""
    way = (b-a).normalized()
    o.rod('arm',mat,a,b,PIPE,n=18)
    o.rod('sleeve',mat,a,a+way*.055,.0285,n=18)


def cap(o, mat, c, r, ways):
    """Hollow cap over the top of the post, with a clamping band at its lower end and a plug opposite to each arm."""
    at = lambda z: c+UP*z
    o.rod('cap',mat,at(-.125),at(-.078),r+.0115,n=32)
    o.rod('cap',mat,at(-.078),at(.03),r+.004,n=32)
    o.rod('cap',mat,at(.03),at(.05),r+.004,r-.012,32)
    o.rod('cap',mat,at(.05),at(.056),r-.012,r-.034,32)
    for w in ways:
        o.rod('sleeve',mat,c,c+w*(r+.03),.031,n=18)
        if len(ways) == 1:
            o.rod('cap',mat,c,c-w*(r+.016),.031,n=18)
            o.rod('plug',mat,c-w*(r+.016),c-w*(r+.034),.026,n=8)
    for s in (-1,1):
        side = ways[0].cross(UP)*s
        o.rod('screw','zinc',at(-.1)+side*(r+.01),at(-.1)+side*(r+.019),.008,n=6)


def strapped(o, mat, c, r, way):
    """Bracket on the side of a steel post, on two straps."""
    turn = Matrix.Rotation(atan2(way.y,way.x),3,'Z')
    o.box('bracket',mat,c+way*(r+.008)+UP*.012,(.026,.05,.135),turn)
    o.rod('bracket',mat,c+way*(r-.01),c+way*(r+.05),.034,n=20)
    for z in (-.042,.066):
        o.rod('strap','aluminium',c+UP*(z-.0065),c+UP*(z+.0065),r+.0035,n=36)
        o.box('buckle','aluminium',c+way*(r+.022)+UP*z,(.012,.03,.018),turn)


def lagged(o, mat, c, r, way):
    """Flat bracket screwed to a timber post."""
    turn = Matrix.Rotation(atan2(way.y,way.x),3,'Z')
    o.box('bracket',mat,c+way*(r+.008),(.03,.085,.19),turn)
    o.rod('bracket',mat,c+way*(r+.01),c+way*(r+.075),.037,n=20)
    for z in (-.075,.075):
        o.rod('screw','iron',c+way*(r+.02)+UP*z,c+way*(r+.034)+UP*z,.013,n=6)


def crossbar(o, mat, high, low, ends):
    """Two heads side by side on one post: a thin pipe stands in the collar of the post and carries a bar across to both heads."""
    c = low
    o.rod('collar',mat,c-UP*.135,c-UP*.05,.068,n=32)
    o.rod('collar',mat,c-UP*.05,c+UP*.255,.063,n=32)
    o.rod('collar',mat,c+UP*.255,c+UP*.27,.063,.048,32)
    o.rod('riser',mat,c+UP*.2,high,PIPE+.001,n=18)
    for q,p in ends:
        top,foot = Vector((q.x,q.y,high.z)),Vector((p.x,p.y,low.z))
        o.rod('arm',mat,high,top,PIPE+.001,n=18)
        o.rod('elbow',mat,top+UP*(PIPE+.004),top-UP*(GAP+.004),.0275,n=18)
        o.rod('arm',mat,low,foot,.019,n=18)
        o.rod('elbow',mat,foot-UP*.023,foot+UP*(GAP+.004),.025,n=18)
    o.rod('joint',mat,high-UP*.04,high+UP*(PIPE+.003),.029,n=18)


def frame(o, axis, radius, heads, mat, capped=False, wood=False, riser=None):
    """Arms from the post to the heads. axis and radius give the middle and the size of the post at a height above the origin of o;
    heads holds the top and the bottom point of each housing. capped: the upper arms leave a cap on the post, and two vehicle
    heads hang on a crossbar, whose thin pipe ends at riser. Returns the height at which the post ends inside its cap or collar."""
    o.smooth |= {'arm','cap','collar','elbow','fitting','joint','riser','sleeve','strap','washer'}
    high = sum(t.z for t,_ in heads)/len(heads)+GAP
    low = sum(b.z for _,b in heads)/len(heads)-GAP
    level = lambda v: Vector((v.x,v.y,0)).normalized()
    if capped and len(heads) == 2 and mat == 'gold':
        crossbar(o,mat,Vector((*riser.xy,high)) if riser else axis(high),axis(low),heads)
        return low-.1
    for i,end in ((0,1),(1,-1)):
        ways = []
        for h in heads:
            q = h[i]+UP*end*GAP
            c = axis(q.z)
            r = radius(q.z)
            way = level(q-c)
            ways.append(way)
            closed = capped and end > 0
            if not closed:
                (lagged if wood else strapped)(o,mat,c,r,way)
            arm(o,mat,c+way*(r+(.01 if closed else .03)),q)
            cross(o,mat,q,way,end)
        if capped and end > 0:
            cap(o,mat,axis(high),radius(high),ways)
    return high-.09
