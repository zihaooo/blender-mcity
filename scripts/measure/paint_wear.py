"""How much paint is left on every marking, read from single July photos and packed into one picture of masks.

  photos   unrolls every stroke of components/roads/marking/model.py along its centreline from the closest July photos, relative to the
           pavement beside it. Strokes that July does not show in full are read in November too. The result stays in the folder
           work/paint_wear.
  pack     turns it into coverage (0 bare, 1 full paint) and writes layout/fitted/paint_wear.png and .json, read by
           components/roads/marking/wear.py.

Shade and exposure cancel, because each pixel is divided by the pavement within about 15 cm in the same photo.
The big M of the roundabout has no mask: its paint is whole.
"""
import argparse
import csv
import functools
import itertools
import json
from pathlib import Path
import sys

import cv2
import numpy as np
from scipy.ndimage import distance_transform_edt, map_coordinates
import shapely as sh

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT), str(ROOT/'scripts/measure')]
from edge_ortho import hoods, july_views, november_views, project   # noqa: E402
from mcity import DRIVE, n24   # noqa: E402

STEP = .0125                    # pixels of the unrolled strips, metres
MARGIN = .36                    # pavement read beside a stroke
CHUNK, FADE = 2.4, .3           # every piece of this length takes its own photos
SYMBOL = 1.6                    # the same for words and symbols, which are too wide for one close photo
SHIFT = 10                      # a photo may be moved by this many pixels to meet the outline
CLEAR = .12                     # contrast from which on a photo shows the paint clearly enough to place it
REACH, PHOTOS, TRIES = 11., 6, 14 # metres; photos for one piece; more than so many are tried only while none shows the whole piece
COLOURS = dict(white='ebe6e1', yellow='deab71', yellow_bright='f0c757', yellow_deep='e29c42', blue_paint='8fd1e8', black_paint='433e40',
               asphalt='7b716a', concrete='9a9286', gutter='9a9286', blue='252938')       # as in the scene; wear.py compares the paints
GLARE = .01                     # colourless light that paint and pavement reflect besides their colour, from sound lines in 23 renders of the scene
EDGE_BLUR = 1.6                 # a photo blurs the edge of a stroke by about this many pixels of a strip
PALE, THIN = 9, (.25, .5)       # paint that is paler over a spot of more than so many pixels is thin there, down to this part of the best:
                                # the lower one where the pavement beside it is even enough to tell
BORDER = 2.2, 3.                # pixels: tears less deep than this at the edge of narrow and wide strokes are blur of the photos
CLOSED = .70, .88               # where this much paint is left around a pixel, its small holes are noise and get closed
LIGHTS, LIGHT_TRIES, CLIPPED = 8, 40, .1       # photos for the brightness of a piece, how many are tried, and the share of overexposed pixels that a photo may have
SHADE = .20, .25, .46           # light in a small shadow against the sun, red, green, blue: read on the stop line at (78.9, 181.5)
FAR, HEIGHTS = 1., np.arange(-3, 4)*.02      # below this many pixels per cm the height of the ground is searched as well
WHOLE = json.loads((ROOT/'layout/markings.json').read_text())['wear']['whole']       # strokes without wear, seen by eye
WIDE = 4096                     # pixels of the packed picture
EDGE, LAP = .03, 1.6            # kept around a stroke; common part of two rows of a long line, longer than any paint triangle
KINDS = ('blue', 'gutter', 'concrete', 'asphalt')
# Contrast that counts as bare and as full paint, as parts of the best paint nearby: the grain of the asphalt is not paint, small dirt is not wear.
# Fitted to 27 markings judged by eye. Bright paint swells in the July photos, most of all on light concrete, and hides small holes: the higher
# limits there make up for it, so that both drives give the same share where they show the same paint.
LIMITS = dict(n24=dict.fromkeys(KINDS, (.12, .72)), fns=dict(blue=(.15, .75), gutter=(.25, .65), concrete=(.25, .65), asphalt=(.15, .75)))
GAP, SAME = .02, .15            # November fills a larger gap than this when its share differs less than SAME from July where both show the paint
ABOUT = ('Written by scripts/measure/paint_wear.py. strokes: left = share of the paint that is left in July 2026; photo = the closest one; sure = good '
         '(three photos or more along all of it, at least 1.5 pixels per cm), fair or low; film = light of this paint against whole paint of the colour in colours, both against the '
         'bare pavement; light = part of the stroke where a photo that is not overexposed gives it; november = share of the stroke that only November '
         'shows; invented = share that no photo shows, filled with the usual wear. pieces: where a stroke lies in paint_wear.png. line: its centreline in MAP metres; start: metres along and to the '
         'left of it at the centre of the first pixel; step: metres per pixel; box: column, row, width, height, from the top left corner.')


def kinds():
    """Pavement that belongs together: asphalt, concrete, gutter, the blue disk. What is not pavement is in none of them."""
    from mcity.layout import surfaces
    base = surfaces()
    off = sh.union_all([v for k, v in base.items() if k.startswith('sidewalk') or k in ('curb', 'curb_drop', 'curb_path', 'island')])
    named = dict(blue=['roundabout_blue'], gutter=['curb_gutter', 'segment_apron', 'segment_driveway', 'segment_paver'],
                 concrete=['highway_concrete', 'segment_concrete', 'roundabout_apron', 'pad_concrete', 'bridge'])
    out = {}
    for k, v in named.items():
        out[k] = sh.union_all([base[n] for n in v]).difference(sh.union_all([off, *out.values()]))
    out['asphalt'] = base['segment'].difference(sh.union_all([off, *out.values()]))
    return out


def strip(axis, width, shape):
    """The grid of a stroke: metres along s and across t (to the left), and the MAP position of every pixel. Trimmed to the shape."""
    ends = sh.line_locate_point(axis, sh.points(sh.get_coordinates(shape)))
    s0, s1 = (ends.min(), ends.max()) if axis.length > 1.01*width and len(axis.coords) == 2 else (0., axis.length)
    ns, nt = (int(np.ceil((v+2*MARGIN)/STEP)) for v in (s1-s0, width))
    s, t = (s0+s1)/2+(np.arange(ns)-(ns-1)/2)*STEP, (np.arange(nt)-(nt-1)/2)*STEP
    return s, t, place(axis, s, t)


def place(axis, s, t):
    """MAP positions (s, t, 2) of a grid beside a line."""
    inside = np.clip(s, 0, axis.length)
    point, a, b = (sh.get_coordinates(sh.line_interpolate_point(axis, np.clip(v, 0, axis.length))) for v in (inside, inside-.25, inside+.25))
    way = (b-a)/np.linalg.norm(b-a, axis=1, keepdims=True)
    point = point+way*(s-inside)[:, None]
    return point[:, None]+t[None, :, None]*np.c_[-way[:, 1], way[:, 0]][:, None]


def symbol(shape):
    """Is this strip of (along, across) pixels a word or symbol and not a stripe?"""
    return shape[1]*STEP-2*MARGIN > 1.5


def cuts_of(shape):
    """Where a strip is cut along and across, in pixels. Every piece takes its own photos."""
    size = SYMBOL if symbol(shape) else CHUNK
    return [np.linspace(0, n, max(1, round(n*STEP/size))+1).round().astype(int) for n in shape]


class Photos:
    def __init__(self, drive):
        self.drive = drive
        self.views, self.lens = (july_views if drive == 'fns' else november_views)(.3)
        self.stamps = np.array([int(r['stamp_ns']) for r in n24.frames()])
        with (DRIVE/'index/frames.csv').open() as f:
            self.instant = {(r['chunk'], int(r['t'])): g for g, r in enumerate(csv.DictReader(f))}
        self.at = np.array([v['pose'][:3, 3] for v in self.views])
        self.axis = np.array([v['pose'][:3, 2] for v in self.views])
        self.hood = hoods(self.views)
        self.image = functools.lru_cache(60)(lambda i: cv2.imread(self.views[i]['file']))

    def label(self, i):
        """Name of a photo as in the layout files, such as 'fns g04137 cam2'."""
        path, cam = Path(self.views[i]['file']), self.views[i]['cam']
        if self.drive == 'n24':
            return f'n24 g{int(np.abs(self.stamps-int(path.stem)).argmin()):05d} cam{cam}'
        return f"fns g{self.instant[path.parts[-6], int(path.stem.split('_')[0])]:05d} cam{cam}"

    def near(self, xyz, way):
        """Numbers of the photos that show this ground point largest, and pixels per centimetre in the worse direction."""
        d = xyz-self.at
        far = np.linalg.norm(d[:, :2], axis=1)
        out = []
        for i in np.flatnonzero((far < REACH) & (far > 1.2) & ((d*self.axis).sum(1) > .8)):
            v = self.views[i]
            uv, z = project(xyz+np.array([[0, 0, 0], [*way*.05, 0], [-way[1]*.05, way[0]*.05, 0]]), v['pose'], *self.lens[v['cam']])
            if not (20 < uv[0, 0] < 1900 and 20 < uv[0, 1] < 1180) or z.min() < .8:
                continue
            if self.hood[v['cam']] is not None and self.hood[v['cam']][int(uv[0, 1]), int(uv[0, 0])]:
                continue
            out.append((np.linalg.svd(uv[1:]-uv[0], compute_uv=False)[1]/5, i))
        return sorted(out, reverse=True)

    def read(self, i, xyz):
        """Linear colour RGB of these points and whether the photo shows them."""
        v = self.views[i]
        uv, z = project(xyz.reshape(-1, 3), v['pose'], *self.lens[v['cam']])
        ok = (uv > 3).all(1) & (uv[:, 0] < 1916) & (uv[:, 1] < 1196) & (z > .5)
        hood = self.hood[v['cam']]
        if hood is not None:
            ok[ok] = hood[np.rint(uv[ok, 1]).astype(int), np.rint(uv[ok, 0]).astype(int)] == 0
        if ok.mean() < .3:
            return None, None
        grid = uv.reshape(*xyz.shape[:2], 2).astype('f')
        c = cv2.remap(self.image(i), grid, None, cv2.INTER_LINEAR).astype('f')[..., ::-1]/255
        return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4), ok.reshape(xyz.shape[:2])


GREY = np.array([.2126, .7152, .0722])
SIGN = dict(white=(.42, .42, .16), yellow=(.9, .4, -1.), blue_paint=(-.5, .5, .8), black_paint=(-.5, -.5, -.2))


def contrast(ratio, colour):
    """How far a pixel stands out from its pavement in the direction of this paint: 0 bare, about 1 to 3 full."""
    return ratio @ np.array(SIGN[colour], 'f')-sum(SIGN[colour])


def beside(colour, kind, bare):
    """The colour of the bare pavement of the same kind around every pixel. kind: number per pixel, bare: pixels without paint.
    Read across the stroke, not along it, so that paint in a shadow is compared with pavement in the same shadow."""
    grey = np.log(np.maximum(colour @ np.array([.3, .5, .2], 'f'), 1e-4))

    def mean(values, use, along, across):
        def blur(v):
            return cv2.GaussianBlur(v, (0, 0), sigmaX=across/STEP, sigmaY=along/STEP)
        n = blur(use.astype('f'))
        return blur(values*(use if values.ndim == 2 else use[..., None]))/np.maximum(n if values.ndim == 2 else n[..., None], 1e-6), n
    out = np.zeros_like(colour)
    for k in np.unique(kind[kind >= 0]):
        use = bare & (kind == k)
        if use.sum() < 60:
            continue
        level = np.full_like(colour, np.nan)
        usual, near = mean(grey, use, .06, .3)
        use &= (np.abs(grey-usual) < .5) | (near < .02)                    # without cracks, joints and stains
        for along, across in ((.03, .3), (.15, .4), (.6, .8)):             # the narrowest one that finds pavement
            value, near = mean(colour, use, along, across)
            empty = np.isnan(level[..., 0]) & (near > .04)
            level[empty] = value[empty]
        level[np.isnan(level[..., 0])] = np.median(colour[use], 0)
        out[kind == k] = level[kind == k]
    return out


def shift(sign, inside, free):
    """How far (s, t in pixels) the paint lies from the outline, how clearly, and the contrast there. free: may move along s as well."""
    ring = cv2.dilate(inside.astype('u1'), np.ones((13, 13), 'u1')) > 0
    ring &= cv2.dilate(inside.astype('u1'), np.ones((3, 3), 'u1')) == 0
    q = SHIFT
    core = (slice(q, -q),)*2
    a, b = inside[core].astype('f'), ring[core].astype('f')
    if a.sum() < 20 or b.sum() < 20:
        return 0., 0., 0., 0.
    e = cv2.matchTemplate(sign.astype('f'), a/a.sum()-b/b.sum(), cv2.TM_CCORR)      # (2q+1, 2q+1): shifts along s, t
    if not free:
        e = np.repeat(e[q:q+1], 2*q+1, 0)
    m = np.arange(-q, q+1)**2*.005                                         # the outlines are right within some centimetres
    f = e-m[:, None]-m[None]
    i, j = np.unravel_index(f.argmax(), f.shape)
    fine = []
    for v, k in ((f[:, j], i), (f[i], j)):
        d = 0.
        if 0 < k < 2*q and v[k-1]+v[k+1] < 2*v[k]:
            d = .5*(v[k-1]-v[k+1])/(v[k-1]-2*v[k]+v[k+1])
        fine.append(k-q+d)
    return fine[0] if free else 0., fine[1], float(e[i, j]-np.median(e)), float(e[i, j])


class Piece:
    """A piece of a stroke: MAP points of its pixels, which are painted (inside), which kind of pavement they show, which are bare."""

    def __init__(self, xyz, inside, kind, bare, colour):
        self.xyz, self.inside, self.kind, self.bare, self.colour = xyz, inside, kind, bare, colour

    def seen(self, photos, v, dz=0.):
        """What photo v shows: colour against the pavement (nan where hidden), contrast of the paint, share of clipped pixels, colour of the
        pavement. None: too little."""
        c, seen = photos.read(v, self.xyz+[0, 0, dz])
        if c is None or seen[self.inside].mean() < .98:
            return None
        level = beside(c, self.kind, self.bare & seen)
        ratio = np.where(level > 1e-3, c/np.maximum(level, 1e-3), 1.).astype('f')
        ratio[~seen] = np.nan
        value = cv2.GaussianBlur(contrast(np.nan_to_num(ratio, nan=1.), self.colour).astype('f'), (3, 3), 0)
        return ratio, np.clip(value, -.5, 3), float((c[self.inside][:, 1] > .955).mean()), np.median(level[self.inside], 0)

    def height(self, photos, views):
        """How much higher the ground lies than the scene has it: there the photos from different sides show the same picture."""
        views = list(itertools.islice((v for v in views if self.seen(photos, v)), PHOTOS))
        if not views:
            return 0.

        def agree(dz):
            values = [r[1] for r in (self.seen(photos, v, dz) for v in views) if r]
            if not values:
                return -9.
            mean = np.mean(values, 0)
            return mean.std()+.3*(mean[self.inside].mean()-mean[~self.inside].mean())-abs(dz)
        return float(max(HEIGHTS, key=agree))


def brightness(photos, piece, near, dz, free):
    """Mean light of the painted area against its pavement in the closest photos: rows of red, green, blue and the share that is overexposed.
    Ends when enough photos are not."""
    core = cv2.erode(piece.inside.astype('u1'), np.ones((5, 5), 'u1')) > 0
    if core.sum() < .2*piece.inside.sum():
        core = piece.inside
    rows = []
    for size, v in near[:LIGHT_TRIES]:
        r = piece.seen(photos, v, dz) if size > .6 or not rows else None
        if r is None:
            continue
        ratio, value, clip, _ = r
        if piece.colour == 'white':
            ratio = sunlit(ratio)
        ds, dt, clear, _ = shift(value, piece.inside, free)
        moved = np.roll(core, (round(ds), round(dt)), (0, 1)) if clear > CLEAR else core
        light = np.nanmean(ratio[moved], 0)
        if np.isfinite(light).all():
            rows.append([round(float(v), 3) for v in (*light, clip)])
        if sum(r[3] < CLIPPED for r in rows) == LIGHTS:
            break
    return rows


def middle_of(values, weights):
    """Median with weights."""
    order = np.argsort(values)
    total = np.cumsum(weights[order])
    return values[order][np.searchsorted(total, total[-1]/2)]


def stroke(photos, ground, kind_of, all_paint, colour, axis, width, shape):
    """The unrolled stroke: colour against the pavement as the middle of its closest photos, where it was seen, and notes on each piece."""
    s, t, xy = strip(axis, width, shape)
    z = ground(xy.reshape(-1, 2)).reshape(xy.shape[:2])
    xyz = np.dstack([xy, z])
    x, y = xy[..., 0].ravel(), xy[..., 1].ravel()
    box = sh.box(x.min(), y.min(), x.max(), y.max())
    inside = sh.contains_xy(shape, x, y).reshape(xy.shape[:2])
    kind = np.full(len(x), -1)
    for n, area in enumerate(kind_of.values()):
        area = area.intersection(box)
        if not area.is_empty:
            sh.prepare(area)
            kind[sh.contains_xy(area, x, y)] = n
    kind = kind.reshape(inside.shape)
    painted = all_paint.intersection(box).buffer(.03)
    sh.prepare(painted)
    bare = ~sh.contains_xy(painted, x, y).reshape(inside.shape) & (kind >= 0)
    half = int(FADE/2/STEP)
    cuts = cuts_of(inside.shape)
    free = len(cuts[0]) <= 4 or width > .5
    found = []
    for a0, a1 in zip(cuts[0], cuts[0][1:]):
        for b0, b1 in zip(cuts[1], cuts[1][1:]):
            part = slice(max(a0-half, 0), a1+half), slice(max(b0-half, 0), b1+half)
            if not inside[part].any():
                continue
            i, j = (np.array(v).astype(int) for v in (np.nonzero(inside[part])))
            mid = xyz[part][int(np.median(i)), int(np.median(j))]
            way = xy[min(part[0].stop, len(s))-1, 0]-xy[part[0].start, 0]
            rows = []
            near = photos.near(mid, way/np.linalg.norm(way))
            piece = Piece(xyz[part], inside[part], kind[part], bare[part], colour)
            dz = piece.height(photos, [v for _, v in near]) if near and near[0][0] < FAR else 0.
            for n, (size, v) in enumerate(near):
                if n >= TRIES and rows:
                    break
                r = piece.seen(photos, v, dz)
                if r is None:
                    continue
                ratio, value, clip, pavement = r
                rows.append(dict(view=v, size=size, clip=clip, pavement=pavement, dz=dz, ratio=ratio, move=shift(value, piece.inside, free)))
                if len(rows) == PHOTOS:
                    break
            found.append((part, rows, brightness(photos, piece, near, dz, free) if rows else []))
    good = np.array([r['move'][:3] for _, rows, _ in found for r in rows if r['move'][2] > CLEAR])
    usual = np.array([middle_of(good[:, k], good[:, 2]) for k in (0, 1)]) if len(good) else np.zeros(2)
    middle, mass = np.zeros((*inside.shape, 3), 'f'), np.zeros(inside.shape, 'f')
    notes = []
    for part, rows, light in found:
        if not rows:
            notes.append(dict(at=xy[part].mean((0, 1)).round(2).tolist(), photos=0))
            continue
        moved = []
        fits = [r for r in rows if r['move'][2] <= CLEAR or abs(np.subtract(r['move'][:2], usual)).max() < 5]
        rows = fits if len(fits) > 1 else rows                             # a photo that shows clear paint elsewhere shows something else
        for r in rows:
            ds, dt = r['move'][:2] if r['move'][2] > CLEAR else usual
            moved.append(cv2.warpAffine(r['ratio'], np.array([[1, 0, -dt], [0, 1, -ds]], 'f'), r['ratio'].shape[1::-1], borderMode=cv2.BORDER_REPLICATE))
        order = sorted(range(len(rows)), key=lambda k: -rows[k]['size']*(1-min(.8, 3*rows[k]['clip'])))
        moved = np.array(moved)
        none = np.isnan(moved).all(0)
        moved[0][none] = 1.
        usual_colour = np.nanmedian(moved, 0)
        w = np.ones(inside[part].shape, 'f')
        for ax, n in enumerate(w.shape):
            edge = np.minimum(np.arange(n)+1, np.arange(n)[::-1]+1)/(2*half)
            w *= np.clip(edge, .002, 1).reshape((-1, 1) if ax == 0 else (1, -1))
        w[none.any(2)] = 0
        middle[part] += usual_colour*w[..., None]
        mass[part] += w
        r = rows[order[0]]
        notes.append(dict(at=xy[part].mean((0, 1)).round(2).tolist(), part=[int(v) for cut in part for v in (cut.start, cut.stop)], photos=len(rows), view=photos.label(r['view']),
                          size=round(r['size'], 2), clip=round(r['clip'], 2), dz=r['dz'],
                          light=light, pavement=np.median([q['pavement'] for q in rows], 0).round(3).tolist(),
                          move=[[round(float(v)*100*STEP, 1) for v in q['move'][:2]]+[round(q['move'][2], 2)] for q in rows]))
    seen = mass > 0
    middle[seen] /= mass[seen][:, None]
    return dict(s=s, t=t, inside=inside, kind=kind.astype('i1'), seen=seen, ratio=middle.astype('f2'), notes=notes)


def file(folder, name, drive):
    return folder/f"{name.replace('/', '_')}_{drive}.npz"


def group(name):
    """Strokes painted together: the bars of a crosswalk, the dashes of a line."""
    return name.rsplit('/', 1)[0] if name.count('/') == 2 else name


def gap(path):
    """Share of the stroke that this drive does not show."""
    with np.load(path) as d:
        return 1-float(d['seen'][d['inside']].mean())


def outline(shape):
    return np.round(sh.get_coordinates(shape), 3)


def current(path, shape):
    """Was this stroke read, and with the outline that it has now?"""
    if not path.exists():
        return False
    with np.load(path) as d:
        return np.array_equal(d['outline'], outline(shape))


def photos(opts):
    from components.roads.marking.model import strokes
    from mcity.ground import surface
    cv2.setNumThreads(1)
    opts.work.mkdir(parents=True, exist_ok=True)
    every = [r for r in strokes() if r[1] in SIGN]
    paint = sh.union_all([r[4] for r in strokes()])
    grid = np.arange(-60, 211), np.arange(-50, 381)
    z = surface()(np.stack(np.meshgrid(*grid), 2)).astype('f')

    def ground(p):
        return map_coordinates(z, [p[:, 1]-grid[1][0], p[:, 0]-grid[0][0]], order=1)
    areas = kinds()
    rows = sorted((r for r in every if not opts.only or r[0].startswith(tuple(opts.only))), key=lambda r: (int(r[4].centroid.y//25), r[4].centroid.x))
    part, parts = opts.part
    for drive in ('fns', 'n24'):
        if drive == 'n24':
            if not all(current(file(opts.work, r[0], 'fns'), r[4]) for r in rows):
                print('July is not complete yet: run this step again for November')
                return
            open_rows = {group(r[0]) for r in rows if gap(file(opts.work, r[0], 'fns')) > GAP}
            rows = [r for r in rows if group(r[0]) in open_rows]
        todo = [r for r in rows if not current(file(opts.work, r[0], drive), r[4])]
        todo = todo[len(todo)*(part-1)//parts:len(todo)*part//parts]
        print(drive, len(rows), 'strokes,', len(todo), 'to read', flush=True)
        if not todo:
            continue
        views = Photos(drive)
        for n, (name, *row) in enumerate(todo, 1):
            r = stroke(views, ground, areas, paint, *row)
            path = file(opts.work, name, drive)
            half = path.with_name('half_'+path.name)                      # so that a stopped run leaves no broken file
            np.savez_compressed(half, notes=json.dumps(r.pop('notes')), outline=outline(row[3]), **r)
            half.rename(path)
            if n % 25 == 0:
                print(n, flush=True)


def sunlit(ratio):
    """Takes small shadows out of white paint. Pavement beside it lies in the sun there, so shaded paint reads as dark as bare asphalt.
    But the light of the sky is blue: the colour tells how much sun a point gets."""
    shade = np.array(SHADE, 'f')
    blue = ratio[..., 2]/np.maximum(ratio[..., 0], .05)
    q = np.maximum(blue/1.12, 1.01)                                        # white paint is a little bluer than asphalt in the same light
    sun = np.clip((shade[2]-q*shade[0])/(q*(1-shade[0])-(1-shade[2])), 0, .6)[..., None]
    sure = np.clip((blue-1.45)/.25, 0, 1)*np.clip((1.9-ratio.mean(-1))/.3, 0, 1)
    sure = cv2.GaussianBlur(sure.astype('f'), (0, 0), 1.)[..., None]
    return ratio*(1-sure)+ratio/(sun+(1-sun)*shade)*sure


def linear(name):
    v = np.array([int(COLOURS[name][k:k+2], 16)/255 for k in (0, 2, 4)])
    return np.where(v <= .04045, v/12.92, ((v+.055)/1.055)**2.4)


def whole(paint, kind):
    """Light of whole paint against its pavement, as a photo shows it."""
    return float((GREY @ linear(paint)+GLARE)/(GREY @ linear(KINDS[kind])+GLARE))


def middle_light(rows):
    """Median light of a piece over its photos. An overexposed photo only tells that the paint is brighter than it shows (Kaplan-Meier).
    Returns the light and whether it is known; else it is the lower limit."""
    rows = np.array(rows).reshape(-1, 4)
    light, open_ = rows[:, :3] @ GREY, rows[:, 3] >= CLIPPED
    order = np.lexsort((open_, light))
    left = 1.
    for n, k in enumerate(order):
        if not open_[k]:
            left *= 1-1/(len(order)-n)
            if left <= .5:
                return float(light[k]), True
    return float(light.max()) if len(light) else 0., False


def load(folder, name, colour, drive='fns'):
    """One stroke of one drive. top: the contrast of its best paint, or None where too little of it was seen."""
    path = file(folder, name, drive)
    if not path.exists():
        return None
    with np.load(path) as d:
        r = {k: d[k] for k in d}
    ratio = r['ratio'].astype('f')
    # The photo spreads the light of the paint over its edge; inside the stroke that is made good.
    soft = cv2.GaussianBlur(r['inside'].astype('f'), (0, 0), EDGE_BLUR)
    r['value'] = contrast(sunlit(ratio) if colour == 'white' else ratio, colour)/np.where(r['inside'], np.maximum(soft, .5), 1)
    on = r['inside'] & r['seen'] & (r['kind'] >= 0)
    r['ground'] = int(np.bincount(r['kind'][on]).argmax()) if on.any() else KINDS.index('asphalt')
    r['top'] = float(np.percentile(cv2.GaussianBlur(r['value'], (0, 0), 1.2)[on], 92)) if on.sum() > 100 else None
    r['notes'] = json.loads(str(r['notes']))
    return r


def full(rows):
    """Contrast of full paint: what the best quarter of the strokes reaches for each colour on each pavement, and what half of the strokes
    of each group reach.
    A group that is dull all over keeps its own level, down to half of the usual one: the photo was brighter there or the paint is dirty."""
    tops = {}
    for (name, colour, *_), r in rows:
        if r['top'] is not None:
            tops.setdefault((colour, r['ground']), []).append(r['top'])
            tops.setdefault((group(name), r['ground']), []).append(r['top'])
    level = {k: float(np.percentile(v, 75 if k[0] in SIGN else 50)) for k, v in tops.items()}
    for (name, colour, *_), r in rows:
        usual = level.get((colour, r['ground']), level[colour, KINDS.index('asphalt')])
        r['full'] = float(np.clip(level.get((group(name), r['ground']), usual), .5*usual, 1.2*usual))
    return {k: v for k, v in level.items() if k[0] in SIGN}


def chunks(shape):
    """Parts of a strip that are judged on their own, as slices, and their middles in pixels."""
    if symbol(shape):
        rows, columns = cuts_of(shape)
        return [(slice(*i), slice(*j)) for i in zip(rows, rows[1:]) for j in zip(columns, columns[1:])]
    n = shape[0]
    half = .75*CHUNK/STEP
    return [(slice(int(max(m-half, 0)), int(m+half)), slice(None)) for m in middles(n)]


def middles(n):
    return np.linspace(0, n, max(1, round(n*STEP/CHUNK))*2+1)[1::2]


def spread(values, parts, shape):
    """One value per part, as a field without steps."""
    if not symbol(shape):
        return np.interp(np.arange(shape[0]), middles(shape[0]), values)[:, None]*np.ones((1, shape[1]))
    out = np.empty(shape, 'f')
    for part, v in zip(parts, values):
        out[part] = v
    return cv2.blur(out, (round(FADE/STEP),)*2)


def share(r, drive):
    """Shape of the paint that is left, 0 to 1 at each pixel, and how strong the paint is there against the best within some metres.
    Paint that is paler over more than a few centimetres is thin there, not chipped."""
    on, level = r['inside'] & r['seen'], r['full']
    value = cv2.GaussianBlur(r['value'], (0, 0), 1.2)
    parts = chunks(value.shape)
    low = .35 if symbol(value.shape) else .65       # the pieces of a symbol come from other photos
    best = [np.clip(np.percentile(value[p][on[p]], 92), low*level, 1.2*level) if on[p].sum() > 100 else level for p in parts]
    bare, full_ = np.array([LIMITS[drive][k] for k in KINDS])[r['kind']].transpose(2, 0, 1)
    best = spread(best, parts, value.shape).astype('f')
    near = cv2.dilate(np.where(on, value, 0).astype('f'), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (PALE, PALE)))
    beside_it = value[(cv2.dilate(r['inside'].astype('u1'), np.ones((25, 25), 'u1')) > 0) & ~(cv2.dilate(r['inside'].astype('u1'), np.ones((7, 7), 'u1')) > 0) & r['seen'] & (r['kind'] >= 0)]
    noise = 1.48*np.median(np.abs(beside_it-np.median(beside_it))) if len(beside_it) > 100 else np.inf
    near = np.clip(cv2.GaussianBlur(near, (0, 0), PALE/2), np.clip(3*noise, THIN[0]*best, THIN[1]*best), best)
    left = np.clip((r['value']/near-bare)/(full_-bare), 0, 1).astype('f')
    # Beside a crack the pavement is dark and the paint seems brighter: more than the usual level does not count.
    usual = spread([np.percentile(near[p][on[p]], 60) if on[p].sum() > 100 else level for p in parts], parts, value.shape)
    strong = np.clip(near/usual, THIN[0], 1)
    # Grain of the photo looks like chips. A small hole within closed paint is grain, a crumb on bare ground too.
    inside = r['inside'].astype('f')
    around = cv2.GaussianBlur(left*inside, (0, 0), 2.4)/np.maximum(cv2.GaussianBlur(inside, (0, 0), 2.4), .05)
    closed = np.clip((around-CLOSED[0])/(CLOSED[1]-CLOSED[0]), 0, 1)
    left = left+(1-left)*closed*closed*(3-2*closed)
    # The outline is a clean cut. A tear that is not deeper than BORDER takes the paint behind it.
    depth, border = distance_transform_edt(r['inside']), BORDER[int(r['inside'].sum(1).max()*STEP > .2)]
    if (depth > border).any():
        i, j = distance_transform_edt(depth <= border, return_distances=False, return_indices=True)
        left = np.where(r['inside'] & (depth <= border), np.maximum(left, left[i, j]), left)
    return left, strong


def film(r, left, strong, paints, usual):
    """How much of the light of whole paint the paint that is left has, 0 to 1: old paint is thin and dirty all over. So the mean light of
    every piece is the one of its photos. paints: name of the paint at a place; usual: film where no photo is dark enough to tell.
    Returns the film and the share of the pieces whose light is known."""
    known = []
    for note in r['notes']:
        if note.get('light'):
            a0, a1, b0, b1 = note['part']
            light, sure = middle_light(note['light'])
            known.append(((a0+a1)/2, (b0+b1)/2, (light-1)/(whole(paints(note['at']), r['ground'])-1), sure))
    if not known:
        return usual*strong, 0.
    known, parts, out, sure = np.array(known, float), chunks(left.shape), [], 0
    middle = np.median(known[known[:, 3] == 1, 2]) if known[:, 3].any() else usual
    for p in parts:
        s, t = ((v.indices(n)[0]+v.indices(n)[1])/2 for v, n in zip(p, left.shape))
        _, _, want, ok = known[np.hypot(known[:, 0]-s, known[:, 1]-t).argmin()]
        want = want if ok else max(want, middle)                    # at least so bright; the pieces beside it tell more
        core = cv2.erode(r['inside'][p].astype('u1'), np.ones((5, 5), 'u1')) > 0
        core = core if core.any() else r['inside'][p]
        out.append(want/max((left*strong)[p][core].mean(), .05) if core.any() else np.nan)
        sure += ok
    out = np.clip(out, 0, 2)
    out[np.isnan(out)] = np.nanmean(out)
    return np.clip(spread(out, parts, left.shape)*strong, 0, 1).astype('f'), sure/len(parts)


def same_paint(rows, other):
    """For every group that November was read for: is it the same paint as in July? None where no place is shown by both."""
    both = {}
    for (name, *_), r in rows:
        o = other.get(name)
        if o is None:
            continue
        use = r['inside'] & r['seen'] & o['seen']
        both.setdefault(group(name), []).append((r['left'][use].sum()-o['left'][use].sum(), use.sum()))
    sums = {k: np.sum(v, 0) for k, v in both.items()}
    return {k: None if n < 500 else bool(abs(d/n) < SAME) for k, (d, n) in sums.items()}


def fill(r, other, same, typical):
    """Closes what July does not show: from November unless it was painted again, else with the usual wear. Returns the shares of both."""
    inside, rest = r['inside'], ~r['seen']
    size, from_november = inside.sum(), 0.
    if not (rest & inside).any():
        return 0., 0.
    if other is not None and same is not False:
        use = rest & other['seen']
        r['left'][use] = other['left'][use]
        if not r['known']:                      # else the film of the nearest piece that July shows
            r['film'][use] = other['film'][use]
        rest &= ~use
        from_november = float((use & inside).sum()/size)
    known = inside & ~rest
    r['left'][rest] = float(r['left'][known].mean()) if known.sum() > .1*size else typical
    return from_november, float((rest & inside).sum()/size)


def sureness(notes):
    size = [n.get('size', 0) for n in notes]
    if min(n['photos'] for n in notes) >= 3 and np.median(size) >= 1.5:
        return 'good'
    return 'fair' if min(n['photos'] for n in notes) >= 1 and np.median(size) >= .7 else 'low'


def shelves(boxes):
    """Places the pieces in rows of falling height. Returns the height of the picture."""
    boxes.sort(key=lambda b: (-b[0].shape[1], b[1]['name'], b[1]['start']))
    x = y = tall = 0
    for part, row in boxes:
        w, h = part.shape[:2]
        if x+w > WIDE:
            x, y, tall = 0, y+tall, 0
        row['box'] = [x, y, w, h]
        x, tall = x+w, max(tall, h)
    return y+tall


def pieces(name, axis, width, r):
    """The two masks of a stroke, shape and film, with a narrow border, cut into rows of the picture that overlap by LAP."""
    _, (i, j) = distance_transform_edt(~r['inside'], return_indices=True)
    left = np.dstack([r['left'], r['film']]).astype('f')[i, j]                                                     # beyond the outline: its nearest paint, so that the edge stays clean
    along = 1 if width > .2 or name.startswith('crosswalks') else 2       # long lines: 2.5 cm along, 1.25 cm across
    left = cv2.resize(left, (len(r['t']), len(r['s'])//along), interpolation=cv2.INTER_AREA)
    step = [float((v[-1]-v[0])/(len(v)-1)*len(v)/n) for v, n in ((r['s'], left.shape[0]), (r['t'], left.shape[1]))]
    keep = [int((MARGIN-EDGE)/d) for d in step]
    start = [float(v[0])-STEP/2+d/2+k*d for v, d, k in zip((r['s'], r['t']), step, keep)]
    left = left[keep[0]:-keep[0], keep[1]:-keep[1]]
    lap = int(LAP/step[0])
    for a in range(0, max(1, len(left)-lap), WIDE-lap):
        yield left[a:a+WIDE], dict(name=name, line=np.round(sh.get_coordinates(axis), 3).tolist(), half=round(width/2, 3),
                                   start=[round(start[0]+a*step[0], 4), round(start[1], 4)], step=[round(d, 5) for d in step])


def pack(opts):
    """All masks in one picture, red the shape and green the film, and the place of every stroke in it."""
    from components.roads.marking.model import strokes, tones
    every, toned = [r for r in strokes() if r[1] in SIGN], tones()
    rows = [(r, load(opts.work, r[0], r[1])) for r in every]
    missing = [r[0] for r in every if not current(file(opts.work, r[0], 'fns'), r[4])]
    if missing:
        raise SystemExit(f'{len(missing)} strokes were not read yet with their present outline, first {missing[0]}: run the step photos')
    level = full(rows)
    print({f'{c} on {KINDS[k]}': round(v, 2) for (c, k), v in sorted(level.items())})

    def paints(name, colour):
        tone, box = toned.get('/'.join(name.split('/')[:2]), (colour, None))
        return lambda at: tone if box is None or box.contains(sh.Point(at)) else colour

    def usual(name, colour, lights):
        """Film of paint whose photos are all overexposed: the middle of its group or its colour."""
        return float(np.median(lights.get(group(name)) or lights.get(colour) or [1.]))
    lights = {}
    for (name, colour, *_), r in rows:
        full_ = [(whole(paints(name, colour)(n['at']), r['ground']), *middle_light(n['light'])) for n in r['notes'] if n.get('light')]
        for w, light, known in full_:
            if known:
                for key in (group(name), colour):
                    lights.setdefault(key, []).append(np.clip((light-1)/(w-1), 0, 1))

    def judge(name, colour, r, drive):
        r['left'], strong = (r['inside'].astype('f'), np.ones(r['inside'].shape, 'f')) if name in WHOLE else share(r, drive)
        r['film'], r['known'] = film(r, r['left'], strong, paints(name, colour), usual(name, colour, lights))
    other, seen = {}, {}
    for (name, colour, *_), r in rows:
        judge(name, colour, r, 'fns')
        if r['seen'][r['inside']].mean() > .9:
            for key in (group(name), colour):
                seen.setdefault(key, []).append(float(r['left'][r['inside']].mean()))
        o = load(opts.work, name, colour, 'n24')
        if o:
            other[name] = o | dict(full=r['full'])
            judge(name, colour, other[name], 'n24')
    same = same_paint(rows, other)
    boxes, notes = [], {}
    for (name, colour, axis, width, shape), r in rows:
        typical = float(np.median(seen.get(group(name)) or seen[colour]))
        november, invented = fill(r, other.get(name), same.get(group(name)), typical)
        seen_in = [n for n in r['notes'] if 'view' in n] or (other[name]['notes'] if name in other else [])
        best = max(seen_in, key=lambda n: n.get('size', 0), default={})
        notes[name] = dict(left=round(float(r['left'][r['inside']].mean()), 2), film=round(float(r['film'][r['inside']].mean()), 2), light=round(float(r['known']), 2),
                           photo=best.get('view'), sure=sureness(r['notes']) if not invented+november else 'low',
                           **{k: round(v, 2) for k, v in (('november', november), ('invented', invented)) if v > .005})
        boxes += [(part, {'colour': colour, **row}) for part, row in pieces(name, axis, width, r)]
    atlas = np.zeros((shelves(boxes), WIDE, 3), 'u1')
    for part, row in boxes:
        x, y, w, h = row['box']
        atlas[y:y+h, x:x+w, 2] = (part[..., 0].T*15).round()*17                  # 16 steps of shape, 52 of film
        atlas[y:y+h, x:x+w, 1] = (part[..., 1].T*51).round()*5
    cv2.imwrite(str(opts.output.with_suffix('.png')), atlas, [cv2.IMWRITE_PNG_COMPRESSION, 9])
    text = json.dumps(dict(about=ABOUT, colours={c: COLOURS[c] for c in COLOURS if c not in KINDS}, size=[WIDE, len(atlas)]), indent=1)[:-2]
    text += ''.join(f',\n "{key}": {a}\n'+',\n'.join(lines)+f'\n{b}' for key, a, b, lines in (
        ('strokes', '{', '}', [f'{json.dumps(k)}: {json.dumps(v)}' for k, v in notes.items()]), ('pieces', '[', ']', [json.dumps(row) for _, row in boxes])))
    opts.output.with_suffix('.json').write_text(text+'\n}\n')
    area = {r[0]: r[4].area for r in every}
    for c in SIGN:
        some = [r[0] for r in every if r[1] == c]
        print(c, len(some), 'strokes,', round(sum(area[n] for n in some), 1), 'm2,', f"{np.average([notes[n]['left'] for n in some], weights=[area[n] for n in some]):.0%} of the paint left")
    for key in ('november', 'invented'):
        some = [n for n in notes if key in notes[n]]
        print(key, len(some), 'strokes,', round(sum(area[n]*notes[n][key] for n in some), 1), 'm2:', *some)
    print(len(boxes), 'pieces,', atlas.shape[1::-1], 'pixels,', *(f'{opts.output.with_suffix(e).stat().st_size/1e6:.2f} MB {e}' for e in ('.png', '.json')))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('step', choices=('photos', 'pack'))
    ap.add_argument('--work', type=Path, default=ROOT/'work/paint_wear', help='folder for the unrolled strokes')
    ap.add_argument('--output', type=Path, default=ROOT/'layout/fitted/paint_wear', help='without ending; pack writes .png and .json')
    ap.add_argument('--only', nargs='*', help='strokes whose name begins like this')
    ap.add_argument('--part', type=int, nargs=2, default=(1, 1), metavar=('K', 'N'), help='photos: only part K of N of what is missing, to run several at once')
    opts = ap.parse_args()
    globals()[opts.step](opts)


if __name__ == '__main__':
    main()
