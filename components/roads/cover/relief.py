"""Roads / cover. Building blocks of cast pieces: turned rings, raised blocks, studs, letters, bars. Metres, z up, seen from above.

A Cast collects the faces of one part. Nothing has an underside: the ground or the pit below hides it."""
from mathutils import Vector, geometry

from components.traffic_signs.panel.alphabet import SERIES, glyph
from mcity.blender.parts import cos, np, pi, sin


class Cast:
    def __init__(self):
        self.v, self.f = [], []

    def add(self, verts, faces):
        n = len(self.v)
        self.v += [tuple(p) for p in verts]
        self.f += [tuple(n+i for i in f) for f in faces]

    def into(self, o, label, mat):
        o.add(label, mat, self.v, self.f)

    def turn(self, profile, n=48, middle=(0, 0)):
        """Surface of revolution. profile: (radius, z) from the outside to the middle; the last radius may be 0."""
        verts, faces = [], []
        for r, z in profile:
            if r > 0:
                verts += [(middle[0]+r*cos(2*pi*j/n), middle[1]+r*sin(2*pi*j/n), z) for j in range(n)]
        rings = len(verts)//n
        for i in range(rings-1):
            a, b = i*n, (i+1)*n
            faces += [(a+j, a+(j+1) % n, b+(j+1) % n, b+j) for j in range(n)]
        if profile[-1][0] == 0:
            verts.append((*middle, profile[-1][1]))
            a = (rings-1)*n
            faces += [(a+j, a+(j+1) % n, n*rings) for j in range(n)]
        self.add(verts, faces)

    def prism(self, base, top):
        """Raised piece with this outline below and above, both counterclockwise and equally long."""
        n = len(base)
        self.add([*base, *top], [tuple(range(n, 2*n)), *[(i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n)]])

    def sector(self, r0, r1, a0, a1, z0, z1, draft=.002, steps=None):
        """Raised piece of a ring between two radii and two angles."""
        steps = steps or max(1, round((a1-a0)*r1/.05))

        def outline(cut, z):
            turn = cut/((r0+r1)/2)
            a = [a0+turn+(a1-a0-2*turn)*i/steps for i in range(steps+1)]
            return [((r1-cut)*cos(t), (r1-cut)*sin(t), z) for t in a]+[((r0+cut)*cos(t), (r0+cut)*sin(t), z) for t in a[::-1]]
        lower, upper = outline(0, z0), outline(draft, z1)
        m = steps+1                                     # quads along the ring: flat and without long thin triangles
        k = 2*m
        self.add([*lower, *upper], [*[(k+i, k+i+1, 2*k-2-i, 2*k-1-i) for i in range(steps)],
                                    *[(i, (i+1) % k, (i+1) % k+k, i+k) for i in range(k)]])

    def box(self, middle, size, z0, z1, draft=0.):
        (x, y), (a, b) = middle, (size[0]/2, size[1]/2)
        corner = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        self.prism([(x+i*a, y+j*b, z0) for i, j in corner], [(x+i*(a-draft), y+j*(b-draft), z1) for i, j in corner])

    def studs(self, inside, pitch, size, z, high, cross=False):
        """Small raised diamonds in staggered rows, as on tread plate. inside(x, y): whether there is one here.
        cross: those of every other row are turned by a right angle."""
        reach = 24
        for i in range(-2*reach, 2*reach+1):
            for j in range(-reach, reach+1):
                x, y = (j+(i % 2)/2)*pitch[0], i*pitch[1]
                if inside(x, y):
                    a, b = (size[1]/2, size[0]/2) if cross and i % 2 else (size[0]/2, size[1]/2)
                    self.add([(x-a, y, z), (x, y-b, z), (x+a, y, z), (x, y+b, z), (x, y, z+high)],
                             [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])

    def word(self, text, height, z0, z1, radius=None, middle=pi/2, spread=1., at=(0, 0), turn=0.):
        """Raised capitals, straight or along a circle. radius: of the foot of the letters; at the lower half (sin(middle) < 0) they
        stand with their heads to the middle, so that all words are read from the same side. spread: factor on the spaces."""
        pen, last, runs = 0, 0, []
        for c in text:
            if c == ' ':
                pen, last = pen+2400*spread, 0
                continue
            left, wide, right = SERIES['C'][c]
            pen += spread*(last+left) if last else 0
            runs.append((pen, wide, c))
            pen, last = pen+wide, right
        unit = height/4000

        def place(u, w):
            if radius is None:
                return at[0]+u*cos(turn)-w*sin(turn), at[1]+u*sin(turn)+w*cos(turn)
            way = 1 if sin(middle) > 0 else -1
            r, a = radius+way*w, middle-way*u/(radius+way*height/2)
            return r*cos(a), r*sin(a)
        for start, wide, c in runs:
            loops = [[Vector((unit*(start-pen/2+wide*u/100), height*(1-v/100))) for u, v in thin(loop)] for loop in glyph(c, 'C')]
            for k, loop in enumerate(loops):
                if (sum(a.cross(b) for a, b in zip(loop, loop[1:]+loop[:1])) < 0) != (k > 0):
                    loop.reverse()
            flat = [p for loop in loops for p in loop]
            n, verts = len(flat), [place(*p) for p in flat]
            faces = []
            for t in geometry.tessellate_polygon(loops):
                a, b, d = (flat[i] for i in t)
                turned = (b-a).cross(d-a)
                if abs(turned) > 1e-8:           # no slivers
                    faces.append(tuple(n+i for i in (t if turned > 0 else t[::-1])))
            first = 0
            for loop in loops:
                m = len(loop)
                faces += [(first+i, first+(i+1) % m, n+first+(i+1) % m, n+first+i) for i in range(m)]
                first += m
            self.add([(*p, z0) for p in verts]+[(*p, z1) for p in verts], faces)


def thin(loop, miss=4.):
    """The outline of a letter with fewer points: a letter is 4 cm high here, not 25."""
    pts = np.array(loop, float)
    far = int(np.linalg.norm(pts-pts[0], axis=1).argmax())
    keep, stack = {0, far}, [(0, far), (far, len(pts))]
    ring = np.vstack([pts, pts[:1]])
    while stack:
        a, b = stack.pop()
        if b-a < 2:
            continue
        d = ring[b]-ring[a]
        q = ring[a+1:b]-ring[a]
        off = np.abs(q[:, 0]*d[1]-q[:, 1]*d[0])/max(np.hypot(*d), 1e-9)
        k = a+1+int(off.argmax())
        if off.max() > miss:
            keep.add(k)
            stack += [(a, k), (k, b)]
    return [loop[i] for i in sorted(keep)]
