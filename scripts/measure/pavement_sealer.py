"""Outlines of the sealer in the cracks of the pavement: the dark areas on the sharp overhead maps of scripts/measure/pavement_maps.py.

July gives the shape. A dark area counts as sealer where November shows it darker than the pavement beside it too, or where it lies on a sealed line of
layout/fitted/pavement_cracks.json or layout/pavement_cracks.json. So forks, strands and ends are drawn as they are in the photos. Sealed lines without an
outline because the July photos show the place too coarsely are marked: components/road/detail/crack/shapes.py draws them as strips of their width.

    pavement_sealer.py --maps DIR [--jobs 3]           writes layout/fitted/pavement_sealer.json and pavement_sealer_tone.png
    pavement_sealer.py --maps DIR --at x y ...         only the tiles that hold these points; the other tiles and the tone stay as they are
"""
import os
for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from multiprocessing import get_context
from pathlib import Path
import sys

import cv2
import numpy as np
from scipy import ndimage
import shapely as sh
import shapely.affinity
from skimage.measure import find_contours

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT), str(ROOT/'scripts/measure')]
import pavement_cracks as traced   # noqa: E402
from pavement_cracks import MAP as R, X0, X1, Y0, Y1, fill   # noqa: E402

TILE, EDGE = 32, 2                            # metres; the tiles of components/road/detail/crack/shapes.py, so an outline ends on their borders and goes on beyond
AROUND = .25                                  # the pavement within this distance is the measure for dark, metres
DARK, WORN = .65, .78                         # light at the edge of the sealer as a share of the pavement: fresh sealer, most worn sealer
SIDE = .05                                    # the pavement right beside the sealer: spread of the mean, metres
TRACE = .88                                   # light of worn sealer under a traced line, as a share of the pavement
PLAIN = .85                                   # sealer on paint is darker than this share of the asphalt too
BESIDE, ZONE = .05, .12                       # least extra darkness in November; how far from a sealed line everything dark is sealer, metres
SHOWN, FAINT = .08, .04                                 # a known line this much darker than the pavement in November can tell a shadow in July; least darkness of any sealer there
ASPHALT, GLOSS = .17, .037                    # mean base colour of the asphalt in the scene and what its reflection adds in a render, both linear
CELL = 4                                      # metres per pixel of the picture of the tone
COARSE = 35                                   # fewer pixels per metre than this in the best photo: the line is drawn instead
CROWN = .15                                   # thin bumps shorter than this are no sealer, metres
CRUMB, HOLE, LONG = 12e-4, 5e-4, .4           # smallest area, smallest hole, m2; shortest piece that touches no known line, metres
BEND, POURED, CLOSE = .012, .045, .003        # smoothing along the outline; the same where paint or grain hides the edge; how far it may move when points are left out, metres
SHARP = .12                                   # change of light per centimetre at an edge that the photos show clearly
SEAM, LIFT, STRAND = .025, 2.5, .42           # a light line narrower than twice SEAM between two strands darker than STRAND loses contrast in the maps: LIFT gives it back
APART = .12                                   # shortest such line, metres
ROOM = 12                                     # pixels around a cut in which the sealer on its two sides may touch elsewhere
RIM, BROAD, OPENING = .10, .22, .15           # sealer that ends this near to the edge of the pavement reaches it; widest end, metres; length that gives its direction
SHINE = .07, .3, 40e-4                        # sealer that shines in July: how near to a known line, metres; least extra darkness in November; least dark area at its end, m2
GAP = .30, .3                                 # a piece that November may add: least light in November, darker is a shadow; most of its rim that may lie at sealer of July
S = {}
cv2.setNumThreads(1)


def window(drive, x, y, n):
    """Light as a share of the asphalt on n x n pixels from (x, y); 0 where nothing is seen."""
    m = np.load(S['maps']/f'{drive}.npy', mmap_mode='r')
    row, col, out = int(round((y-Y0)*R)), int(round((x-X0)*R)), np.zeros((n, n), 'f')
    a, b = max(-row, 0), max(-col, 0)
    piece = m[max(row, 0):max(row+n, 0), max(col, 0):max(col+n, 0)]
    out[a:a+piece.shape[0], b:b+piece.shape[1]] = piece/100.
    out[traced.covered(drive, x, y, n)] = 0
    return out


def disc(r):
    """Kernel of r metres."""
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*int(r*R)+1,)*2)


def beside(light, kinds):
    """Light as a share of the pavement close by, so that shade and patches of another tone do not count; 1 where nothing is seen.
    kinds: (pavement of one kind, where it is the measure) for asphalt and for concrete. Inside paint the paint is the measure, but what is not darker than PLAIN of
    the pavement is never dark: there the paint is worn. Second: where the paint is."""
    q = 4
    k = 2*int(AROUND*R/q)+1
    base = np.ones(light.shape, 'f')
    small = cv2.resize(np.where(light > 0, np.minimum(light, 1.05), 1).astype('f'), None, fx=1/q, fy=1/q, interpolation=cv2.INTER_AREA)
    known = cv2.resize((light > 0).astype('f'), small.shape[::-1], interpolation=cv2.INTER_AREA) > .9
    for paved, kind in kinds:
        own = known & (cv2.resize(paved.astype('f'), small.shape[::-1], interpolation=cv2.INTER_AREA) > .9)
        if own.any():
            there = ndimage.distance_transform_edt(~own, return_distances=False, return_indices=True)
            level = ndimage.percentile_filter(small[tuple(there)], 60, footprint=cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)) > 0)
            base = np.where(kind, cv2.resize(cv2.GaussianBlur(level, (0, 0), 2), light.shape[::-1], interpolation=cv2.INTER_LINEAR), base)
    light, base = np.where(light > 0, np.minimum(light, 1.6), base).astype('f'), np.maximum(base, .05)
    paint = cv2.morphologyEx(cv2.GaussianBlur(light, (0, 0), 1.), cv2.MORPH_CLOSE, disc(.07))
    painted = paint > 1.25*base
    return np.where(painted, np.maximum(light/paint, np.minimum(light/base/PLAIN, 1)*DARK), light/base), painted


def moved(november, july):
    """The November window moved onto the July one, both as shares of the pavement."""
    fine = lambda q: np.abs(cv2.resize(cv2.GaussianBlur(np.minimum(q, 1.3), (0, 0), 1.2)-cv2.GaussianBlur(np.minimum(q, 1.3), (0, 0), 12), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA))
    a, b = fine(july), fine(november)
    (dx, dy), _ = traced.shift(a, b, np.ones(a.shape, bool))
    n = len(july)
    gx, gy = np.meshgrid(np.arange(n, dtype='f'), np.arange(n, dtype='f'))
    big = lambda q: 2*cv2.resize(q, (n, n), interpolation=cv2.INTER_LINEAR)
    return cv2.remap(november, gx+big(dx), gy+big(dy), cv2.INTER_LINEAR, borderValue=1)


def mean_on(mask, value, r):
    """Mean of value over the marked pixels within about r metres."""
    blur = lambda q: cv2.GaussianBlur(q.astype('f'), (0, 0), r*R)
    return (blur(mask*value)+1e-9)/(blur(mask)+1e-9)


def darker(light, mask, seen):
    """How much darker than the pavement 2 to 6 cm beside it a dark area is in the other drive, as a mean over some decimetres."""
    grow = lambda r: cv2.dilate(mask.astype('u1'), disc(r)) > 0
    ring = grow(.06) & ~grow(.02)
    value = np.minimum(light, 1.1)
    return np.where(mean_on(mask, seen, .12) > .5, 1-mean_on(mask & seen, value, .12)/mean_on(ring & seen, value, .12), 0)


def shining(a, b, middle, seen):
    """Sealer shines when the photo looks towards the sun: there the July map shows only its two rims, or nothing. The light of July, with that of November put in where
    November shows a narrow dark band along a known line of both drives and July shows sealer at an end of it. middle: these lines.
    Such a piece joins two parts of the sealer or goes on from one. What lies along the side of the sealer is a shadow, or comes from maps that differ by a centimetre or two."""
    (soft, dull), near = (cv2.GaussianBlur(q, (0, 0), 1.) for q in (a, b)), cv2.dilate(middle, disc(SHINE[0])) > 0
    gap = cv2.morphologyEx((near & seen & (dull < DARK) & (soft > WORN)).astype('u1'), cv2.MORPH_OPEN, disc(.01)) > 0
    label, count = ndimage.label(gap, np.ones((3, 3)))
    if not count:
        return a
    known, _ = ndimage.label(near & (soft < DARK), np.ones((3, 3)))
    known = (np.bincount(known.ravel()) > SHINE[2]*R**2)[known] & (known > 0)              # sealer that July shows
    index = np.arange(count+1)
    ends = np.bincount(label[(cv2.dilate(known.astype('u1'), disc(.03)) > 0) & gap], minlength=count+1) > 0
    good = ends & (ndimage.mean(darker(b, gap, seen), label, index) > SHINE[1]) & (ndimage.mean(b, label, index) > GAP[0])
    good[0] = False
    for i, box in enumerate(ndimage.find_objects(label), 1):
        if good[i]:
            box = tuple(slice(max(q.start-6, 0), q.stop+6) for q in box)
            piece = (label[box] == i).astype('u1')
            rim = (cv2.dilate(piece, np.ones((9, 9), 'u1')) > 0) & ~(cv2.dilate(piece, np.ones((5, 5), 'u1')) > 0)
            sides = cv2.connectedComponents(cv2.dilate((rim & known[box]).astype('u1'), np.ones((3, 3), 'u1')))[0]-1
            good[i] = sides > 1 or (rim & (soft[box] < (DARK+WORN)/2)).sum() < GAP[1]*rim.sum()
    return np.where(cv2.dilate(good[label].astype('u1'), disc(.02)) > 0, np.minimum(a, b), a).astype('f')


def tidy(mask):
    """The mask without bumps that are narrower than 5 cm and shorter than CROWN: grain and dirt beside the sealer. Long thin strands stay."""
    thin = mask & ~(cv2.morphologyEx(mask.astype('u1'), cv2.MORPH_OPEN, disc(.02)) > 0)
    label, _ = ndimage.label(thin, np.ones((3, 3)))
    for i, box in enumerate(ndimage.find_objects(label), 1):
        if np.hypot(box[0].stop-box[0].start, box[1].stop-box[1].start)/R < CROWN:
            mask[box][label[box] == i] = False
    return mask


def close_by(light, mask):
    """Light of the pavement right beside the sealer, from the pixels at least 2 cm outside of the mask. A strip darker than the lane has a darker limit."""
    free = (cv2.dilate(mask.astype('u1'), disc(.02)) == 0).astype('f')
    much, total = (cv2.GaussianBlur(q, (0, 0), SIDE*R) for q in (free, free*np.minimum(light, 1)))
    return np.where(much > .02, np.clip(total/np.maximum(much, 1e-6), .6, 1), 1).astype('f')


def smooth(ring, hidden):
    """A closed outline (n, 2) in metres as a soft curve. The sealer was poured: where its edge is hidden (0 to 1), a wider bend replaces the grain and the crumbs of paint.
    Smoothing along the outline does not make a straight strip narrower."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1))]
    n = max(int(round(s[-1]/.01)), 8)
    at = np.arange(n)*s[-1]/n
    out = np.stack([np.interp(at, s, ring[:, i]) for i in (0, 1)], 1)
    fine, wide = (ndimage.gaussian_filter1d(out, min(q, s[-1]/12)/(s[-1]/n), axis=0, mode='wrap') for q in (BEND, POURED))
    share = ndimage.gaussian_filter1d(np.interp(at, s, hidden), POURED/(s[-1]/n), mode='wrap')[:, None]
    return fine+share*(wide-fine)


def to_the_rim(shape, road):
    """Sealer that stops just short of the edge of the pavement is carried on to it in its own direction: the drawn edge lies some centimetres beside the real one."""
    rim = road.boundary
    near = rim.buffer(RIM+.03)
    sh.prepare([rim, near])
    added = []
    for piece in sh.get_parts(shape):
        for end in sh.get_parts(piece.intersection(near)) if piece.intersects(near) else ():
            tip = sh.shortest_line(end, rim)
            first, to = np.asarray(tip.coords)
            x0, y0, x1, y1 = end.bounds
            if not 1e-3 < tip.length < RIM or np.hypot(x1-x0, y1-y0) > BROAD:
                continue
            head = sh.union_all([q for q in sh.get_parts(piece.intersection(sh.Point(first).buffer(OPENING))) if q.distance(sh.Point(first)) < 1e-3])
            way = first-np.asarray(head.centroid.coords)[0]
            way /= np.linalg.norm(way)
            towards = way @ (to-first)/tip.length
            if towards < .6:                                              # it runs along the edge
                continue
            front = head.intersection(sh.Point(first).buffer(.05))
            far = sh.affinity.translate(front, *(way*1.3*tip.length/towards))
            added.append(sh.union_all([front, far]).convex_hull)
    return sh.union_all([shape, *added]).intersection(road)


def not_broken(keep, cut):
    """keep, with the parts of cut without which the sealer on their two sides would not touch."""
    label, _ = ndimage.label(cut & ~keep, np.ones((3, 3)))
    keep = keep.copy()
    for i, box in enumerate(ndimage.find_objects(label), 1):
        box = tuple(slice(max(q.start-ROOM, 0), q.stop+ROOM) for q in box)
        own = label[box] == i
        part, _ = ndimage.label(keep[box], np.ones((3, 3)))
        if len(np.unique(part[(cv2.dilate(own.astype('u1'), disc(.02)) > 0) & (part > 0)])) > 1:
            keep[box] |= own
    return keep


def hiding(light, paint):
    """Where the edge of the sealer is hidden, 0 to 1: beside paint, or where the light changes too slowly for an edge."""
    steep = np.hypot(cv2.Sobel(light, cv2.CV_32F, 1, 0, scale=1/8), cv2.Sobel(light, cv2.CV_32F, 0, 1, scale=1/8))
    steep = cv2.GaussianBlur(cv2.dilate(steep, disc(.01)), (0, 0), 2.)
    return np.maximum(np.clip(2-2*steep/SHARP, 0, 1), cv2.GaussianBlur(cv2.dilate(paint.astype('u1'), disc(.04)).astype('f'), (0, 0), 2.))


def areas(field, hidden, corner):
    """Everything below 0 on a field as shapely polygons in MAP metres."""
    field, hidden = np.pad(field, 1, constant_values=1.), np.pad(hidden, 1)
    rings = [r for r in find_contours(field, 0) if len(r) > 8]
    if not rings:
        return sh.Polygon()
    rings = [smooth((r[:, ::-1]-.5)/R+corner, ndimage.map_coordinates(hidden, r.T, order=1)) for r in rings]
    out = sh.Polygon()
    shapes = sorted((sh.make_valid(sh.Polygon(r), method='structure', keep_collapsed=False) for r in rings), key=lambda q: -q.area)
    for q in shapes:                                                      # an outline inside another one is a hole, and so on
        if q.area > HOLE:
            out = out.symmetric_difference(q)
    return out


def tile(job):
    x, y = job
    n, corner = (TILE+2*EDGE)*R, np.array([x-EDGE, y-EDGE], float)
    here = sh.box(*corner, *(corner+TILE+2*EDGE))
    road = S['road'].intersection(here)
    july, november = (window(d, *corner, n) for d in ('fns', 'n24'))
    july[cv2.resize((traced.fineness('fns', *corner, n//2) < traced.COARSE).astype('u1'), (n, n), interpolation=cv2.INTER_NEAREST) > 0] = 0     # no sharp edges there
    if road.is_empty or not july.any():
        return job, None, None
    seen = november > 0
    paved = fill(road, *corner, n, R)
    concrete = paved & fill(S['concrete'].intersection(here), *corner, n, R)
    (a, painted), (b, _) = (beside(q, ((paved & ~concrete, ~concrete), (concrete, concrete))) for q in (july, november))
    if seen.any():
        b, seen = moved(b, a), cv2.erode(seen.astype('u1'), np.ones((9, 9))) > 0
    near = [q for q in S['tree'].query(here)]
    middle, twice = np.zeros((n, n), 'u1'), np.zeros((n, n), 'u1')
    for i in near:
        for picture in (middle, twice)[:1+(S['rows'][i][1]['seen'] == 'both')]:
            cv2.polylines(picture, [((np.asarray(S['lines'][i].coords)-corner)*R*16-8).round().astype(np.int32)], False, 1, 1, cv2.LINE_8, 4)
    a = shining(a, b, twice, seen)
    strand = cv2.morphologyEx(a, cv2.MORPH_OPEN, disc(SEAM))
    line = cv2.GaussianBlur(a-strand, (0, 0), .7)
    line *= (strand < STRAND) & ~painted
    label, _ = ndimage.label(line > .06, np.ones((3, 3)))
    reach = [0]+[np.hypot(q[0].stop-q[0].start, q[1].stop-q[1].start)/R for q in ndimage.find_objects(label)]
    line *= (np.array(reach) > APART)[label]                              # a short one is grain or a cut across the band
    a = cv2.GaussianBlur(a, (0, 0), 1.)+LIFT*line
    zone = fill(sh.union_all([S['zones'][i] for i in near]) if near else sh.Polygon(), *corner, n, R)
    # The edge lies half way between sealer and pavement. How dark the sealer is there, is read along the known lines.
    w = cv2.GaussianBlur(middle.astype('f'), (0, 0), .15*R)

    def along(light, r):
        """The darkest light within r metres, and the same as a mean along the known lines."""
        low = cv2.erode(light, disc(r))
        return low, np.where(w > 1e-4, cv2.GaussianBlur(low*middle, (0, 0), .15*R)/np.maximum(w, 1e-9), 1)
    paving = fill(road.buffer(.02), *corner, n, R)
    sealer, side = along(a, .03)[1], np.float32(1)
    for _ in range(2):                        # first against the pavement around, then against the pavement right beside the sealer
        edge = side*np.where(zone, np.clip((1+sealer/side)/2, DARK, WORN), DARK)
        mask = (a < edge) & paving
        side = close_by(a, mask)
    out = fill(S['drop'], *corner, n, R) if S['drop'].intersects(here) else np.zeros((n, n), bool)
    # What November does not show dark is a shadow, also where it lies across a known line. Only the line itself needs no proof, or a place that it does not show.
    low, known = along(cv2.GaussianBlur(b, (0, 0), 2.), .025)
    plain = np.median(low[seen & ~mask & (low < 1)][::50]) if seen.any() else 1.
    depth = np.where(w > 1e-4, plain-known, 0)
    dark = mean_on(mask, low < plain-np.maximum(.4*depth, FAINT), .03) > .5
    core = cv2.dilate(middle, disc(.04)) > 0
    # A traced line is sealer over 5 cm at least, also where it is worn. The light line between two strands stays open, but no line breaks a strand.
    thread = (cv2.dilate(middle, disc(.02)) > 0) & (cv2.GaussianBlur(a-LIFT*line, (0, 0), 2.) < TRACE) & (sealer < WORN) & paving
    mask = tidy(mask) | thread & (line < .1)
    keep = mask & ~out & (core | zone & (~seen | (depth < SHOWN) | dark) | dark & (darker(b, mask, seen) > BESIDE))
    cut = (a-LIFT*line < edge) & paving & ~keep                           # what only the lifted light line takes away
    label, _ = ndimage.label(cut, np.ones((3, 3)))
    reach = [0]+[np.hypot(q[0].stop-q[0].start, q[1].stop-q[1].start)/R for q in ndimage.find_objects(label)]
    keep = not_broken(keep, (thread | cut & (np.array(reach) < APART)[label]) & ~out)
    # Pieces: on a known line, or long and confirmed by November, but not a dark band along the rim of the pavement.
    label, count = ndimage.label(keep, np.ones((3, 3)))
    good = np.zeros(count+1, bool)
    rim = cv2.distanceTransform(paving.astype('u1'), cv2.DIST_L2, 5)/R
    for i, box in enumerate(ndimage.find_objects(label), 1):
        own = label[box] == i
        size = own.sum()/R**2
        if size > CRUMB:
            reach = np.hypot(box[0].stop-box[0].start, box[1].stop-box[1].start)/R
            good[i] = (own & core[box]).any() or (reach > LONG and size < .16*reach and np.median(rim[box][own]) > .12)
    keep = good[label]
    # The outline follows the light where that agrees with the mask, else the mask.
    soft, light = cv2.GaussianBlur(keep.astype('f'), (0, 0), 1.), a-edge
    field = np.where((light < 0) == keep, light, .1*(1-2*soft))
    shape = areas(field, hiding(a, painted), corner)
    shape = to_the_rim(sh.simplify(shape, CLOSE).intersection(road), road).intersection(sh.box(x, y, x+TILE, y+TILE))
    shape = sh.union_all([q for q in sh.get_parts(shape) if q.geom_type == 'Polygon' and q.area > CRUMB/4])
    # How light the sealer is: pixels at least 3 cm inside, where no light of the pavement beside is mixed in, on sunlit pavement.
    inner = (cv2.erode(keep.astype('u1'), disc(.03)) > 0) & (july > .85*a) & (july < 1.07*a)
    core = np.s_[EDGE*R:-EDGE*R, EDGE*R:-EDGE*R]
    cells = lambda q: cv2.resize(q[core].astype('f'), (TILE//CELL,)*2, interpolation=cv2.INTER_AREA)*(CELL*R)**2
    return job, shape, (cells(inner*a), cells(inner))


def prepare(opts):
    """The known sealed lines with the zone around each, what is dropped by hand, and the pavement."""
    from components.road.detail.crack.shapes import bare_edges, lines
    road, concrete, _ = traced.ground()
    hand = json.loads((ROOT/'layout/pavement_cracks.json').read_text())
    rows = [(line, row) for line, row in lines() if row['kind'] == 'sealed']
    traced.S['maps'] = opts.maps
    S.update(maps=opts.maps, road=road, concrete=concrete, rows=rows, lines=[sh.LineString(p[:, :2]) for p, _ in rows])
    S['zones'] = [q.buffer(ZONE+p[:, 2].mean()/2) for q, (p, _) in zip(S['lines'], rows)]
    S['tree'] = sh.STRtree(S['zones'])
    added = sh.union_all([sh.LineString([q[:2] for q in r['line']]) for r in hand['add'] if r['kind'] == 'sealed' and not r.get('as_strip')]).buffer(ZONE+.03)
    traces = [sh.LineString([q[:2] for q in r['line']]) for r in json.loads((ROOT/'layout/fitted/pavement_cracks.json').read_text())['lines'] if r['kind'] == 'sealed']
    S['drop'] = sh.union_all([bare_edges(traces), *(sh.Polygon(r['outline']) for r in hand['drop'])]).difference(added)


def left_over(shapes):
    """The parts of the known lines without an outline that only November shows, where the best July photo is too coarse, or on pavement that is no road, and the hand
    lines `as_strip`, where an outline cannot be read (paint, weeds): lists of (x, y, width)."""
    fine = np.load(S['maps']/'fns_fine.npy')
    drawn = sh.union_all([q for _, q in shapes]).buffer(.05)
    sh.prepare([drawn, S['road']])
    out = []
    for line, row in S['rows']:
        if row.get('below_paint'):
            continue
        p = traced.even(line[:, :2], .05)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1))]
        width = np.interp(np.linspace(0, s[-1], len(p)), s, line[:, 2])
        at = ((p-[X0, Y0])*len(fine)/(Y1-Y0)).astype(int).clip(0, np.array(fine.shape[::-1])-1)
        coarse = fine[at[:, 1], at[:, 0]] < COARSE
        need = np.ones(len(p), bool) if row.get('as_strip') else traced.merged(((row['seen'] == 'November') | coarse | ~sh.contains_xy(S['road'], *p.T)) & ~sh.contains_xy(drawn, *p.T), 5)
        out += [np.c_[p, width][max(u-2, 0):v+2] for u, v, flag in traced.spans(need) if flag and v-u > 4]        # it reaches into the outlines
    return out


def write(opts, shapes):
    strips = [traced.fewer(p, .01).round(3).tolist() for p in left_over(shapes)]
    pieces = [q for _, shape in shapes for q in sh.get_parts(sh.set_precision(shape, .001)) if q.geom_type == 'Polygon']        # plain rounding lets thin necks cross themselves
    rows = [[np.asarray(r.coords)[:-1].round(3).tolist() for r in (q.exterior, *q.interiors)] for q in pieces]
    dump = lambda q: json.dumps(q, separators=(',', ':'))
    opts.output.write_text(dump({'frame': 'MAP metres. outlines: outer ring and holes of every piece of sealer; strips: x, y, width where the July photos are too coarse',
                                 'source': __doc__.split('\n')[0]+' scripts/measure/pavement_sealer.py'})[:-1]
                           + ',\n"outlines": [\n'+',\n'.join(map(dump, rows))+'],\n"strips": [\n'+',\n'.join(map(dump, strips))+']}\n')
    size = sum(np.linalg.norm(np.diff(np.array(p)[:, :2], axis=0), axis=1).sum() for p in strips)
    print(f'{len(rows)} outlines, {sum(q.area for _, q in shapes):.1f} m2, {sum(len(r) for q in rows for r in q)} points; {len(strips)} strips, {size:.0f} m;',
          f'{opts.output.stat().st_size/1e6:.2f} MB')


def tones(cells, path):
    """How light the sealer is at every place, as a share of its mean, in cells of CELL metres: a small picture, north up. ASPHALT and GLOSS turn the light
    of a photo into a base colour: the sun's reflection adds the same to both."""
    size = (Y1-Y0)//CELL+1, (X1-X0)//CELL+1
    total, mass = np.zeros(size, 'f'), np.zeros(size, 'f')
    for (x, y), pair in cells:
        for whole, part in zip((total, mass), pair):
            place = whole[(y-Y0)//CELL:, (x-X0)//CELL:][:TILE//CELL, :TILE//CELL]
            place += part[:place.shape[0], :place.shape[1]]
    colour = lambda light: np.maximum(light*(ASPHALT+GLOSS)-GLOSS, .01)
    mean = total.sum()/mass.sum()
    near, wide = ((cv2.GaussianBlur(total, (0, 0), q)+w*mean)/(cv2.GaussianBlur(mass, (0, 0), q)+w) for q, w in ((.8, 200.), (4., 20.)))
    share = colour(np.where(mass > 200, near, wide))
    flat = (share*mass).sum()/mass.sum()
    lit = (total/np.maximum(mass, 1))[mass > 200]
    print(f'light of the sealer as a share of the asphalt: {mean:.3f}, places from {np.percentile(lit, 10):.2f} to {np.percentile(lit, 90):.2f}; base colour {flat:.4f}')
    assert cv2.imwrite(str(path), np.clip(share/flat*100, 30, 220).round().astype('u1')[::-1]), path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--maps', type=Path, required=True)
    ap.add_argument('--jobs', type=int, default=3)
    ap.add_argument('--at', type=float, nargs='*', help='only the tiles that hold these points: x y x y ...')
    ap.add_argument('--output', type=Path, default=ROOT/'layout/fitted/pavement_sealer.json')
    opts = ap.parse_args()
    prepare(opts)
    jobs = [(x, y) for y in range(Y0, Y1, TILE) for x in range(X0, X1, TILE) if S['road'].intersects(sh.box(x, y, x+TILE, y+TILE))]
    if opts.at:
        jobs = [j for j in jobs if any(j == (int((x-X0)//TILE*TILE+X0), int((y-Y0)//TILE*TILE+Y0)) for x, y in np.reshape(opts.at, (-1, 2)))]
    shapes, cells = [], []
    if opts.at:
        first = np.array([X0, Y0])
        for rings in json.loads(opts.output.read_text())['outlines']:
            q = sh.make_valid(sh.Polygon(rings[0], rings[1:]), method='structure', keep_collapsed=False)
            home = tuple((np.asarray(q.representative_point().coords)[0]-first)//TILE*TILE+first)
            if home not in jobs:
                shapes.append((home, q))
    with ProcessPoolExecutor(opts.jobs, mp_context=get_context('fork')) as pool:
        for job, shape, light in pool.map(tile, jobs):
            if light:
                cells.append((job, light))
            if shape is not None and not shape.is_empty:
                shapes.append((job, shape))
                print(job, f'{shape.area:.1f} m2, {sh.get_num_coordinates(shape)} points', flush=True)
    write(opts, shapes)
    if not opts.at:
        tones(cells, opts.output.with_name(opts.output.stem+'_tone.png'))


if __name__ == '__main__':
    main()
