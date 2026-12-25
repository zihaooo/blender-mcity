"""Roads / cover. Round cast covers, drawn from photos unrolled onto the ground. z = 0 is the top of the frame, R its outer radius.
The pick holes lie on the x axis; the first word reads from the south, above them.

signals         frame, two words on a sunk band, two rings of raised blocks, a disc in the middle and a bar along the pick holes
communications  narrow frame, fine studs, the word on a sunk crescent round half of them
waffle          fine studs over the whole face, no frame, a blank name strip or two holes; radius as listed
sanitary        SEWER / SANITARY in two arcs, fine studs, two raised rings
water           two rings of flat raised arcs round a disc, the word WATER beside it
ribs            three such rings, no word
rings           plain with raised rings
holed           flat grate with round holes on a square grid; radius as listed
named           the wide cover in the south-east pad: studs, a name plate, six bolts, two square holes
"""
from components.roads.cover.relief import Cast
from mcity.blender.parts import np, pi

LOW = -.005                                      # depth of the sunk fields
SIDE = .10                                       # the frame goes this far down
# outer radius of the kinds with one size
RADIUS = dict(signals=.38, communications=.34, sanitary=.355, water=.29, ribs=.295, rings=.305, named=.41)


def edge(R):
    return [(R, -SIDE), (R, -.002), (R-.003, 0)]


def seam(r, wide=.006, deep=-.012):
    """The joint between frame and cover."""
    return [(r+wide/2, 0), (r+wide/2, deep), (r-wide/2, deep), (r-wide/2, 0)]


def holes(o, places, size=(.032, .022)):
    c = Cast()
    for r, a in places:
        c.box((r*np.cos(a), r*np.sin(a)), size, -.002, .0006)
    c.into(o, 'hole', 'shaft')


def signals(o, top='TRAFFIC', bottom='SIGNAL'):
    c = Cast()
    c.turn([*edge(RADIUS['signals']), *seam(.302), (.243, 0), (.240, LOW), (.186, LOW), (.184, 0), (.173, 0), (.171, LOW), (.048, LOW), (.045, 0), (0, 0)], 64)
    for r0, r1, n in ((.120, .152, 18), (.074, .104, 12)):
        for k in range(n):
            a = 2*pi/n
            c.sector(r0, r1, (k+.17)*a, (k+.83)*a, LOW, 0)
    for a in (0, pi):                            # a bar along the pick holes; it also parts the two words
        c.sector(.046, .172, a-.055, a+.055, LOW, 0, steps=1)
        c.sector(.185, .2415, a-.10, a+.10, LOW, 0)
    long = 'TRAFFIC SIGNAL' == bottom
    c.word(top, .042, LOW, 0, radius=.192, middle=pi/2, spread=1.3)
    c.word(bottom, .034 if long else .042, LOW, 0, radius=.231 if long else .234, middle=-pi/2, spread=1. if long else 1.3)
    c.into(o, 'casting', 'cast_iron')
    holes(o, [(.272, 0), (.272, pi)])


def communications(o, word='COMMUNICATIONS'):
    c = Cast()
    c.turn([*edge(RADIUS['communications']), *seam(.274), (.262, 0), (.260, LOW), (0, LOW)], 64)
    field = .214
    c.studs(lambda x, y: x*x+y*y < (field-.004)**2, (.0215, .0105), (.018, .009), LOW, .0035)
    c.studs(lambda x, y: (field+.008)**2 < x*x+y*y < .255**2 and y < -.03, (.0215, .0105), (.018, .009), LOW, .0035)
    c.sector(field, field+.007, 0, pi, LOW, 0, .001)
    for a in (-.17, pi):                         # bridges at the ends of the crescent
        c.sector(field, .261, a, a+.17, LOW, 0)
    c.word(word, .036, LOW, 0, radius=field+.009, middle=pi/2, spread=.6)
    c.into(o, 'casting', 'cast_iron')
    holes(o, [(.268, a) for a in (-.08, pi+.08)], (.026, .026))


def waffle(o, R):
    """A blank name strip and one hole on the large one, two holes on the small one."""
    c, small = Cast(), R < .25
    c.turn([*edge(R), (R-.018, 0), (R-.020, LOW), (0, LOW)], 56)
    c.studs(lambda x, y: x*x+y*y < (R-.03)**2 and (small or abs(y-.06) > .02 or abs(x) > .16), (.0235, .0115), (.0195, .0095), LOW, .0035)
    if not small:
        c.box((0, .06), (.31, .034), LOW, -.0015, .002)
    c.into(o, 'casting', 'cast_iron')
    holes(o, [(.085, 0), (.085, pi)] if small else [(0, 0)], (.02, .02))


def holed(o, R):
    c, dark = Cast(), Cast()
    c.turn([*edge(R), (0, 0)], 40)
    c.into(o, 'casting', 'cast_iron')
    grid = .07*np.arange(-6, 7)
    for x in grid:
        for y in grid:
            if np.hypot(x, y) < R-.035:
                dark.turn([(.0225, .0005), (0, .0005)], 14, (x, y))
    dark.into(o, 'hole', 'shaft')


def sanitary(o):
    c = Cast()
    c.turn([*edge(RADIUS['sanitary']), *seam(.318), (.290, 0), (.288, LOW), (0, LOW)], 64)
    c.studs(lambda x, y: x*x+y*y < .215**2, (.0215, .0105), (.018, .009), LOW, .0035)
    c.word('SEWER', .042, LOW, -.001, radius=.234, middle=pi/2, spread=1.1)
    c.word('SANITARY', .042, LOW, -.001, radius=.276, middle=-pi/2, spread=1.1)
    c.into(o, 'casting', 'cast_iron')
    holes(o, [(.303, .1), (.303, pi+.1)])


def arcs(c, r0, r1, n, shift=0., gap=.010, skip=None):
    """A flat raised ring, cut by n narrow radial gaps. skip(angle): arcs with this middle are left out."""
    for k in range(n):
        a, half = 2*pi*(k+shift)/n, gap/(r0+r1)
        if skip is None or not skip(a+pi/n):
            c.sector(r0, r1, a+half, a+2*pi/n-half, LOW, 0, .001)


def water(o):
    c = Cast()
    c.turn([*edge(RADIUS['water']), (.223, 0), (.222, LOW), (0, LOW)], 56)

    def south(a):
        return abs((a+3*pi/2) % (2*pi)-pi)
    arcs(c, .165, .210, 8, .5, .013, lambda a: .5 < south(a) < 1)
    arcs(c, .087, .152, 8, .5, .013, lambda a: south(a) < 1)
    c.turn([(.074, LOW), (.073, 0), (0, 0)], 32)
    c.word('WATER', .044, LOW, 0, at=(0, -.140), spread=.7)
    c.into(o, 'casting', 'cast_iron')


def ribs(o):
    c = Cast()
    c.turn([*edge(RADIUS['ribs']), (.250, 0), (.249, LOW), (0, LOW)], 56)
    for r0, r1 in ((.198, .238), (.142, .184), (.086, .128)):
        arcs(c, r0, r1, 8, .5)
    c.turn([(.072, LOW), (.071, 0), (0, 0)], 32)
    c.into(o, 'casting', 'cast_iron')
    holes(o, [(.272, 0), (.272, pi)])


def rings(o):
    c = Cast()
    c.turn([*edge(RADIUS['rings']), *seam(.262), (.215, 0), (.213, LOW), (.186, LOW), (.184, 0), (.135, 0), (.133, LOW), (.105, LOW), (.103, 0),
            (.055, 0), (.053, LOW), (0, LOW)], 56)
    c.into(o, 'casting', 'cast_iron')
    holes(o, [(.236, .2), (.236, pi+.2)])


def named(o):
    c = Cast()
    R = RADIUS['named']
    c.turn([*edge(R), *seam(.385), (.345, 0), (.343, LOW), (0, LOW)], 72)
    bolts = [(.265*np.cos(a), .265*np.sin(a)) for a in np.radians([62, 118, 180, 242, 298, 0])]
    plate = (.195, .068)

    def free(x, y):
        return x*x+y*y < .334**2 and not (abs(x) < plate[0]+.01 and abs(y) < plate[1]+.008) and all(np.hypot(x-u, y-v) > .026 for u, v in bolts)
    c.studs(free, (.027, .0135), (.023, .0115), LOW, .004)
    c.box((0, 0), (2*plate[0], 2*plate[1]), LOW, -.001, .003)
    c.word('CONTECH', .062, -.001, .003, at=(0, -.012), spread=1.)
    c.box((0, -.052), (.28, .007), -.001, .002, .001)
    for p in bolts:
        c.turn([(.019, LOW), (.018, -.001), (0, -.001)], 12, p)
    c.into(o, 'casting', 'cast_iron')
    holes(o, [(.362, 0), (.362, pi)], (.034, .034))
    bores = Cast()
    for x, y in bolts:
        bores.box((x, y), (.012, .012), -.002, -.0004)
    bores.into(o, 'hole', 'shaft')
