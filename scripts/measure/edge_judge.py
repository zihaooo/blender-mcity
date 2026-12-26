"""Asks the other photos of a drive why an edge found by edge_find.py is off: is it misplaced, or is the ground at the wrong height?

.venv/bin/python scripts/measure/edge_judge.py FOUND VIEWS.json RENDERS OUT.json [--all] [--drive fns|n24] [--jobs 10]

FOUND is the output folder of edge_find.py, VIEWS and RENDERS are those it was made with. A place is one feature within 2 m, from all views; with
--all it is every named edge that the views show, one per 1.5 m and direction. Up to 8 points of a place are taken. The strip of ground across each
point is cut out of the render and looked for in every photo within 12 m, 25 cm to both sides. Each photo gives a shift e (cm, across the edge) and the
slope of its view:  e = place + height * slope.  Views from both sides separate the two. Every passage and side counts alike.

The photos of VIEWS themselves are left out, so they stay a test. Verdicts: "fits" (the other photos agree with the layout within 1.5 cm), "place",
"height", "both", "open" (too few photos, or passages that contradict each other).

OUT.json: places, and rows (place, x, y, z, east, north, instant, camera, shift in cm, slope, match, px per 5 mm), the input of edge_grade.py.

Measured on known errors: a line moved by 3 cm is read as 3.1 cm (worn paint 2.3), ground changed by 2 cm as 1.9, unchanged ground as 0.0. A single
place that is right is still called off by more than 2 cm in about one case of five, and at curbs, which have several parallel edges, in most. So
heights are taken from many edges at once (edge_grade.py), and no line is moved before edge_look.py shows it."""
import argparse
import csv
import json
import pickle
import re
from collections import Counter
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np

import edge_ortho
from edge_find import light
from edge_place import Top
from mcity import ROOT
from mcity.camera import render_to_photo, view_camera
from mcity.review import stem

cv2.setNumThreads(1)                                   # before the first picture: its threads do not survive the split into processes
STEP = .005                                            # m
ACROSS, ALONG = np.arange(-.45, .4501, STEP), np.linspace(-.12, .12, 7)
MID, HALF, MOST = len(ACROSS)//2, int(.18/STEP), int(.25/STEP)      # middle of the strip, half of the compared piece, farthest shift
NEAR = 12.                                             # m


def found_places(problems):
    """Problems of one feature within 2 m belong together; the closest view leads."""
    groups = []
    for o in sorted(problems, key=lambda o: o['far']):
        near = (g for g in groups if g[0]['name'] == o['name'] and min(np.hypot(*(np.array(q['at'])-o['at'])) for q in g) < 2.)
        g = next(near, None)
        if g is None:
            groups.append([o])
        else:
            g.append(o)
    out = []
    for g in groups:
        o, s = g[0], SAMPLES[g[0]['view']]
        x0, y0, x1, y1 = o['box']
        px = s['px']
        i = np.flatnonzero(s['good'] & (s['name'] == o['name']) & (px[:, 0] >= x0) & (px[:, 0] <= x1) & (px[:, 1] >= y0) & (px[:, 1] <= y1) & (abs(s['shift']) > 1.5))
        p, d, keep = s['xy'][i], s['side'][i], []
        middle = p[:, :2]-p[:, :2].mean(0) if len(i) else p[:, :2]
        t = middle @ (np.linalg.svd(middle, full_matrices=False)[2][0] if len(i) > 1 else np.array([1, 0]))
        for v in np.linspace(t.min(), t.max(), 8) if len(i) else ():
            j = int(np.argmin(abs(t-v)))
            if j not in keep and all(np.hypot(*(p[j, :2]-p[q, :2])) > .12 for q in keep):
                keep.append(j)
        out.append((g, [(p[j], d[j]) for j in keep]))
    return out


def every_place():
    """Every named edge once per 1.5 m and direction, from the closest view."""
    best = {}
    for s in SAMPLES.values():
        for j in np.flatnonzero(s['good'] & (s['name'] != '') & (s['far'] < 16) & (s['contrast'] > .03)) if s['drive'] == OPTS.drive else ():
            x, y = s['xy'][j, :2]
            between = '|'.join(sorted(map(str, s['surf'][j])))
            name = 'border '+between if s['name'][j].startswith('border') else s['name'][j]
            key = name, int(x//1.5), int(y//1.5), int(round(np.degrees(np.arctan2(*s['side'][j]))/45)) % 4
            if key not in best or s['far'][j] < best[key][0]:
                best[key] = s['far'][j], s['stem'], j, between
    out = []
    for (name, *_), (far, view, j, between) in sorted(best.items(), key=lambda q: q[1][1]):
        s = SAMPLES[view]
        at = [round(float(q), 1) for q in s['xy'][j, :2]]
        out.append(([dict(name=name, between=between, at=at, ground=[*at, *at], view=view, px=float(s['shift'][j]), cm=float(s['cm'][j]), far=float(far))],
                    [(s['xy'][j], s['side'][j])]))
    return out


def strips(points):
    """The ground across every point as it is drawn: places and heights."""
    centre = np.array([p[:2]+ACROSS[::4, None]*d for p, d in points])
    z = Top()(centre.reshape(-1, 2)).reshape(len(points), -1)
    out = []
    for (p, d), h in zip(points, z):
        h = np.interp(ACROSS, ACROSS[::4], np.where(np.isfinite(h), h, p[2]))
        out.append((p[:2]+ACROSS[:, None, None]*d+ALONG[None, :, None]*np.array([d[1], -d[0]]), np.repeat(h[:, None], len(ALONG), 1)))
    return out


def seen(q, z, pose, lens):
    """Pixels of a strip in a photo and photo pixels per step; None where it is not fully in the picture."""
    uv, depth = edge_ortho.project(np.c_[q.reshape(-1, 2), z.reshape(-1)], pose, *lens)
    uv = uv.reshape(len(ACROSS), len(ALONG), 2).astype('f')
    if (depth < .6).any() or (uv < 3).any() or (uv > [1916, 1196]).any():
        return None, 0
    return uv, np.linalg.norm(uv[-1, 3]-uv[0, 3])/(len(ACROSS)-1)


def blur(q, sigma):
    return cv2.GaussianBlur(q.reshape(-1, 1).astype('f'), (1, 0), 0., sigmaY=float(sigma))[:, 0]


def prepare(places):
    """The strips with their look in the render."""
    out, last = [], None
    flat = sorted(((k, g[0]['view'], q) for k, (g, points) in enumerate(places) for q in points), key=lambda f: f[1])      # each render is read once
    for (k, name, (p, d)), (q, z) in zip(flat, strips([f[2] for f in flat])):
        view = VIEWS[name]
        lens = view_camera(view)
        if name != last:
            picture, last = light(render_to_photo(cv2.imread(str(OPTS.renders/(name+'.png'))), view['cam'], lens)), name
        uv, px = seen(q, z, np.array(view['pose']), lens(view['cam']))
        if uv is not None:
            out.append(dict(place=k, p=p, d=d, q=q, z=z, px=px, look=cv2.remap(picture, uv[..., 0], uv[..., 1], cv2.INTER_LINEAR).mean(1)))
    return out


def instants(photos):
    """Drive instant of every photo."""
    if OPTS.drive == 'fns':
        rows = csv.DictReader(open(ROOT/'data/mcity_fns/index/frames.csv'))
        number = {(r['chunk'], int(r['t'])): int(r['g']) for r in rows}
        return [number[next(p for p in Path(v['file']).parts if re.match(r'fns_\d+_\d+', p)), int(Path(v['file']).stem.split('_')[0])] for v in photos]
    from mcity import n24
    stamps = np.array([int(r['stamp_ns']) for r in n24.frames()])
    return [int(abs(stamps-int(Path(v['file']).stem)).argmin()) for v in photos]


def look(i):
    """All strips that photo i shows: rows (point, instant, camera, shift, slope, match, px)."""
    v, eye, hood = PHOTOS[i], PHOTOS[i]['pose'][:3, 3], HOODS[PHOTOS[i]['cam']]
    d = PLACE[:, :2]-eye[:2]
    r = np.hypot(*d.T)
    picture, out, tries = None, [], np.arange(-MOST, MOST+1)
    for k in np.flatnonzero((r < NEAR) & (r > .8) & (d @ v['pose'][:2, 2] > -1)):
        s = POINTS[k]
        uv, px = seen(s['q'], s['z'], v['pose'], LENS[v['cam']])
        if px < .2 or hood is not None and np.asarray(hood)[uv[..., 1].astype(int), uv[..., 0].astype(int)].any():
            continue                                   # coarser than 2.5 cm per pixel, or behind the hood
        if picture is None:
            picture = cv2.imread(str(v['file']))
        photo = blur(light(cv2.remap(picture, uv[..., 0], uv[..., 1], cv2.INTER_LINEAR)).mean(1), .8)
        render = blur(s['look'], np.sqrt(max(max(.6, .6/px)**2-(.6/s['px'])**2, .2)))[MID-HALF:MID+HALF+1]
        render = render-render.mean()
        part = np.array([photo[MID-HALF+e:MID+HALF+1+e] for e in tries])
        part = part-part.mean(1, keepdims=True)
        same = (part*render).mean(1)/(part.std(1)*render.std()+1e-6)
        j = int(same.argmax())
        other = np.where(abs(np.arange(len(same))-j) > 12, same, -1).max()
        if j in (0, len(same)-1) or same[j] < .85 or other > same[j]-.05 or not .3 < part[j].std()/(render.std()+1e-6) < 4 or part[j].std() < .015:
            continue
        a, b, c = same[j-1:j+2]
        e = (j-MOST+.5*(a-c)/(a-2*b+c-1e-9))*STEP*100
        out.append((k, WHEN[i], int(v['cam']), float(e), float((s['p'][:2]-eye[:2]) @ s['d']/(eye[2]-s['p'][2])), float(same[j]), float(px)))
    return out


def solve(r):
    """Place and height of one place from its rows, each passage and side with the same weight, single bad readings held down."""
    r = r[np.argsort(r[:, 1])]
    passage = np.r_[0, np.cumsum(np.diff(r[:, 1]) > 60)].astype(int)
    group = passage*20+np.clip(np.round(r[:, 4]/1.2), -8, 8).astype(int)
    w0 = np.array([(group == u).sum()**-.5 for u in group])

    def fit(a):
        w = w0
        for _ in range(15):
            x = np.linalg.lstsq(a*w[:, None]**.5, r[:, 3]*w**.5, rcond=None)[0]
            left = abs(r[:, 3]-a @ x)
            w = w0/np.maximum(1, left/.8)
        return x, float(np.average(left, weights=w0))
    one, slope = np.ones((len(r), 1)), r[:, 4:5]
    (place,), left_place = fit(one)
    (height,), left_height = fit(slope)
    (e, h), left_both = fit(np.c_[one, slope])
    each = [(int(r[passage == q, 1].min()), int((passage == q).sum()), round(float(np.median(r[passage == q, 3])), 1),
             round(float(np.median((r[:, 3]-h*r[:, 4])[passage == q])), 1)) for q in np.unique(passage)]
    return dict(n=len(r), now=float(np.average(abs(r[:, 3]), weights=w0)), place=float(place), left_place=left_place, height=float(height), left_height=left_height,
                both=[float(e), float(h)], left_both=left_both, slopes=[float(np.percentile(r[:, 4], q)) for q in (10, 90)], passages=each)


def verdict(s):
    each = np.array([q[2] for q in s['passages'] if q[1] > 2])
    if abs(s['place']) < 1.5 and s['now'] < 2.2:
        return 'fits'
    if s['left_place'] < s['left_both']+.35 and abs(s['place']) >= 1.5:
        out = 'place'
    elif s['left_height'] < s['left_both']+.3 and abs(s['height']) > .7:
        return 'height'
    elif s['slopes'][1]-s['slopes'][0] > 1.5:
        out = 'both'
    else:
        return 'open: one side'
    return 'open: passages differ' if len(each) > 1 and np.ptp(each) > max(3, 2*abs(s['place'])) else out


def report(group, k, rows):
    """One place with its verdict."""
    d = [q['d'] for q in POINTS if q['place'] == k]
    out = dict(id=k, name=group[0]['name'], between=group[0]['between'], at=group[0]['at'],
               ground=[f(q['ground'][i] for q in group) for i, f in enumerate((min, min, max, max))], views=[(q['view'], q['px'], q['cm'], q['far']) for q in group],
               side=[round(float(x), 2) for x in np.mean([e*np.sign(e @ d[0]) for e in d], 0)] if d else None)
    if len(rows) < 8:
        return out | dict(verdict='open: few photos')
    rows = rows.copy()                                 # one direction for all points of the place
    rows[:, 3:5] *= np.array([np.sign(POINTS[int(q)]['d'] @ d[0]) for q in rows[:, 0]])[:, None]
    s = solve(rows)
    return out | s | dict(verdict=verdict(s))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('found', 'views', 'renders', 'out'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--all', action='store_true', help='every named edge, not only the problems')
    parser.add_argument('--drive', choices=('fns', 'n24'), default='fns')
    parser.add_argument('--gap', type=float, default=.35, help='least way of the car between two photos, m')
    parser.add_argument('--jobs', type=int, default=10)
    OPTS = parser.parse_args()
    SAMPLES = {s['stem']: s for s in pickle.loads((OPTS.found/'samples.pkl').read_bytes())}
    VIEWS = {stem(v): v for v in json.loads(OPTS.views.read_text())}
    places = every_place() if OPTS.all else found_places(json.loads((OPTS.found/'problems.json').read_text()))
    POINTS = prepare(places)
    PLACE = np.array([q['p'] for q in POINTS]).reshape(-1, 3)
    PHOTOS, LENS = (edge_ortho.july_views if OPTS.drive == 'fns' else edge_ortho.november_views)(OPTS.gap)
    PHOTOS = edge_ortho.steady(PHOTOS)
    HOODS, WHEN = edge_ortho.hoods(PHOTOS), instants(PHOTOS)
    test = {(v['g'], v['cam']) for v in VIEWS.values() if v.get('drive', 'fns') == OPTS.drive}
    near = [i for i, v in enumerate(PHOTOS) if (WHEN[i], int(v['cam'])) not in test and len(PLACE)
            and np.hypot(*(PLACE[:, :2]-v['pose'][:2, 3]).T).min() < NEAR]
    with get_context('fork').Pool(OPTS.jobs) as pool:
        rows = np.array(sorted(r for o in pool.imap_unordered(look, near, chunksize=8) for r in o)).reshape(-1, 7)
    of = np.array([q['place'] for q in POINTS])
    out = [report(g, k, rows[of[rows[:, 0].astype(int)] == k]) for k, (g, _) in enumerate(places)]
    listed = [(int(of[int(r[0])]), *(round(float(x), 3) for x in (*PLACE[int(r[0])], *POINTS[int(r[0])]['d'])), *r[1:].tolist()) for r in rows]
    OPTS.out.write_text(json.dumps(dict(places=out, rows=listed)))
    print(len(places), 'places,', len(POINTS), 'points,', len(near), 'photos,', len(rows), 'readings;', dict(Counter(o['verdict'] for o in out)))
