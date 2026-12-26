"""Tree geometry in numpy: branch skeleton, tapered wood, leaves and needle twigs. Dimensions in metres.

A tree is grown towards the foliage it has to carry. Shoots are scattered in clumps inside a crown
envelope, and the branches are the shortest network that reaches them from the stem. Branch radii
follow from the number of shoots each branch feeds.
"""
import numpy as np

UP = np.array([0., 0., 1.])


def unit(v):
    return v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def across(d, rng=None):
    """A unit vector perpendicular to each direction, turned at random about it if asked."""
    d = np.atleast_2d(d)
    helper = np.where(np.abs(d[:, 2:]) < .9, UP, [1., 0., 0.])
    a = unit(np.cross(d, helper))
    if rng is None:
        return a
    t = rng.uniform(0, 2*np.pi, len(d))[:, None]
    return a*np.cos(t)+np.cross(d, a)*np.sin(t)


class Outline:
    """Crown read from photos taken from two or more directions.

    s['views'] holds rows of (azimuth of the image's right-hand side in degrees, [(height, left, right), ...]): the edges
    of the foliage measured from the trunk foot, in metres at the model's own size. pad: how far the leaves stand out.
    """
    def __init__(self, s):
        self.a = np.radians([v[0] for v in s['views']])
        self.rows, self.pad = [np.transpose(v[1]) for v in s['views']], s.get('pad', .1)
        self.lean = np.linalg.pinv(np.c_[np.cos(self.a), np.sin(self.a)])

    def edges(self, z):
        """Left and right edge of every view at these heights."""
        return np.array([[np.interp(z, r[0], r[i]) for r in self.rows] for i in (1, 2)])

    def section(self, z):
        """Centre and the half widths of the crown at these heights."""
        left, right = self.edges(z)
        return ((left+right)/2).T @ self.lean.T, np.maximum((right-left)/2-self.pad, .02).T

    def inside(self, q, slack=0.):
        """Which of these points lie between the edges of every view? slack: metres beyond them."""
        left, right = self.edges(q[:, 2])
        off = (q[:, :2] @ [np.cos(self.a), np.sin(self.a)]).T
        top = min(r[0][-1] for r in self.rows)-self.pad
        return ((off > left+self.pad-slack) & (off < right-self.pad+slack)).all(0) & (q[:, 2] < top+slack)

    def tips(self, low, gap):
        """Ends of the limbs that make the bulges of the outline, at least gap apart, and the top of the crown."""
        z = np.arange(low, min(r[0][-1] for r in self.rows)-self.pad, gap/2)
        mid = self.section(z)[0]
        found = [[*mid[-1], z[-1]]]
        for i, d in enumerate(np.c_[np.cos(self.a), np.sin(self.a)]):
            for sign, edge in zip((-1, 1), self.edges(z)[:, i]):
                out = sign*edge-self.pad
                near = np.array([out[max(0, k-2):k+3].max() for k in range(len(z))])
                found += [[*(mid[k]+(sign*out[k]-mid[k] @ d)*d), z[k]] for k in np.flatnonzero((out == near) & (out > .1))]
        return spread(np.array(found), gap)

    def reach(self, z, phi):
        """Distance from the axis through the foot to the nearest edge in this direction."""
        left, right = self.edges(np.atleast_1d(z))
        c = np.cos(phi-self.a)[:, None]
        return float(np.maximum(np.where(c > .1, (right-self.pad)/np.maximum(c, .1), np.where(c < -.1, (left+self.pad)/np.minimum(c, -.1), 9.)).min(), .05))


class Envelope:
    """Crown outline: radius against height, with slow lobes around the stem."""
    def __init__(self, s, rng):
        self.outline = Outline(s) if 'views' in s else None
        self.lo, self.hi, self.r = s['base']*s['height'], s['height'], s['width']/2
        self.t, self.f = np.transpose(s['profile'])
        self.lobe, self.lean, self.height, self.bend = s.get('lobes', .16), s.get('lean', 0.), s['height'], s.get('bend', 1.6)
        self.phase = rng.uniform(0, 2*np.pi, 6)

    def radius(self, z, phi):
        if self.outline:
            return self.outline.reach(z, phi)
        t = (z-self.lo)/(self.hi-self.lo)
        p = self.phase
        wave = (np.sin(2*phi+p[0]+3*t)+np.sin(3*phi+p[1]-4*t)+.7*np.sin(5*phi+p[2]+7*t))/2.7
        return self.r*np.interp(t, self.t, self.f)*(1+self.lobe*wave)

    def sample(self, n, rng, shell):
        """Points in the envelope. A larger shell value pushes them towards the outside."""
        z = np.linspace(self.lo, self.hi, 200)
        weight = np.interp((z-self.lo)/(self.hi-self.lo), self.t, self.f)**1.5+.02
        z = np.interp(rng.random(n), np.cumsum(weight)/weight.sum(), z)
        phi = rng.uniform(0, 2*np.pi, n)
        r = self.radius(z, phi)*rng.random(n)**(1/(2+shell))
        return np.c_[r*np.cos(phi)+self.shift(z), r*np.sin(phi), z]

    def shift(self, z):
        return self.lean*self.height*np.clip(z/self.height, 0, 1)**self.bend


def spread(points, gap):
    """Keep points at least gap apart, in their given order."""
    kept = []
    for p in points:
        if not kept or (np.sum((np.array(kept)-p)**2, axis=1) > gap*gap).all():
            kept.append(p)
    return np.array(kept)


def shoots(s, rng):
    """Where the leafy shoots sit: loose clumps with gaps between them."""
    env = Envelope(s, rng)
    size = s['clump']*s['width']
    centres = spread(env.sample(s['clumps']*12, rng, 2.5), size*s.get('gap', .8))[:s['clumps']]
    owner = rng.integers(0, len(centres), int(s['shoots']*2.2))
    d = unit(rng.normal(size=(len(owner), 3)))
    d[:, 2] = np.where(d[:, 2] < -.35, -d[:, 2], d[:, 2])           # clumps are open underneath
    p = centres[owner]+d*size*s.get('tight', 1.)*[1, 1, s.get('flat', .75)]*rng.random((len(owner), 1))**.45
    x = p[:, 0]-env.shift(p[:, 2])
    phi, r = np.arctan2(p[:, 1], x), np.hypot(x, p[:, 1])
    ok = (p[:, 2] > env.lo) & (p[:, 2] < env.hi) & (r < env.radius(p[:, 2], phi)*1.06)
    return p[ok][:s['shoots']]


def measured(s, rng):
    """Shoots inside an outline read from photos, for a tree that is planted once."""
    outline = Outline(s)
    a, rows, section = outline.a, outline.rows, outline.section
    pad, size, p = outline.pad, s['clump']*s['width'], rng.uniform(0, 2*np.pi, 3)
    lo, hi = min(r[0][0] for r in rows)+pad+.5*s['leaf'][0]*s.get('droop', .3), max(r[0][-1] for r in rows)-pad

    def radius(z, phi, half):
        w = np.cos(phi[:, None]-a)**4+1e-3
        wave = np.sin(2*phi+p[0]+2*z)+np.sin(3*phi+p[1]-3*z)+.7*np.sin(5*phi+p[2]+5*z)
        return (half*w).sum(1)/w.sum(1)*(1+s.get('lobes', .08)*wave/2.7)

    grid = np.linspace(lo, hi, 200)
    weight = section(grid)[1].mean(1)**1.5+.01
    n = s['clumps']*14
    z = np.interp(rng.random(n), np.cumsum(weight)/weight.sum(), grid)
    phi = rng.uniform(0, 2*np.pi, n)
    mid, half = section(z)
    r = np.maximum(radius(z, phi, half)-size*s.get('inset', .6), .01)*rng.random(n)**(1/(2+s.get('shell', 2.5)))
    edge = []                                                        # clumps on both edges in all photos come first
    for h in np.arange(lo+size*.3, hi, size*1.5):
        mid_h, half_h = section(np.array([h+rng.uniform(-.3, .3)*size]))
        for i in range(len(a)):
            for side in (-1, 1):
                out = side*max(half_h[0, i]-size*s.get('inset', .6), 0)
                edge.append([mid_h[0, 0]+out*np.cos(a[i]), mid_h[0, 1]+out*np.sin(a[i]), h])
    centres = np.r_[edge, np.c_[mid[:, 0]+r*np.cos(phi), mid[:, 1]+r*np.sin(phi), z]]
    centres = spread(centres, size*s.get('gap', .8))[:s['clumps']]
    owner = rng.integers(0, len(centres), int(s['shoots']*2.5))
    d = unit(rng.normal(size=(len(owner), 3)))
    d[:, 2] = np.where(d[:, 2] < -.35, -d[:, 2], d[:, 2])
    q = centres[owner]+d*size*[1, 1, s.get('flat', .75)]*rng.random((len(owner), 1))**.45
    mid, half = section(q[:, 2])
    x, y = (q[:, :2]-mid).T
    ok = (q[:, 2] > lo) & (q[:, 2] < hi) & (np.hypot(x, y) < radius(q[:, 2], np.arctan2(y, x), half))
    if s.get('cut'):
        ok &= outline.inside(q)
    for azimuth, at, wide, low in s.get('notches', ()):              # sky between two tops, seen in one of the photos
        off = np.abs(q[:, :2] @ [np.cos(np.radians(azimuth)), np.sin(np.radians(azimuth))]-at)
        ok &= off > wide*np.clip((q[:, 2]-low)/.3, 0, 1)
    return q[ok][:s['shoots']]


def stems(s, rng):
    """One polyline per stem, from below the ground into the crown."""
    lines = []
    n = s.get('stems', 1)
    for k in range(n):
        top = s['height']*s.get('leader', .8)*(1 if k == 0 else rng.uniform(.7, .95))
        z = np.r_[-.15, np.arange(0, top, max(.12, s['height']*.03)), top]
        t = np.clip(z/top, 0, 1)
        phi = 2*np.pi*(k+rng.uniform(-.2, .2))/n
        out = 0 if n == 1 else s['width']*s.get('splay', .22)
        sway = s['height']*s.get('sway', .012)
        p = rng.uniform(0, 2*np.pi, 2)
        foot = s.get('foot', .06)*(n > 1)
        x = np.cos(phi)*(foot+out*t**1.2)+sway*np.sin(5*t+p[0])*t+s.get('lean', 0.)*s['height']*t**s.get('bend', 1.6)
        y = np.sin(phi)*(foot+out*t**1.2)+sway*np.sin(6*t+p[1])*t
        lines.append(np.c_[x, y, z])
    return lines


def boughs(s, rng):
    """Heavy limbs leaving the trunk: (count, lowest, highest, reach, climb), the heights as fractions of the tree.

    Reach is a fraction of the crown radius at the end of the limb, climb the rise over the run.
    """
    n, low, high, reach, climb = s['boughs']
    env, turn, lines = Envelope(s, rng), rng.uniform(0, 2*np.pi), []
    for k in range(n):
        z = s['height']*(low+(high-low)*(k+rng.uniform(.1, .9))/n)
        phi = turn+2.4*k+rng.uniform(-.35, .35)
        steep = climb*rng.uniform(.75, 1.3)*(1+.8*k/n)
        run = reach*env.r*rng.uniform(.85, 1.1)*(1-.35*k/n)
        run = min(run, (s['height']*.93-z)/steep)
        t = np.linspace(0, 1, max(5, int(run*np.hypot(1, steep)/(s['height']*.04))))
        bend = rng.uniform(-.5, .5)*t**1.5+.09*np.sin(9*t+rng.uniform(0, 6.28))*t
        r = run*t
        zz = z+run*steep*(.72*t+.28*t**2)+.02*s['height']*np.sin(7*t+rng.uniform(0, 6.28))*t
        lines.append(np.c_[r*np.cos(phi+bend)+env.shift(np.full(len(t), z)), r*np.sin(phi+bend), zz])
    return lines


def limbs(s, rng):
    """Frame of a tree whose limbs leave a leader one above the other, for kinds with a 'limbs' field.

    Return (nodes, parent of each, length behind each) and the curves that carry the foliage. Fields of s['limbs']:
    n: number of limbs; pitch: rise of the chord at the lowest and highest limb, in radians; arch: height of the bow
    over the chord as a share of the reach (negative: hollow, tips turn up); uneven: spread of the limb lengths;
    tips: measured limb ends (x, y, z, height of the fork, arch) of a single known tree.
    """
    g, H, env = s['limbs'], s['height'], Envelope(s, rng)
    pos, parent, path, curves = [], [], [], []

    def add(line, j):
        for i, p in enumerate(line):
            parent.append(j if i == 0 else len(pos)-1)
            path.append(0 if parent[-1] < 0 else path[parent[-1]]+np.linalg.norm(p-pos[parent[-1]]))
            pos.append(p)
        return len(pos)-len(line)

    lines = stems(s, rng)
    first = [add(line, -1) for line in lines]
    curves += [line[line[:, 2] > line[-1, 2]-H*g.get('crest', .14)] for line in lines]
    lo, n = s['base']*H*.9, g['n']
    plan = [(0, z0, None, np.array(tip), arch) for *tip, z0, arch in g.get('tips', ())]
    for tip in env.outline.tips(lo, .1*s['width']) if env.outline else ():
        rise = np.hypot(*tip[:2])*np.tan(np.interp((tip[2]-lo)/(H-lo), [0, 1], g['pitch']))
        plan.append((0, max(lo, tip[2]-max(rise, .1*H)), None, tip, g.get('arch', .1)))
    for k in range(n):
        q = (k+rng.uniform(.1, .9))/n
        phi = 2.4*k+rng.normal()*.35
        plan.append((k % len(lines), lo+(lines[k % len(lines)][-1, 2]*.97-lo)*q**g.get('low', 1.),
                     (phi, np.interp(q, [0, 1], g['pitch'])+rng.normal()*.1, rng.uniform(1-g.get('uneven', .3), 1.06)),
                     None, g.get('arch', .1)))
    for stem, z0, grown, b, arch in plan:
        i = int(np.argmin(np.abs(lines[stem][:, 2]-z0)))
        a = lines[stem][i]
        if grown:
            phi, pitch, size = grown
            z = a[2]
            for _ in range(8):                                       # the end lies on the crown outline
                r = env.radius(min(z, H), phi)*size
                b = np.array([env.shift(z)+r*np.cos(phi), r*np.sin(phi), z])
                z = .5*z+.5*min(H*.99, a[2]+np.hypot(*(b-a)[:2])*np.tan(pitch))
        reach = np.hypot(*(b-a)[:2])
        m = max(3, int(np.linalg.norm(b-a)/.2))
        t = np.arange(1, m+1)[:, None]/m
        side = unit(np.cross(b-a, UP))
        curve = a+(b-a)*t+4*t*(1-t)*reach*arch*UP+side*np.sin(np.pi*t*1.5)*reach*rng.normal()*.05
        add(curve, first[stem]+i)
        curves.append(np.vstack([a, curve]))
    return (pos, parent, path), curves


def traced(s, rng):
    """Frame of a tree whose limbs were traced in the leafless November photos, and the points that carry its leaves.

    Fields: carry: outer share of a traced limb that carries leaves; fill: grown limbs are added where the nearest traced
    one is farther than this share of the width (0: none), because thin or hidden limbs escape the tracing. trunks: the
    first traced limbs that are stems (1), which carry the grown limbs in turn. follow: 1 moves a grown limb with its
    stem, for a stem that leans or stands off the origin (0: only its foot moves, the tip stays on the crown outline).
    stem_carry: the same as carry for the stems (carry), small for a leader that is bare between its limbs.
    cut: metres a limb may stand out of the July outline (views); the rest of it is cut off, and no leaves grow beyond the outline.
    """
    pos, parent, path, curves = [], [], [], []
    outline = Outline(s) if 'cut' in s else None

    def add(line):
        j = int(np.linalg.norm(np.array(pos)-line[0], axis=1).argmin())
        for p in line[1:]:
            path.append(path[j]+np.linalg.norm(p-pos[j]))
            parent.append(j)
            pos.append(p)
            j = len(pos)-1

    for k, limb in enumerate(s['traced']):
        line = np.asarray(limb['line'], float)
        if not pos:
            pos, parent, path = [line[0]-[0, 0, .15], line[0]], [-1, 0], [0., .15]
        elif line[0, 2] < s.get('stools', -9.):                      # one of several stems, with a foot of its own
            pos += [line[0]-[0, 0, .15], line[0]]; parent += [-1, len(pos)-2]; path += [0., .15]
        if outline:                                                  # up to the last point inside
            line = line[:max(2, 1+max(np.flatnonzero(outline.inside(line, s['cut'])), default=0))]
        add(line)
        share = s.get('stem_carry' if k < s.get('trunks', 1) else 'carry', s.get('carry', .6))
        curves.append(line[int(len(line)*(1-share)):])
    if 'limbs' in s and s.get('fill', .12):
        trunks = [np.asarray(limb['line'], float) for limb in s['traced'][:s.get('trunks', 1)]]
        known = np.array(pos)
        for k, line in enumerate(limbs(s, rng)[1][s.get('stems', 1):]):
            trunk = trunks[k % len(trunks)]
            foot = trunk[int(np.abs(trunk[:, 2]-line[0, 2]).argmin())]
            if s.get('follow') and line[0, 2] > trunk[-1, 2]:        # above the top of a lower stem
                continue
            line = line+(foot-line[0])*np.linspace(1, 0. if outline else s.get('follow', 0.), len(line))[:, None]
            if np.linalg.norm(known-line[-1], axis=1).min() < s.get('fill', .12)*s['width']:
                continue
            if outline:
                line = line[:max(2, 1+max(np.flatnonzero(outline.inside(line, s['cut'])), default=0))]
            add(line)
            curves.append(line)
    if 'limbs' in s:
        p = sprays(dict(s, shoots=round(s['shoots']*(1.6 if outline else 1))), [c for c in curves if len(c) > 1], rng)
        if outline:
            p = rng.permutation(p[outline.inside(p)])[:s['shoots']]
        return (pos, parent, path), p
    carry = []
    for line in curves:
        n = max(2, int(np.linalg.norm(np.diff(line, axis=0), axis=1).sum()/s['shoot']))
        k = np.linspace(0, len(line)-1, n)
        carry.append(np.stack([np.interp(k, np.arange(len(line)), c) for c in line.T], 1))
    carry = np.concatenate(carry)
    carry = carry[carry[:, 2] > s['base']*s['height']]
    if outline:
        carry = carry[outline.inside(carry)]
    if s.get('near'):                                                # free shoots only around the traced limbs, so the gaps between them stay open
        free = (measured if 'views' in s else shoots)(dict(s, shoots=4*s['shoots']), rng)
        gap = np.array([np.linalg.norm(np.array(pos)-q, axis=1).min() for q in free])
        return (pos, parent, path), np.r_[carry, free[gap < s['near']*s['width']][:s['shoots']]]
    return (pos, parent, path), np.r_[carry, (measured if 'views' in s else shoots)(s, rng)]


def bare(P, parent, r, ends, grow, span, s, rng):
    """The fine twigs that show when the leaves are off: branches too thin for the wood part, and twigs along each shoot."""
    i = np.flatnonzero((parent >= 0) & (r < s.get('least', 0.)))
    a, b = P[parent[i]], P[i]
    ok = np.linalg.norm(b-a, axis=1) > 1e-3
    a, b, wide = a[ok], b[ok], r[i][ok]
    d = unit(b-a)
    u = across(d)
    w = np.cross(d, u)
    ring = [np.cos(t)*u+np.sin(t)*w for t in (0, 2.0944, 4.1888)]
    v = np.stack([a+q*wide[:, None]*1.1 for q in ring]+[b+q*wide[:, None] for q in ring], 1).reshape(-1, 3)
    f = np.array([(0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (2, 0, 3), (2, 3, 5)])
    f = (f[None]+6*np.arange(len(a))[:, None, None]).reshape(-1, 3)
    size = np.repeat(np.linalg.norm(b-a, axis=1), 6)
    uv = np.stack([np.tile([0, .3, .6, 0, .3, .6], len(a))*.02, np.tile([0, 0, 0, 1, 1, 1], len(a))*size], 1)[f.ravel()]
    k, tip = s.get('twiglets', 4), s.get('tip', .004)
    t = (np.arange(k)+rng.random((len(ends), k)))/k
    spin = 2.4*np.arange(k)+rng.uniform(0, 6.28, (len(ends), 1))
    u = across(grow)
    w = np.cross(grow, u)
    side = (u[:, None]*np.cos(spin)[..., None]+w[:, None]*np.sin(spin)[..., None])*s.get('twig_open', .8)+grow[:, None]+UP*s.get('twig_lift', .15)
    start = np.r_[P[ends], (P[ends][:, None]+grow[:, None]*(t*span[:, None])[..., None]*.9).reshape(-1, 3)]
    length = np.r_[span, (span[:, None]*(1.15-t)*s.get('twig', .7)*rng.uniform(.6, 1.2, t.shape)).ravel()]
    fine = (sprigs if s.get('twig_flat') else twigs)(start, np.r_[grow, side.reshape(-1, 3)], length, np.r_[np.full(len(ends), tip*1.6), np.full(t.size, tip)], rng)
    return join((v, f, uv), fine) if len(a) else fine


def winter(s, at, tips, rng):
    """Wood and twigs of a plant that is planted many times, grown apart from its leaves: the leaves stay as they are.

    at: the shoots, tips: their ends. s['winter'] overrides the fields of the kind for the wood (stems, foot, splay, leader, trunk,
    tip, least, sides, rise, balance, boughs) and adds: smooth: rounds of smoothing that straighten the limbs; fin: branches thinner
    than this are flat strips of two triangles, not prisms; spray: twigs on each shoot; twig: their length as a share of the
    shoot; twig_width in metres; twig_open, twig_lift: how far they spread and turn up; wander: bend of the twigs;
    suckers: number, least and greatest height as shares of the plant's, and reach of short shoots from the ground.
    """
    s = {**s, **s['winter']}
    P, parent, ends = network(s, at, rng)
    r, load = radii(parent, s['tip'], s['trunk'])
    heir = np.full(len(P), -1)
    for i in np.argsort(load, kind='stable'):
        if parent[i] >= 0:
            heir[parent[i]] = i
    mid = np.flatnonzero((parent >= 0) & (heir >= 0))
    for _ in range(s.get('smooth', 6)):
        P[mid] = .5*P[mid]+.25*(P[parent[mid]]+P[heir[mid]])
    wood = tubes(P, parent, r, load, s['least'], s['sides'])
    i = np.flatnonzero((parent >= 0) & (r < s['least']))
    i = i[np.linalg.norm(P[i]-P[parent[i]], axis=1) > 1e-3]
    thin = r[i] < s.get('fin', 0.)
    parts = []
    for i, prism in ((i[~thin], True), (i[thin], False)):
        if not len(i):
            continue
        a, b, wide = P[parent[i]], P[i], r[i][:, None]
        u = across(b-a)
        w = np.cross(unit(b-a), u)
        if prism:
            ring = [np.cos(t)*u+np.sin(t)*w for t in (0, 2.0944, 4.1888)]
            v = np.stack([a+q*wide for q in ring]+[b+q*wide for q in ring], 1).reshape(-1, 3)
            f = np.array([(0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (2, 0, 3), (2, 3, 5)])
        else:
            v = np.stack([a-w*wide*1.2, a+w*wide*1.2, b+w*wide*1.2, b-w*wide*1.2], 1).reshape(-1, 3)
            f = np.array([(0, 1, 2), (0, 2, 3)])
        k = 6 if prism else 4
        size = np.linalg.norm(b-a, axis=1)[:, None]
        uv = np.stack(np.broadcast_arrays([0, .01, .02, 0, .01, .02] if prism else [0, .02, .02, 0], size*([0, 0, 0, 1, 1, 1] if prism else [0, 0, 1, 1])), -1)
        parts.append((v, (f[None]+k*np.arange(len(i))[:, None, None]).reshape(-1, 3), uv[:, f.ravel()].reshape(-1, 2)))
    start, k, bend = P[ends], s.get('spray', 6), s.get('wander', .25)
    if s.get('suckers'):                                             # short shoots from the ground around the stems
        n, low, high, reach = s['suckers']
        phi, out = rng.uniform(0, 2*np.pi, n), reach*s['width']/2*rng.random(n)**.5
        a = np.c_[np.cos(phi)*out, np.sin(phi)*out, np.full(n, -.03)]
        h = s['height']*rng.uniform(low, high, n)[:, None]
        start, tips = np.r_[start, a], np.r_[tips, a+h*(UP+a/s['width']*.5+rng.normal(size=(n, 3))*[.15, .15, 0])]
    grow, span = unit(tips-start), np.linalg.norm(tips-start, axis=1)
    t = .1+.85*(np.arange(k)+rng.random((len(start), k)))/k
    spin = 2.4*np.arange(k)+rng.uniform(0, 6.28, (len(start), 1))
    u = across(grow)
    w = np.cross(grow, u)
    side = (u[:, None]*np.cos(spin)[..., None]+w[:, None]*np.sin(spin)[..., None])*s.get('twig_open', .8)+grow[:, None]+UP*s.get('twig_lift', .15)
    side = unit(side+rng.normal(size=side.shape)*bend).reshape(-1, 3)
    q = (start[:, None]+grow[:, None]*(t*span[:, None])[..., None]).reshape(-1, 3)
    size = (s['shoot']*s.get('twig', .9)*(1.2-.6*t)*rng.uniform(.6, 1.25, t.shape)).ravel()
    fork = q+side*(size*rng.uniform(.3, .75, len(q)))[:, None]
    small = unit(side+rng.normal(size=side.shape)*.55+UP*s.get('twig_lift', .15))
    wide = s.get('twig_width', 3*s['tip'])
    a, d = np.r_[start, q, fork], np.r_[grow, side, small]
    L = np.r_[span, size, size*rng.uniform(.35, .7, len(q))]
    W = np.r_[np.full(len(start), wide*1.5), np.full(len(q), wide), np.full(len(q), wide*.8)]
    u = across(d, rng)*W[:, None]/2                                  # every twig is one tapered triangle
    v = np.stack([a-u, a+u, a+d*L[:, None]], 1).reshape(-1, 3)
    parts.append((v, np.arange(len(v)).reshape(-1, 3), np.stack([np.tile([0, 1, .5], len(a))*np.repeat(W, 3), np.tile([0, 0, 1], len(a))*np.repeat(L, 3)], 1)))
    return dict(wood=wood, twigs=join(*parts))


def sprays(s, curves, rng):
    """Leafy shoots along the limbs: a flat spray on each, widest near its middle.

    Fields of s['limbs']: spray: half width as a share of the limb length; flat: thickness as a share of the width;
    narrowest, widest: limits of the half width in metres; sag: how far the outer twigs hang; bare: leafless share
    near the stem; fill: weight of long limbs.
    """
    g = s['limbs']
    size = np.array([np.linalg.norm(np.diff(c, axis=0), axis=1).sum() for c in curves])
    owner = rng.choice(len(curves), s['shoots'], p=size**g.get('fill', 1.4)/(size**g.get('fill', 1.4)).sum())
    points = []
    for i, c in enumerate(curves):
        n = int((owner == i).sum())
        bare = g.get('bare', .2)
        u = bare+(1-bare)*rng.random(n)**.8
        along = np.linspace(0, 1, len(c))
        p = np.c_[[np.interp(u, along, c[:, j]) for j in range(3)]].T
        d = unit(np.c_[[np.interp(u, along, np.gradient(c[:, j])) for j in range(3)]].T)
        side = across(d)
        up = np.cross(side, d)
        w = np.clip(g.get('spray', .3)*size[i]*np.interp(u, [0, .4, .75, 1], [.6, 1, .8, .3]), g.get('narrowest', .1), g.get('widest', .8))
        w, a = w*rng.random(n)**.6, rng.uniform(0, 2*np.pi, n)
        points.append(p+side*(w*np.cos(a))[:, None]+up*(w*np.sin(a)*g.get('flat', .5))[:, None]-UP*(w*g.get('sag', 0.))[:, None])
    p = np.concatenate(points)
    return p[p[:, 2] > s['base']*s['height']*.8]


def network(s, targets, rng, frame=None):
    """Connect every shoot to the stems. Return nodes, the parent of each, and the node of each shoot."""
    pos, parent, path = [], [], []
    if frame:
        pos, parent, path = (list(q) for q in frame)
    if 'traced' in s:
        s = {k: v for k, v in s.items() if k not in ('boughs', 'mains')}
    for line in stems(s, rng) if frame is None else ():
        for i, p in enumerate(line):
            parent.append(-1 if i == 0 else len(pos)-1)
            path.append(0 if i == 0 else path[-1]+np.linalg.norm(p-line[i-1]))
            pos.append(p)
    stem = np.array(pos)
    for line in boughs(s, rng) if s.get('boughs') else ():
        for i, p in enumerate(line[1:]):
            j = len(pos)-1 if i else int(np.argmin(np.linalg.norm(stem-line[0], axis=1)))
            parent.append(j)
            path.append(path[j]+np.linalg.norm(p-pos[j]))
            pos.append(p)
    for azimuth, reach, low, top in s.get('mains', ()):              # main limbs open like a vase from the trunk
        k, t, a = int(np.abs(stem[:, 2]-low).argmin()), np.arange(1, 9)/8, np.radians(azimuth)
        out = reach*np.sin(t*np.pi/2)+rng.normal(size=8)*.012
        for i, q in enumerate(np.c_[out*np.cos(a), out*np.sin(a), (top-stem[k, 2])*t]+stem[k]):
            parent.append(k if i == 0 else len(pos)-1)
            path.append(path[parent[-1]]+np.linalg.norm(q-pos[parent[-1]]))
            pos.append(q)
    step, rise, balance = s['height']*.045, s.get('rise', .5), s.get('balance', .35)
    room = len(pos)+len(targets)*12
    P, L = np.empty((room, 3)), np.empty(room)
    n = len(pos)
    P[:n], L[:n] = pos, path
    fork = s['base']*s['height']*s.get('fork', .8)

    def cost(nodes, points):
        """Length to grow, length already behind it, and a penalty for growing downwards."""
        d = points[:, None]-P[nodes][None]
        flat = np.hypot(d[..., 0], d[..., 1])
        c = np.sqrt(flat**2+d[..., 2]**2)+balance*L[nodes]+1.4*np.maximum(0, rise*flat-d[..., 2])
        return c+50*(P[nodes][None, :, 2] < fork)
    all_nodes = np.arange(n)
    c = cost(all_nodes, targets)
    best, near = c.min(1), c.argmin(1)
    open_ = np.ones(len(targets), bool)
    ends = np.empty(len(targets), int)
    for _ in range(len(targets)):
        i = int(np.argmin(np.where(open_, best, np.inf)))
        open_[i] = False
        a, b, j = P[near[i]].copy(), targets[i], int(near[i])
        length = np.linalg.norm(b-a)
        k = min(12, max(1, int(np.ceil(length/step))))
        t = np.arange(1, k+1)[:, None]/k
        bow = rise*length*s.get('bow', .22)*np.sin(np.pi*t)*-UP                   # leave the parent flat, then turn up
        new = a+(b-a)*t+bow+rng.normal(size=(k, 3))*length*.02*np.sin(np.pi*t)
        idx = np.arange(n, n+k)
        P[idx] = new
        L[idx] = L[j]+np.arange(1, k+1)*length/k
        ends[i] = idx[-1]
        parent.extend([j, *idx[:-1]])
        n += k
        left = np.flatnonzero(open_)
        if len(left):
            c = cost(idx, targets[left])
            m = c.argmin(1)
            low = c[np.arange(len(left)), m]
            better = low < best[left]
            best[left[better]], near[left[better]] = low[better], idx[m[better]]
    return P[:n].copy(), np.array(parent), ends


def ease(P, parent, fixed, rounds):
    """Move each grown node towards the middle of its neighbours. The first nodes (measured ones) and the tips stay."""
    i = np.flatnonzero((parent >= 0) & (np.arange(len(P)) >= fixed))
    kids = np.bincount(parent[parent >= 0], minlength=len(P))
    inner = i[kids[i] > 0]
    for _ in range(rounds):
        after = np.zeros_like(P)
        np.add.at(after, parent[parent >= 0], P[parent >= 0])
        P = P.copy()
        P[inner] = .5*P[inner]+.25*P[parent[inner]]+.25*after[inner]/kids[inner, None]
    return P


def radii(parent, tip, base, power=2.05):
    """Pipe model: the section of a branch feeds all the shoots beyond it."""
    n = len(parent)
    kids = np.bincount(parent[parent >= 0], minlength=n)
    load = np.where(kids == 0, 1., 0.)
    for i in range(n-1, -1, -1):
        if parent[i] >= 0:
            load[parent[i]] += load[i]
    r = load**(1/power)
    return tip+(r-1)*(base-tip)/max(r.max()-1, 1e-6), load


def tubes(P, parent, r, load, least=0., sides=(9, 6, 4, 3), flare=1.25):
    """Tapered tubes along the branch chains. Return vertices, faces and metric UVs."""
    n = len(P)
    heir = np.full(n, -1)
    order = np.argsort(load, kind='stable')
    for i in order:                                                  # the heaviest child continues its parent
        if parent[i] >= 0:
            heir[parent[i]] = i
    V, F, UV, count = [], [], [], 0
    for i in range(n):
        if parent[i] >= 0 and heir[parent[i]] == i:
            continue
        chain = [i] if parent[i] < 0 else [parent[i], i]
        while heir[chain[-1]] >= 0:
            chain.append(heir[chain[-1]])
        chain = np.array(chain)
        rad = r[chain].copy()
        if parent[i] >= 0:
            rad[0] = min(rad[0], rad[1]*1.15)
        keep = max(2, int((rad >= least).sum()))
        if rad[1] < least:
            continue
        chain, rad = chain[:keep], rad[:keep]
        line = P[chain]
        if parent[i] < 0:
            rad[:2] *= flare
        gap = np.linalg.norm(np.diff(line, axis=0), axis=1)
        good = np.r_[True, gap > 1e-4]
        line, rad = line[good], rad[good]
        if len(line) < 2:
            continue
        m = sides[int(np.searchsorted([.012, .03, .07], rad.max(), side='right')*-1)+3]
        d = unit(np.gradient(line, axis=0))
        u = across(d[:1])[0]
        ring, along = [], np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        a = 2*np.pi*np.arange(m)/m
        for q, e, w in zip(line, d, rad):
            u = unit(u-e*(u@e))
            ring.append(q+w*(np.cos(a)[:, None]*u+np.sin(a)[:, None]*np.cross(e, u)))
        V.append(np.concatenate(ring))
        k = np.arange(m)
        rows = count+m*np.arange(len(line)-1)[:, None]
        quads = np.stack([rows+k, rows+(k+1) % m, rows+(k+1) % m+m, rows+k+m], -1).reshape(-1, 4)
        F.append(quads)
        c = 2*np.pi*rad.max()/m
        lo, hi = along[:-1, None]+0*k, along[1:, None]+0*k
        left, right = c*k+0*lo, c*(k+1)+0*lo
        UV.append(np.stack([left, lo, right, lo, right, hi, left, hi], -1).reshape(-1, 2))
        count += m*len(line)
    return np.concatenate(V), np.concatenate(F), np.concatenate(UV)


LEAF = {
    # Outline along the midrib (0 at the stalk, 1 at the tip) and half width, then the fold of the blade.
    'plain': (np.array([[0, 0], [.42, .5], [1, 0], [.42, -.5]]), [(0, 3, 2), (0, 2, 1)]),
    'broad': (np.array([[0, 0], [.22, .44], [.55, .42], [1, 0], [.55, -.42], [.22, -.44]]),
              [(0, 5, 4), (0, 4, 3), (0, 3, 2), (0, 2, 1)]),
    'delta': (np.array([[0, 0], [.26, .5], [1, 0], [.26, -.5]]), [(0, 3, 2), (0, 2, 1)]),      # cottonwood
    # One triangle with a broad lopsided base: the most cover for its cost, for leaflets seen from 10 m or more.
    'tri': (np.array([[0, -.36], [.28, .5], [1, -.06]]), [(0, 2, 1)]),
    # With points on the midrib, so that a long leaf can fold and hang in an arch.
    'arched': (np.array([[0, 0], [.18, .36], [.52, .42], [1, 0], [.52, -.42], [.18, -.36], [.45, 0]]),
               [(0, 6, 1), (1, 6, 2), (2, 6, 3), (3, 6, 4), (4, 6, 5), (5, 6, 0)]),
}


def leaves(stalk, direction, normal, length, width, shape='plain', fold=.18, curl=.0):
    """One small folded blade per row. Return vertices, triangles and UVs over each blade."""
    outline, tris = LEAF[shape]
    n, k = len(stalk), len(outline)
    d = unit(direction)
    side = unit(np.cross(d, normal))
    up = np.cross(side, d)
    along, half = outline[:, 0][None, :, None], outline[:, 1][None, :, None]
    L, W = np.broadcast_to(length, n)[:, None, None], np.broadcast_to(width, n)[:, None, None]
    v = (stalk[:, None]+d[:, None]*along*L+side[:, None]*half*W
         + up[:, None]*(np.abs(half)*W*fold-along**2*L*curl))
    f = (np.array(tris)[None]+k*np.arange(n)[:, None, None]).reshape(-1, 3)
    uv = np.c_[outline[:, 1]+.5, outline[:, 0]][np.array(tris).ravel()]
    return v.reshape(-1, 3), f, np.tile(uv, (n, 1))


def fronds(s, start, axis, rng):
    """Flat drooping sprays, a compound leaf or a leafy twig: s['frond'] = leaflets, length, half angle, droop.

    The leaflets alternate along the midrib and the last one ends it. Return stalk, direction and normal of each.
    """
    m, length, angle, droop = s['frond']
    n, d = len(start), unit(axis)
    face = unit(UP*s.get('level', 1.)+rng.normal(size=(n, 3))*.45+unit(start*[1, 1, 0]+1e-6)*.35)
    side = unit(np.cross(d, face))
    up = np.cross(side, d)
    span = (length*rng.uniform(.7, 1.2, n))[:, None, None]
    t = ((np.arange(m)+.8)/(m-.2))[None, :, None]
    hand = np.where(np.arange(m) % 2, 1., -1.)[None, :, None]*rng.choice([-1., 1.], n)[:, None, None]
    a = np.where(np.arange(m) == m-1, .15, angle)[None, :, None]
    stalk = start[:, None]+d[:, None]*span*t-UP*droop*span*t**2
    lead = d[:, None]*np.cos(a)+side[:, None]*hand*np.sin(a)-UP*droop*t*.9+rng.normal(size=(n, m, 3))*.16
    normal = up[:, None]+rng.normal(size=(n, m, 3))*s.get('ruffle', .3)
    return stalk.reshape(-1, 3), unit(lead.reshape(-1, 3)), normal.reshape(-1, 3)


def core(s, p, rng):
    """Large blades deep inside the foliage masses, s['core'] = count, length, width, pull. They close the crown cheaply.

    Pull is the range of their distance from the stem, as a fraction of that of the shoots around them.
    """
    n, length, width, pull = s['core']
    pick = p[rng.integers(0, len(p), n)]
    near = np.argsort(((pick[:, None]-p[None])**2).sum(-1), axis=1)[:, :14]
    inward = rng.uniform(*pull, (n, 1))
    q = p[near].mean(1)*np.c_[inward, inward, np.ones(n)]-UP*length*.3+rng.normal(size=(n, 3))*length*.2
    d = unit(rng.normal(size=(n, 3))*[1, 1, .7])
    size = rng.uniform(.75, 1.2, n)
    return leaves(q-d*length*.5, d, rng.normal(size=(n, 3))+unit(q*[1, 1, 0]+1e-6)*.8, length*size, width*size, 'plain', curl=.1)


def join(*parts):
    """One mesh out of several (vertices, faces, uv)."""
    first = np.cumsum([0]+[len(v) for v, _, _ in parts[:-1]])
    return (np.concatenate([v for v, _, _ in parts]), np.concatenate([f+k for (_, f, _), k in zip(parts, first)]),
            np.concatenate([u for _, _, u in parts]))


def twigs(start, direction, length, width, rng):
    """Needle shoots: two crossed spindles each, the outline of a brush of needles."""
    n = len(start)
    d = unit(direction)
    a = across(d, rng)
    b = np.cross(d, a)
    L, W = length[:, None], np.broadcast_to(width, n)[:, None]/2
    tip, mid = start+d*L, start+d*L*.38
    v = np.stack([start, mid+a*W, tip, mid-a*W, mid+b*W, mid-b*W], 1).reshape(-1, 3)
    f = np.array([(0, 1, 2), (0, 2, 3), (0, 4, 2), (0, 2, 5)])
    f = (f[None]+6*np.arange(n)[:, None, None]).reshape(-1, 3)
    uv = np.tile(np.array([(.5, 0), (1, .38), (.5, 1), (.5, 0), (.5, 1), (0, .38)]*2), (n, 1))
    return v, f, uv


def sprigs(start, direction, length, width, rng):
    """Needle shoots of one flat spindle each, for crowns of many fine shoots."""
    n = len(start)
    d = unit(direction)
    a = across(d, rng)
    L, W = length[:, None], np.broadcast_to(width, n)[:, None]/2
    mid = start+d*L*rng.uniform(.3, .55, (n, 1))
    v = np.stack([start, mid+a*W, start+d*L, mid-a*W], 1).reshape(-1, 3)
    f = (np.array([(0, 1, 2), (0, 2, 3)])[None]+4*np.arange(n)[:, None, None]).reshape(-1, 3)
    return v, f, np.tile(np.array([(.5, 0), (1, .4), (.5, 1), (.5, 0), (.5, 1), (0, .4)]), (n, 1))


def plumes(s, start, direction, rng):
    """Seed panicles: a thin upright axis with short side sprays."""
    k, n = s.get('plume_sprays', 9), len(start)
    d = unit(direction+UP+rng.normal(size=(n, 3))*.35)
    size = s.get('plume', .2)*rng.uniform(.6, 1.2, n)
    t = np.r_[0, np.linspace(.25, .95, k-1)]
    at = start[:, None]+d[:, None]*(t*size[:, None])[..., None]
    side = unit(unit(rng.normal(size=(n, k, 3)))+d[:, None]*.7)
    side[:, 0] = d
    length = size[:, None]*np.where(t == 0, 1, .55*(1.15-t))
    return twigs(at.reshape(-1, 3), side.reshape(-1, 3), length.ravel(), s.get('plume_width', .012), rng)


def broadleaf(s, rng):
    """Return {part: (vertices, faces, uv)} for a deciduous tree or a pine with needle tufts."""
    if 'traced' in s:                                                # measured limbs come before grown ones
        frame, p = traced(s, rng)
    elif 'limbs' in s:
        frame, curves = limbs(s, rng)
        p = sprays(s, curves, rng)
    else:
        frame, p = None, (measured if 'views' in s else shoots)(s, rng)
    P, parent, ends = network(s, p, rng, frame)
    if s.get('ease'):                                                # round the kinks of the grown branches
        P = ease(P, parent, len(frame[0]) if frame else 0, s['ease'])
    r, load = radii(parent, s.get('tip', .004), s['trunk'], s.get('pipe', 2.05))
    parts = dict(wood=tubes(P, parent, r, load, s.get('least', 0.), s.get('sides', (9, 6, 4, 3))))
    if s.get('dead'):                                                # bare limbs: no leaves around a few points of the crown
        n, size = s['dead']
        spot = p[rng.integers(0, len(p), n)]
        ends = ends[(np.linalg.norm(p[:, None]-spot[None], axis=2) > size*s['width']).all(1)]
    k = s['leaves']
    grow = unit(unit(P[ends]-P[parent[ends]])+.5*unit(P[ends]*[1, 1, 0]+1e-6)+s.get('lift', .35)*UP+rng.normal(size=(len(ends), 3))*.35)
    span = s['shoot']*rng.uniform(.6, 1.25, len(ends))
    if s.get('sprigs'):                                              # a thin twig carries the outer leaves of each shoot
        Q, up = np.r_[P, P[ends]+grow*(span*.85)[:, None]], np.r_[parent, ends]
        r, load = radii(up, s.get('tip', .004), s['trunk'], s.get('pipe', 2.05))
        r[len(P):] *= .5
        parts['wood'] = tubes(Q, up, r, load, s.get('least', 0.))
    if s.get('winter'):
        parts.update(winter(s, P[ends], P[ends]+grow*span[:, None], np.random.default_rng(1)))
    elif s.get('bare', not s.get('needles')):
        parts['twigs'] = bare(P, parent, radii(parent, s.get('tip', .004), s['trunk'], s.get('pipe', 2.05))[0], ends, grow, span, s, np.random.default_rng(1))
    t = -s.get('back', .7)+(1+s.get('back', .7))*(np.arange(k)+rng.random((len(ends), k)))/k
    start = P[ends][:, None]+grow[:, None]*(t*span[:, None])[..., None]
    start[..., 2] -= s.get('hang', 0.)*(np.maximum(t, 0)*span[:, None])**2/s['shoot']
    if s.get('needles'):
        d = unit(rng.normal(size=(len(ends), k, 3))*.75+grow[:, None]*.9+UP*.35).reshape(-1, 3)
        q = start.reshape(-1, 3)
        parts['leaves'] = twigs(q, d, s['leaf'][0]*rng.uniform(.7, 1.2, len(q)), s['leaf'][1], rng)
        return parts
    spin = 2.4*np.arange(k)+rng.uniform(0, 6.28, (len(ends), 1))+rng.normal(size=(len(ends), k))*.4
    a = across(grow)
    b = np.cross(grow, a)
    d = (a[:, None]*np.cos(spin)[..., None]+b[:, None]*np.sin(spin)[..., None]+grow[:, None]*.45
         - UP*s.get('droop', .3)+rng.normal(size=(*spin.shape, 3))*.25)
    if s.get('frond'):
        d = (d+unit(start*[1, 1, 0]+1e-6)*s.get('outward', 0.))*[1, 1, s.get('fan', 1.)]
        q, m = start.reshape(-1, 3), s['frond'][0]
        # New growth comes in patches a few foliage masses wide.
        wave = np.sin(q*1.4/(s['clump']*s['width'])+rng.uniform(0, 6.28, 3)).sum(1)
        fresh = np.repeat(rng.random(len(q)) < s.get('fresh', 0.)*np.clip(1+wave*s.get('patch', .6), 0, 3), m)
        q, d, face = fronds(s, q, d.reshape(-1, 3), rng)
        size, wide = rng.uniform(.75, 1.2, len(q)), rng.uniform(.8, 1.25, len(q))
        blunt = rng.random(len(q)) < s.get('blunt', .5)              # turned leaflets keep the outline from looking spiky
        q[blunt] += d[blunt]*(s['leaf'][0]*size[blunt])[:, None]
        d[blunt] *= -1
        for name, use in (('leaves', ~fresh), ('new_leaves', fresh)):
            if use.any():
                parts[name] = leaves(q[use], d[use], face[use], s['leaf'][0]*size[use], s['leaf'][1]*(size*wide)[use],
                                     s.get('blade', 'tri'), curl=s.get('curl', .12))
        if s.get('core'):
            parts['leaves'] = join(parts['leaves'], core(s, p, rng))
        return parts
    d = unit(d.reshape(-1, 3))
    face = unit(UP*s.get('level', 1.)+rng.normal(size=d.shape)*.55+unit(start.reshape(-1, 3)*[1, 1, 0]+1e-6)*.35
                + s.get('outward', 0.)*unit(d*[1, 1, 0]+1e-6))      # a hanging blade shows its upper side to the outside
    size = rng.uniform(.65, 1.15, len(d))
    q = start.reshape(-1, 3)
    fresh = rng.random(len(q)) < s.get('fresh', 0.)*np.repeat(np.clip((P[ends, 2]/s['height']-.3)*1.8, .1, 1.6), k)
    for name, use in (('leaves', ~fresh), ('new_leaves', fresh)):
        if use.any():
            parts[name] = leaves(q[use], d[use], face[use], s['leaf'][0]*size[use], s['leaf'][1]*size[use],
                                 s.get('blade', 'plain'), fold=s.get('fold', .18), curl=s.get('curl', .12))
    if s.get('plumes'):                                              # on the highest and outermost shoots
        q = P[ends]+grow*(span*.6)[:, None]
        rank = q[:, 2]/s['height']+s.get('plume_side', .35)*np.hypot(q[:, 0], q[:, 1])/s['width']+rng.random(len(q))*s.get('plume_mix', .35)
        top = np.argsort(-rank)[:s['plumes']]
        parts['new_needles'] = plumes(s, q[top], grow[top], rng)
    return parts


def spruce(s, rng):
    """Whorled conifer: tiers of fronds on a straight leader, each a flat fan of needle twigs."""
    H, R, lo = s['height'], s['width']/2, s['base']*s['height']
    t0, f0 = np.transpose(s['profile'])
    z, tiers = lo, []
    while z < H*.985:
        tiers.append(z)
        z += s['tier']*(1-.45*(z/H))*rng.uniform(.85, 1.15)
    line = np.c_[np.zeros((12, 2)), np.r_[-.15, np.linspace(0, H*.985, 11)]]
    wood_p, wood_parent = [*line], [-1, *range(11)]
    wood_r = [*(np.interp(line[:, 2], [0, H], [s['trunk'], .006]))]
    starts, dirs, lens, tips = [], [], [], []
    lobe = rng.uniform(0, 6.28, 3)
    for z in tiers:
        q = (z-lo)/(H-lo)
        reach = R*np.interp(q, t0, f0)
        count = max(4, int(round(s['fronds']*(1-.35*q))))
        turn = rng.uniform(0, 6.28)
        for k in range(count):
            phi = turn+2*np.pi*(k+rng.uniform(-.28, .28))/count
            wave = 1+s.get('lobes', .12)*np.sin(2*phi+lobe[0]+3*q)+.1*np.sin(3*phi+lobe[1]-9*q)
            length = max(.07, reach*wave*rng.uniform(.78, 1.12))
            if rng.random() < s.get('missing', .04):
                continue
            pitch = np.interp(q, [0, .35, .75, 1], s['pitch'])+rng.normal()*.07
            out = np.array([np.cos(phi), np.sin(phi), 0.])
            m = max(3, int(length/.22)+2)
            u = np.linspace(0, 1, m)
            sag = s.get('sag', .16)*length
            curve = out*(u*length*np.cos(pitch))[:, None]+UP*(z+rng.uniform(-.04, .04)+u*length*np.sin(pitch)
                                                            - sag*np.sin(np.pi*u*.9)+sag*.55*u**3)[:, None]
            first = len(wood_p)
            wood_p.extend(curve)
            wood_parent.extend([-1, *range(first, first+m-1)])
            thick = .006+.011*length
            wood_r.extend(np.linspace(thick, .003, m))
            # Side twigs on both sides, longest near the middle of the frond and shorter at its tip.
            n = max(4, int(length/s['pitch_twig']))
            v = np.linspace(.1 if length < .5 else .16, .985, n)
            c = np.c_[[np.interp(v, u, curve[:, i]) for i in range(3)]].T
            along = unit(np.c_[[np.interp(v, u, np.gradient(curve[:, i])) for i in range(3)]].T)
            side = unit(np.cross(UP, along))
            fan = np.interp(v, [0, .3, .75, 1], [.55, 1, .75, .4])*np.clip(length*s['fan'], .07, s['twig'])
            for sgn in (-1, 1):
                lean = rng.uniform(.55, .85, n)[:, None]
                d = unit(along*lean+sgn*side+UP*rng.normal(s.get('perk', .12), .16, n)[:, None])
                size = fan*rng.uniform(.75, 1.2, n)
                starts.append(c); dirs.append(d); lens.append(size); tips.append(v > .7)
                far = size > .16                                   # longer twigs branch once more
                if far.any():
                    for at, bend in ((.45, .8), (.7, -.8)):
                        w = int(far.sum())
                        e = unit(d[far]+np.cross(UP, d[far])*bend*rng.uniform(.7, 1.1, (w, 1))+UP*rng.normal(.05, .12, (w, 1)))
                        starts.append(c[far]+d[far]*size[far, None]*at); dirs.append(e); lens.append(size[far]*.55); tips.append(v[far] > .6)
            starts.append(c); dirs.append(unit(along+UP*rng.normal(.1, .15, n)[:, None])); lens.append(np.full(n, length/n*1.7+.03)); tips.append(v > .7)
    top = np.arange(H*.9, H*.985, .035)                              # needles on the leader itself
    for z in top:
        d = unit(np.c_[rng.normal(size=(4, 2)), np.full(4, 1.1)])
        starts.append(np.tile([0, 0, z], (4, 1))); dirs.append(d); lens.append(np.full(4, .09)); tips.append(np.ones(4, bool))
    starts, dirs, lens, tips = map(np.concatenate, (starts, dirs, lens, tips))
    P, parent, r = np.array(wood_p), np.array(wood_parent), np.array(wood_r)
    load = r.copy()
    parts = dict(wood=tubes(P, parent, r, load, s.get('least', 0.), sides=(9, 5, 3, 3)))
    fresh = tips & (rng.random(len(tips)) < s.get('fresh', .6))
    for name, use in (('needles', ~fresh), ('new_needles', fresh)):
        if use.any():
            parts[name] = twigs(starts[use], dirs[use], np.maximum(lens[use], .04), s['needle'], rng)
    return parts


def conifer(s, rng):
    """Whorled conifer in three orders: limbs on the stem, side branchlets along each limb, needle shoots along each branchlet."""
    H, R, lo = s['height'], s['width']/2, s['base']*s['height']
    top = H*s.get('top', 1.)
    t0, f0 = np.transpose(s['profile'])
    lobe, p = rng.uniform(0, 6.28, 3), rng.uniform(0, 6.28, 2)
    lean, sway, tip = s.get('lean', 0.)*H, s.get('sway', .006)*H, s.get('leader', .25)

    def stem(z):
        t = np.clip(z/H, 0, 1)
        return np.stack([lean*t**1.6+sway*np.sin(5*t+p[0])*t, sway*np.sin(6*t+p[1])*t, z], -1)
    z = np.r_[-.15, np.linspace(0, top, 14)]
    wood_p, wood_parent, wood_r = [*stem(z)], [-1, *range(14)], [*np.interp(z, [0, top], [s['trunk'], s.get('tip', .005)])]

    limbs, z = [], lo                                                # height, azimuth, horizontal reach, pitch at the stem, bend up to the tip
    def limb(z, phi, share):
        q = (z-lo)/(H-lo)
        if rng.random() < s.get('missing', .05) or any(a < q < b for a, b in s.get('gaps', ())):
            return
        wave = 1+s.get('lobes', .12)*(.6*np.sin(phi+lobe[0]+2*q)+.7*np.sin(2*phi+lobe[1]-5*q))
        reach = max(.08, R*np.interp(q, t0, f0)*wave*share*rng.uniform(1-s.get('rough', .25), 1)*s.get('stretch', 1.15))
        limbs.append((z, phi, reach, np.interp(q, [0, .35, .75, 1], s['pitch'])+rng.normal()*.08, np.interp(q, [0, .5, 1], s['bend'])+rng.normal()*.08))
    while z < top-tip:
        q = (z-lo)/(H-lo)
        n, gap, ring = max(4 if q < .85 else 3, round(s['whorl']*(1-.35*q))), s['tier']*(1-.45*q), rng.uniform(1-s.get('uneven', .15), 1.05)
        turn = rng.uniform(0, 6.28)
        for k in range(n):
            limb(z+rng.uniform(-.1, .1)*gap, turn+2*np.pi*(k+rng.uniform(-.25, .25))/n, ring)
        for _ in range(rng.poisson(s.get('between', 2)*(1-.8*q))):   # weaker limbs between the whorls
            limb(z+rng.uniform(.2, .8)*gap, rng.uniform(0, 6.28), rng.uniform(.4, .8))
        z += gap*rng.uniform(.85, 1.15)
    limbs = [(*v, 1.) for v in limbs]+[(a*H, np.radians(b), c, d, e, f) for a, b, c, d, e, f in s.get('arms', ())]

    side, fan, span, bare = s['side'], s['fan'], s['span'], s.get('bare', .16)
    at, way, long, level, out = [], [], [], [], []                   # one entry per branchlet
    for z, phi, reach, pitch, bend, wide in limbs:
        m = max(3, int(reach/.2)+2)
        u = np.linspace(0, 1, m)
        a = pitch+bend*u**1.4
        b = phi+rng.normal()*.18*u
        step = np.c_[np.cos(a)*np.cos(b), np.cos(a)*np.sin(b), np.sin(a)]
        step = np.r_[np.zeros((1, 3)), (step[1:]+step[:-1])/2]
        curve = np.cumsum(step, 0)
        L = reach/max(.45, np.hypot(*curve[-1, :2])/(m-1))           # length along the limb
        curve = curve*L/(m-1)+stem(np.array(z))
        curve[1:, 2] = np.maximum(curve[1:, 2], .05+.03*u[1:])
        first = len(wood_p)
        wood_p.extend(curve)
        wood_parent.extend([-1, *range(first, first+m-1)])
        wood_r.extend(np.linspace(.005+s.get('stout', .009)*L, .0025, m))
        q = (z-lo)/(H-lo)
        n = max(2, int(L*(1-bare)/side))
        v = np.r_[[np.linspace(bare, .97, n)+rng.uniform(-.4, .4, n)*(1-bare)/n for _ in (0, 1)]].ravel().clip(0, .99)
        g = np.interp(v, [bare, .45, .8, 1], [.6, 1, .75, .35])*np.minimum(L*fan, span)*wide*rng.uniform(.6, 1.15, 2*n)
        g = np.minimum(g, (1-v)*L*1.2+.05)
        c = np.stack([np.interp(v, u, curve[:, i]) for i in range(3)], 1)
        along = unit(np.stack([np.interp(v, u, np.gradient(curve[:, i])) for i in range(3)], 1))
        flat = unit(np.cross(UP, along)+1e-6)
        rise = np.cross(along, flat)
        steep = np.clip((np.abs(along[:, 2])-.55)*3, 0, 1)           # an upright limb carries branchlets all around
        roll = np.repeat([0, np.pi], n)+rng.normal(size=2*n)*(s.get('roll', .3)+3*steep)
        d = unit(along*rng.uniform(.6, .95, (2*n, 1))+flat*np.cos(roll)[:, None]+rise*np.sin(roll)[:, None]*np.where(np.cos(roll) < 0, -1, 1)[:, None]
                 + UP*rng.normal(s.get('perk', .05), .08, (2*n, 1)))
        at += [c, curve[-2:-1]]; way += [d, unit(curve[-1:]-curve[-2:-1])]; long += [g, [np.linalg.norm(curve[-1]-curve[-2])+s['shoot']*.3]]
        level.append(np.full(2*n+1, q)); out.append(np.r_[v, 1.])
    at, way, long, level, out = map(np.concatenate, (at, way, long, level, out))
    hang = s.get('hang', 0.)*rng.uniform(.5, 1.3, len(at))*np.interp(level, [0, .8, 1], [1, .7, 0])
    alive = np.interp(level, [0, s['dead']], [s.get('alive', .1), 1]) if 'dead' in s else np.ones(len(at))
    count = np.where(long < .07, 1, np.maximum(3, (long/s['pitch_shoot']).astype(int)))
    who = np.repeat(np.arange(len(at)), count)
    j = np.arange(len(who))-np.repeat(np.cumsum(count)-count, count)
    turn = j % 3                                                     # two shoots to the sides for each one along the branchlet
    last = j == count[who]-1
    t = np.where(last, .97, (j+rng.uniform(.1, .9, len(who)))/count[who])
    x = long[who]*t
    start = at[who]+way[who]*x[:, None]-UP*(hang[who]*x*t)[:, None]
    along = unit(way[who]-UP*(2*hang[who]*t)[:, None])
    flat = unit(np.cross(UP, along)+1e-6)*np.where(turn == 1, 1, -1)[:, None]
    wild = rng.normal(size=(len(who), 3))*s.get('wild', .16)
    d = unit(along*rng.uniform(.75, 1.15, (len(who), 1))+flat*(~last & (turn > 0))[:, None]+wild+UP*rng.normal(s.get('lift', .15), .16, (len(who), 1)))
    size = s['shoot']*rng.uniform(.65, 1.2, len(who))*np.interp(t, [0, 1], [1.15, .75])*np.interp(level[who], [.8, 1], [1, .7])
    keep = (rng.random(len(who)) < alive[who]) & (start[:, 2] > .02)
    d[:, 2] = np.where(start[:, 2]+d[:, 2]*size < .02, np.abs(d[:, 2]), d[:, 2])
    fresh = rng.random(len(who)) < s.get('fresh', .3)*np.clip(.35+.5*last+.5*out[who]+.8*(d[:, 2]-.1), 0, 1.3)

    twig = np.flatnonzero((long > s.get('twig_wood', .3)) | (level < s.get('dead', 0)) & (long > .12))
    for i in twig:                                                   # the longer branchlets show their wood
        k = np.array([0, .5, 1.])*long[i]
        first = len(wood_p)
        wood_p.extend(at[i]+way[i]*k[:, None]-UP*(hang[i]*k**2/long[i])[:, None])
        wood_parent.extend([-1, first, first+1]); wood_r.extend([.0035, .003, .002])

    z = np.arange(top-tip*1.5, top*.998, s.get('pitch_leader', .02)) # needles on the leader itself
    spike = unit(np.c_[rng.normal(size=(len(z), 2)), np.full(len(z), 1.2)])
    start, d, size, fresh = np.r_[start[keep], stem(z)], np.r_[d[keep], spike], np.r_[size[keep], np.full(len(z), .07)], np.r_[fresh[keep], rng.random(len(z)) < .5]
    P, parent, r = np.array(wood_p), np.array(wood_parent), np.array(wood_r)
    parts = dict(wood=tubes(P, parent, r, r.copy(), s.get('least', 0.), sides=(9, 5, 3, 3)))
    for name, use in (('needles', ~fresh), ('new_needles', fresh)):
        if use.any():
            parts[name] = sprigs(start[use], d[use], np.maximum(size[use], .03), s['needle'], rng)
    return parts


def grow(species, seed):
    rng = np.random.default_rng(seed)
    if species.get('rooted') and 'traced' in species:                # grow around the foot of the traced trunk, not around the origin
        off = np.r_[species['traced'][0]['line'][0][:2], 0]
        limbs = [dict(limb, line=np.asarray(limb['line'], float)-off) for limb in species['traced']]
        return {name: (v+off, *rest) for name, (v, *rest) in grow(dict(species, traced=limbs, rooted=False), seed).items()}
    return dict(spruce=spruce, conifer=conifer, broadleaf=broadleaf)[species['habit']](species, rng)
