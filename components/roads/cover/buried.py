"""Roads / cover. What lies on a casting: ground that has crept over it, dirt in its pattern, loose stones. Metres, frame of the piece.

The rows come from `buried` in layout/placements/covers.json. A skin is a field of heights over the iron. Where it is thin the raised parts
of the pattern look out first, so the border follows the pattern as in the photos. Beyond the rim it dips into the ground."""
from components.roads.cover.relief import Cast
from mcity.blender.parts import np, pi

CELL, STEP = .0075, .05                         # size of the squares; the skin runs into the ground on this way
SKIN = dict(asphalt=dict(high=.004, soft=.07, ragged=.030, rough=.0022, fine=.018),
            gravel=dict(high=.011, soft=.10, ragged=.060, rough=.0060, fine=.022),
            bare_earth=dict(high=.004, soft=.08, ragged=.040, rough=.0022, fine=.030),
            grass=dict(high=.010, soft=.05, ragged=.040, rough=.0020, fine=.030),
            collar=dict(high=.010, soft=.03, ragged=.030, rough=.0045, fine=.018),
            cast_iron=dict(high=-.005, soft=.02, ragged=0., rough=.0015, fine=.030))
LOW = -.008                                     # below the recesses of every pattern: nothing of the skin is seen there


def noise(rng, x, y, size):
    """Smooth random values with the mean 0, about -1 to 1. size: of a spot."""
    low = min(x.min(), y.min())-size
    n = int((max(x.max(), y.max())-low)/size)+4
    v = rng.uniform(-1, 1, (n, n))
    i, j = (x-low)/size, (y-low)/size
    a, b = i.astype(int), j.astype(int)
    i, j = ((t-k)**2*(3-2*(t-k)) for t, k in ((i, a), (j, b)))
    return (1-i)*((1-j)*v[a, b]+j*v[a, b+1])+i*((1-j)*v[a+1, b]+j*v[a+1, b+1])


def within(x, y, ring):
    """Signed distance to a closed outline, positive inside."""
    ring = np.asarray(ring, float)
    far, inner = np.full(x.shape, np.inf), np.zeros(x.shape, bool)
    for (ax, ay), (bx, by) in zip(ring, np.roll(ring, -1, 0)):
        t = np.clip(((x-ax)*(bx-ax)+(y-ay)*(by-ay))/((bx-ax)**2+(by-ay)**2), 0, 1)
        far = np.minimum(far, np.hypot(x-ax-t*(bx-ax), y-ay-t*(by-ay)))
        if ay != by:
            inner ^= ((ay > y) != (by > y)) & (x < (bx-ax)*(y-ay)/(by-ay)+ax)
    return np.where(inner, far, -far)


def turned(ring, turn):
    """From metres east and north of the middle into the frame of the piece."""
    c, s = np.cos(turn), np.sin(turn)
    return np.asarray(ring, float) @ [[c, -s], [s, c]]


def beyond(x, y, size):
    """How far a point lies outside the iron and its concrete."""
    return np.hypot(x, y)-size if np.ndim(size) == 0 else np.maximum(abs(x)-size[0]/2, abs(y)-size[1]/2)


def skin(o, r, b, size, rise, rng, skins):
    look = SKIN[b['with']] | b
    ground = skins[r['on']] if b['with'] == 'asphalt' else b['with']      # the asphalt of the street round it
    reach = (size if np.ndim(size) == 0 else max(size)/2)+STEP
    e = np.arange(-reach, reach+CELL, CELL)
    x, y = (v.ravel() for v in np.meshgrid(e, e, indexing='ij'))
    out = beyond(x, y, size)
    d = np.full(x.shape, 1.) if 'over' not in b else within(x, y, turned(b['over'], r['turn']*pi/180))
    if 'free' in b:                              # an ellipse that stays open: middle, two sizes and direction of the first
        cx, cy, long, wide, turn = b['free']
        p = turned(np.c_[x, y], -r['turn']*pi/180)-(cx, cy)
        p = turned(p, turn*pi/180)/(long/2, wide/2)
        d = np.minimum(d, (np.hypot(*p.T)-1)*min(long, wide)/2)
    d = d+look['ragged']*(.7*noise(rng, x, y, .09)+.5*noise(rng, x, y, .03))
    share = np.clip(d/look['soft']+.5, 0, 1)
    z = LOW+(look['high']-LOW)*share*share*(3-2*share)+look['rough']*(noise(rng, x, y, look['fine'])+.6*noise(rng, x, y, look['fine']/2.2))
    t = np.clip(out/STEP, 0, 1)
    z = (1-t)*z+t*(-rise-.006)
    n = len(e)
    whole = 'over' not in b and 'free' not in b
    keep = (z > LOW+.0012) & (out < STEP) if not whole else out < STEP
    k = np.arange(n*n).reshape(n, n)
    quad = np.stack([k[:-1, :-1], k[1:, :-1], k[1:, 1:], k[:-1, 1:]], -1).reshape(-1, 4)
    quad = quad[keep[quad].all(1) & ((d[quad] > -look['soft']/2).any(1) | whole)]
    if not len(quad):
        raise ValueError(f"cover {r['number']}: nothing is left of what lies on it")
    used, faces = np.unique(quad, return_inverse=True)
    c = Cast()
    c.add(np.c_[x, y, z][used].tolist(), faces.reshape(-1, 4).tolist())
    c.into(o, 'skin_'+b['with'], ground)
    return lambda px, py: z[np.clip(np.rint((px+reach)/CELL).astype(int), 0, n-1)*n+np.clip(np.rint((py+reach)/CELL).astype(int), 0, n-1)]


def stone(rng):
    """Corners and faces of a broken stone about 1 wide: a flat, uneven ball without its underside."""
    turn = np.sort(rng.random(6)*2*pi/6*.7)+np.arange(6)*2*pi/6
    wide, slim = np.array([.5, .5*rng.uniform(.6, .95)]), rng.uniform(.65, .9)
    way = np.c_[np.cos(turn), np.sin(turn)]*wide
    top, high = way*slim*rng.uniform(.85, 1.1, (6, 1)), rng.uniform(.18, .36)
    v = np.r_[np.c_[way, np.full(6, -.12)], np.c_[top, high*rng.uniform(.75, 1.1, 6)], [[0, 0, high]]]
    a = rng.random()*2*pi
    v[:, :2] = v[:, :2] @ [[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]]
    return v, [*[(i, (i+1) % 6, (i+1) % 6+6, i+6) for i in range(6)], *[(i+6, (i+1) % 6+6, 12) for i in range(6)]]


def stones(o, r, b, size, rng, level):
    """Loose stones on the iron, and on the skin where there is one."""
    low, high = b.get('size', (.010, .026))
    ring = turned(b['over'], r['turn']*pi/180) if 'over' in b else None
    c, left = Cast(), b['stones']
    reach = size if np.ndim(size) == 0 else max(size)/2
    tries = 1000*left
    while left:
        tries -= 1
        if tries < 0:
            raise ValueError(f'Cover {r["number"]}: the outline of its stones leaves no room on the iron')
        x, y = rng.uniform(-reach, reach, (2, 1))
        if beyond(x, y, size)[0] > -.01 or ring is not None and within(x, y, ring)[0] < .06*rng.uniform(-1, 1):
            continue
        v, faces = stone(rng)
        wide = low*(high/low)**rng.beta(1.4, 2.4)
        c.add(v*wide+[x[0], y[0], max([-.001, *[float(f(x, y)[0]) for f in level]])], faces)
        left -= 1
    c.into(o, 'loose_stones', 'concrete')


def cover(o, r, size, rise, skins):
    """All rows of a piece, in their order. size: of the iron with its concrete. rise: height of the iron above the ground."""
    rng, level = np.random.default_rng(r['number']), []
    for b in r.get('buried', []):
        if 'stones' in b:
            stones(o, r, b, size, rng, level)
        else:
            level.append(skin(o, r, b, size, rise, rng, skins))
