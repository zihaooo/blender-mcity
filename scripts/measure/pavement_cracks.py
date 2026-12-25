"""Trace the sealed and the open cracks of the pavement in the overhead photo maps of both drives.

A crack is a narrow line, darker than the pavement on both sides, at the same place in July and in November. Shadows move
between the drives, cracks do not. Places seen in one drive only are read with stricter limits.

    pavement_cracks.py trace --maps DIR --work DIR [--jobs 3] [--part 0 2]     evidence of every block of 32 m, one file each
    pavement_cracks.py lines --maps DIR --work DIR                             writes layout/fitted/pavement_cracks.json

The maps are fns.npy and n24.npy from scripts/measure/pavement_maps.py. The outlines of the sealer come after this: scripts/measure/pavement_sealer.py.
"""
import os
for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from heapq import heappop, heappush
from itertools import count
import json
from multiprocessing import get_context
from pathlib import Path
import sys

import cv2
import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import shapely as sh
from skimage.graph import route_through_array
from skimage.morphology import skeletonize

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT)]
X0, Y0, X1, Y1, MAP = -52, -42, 198, 368, 100
R, BLOCK, EDGE = 50, 32, 2                    # pixels per metre of the evidence, metres, overlap in metres
TURNS = 12                                    # directions of the line filter
WIDTHS = ((.011, .045), (.022, .085))         # line and distance of the pavement beside it, metres
ALONG = .05                                   # half length of the filter
SLIP, CLEAR = (.04, .12), .16                 # how far the same crack may lie apart in the two drives after the shift: weak lines, clear lines
LOW, LOW_ONE = .05, .10                       # weakest evidence of a line, seen in both drives or in one (natural log of light)
ZERO, ZERO_ONE = .055, .17                    # evidence above this counts for a line, below it against the line
SHADE = .3, .25, .08                          # as dark as this in one drive and less than this share of it in the other, as a shadow is: evidence above this counts for it
COARSE = 16                                   # a map from photos with fewer pixels per metre cannot speak against the other drive
TWIG, ALONE = .030, .06                       # least sum of it along a side twig and along a line that hangs together with nothing, metres
NEAR = .035                                   # how far an open crack on the sharp map may lie from its trace, metres
TOUCH = .04                                   # an open crack that ends this near to another one ends on it, metres
RIM, SURE = .25, .10                          # an open crack that heads for the edge of the pavement this near goes on to it; nearer than SURE without a trace
STUB, GAP = .10, .9                           # shorter side twigs are left out, shorter gaps are closed, metres
DASH, BESIDE = (1.1, 4.5, .25), .16           # shortest, longest and widest dash of a lane line; a line this near to it is the seam below it, metres
STEP = .025                                   # distance of the measured points along a line
SEALED, SOLID = (.026, .020), .040            # darkness summed across the line, metres: sealer above, an open crack below, in July and where only November sees it; surely sealer
PALE = .35, .25                               # sealer is darker than this share of the light of the asphalt, in July and in November
WORN, LINK = .018, 1.                         # a shorter piece than LINK metres that joins two sealed lines is worn sealer above this darkness
BLUR, BLACK, OPEN = .02, .73, .7              # width of a sharp edge in the maps, metres; darkness of sealer in close photos and of an open crack
SEAM, JOINT = 4., 1.                          # metres without a bend: in asphalt, in concrete
SHORT, SCRAP = 1.5, .7                        # least length on concrete and beside paint; of a group of touching lines, metres
NOTE = 'scripts/measure/pavement_cracks.py from the overhead photo maps of July and November. seen: the drives that show the line; ' \
       'contrast: 1 - light of the line / light of the pavement beside it; straight: over 4 m, probably a paving seam or a joint; ' \
       'below_paint: the paint above it hides it'
ACROSS = np.arange(-.15, .1501, .005)         # where the profile across a line is read
S = {}
cv2.setNumThreads(1)


def ground():
    """Asphalt and concrete that is driven on, without the rumble strip; the concrete alone; all paint."""
    from components.roads.surface.rumble import constraints
    from mcity.layout import paint, surfaces
    base = surfaces()
    skip = ('curb', 'sidewalk', 'island', 'gravel', 'bridge', 'crossing', 'roundabout_blue')
    other = sh.union_all([base[k] for k in base if k.startswith(skip)]+[constraints().buffer(.15)])
    concrete = sh.union_all([base[k] for k in base if k.endswith(('concrete', 'apron', 'paver'))])
    return base['segment'].difference(other), concrete, sh.union_all(list(paint(base).values()))


def fill(shape, x, y, n, r=R):
    mask = np.zeros((n, n), 'u1')
    for p in sh.get_parts(shape.intersection(sh.box(x, y, x+n/r, y+n/r))):
        if p.geom_type == 'Polygon' and not p.is_empty:
            cv2.fillPoly(mask, [((np.asarray(q.coords)-[x, y])*r*16-8).round().astype(np.int32) for q in (p.exterior, *p.interiors)], 1, shift=4)
    return mask > 0


def covered(drive, x, y, n):
    """Where the map of a drive cannot speak against the other one, n x n pixels of the maps from (x, y): areas `blind` of layout/pavement_cracks.json, such as the shadows of trees."""
    if 'blind' not in S:
        rows = json.loads((ROOT/'layout/pavement_cracks.json').read_text()).get('blind', ())
        S['blind'] = {d: sh.union_all([sh.Polygon(r['outline']) for r in rows if r['drive'] == d]) for d in ('fns', 'n24')}
    return fill(S['blind'][drive], x, y, n, MAP)


def light(drive, x, y, n, r=R):
    """Natural log of the light, as a share of the asphalt, on n x n cells from (x, y), and where the map has a picture."""
    m = np.load(S['maps']/f'{drive}.npy', mmap_mode='r')
    k, row, col = int(round(n*MAP/r)), int(round((y-Y0)*MAP)), int(round((x-X0)*MAP))
    part = np.zeros((k, k), 'f')
    a, b = max(-row, 0), max(-col, 0)
    piece = m[max(row, 0):max(row+k, 0), max(col, 0):max(col+k, 0)]
    part[a:a+piece.shape[0], b:b+piece.shape[1]] = piece/100.
    empty = cv2.resize((part == 0).astype('u1'), (n, n), interpolation=cv2.INTER_NEAREST)
    return np.log(np.maximum(cv2.resize(part, (n, n), interpolation=cv2.INTER_AREA), .02)), cv2.dilate(empty, np.ones((5, 5))) == 0


def fineness(drive, x, y, n):
    """Pixels per metre of the best photo of a map, on n x n cells from (x, y)."""
    m = np.load(S['maps']/f'{drive}_fine.npy')
    row, col = (((c+(np.arange(n)+.5)/R-o)*m.shape[0]/(Y1-Y0)).astype(int).clip(0, size-1) for c, o, size in zip((y, x), (Y0, X0), m.shape))
    return m[np.ix_(row, col)]


def level(log, good, r=R):
    """The pavement without lines: brighter things such as paint are cut off at the tone of the pavement around them."""
    q = r//10
    k = log.shape[0]//q
    small = cv2.resize(log, (k, k), interpolation=cv2.INTER_AREA)
    w = cv2.resize(good.astype('f'), (k, k), interpolation=cv2.INTER_AREA)
    w = (w > .95).astype('f')
    tone = small
    for limit in (9., .3, .2):
        use = w*(np.abs(small-tone) < limit)
        mass = cv2.GaussianBlur(use, (0, 0), 6)
        tone = np.where(mass > .02, cv2.GaussianBlur(use*small, (0, 0), 6)/np.maximum(mass, 1e-6), tone)
    tone = cv2.resize(tone.astype('f'), log.shape, interpolation=cv2.INTER_LINEAR)
    return np.minimum(log, tone+.08), tone


def line_filter(log):
    """How much darker than both sides, for TURNS directions: (TURNS, n, n)."""
    out = np.zeros((TURNS, *log.shape), 'f')
    for t in range(TURNS):
        a = np.pi*t/TURNS
        for w, d in WIDTHS:
            h = int(np.ceil((d+2.5*w)*R))
            y, x = np.mgrid[-h:h+1, -h:h+1]/R
            u, v = x*np.cos(a)+y*np.sin(a), -x*np.sin(a)+y*np.cos(a)
            k = [np.exp(-.5*(u/ALONG)**2-.5*((v-s)/(w if s == 0 else 1.4*w))**2).astype('f') for s in (0, -d, d)]
            mid, left, right = (cv2.filter2D(log, -1, q/q.sum(), borderType=cv2.BORDER_REPLICATE) for q in k)
            out[t] = np.maximum(out[t], np.minimum(left, right)-mid)
    return out


def shift(a, b, seen):
    """Movement of map b that brings its lines onto those of map a, in cells, on every cell; from windows of 6 m."""
    n, w, m = a.shape[0], 3*R, int(.3*R)
    a, b = (np.minimum(cv2.GaussianBlur(q*seen, (0, 0), 1.), .5) for q in (a, b))
    at = np.arange(w//2, n-w//2+1, w)
    sums = np.zeros((3, len(at), len(at)), 'f')
    for i, r in enumerate(at):
        for j, c in enumerate(at):
            r0, r1, c0, c1 = max(r-w, m), min(r+w, n-m), max(c-w, m), min(c+w, n-m)
            block = a[r0:r1, c0:c1]
            if block.std() < .012 or seen[r0:r1, c0:c1].mean() < .15:
                continue
            fit = cv2.matchTemplate(b[r0-m:r1+m, c0-m:c1+m], block, cv2.TM_CCOEFF_NORMED)
            _, best, _, (u, v) = cv2.minMaxLoc(fit)
            if best > .25 and 0 < u < 2*m and 0 < v < 2*m:
                sums[:, i, j] = best*(u-m), best*(v-m), best
    blur = [cv2.GaussianBlur(q, (0, 0), .8) for q in sums]
    mass = blur[2]+.02
    return [cv2.resize(q/mass, (n, n), interpolation=cv2.INTER_LINEAR) for q in blur[:2]], sums


def block(job):
    x, y = job
    n = (BLOCK+2*EDGE)*R
    x0, y0 = x-EDGE, y-EDGE
    road = fill(S['road'].buffer(-.05), x0, y0, n)
    e = EDGE*R
    core = np.s_[e:-e, e:-e]
    if not road[core].any():
        return x, y, 0, 0, 0
    near = cv2.dilate(road.astype('u1'), np.ones((25, 25))) > 0
    painted = cv2.dilate(fill(S['paint'], x0, y0, n).astype('u1'), np.ones((7, 7))) > 0
    r = {}
    for d in ('fns', 'n24'):
        log, seen = light(d, x0, y0, n)
        flat, tone = level(log, seen & road & ~painted)
        flat = np.where(seen & near, flat, tone)
        f = line_filter(flat)
        f[:, ~(seen & road)] = 0
        noise = np.sqrt(cv2.GaussianBlur((np.minimum(f, .06)**2).mean(0), (0, 0), R*.8)/np.maximum(cv2.GaussianBlur((seen & road).astype('f'), (0, 0), R*.8), .05))
        r[d] = f, seen & road, noise
    (a, sa, na), (b, sb, nb) = r['fns'], r['n24']
    (dx, dy), sums = shift(a.max(0), b.max(0), sa & sb)
    gx, gy = np.meshgrid(np.arange(n, dtype='f'), np.arange(n, dtype='f'))
    move = lambda q: cv2.remap(q, gx+dx, gy+dy, cv2.INTER_LINEAR)
    b, nb, sb = np.stack([move(q) for q in b]), move(nb), move(sb.astype('f')) > .5
    disc, far = (cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*int(round(q*R))+1,)*2) for q in SLIP)
    wide = lambda f, d: np.stack([cv2.dilate(np.maximum(np.maximum(f[t], f[t-1]), f[(t+1) % TURNS]), d) for t in range(TURNS)])
    both = sa & sb
    # In both drives: one may be weak, but none may show nothing, as at a shadow. July gives the shape, November only where its picture is much sharper.
    a, b = np.maximum(a, 0), np.maximum(b, 0)

    def of(f, g, nf, ng):
        near, off = wide(g, disc), wide(g, far)
        weaker = np.minimum(f-1.5*nf, near-2*ng)                        # above what the grain of the asphalt gives by chance
        clear = np.where(np.minimum(f, off) > CLEAR, .8*np.sqrt(f*off), 0)
        return np.maximum(np.minimum(np.sqrt(f*near), 3*np.maximum(weaker, 0)), clear).max(0)
    clear = [cv2.GaussianBlur(np.minimum(q.max(0), .5)**2, (0, 0), .4*R) for q in (a, b)]
    pair = np.where(clear[0] < .4*clear[1], of(b, a, nb, na), of(a, b, na, nb))
    out = np.where(both, pair, np.where(sa, a.max(0), np.where(sb, b.max(0), 0)))
    noise = np.where(both, np.sqrt(na*nb), np.where(sa, na, nb))
    kind = np.where(both, 3, np.where(sa, 1, np.where(sb, 2, 0))).astype('u1')
    # What one drive cannot show, because its photos are too coarse or the place is `blind`, the other one shows alone.
    for f, own, name, value in ((a.max(0), na, 'n24', 1), (b.max(0), nb, 'fns', 2)):
        poor = (fineness(name, x0, y0, n) < COARSE) | (cv2.resize(covered(name, x0, y0, n*MAP//R).astype('u1'), (n, n), interpolation=cv2.INTER_NEAREST) > 0)
        alone = both & poor & (f-ZERO_ONE > out-ZERO)
        out, noise, kind = np.where(alone, f, out), np.where(alone, own, noise), np.where(alone, value, kind).astype('u1')
    byte = lambda q, s: np.clip(q*s, 0, 255).astype('u1')
    np.savez_compressed(S['work']/f'x{x}_y{y}.npz', evidence=byte(out, 200)[core], july=byte(a.max(0), 200)[core], november=byte(b.max(0), 200)[core],
                        noise=byte(noise, 1000)[core], seen=kind[core], shift=sums)
    moved = sums[:2]/np.maximum(sums[2], 1e-6)
    s = np.hypot(*moved)[sums[2] > 0]/R
    return x, y, road[core].sum()/R**2, both[core].sum()/R**2, float(np.median(s)) if len(s) else 0


def trace(opts):
    S['road'], S['concrete'], S['paint'] = ground()
    opts.work.mkdir(parents=True, exist_ok=True)
    jobs = [(x, y) for y in range(Y0, Y1, BLOCK) for x in range(X0, X1, BLOCK) if S['road'].intersects(sh.box(x, y, x+BLOCK, y+BLOCK))]
    if opts.at:
        jobs = [j for j in jobs if any(j == (int((x-X0)//BLOCK*BLOCK+X0), int((y-Y0)//BLOCK*BLOCK+Y0)) for x, y in np.reshape(opts.at, (-1, 2)))]
    jobs = jobs[opts.part[0]::opts.part[1]]
    with ProcessPoolExecutor(opts.jobs, mp_context=get_context('fork')) as pool:
        for x, y, area, both, s in pool.map(block, jobs):
            print(f'x{x}_y{y}: {area:.0f} m2, {both:.0f} m2 in both drives, moved {100*s:.1f} cm', flush=True)


def site(key):
    """One layer of all blocks as a picture of the site."""
    out = np.zeros(((Y1-Y0+BLOCK)*R, (X1-X0+BLOCK)*R), 'u1')
    for f in S['work'].glob('x*_y*.npz'):
        x, y = (int(q[1:]) for q in f.stem.split('_'))
        with np.load(f) as part:
            out[(y-Y0)*R:, (x-X0)*R:][:BLOCK*R, :BLOCK*R] = part[key]
    return out


def unlike():
    """Where one drive shows a dark line and the other one next to nothing."""
    a, b = (cv2.dilate(site(k), np.ones((5, 5), 'u1')) for k in ('july', 'november'))
    dark = np.maximum(a, b)
    return (dark > 200*SHADE[0]) & (np.minimum(a, b) < SHADE[1]*dark)


def thin(evidence, noise, seen, shade):
    """Pixels (n, 2: row, column) of the centre lines of everything that could be a crack, and how much each speaks for it."""
    out = []
    k, m, (rows, cols) = 40*R, 2*R, evidence.shape
    for r in range(0, rows, k):
        for c in range(0, cols, k):
            r0, c0 = max(r-m, 0), max(c-m, 0)
            cut = np.s_[r0:r+k+m, c0:c+k+m]
            if not seen[cut].any():
                continue
            e, s, z = evidence[cut]/200., seen[cut], noise[cut]/1000.
            e = cv2.GaussianBlur(e.astype('f'), (0, 0), .8)
            low = np.where(s == 3, np.maximum(LOW, 2.6*z), np.maximum(LOW_ONE, 4.5*z))
            weak = cv2.morphologyEx(((e > low) & (s > 0)).astype('u1'), cv2.MORPH_CLOSE, np.ones((3, 3), 'u1'))
            label, count = ndimage.label(weak, np.ones((3, 3)))
            long = np.array([False]+[np.hypot(b[0].stop-b[0].start, b[1].stop-b[1].start) > .2*R for b in ndimage.find_objects(label)])
            skeleton = skeletonize(long[label])
            y, x = np.nonzero(skeleton)
            y, x = y+r0, x+c0
            keep = (y >= r) & (y < r+k) & (x >= c) & (x < c+k)
            out.append(np.c_[y, x, e[y-r0, x-c0]-np.where(s[y-r0, x-c0] == 3, np.where(shade[y, x], SHADE[2], ZERO), ZERO_ONE)][keep])
    out = np.concatenate(out)
    return out[:, :2].astype(int), out[:, 2]


def runs(pixels, votes):
    """The skeleton as runs between nodes: list of (points in pixels, node at the start, node at the end, votes);
    node -1 is a free end."""
    code = pixels[:, 0].astype(np.int64)*100000+pixels[:, 1]
    order = np.argsort(code)
    pixels, code, votes = pixels[order], code[order], votes[order]
    steps = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]
    table = np.full((len(code), 8), -1)
    for j, (a, b) in enumerate(steps):
        want = code+a*100000+b
        i = np.minimum(np.searchsorted(code, want), len(code)-1)
        table[:, j] = np.where(code[i] == want, i, -1)
    fork = (table >= 0).sum(1) > 2

    def groups(keep):
        a, j = np.nonzero((table >= 0) & keep[:, None])
        b = table[a, j]
        ok = keep[b]
        n = len(code)
        return connected_components(coo_matrix((np.ones(ok.sum()), (a[ok], b[ok])), (n, n)), directed=False)[1]
    node = np.where(fork, groups(fork), -1)
    names, node[fork] = np.unique(node[fork], return_inverse=True)
    centre = np.stack([np.bincount(node[fork], pixels[fork, i], len(names)) for i in (0, 1)], 1)/np.bincount(node[fork], minlength=len(names))[:, None]
    part = np.where(fork, -1, groups(~fork))
    where = np.argsort(part, kind='stable')
    where = where[part[where] >= 0]
    out = []
    for ids in np.split(where, np.flatnonzero(np.diff(part[where]))+1):
        inside = set(ids.tolist())
        near = {i: [q for q in table[i] if q in inside] for i in inside}
        at = next((i for i in ids.tolist() if len(near[i]) <= 1), int(ids[0]))
        path, left = [at], inside-{at}
        while (step := next((int(q) for q in near[at] if q in left), None)) is not None:
            left.discard(step)
            path.append(step)
            at = step
        ends = [next((int(node[q]) for q in table[i] if q >= 0 and fork[q]), -1) for i in (path[0], path[-1])]
        if len(path) == 1:
            around = [int(node[q]) for q in table[path[0]] if q >= 0 and fork[q]]
            ends = [around[0], around[-1]] if around else [-1, -1]
        xy = pixels[path].astype(float)
        xy = np.concatenate([*([centre[ends[0]][None]] if ends[0] >= 0 else []), xy, *([centre[ends[1]][None]] if ends[1] >= 0 else [])])
        out.append((xy, *ends, float(votes[path].mean()*(length(xy)/R))))
    return out


def length(xy):
    return float(np.linalg.norm(np.diff(xy, axis=0), axis=1).sum())


def heading(xy, first, reach=.16*R):
    """Direction in which a line leaves its first or last point."""
    xy = xy if first else xy[::-1]
    d = np.linalg.norm(xy-xy[0], axis=1)
    far = np.flatnonzero(d > reach)
    v = xy[far[0] if len(far) else -1]-xy[0]
    return v/max(np.linalg.norm(v), 1e-9)


def pruned(parts):
    """Runs without weak ones, the weakest first. Where a twig goes, the two runs left at the node become one, so that a long faint line is judged as a whole
    and not in the short pieces between its twigs."""
    runs, at, todo, names = dict(enumerate(parts)), defaultdict(list), [], count(len(parts))
    for i, p in runs.items():
        for end in (0, 1):
            if p[1+end] >= 0:
                at[p[1+end]].append((i, end))

    def check(i):
        tied = (runs[i][1] >= 0)+(runs[i][2] >= 0)
        if runs[i][3] <= (ALONE, TWIG, 0)[tied] or tied == 1 and length(runs[i][0]) <= STUB*R:
            heappush(todo, (runs[i][3], i))

    def join(node):
        (i, a), (j, b) = at[node]
        if i == j:                                                         # a ring
            return
        del at[node]
        for one, end in ((i, a), (j, b)):                                  # a weak tail is left off, not joined
            if runs[one][2-end] < 0 and runs[one][3] <= 0:
                other, tip = (j, b) if one == i else (i, a)
                del runs[one]
                runs[other] = tuple(-1 if k == 1+tip else v for k, v in enumerate(runs[other]))
                return check(other)
        p, q, new = runs.pop(i), runs.pop(j), next(names)
        runs[new] = np.concatenate([p[0] if a else p[0][::-1], (q[0][::-1] if b else q[0])[1:]]), p[2-a], q[2-b], p[3]+q[3]
        for far, end, old in ((p[2-a], 0, (i, 1-a)), (q[2-b], 1, (j, 1-b))):
            if far >= 0:
                at[far][at[far].index(old)] = new, end
        check(new)

    for node in [n for n, ends in at.items() if len(ends) == 2]:
        join(node)
    for i in list(runs):
        check(i)
    while todo:
        vote, i = heappop(todo)
        if i not in runs or runs[i][3] != vote:
            continue
        for node in {n for n in runs.pop(i)[1:3] if n >= 0}:
            at[node] = [q for q in at[node] if q[0] != i]
            if len(at[node]) == 1:
                (j, tip), = at.pop(node)
                runs[j] = tuple(-1 if k == 1+tip else v for k, v in enumerate(runs[j]))
                check(j)
            elif len(at[node]) == 2:
                join(node)
    return list(runs.values())


def chains(parts):
    """Runs joined at their nodes to long lines, straight on where possible."""
    parts = pruned(parts)
    at = defaultdict(list)
    for i, p in enumerate(parts):
        for end in (0, 1):
            if p[1+end] >= 0:
                at[p[1+end]].append((i, end))
    partner = {}
    for ends in at.values():
        way = [heading(parts[i][0], end == 0) for i, end in ends]
        pairs = sorted((float(way[a] @ way[b]), a, b) for a in range(len(ends)) for b in range(a) if ends[a] != ends[b])
        used = set()
        for bend, a, b in pairs:
            if a in used or b in used or (bend > -.64 and len(ends) > 2):
                continue
            used |= {a, b}
            partner[ends[a]], partner[ends[b]] = ends[b], ends[a]
    out, done = [], set()
    for start in [(i, e) for i in range(len(parts)) for e in (0, 1) if (i, e) not in partner]+[(i, 0) for i in range(len(parts))]:
        if start[0] in done:
            continue
        line, tip = [], start
        while tip is not None and tip[0] not in done:
            i, end = tip
            done.add(i)
            line.append(parts[i][0] if end == 0 else parts[i][0][::-1])
            tip = partner.get((i, 1-end))
        xy = np.concatenate([line[0], *(q[1:] for q in line[1:])])
        free = parts[start[0]][1+start[1]] < 0, parts[i][2-end] < 0
        out.append((xy, *free))
    return out


def bridge(lines, evidence):
    """Close gaps: from a free end forward to another line, along the darkest way."""
    points = np.concatenate([p[0] for p in lines])
    owner = np.repeat(np.arange(len(lines)), [len(p[0]) for p in lines])
    tree = cKDTree(points)
    added, taken = [], set()
    for i, (xy, *free) in enumerate(lines):
        if length(xy) < .25*R:
            continue
        for end in (0, 1):
            if not free[end] or (i, end) in taken:
                continue
            tip, way = xy[0 if end == 0 else -1], -heading(xy, end == 0, .3*R)
            near = np.array(tree.query_ball_point(tip, GAP*R))
            v = points[near]-tip
            d = np.linalg.norm(v, axis=1)
            ok = (d > 1.5) & (v @ way > .75*d) & ((owner[near] != i) | (d > .5*R))
            if not ok.any():
                continue
            near, d, turn = near[ok], d[ok], (v[ok] @ way)/d[ok]
            best = near[np.argsort(d*(2.2-turn))[:1]]
            to = points[best[0]]
            low = np.floor(np.minimum(tip, to)-10).astype(int).clip(0)
            high = np.ceil(np.maximum(tip, to)+11).astype(int)
            e = evidence[low[0]:high[0], low[1]:high[1]]/200.
            a, b = np.round(tip-low).astype(int), np.round(to-low).astype(int)
            path, _ = route_through_array(1/(.02+e), a, b, fully_connected=True, geometric=True)
            path = np.array(path)
            gap = np.linalg.norm(to-tip)
            if np.mean(e[path[:, 0], path[:, 1]]) > (.02 if gap < .2*R else .5*LOW) and length(path) < 1.35*gap+4:
                added.append((ndimage.gaussian_filter1d(np.concatenate([[tip], path[1:-1]+low, [to]]), 1.5, axis=0, mode='nearest'), i, end, int(owner[best[0]]), to))
    lines = [list(p) for p in lines]
    for path, i, end, _, _ in added:
        xy = lines[i][0]
        lines[i][0] = np.concatenate([path[::-1], xy]) if end == 0 else np.concatenate([xy, path])
        lines[i][1+end] = False
    return [tuple(p) for p in lines], len(added)


def even(xy, step):
    """The line with points at even steps, without the stairs of the pixels."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    at = np.linspace(0, s[-1], max(int(round(s[-1]/step)), 1)+1)
    out = np.stack([np.interp(at, s, xy[:, i]) for i in (0, 1)], 1)
    smooth = ndimage.gaussian_filter1d(out, 1.6, axis=0, mode='nearest')
    smooth[[0, -1]] = out[[0, -1]]
    return smooth


def drift(points):
    """How far the same place lies apart on the November map, for every point, metres."""
    out = np.zeros((len(points), 2))
    corner = np.floor((points-[X0, Y0])/BLOCK).astype(int)
    for bx, by in np.unique(corner, axis=0):
        here = np.flatnonzero((corner == [bx, by]).all(1))
        x, y = X0+bx*BLOCK-1, Y0+by*BLOCK-1
        with np.load(S['work']/f'x{x+1}_y{y+1}.npz') as f:
            blur = [cv2.GaussianBlur(q, (0, 0), .8) for q in f['shift']]
        cell = ((points[here]-[x, y]+EDGE-1)/3-.5).T[::-1]
        out[here] = np.stack([ndimage.map_coordinates(q/(blur[2]+.02), cell, order=1, mode='nearest')/R for q in blur[:2]], 1)
    return out


def profiles(points, normal):
    """Darkness across the lines, 1 - light / light of the pavement, at ACROSS metres beside every point, for both drives. nan: not seen."""
    out = np.full((2, len(points), len(ACROSS)), np.nan, 'f')
    corner = np.floor((points-[X0, Y0])/BLOCK).astype(int)
    for bx, by in np.unique(corner, axis=0):
        here = np.flatnonzero((corner == [bx, by]).all(1))
        x, y = X0+bx*BLOCK-1, Y0+by*BLOCK-1
        n = (BLOCK+2)*MAP
        road = fill(S['road'], x, y, n, MAP)
        clean = road & ~(cv2.dilate(fill(S['paint'], x, y, n, MAP).astype('u1'), np.ones((9, 9))) > 0)
        for k, drive in enumerate(('fns', 'n24')):
            log, seen = light(drive, x, y, n, MAP)
            flat, tone = level(log, seen & clean, MAP)
            dark = np.where(seen, 1-np.exp(flat-tone), np.nan).astype('f')
            at = points[here][:, None]+normal[here][:, None]*ACROSS[None, :, None]
            if k:
                at = at+drift(points[here])[:, None]
            uv = (at-[x, y])*MAP-.5
            out[k, here] = cv2.remap(dark, uv[..., 0].astype('f'), uv[..., 1].astype('f'), cv2.INTER_LINEAR, borderValue=np.nan)
    return out


def measure(rows):
    """For both drives at every point of the lines: is it seen, darkness, width at half of it and darkness summed across the line, metres."""
    points = np.concatenate(rows)
    owner = np.repeat(np.arange(len(rows)), [len(q) for q in rows])
    way = np.concatenate([np.gradient(q, axis=0) for q in rows])
    normal = np.c_[-way[:, 1], way[:, 0]]/np.maximum(np.linalg.norm(way, axis=1), 1e-9)[:, None]
    dark = profiles(points, normal)
    first = np.r_[0, np.flatnonzero(np.diff(owner))+1, len(owner)]

    def along(q, sigma):
        for a, b in zip(first[:-1], first[1:]):
            q[a:b] = ndimage.gaussian_filter1d(q[a:b], sigma, axis=0, mode='nearest')
        return q
    out = []
    for q in dark:
        seen = np.isfinite(q).all(1)
        q = along(np.nan_to_num(q), 2.)
        q = q-np.sort(q, 1)[:, :len(ACROSS)//3].mean(1)[:, None]          # the pavement beside the line
        middle = np.abs(ACROSS) <= .05
        top = np.argmax(np.where(middle, q, -1), 1)
        depth = q[np.arange(len(q)), top]
        within = q > .5*depth[:, None]
        left = np.array([np.argmin(np.r_[w[:t+1][::-1], False]) for w, t in zip(within, top)])
        right = np.array([np.argmin(np.r_[w[t:], False]) for w, t in zip(within, top)])
        near = np.abs(np.arange(len(ACROSS))-top[:, None]) <= np.maximum(left, right)[:, None]+1
        out.append((seen, depth, (left+right-1)*(ACROSS[1]-ACROSS[0]), (np.maximum(q, 0)*near).sum(1)*(ACROSS[1]-ACROSS[0])))
    return points, owner, out


def straight(xy, reach, play):
    """Points that lie in a piece of at least reach metres without a bend of more than play: a paving seam or a joint more likely than a crack."""
    n, k = len(xy), int(reach/STEP)
    out = np.zeros(n, bool)
    for a in range(0, n-k, 8):
        v = xy[a+k]-xy[a]
        off = np.abs((xy[a:a+k+1]-xy[a]) @ [-v[1], v[0]])/max(np.linalg.norm(v), 1e-9)
        if off.max() < play and np.sqrt((off**2).mean()) < play/2:
            out[a:a+k+1] = True
    return out


def spans(flag):
    """Start and end of every run of equal values."""
    edge = np.r_[0, np.flatnonzero(np.diff(flag.astype(int)))+1, len(flag)]
    return [(a, b, flag[a]) for a, b in zip(edge[:-1], edge[1:])]


def merged(flag, least):
    """Flags along a line without changes that are shorter than least points."""
    return ndimage.median_filter(flag.astype('u1'), 2*(least//2)+1, mode='nearest') > 0


def fewer(p, close):
    """The points of a line that are needed to keep it within close metres, its width counted like a third direction."""
    keep, todo = {0, len(p)-1}, [(0, len(p)-1)]
    while todo:
        a, b = todo.pop()
        if b-a < 2:
            continue
        v, q = p[b]-p[a], p[a+1:b]-p[a]
        off = np.linalg.norm(q-np.clip(q @ v/max(v @ v, 1e-12), 0, 1)[:, None]*v, axis=1)
        if off.max() > close:
            c = a+1+int(off.argmax())
            keep.add(c)
            todo += [(a, c), (c, b)]
    return p[sorted(keep)]


def sides(shape):
    """Search tree of the straight pieces of its boundary."""
    rings = [np.asarray(q.coords) for q in sh.get_parts(shape.boundary)]
    return sh.STRtree(sh.linestrings(np.concatenate([np.stack([q[:-1], q[1:]], 1) for q in rings])))


def doubtful(points, depth, area, firm):
    """Points that are more likely something else: the rim of the road, the edge of paint, gaps between letters, joints of concrete.
    firm: dark and wide in both drives, so no shadow. Also the points beside paint, where only longer lines count: sealed seams often run
    beside a painted line."""
    follows = lambda d, reach: (d < reach) & (np.abs(np.gradient(ndimage.gaussian_filter1d(d, 4., mode='nearest'), STEP)) < .35)
    place = sh.points(points)
    road, paint, slab = (tree.query_nearest(place, return_distance=True, all_matches=False)[1] for tree in S['rims'])
    bad = follows(road, .16) & ~firm | (area < SOLID) & follows(slab, .13)
    bad |= (depth < .45) & (follows(paint, .07) | sh.contains(S['letters'], place))
    bad |= sh.contains(S['concrete'], place) & straight(points, JOINT, .03)
    return merged(bad, 10), paint < .1


def row(xy, wide, area, depth, seen, sealed):
    """One line of the file."""
    width = np.minimum(np.sqrt(np.maximum(wide**2-BLUR**2, 0)), area/BLACK).clip(.03, .14) if sealed else (area/OPEN).clip(.004, .025)
    drives = 'both' if seen.all(0).mean() > .5 else 'July' if seen[0].mean() > .5 else 'November'
    return dict(kind='sealed' if sealed else 'open', line=fewer(np.c_[xy, width], .01 if sealed else .006).round(3).tolist(),
                contrast=round(float(np.median(depth)), 2), seen=drives)


def finish(points, owner, both, evidence):
    """Lines to write: doubtful parts are cut out, the rest is split into sealed and open cracks."""
    S['letters'] = S['paint'].buffer(.14).buffer(-.12).difference(S['paint'].buffer(-.03))
    S['rims'] = [sides(S[k]) for k in ('road', 'paint', 'concrete')]
    sh.prepare([S['concrete'], S['letters']])
    pieces = []
    first = np.r_[0, np.flatnonzero(np.diff(owner))+1, len(owner)]
    for a, b in zip(first[:-1], first[1:]):
        if b-a < 6:
            continue
        xy, seen = points[a:b], np.stack([q[0][a:b] for q in both])
        july, november = (np.stack(q[1:])[:, a:b] for q in both)
        use = seen[0] & (july[0] > .7*november[0]) | ~seen[1]               # July, unless November is much clearer
        depth, wide, area = ndimage.gaussian_filter1d(ndimage.median_filter(np.where(use, july, november), (1, 9), mode='nearest'), 3., mode='nearest')
        sealed = merged(np.where(seen[0], (area > SEALED[0]) & (depth > PALE[0]), (area > SEALED[1]) & (depth > PALE[1])), 24)
        seam = straight(xy, SEAM, .06)
        slab = sh.contains(S['concrete'], sh.points(xy))
        firm = merged(seen.all(0) & (np.minimum(july[0], november[0]) > PALE[0]) & (np.minimum(july[2], november[2]) > SEALED[0]), 24)
        wrong, painted = doubtful(xy, depth, area, firm)
        for p, q, bad in spans(wrong):
            least = SHORT if slab[(p+q)//2] or painted[p:q].mean() > .6 else .25
            if bad or q-p < least/STEP:
                continue
            for u, v, _ in spans((sealed*2+seam)[p:q]):
                part = np.s_[p+u:min(p+v+1, b-a)]
                if v-u > 1:
                    pieces.append(((xy[part], wide[part], area[part], depth[part], seen[:, part]), sealed[p+u], seam[p+u]))
    sealer = cKDTree(np.concatenate([q[0] for q, is_sealed, _ in pieces if is_sealed]))
    out = []
    for q, is_sealed, is_seam in pieces:
        if not is_sealed and len(q[0]) < LINK/STEP and np.median(q[2]) > WORN:
            is_sealed = sealer.query(q[0][[0, -1]])[0].max() < 2*STEP
        out.append(row(*q, is_sealed) | ({'straight': True} if is_seam else {}))
    return sorted(on_the_map(together(to_the_rim(below_dashes(out), evidence))), key=lambda r: (r['line'][0][1]//BLOCK, r['line'][0][0]//BLOCK, r['line'][0]))


def below_dashes(rows):
    """Lane lines were painted over sealed seams, and the trace evades the paint. There the line goes straight from one end of the dash to the other
    and is marked below_paint. Letters and short bars are left out: there the sealer lies on the paint."""
    for dash in sh.get_parts(S['paint']):
        across, way = sorted(np.diff(np.asarray(sh.oriented_envelope(dash).exterior.coords)[:3], axis=0), key=np.linalg.norm)
        wide, size = np.linalg.norm(across), np.linalg.norm(way)
        if not (DASH[0] < size < DASH[1] and wide < DASH[2]):
            continue
        middle, way = np.asarray(dash.centroid.coords)[0], way/size
        axis = sh.LineString([middle-(size/2+BESIDE)*way, middle+(size/2+BESIDE)*way])
        zone = axis.buffer(BESIDE, cap_style='flat')
        keep, cut, ends = [], 0., ([], [])
        for r in rows:
            p = np.array(r['line'])
            shape = sh.LineString(p[:, :2])
            if not shape.intersects(zone):
                keep.append(r)
                continue
            s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))]
            for part in (*sh.get_parts(shape.intersection(zone)), *sh.get_parts(shape.difference(zone))):
                xy = np.asarray(part.coords)
                if len(xy) < 2:
                    continue
                q = np.c_[xy, np.interp(sh.line_locate_point(shape, sh.points(xy)), s, p[:, 2])]
                run = abs((xy[-1]-xy[0]) @ way)
                if zone.buffer(1e-6).contains(part) and run > abs((xy[-1]-xy[0]) @ [-way[1], way[0]]):
                    cut += run
                    for e in (q[0], q[-1]):
                        far = (e[:2]-middle) @ way
                        if abs(far) > size/2:
                            ends[int(far > 0)].append((abs(far), tuple(e), r))
                elif part.length > .25 or part.intersects(axis):            # shorter pieces beside the dash are remains
                    keep.append(r | {'line': q.round(3).tolist()})
        if all(ends):
            (_, e, r), (_, f, _) = (max(q, key=lambda q: q[:2]) for q in ends)
            keep.append(r | {'line': np.array([e, f]).round(3).tolist(), 'below_paint': True})
        if all(ends) or cut > .35*size:
            rows = keep
    return rows


def to_the_rim(rows, evidence):
    """Open cracks that stop short of the edge of the pavement are carried on to it: there the maps mix the crack with the gutter or the gravel."""
    rim = S['road'].boundary
    sh.prepare(rim)
    tree = sh.STRtree([sh.LineString(np.array(r['line'])[:, :2]) for r in rows])
    for i, r in enumerate(rows):
        for end in (0, -1):
            p = np.array(r['line'])
            tip = p[end, :2]
            if r['kind'] != 'open' or rim.distance(sh.Point(tip)) > RIM or len(tree.query(sh.Point(tip), predicate='dwithin', distance=.03)) > 1:
                continue
            way = -heading(p[:, :2], end == 0, .2)
            hit = sh.LineString([tip, tip+1.2*RIM*way]).intersection(rim)
            if hit.is_empty:
                continue
            to = min((np.asarray(q.coords)[0] for q in sh.get_parts(hit)), key=lambda q: np.linalg.norm(q-tip))
            reach = np.linalg.norm(to-tip)
            at = ((tip+np.linspace(0, max(reach-.08, 0), 8)[:, None]*way-[X0, Y0])*R).astype(int)
            if .01 < reach and (reach < SURE or evidence[at[:, 1], at[:, 0]].mean()/200 > LOW/2):
                new = [*to.round(3).tolist(), r['line'][end][2]]
                r['line'] = [new, *r['line']] if end == 0 else [*r['line'], new]
    return rows


def on_the_map(rows):
    """Open cracks along the darkest way on the sharp maps, see darkest_way(). A crack that ends on another one still ends there when that one has moved."""
    way = [np.array(row['line'])[:, :2] for row in rows]
    flat = [i for i, row in enumerate(rows) if row['kind'] == 'open' and len(way[i]) > 1]
    tree = sh.STRtree([sh.LineString(way[i]) for i in flat])
    joined = []                                               # row, its end, the row it ends on
    for i in flat:
        for end in (0, -1):
            tip = sh.Point(way[i][end])
            near = [(sh.distance(tip, tree.geometries[j]), flat[j]) for j in tree.query(tip.buffer(TOUCH)) if flat[j] != i]
            if near and min(near)[0] < TOUCH:
                joined.append((i, end, min(near)[1]))
    moved = {i: darkest_way(rows[i], way[i][[0, -1]]) for i in flat if not rows[i].get('below_paint')}
    moved = {i: p for i, p in moved.items() if p is not None}

    def foot(i, end, other):
        """The place on the other crack, as it lies now, where this one ends."""
        line = sh.LineString((moved[other] if other in moved else np.array(rows[other]['line']))[:, :2])
        return np.array(line.interpolate(line.project(sh.Point(way[i][end]))).coords[0])
    ends = {}
    for i, end, other in joined:
        ends.setdefault(i, way[i][[0, -1]].copy())[end] = foot(i, end, other)
    for i, tips in ends.items():
        if i in moved:
            again = darkest_way(rows[i], tips)
            moved[i] = moved[i] if again is None else again
    for i, end, other in joined:                              # the other one may have got a new end as well
        p = moved[i] if i in moved else np.array(rows[i]['line'])
        p[end, :2] = foot(i, end, other)
        moved[i] = p
    for i, p in moved.items():
        rows[i]['line'] = p.round(3).tolist()
    return [row for row in rows if row['kind'] != 'open' or length(np.array(row['line'])[:, :2]) > STEP]          # one that shrank to a point is gone


def darkest_way(row, ends):
    """The way of an open crack between two ends along the darkest pixels of the map, not more than NEAR from its trace, so that it keeps its small corners. The width is
    measured there from the signed darkness across the line: grain beside the crack counts for nothing. None: a part of the map is empty there."""
    r = int(np.ceil(BESIDE*MAP))
    ring = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*r+1,)*2)
    november = row['seen'] == 'November'
    trace = np.array(row['line'])[:, :2]
    if november:                                              # its map lies a few centimetres beside that of July
        ends, trace = ends+drift(ends), trace+drift(trace)
    low = np.floor((trace.min(0)-2*BESIDE-[X0, Y0])*MAP).astype(int).clip(0)
    high = np.ceil((trace.max(0)+2*BESIDE-[X0, Y0])*MAP).astype(int)
    m = np.load(S['maps']/('n24.npy' if november else 'fns.npy'), mmap_mode='r')[low[1]:high[1], low[0]:high[0]]/100.
    way = np.zeros(m.shape, 'u1')
    cv2.polylines(way, [((trace-[X0, Y0])*MAP-low-.5).round().astype(np.int32)], False, 1)
    far = cv2.distanceTransform(1-way, cv2.DIST_L2, 5)/MAP
    if (m[far < .05] == 0).any():
        return None
    side = (far > .03) & (far < BESIDE) & (m > 0)
    weight = cv2.filter2D(side.astype('f'), -1, ring.astype('f'))
    base = cv2.filter2D((side*np.minimum(m, 1.3)).astype('f'), -1, ring.astype('f'))/np.maximum(weight, 1e-6)
    dark = 1-m.astype('f')/np.maximum(base, .05)
    tips = [tuple(q) for q in np.floor((ends-[X0, Y0])*MAP-low).astype(int)[:, ::-1].clip(0, np.array(m.shape)-1)]
    cost = np.where(far < NEAR, 1/(.03+cv2.GaussianBlur(dark, (0, 0), .7).clip(0, .6)), 1e4)
    path = np.array(route_through_array(cost, *tips, fully_connected=True, geometric=True)[0])
    if len(path) < 6:
        return None
    xy = ndimage.gaussian_filter1d((path[:, ::-1]+.5+low)/MAP+[X0, Y0], 1., axis=0, mode='nearest')
    xy[[0, -1]] = ends
    t = np.gradient(xy, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
    at = (xy[:, None]+np.stack([-t[:, 1], t[:, 0]], 1)[:, None]*np.arange(-.03, .0301, .005)[None, :, None]-[X0, Y0])*MAP-low-.5
    across = cv2.remap(dark, at[..., 0].astype('f'), at[..., 1].astype('f'), cv2.INTER_LINEAR, borderValue=0)
    area = ndimage.gaussian_filter1d(ndimage.median_filter(across.sum(1)*.005, 9, mode='nearest'), 5., mode='nearest')
    if november:
        xy = xy-drift(xy-drift(xy))
    return fewer(np.c_[xy, (area/OPEN).clip(.003, .025)], .004)


def together(rows):
    """The lines without the scraps: groups of touching lines that are shorter than SCRAP in all."""
    shapes = [sh.LineString(np.array(r['line'])[:, :2]) for r in rows]
    a, b = sh.STRtree(shapes).query(shapes, predicate='dwithin', distance=.06)
    group = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(len(rows),)*2))[1]
    size = np.bincount(group, [q.length for q in shapes])
    return [r for r, g in zip(rows, group) if size[g] > SCRAP]


def lines(opts):
    S['road'], S['concrete'], S['paint'] = ground()
    evidence, noise, seen = (site(k) for k in ('evidence', 'noise', 'seen'))
    pixels, votes = thin(evidence, noise, seen, unlike())
    raw = chains(runs(pixels, votes))
    rows, count = bridge(raw, evidence)
    print(len(pixels), 'pixels', len(raw), 'lines', round(sum(length(p[0]) for p in raw)/R), 'm;', count, 'gaps closed')
    rows = [even((q[:, ::-1]+.5)/R+[X0, Y0], STEP) for q, *_ in rows]
    out = finish(*measure(rows), evidence)
    text = ',\n'.join(json.dumps(r, separators=(',', ':')) for r in out)
    head = {'frame': 'MAP metres. line: x, y, width', 'source': NOTE}
    opts.output.write_text(json.dumps(head)[:-1]+',\n"lines": [\n'+text+'\n]}\n')
    for kind in ('sealed', 'open'):
        some = [r for r in out if r['kind'] == kind]
        size = [sh.LineString(np.array(r['line'])[:, :2]).length for r in some]
        seam = sum(q for q, r in zip(size, some) if r.get('straight'))
        print(f'{kind}: {len(some)} lines, {sum(size):.0f} m, of these {seam:.0f} m straight like a seam;', f'{opts.output.stat().st_size/1e6:.2f} MB')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('what', choices=('trace', 'lines'))
    ap.add_argument('--maps', type=Path, required=True)
    ap.add_argument('--work', type=Path, required=True)
    ap.add_argument('--jobs', type=int, default=3)
    ap.add_argument('--part', type=int, nargs=2, default=(0, 1), help='only every n-th block, from this one')
    ap.add_argument('--at', type=float, nargs='*', help='only the blocks that hold these points: x y x y ...')
    ap.add_argument('--output', type=Path, default=ROOT/'layout/fitted/pavement_cracks.json')
    opts = ap.parse_args()
    S.update(maps=opts.maps, work=opts.work)
    {'trace': trace, 'lines': lines}[opts.what](opts)


if __name__ == '__main__':
    main()
