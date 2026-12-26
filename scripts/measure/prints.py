"""Pictures for cloths, banners and posters, made from our own photos: layout/fitted/prints/<sheet>.png and sheets.json.

    .venv/bin/python scripts/measure/prints.py --sheet front_print

layout/placements/prints.json lists the panels of every sheet by hand: where the panel is, and which photos show it.

    line, height     the panel is upright between two MAP points, from left to right as its public side is seen; height = MAP z of foot and top
    facade           number of the row in facades of site.json whose wall it is: the panel then follows the bend of that wall
    corners          or: its four corners in MAP metres, lower left, lower right, upper right, upper left, for a panel that hangs askew
    margin           metres of wall beside the picture, left, below, right, above, that are read as well, for `known`, and then cut off
    views            [camera, first g, last g] of the July passes that show it; a fourth number n takes every nth photo only. Beside `step` when
                     all panels have the same
    november         the same for passes of the November drive, where July shows it badly and the same picture hung there in November
    each             number of photos taken from every pass at one place. Passes that look from different sides leave out what stands in front.
                     Without it the best photos of all passes together are taken.
    top, foot        upper and lower edge of a cloth inside the panel: [metres across, MAP z], straight between these points
    clear            [[outline], [numbers of passes]]: here only these passes are used, counted from 0, because something real hides the rest
    light            picture of the light on the folds of a cloth, written by scripts/measure/cloth_folds.py. It is taken off the print,
                     because the mesh has these folds itself.
    gloss            light that the smooth side of the panel mirrors everywhere, as a base colour. It is taken off, because the
                     renderer adds it again.
    drop             photos that show it badly, as "g_cam", those of November as "n24_g_cam"
    align            true: the photos are first laid onto each other. For small panels seen from near, where poses are off by a letter's stroke
    cover            {photo: outline} where a post or the like stands in front of the panel in that photo. Needed when it covers the same place
                     in most photos; only together with `align`
    even             metres: over this length the light on the plain ground of the panel is evened out, so that no shade stays in the print.
                     The `known` places must then all lie on this ground
    veil             [red, green, blue] haze over the whole panel, linear and on the scale of the base colours: how much too light its black
                     print comes out. The `known` ground keeps its colour
    shade            {"across": [from, to], "rows": [heights]} for an upright shadow that lies at the same place in all photos. It is read along
                     rows where the print has one colour from side to side, and taken out in between
    fade             {"across": [from, to], "rows": [heights], "end": height} for blue shade light that grows towards the foot of a cloth. At each of
                     these heights the plain cloth between the two places gets its `known` colour; from `end` upwards nothing changes
    ring             outline of the cloth where it does not fill the panel. Outside it the colour of its edge goes on, and does not count
                     in the average of the sheet
    known            [across, up, colour] in metres from the lower left corner: places whose base colour is known, as a name of the palette or
                     as six hexadecimal digits. They set
                     the brightness of the sheet, one factor per colour channel. A panel without them takes the factor of its sheet.
    white            true, beside `step`: white pictures in the sun. An overexposed photo then counts as a witness for white,
                     but the value comes from the photos that are not overexposed there

`best` beside `step` is the number of photos that count at each place (9). `align` and `even` may stand there too, for all panels.
Every photo is laid onto the panel and brought to the brightness of the others. What stands in front of the panel lies elsewhere in
every photo, so the middle value of the best photos leaves it out. A shadow, a fold or a person that never moves stays: name its
outline under `patch` and what to put there: [[outline], "median"] smooths over it, [[outline], 0.2] too, but only
over 0.2 m, [[outline], [across, up]] copies the place shifted by so many metres, in the light of its
new surroundings, and [[outline], {"light": [4.2, 3.3, 2.8]}] multiplies red, green and blue, for a shadow with a sharp edge.
"""
import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np

from edge_ortho import hoods, july_views, november_views, project
from mcity import DRIVE, ROOT

PLAN = ROOT/'layout/placements/prints.json'
OUT = ROOT/'layout/fitted/prints'
# Light that each camera keeps towards the picture corner: exp(a r^2 + b r^4), r = 1 in the corner. Measured on the July asphalt.
FALLOFF = {0: (-.498, -.464), 1: (-.943, -.199), 2: (-.767, -.401), 3: (-.801, -.342), 5: (-.502, -.141)}
# July frames whose camera height is wrong by 3 to 8 cm.
WRONG = [(4972, 5006), (1733, 1765), (1420, 1452), (5188, 5210), (2345, 2363)]


def linear(v):
    return np.where(v <= .04045, v/12.92, ((v+.055)/1.055)**2.4)


def display(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= .0031308, v*12.92, 1.055*v**(1/2.4)-.055)


def points(panel, step):
    """Grid of points on the panel, first row at the top, and its normal."""
    if 'corners' in panel:
        a, b, c, d = np.array(panel['corners'], float)
    else:
        (p, q), (low, high) = np.array(panel['line'], float), panel['height']
        a, b, c, d = np.r_[p, low], np.r_[q, low], np.r_[q, high], np.r_[p, high]
    left, foot, right, head = panel.get('margin', (0, 0, 0, 0))
    x, y = (b-a)/np.linalg.norm(b-a), (d-a)/np.linalg.norm(d-a)
    a, b, c, d = a-left*x-foot*y, b+right*x-foot*y, c+right*x+head*y, d-left*x+head*y
    wide, tall = np.linalg.norm(b-a), np.linalg.norm(d-a)
    n, m = round(wide/step), round(tall/step)
    u, v = np.meshgrid((np.arange(n)+.5)/n, 1-(np.arange(m)+.5)/m)
    u, v = u[..., None], v[..., None]
    grid = (1-v)*((1-u)*a+u*b)+v*((1-u)*d+u*c)
    normal = np.cross(b-a, d-a)
    normal /= np.linalg.norm(normal)
    if 'facade' in panel:
        top, _, _, high, _, bend = json.loads((ROOT/'layout/placements/site.json').read_text())['facade_sections'][panel['facade']][0][1:]
        at, foot, head = np.array(bend).T
        t = np.clip((grid[..., 2]-top+high-.08)/(high-.08), 0, 1)
        out = (1-t)*np.interp(u[..., 0]*wide, at, foot)+t*np.interp(u[..., 0]*wide, at, head)
        grid = grid+out[..., None]*normal
    return grid, normal


def which(v, passes):
    """Number of the pass that a photo belongs to."""
    return next((i for i, (c, a, b, *n) in enumerate(passes) if v['cam'] == c and a <= v['g'] <= b and (v['g']-a) % (n or [1])[0] == 0), None)


def fetch(grid, normal, views):
    """Every photo laid onto the panel: linear colours, weights, overexposed places, and how squarely it looks at the panel. The weight
    grows with the detail that the photo shows."""
    out = []
    for v in views:
        eye = v['pose'][:3, 3]
        d = eye-grid
        r = np.linalg.norm(d, axis=-1)
        front = (d @ normal)/r
        uv, z = project(grid.reshape(-1, 3), v['pose'], *v['lens'])
        uv = uv.reshape(*r.shape, 2)
        ok = (z.reshape(r.shape) > .5) & (front > .2) & (uv > 4).all(-1) & (uv < [1915, 1195]).all(-1)
        mask = v['mask']
        if mask is not None:
            q = np.rint(np.clip(uv, 0, [1919, 1199])).astype(int)
            ok &= mask[q[..., 1], q[..., 0]] == 0
        if ok.mean() < .02:
            continue
        if 'image' not in v:
            v['image'] = cv2.imread(v['file'])
        k, lost = v['lens'][0], (0, 0) if v['hood'] == 'n24' else FALLOFF[v['cam']]
        half = np.hypot(960, 600)
        s = ((uv-[k[0, 2], k[1, 2]])**2).sum(-1)/half**2
        seen = cv2.remap(v['image'], uv.astype('f'), None, cv2.INTER_CUBIC)[..., ::-1]/255.
        burnt = (seen > .985).any(-1)
        colour = linear(seen)/np.exp(lost[0]*s+lost[1]*s*s)[..., None]
        out.append((v['name'], np.where(ok[..., None], colour, 0).astype('f'), (np.where(ok, front/r**2*np.where(burnt, .15, 1.), 0)).astype('f'), burnt, np.percentile(front[ok], 5)))
    return out


def settle(shots):
    """Lay the photos onto the one that looks at the panel most squarely, so that what stands out of the panel is not displaced, then move all together
    so that the middle of their shifts is zero. A photo that does not fit is left out."""
    grey = [display(s[1].mean(axis=-1)).astype('f') for s in shots]
    lead = max(range(len(shots)), key=lambda i: ((shots[i][2] > 0).mean() > .97, shots[i][4]))
    tall, wide = grey[0].shape
    turns = {}
    for i, g in enumerate(grey):
        turn, mask = np.eye(3, dtype='f'), (shots[i][2] > 0).astype('u1')
        try:
            for scale, kind in ((4, cv2.MOTION_TRANSLATION), (2, cv2.MOTION_AFFINE), (1, cv2.MOTION_HOMOGRAPHY)):
                size = np.diag([1/scale, 1/scale, 1.]).astype('f')
                small = [cv2.resize(q, None, fx=1/scale, fy=1/scale, interpolation=cv2.INTER_AREA) for q in (grey[lead], g)]
                seen = cv2.resize(mask, small[1].shape[::-1], interpolation=cv2.INTER_NEAREST)
                start = (size @ turn @ np.linalg.inv(size)).astype('f')
                start = start/start[2, 2]
                fit, found = cv2.findTransformECC(*small, start if kind == cv2.MOTION_HOMOGRAPHY else start[:2], kind,
                                                  (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 60, 1e-5), seen, 5)
                turn = (np.linalg.inv(size) @ (found if len(found) == 3 else np.r_[found, [[0, 0, 1]]]) @ size).astype('f')
        except cv2.error:
            continue
        if fit > .8:
            turns[i] = turn/turn[2, 2]
    middle = np.array([wide/2, tall/2, 1.])
    move = np.median([(t @ middle)[:2]/(t @ middle)[2]-middle[:2] for t in turns.values()], axis=0)
    back = np.array([[1, 0, -move[0]], [0, 1, -move[1]], [0, 0, 1.]])
    out = []
    for i, t in turns.items():
        colour, weight, burnt = (cv2.warpPerspective(q, t @ back, (wide, tall), flags=how | cv2.WARP_INVERSE_MAP) for q, how in
                                 zip((*shots[i][1:3], shots[i][3].astype('u1')), (cv2.INTER_CUBIC, cv2.INTER_NEAREST, cv2.INTER_NEAREST)))
        out.append((shots[i][0], np.maximum(colour, 0), weight, burnt > 0))
    return out, move


def brightness(shots, white=False):
    """Factor for every photo and colour channel that makes all photos equally bright, from a coarse grid."""
    c, w = np.stack([s[1] for s in shots]), np.stack([np.where(s[3], 0, s[2]) if white else s[2] for s in shots])
    gain = np.ones((len(c), 3), 'f')
    for _ in range(6):
        with np.errstate(all='ignore'):
            mean = np.nanmedian(np.where(w[..., None] > 0, c*gain[:, None, None], np.nan), axis=0)
        for i in range(len(c)):
            ok = (w[i] > 0) & (mean > .01).all(-1) & (c[i] > .005).all(-1)
            if ok.sum() > 30:
                gain[i] = np.median(mean[ok]/c[i][ok], axis=0)
        gain /= np.exp(np.log(gain).mean(axis=0))
    return {s[0]: g for s, g in zip(shots, gain)}


def merge(shots, gain, views, best=9, each=None, white=False):
    """One picture from many: the middle value of the best photos at each place, all equally bright."""
    shots = [s for s in shots if s[0] in gain]
    c, w = np.stack([s[1]*gain[s[0]] for s in shots]), np.stack([s[2] for s in shots])
    burnt = np.stack([s[3] for s in shots]) if white else np.zeros(w.shape, bool)
    w[burnt] /= .15
    if each:
        # The best photos of every pass, the same number from each.
        number = {v['name']: v['pass'] for v in views}
        passes = np.array([number[s[0]] for s in shots])
        groups = [np.flatnonzero(passes == p) for p in np.unique(passes)]
        order = np.concatenate([g[np.argsort(-w[g], axis=0)[:each]] for g in groups])
    else:
        order = np.argsort(-w, axis=0)[:best]
    c = np.take_along_axis(c, order[..., None], 0)
    w, burnt = np.take_along_axis(w, order, 0), np.take_along_axis(burnt, order, 0)
    # The photo whose colour lies closest to all others at this place: no mixture, so the edges of letters stay sharp.
    far = np.zeros(w.shape, 'f')
    for i in range(len(c)):
        far += np.minimum(np.abs(np.log((c+.02)/(c[i]+.02))).sum(-1), 1.)*w[i]
    far = blurred(far)
    far[w <= 0] = 1e9
    near = np.exp(-(far-far.min(axis=0))/(.12*np.maximum(w.sum(axis=0), 1e-9)))*(w > 0)
    near = near*w*np.where(burnt, .002, 1.)
    near /= np.maximum(near.sum(axis=0), 1e-12)
    return (c*near[..., None]).sum(axis=0), (w > 0).sum(axis=0)


def picture(grid, normal, views, best=9, each=None, white=False, gain=None, wide=256, rim=12):
    """The panel in strips, so that a long one needs no more memory than a short one."""
    gain = gain or brightness(fetch(grid[::6, ::6], normal, views), white)
    im, count = np.zeros(grid.shape, 'f'), np.zeros(grid.shape[:2], int)
    for x in range(0, grid.shape[1], wide):
        a, b = max(0, x-rim), min(grid.shape[1], x+wide+rim)
        shots = fetch(grid[:, a:b], normal, views)
        if shots:
            part, seen = merge(shots, gain, views, best, each, white)
            im[:, x:x+wide], count[:, x:x+wide] = part[:, x-a:x-a+wide], seen[:, x-a:x-a+wide]
    for v in views:
        v.pop('image', None)
    return im, count, gain


def aligned(grid, normal, views, step, cover, best=9, white=False):
    """The panel at once, from photos that are first laid onto each other."""
    seen = fetch(grid, normal, views)
    if not seen:
        return None, None, {}
    shots, move = settle(seen)
    print(f'{len(shots)} of {len(seen)} photos fit onto each other, moved by', np.round(move*step*100, 1), 'cm')
    for photo, _, weight, _ in shots:
        if photo in cover:
            cv2.fillPoly(weight, [np.rint([[x/step, weight.shape[0]-y/step] for x, y in cover[photo]]).astype('i4')], 0)
    gain = brightness([(n, *(q[::6, ::6] for q in rest)) for n, *rest in shots], white)
    return *merge(shots, gain, views, best, None, white), gain


def blurred(stack):
    return np.stack([cv2.GaussianBlur(q, (0, 0), 1.5) for q in stack])


def hexed(v):
    return linear(np.array(list(bytes.fromhex(v)))/255.)


def palette():
    """All colours of the scene in linear values, without Blender."""
    import ast
    out = {}
    for file, names in (('src/mcity/blender/parts.py', ('palette',)), ('src/mcity/blender/finish.py', ('COLOURS',))):
        for node in ast.parse((ROOT/file).read_text()).body:
            if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in names:
                out.update(ast.literal_eval(node.value))
    return {k: hexed(v) for k, v in out.items()}


def evened(im, pixels, ground):
    """The picture without the light and shade on its plain ground, whose colour is given. Shade changes the brightness, ink also the
    colour or by much more. Where there is little ground, as inside a large emblem, the light comes from further away."""
    light = np.zeros_like(im)
    off = np.log(np.maximum(im, 1e-4)/ground)
    for reach in (8*pixels, 4*pixels, 2*pixels, pixels, pixels):
        rest = off-light
        level = rest.mean(axis=-1)
        tint = np.abs(rest-level[..., None]).max(axis=-1)
        ink = cv2.dilate(((level < -.7) | (tint > .25)).astype('f'), np.ones((5, 5)))
        plain = np.exp(-(level/.35)**2-(tint/.1)**2)*(1-ink)
        far = np.maximum(cv2.GaussianBlur(plain, (0, 0), reach), 1e-6)[..., None]
        here = cv2.GaussianBlur(plain[..., None]*off, (0, 0), reach)/far
        trust = far/(far+.08)
        light = here*trust+light*(1-trust)
    return (im/np.exp(light)).astype('f')


def unshaded(im, step, across, rows):
    """The picture without an upright shadow: along each row the light runs straight from one side of it to the other."""
    a, b = (round(x/step) for x in across)
    side, wide = round(.03/step), np.arange(b-a)
    gain = []
    for y in sorted(rows, reverse=True):
        row = im[im.shape[0]-round((y+.015)/step):im.shape[0]-round((y-.015)/step), a-side:b+side].sum(axis=-1).mean(axis=0)
        row = cv2.blur(row[None], (5, 1))[0]
        ends = row[:side].mean(), row[-side:].mean()
        gain.append((ends[0]+(ends[1]-ends[0])*wide/(b-a))/row[side:-side])
    at = im.shape[0]-np.array(sorted(rows, reverse=True))/step
    gain = np.stack([np.interp(np.arange(im.shape[0]), at, g) for g in np.array(gain).T], axis=1)
    im = im.copy()
    im[:, a:b] *= gain[..., None].astype('f')
    return im


def patched(im, panel, step, lit=True):
    """Places filled from beside them. lit: the light on the panel changes from place to place, so a copy takes the light around its new place."""
    for outline, what in panel.get('patch', []):
        if what == 'median' or isinstance(what, float):
            size = 61 if what == 'median' else 2*round(what/step/2)+1
            fill = cv2.medianBlur((display(im)*255).astype('u1'), size)
            fill = linear(fill/255.).astype('f')
        elif isinstance(what, dict):
            fill = im*np.float32(what['light'])
        else:
            fill = np.roll(im, (round(-what[1]/step), round(what[0]/step)), (0, 1))
            mask = (inside(outline, step, im.shape, .1) > .5).astype('u1')
            near = (cv2.dilate(mask, np.ones((25, 25))) > 0) & (cv2.dilate(mask, np.ones((7, 7))) == 0)
            if lit:
                fill = fill*np.median(np.maximum(im[near], 1e-3)/np.maximum(fill[near], 1e-3), axis=0)
        soft = inside(outline, step, im.shape)[..., None]
        im = im*(1-soft)+fill*soft
    return im


def faded(im, step, ground, across, rows, end):
    """The picture without the shade light at the foot of the cloth."""
    a, b = (round(x/step) for x in across)
    middle = [np.median(im[im.shape[0]-round((y+.025)/step):im.shape[0]-round((y-.025)/step), a:b].reshape(-1, 3), axis=0) for y in rows]
    up = (im.shape[0]-np.arange(im.shape[0])-.5)*step
    gain = np.stack([np.interp(up, [*rows, end], [*(np.log(ground[c]/m[c]) for m in middle), 0.]) for c in range(3)], axis=-1)
    return (im*np.exp(gain)[:, None]).astype('f')


def framed(im, panel, step):
    """The picture with its edge colours carried on outside the cloth, and the mask of the cloth."""
    mask = np.full(im.shape[:2], 255, 'u1')
    if 'ring' in panel:
        mask[:] = 0
        cv2.fillPoly(mask, [np.rint([[x/step, im.shape[0]-y/step] for x, y in panel['ring']]).astype('i4')], 255)
        near = cv2.distanceTransformWithLabels(255-mask, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)[1]
        colour = np.zeros((near.max()+1, 3), 'f')
        colour[near[mask > 0]] = im[mask > 0]
        im = colour[near]
    return im, mask > 0


def pack(sizes, wide):
    """Place of every panel on the sheet, in rows, tallest first, with a border of 4 pixels."""
    at, x, y, row = {}, 4, 4, 0
    for name, (h, w) in sorted(sizes.items(), key=lambda q: (-q[1][0], q[0])):
        if x+w+4 > wide:
            x, y, row = 4, y+row+4, 0
        at[name], x, row = (x, y), x+w+4, max(row, h)
    return at, y+row+4


def ready(views, lens, name):
    """Photos with their name, lens and mask of the car."""
    masks = hoods(views)
    return [dict(v, name=name.format(**v), lens=lens[v['cam']], mask=masks[v['cam']]) for v in views]


def july():
    """All July photos that are not held out and whose camera height is right, each with its instant."""
    views, lens = july_views(0.)
    with (DRIVE/'index/frames.csv').open() as f:
        where = {}
        for g, row in enumerate(csv.DictReader(f)):
            local = row.get('t') or row.get('frame') or row.get('local')
            where[f"{row['chunk']}/{int(local):03d}"] = g
    for v in views:
        p = Path(v['file'])
        v['g'] = where[f"{p.parents[4].name}/{p.stem.split('_')[0]}"]
    return ready([v for v in views if not any(a <= v['g'] <= b for a, b in WRONG)], lens, '{g}_{cam}')


def november():
    """All November photos that are not held out."""
    return ready(*november_views(0.), 'n24_{g}_{cam}')


def chosen(views, passes, drop=()):
    """The photos of these passes, each with the number of its pass."""
    out = [dict(v, **{'pass': which(v, passes)}) for v in views if v['name'] not in drop]
    return [v for v in out if v['pass'] is not None]


def inside(outline, step, shape, soft=3.):
    """Weight 0 to 1 of an outline in metres across and up, with a soft edge."""
    mask = np.zeros(shape[:2], 'u1')
    cv2.fillPoly(mask, [np.rint([[x/step, shape[0]-y/step] for x, y in outline]).astype('i4')], 255)
    return cv2.GaussianBlur(mask.astype('f')/255., (0, 0), soft)


def cut(im, panel, step):
    """What lies above the upper and below the lower edge of a cloth takes the colour of its edge."""
    x, up = (np.arange(im.shape[1])+.5)*step, lambda rows: np.interp(x, *np.array(rows).T)-panel['height'][0]
    high, low = up(panel['top']), up(panel['foot'])
    v = np.arange(im.shape[0])[:, None]
    a, b = np.ceil(im.shape[0]-high/step+.5), np.floor(im.shape[0]-low/step-1.5)
    return im[np.clip(v, a, b).astype(int), np.arange(im.shape[1])[None]]


def make(name):
    plan = json.loads(PLAN.read_text())[name]
    step, colours = plan['step'], palette()
    colour = lambda c: colours[c] if c in colours else hexed(c)
    views = july()
    late = november() if any('november' in p for p in plan['panels'].values()) else []
    done, gains = {}, []
    for key, panel in plan['panels'].items():
        drop = panel.get('drop', [])
        use = chosen(views, panel.get('views', plan.get('views', [])), drop)+chosen(late, panel.get('november', []), drop)
        grid, normal = points(panel, step)
        best, white = plan.get('best', 9), plan.get('white', False)
        if panel.get('align', plan.get('align')):
            im, count, shots = aligned(grid, normal, use, step, panel.get('cover', {}), best, white)
        else:
            im, count, shots = picture(grid, normal, use, best, panel.get('each'), white)
        if not shots:
            raise ValueError(f'{name}/{key}: no photo of {len(use)} shows the panel')
        if 'shade' in panel:
            im = unshaded(im, step, **panel['shade'])
        for outline, passes in panel.get('clear', []):
            soft = inside(outline, step, im.shape)
            rows, cols = (slice(q.min(), q.max()+1) for q in np.nonzero(soft > .002))
            part, seen, _ = picture(grid[rows, cols], normal, [v for v in use if v['pass'] in passes], each=4, gain=shots)
            soft = (soft[rows, cols]*(seen > 0))[..., None]
            im[rows, cols] = im[rows, cols]*(1-soft)+part*soft
        if 'light' in panel:
            light = cv2.imread(str(OUT/panel['light']), 0)/128.
            im /= cv2.resize(light, im.shape[1::-1], interpolation=cv2.INTER_CUBIC)[..., None]
        left, foot, right, head = (round(q/step) for q in panel.get('margin', (0, 0, 0, 0)))
        spots = [(im[max(0, round(im.shape[0]-foot-(y+.06)/step)):round(im.shape[0]-foot-(y-.06)/step),
                     max(0, round(left+(x-.06)/step)):round(left+(x+.06)/step)].reshape(-1, 3), colour(c)) for x, y, c in panel.get('known', [])]
        im, count = (q[head:len(q)-foot, left:q.shape[1]-right] for q in (im, count))
        if reach := panel.get('even', plan.get('even')):
            ground = np.median(np.concatenate([s for s, _ in spots] or [im.reshape(-1, 3)]), axis=0)
            im = evened(im, reach/step, ground)
            spots = [(ground, c) for _, c in spots]
        factor = [c/np.median(np.atleast_2d(s), axis=0) for s, c in spots]
        if factor:
            factor = np.median(factor, axis=0)
            if 'veil' in panel:
                veil, ground = np.array(panel['veil']), np.median([c for _, c in spots], axis=0)
                im = ((im-veil/factor)*ground/(ground-veil)).clip(0).astype('f')
            gains.append(factor)
        done[key] = im, factor
        print(f'{name}/{key}: {len(shots)} photos, {np.percentile(count, 5):.0f} to {np.percentile(count, 95):.0f} per place, unseen {(count == 0).mean():.1%}, factor',
              np.round(factor, 2) if len(factor) else 'of the sheet', flush=True)
    common = np.median(gains, axis=0) if gains else np.ones(3)
    done = {k: im*(f if len(f) else common) for k, (im, f) in done.items()}
    done = {k: np.maximum(im-plan['panels'][k]['gloss'], .004) if 'gloss' in plan['panels'][k] else im for k, im in done.items()}
    for k, im in done.items():
        if 'fade' in plan['panels'][k]:
            done[k] = faded(im, step, colour(plan['panels'][k]['known'][0][2]), **plan['panels'][k]['fade'])
    done = {k: patched(im, plan['panels'][k], step, not plan['panels'][k].get('even', plan.get('even'))) for k, im in done.items()}
    done = {k: cut(im, plan['panels'][k], step) if 'foot' in plan['panels'][k] else im for k, im in done.items()}
    cloth = {}
    for k, im in done.items():
        done[k], cloth[k] = framed(im, plan['panels'][k], step)
    wide = plan.get('wide') or max(im.shape[1] for im in done.values())+8
    at, tall = pack({k: im.shape[:2] for k, im in done.items()}, wide)
    sheet = np.full((tall, wide, 3), np.mean([im.mean(axis=(0, 1)) for im in done.values()], axis=0))
    for k, im in done.items():
        x, y = at[k]
        h, w = im.shape[:2]
        sheet[y-4:y+h+4, x-4:x+w+4] = cv2.copyMakeBorder(im.astype('f'), 4, 4, 4, 4, cv2.BORDER_REPLICATE)
    OUT.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUT/f'{name}.png'), np.rint(display(sheet)*255).astype('u1')[..., ::-1])
    file = OUT/'sheets.json'
    known = json.loads(file.read_text()) if file.exists() else {}
    known[name] = dict(size=[wide, tall], average=[round(float(v), 4) for v in np.mean(np.concatenate([im[cloth[k]] for k, im in done.items()]).clip(0, 1), axis=0)],
                       panels={k: [round(v, 5) for v in (at[k][0]/wide, 1-(at[k][1]+im.shape[0])/tall, (at[k][0]+im.shape[1])/wide, 1-at[k][1]/tall)] for k, im in done.items()})
    file.write_text('{\n'+',\n'.join(f' {json.dumps(k)}: {json.dumps(v)}' for k, v in sorted(known.items()))+'\n}\n')
    print(f'{name}: {wide} x {tall}, average', known[name]['average'])


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--sheet', required=True, help='name of a sheet in layout/placements/prints.json')
    make(ap.parse_args().sheet)
