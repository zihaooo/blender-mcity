"""Roads / crack. The outlines as triangles on the ground. Dimensions in metres.

Sealer is drawn by its outlines, layout/fitted/pavement_sealer.json from scripts/measure/pavement_sealer.py, open cracks as strips along their lines,
layout/fitted/pavement_cracks.json from scripts/measure/pavement_cracks.py. By hand: layout/pavement_cracks.json. The sealed lines tell other parts where
sealer lies: components/road/detail/joint draws only the seams that they do not cover."""
import json

import numpy as np
from scipy.interpolate import Akima1DInterpolator
import shapely as sh

from mcity import ROOT
from components.road.cover.shapes import outlines
from components.road.drape import drape, flat
from components.road.lifts import CRACK

TILE, CORNER = 32, (-52, -42)
STEP = .035                                   # distance of the outline points along a line, before those that are not needed are left out
CLOSE = .003                                  # an outline point is left out when the edge moves less than this
GRID = 128                                    # uv in steps of 1/128 m: short numbers make the scene file smaller
MATERIAL = {'sealed': 'sealer', 'open': 'crack'}
ROUGH = {'sealed': .1, 'open': .45}           # unevenness of each edge as a share of the width
TEETH, JAG, NOTCH = (.012, .035), .005, .25    # an open crack goes round the stones: corners in the way this far apart, how far they lie to the side (metres, standard
                                              # deviation), and how much the width differs from corner to corner, as a share of it
TAPER, TIP, TOUCH = .15, .3, .03              # a free end gets thinner over this length, to this share of the width; free: nothing else is this near, metres
EDGE, CROSSING = .10, .30                     # reach of an edge without sealer to both sides; a line that is shorter there only crosses the edge, metres
COVER = .005                                  # distance to covers and inlets, metres


def moved(points, table=json.loads((ROOT/'layout/fitted/crack_shift.json').read_text())):
    """Points (n, 2 or more) where the photos show them: the traces belong to older heights of the ground, layout/fitted/crack_shift.json brings them onto the present one."""
    out, shift = np.array(points, float), np.array(table['shift'])/1000
    if not shift.size:
        return out
    at = (out[:, :2]-table['corner'])/table['step']
    inside = ((at >= 0) & (at < [shift.shape[1]-1, shift.shape[0]-1])).all(1)
    (i, j), (u, v) = np.floor(at[inside]).astype(int).T, (at[inside] % 1).T[:, :, None]
    out[inside, :2] += (1-v)*((1-u)*shift[j, i]+u*shift[j, i+1])+v*((1-u)*shift[j+1, i]+u*shift[j+1, i+1])
    return out


def rows():
    """All lines as (kind, points (n, 3): x, y, width) for other components. An open crack that runs in a seam, straight for metres, counts as sealed: it takes the place of
    the seam."""
    for line, row in lines():
        yield 'sealed' if row.get('seam') or row.get('straight') else row['kind'], line


def bare_edges(sealed):
    """The strip along those edges of the asphalt where the July photos show weeds, shade or nothing instead of sealer. sealed: the traced lines. One that only crosses the
    strip is sealer up to the edge, and the strip has a gap there."""
    strip = sh.union_all([sh.LineString(q).buffer(EDGE, cap_style='flat') for q in json.loads((ROOT/'layout/fitted/pavement_seams.json').read_text())['lines']])
    net = sh.union_all([q for q in sealed if q.distance(strip) < EDGE])
    rest = net.difference(strip).buffer(.01)
    sh.prepare(rest)
    inside = [q for q in sh.get_parts(net.intersection(strip).buffer(.01)) if np.hypot(q.bounds[2]-q.bounds[0], q.bounds[3]-q.bounds[1]) < CROSSING and rest.intersects(q)]
    return strip.difference(sh.union_all(inside).buffer(.09))


def dropped(sealer=False):
    """Places where nothing that was fitted is drawn. sealer=True: only those that say so also lose the outlines of sealer."""
    rows = json.loads((ROOT/'layout/pavement_cracks.json').read_text())['drop']
    return sh.union_all([sh.Polygon(r['outline']) for r in rows if r.get('sealer') or not sealer])


def lines():
    """All lines as (points (n, 3): x, y, width; their entry in the file). What is dropped by hand is cut out of the fitted lines, and sealed ones out of the bare edges."""
    fitted, hand = (json.loads((ROOT/'layout'/name).read_text()) for name in ('fitted/pavement_cracks.json', 'pavement_cracks.json'))
    drop = dropped()
    bare = sh.union_all([drop, bare_edges([sh.LineString([p[:2] for p in row['line']]) for row in fitted['lines'] if row['kind'] == 'sealed'])])
    sh.prepare([drop, bare])
    for row in fitted['lines']:
        line = np.array(row['line'])
        shape = sh.LineString(line[:, :2])
        cut, least = (bare, .15) if row['kind'] == 'sealed' else (drop, .05)
        if not shape.intersects(cut):
            yield moved(line), row
            continue
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1))]
        for part in sh.get_parts(shape.difference(cut)):
            if part.length > least:
                xy = np.asarray(part.coords)
                yield moved(np.c_[xy, np.interp(sh.line_locate_point(shape, sh.points(xy)), s, line[:, 2])]), row
    for row in hand['add']:
        yield moved([[*p[:2], p[2] if len(p) > 2 else row['width']] for p in row['line']]), row


def wobble(p):
    """Uneven value between -1 and 1 that belongs to the place, so every build gets the same edges."""
    x, y = p[:, 0], p[:, 1]
    return (np.sin(43*x+19*y+1.3)+np.sin(-27*x+61*y+.4)+np.sin(58*x-37*y+2.1)+np.sin(12*x+9*y))/4


def toothed(p):
    """The way (n, 3) of an open crack with a corner at every stone: straight pieces between places that lie to the left and right of it by chance. The ends stay."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))]
    rng = np.random.default_rng(np.round(np.abs(p[0, :2])*1000).astype(int))                          # belongs to the place, so every build gets the same corners
    at = np.cumsum(rng.uniform(*TEETH, int(s[-1]/TEETH[0])+1))
    at = np.r_[0, at[at < s[-1]-TEETH[0]], s[-1]]
    q = np.stack([np.interp(at, s, v) for v in p.T], 1)
    way = np.gradient(q[:, :2], at, axis=0)
    way /= np.maximum(np.linalg.norm(way, axis=1), 1e-9)[:, None]
    side, wide = rng.normal(0, JAG, len(at)).clip(-2*JAG, 2*JAG), rng.normal(1, NOTCH, len(at)).clip(1-2*NOTCH, 1+2*NOTCH)
    side[[0, -1]] = 0
    q[:, :2] += side[:, None]*np.c_[-way[:, 1], way[:, 0]]
    q[:, 2] *= wide
    return q


def strip(kind, line, free=(False, False)):
    """Outline of one line: a smooth curve through its points, width and edges change along it. Free ends run out thin, the others are round."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1))]
    line, s = line[np.r_[True, np.diff(s) > 0]], s[np.r_[True, np.diff(s) > 0]]
    at = np.linspace(0, s[-1], max(int(np.ceil(s[-1]/STEP)), 1)+1)
    p = Akima1DInterpolator(s, line, method='makima')(at)
    p[:, 2] = np.interp(at, s, line[:, 2])
    for end, way in zip(free, (at, s[-1]-at)):
        if end:
            p[:, 2] *= np.minimum(TIP+(1-TIP)*way/min(TAPER, s[-1]/2), 1)
    if kind == 'open':
        p = toothed(p)
    way = np.gradient(p[:, :2], axis=0)
    way /= np.maximum(np.linalg.norm(way, axis=1), 1e-9)[:, None]
    side = np.c_[-way[:, 1], way[:, 0]]
    half = p[:, 2:]/2
    left, right = (p[:, :2]+e*side*half*(1+ROUGH[kind]*wobble(p[:, :2]+e*.05*side))[:, None] for e in (1, -1))
    cap = np.array([[.7, .7], [1, 0], [.7, -.7]])                                    # along, to the left; as shares of half the width
    last = p[-1, :2]+half[-1]*(cap[:, :1]*way[-1]+cap[:, 1:]*side[-1])
    first = p[0, :2]-half[0]*(cap[:, :1]*way[0]+cap[:, 1:]*side[0])
    return sh.make_valid(sh.Polygon(np.concatenate([left, last, right[::-1], first])), method='structure', keep_collapsed=False)


def drawn():
    """What is drawn, as polygons: {'sealed': array, 'open': array}. An open crack ends at the sealer."""
    fitted = json.loads((ROOT/'layout/fitted/pavement_sealer.json').read_text())
    sealer = [sh.Polygon(q[0], q[1:]) for q in fitted['outlines']]
    sealer += [strip('sealed', np.array(q)) for q in fitted['strips']]
    no = dropped(sealer=True)
    sealer = [part for q in sealer for part in (sh.get_parts(q.difference(no)) if q.intersects(no) else [q]) if part.geom_type == 'Polygon']
    sealer = [q if q.is_valid else q.buffer(0) for q in (sh.transform(q, moved) for q in sealer)]
    sealer = [part for q in sealer for part in sh.get_parts(q) if part.geom_type == 'Polygon']
    cracks = [line for line, row in lines() if row['kind'] == 'open' and not row.get('below_paint')]
    paths, areas = [sh.LineString(q[:, :2]) for q in cracks], sh.STRtree(sealer)
    tree = sh.STRtree(paths)
    out = []
    for i, line in enumerate(cracks):
        free = [not len(areas.query(p, predicate='dwithin', distance=TOUCH)) and set(tree.query(p, predicate='dwithin', distance=TOUCH)) <= {i}
                for p in sh.points(line[[0, -1], :2])]
        out.append(strip('open', line, free))
    a, b = areas.query(out, predicate='intersects')
    for i in np.unique(a):
        out[i] = out[i].difference(sh.union_all([sealer[j] for j in b[a == i]]))
    return {'sealed': np.array(sealer), 'open': np.array(out)}


def sheets():
    """Yields (number, material, points (n, 3, 3), uv (n, 3, 2)) for scripts/build/road_details.py. One number per tile of 32 m."""
    strips = drawn()
    trees = {k: sh.STRtree(v) for k, v in strips.items()}
    covers = outlines(COVER)
    sh.prepare(covers)
    number = 0
    for y in range(CORNER[1], 368, TILE):
        for x in range(CORNER[0], 198, TILE):
            tile = sh.box(x, y, x+TILE, y+TILE)
            for kind in ('sealed', 'open'):
                shape = sh.simplify(sh.union_all(strips[kind][np.sort(trees[kind].query(tile, predicate='intersects'))]), CLOSE)
                shape = shape.intersection(tile)
                if shape.intersects(covers):
                    shape = shape.difference(covers)
                triangles = flat(shape)
                if not len(triangles):
                    continue
                number += 1
                points, _, _ = drape(triangles, CRACK)
                yield number, MATERIAL[kind], points, np.round(points[:, :, :2]*GRID)/GRID
