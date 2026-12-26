"""Find the joints and paving seams of layout/pavement_joints.json in overhead maps of both drives and write layout/fitted/pavement_joints.json.

The hand file gives rules (first and spacing), readings and lines to about 10 cm. A straight joint is moved and turned to the darkest thin line within SEARCH of
its place, in each drive on its own. It counts as seen where both drives agree within 3 cm, or where one of them shows it clearly. July gives the place wherever it
shows the joint, because the drives differ by a few centimetres. Long lines and seams are followed along their length and smoothed. A joint that is not found
again stays where the hand file has it: "seen" is then "hand" for a reading and "rule" for a place that only follows the spacing. A seam, and a joint between two
surfaces, is written only where the maps show it: where paint covers a seam there is a gap. Joints of a group with "kept" are not searched: they were read in
photos taken along the joint, because the ground of the mesh has a wrong height there and the maps show them turned.
The width of a line is the light it has more than the paving beside it, or less, divided by the contrast of its look; see strength, rims and widths.

The maps come from edge_ortho.py --resolution 80 --lift 0 .115, once per drive: the first height is the road, the second curbs and walks.
  joints.py --road JULY.npy NOVEMBER.npy --raised JULY.npy NOVEMBER.npy
  joints.py --kept NAME ...      only puts these groups with "kept" anew into the fitted file, after a change by hand; needs no maps
"""
import argparse
import json
from pathlib import Path
import sys

import cv2
import numpy as np
from scipy.interpolate import CubicSpline, LSQUnivariateSpline
from scipy.ndimage import gaussian_filter1d, uniform_filter1d
from scipy.spatial import cKDTree
import shapely as sh
from shapely.ops import substring

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT)]
from mcity import BACKBONE
from components.road.surface.edges import DATA, knots, sideways, stations
from components.road.surface.layout import outlines
from components.road.detail.joint.shapes import STEP, border, runs

HAND, FITTED = ROOT/'layout/pavement_joints.json', ROOT/'layout/fitted/pavement_joints.json'
X0, Y0 = -52, -42            # south-west corner of the maps
PIXEL = 1/80
SEARCH, REACH = .15, .30     # how far a joint and a seam may lie from the hand file, metres
ALONE = .08                  # the same for a joint that only one drive shows: farther away it is mostly a rail, a post or a shadow
TURN = .20                   # how far a joint may turn: difference between its two ends
# Least darkness against the darker side, as a share of the brightness. Halfway between two joints, where nothing is, 0 to 17 % of the places on slabs and
# walks pass, 12 % on curbs and 40 % on the narrow south strip beside grass; at the joints 84 to 100 % where nothing stands on them.
TWO, ONE, LONG = .012, .020, .015     # a joint in both drives, a joint in one drive, a long joint
AGREE = .03
# Least darkness of a seam, or of a joint between two surfaces, against the darker side. 2 to 18 % of empty lines 25 cm beside such a joint pass.
EDGE = .10
BURNT = .85                  # a map this light shows no light line: the photos were burnt out there. Such a place counts as not seen
GLOW = .003                  # least light of a rim (see glow), in metres: 76 % of the borders between curb and walk have it in July, and 2 to 3 % of empty lines in the walk
BESIDE = 6.5                 # a reading of missing light counts up to this distance from the July cameras: from 6.5 to 7.25 m photos show 64 % of it, beyond 8 m 42 %
SLAB = 1.5                   # length of the pieces in which a joint is read
MANY = 10                    # least number of joints with a reading for a width of the group's own
OTHER = 2.                   # a joint this many times as strong or as weak as its group, in both drives, gets a width of its own. At 2 no joint is strong in one
                             # drive and weak in the other; most joints with smaller differences differ by chance
GAP = 3.6                    # a slab up to this long between two with a light rim gets one too
FAINT = .01                  # least weight of a point when a long line is smoothed, as darkness: without it the curve swings out where nothing dark is found
SEALED = .030                # least width of a sealed seam, metres; without a seam the measurement gives .01 to .02
SEALER = .25                 # tone of the sealer as a share of the asphalt, in photos from 3 to 5 m
DRIVES = ('July', 'November')


# ---------------------------------------------------------------- from rules to lines

def along(axis, step=STEP):
    """Points and left normals every step metres of a smooth curve through the points of axis, and their stations."""
    p = np.array(axis, float)
    s = np.r_[0, np.linalg.norm(np.diff(p, axis=0), axis=1).cumsum()]
    if len(p) > 2:
        curve = CubicSpline(s, p, bc_type='natural')
        p = curve(np.linspace(0, s[-1], int(s[-1]/step)+2))
        s = np.r_[0, np.linalg.norm(np.diff(p, axis=0), axis=1).cumsum()]
    at = np.linspace(0, s[-1], int(s[-1]/step)+2)
    p = np.c_[np.interp(at, s, p[:, 0]), np.interp(at, s, p[:, 1])]
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    return p, np.c_[-t[:, 1], t[:, 0]], at


def places(row):
    """Stations (or angles) of a row: measured one by one, or a first one and a spacing."""
    return np.array(row['at'] if 'at' in row else row['first']+np.arange(row['count'])*row['every'], float)


def straight(group):
    """Joints that are straight lines between two points: [(line (2, 2), row, basis)]. Lines with corners come in pieces. The basis says what is known if the
    joint is not found again: "hand" for a reading, "rule" for a place from the spacing, "invented" if it is not even looked for."""
    out = []
    if 'axis' in group:
        p, n, s = along(group['axis'])
        for k, row in enumerate(group.get('cross', [])):
            basis = 'invented' if row.get('invented') else 'hand' if 'at' in row else 'rule'
            for at in places(row):
                q, m = ([np.interp(at, s, v[:, i]) for i in (0, 1)] for v in (p, n))
                out.append((np.array([np.add(q, np.multiply(m, t)) for t in row['across']]), k, basis))
    for line in group.get('lines', []):
        out += [(np.array(pair, float), None, 'hand') for pair in zip(line[:-1], line[1:])]
    if 'spokes' in group:
        fan = group['spokes']
        for a in np.radians(places(fan)):
            out.append((np.array(fan['centre'])+np.outer(fan['radius'], [np.cos(a), np.sin(a)]), 'spokes', 'hand'))
    return out


def long(group):
    """Joints along an axis, as points every 5 cm."""
    if 'axis' in group:
        p, n, s = along(group['axis'])
        for row in group.get('along', []):
            keep = (s >= row.get('from', 0)) & (s <= row.get('to', s[-1]))
            yield (p+n*row['offset'])[keep]


def circles(group):
    """Round joints: radii measured by hand at even angles, the first one in the east, joined by a smooth closed curve."""
    for ring in group.get('circles', []):
        radii = ring['radius']+ring['radius'][:1]
        a = np.linspace(0, 2*np.pi, int(2*np.pi*max(radii)/STEP))
        radius = CubicSpline(np.linspace(0, 2*np.pi, len(radii)), radii, bc_type='periodic')(a)
        yield np.array(ring['centre'])+radius[:, None]*np.c_[np.cos(a), np.sin(a)]


def over_curb(name, ring, at):
    """Lines across gutter and curb of one outline at the given stations."""
    s, xy, n = stations(ring)
    joint, n = sideways(DATA['rings'][name], xy, n, knots(DATA['rings'][name]['edge'], s))
    for v in at:
        run = next((r for r in DATA['rings'][name]['curb'] if r[0] <= v <= r[1]), None)
        if run is None:
            raise ValueError(f'{name}: there is no curb at station {v}')
        width = knots(run[2], np.array([v]))[0] if isinstance(run[2], list) else run[2]
        q, m = ([np.interp(v, s, c) for c in d.T] for d in (joint, n))
        yield np.array([np.add(q, np.multiply(m, t)) for t in (0, width)])


# ---------------------------------------------------------------- in the maps

def darkness(maps, x, y, light=False):
    """How much darker each place is than the darker one of its two sides, 5 to 13 cm away along the first axis; per drive, as a share, nan where a map is empty.
    With the mean of both sides the asphalt beside a white line would count as dark. The outer 13 cm of the first axis are not valid.
    light: how much brighter than the brighter side instead, for joints with a light filler."""
    out = []
    for m in maps:
        u, v = (x-X0)/PIXEL-.5, (y-Y0)/PIXEL-.5
        a, b = max(int(u.min())-2, 0), max(int(v.min())-2, 0)
        part = np.ascontiguousarray(m[b:int(v.max())+3, a:int(u.max())+3])
        tone = cv2.remap(part, (u-a).astype('f4'), (v-b).astype('f4'), cv2.INTER_LINEAR).astype('f4').mean(2)
        known = (tone > 3).astype('f4')
        near = gaussian_filter1d(tone*known, 1.2, axis=0)/np.maximum(gaussian_filter1d(known, 1.2, axis=0), 1e-3)
        side = uniform_filter1d(tone*known, 7, axis=0)/np.maximum(uniform_filter1d(known, 7, axis=0), 1e-3)
        far = (np.maximum if light else np.minimum)(np.roll(side, 7, 0), np.roll(side, -7, 0))
        dark = np.clip((near-far if light else far-near)/np.maximum(far, 20), -.05, .10)
        dark[known == 0] = np.nan
        out.append(dark)
    return out


def mean(values, axis):
    """Mean of the known values; 0 where less than half is known."""
    known = np.isfinite(values)
    return np.where(known.mean(axis) >= .5, np.nan_to_num(values).sum(axis)/np.maximum(known.sum(axis), 1), 0)


def snap(line, maps, light=False):
    """The straight line moved and turned to the darkest line near it, or to the lightest. Returns it, the drives that show it, how far its
    middle moved, the darkness per drive and the difference between the drives."""
    length = np.linalg.norm(line[1]-line[0])
    t = (line[1]-line[0])/length
    n = np.array([-t[1], t[0]])
    u = np.linspace(.04, .96, max(int(length/PIXEL), 8))
    half = round(SEARCH/PIXEL)
    v = np.arange(-half-20, half+21)*PIXEL
    x, y = (line[0][i]+np.outer(np.ones(len(v)), u*length*t[i])+v[:, None]*n[i] for i in (0, 1))
    ends = np.arange(-half, half+1)
    a, b = (e.ravel() for e in np.meshgrid(ends, ends))
    a, b = a[abs(a-b)*PIXEL < TURN], b[abs(a-b)*PIXEL < TURN]
    rows = np.rint(a[:, None]+(b-a)[:, None]*u).astype(int)+half+20
    found = []
    for dark in darkness(maps, x, y, light):
        score = mean(dark[rows, np.arange(len(u))], 1)
        best = score.argmax()
        near = score >= .9*score[best]                             # the middle of the best few, finer than a pixel
        near &= (abs(a-a[best]) < 3) & (abs(b-b[best]) < 3)
        w = np.maximum(score[near], 1e-6)
        found.append((float(score[best]), np.array([(a[near]*w).sum(), (b[near]*w).sum()])/w.sum()*PIXEL))
    (s0, e0), (s1, e1) = found
    if min(s0, s1) >= TWO and abs(e0.mean()-e1.mean()) <= AGREE:
        shown, move = 'both', e0
    else:
        shown, best, move = max((DRIVES[0], s0, e0), (DRIVES[1], s1, e1), key=lambda drive: drive[1])
        if best < ONE or abs(move.mean()) > ALONE:
            shown, move = '', np.zeros(2)
    return line+move[:, None]*n, shown, float(move.mean()), [float(s) for s in (s0, s1)], float(e0.mean()-e1.mean())


def follow(line, maps, reach, bend=8.):
    """A long smooth line moved sideways to the dark line near it. Returns it and the darkness per drive at every point."""
    p, n, s = along(line)
    v = np.arange(-reach-.15, reach+.15+PIXEL/2, PIXEL)
    dark = np.array(darkness(maps, p[:, 0]+v[:, None]*n[:, 0], p[:, 1]+v[:, None]*n[:, 1]))[:, 12:-12]
    v = v[12:-12]
    score = np.nan_to_num(np.where(np.isfinite(dark[0]), dark[0], dark[1]))      # July, and November where the July map is empty
    score = uniform_filter1d(score, 9, axis=1)
    best, back = score[:, 0], []
    for k in range(1, score.shape[1]):                             # the darkest path that moves one pixel per 5 cm at most
        side = np.stack([np.r_[-9, best[:-1]]-.004, best, np.r_[best[1:], -9]-.004])
        back.append(side.argmax(0)-1)
        best = side.max(0)+score[:, k]
    row = [int(best.argmax())]
    for step in reversed(back):
        row.append(row[-1]+int(step[row[-1]]))
    row = np.array(row[::-1])
    weight = np.maximum(score[row, np.arange(len(row))], FAINT)
    inner = np.arange(bend, s[-1]-bend/2, bend)
    move = LSQUnivariateSpline(s, v[row], inner, w=weight, k=3)(s) if len(s) > 8+len(inner) else np.full(len(s), np.average(v[row], weights=weight))
    at = np.clip(np.rint((move-v[0])/PIXEL).astype(int), 0, len(v)-1)
    around = np.stack([np.nan_to_num(dark[:, np.clip(at+j, 0, len(v)-1), np.arange(len(s))]) for j in range(-2, 3)]).max(0)
    return p+move[:, None]*n, around


def tones(maps, x, y):
    """Brightness of each map at these places, linear; nan where a map is empty."""
    for m in maps:
        a, b = np.rint((x-X0)/PIXEL-.5).astype(int), np.rint((y-Y0)/PIXEL-.5).astype(int)
        v = m[b, a].astype('f4').mean(-1)/255
        yield np.where(v > .01, np.where(v <= .04045, v/12.92, ((v+.055)/1.055)**2.4), np.nan)


def across(line, maps, half=.25):
    """Tone of each drive beside a line: rows from half to the right to half to the left, one column every 5 cm."""
    p, n, _ = along(line)
    v = np.arange(-half, half+PIXEL/2, PIXEL)
    return v, list(tones(maps, p[:, 0]+v[:, None]*n[:, 0], p[:, 1]+v[:, None]*n[:, 1]))


def band(line, maps):
    """Width of a sealed band: the missing light across it, if the sealer has the tone SEALER of the asphalt beside it. The drive that shows more counts,
    because low sun shines on smooth sealer."""
    v, drives = across(line, maps)
    widths = []
    for tone in drives:
        tone = tone[:, np.isfinite(tone).all(0)]
        if tone.shape[1] >= 20:
            side = np.minimum(np.median(tone[v < -.17], 0), np.median(tone[v > .17], 0))
            gone = np.clip(1-tone/side, 0, None)[abs(v) < .17].sum(0)*PIXEL
            widths.append(float(np.median(gone))/(1-SEALER))
    return max(widths, default=0)


def dark_line(line, maps, block):
    """How much darker a line is than the darker of its two sides, per drive and point, in blocks of so many points (5 cm); nan where a map is empty.
    Only so a joint shows between two surfaces of different tone, and the edge of a painted line does not count as one."""
    v, drives = across(line, maps, .15)
    out = np.full((2, drives[0].shape[1]), np.nan)
    middle = np.flatnonzero(abs(v) < .05)
    for d, tone in enumerate(drives):
        for a in range(0, tone.shape[1], block):
            part = tone[:, a:a+block]
            if (np.isfinite(part).mean(1) > .5).all():
                q = gaussian_filter1d(np.nanmedian(part, 1), .8)
                k = middle[q[middle].argmin()]
                out[d, a:a+block] = 1-q[k]/min(q[k-8:k].max(), q[k+1:k+9].max())
    return out


def stretches(line, maps, block):
    """Runs (first, end, darkness per drive) of points where one drive shows a dark line clearly and the other one, if it saw the place, at least weakly: a shadow
    lies in one drive only. Tested in blocks of so many points; the ends are then cut back to the last dark quarter of a metre."""
    dark, fine = dark_line(line, maps, block), np.nanmax(dark_line(line, maps, 5), 0)
    for a, b in runs((np.nanmax(dark, 0) >= EDGE) & (np.nanmin(dark, 0) >= EDGE/2), 1., 2.):
        shown = np.flatnonzero(fine[a:b] >= EDGE)
        if len(shown):
            yield a+shown[0], a+shown[-1]+1, np.nanmean(dark[:, a:b], 1)


def strength(line, maps, sign):
    """Light that a pale line has more than the brighter one of its two sides (sign 1), or that a dark line has less than the darker one (sign -1). Per drive, in
    metres of a line that is twice as light as that side, or black; nan where a map is empty or burnt out. The sum over 4 cm on each side does not depend on how
    sharp the photos are. Equal to single photos within 1 mm: pale lines from 3 to 8 m (218 places), dark ones from 3 to 6 m (344 places)."""
    v, tones_ = across(line, maps, .15)
    out = []
    for tone in tones_:
        tone = np.sort(tone[:, np.isfinite(tone).all(0)], 1)
        n = tone.shape[1]
        if n < 10:
            out.append(np.nan)
            continue
        q = sign*tone[:, n//5:n-n//5].mean(1)                      # without leaves and stains
        near = np.flatnonzero(abs(v) < .045)
        c = v[near[(q[near]-(q[near-4]+q[near+4])/2).argmax()]]
        right, left = (np.median(q[(side > .04) & (side < .095)]) for side in (c-v, v-c))
        burnt = max(abs(right), abs(left)) >= BURNT
        out.append(np.nan if burnt else float((q-np.where(v < c, right, left))[abs(v-c) < .04].sum()*PIXEL/abs(max(right, left))))
    return out


def slabs(line, joints):
    """A border cut at the joints that meet it. A piece shorter than a metre stays with the one before it."""
    ends = [line.project(sh.Point(p)) for joint in joints for p in (joint[0], joint[-1]) if line.distance(sh.Point(p)) < .15]
    cuts = [0.]
    for c in sorted(ends):
        if c-cuts[-1] >= 1. and line.length-c >= 1.:
            cuts.append(c)
    return [np.array(substring(line, a, b).coords) for a, b in zip(cuts, [*cuts[1:], line.length])]


def rims(lines, joints, maps, contrast):
    """The slabs of a border with a light rim: (points, drives that show it, width). July says how strong it is: the low sun of November lights the edge itself, up to
    seven times as much on one side of a street as on the other. It only counts where July saw nothing. Such slabs and bridged ones get the median width."""
    rows = []
    for line in lines:
        parts = slabs(line, joints)
        july, november = np.array([strength(p, maps, 1) for p in parts]).T
        own, other = july >= GLOW, np.isnan(july) & (november >= 2*GLOW)
        shown = own | other
        for k, p in enumerate(parts):
            if shown[k]:
                rows.append((p, 'November' if other[k] else 'both' if november[k] >= GLOW else 'July', july[k]))
            elif 0 < k < len(parts)-1 and shown[k-1] and shown[k+1] and sh.LineString(p).length <= GAP:
                rows.append((p, 'rule', np.nan))
    usual = np.nanmedian([row[2] for row in rows])
    return [(p, seen, (usual if np.isnan(light) else light)/contrast) for p, seen, light in rows]


def reading(line, maps, track):
    """Missing light of a dark joint, as the median of its pieces: in July and November beside the July track, and in July anywhere; nan where nothing was read."""
    whole = sh.LineString(line)
    cuts = np.linspace(0, whole.length, max(round(whole.length/SLAB), 1)+1)
    parts = [substring(whole, a, b) for a, b in zip(cuts[:-1], cuts[1:])]
    light = np.array([strength(p.coords, maps, -1) for p in parts])
    light[np.isnan(light[:, 0]), 1] = np.nan                       # both drives at the same places
    beside = track.query([p.centroid.coords[0] for p in parts])[0] < BESIDE
    return [np.median(x[np.isfinite(x)]) if np.isfinite(x).any() else np.nan for x in (light[beside, 0], light[beside, 1], light[:, 0])]


def widths(rows, maps, track, contrast):
    """Adds the width to all joints of a dark look. maps: those of each group. It is the median of the group in July, because single short joints scatter and the two
    drives do not agree on them. A group with fewer than MANY readings beside the track gets the middle one of the other groups. Readings from farther away are
    too low: they only count where they say more than that."""
    groups, light = {}, {}
    for row in rows:
        groups.setdefault(row['name'], []).append(row)
    for name, group in groups.items():
        light[name] = np.array([[np.nan]*3 if row.get('invented') else reading(row['line'], maps[name], track) for row in group])
    many = {name: np.isfinite(x).sum(0) >= MANY for name, x in light.items()}
    own = {name: np.nanmedian(x[:, :2], axis=0) for name, x in light.items() if many[name][0]}
    usual = np.median([july for july, _ in own.values()])
    for name, group in groups.items():
        typical = own[name][0] if name in own else max(usual, np.nanmedian(light[name][:, 2])) if many[name][2] else usual
        for row, single in zip(group, light[name][:, :2]):
            ratio = single/own[name] if name in own and row['seen'] == 'both' else np.ones(2)
            clear = (ratio >= OTHER).all() or (ratio <= 1/OTHER).all()
            line = row.pop('line')
            row.update(width=round(float(single[0] if clear else typical)/-contrast, 4), line=line)


def drives(strengths, least):
    """Which drives show a long line."""
    return {(1, 1): 'both', (1, 0): DRIVES[0], (0, 1): DRIVES[1], (0, 0): 'hand'}[tuple(int(s >= least) for s in strengths)]


def coords(line, tolerance=.003):
    return [[round(float(c), 3) for c in p] for p in sh.simplify(sh.LineString(line), tolerance).coords]


# ---------------------------------------------------------------- all of it

def measure(hand, maps, track):
    """All lines of the fitted file, and for the report how far each moved. track: search tree of the places of the July cameras."""
    out, moved = [], []
    contrast = {name: look['contrast'] for name, look in hand['looks'].items() if name != 'note' and 'contrast' in look}
    pale = [name for name, c in contrast.items() if c > 0]

    def add(name, surface, look, line, shown, **more):
        if shown in ('rule', 'invented'):
            more['invented'] = True
        out.append({'name': name, 'surface': surface, 'look': look, 'seen': shown, **more, 'line': coords(line)})
    for g in hand['joints']:
        by_hand = {'width': g['width']} if 'width' in g else {}        # stays as it is
        own = dict(by_hand)
        for line, row, basis in straight(g):
            kept = basis if basis == 'invented' else g.get('kept')
            new, shown, *more = (line, kept, 0, None, None) if kept else snap(line, maps[g['map']], g['look'] in pale)
            if g['look'] in pale and 'width' not in g:
                own['width'] = round(float(np.nanmax(strength(new, maps[g['map']], 1)))/contrast[g['look']], 4)
            add(g['name'], g['surface'], g['look'], new, shown or basis, **own)
            moved.append((g['name'], row, not kept and shown, *more))
        for line in long(g):
            new, dark = follow(line, maps[g['map']], .10)
            shown = drives(dark.mean(1), LONG)
            add(g['name'], g['surface'], g['look'], line if shown == 'hand' else new, shown, **by_hand)
        for line in circles(g):
            add(g['name'], g['surface'], g['look'], line, drives(follow(line, maps[g['map']], .10)[1].mean(1), LONG), **by_hand)
    given = {g['name'] for g in hand['joints'] if 'width' in g}
    for look, value in contrast.items():
        if value < 0:
            widths([row for row in out if row['look'] == look and row['name'] not in given], {g['name']: maps[g['map']] for g in hand['joints']}, track, value)
    rings = outlines()
    for g in hand['curbs']:
        name = 'curb_'+g['ring']
        for line in over_curb(g['ring'], rings[g['ring']], g['at']):
            new, shown, *more = snap(line, maps['raised'])
            add(name, 'curb', 'curb', new, shown or 'hand')
            moved.append((name, None, shown, *more))
        for line in over_curb(g['ring'], rings[g['ring']], g.get('invented', [])):
            add(name, 'curb', 'curb', line, 'invented')
    for g in hand['seams']:
        new, _ = follow(g['line'], maps['road'], REACH)
        for a, b, dark in stretches(new, maps['road'], 20):
            width = band(new[a:b], maps['road'])
            if width >= SEALED:
                add('seam_'+g['name'], 'asphalt', 'seam', new[a:b], drives(dark, EDGE/2), width=round(width, 3))
    curbs = [row['line'] for row in out if row['surface'] == 'curb']
    for g in hand['borders']:
        pair, look = g['between'], g.get('look', 'border')
        lines = [line for line in sh.get_parts(border(*pair)) if line.length > 2] if 'lines' not in g else []
        if look in pale:
            for p, shown, width in rims(lines, curbs, maps['raised'], contrast[look]):
                add('border_'+pair[0], pair[0], look, p, shown, between=pair, width=round(width, 4))
            continue
        for line in g.get('lines', []):
            add('border_'+pair[0], pair[0], look, line, g['kept'], between=pair, width=g['width'])
        for line in lines:
            p = along(line.coords)[0]
            for a, b, dark in stretches(line.coords, maps['raised' if pair[0] == 'curb' else 'road'], 40):
                add('border_'+pair[0], pair[0], look, p[a:b], drives(dark, EDGE/2), between=pair)
    return out, moved


def renew(names):
    """Rows of the fitted file with the named groups as the hand file has them now. A group takes the place of its old rows."""
    (looks, hand), rows = (json.loads(HAND.read_text())[k] for k in ('looks', 'joints')), json.loads(FITTED.read_text())['joints']
    for name in names:
        groups = [g for g in hand if g['name'] == name]
        if not groups or any('kept' not in g or set(g) & {'axis', 'spokes'} for g in groups):
            sys.exit(f'{name}: only a group with "kept" and "lines" can be put in without the maps')
        if any('width' not in g and 'width' not in looks[g['look']] for g in groups):
            sys.exit(f'{name}: the look "{groups[0]["look"]}" has no width of its own, so the group needs "width"')
        new = [{'name': name, 'surface': g['surface'], 'look': g['look'], 'seen': g['kept'], **({'width': g['width']} if 'width' in g else {}), 'line': coords(line)}
               for g in groups for line, *_ in straight(g)]
        at = next((k for k, row in enumerate(rows) if row['name'] == name), len(rows))
        rows = rows[:at]+new+[row for row in rows[at:] if row['name'] != name]
    return rows


def write(lines, file):
    rows = ',\n'.join(' '+json.dumps(line) for line in lines)
    file.write_text('{"source": "scripts/measure/joints.py from layout/pavement_joints.json", "joints": [\n'+rows+'\n]}\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--road', type=Path, nargs=2, metavar=DRIVES, help='maps at the height of the road')
    parser.add_argument('--raised', type=Path, nargs=2, metavar=DRIVES, help='maps at the height of curbs and walks')
    parser.add_argument('--kept', nargs='+', metavar='NAME', help='only put these groups anew into the fitted file')
    parser.add_argument('--output', type=Path, default=FITTED)
    opts = parser.parse_args()
    if opts.kept:
        return write(renew(opts.kept), opts.output)
    if not opts.road or not opts.raised:
        parser.error('--road and --raised are needed')
    maps = {k: [np.load(f, mmap_mode='r') for f in getattr(opts, k)] for k in ('road', 'raised')}
    track = cKDTree(np.load(BACKBONE/'sfm_full.npz')['world_from_cam0'][:, :2, 3])
    lines, moved = measure(json.loads(HAND.read_text()), maps, track)
    write(lines, opts.output)
    for name in dict.fromkeys(line['name'] for line in lines):
        part = [line for line in lines if line['name'] == name]
        shift = [abs(m[3])*1000 for m in moved if m[0] == name and m[2]]
        apart = [abs(m[5])*1000 for m in moved if m[0] == name and m[2] == 'both']
        count = {k: sum(p['seen'] == k for p in part) for k in ('both', *DRIVES, 'hand', 'rule', 'invented')}
        print(f"{name:24}{len(part):4} lines {sum(sh.LineString(p['line']).length for p in part):7.0f} m ", count,
              f'moved {np.median(shift):.0f} mm, 90 % {np.percentile(shift, 90):.0f}' if shift else '', f'between drives {np.median(apart):.0f} mm' if apart else '')


if __name__ == '__main__':
    main()
