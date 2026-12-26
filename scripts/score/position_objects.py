"""Measure how far each object is from where the photographs show it, and how far it is turned.

The visible surface of an object is drawn into its best photographs from its own mesh, by even
points closer than a pixel (surface_points.py). Nothing is drawn at random, so the same shape gives the same
result however its faces are listed or grouped.
Its outline and material edges carry a direction. A shift scores the mean of cos(2d)
over those edges, d being the angle to the photograph's edge at the same pixel, so a
true edge gives 1 and random texture 0. One 3-D shift is fitted to all photographs
together, then a turn about the vertical axis with the shift free to follow.

That first turn is coarse. It only gates the position, as it always has (coarse_turn).
The scored turn is measured apart, on the part of the object that shows it: the panel of a
sign, the top of a lamp, the whole of a signal head. The part is drawn at about 220 pixels
into up to 18 photographs spread over all bearings, with sunlit and shaded faces told apart,
and every turn within 40 degrees is tried with the shift free to follow. The instants are
then resampled 60 times. turn_sd is the scatter of the answers, and a turn that scatters by
more than TURN_SD counts as not measured: its turn_lead is 0 and turn_lead_raw keeps the value.

Fences, guardrails, barriers and cables are cut into five-metre pieces, and only the
offset across them is used. Half of the instants against the other half gives the
repeatability. --jitter moves and turns every object by a known random amount first.

Inputs: scripts/score/scene_triangles.py and render.py --assembly-pass of the same scene.
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')   # one thread per worker process
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np

from mcity.camera import view_files
from mcity.classes import CLASSES, family, having
from position_lines import SHARED, labels, lens, load, prepare_grids, project
from surface_points import count, cover

LONG, ROUND = having('long'), having('round')   # round: looks the same from every side, or its bearing carries no meaning
MOVABLE = having('movable')                     # moved between the drives: judged on the July photographs alone
REACH = .6
SPACING = .7      # of the points on a surface, in pixels of the drawn crop: no pixel stays empty
BLOCK = 16384     # points drawn at a time
MOST = 3e6        # points of one unit; only a few very close or very large ones reach it
TURNS = np.arange(-40, 40.1, 2.5)
TURN_SD = 4.      # degrees; set from the known-turn test: below it 97% of heads and 98% of signs come back within 5 degrees
SUN = {'fns': (110, 53)}   # azimuth and elevation of the July sun; November is left unshaded


def units(path):
    """The faces of every object, or of each five-metre piece of a long one."""
    with np.load(path) as f:
        v, t, m, a, names, asm, pose = (f[k] for k in ('v', 't', 'm', 'a', 'names', 'asm', 'pose'))
    SHARED.update(v=v, t=t, m=m)
    order = np.argsort(a, kind='stable')
    cut = np.searchsorted(a[order], np.arange(len(asm)+1))
    out = []
    for i, name in enumerate(asm):
        fam = family(name)
        k = order[cut[i]:cut[i+1]]
        k = k[~np.isin(names[m[k]], ['clear', 'globe_clear', 'glass_bronze', 'glass_shelter'])]
        row = CLASSES.get(fam, {}).get('score')     # none: the place of these is not scored
        if not row or not len(k):
            continue
        corners = v[t[k]]
        size = np.linalg.norm(np.cross(corners[:, 1]-corners[:, 0], corners[:, 2]-corners[:, 0]), axis=1)/2
        if size.sum() < 1e-4:
            continue
        lo, hi = corners.min(axis=(0, 1)), corners.max(axis=(0, 1))
        long = fam in LONG and max(hi[:2]-lo[:2]) > 8
        base = dict(name=str(name), family=fam, group=row, index=i, origin=pose[i][:3, 3], faces=k, cell=None,
                    facing=not long and fam not in ROUND and row not in ('barrier and fence', 'structure'))
        if not long:
            out.append(dict(base, unit=str(name), box=(lo, hi), centre=(lo+hi)/2, axis=None))
            continue
        # Every second piece of the long runs is enough. A piece with little of the usual surface is left out.
        xyz, face, area = cover(corners, .03)
        cell = np.floor(np.round(xyz[:, :2], 4)/5).astype(int)
        least = .094*size.sum()/(int(max(hi[:2]-lo[:2])/5)+1)
        for c in np.unique(cell, axis=0):
            if fam in ('fence', 'guardrail', 'barrier') and c.sum() % 2:
                continue
            u = (cell == c).all(axis=1)
            if area[u].sum() < least:
                continue
            part, w = xyz[u], area[u]
            d = part[:, :2]-(part[:, :2]*w[:, None]).sum(axis=0)/w.sum()
            axis = np.linalg.eigh((d*w[:, None]).T @ d)[1][:, 1]
            box = part.min(axis=0), part.max(axis=0)
            out.append(dict(base, unit=f'{name}@{c[0]*5},{c[1]*5}', faces=k[np.unique(face[u])], cell=c, box=box,
                            centre=(box[0]+box[1])/2, axis=axis))
    return out, names, asm


def surface(unit, spacing):
    """Even points of a unit, with the material and the face normal of each and the area it stands for."""
    corners = SHARED['v'][SHARED['t'][unit['faces']]]
    while count(corners, spacing) > max(MOST, 1.5*len(corners)):   # every face keeps one point
        spacing *= 1.1
    xyz, face, area = cover(corners, spacing)
    if unit['cell'] is not None:
        keep = (np.floor(np.round(xyz[:, :2], 4)/5).astype(int) == unit['cell']).all(axis=1)
        xyz, face, area = xyz[keep], face[keep], area[keep]
    normal = np.cross(corners[:, 1]-corners[:, 0], corners[:, 2]-corners[:, 0])
    normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-12)[:, None]
    return dict(unit, xyz=xyz, paint=SHARED['m'][unit['faces']][face], normal=normal[face].astype('f'), area=area)


def kept(unit, use):
    return dict(unit, **{k: unit[k][use] for k in ('near', 'paint', 'normal', 'plane')})


def fitting(unit, pixel, made):
    """Points just close enough for a crop whose pixels are this large on the object, in steps of a quarter. The steps
    are kept in made, because several photographs share one."""
    step = int(np.floor(np.log(SPACING*pixel)/np.log(1.25)))
    if step not in made:
        part = surface(unit, 1.25**step)
        middle = unit['centre']
        near = (part['xyz']-middle).astype('f')
        made[step] = dict(middle=middle, near=near, paint=part['paint'], normal=part['normal'], plane=(near*part['normal']).sum(axis=1))
        if 'above' in unit:
            made[step] = kept(made[step], part['xyz'][:, 2] > unit['above'])
    return step, made[step]


def turned(unit, angle, shift=(0, 0, 0)):
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    p = unit['xyz']-unit['origin']
    return np.c_[p[:, 0]*c-p[:, 1]*s, p[:, 0]*s+p[:, 1]*c, p[:, 2]]+unit['origin']+np.asarray(shift)


def motion(origin, angle, shift):
    """Turn about the vertical through origin, then shift, as a matrix and a vector."""
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    r = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])
    return r, origin+np.asarray(shift)-r @ origin


def after(first, second):
    return second[0] @ first[0], second[0] @ first[1]+second[1]


def look(part, move, pose, view, box, scale, sun=None):
    """What lies in front in every pixel of a crop: its code and depth; also the pixel and the depth of every point.

    The code is the material, or with sun the material and one of four strengths of sunlight. The points pass in blocks
    that fit into the processor's cache. Of two surfaces in one place (0.1 mm) the smaller code is always the one seen.
    """
    w, h = (int(n) for n in box[2:])
    r, t = move
    middle = part['middle']
    turn = (r.T @ pose[:3, :3]).astype('f')                         # object to camera
    base = ((r @ middle+t-pose[:3, 3]) @ pose[:3, :3]).astype('f')
    k, d = lens(view)
    k1, k2, p1, p2, k3 = (np.float32(q) for q in [*d, 0][:5])
    fx, fy = (np.float32(k[i, i]*scale) for i in (0, 1))
    cx, cy = (np.float32((k[i, 2]-box[i])*scale+.5) for i in (0, 1))
    if sun is not None:
        eye, light = (r.T @ (pose[:3, 3]-t)-middle).astype('f'), (r.T @ sun).astype('f')
    front = np.full(w*h, np.iinfo('i8').max)
    n = len(part['near'])
    pixel, depth = np.full(n, -1, 'i4'), np.empty(n, 'f')
    for i in range(0, n, BLOCK):
        q = part['near'][i:i+BLOCK] @ turn+base
        z = q[:, 2]
        safe = np.maximum(z, np.float32(1e-3))
        x, y = q[:, 0]/safe, q[:, 1]/safe
        xy, rr = x*y, x*x+y*y
        radial = 1+rr*(k1+rr*(k2+rr*k3))
        u = np.floor((x*radial+2*p1*xy+p2*(rr+2*x*x))*fx+cx)
        v = np.floor((y*radial+p1*(rr+2*y*y)+2*p2*xy)*fy+cy)
        ok = np.flatnonzero((z > .5) & (z < 100) & (u >= 0) & (v >= 0) & (u < w) & (v < h))
        if not len(ok):
            continue
        where = v[ok].astype('i4')*w+u[ok].astype('i4')
        pixel[i+ok], depth[i+ok] = where, z[ok]
        code = part['paint'][i:i+BLOCK][ok].astype('i8')
        if sun is not None:
            shade = 0
            if sun.any():
                normal = part['normal'][i:i+BLOCK][ok]
                side = np.sign(normal @ eye-part['plane'][i:i+BLOCK][ok])   # the side the camera sees
                shade = np.clip((np.clip((normal @ light)*side, 0, 1)*4).astype('i8'), 0, 3)
            code = code*4+shade+1
        key = (where.astype('i8') << 34) | ((z[ok]*1e4).astype('i8') << 14) | code
        key.sort()
        first = np.ones(len(key), bool)
        first[1:] = (key[1:] >> 34) != (key[:-1] >> 34)
        key = key[first]
        where = key >> 34
        front[where] = np.minimum(front[where], key & ((1 << 34)-1))
    seen = front < 1 << 34
    code = np.where(seen, front & 16383, 0).reshape(h, w)
    return code, np.where(seen, (front >> 14)*1e-4, 1e9).astype('f').reshape(h, w), pixel, depth


def draw(part, move, pose, view, box, scale):
    """Material seen at each pixel of a scaled crop, nearest surface first."""
    img, deep, _, _ = look(part, move, pose, view, box, scale)
    img = img.astype('u2')
    # A point may show through a gap in front of it: take the nearest depth around it.
    front = cv2.erode(deep, np.ones((3, 3), 'u1'))
    img[deep > front+.25] = 0
    fill = cv2.morphologyEx((img > 0).astype('u1'), cv2.MORPH_CLOSE, np.ones((3, 3), 'u1'))
    img = np.where((img == 0) & (fill > 0), cv2.dilate(img, np.ones((3, 3), 'u1')), img)
    return img


def outline(img, tone):
    """Edge pixels of a drawn object with cos and sin of twice their normal's angle."""
    colour = tone[img]
    soft = cv2.GaussianBlur(colour, (0, 0), 1)
    gx, gy = (cv2.Sobel(soft, cv2.CV_32F, *d) for d in ((1, 0), (0, 1)))
    size = gx**2+gy**2
    best = size.argmax(axis=2)[:, :, None]
    gx, gy = (np.take_along_axis(g, best, 2)[:, :, 0] for g in (gx, gy))
    # Both ways: the background has the lowest code, so only the erosion finds the outline against it.
    edge = ((cv2.dilate(img, np.ones((3, 3), 'u1')) != img) | (cv2.erode(img, np.ones((3, 3), 'u1')) != img)) & (img > 0)
    size = np.maximum(gx**2+gy**2, 1e-6)
    return edge, (gx**2-gy**2)/size, 2*gx*gy/size


def response(photo):
    """The photograph's edge direction in the same form, near zero in texture and flat areas."""
    soft = cv2.GaussianBlur(photo, (0, 0), .8)
    gx, gy = (cv2.Sobel(soft, cv2.CV_32F, *d) for d in ((1, 0), (0, 1)))
    size = gx**2+gy**2
    best = size.argmax(axis=2)[:, :, None]
    gx, gy, size = (np.take_along_axis(g, best, 2)[:, :, 0] for g in (gx, gy, size))
    weight = 1/(size+14.**2)
    return [cv2.GaussianBlur(x*weight, (0, 0), .9) for x in (gx**2-gy**2, 2*gx*gy)]


def likeness(lab, img, use):
    """Log odds that a pixel belongs to the object, from the colours inside and around its drawn shape."""
    inside = img > 0
    size = max(3, int(np.sqrt(inside.sum())/6) | 1)
    ring = (cv2.dilate(inside.astype('u1'), np.ones((4*size+1, 4*size+1), 'u1')) > 0) & ~inside & use
    core = inside & use
    if core.sum() < 30 or ring.sum() < 30:
        return np.zeros(img.shape, 'f')
    q = [np.clip(((lab[:, :, i]-lo)/step).astype(int), 0, n-1) for i, lo, step, n in ((0, 0, 9, 12), (1, -45, 7, 13), (2, -45, 7, 13))]
    code = q[0]*169+q[1]*13+q[2]
    tables = []
    for part in (core, ring):
        h = np.bincount(code[part], minlength=12*169).reshape(12, 13, 13).astype('f')
        for axis in range(3):   # soften the histogram by one bin
            h = h+.5*(np.roll(h, 1, axis)+np.roll(h, -1, axis))
        tables.append((h/h.sum()+2e-4).ravel())
    odds = np.clip(np.log(tables[0]/tables[1]), -2, 2)[code]
    odds[~use] = 0
    return cv2.GaussianBlur(odds.astype('f'), (0, 0), .7)


def candidates(unit, views, limit):
    """The photographs that show the whole object, with its size in each."""
    (lo, hi), centre = unit['box'], unit['centre']
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    options = []
    for k, view in enumerate(views):
        if view.get('drive') == 'n24' and unit['family'] in MOVABLE:
            continue
        pose = np.array(view['pose'])
        d = np.linalg.norm(centre-pose[:3, 3])
        near = ((corners-pose[:3, 3]) @ pose[:3, 2]).min()
        if not 2.5 < d < 40 or near < 1.5:
            continue
        uv, _ = project(np.vstack([corners, centre]), pose, view)
        lo, hi = uv.min(axis=0), uv.max(axis=0)
        if (uv[-1] < 40).any() or (uv[-1] > [1880, 1160]).any():
            continue
        inside = np.prod(np.minimum(hi, [1915, 1195])-np.maximum(lo, 4))/max(np.prod(hi-lo), 1)
        if inside < .75 or max(hi-lo) < 22:
            continue
        options.append((min(max(hi-lo), limit)*inside, k, d, lo, hi, np.arctan2(*(pose[:2, 3]-centre[:2])), near/lens(view)[0][0, 0]))
    return options


def visible_box(option):
    return np.maximum(option[3], 0), np.minimum(option[4], [1919, 1199])


def prepare(unit, views, asm_folder, tone, most=8):
    """Crops and edge maps of the photographs that show the object best, with the even points to draw it in each."""
    options = candidates(unit, views, 500)
    options.sort(key=lambda o: -o[0])
    made = {}
    chosen, bearings = [], []
    for o in options[:60]:
        if len(chosen) >= most:
            break
        # Spread the viewing directions: at most three photographs per 20 degrees.
        if sum(abs((o[5]-b+np.pi) % (2*np.pi)-np.pi) < np.radians(10) for b in bearings) >= 3:
            continue
        view = views[o[1]]
        pose, d = np.array(view['pose']), o[2]
        focal = lens(view)[0][0, 0]
        lo, hi = visible_box(o)
        scale = min(1., 340/max(hi-lo))
        step, part = fitting(unit, o[6]/scale, made)
        reach = int(np.clip(np.ceil(REACH*focal/d*scale), 6, 60))
        margin = reach+4
        x0, y0 = lo-margin/scale
        w, h = (np.ceil((hi-lo)*scale)+2*margin).astype(int)
        box = (x0, y0, w, h)
        path, hood, _ = view_files(view)
        img = draw(part, (np.eye(3), np.zeros(3)), pose, view, box, scale)
        # Keep the edges the scene itself shows: nothing modelled stands in front.
        grid = np.stack(np.meshgrid(np.arange(w)/scale+x0, np.arange(h)/scale+y0), axis=2).astype('f')
        ids = cv2.remap(labels(asm_folder, view), grid, None, cv2.INTER_NEAREST, borderValue=0)
        seen = cv2.dilate((ids == unit['index']+1).astype('u1'), np.ones((5, 5), 'u1')) > 0
        drawn = img > 0
        if drawn.sum() < 40 or (seen & drawn).sum() < .6*drawn.sum():
            continue
        # Whatever hides part of the object also hides the edges of a moved or turned copy.
        cover, times = np.unique(ids[drawn & ~seen], return_counts=True)
        cover = cover[times > 12]
        clear = cv2.dilate(np.isin(ids, cover[cover > 0]).astype('u1'), np.ones((3, 3), 'u1')) == 0
        photo = cv2.imread(str(path))
        small = photo if scale > .7 else cv2.GaussianBlur(photo, (0, 0), .4/scale)
        crop = cv2.remap(small, grid, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        lab = cv2.cvtColor(crop.astype('f')/255, cv2.COLOR_BGR2Lab)
        shade = cv2.remap(hood, grid, None, cv2.INTER_NEAREST, borderValue=255)
        cos2, sin2 = response(lab)
        cos2[shade != 0] = sin2[shade != 0] = 0
        odds = likeness(lab, img, clear & (shade == 0))
        chosen.append(dict(view=view, pose=pose, box=box, scale=scale, reach=reach, cos2=cos2, sin2=sin2, odds=odds,
                           clear=clear, group=(view.get('drive', 'fns'), view['g']), step=step, part=part))
        bearings.append(o[5])
    return chosen


def maps(shots, move, tone):
    """Agreement with every photograph as a function of the pixel shift.

    Edges count above half of a good match, so a sign turned until only its post shows
    loses the evidence of its missing outline. The drawn area earns the log odds of the
    pixels it covers. Both are relative to the object as modelled.
    """
    out = []
    for s in shots:
        img = draw(s['part'], move, s['pose'], s['view'], s['box'], s['scale'])
        edge, c, d = outline(img, tone)
        edge &= s['clear']
        area = (img > 0) & s['clear']
        r = s['reach']
        s.setdefault('count', max(int(edge.sum()), 1))
        s.setdefault('area', max(int(area.sum()), 1))
        if edge.sum() < 25:
            out.append(None)
            continue
        inner = slice(r, -r)
        kc, kd = (np.where(edge, x, 0)[inner, inner].astype('f') for x in (c, d))
        lines = cv2.matchTemplate(s['cos2'], kc, cv2.TM_CCORR)+cv2.matchTemplate(s['sin2'], kd, cv2.TM_CCORR)
        cover = cv2.matchTemplate(s['odds'], area[inner, inner].astype('f'), cv2.TM_CCORR)
        out.append((lines-.08*edge.sum())/s['count']+.12*cover/s['area'])
    return out


def joint(shots, surfaces, anchor, offsets, base=(0, 0, 0)):
    """Mean agreement over the photographs for each 3-D offset."""
    total, weight = np.zeros(len(offsets)), 0
    start = anchor+np.asarray(base)
    for s, surface in zip(shots, surfaces):
        if surface is None:
            continue
        uv, _ = project(np.vstack([start, anchor+offsets]), s['pose'], s['view'])
        q = ((uv[1:]-uv[0])*s['scale']+s['reach']).astype('f')
        total += cv2.remap(surface, q[:, None, 0], q[:, None, 1], cv2.INTER_LINEAR, borderValue=-.2)[:, 0]
        weight += 1
    return total/max(weight, 1)


def grid(half, step, tall, rise):
    x = np.arange(-round(half/step), round(half/step)+1)*step
    z = np.arange(-round(tall/rise), round(tall/rise)+1)*rise
    return np.stack(np.meshgrid(x, x, z, indexing='ij'), axis=3).reshape(-1, 3)


WIDE, MID, FINE = grid(REACH, .05, .3, .06), grid(.06, .02, .06, .02), grid(.015, .005, .02, .01)


def around(points):
    box = points.min(axis=0).astype(float), points.max(axis=0).astype(float)
    return dict(box=box, centre=(box[0]+box[1])/2)


def dense(unit):
    """The part that shows which way the object faces: its box, and the height above which it lies."""
    (lo, hi), top = unit['box'], -np.inf
    whole = surface(unit, max(hi-lo)/300)
    if unit['family'] == 'lamp':
        top = hi[2]-1.1
    elif unit['group'] == 'sign' and unit['family'] not in {'guide_board', 'exit_board'}:   # what reaches beyond the post, above the stand
        wide = (np.hypot(*(whole['xyz']-unit['origin'])[:, :2].T) > .12) & (whole['xyz'][:, 2] > unit['origin'][2]+(.3 if unit['family'].startswith('construction') else .55))
        if whole['area'][wide].sum() > .001*whole['area'].sum():
            z, w = whole['xyz'][wide, 2], whole['area'][wide]
            order = np.argsort(z)
            top = float(z[order][np.searchsorted(np.cumsum(w[order]), .005*w.sum())])-.03
    part = whole['xyz'][whole['xyz'][:, 2] > top]
    return dict(unit, above=top, hull=part, **around(part))


def paint_dense(part, move, pose, view, box, scale, sun=np.zeros(3)):
    """Code seen at each pixel, and which points are seen."""
    code, deep, pixel, depth = look(part, move, pose, view, box, scale, sun)
    front = cv2.erode(deep, np.ones((3, 3), 'u1'))
    code[deep > front+.12] = 0
    img = code.astype('f')
    fill = cv2.morphologyEx((img > 0).astype('u1'), cv2.MORPH_CLOSE, np.ones((5, 5), 'u1'))
    for _ in range(2):
        hole = (img == 0) & (fill > 0)
        img = np.where(hole, cv2.dilate(img, np.ones((3, 3), 'u1')), img)
    visible = (pixel >= 0) & (depth < front.ravel()[pixel]+.01)
    return cv2.medianBlur(img.astype('u2'), 3), visible


def weighted_outline(img, tone):
    """outline() with every edge weighted by the contrast it should have."""
    soft = cv2.GaussianBlur(tone[img], (0, 0), 1.)
    gx, gy = (cv2.Sobel(soft, cv2.CV_32F, *d, scale=1/8) for d in ((1, 0), (0, 1)))
    size = gx**2+gy**2
    best = size.argmax(axis=2)[:, :, None]
    gx, gy, size = (np.take_along_axis(g, best, 2)[:, :, 0] for g in (gx, gy, size))
    f, kernel = img.astype('f'), np.ones((3, 3), 'u1')
    edge = (cv2.dilate(f, kernel) != f) | (cv2.erode(f, kernel) != f)
    step, size = np.sqrt(size), np.maximum(size, 1e-6)
    return edge*step/(step+3), (gx**2-gy**2)/size, 2*gx*gy/size


def prepare_turn(part, angle, start, views, asm_folder, most=18, target=220, reach_m=.27):
    """Enlarged crops for the turn, with the even points to draw the part in each: the best photograph of each 15 degree sector first, then the second best."""
    unit = dict(part, **around(turned(dict(part, xyz=part['hull']), angle, start)))
    options = candidates(unit, views, 400)
    options.sort(key=lambda o: -o[0])
    seen, ranked = {}, []
    for o in options:
        sector = int((o[5]+np.pi)/np.radians(15))
        seen[sector] = seen.get(sector, 0)+1
        ranked.append((seen[sector], -o[0], o))
    ranked.sort(key=lambda r: r[:2])
    made = {}
    chosen = []
    for rank, _, o in ranked[:most*6]:
        if len(chosen) >= most or rank > 6:
            break
        view = views[o[1]]
        pose = np.array(view['pose'])
        lo, hi = visible_box(o)
        scale = float(np.clip(target/max(hi-lo), .25, 4))
        step, piece = fitting(part, o[6]/scale, made)
        reach = int(np.ceil(reach_m*lens(view)[0][0, 0]/o[2]*scale))
        margin = reach+4
        x0, y0 = lo-margin/scale
        w, h = (np.ceil((hi-lo)*scale)+2*margin).astype(int)
        box = (x0, y0, w, h)
        xy = np.stack(np.meshgrid(np.arange(w)/scale+x0, np.arange(h)/scale+y0), axis=2).astype('f')
        ids = cv2.remap(labels(asm_folder, view), xy, None, cv2.INTER_NEAREST, borderValue=0)
        drawn = paint_dense(piece, motion(unit['origin'], angle, start), pose, view, box, scale)[0] > 0
        grow = 2*int(np.ceil(scale*1.5))+1
        own = cv2.dilate((ids == unit['index']+1).astype('u1'), np.ones((grow, grow), 'u1')) > 0
        if drawn.sum() < 40 or (own & drawn).sum() < .6*drawn.sum():
            continue
        cover, times = np.unique(ids[drawn & ~own], return_counts=True)
        cover = cover[times > 12*scale**2]
        clear = cv2.dilate(np.isin(ids, cover[cover > 0]).astype('u1'), np.ones((3, 3), 'u1')) == 0
        path, hood, _ = view_files(view)
        x1, y1 = np.maximum(np.floor([x0-6, y0-6]), 0).astype(int)
        patch = cv2.imread(str(path))[y1:int(y0+h/scale+7), x1:int(x0+w/scale+7)]
        small = scale < .8
        if small:
            patch = cv2.GaussianBlur(patch, (0, 0), .4/scale)
        lab = cv2.cvtColor(patch.astype('f')/255, cv2.COLOR_BGR2Lab)
        near = xy-np.array([x1, y1], 'f')
        crop = cv2.remap(lab, near, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        # Edges are found at the photograph's own scale, and only then enlarged.
        cos2, sin2 = response(crop) if small else [cv2.remap(x, near, None, cv2.INTER_LINEAR) for x in response(lab)]
        shade = cv2.remap(hood, xy, None, cv2.INTER_NEAREST, borderValue=255) != 0
        cos2[shade] = sin2[shade] = 0
        clear &= ~shade
        chosen.append(dict(view=view, pose=pose, box=box, scale=scale, reach=reach, cos2=cos2, sin2=sin2, clear=clear,
                           odds=likeness(crop, drawn.astype('u1'), clear), group=(view.get('drive', 'fns'), view['g']), step=step, part=piece))
    return chosen


def vertex(values, k):
    """Peak position beside sample k of an even series, in samples."""
    if not 0 < k < len(values)-1:
        return 0.
    a, b, c = values[k-1:k+2]
    return .5*(a-c)/(a-2*b+c) if a-2*b+c < 0 else 0.


def fine_turn(unit, truth_angle, start, resamples=60):
    """Turn that fits all photographs best, its scatter over resampled instants, and the shift that goes with it."""
    views, asm_folder, tone = SHARED['views'], SHARED['asm'], SHARED['shaded']
    whole = dense(unit)
    tall = unit['family'] == 'lamp'
    shots = prepare_turn(whole, truth_angle, start, views, asm_folder, reach_m=.4 if tall else .27)
    if len(shots) < 2:
        return None
    # Points that no photograph sees at any turn need not be drawn.
    parts = {s['step']: s['part'] for s in shots}
    visible = {k: np.zeros(len(q['near']), bool) for k, q in parts.items()}
    for a in (-30, 0, 30):
        for s in shots:
            k = s['step']
            visible[k] |= paint_dense(parts[k], motion(unit['origin'], truth_angle+a, start), s['pose'], s['view'], s['box'], s['scale'])[1]
    parts = {k: kept(q, visible[k]) for k, q in parts.items()}
    offsets = grid(.2, .04, .32 if tall else .06, .04 if tall else .03)
    anchor = whole['centre']+start
    value = np.zeros((len(TURNS), len(shots), len(offsets)), 'f')
    middle = int(np.abs(TURNS).argmin())
    norm = np.ones((len(shots), 2))
    for i in sorted(range(len(TURNS)), key=lambda i: i != middle):
        move = motion(unit['origin'], truth_angle+TURNS[i], start)
        for j, s in enumerate(shots):
            sun = np.zeros(3)
            if s['group'][0] in SUN:
                az, el = np.radians(SUN[s['group'][0]])
                sun = np.array([np.sin(az)*np.cos(el), np.cos(az)*np.cos(el), np.sin(el)])
            img = paint_dense(parts[s['step']], move, s['pose'], s['view'], s['box'], s['scale'], sun)[0]
            r = s['reach']
            inner = slice(r, -r)
            edge, c, d = weighted_outline(img, tone)
            edge = edge*s['clear']
            kc, kd = ((edge*x)[inner, inner].astype('f') for x in (c, d))
            lines = cv2.matchTemplate(s['cos2'], kc, cv2.TM_CCORR)+cv2.matchTemplate(s['sin2'], kd, cv2.TM_CCORR)-.08*edge.sum()
            area = ((img > 0) & s['clear'])[inner, inner].astype('f')
            cover = cv2.matchTemplate(s['odds'], area, cv2.TM_CCORR)
            if i == middle:
                norm[j] = max(edge.sum(), 1), max(area.sum(), 1)
            uv, _ = project(np.vstack([anchor, anchor+offsets]), s['pose'], s['view'])
            q = ((uv[1:]-uv[0])*s['scale']+r).astype('f')
            value[i, j] = cv2.remap(np.asarray(lines/norm[j, 0]+.5*cover/norm[j, 1], 'f'), q[:, None, 0], q[:, None, 1],
                                    cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[:, 0]
    step = TURNS[1]-TURNS[0]

    def peak(weight):
        surface = np.tensordot(value, weight/weight.sum(), axes=([1], [0]))
        curve = surface.max(axis=1)
        k = int(curve.argmax())
        return float(TURNS[k]+step*vertex(curve, k)), curve, k, surface
    instants = np.unique([f'{d}{g}' for d, g in (s['group'] for s in shots)], return_inverse=True)[1]
    count = instants.max()+1
    turn, curve, k, surface = peak(np.ones(len(shots)))
    lead = float(curve.max()-curve[np.abs(TURNS-turn) > 9].max())
    rng = np.random.default_rng(0)
    draws = (np.bincount(rng.integers(0, count, count), minlength=count)[instants].astype('f') for _ in range(resamples))
    scatter = float(np.sqrt(np.mean([(peak(w)[0]-turn)**2 for w in draws]))) if count >= 3 else np.nan
    gap = abs(np.subtract(*(peak((instants % 2 == h).astype('f'))[0] for h in (0, 1)))) if count >= 4 else np.nan
    shape = [len(np.unique(np.round(offsets[:, d], 6))) for d in range(3)]
    cube = surface[k].reshape(shape)
    at = np.unravel_index(cube.argmax(), shape)
    steps = (.04, .04, .04 if tall else .03)
    move = offsets[surface[k].argmax()]+[steps[d]*vertex(np.moveaxis(cube, d, 0)[(slice(None), *np.delete(at, d))], at[d]) for d in range(3)]
    return dict(turn=turn, lead=lead, scatter=scatter, gap=gap, shift=np.asarray(start)+move, photos=len(shots), instants=count)


NEARBY = grid(.2, .04, .06, .03)


def shift(shots, surfaces, anchor):
    if not any(s is not None for s in surfaces):
        return np.zeros(3), np.nan, np.nan
    first = joint(shots, surfaces, anchor, WIDE)
    best = WIDE[first.argmax()]
    away = np.linalg.norm(WIDE[:, :2]-best[:2], axis=1) > .15
    rival = first[away].max()
    for step in (MID, FINE):
        s = joint(shots, surfaces, anchor, best+step)
        best = best+step[s.argmax()]
    return best, float(s.max()), float(rival)


def top(unit):
    """The head of a tall lamp, whose arm is only a few pixels beside the whole pole."""
    (lo, hi), above = unit['box'], unit['box'][1][2]-1.1
    points = surface(unit, max(hi-lo)/300)['xyz']
    return dict(unit, above=above, **around(points[points[:, 2] > above]))


def fit(job):
    unit, truth = SHARED['items'][job], SHARED['truth'][job]
    views, asm_folder, tone = SHARED['views'], SHARED['asm'], SHARED['tone']
    shots = prepare(unit, views, asm_folder, tone)
    row = dict(unit=unit['unit'], assembly=unit['name'], family=unit['family'], group=unit['group'],
               x=round(float(unit['centre'][0]), 2), y=round(float(unit['centre'][1]), 2),
               views=len(shots), instants=len({s['group'] for s in shots}))
    if len(shots) < 2:
        return row
    angle, offset = truth if truth is not None else (0., np.zeros(3))
    origin = unit['origin']+offset

    def place(theta=0., start=(0, 0, 0)):
        return after(motion(unit['origin'], angle, offset), motion(origin, theta, start))
    anchor = unit['centre']+offset
    rows = maps(shots, place(), tone)
    best, score, rival = shift(shots, rows, anchor)
    turn, lead, split = 0., np.nan, np.nan
    facing = unit['facing']
    order = sorted({s['group'] for s in shots})
    half = np.array([order.index(s['group']) % 2 for s in shots])
    whole = (unit, shots, anchor, order, half, best)
    if facing and unit['family'] == 'lamp':
        unit = top(unit)
        shots = prepare(unit, views, asm_folder, tone)
        anchor = unit['centre']+offset
        order = sorted({s['group'] for s in shots})
        half = np.array([order.index(s['group']) % 2 for s in shots])
        facing = len(shots) >= 2
    if facing:
        start = best

        def at(theta, sets):
            """Best agreement at one turn, with the shift free to follow, for each set of photographs."""
            surfaces = maps(shots, place(theta, start), tone)
            found = []
            for use in sets:
                pick = np.flatnonzero(use)
                s = joint([shots[i] for i in pick], [surfaces[i] for i in pick], anchor+start, NEARBY)
                found.append((s.max(), start+NEARBY[s.argmax()]))
            return found
        sets = [np.ones(len(shots), bool)]
        if len(order) >= 4:
            sets += [half == 0, half == 1]
        angles = list(np.arange(-40, 41, 5.))
        curves = [at(a, sets) for a in angles]
        for width in (2., 1.):   # refine around the best turn of each set
            wanted = {float(np.clip(angles[int(np.argmax([c[i][0] for c in curves]))]+s*width, -44, 44))
                      for i in range(len(sets)) for s in (-1, 1)}
            for a in sorted(wanted-set(angles)):
                angles.append(a)
                curves.append(at(a, sets))
        value = np.array([[c[i][0] for i in range(len(sets))] for c in curves])
        k = value.argmax(axis=0)
        bearing = np.array(angles)
        turn, best = bearing[k[0]], curves[k[0]][0][1]
        lead = value[k[0], 0]-value[np.abs(bearing-turn) > 9, 0].max()
        if len(sets) == 3:
            split = abs(bearing[k[1]]-bearing[k[2]])
    if unit is not whole[0]:   # keep the position of the whole pole
        unit, shots, anchor, order, half, best = whole
    # The same shift fit on each half of the instants.
    halves = []
    if len(order) >= 4:
        surfaces = maps(shots, place(turn if facing else 0.), tone)
        for h in (0, 1):
            keep = np.flatnonzero(half == h)
            halves.append(shift([shots[i] for i in keep], [surfaces[i] for i in keep], anchor)[0])
    row.update(dx=best[0], dy=best[1], dz=best[2], score=score, rival=rival, turn=turn if facing else np.nan,
               turn_lead=lead, turn_gap=split, turn_sd=np.nan, edge_of_range=bool(np.abs(best[:2]).max() > REACH-.04 or abs(turn) > 38))
    if facing:
        # Keep the coarse turn, on which the position gates rest, beside the finer one that is scored.
        row.update(coarse_turn=turn, coarse_lead=lead, coarse_gap=split, turn_lead=0., turn_gap=np.nan)
        found = fine_turn(unit, angle, offset+best)
        if found is not None:
            steady = found['scatter'] <= TURN_SD
            row.update(turn=found['turn'], turn_lead=found['lead'] if steady else 0., turn_gap=found['gap'], turn_sd=found['scatter'],
                       turn_lead_raw=found['lead'], turn_photos=found['photos'], turn_instants=found['instants'],
                       top_dz=found['shift'][2]-offset[2])
    if unit['axis'] is not None:
        across = np.array([-unit['axis'][1], unit['axis'][0]])
        row.update(across=float(best[:2] @ across), axis_x=float(unit['axis'][0]), axis_y=float(unit['axis'][1]), horizontal=abs(float(best[:2] @ across)))
        if halves:
            row['half_gap'] = abs(float((halves[0]-halves[1])[:2] @ across))
    else:
        row['horizontal'] = float(np.hypot(*best[:2]))
        if halves:
            row['half_gap'] = float(np.hypot(*(halves[0]-halves[1])[:2]))
    if truth is not None:
        row.update(true_dx=-offset[0], true_dy=-offset[1], true_dz=-offset[2], true_turn=-angle)
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--passes', type=Path, required=True, help='Folder with asm/ and material/')
    ap.add_argument('--triangles', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--jitter', type=int, help='Test: move and turn every object by known amounts, with this seed')
    ap.add_argument('--only', nargs='*', help='Families to measure')
    ap.add_argument('--jobs', type=int, default=28)
    opts = ap.parse_args()
    cv2.setNumThreads(1)   # before the fork: OpenCV's own threads would deadlock the workers
    views = load(opts.passes/'asm/rendered.json')
    prepare_grids(views)
    items, names, asm = units(opts.triangles)
    table = load(opts.passes/'asm/assemblies.json')
    where = {n: i for i, n in enumerate(table) if n}
    items = [u for u in items if u['name'] in where and (not opts.only or u['family'] in opts.only)]
    for u in items:
        u['index'] = where[u['name']]-1
    # Grey tone and tint per material; the empty background is unlike all of them.
    materials = {r['name']: r['base'] for r in load(opts.passes/'material/materials.json') if r}
    rgb = np.array([[0, 0, 0]]+[materials.get(n) or [.05, .05, .05] for n in names[1:]], 'f')
    code = np.where(rgb <= .0031308, 12.92*rgb, 1.055*np.maximum(rgb, 1e-9)**(1/2.4)-.055).astype('f')
    tone = cv2.cvtColor(code[None], cv2.COLOR_RGB2Lab)[0]
    tone[0] = [-120, 0, 0]
    # The same material in four strengths of sunlight, for the turn.
    linear = np.concatenate([rgb*(.45+.78*(k+.5)/4) for k in range(4)])
    code = np.where(linear <= .0031308, 12.92*linear, 1.055*np.maximum(linear, 1e-9)**(1/2.4)-.055).astype('f')
    shaded = np.zeros((4*len(rgb)+1, 3), 'f')
    shaded[1:] = cv2.cvtColor(code[None], cv2.COLOR_RGB2Lab)[0].reshape(4, -1, 3).transpose(1, 0, 2).reshape(-1, 3)
    shaded[0] = [-40, 0, 0]
    truth = [None]*len(items)
    if opts.jitter is not None:
        rng = np.random.default_rng(opts.jitter)
        truth = [(float(rng.uniform(-15, 15)) if u['facing'] else 0.,
                  np.r_[rng.uniform(-.25, .25, 2), rng.uniform(-.1, .1)]) for u in items]
    SHARED.update(items=items, truth=truth, views=views, asm=opts.passes/'asm', tone=tone, shaded=shaded)
    with ProcessPoolExecutor(opts.jobs, mp_context=get_context('fork')) as pool:
        rows = list(pool.map(fit, range(len(items)), chunksize=2))
    rows.sort(key=lambda r: r['unit'])
    opts.output.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    name = 'objects.csv' if opts.jitter is None else f'objects_jitter{opts.jitter}.csv'
    with (opts.output/name).open('w', newline='') as file:
        writer = csv.DictWriter(file, fields)
        writer.writeheader()
        writer.writerows([{k: round(float(x), 4) if isinstance(x, (float, np.floating)) else x for k, x in r.items()} for r in rows])
    print(len(rows), 'units,', sum('score' in r for r in rows), 'fitted')


if __name__ == '__main__':
    main()
