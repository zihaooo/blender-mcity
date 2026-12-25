"""Vines on the perimeter fence: stems along the top rail, strands that hang down or climb the wire, and a curtain of leaves.

A place stands in layout/placements/vegetation.json under 'vines', tied to a run of fences.json. Its cover was measured in July
photos unrolled onto the fence: one digit per 10 cm cell, the tenths that leaves hide seen from the road, so the outline, the gaps
and the long strands are those of the photos. Stems follow the covered cells from the rail (or, for a vine that climbs, from the
ground) to the ends of the strands. Dimensions in metres.
"""
import heapq
import json

import numpy as np

from components.vegetation.tree.growth import UP, LEAF, join, leaves, radii, sprigs, tubes, unit
from mcity import ROOT

CELL = .1
RAIL = 2.36           # top rail above the lower edge of the screen, as in the fence model
STEP = .12            # between two points of the stem on the rail

# A grape leaf: heart-shaped at the stalk, widest near it, one point.
LEAF['vine'] = (np.array([[0, 0], [-.12, .24], [.26, .5], [.62, .34], [1, 0], [.62, -.34], [.26, -.5], [-.12, -.24]]),
                [(0, 7, 6), (0, 6, 5), (0, 5, 4), (0, 4, 3), (0, 3, 2), (0, 2, 1)])
SHARE = .52*.76       # area of that leaf against length times width, times the part of it that a camera on the road sees


class Rail:
    """The top rail of a fence run: station along it, height above it, distance towards the road."""
    def __init__(self, run):
        run = json.loads((ROOT/'layout/placements/fences.json').read_text())[run]
        knots = np.array(run['posts'])
        self.xy, self.top, self.side = knots[:, :2], knots[:, 2], run['side']
        self.s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(self.xy, axis=0), axis=1))]

    def axes(self, q):
        k = np.clip(np.searchsorted(self.s, q, side='right')-1, 0, len(self.s)-2)
        t = (self.xy[k+1]-self.xy[k])/(self.s[k+1]-self.s[k])[..., None]
        return k, np.c_[t, 0*t[:, :1]], self.side*np.c_[-t[:, 1], t[:, 0], 0*t[:, 0]]

    def __call__(self, q, h, out):
        q, h, out = np.broadcast_arrays(*(np.atleast_1d(np.asarray(v, float)) for v in (q, h, out)))
        k, t, n = self.axes(q)
        p = np.c_[self.xy[k], np.interp(q, self.s, self.top)+h]
        return p+t*(q-self.s[k])[:, None]+n*out[:, None]


def paths(cover, start):
    """Shortest ways over the covered cells from the start cells: distance and the cell before each."""
    far, before = np.full(cover.shape, np.inf), {}
    heap = [(0., c) for c in start]
    for _, c in heap:
        far[c] = 0
    heapq.heapify(heap)
    while heap:
        d, (i, j) = heapq.heappop(heap)
        if d > far[i, j]:
            continue
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                n = i+a, j+b
                if (a or b) and 0 <= n[0] < cover.shape[0] and 0 <= n[1] < cover.shape[1] and cover[n] > 0:
                    e = d+np.hypot(a, 1.5*b)/(.3+cover[n])          # strands hang rather than run sideways
                    if e < far[n]:
                        far[n], before[n] = e, (i, j)
                        heapq.heappush(heap, (e, n))
    return far, before


def stand(h, out, crown):
    """Distance towards the road of the middle of the leaves at height h: over the rail above it, in front of the wire below it."""
    return np.where(h > 0, .35*out*(1-h/max(crown, .1)), out*np.clip(.45-h/.35, 0, 1))


def drape(s, place, foot):
    """Return the origin (MAP) and {part: (vertices, faces, uv)} of one place. foot(x, y) is the height of the ground."""
    rng = np.random.default_rng(place['seed'])
    rail = Rail(place['fence'])
    cover = np.array([[0 if c == '.' else int(c) for c in row] for row in place['cover']])/9.5
    rows, cols = cover.shape
    q0, crown, out = place['start'], place['above']*CELL, place['out']
    high = lambda i: crown-CELL*(i+.5)
    station = lambda j: q0+CELL*(j+.5)
    middle = q0+CELL*cols/2
    origin = rail(middle, 0, 0)[0]
    origin[2] = foot(*origin[:2])

    # stem on the rail, wound loosely around it
    P, parent = [], []

    def grow(points, up):
        for p in points:
            P.append(p)
            parent.append(up)
            up = len(P)-1
        return up
    low = -RAIL if place.get('climbs') else None
    near = min(place['above'], rows-1)                                   # the first row below the rail
    used = {}
    if low is None:
        root = float(middle+rng.uniform(-.25, .25)*CELL*cols)
        # up from the ground behind the screen, then both ways along the rail
        top = grow([rail(root+.1*np.sin(5*t), -(RAIL+.05)*(1-t), -.13-.05*np.sin(3*t))[0] for t in np.linspace(0, .97, 9)], -1)
        for way in (-1, 1):
            q, up = root, top
            end = q0 if way < 0 else q0+CELL*cols
            wave = rng.uniform(0, 6)
            while way*(end-q) > STEP:
                q += way*STEP
                j = int(np.clip((q-q0)/CELL, 0, cols-1))
                up = grow([rail(q, .045+.035*np.sin(4*q+wave)+.25*CELL*rng.normal(), .05*np.cos(4*q+wave))[0]], up)
                for i in (near-1, near):
                    if 0 <= i < rows and cover[i, j] > 0:
                        used.setdefault((i, j), up)
        start = [c for c in used]
    else:
        # from the ground in front of the wire
        lowest = max(np.flatnonzero(cover.any(1)))
        first = [int(j) for j in np.flatnonzero(cover[lowest])]
        j = first[len(first)//2]
        used[lowest, j] = grow([rail(station(j), h, .03)[0] for h in np.linspace(-RAIL-.05, high(lowest), 3)], -1)
        start = [(lowest, j)]
    far, before = paths(cover, start)
    lost = [c for c in zip(*np.nonzero(cover > 0)) if not np.isfinite(far[c])]      # patches without a covered way: straight to the stem
    for c in sorted(lost, key=lambda c: abs(c[0]-near)):
        if not np.isfinite(far[c]):
            i, j = min(((a, b) for a, b in zip(*np.nonzero(np.isfinite(far)))), key=lambda n: np.hypot(n[0]-c[0], 2*(n[1]-c[1])))
            far[c], before[c] = far[i, j]+1, (i, j)
            for _ in range(rows+cols):                                   # its neighbours follow
                grown = False
                for d in lost:
                    if not np.isfinite(far[d]):
                        for n in lost:
                            if np.isfinite(far[n]) and max(abs(n[0]-d[0]), abs(n[1]-d[1])) == 1:
                                far[d], before[d], grown = far[n]+1, n, True
                                break
                if not grown:
                    break
    ends = []
    for c in sorted(before, key=lambda c: -far[c]):                      # the longest strands first, others where no strand is near
        if all(np.hypot(c[0]-e[0], c[1]-e[1]) > s['apart'] for e in ends):
            way = [c]
            while way[-1] not in used:
                way.append(before[way[-1]])
            up = used[way[-1]]
            for n in way[-2::-1]:
                h, q = high(n[0])+rng.normal()*.025, station(n[1])+rng.normal()*.025
                up = used[n] = grow([rail(q, h, stand(h, out, crown)+rng.normal()*.03)[0]], up)
            ends += way
    P, parent = np.array(P)-origin, np.array(parent)
    r, load = radii(parent, s['tip'], s['trunk'])
    parts = dict(wood=tubes(P, parent, r, load, 0., s['sides']))

    # leaves: as many per cell as it takes to hide the measured share
    length, width = place['leaf'], place['leaf']*s['leaf'][1]/s['leaf'][0]
    count = rng.poisson(-np.log(1-np.minimum(cover, s['densest']))*CELL**2/(length*width*SHARE*1.03))
    i, j = (np.repeat(v.ravel(), count.ravel()) for v in np.indices(cover.shape))
    n = len(i)
    h, q = crown-CELL*(i+rng.random(n)), q0+CELL*(j+rng.random(n))
    deep = np.where(h > 0, s['thick'][0], s['thick'][1]*np.clip(.5-h/.4, 0, 1))*rng.uniform(-1, 1, n)
    o = stand(h, out, crown)+deep
    o = np.where(h < -.03, np.maximum(o, .035), o)                       # the wire and the screen stay behind the leaves
    _, t, face = rail.axes(q)
    above = np.clip(h/.25+.5, 0, 1)[:, None]                             # hanging below the rail, spread to the sky above it
    d = (1-above)*(-UP*.85+face*.4)+above*(face*.5-UP*.15+np.sign(deep)[:, None]*face*.2)+rng.normal(size=(n, 3))*s['loose']
    up = (1-above)*(face*.8+UP*.5)+above*(face*.45+UP*.8)+rng.normal(size=(n, 3))*.6
    size = rng.uniform(.6, 1.3, n)*np.where(rng.random(n) < .2, .7, 1)
    p = rail(q, h, o)-origin
    d = unit(d)
    stalk = p-d*(length*size*.45)[:, None]
    # the outermost leaves of the strands and of the crown are the young ones
    tip = np.array([far[a, b] if np.isfinite(far[a, b]) else 0 for a, b in zip(i, j)])
    young = rng.random(n) < s['fresh']*(.6+.8*(tip > np.median(tip)))
    for part, m in (('leaves', ~young), ('new_leaves', young)):
        if m.any():
            parts[part] = leaves(stalk[m], d[m], up[m], (length*size)[m], (width*size)[m], 'vine', fold=.32, curl=.24)

    # stalks and side shoots from the nearest stem: they stay on the bare vine
    some = np.flatnonzero(rng.random(n) < s['shoots'])
    base = np.array([np.argmin(((P-stalk[k])**2).sum(1)) for k in some])
    reach = np.linalg.norm(stalk[some]-P[base], axis=1)
    keep = (reach > .02) & (reach < .3)
    parts['twigs'] = sprigs(P[base[keep]], stalk[some][keep]-P[base[keep]], reach[keep], s['twig_width'], rng)
    return origin, parts
