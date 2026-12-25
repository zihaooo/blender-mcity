"""Roads / cover. Square and rectangular lids. z = 0 is the top of the frame.

lid        cast lid with studs in turning directions, a word in the middle, lift slots at two edges, usually in a concrete collar
polymer    hand hole of polymer concrete with round corners, two slots and two bolts, in its own box
"""
from components.roads.cover.lines import around, wider
from components.roads.cover.relief import Cast
from mcity.blender.parts import cos, np, pi, sin

LOW = -.006


def lid(o, length, width, word='TRAFFIC'):
    """The word reads along x. The border is wide at the two ends of the word and narrow above and below it, where the slots lie."""
    a, b, ends, sides = length/2, width/2, .05, .02
    c = Cast()

    def loop(d, z, more=0):
        x, y = a-ends*d-more, b-sides*d-more
        return [(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    steps = [loop(0, -.09), loop(0, -.002), loop(0, 0, .002), loop(1, 0), loop(1, -.014), loop(1, -.014, .006), loop(1, LOW, .006)]
    k = [p for ring in steps for p in ring]
    c.add(k, [*[(4*i+j, 4*i+(j+1) % 4, 4*i+4+(j+1) % 4, 4*i+4+j) for i in range(len(steps)-1) for j in range(4)], tuple(range(len(k)-4, len(k)))])
    slots = [(s*x, s*(b-sides-y)) for s in (1, -1) for x, y in ((.012, .020), (-.012, .050))]      # two at each side, not in line
    mark = -.21, -.05                            # a plain spot with a round button

    def free(x, y):
        return abs(x) < a-ends-.022 and abs(y) < b-sides-.018 and not (abs(x) < .115 and abs(y) < .028) \
            and not (abs(x-mark[0]) < .05 and abs(y-mark[1]) < .035) and all(abs(x-u) > .03 or abs(y-v) > .026 for u, v in slots)
    c.studs(free, (.040, .020), (.034, .014), LOW, .005, cross=True)
    c.turn([(.014, LOW), (.012, -.002), (0, -.002)], 12, mark)
    c.word(word, .036, LOW, 0, at=(0, -.018), spread=1.3)
    c.into(o, 'casting', 'cast_iron')
    c = Cast()
    for p in slots:
        c.box(p, (.026, .024), LOW, LOW+.0006)
    c.into(o, 'hole', 'shaft')


def rounded(a, b, r, z, steps=4):
    """Outline of a rectangle with round corners, counterclockwise."""
    middle = [(a-r, b-r, 0), (r-a, b-r, 1), (r-a, r-b, 2), (a-r, r-b, 3)]
    return [(x+r*cos(pi/2*(q+i/steps)), y+r*sin(pi/2*(q+i/steps)), z) for x, y, q in middle for i in range(steps+1)]


def polymer(o, length, width, rise, mat):
    a, b, down = length/2, width/2, -rise-.08
    c = Cast()
    rings = [rounded(a+.004, b+.004, .028, down), rounded(a, b, .028, -.008), rounded(a-.008, b-.008, .02, 0),
             rounded(a-.02, b-.02, .014, 0), rounded(a-.02, b-.02, .014, -.006), rounded(a-.026, b-.026, .01, -.006),
             rounded(a-.026, b-.026, .01, 0)]
    n = len(rings[0])
    c.add([p for ring in rings for p in ring], [*[(n*i+j, n*i+(j+1) % n, n*i+n+(j+1) % n, n*i+n+j) for i in range(len(rings)-1) for j in range(n)],
                                                tuple(range(n*(len(rings)-1), n*len(rings)))])
    c.into(o, 'box', mat)
    c = Cast()
    for s in (1, -1):
        c.box((s*(a-.17), 0), (.085, .014), -.002, .0005)
        c.turn([(.014, .0005), (0, .0005)], 10, (s*(a-.055), s*(b-.055)))
    c.into(o, 'hole', 'shaft')


def collar(o, inner, outline, top=0., foot=None, down=.12, turn=0., mat='collar', label='collar'):
    """Concrete around a casting, or the edge of the ground round a sunk one. inner: radius, or (length, width). outline: outer edge as
    n points. top: height there, one or n values; foot: height at the inner edge if it slopes. turn: of the outline against the piece."""
    p, n = outline, len(outline)
    top = np.broadcast_to(top, n)
    foot = top if foot is None else np.broadcast_to(foot, n)
    q = around(wider(inner, -.002), turn if np.ndim(inner) == 0 else 0., n)      # no slit at the rim
    rim = p*(1-.009/np.linalg.norm(p, axis=1))[:, None]
    low = np.minimum(foot, 0)-.02                # the inner wall ends below the iron
    c = Cast()
    c.add([(*v, z) for ring, high in ((p, top-down), (p, top-.009), (rim, top), (q, foot), (q, low)) for v, z in zip(ring, high)],
          [(n*i+j, n*i+(j+1) % n, n*i+n+(j+1) % n, n*i+n+j) for i in range(4) for j in range(n)])
    c.into(o, label, mat)
