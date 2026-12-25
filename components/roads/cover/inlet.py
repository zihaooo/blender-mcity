"""Roads / cover. Inlets at the curb. x runs along the curb, y to the curb and up it, z = 0 is the gutter at the foot of the curb.

Every inlet is made to measure and lies on the drawn ground like a skin, so that the iron is level with the concrete beside it: shapes.py
gives the heights of gutter and curb below it and the lines -front, hinge, back and lintel. The gutter is cut out below the grate. The
curb stays whole, because it is measured there; where the casting is open, a dark sheet covers it.

flat     grate of waved bars in the gutter, nothing at the curb
vaned    the same grate with a back on the curb face that has four openings: iron in their lower part, dark above
box      waved grate, and a hood on the curb face and top with one wide opening
"""
from components.roads.cover.relief import Cast
from mcity.blender.parts import np

RIM = .032
FLUSH, DARK = .007, .005                        # height above the concrete of the iron, and of the dark sheet in its openings
DEEP = .03                                      # the edges of the iron go into the concrete by this
POST, CORNER = .045, .022                       # width of the frame of a hood, size of the cut corners of its opening
WINDOW, FIRST, HIGH, ROUND = .10, .0185, .018, .012      # openings of a vaned back: width, start beside the middle, distance to the hinge, corners
LIT, SHADE = .72, .40                           # share of such an opening where the light falls on iron inside, and how much of it (read by model.py)
STEP = .008                                     # along the slope of the curb


class Ground:
    """The drawn gutter and curb below the inlet. y is counted from the straight mean lines; the points follow the bends."""

    def __init__(self, r):
        self.x, self.y, self.z, self.joint, self.face = (np.array(r['skin'][k]) for k in ('x', 'y', 'z', 'joint', 'face'))
        self.front, self.hinge = r['front'], r['hinge']

    def bent(self, x, y):
        """y with the bend of the joint at the front, that of the curb from the hinge on, and a mixture between."""
        share = np.clip((np.asarray(y)+self.front)/(self.hinge+self.front), 0, 1)
        return y+share*np.interp(x, self.x, self.face)+(1-share)*np.interp(x, self.x, self.joint)

    def at(self, x, y):
        i, j = ((p-g[0])/(g[1]-g[0]) for p, g in ((np.asarray(x), self.x), (np.asarray(y), self.y)))
        a, b = (np.clip(np.floor(p).astype(int), 0, len(g)-2) for p, g in ((i, self.x), (j, self.y)))
        i, j = i-a, j-b
        return (1-i)*((1-j)*self.z[a, b]+j*self.z[a, b+1])+i*((1-j)*self.z[a+1, b]+j*self.z[a+1, b+1])

    def above(self, x, y, high):
        """Points at this distance from the ground."""
        y = self.bent(x, y)
        slope = (self.at(x, y+.004)-self.at(x, y-.004))/.008
        size = np.hypot(1, slope)
        return np.c_[x, y-high*slope/size, self.at(x, y)+high/size]


def bars(c, ground, length, rows=7, columns=4):
    """Waved bars along the curb and lower ribs across them, inside the rim of the grate."""
    a, front, hinge = length/2, ground.front, ground.hinge

    def bar(line, wide, deep, high, way):
        """Top and both sides, without the underside, tilted with the ground. way: across the bar, to the left of its line."""
        (x, y), (u, v) = np.array(line).T, np.array(way)*wide/2
        right, left = ground.above(x-u, y-v, high), ground.above(x+u, y+v, high)
        k = np.stack([right-(0, 0, deep), right, left, left-(0, 0, deep)], 1).reshape(-1, 3)
        c.add(k, [(4*i+j, 4*i+4+j, 4*i+5+j, 4*i+1+j) for i in range(len(x)-1) for j in range(3)])
    along, pitch = np.linspace(RIM-a, a-RIM, 17), (front+hinge-2*RIM)/rows
    for i in range(1, rows):
        bar([(x, -front+RIM+i*pitch+.33*pitch*np.cos(1.5*np.pi*x/(a-RIM))) for x in along], .48*pitch, .04, FLUSH-.0005, (0, 1))
    for k in range(1, columns):
        bar([(-a+RIM+(length-2*RIM)*k/columns, y) for y in np.linspace(RIM/2-front, hinge-RIM/2, 14)], .024, .03, FLUSH-.001, (-1, 0))


def lines(a, b, step):
    return np.linspace(a, b, int(np.ceil((b-a)/step-1e-6))+1).tolist()


def plate(c, ground, xs, ys, *openings):
    """Skin of iron on the ground from the joint to the last of ys, with the lines xs and ys, without the opening of the grate and the
    other openings (from x, to x, from y, to y, cut, below, above), with sides at every edge. In the corners of an opening half a cell stays: cut is
    its length, below and above its width at both ends."""
    a, front, hinge = max(xs), ground.front, ground.hinge
    openings = [(RIM-a, a-RIM, RIM-front, hinge-RIM, 0, 0, 0), *openings]
    xs, ys = [*xs, RIM-a, a-RIM], [*ys, *lines(-front, RIM-front, .02), *lines(RIM-front, hinge-RIM, .06), *lines(hinge-RIM, hinge, STEP)]
    xs, ys = (np.array(sorted(set(np.round(v, 5)))) for v in (xs, ys))
    n, faces = len(ys), []
    for i, (x0, x1) in enumerate(zip(xs, xs[1:])):
        for j, (y0, y1) in enumerate(zip(ys, ys[1:])):
            x, y = (x0+x1)/2, (y0+y1)/2
            square = [n*i+j, n*i+n+j, n*i+n+j+1, n*i+j+1]      # corners of the cell from the lower left one, counterclockwise
            for x2, x3, y2, y3, cut, under, over in openings:
                if x2 < x < x3 and y2 < y < y3:
                    left, right, below, above = x < x2+cut, x > x3-cut, y < y2+under, y > y3-over
                    if (left or right) and (below or above):
                        del square[{(1, 0): 2, (0, 0): 3, (0, 1): 0, (1, 1): 1}[int(left), int(above)]]
                    else:
                        square = []
                    break
            if square:
                faces.append(tuple(square))
    x, y = (v.ravel() for v in np.meshgrid(xs, ys, indexing='ij'))
    m, edges = len(x), {(f[k-1], f[k]) for f in faces for k in range(len(f))}
    sides = [(p, p+m, q+m, q) for p, q in sorted(edges) if (q, p) not in edges]
    used = sorted({k for f in [*faces, *sides] for k in f})
    place, points = {k: i for i, k in enumerate(used)}, np.vstack([ground.above(x, y, FLUSH), ground.above(x, y, -DEEP)])
    c.add(points[used], [tuple(place[k] for k in f) for f in [*faces, *sides]])


def hole(r, edge=.004):
    """Outline of what the grate cuts out of the gutter and the paint, this far within its own, along the bent joint and curb."""
    a, skin = r['length']/2-edge, r['skin']
    x = np.linspace(-a, a, 9)
    front = np.interp(x, skin['x'], skin['joint'])-r['front']+edge
    back = np.maximum(np.interp(x, skin['x'], skin['face'])+r['hinge']-edge, -.002)
    return np.r_[np.c_[x, front], np.c_[x, back][::-1]]


def dark(o, ground, length, start, end, high=DARK, label='throat', mat='shaft'):
    """The sheet on what is not cut out below the openings."""
    a = length/2-.02
    xs, ys = lines(-a, a, .025), lines(start, end, STEP)
    x, y = (v.ravel() for v in np.meshgrid(xs, ys, indexing='ij'))
    n, c = len(ys), Cast()
    c.add(ground.above(x, y, high), [(n*i+j, n*i+n+j, n*i+n+j+1, n*i+j+1) for i in range(len(xs)-1) for j in range(n-1)])
    c.into(o, label, mat)


def flat(o, r, ground):
    c, a = Cast(), r['length']/2
    plate(c, ground, lines(-a, a, .03), [])
    bars(c, ground, r['length'])
    c.into(o, 'casting', 'cast_iron')
    dark(o, ground, r['length'], -.02, r['hinge']-.01)


def vaned(o, r, ground):
    c, a, low = Cast(), r['length']/2, r['hinge']+HIGH
    high = low+.46*(r['back']-r['hinge'])
    side = [(p, p+WINDOW) for p in (FIRST, FIRST+WINDOW+.037)]
    side += [(-q, -p) for p, q in side]
    xs = [-a, 0, a, *[v for p, q in side for v in (p, *lines(p+ROUND, q-ROUND, .03), q)]]
    ys = [*lines(r['hinge'], low, STEP), *lines(low+ROUND, high-ROUND, STEP), *lines(high, r['back'], STEP)]
    plate(c, ground, xs, ys, *[(p, q, low, high, ROUND, ROUND, ROUND) for p, q in side])
    bars(c, ground, r['length'])
    c.into(o, 'casting', 'cast_iron')
    dark(o, ground, r['length'], min(-.02, r['hinge']-.01), high+.01)
    dark(o, ground, r['length'], low-.005, low+LIT*(high-low), DARK+.001, 'floor', 'cast_iron')


def box(o, r, ground):
    c, a, high = Cast(), r['length']/2, r['lintel']
    b, steep = a-POST, (ground.at(0, high)-ground.at(0, high-.01))/.01
    turn = CORNER/float(np.hypot(1, steep))
    xs = [-a, a, -b, b, *lines(CORNER-b, b-CORNER, .03)]
    ys = [*lines(r['hinge'], high-turn, STEP), *lines(high, high+.06, STEP), *lines(high+.06, r['back'], .03)]
    plate(c, ground, xs, ys, (-b, b, r['hinge'], high, CORNER, 0, turn))
    bars(c, ground, r['length'])
    c.into(o, 'casting', 'cast_iron')
    dark(o, ground, r['length'], -.02, high+.01)
