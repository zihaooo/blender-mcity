"""Roads / cover. Open grates with a dark pit below. z = 0 is the top of the frame.

dome      beehive grate of the lawn hollows: one straight rib along x, parallel bars across it, all bent upwards
slots     the same, nearly flat
ringslots small round grate with three rings of slots, in a flat iron ring
"""
from components.roads.cover.relief import Cast
from mcity.blender.parts import cos, np, pi, sin


def pit(o, outline, top, depth, mat='shaft'):
    """Closed walls and a floor that face inwards. outline: counterclockwise."""
    n = len(outline)
    c = Cast()
    c.add([(*p, top) for p in outline]+[(*p, top-depth) for p in outline],
          [*[(i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n)], tuple(range(n, 2*n))])
    c.into(o, 'pit', mat)


def circle(r, n=24):
    return [(r*cos(2*pi*i/n), r*sin(2*pi*i/n)) for i in range(n)]


def strip(c, line, wide, deep, across=(0, 1)):
    """Bar along a line of (x, y, z): top and both sides, without the underside. across: direction of its width."""
    u = np.array(across)*wide/2
    k = []
    for x, y, z in line:
        k += [(x-u[0], y-u[1], z-deep), (x-u[0], y-u[1], z), (x+u[0], y+u[1], z), (x+u[0], y+u[1], z-deep)]
    turn = 1 if (line[-1][0]-line[0][0])*u[1]-(line[-1][1]-line[0][1])*u[0] > 0 else -1
    c.add(k, [(4*i+j, 4*i+4+j, 4*i+5+j, 4*i+1+j)[::turn] for i in range(len(line)-1) for j in range(3)])


def dome(o, R=.29, high=.09, bars=9):
    c = Cast()
    c.turn([(R, -.07), (R, -.002), (R-.003, 0), (R-.026, 0), (R-.028, -.03)], 40)
    inner = R-.024
    wave = np.sin(np.linspace(-1, 1, 11)*pi/2)

    def z(x, y):
        return high*max(0, 1-(x*x+y*y)/inner**2)**.7
    pitch = 2*inner/bars
    for i in range(bars):
        x = (i-(bars-1)/2)*pitch
        strip(c, [(x, y, z(x, y)+.0005) for y in np.sqrt(inner**2-x*x)*wave], pitch*.48, .028, (1, 0))
    strip(c, [(x, 0, z(x, 0)+.002) for x in inner*wave], .035, .028)
    c.into(o, 'casting', 'cast_iron')
    pit(o, circle(R-.025), -.02, .45)


def slots(o, R=.30):
    dome(o, R, .012, 9)


def ringslots(o, R=.25):
    """The grate lies in a flat ring of iron."""
    c, k = Cast(), (R-.06)/.19                   # k: the measures below are those of a grate of 0.38
    c.turn([(R, -.05), (R, -.002), (R-.002, 0), (R-.06, 0), (R-.06, -.006), (.187*k, -.006), (.187*k, 0), (.172*k, 0), (.172*k, -.025)], 48)
    for r1, r0 in ((.148, .134), (.110, .096)):
        c.turn([(r1*k, -.025), (r1*k, 0), (r0*k, 0), (r0*k, -.025)], 40)
    c.turn([(.052*k, -.025), (.052*k, 0), (0, 0)], 24)
    for r0, r1, n, shift in ((.052, .096, 8, 0), (.110, .134, 11, .5), (.148, .172, 18, 0)):
        for i in range(n):
            a, half = 2*pi*(i+shift)/n, .015/(r0+r1)
            c.sector(r0*k-.001, r1*k+.001, a-half, a+half, -.025, -.0005, 0, 1)
    c.into(o, 'casting', 'cast_iron')
    pit(o, circle(.173*k), -.02, .40)
