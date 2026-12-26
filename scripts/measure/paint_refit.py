"""New places for lines that paint_shift.py found in the wrong place. Writes the rows of layout/markings.json.

.venv/bin/python scripts/measure/paint_refit.py work/paint/*.json [--lines yellow/6 yellow/7] [--write] [--report work/paint_refit.json]

July defines the map: a line changes only where at least two July passages agree, or one and November, and the shift is clearly larger than its
uncertainty, and only if the paint in the July photos then lies closer to it on the ground as it is built, in every passage. Where July does not
see the line at all, November alone may move it, but only by several centimetres. All others keep their points and are
listed with the reason; the report says what each line stands on. A strip that jumps against its neighbours has met another line, a crack or a shadow and does not count. The new
curve has as few points as possible, evenly spread: the curve of the layout, a cubic spline, bulges beside a short last step. Where nothing
was measured the old line holds it. Correct the height of the ground first, build the mesh and measure again: then both causes are apart.
"""
import argparse
import json
from multiprocessing import get_context
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

from components.road.marking.model import MARKINGS
from components.road.marking.swing import growth
from mcity import ROOT
import edge_place
from edge_place import Top
from paint_solve import NOVEMBER, load, passages, solve

LEAST = .015          # smallest shift that is corrected, metres
LOOSE = .006          # how far the new curve may stay from the smooth shift
SWAY, EVEN = .04, 8.  # usual size of the error of a line in the layout, and the length over which it changes, metres
WILD = .12            # a larger shift has met the line beside it (double lines stand 20 cm apart)
SURE = np.array([.02, .012, .012])     # largest uncertainty that is allowed: November alone, one July passage with November, July
GROUND = .010         # the height of the ground was corrected before; what may still be wrong with it, metres
CALM = .003           # the line counts as measured no better than this
S = {}


def spline(points):
    points = np.asarray(points, float)
    walk = np.r_[0, np.linalg.norm(np.diff(points, axis=0), axis=1).cumsum()]
    return CubicSpline(walk, points, bc_type='natural') if len(points) > 2 else (lambda t, nu=0, p=points, w=walk: p[0]+(p[1]-p[0])*np.asarray(t)[..., None]/w[1] if nu == 0 else np.broadcast_to((p[1]-p[0])/w[1], (*np.shape(t), 2))), walk[-1]


def away(points, p):
    """Signed distance of p to the curve of the layout."""
    line, length = spline(points)
    t = np.linspace(0, length, max(50, int(length/.1)))
    c, d = line(t), line(t, 1)
    k = ((p[:, None]-c[None])**2).sum(2).argmin(1)
    n = np.stack([-d[k, 1], d[k, 0]], 1)/np.linalg.norm(d[k], axis=1)[:, None]
    return ((p-c[k])*n).sum(1), t[k]


def better(moves):
    """Do the July photos see the paint closer to its new place, on the ground as it is built now? moves: strip -> shift to the left, metres.
    A photo taken from above says more than one from the side,
    where a height error of 1 cm shifts the paint by several: each counts by its precision. Returns the words for the report and True or False.
    No passage may lose more than 5 mm."""
    rows, places = S['data']['rows'], S['data']['places']
    before, after, group = [], [], []
    for n, t in moves.items():
        if abs(t) > .01:
            side = np.array([-places[n][5], places[n][4]])
            for i in S['at'].get(n, ()):
                if S['group'][i] < NOVEMBER or S['alone']:
                    slope = np.array(rows[i][6:8])@side
                    now, sharp = rows[i][1]+S['sunk'][n]*slope, 1/np.hypot(1, slope)
                    before.append(now*sharp), after.append((now-t)*sharp), group.append(S['group'][i])
    if len(before) < 12:
        return dict(photos=len(before)), False
    before, after, group = np.abs(before), np.abs(after), np.array(group)
    each = [(np.median(before[group == g]), np.median(after[group == g])) for g in np.unique(group) if (group == g).sum() >= 8]
    was, now = np.mean(each or [(1., 1.)], 0)            # each passage is one witness, however many photos it took
    return dict(photos=len(before), was=round(float(was), 4), now_off=round(float(now), 4), each=np.round(each, 3).tolist()), now < .85*was and all(b < a+.005 for a, b in each)


def judged(state, moves):
    """A row that moves only if the July photos agree."""
    S['alone'] = state.get('november', 0) == 1.
    words, fine = better(moves)
    state['check'] = words
    if fine:
        return state
    return {k: v for k, v in state.items() if k not in ('new', 'now', 'left', 'measured')} | dict(why='the new place is not closer to the paint in the July photos')


def place(mine, side):
    """Shift to the left of the direction, its uncertainty, passages that agree, what it stands on; None if nothing can be said.
    July defines the map. 2: at least two July passages agree, November is not used. 1: one July passage, and November agrees with it.
    0: July does not see the place, two November passages agree: only a large shift can then be sure."""
    rows, group = S['data']['rows'], S['group'][mine]
    shift, size = np.array([rows[i][1] for i in mine]), np.array([rows[i][5] for i in mine])
    slope = (np.array([rows[i][6:8] for i in mine])*side).sum(1)
    shift += S['sunk'][[rows[i][0] for i in mine]]*slope
    late = group >= NOVEMBER

    def fit(k):
        x, cov, _, left = solve(shift[k], slope[k], size[k], group[k], ground=GROUND)
        per = {g: np.median(left[group[k] == g]) for g in np.unique(group[k]) if (group[k] == g).sum() >= 4}
        fine = [g for g, v in per.items() if abs(v) < max(.012, .4*abs(x[0]))]
        return x[0], np.hypot(cov[0, 0]**.5, CALM), fine, len(per)

    if (~late).sum() >= 12:
        t, sure, fine, seen = fit(~late)
        if len(fine) >= 2 and len(fine) > seen/2:
            return t, sure, len(fine), 2
        if seen >= 2 or late.sum() < 12:
            return t, sure, min(len(fine), 1), 2        # July disagrees with itself, or is alone with one passage
        whole, sure, fine, _ = fit(np.ones(len(mine), bool))
        july = [g for g in fine if g < NOVEMBER]
        return whole, sure, len(fine) if july and len(fine) > 1 and abs(whole-t) < .015 else 1, 1
    if late.all() and len(mine) >= 12:
        t, sure, fine, seen = fit(late)
        return t, sure, len(fine), 0
    return None


def strips(data, group, at, mine, points, reach):
    """Of each strip of one row: where along, measured shift, uncertainty, passages that agree, what it stands on (see place), photos, place."""
    places = data['places']
    xy = np.array([places[n][2:4] for n in mine])
    s = away(points, xy)[1] if points is not None else np.array([places[n][1] for n in mine])
    out = []
    for n, here in zip(mine, s):
        near = [i for m, t in zip(mine, s) if abs(t-here) <= reach for i in at.get(m, ())]
        if len(near) < 12:
            continue
        along = np.array(places[n][4:6])
        side = np.array([-along[1], along[0]])
        found = place(near, side)
        if found:
            t, sure, agree, base = found
            out.append((here, t, sure, agree, base, len(near), *(np.array(places[n][2:4])+t*side)))
    out = np.array(out, float).reshape(-1, 8)
    return out[np.argsort(out[:, 0])]


def calm(seen, reach=5.):
    """False where a strip jumps against its neighbours."""
    ok = np.ones(len(seen), bool)
    for _ in range(3):
        for i, row in enumerate(seen):
            near = ok & (np.abs(seen[:, 0]-row[0]) < reach)
            near[i] = False
            if near.sum() >= 3:
                middle = np.median(seen[near, 1])
                scatter = 1.48*np.median(np.abs(seen[near, 1]-middle))
                ok[i] = abs(row[1]-middle) < max(.02, 3*scatter)
    return ok


def drift(seen, at):
    """Smooth shift of the line at the places `at` (metres along it) from the measured strips. A painted line is one even curve: its error in the
    layout changes over EVEN metres, everything shorter is noise. Without strips it runs back to the old line."""
    x, v, sure = seen[:, 0], seen[:, 1], seen[:, 2]
    gap = np.abs(x[:, None]-x[None])
    crowd = (gap < 1.5).sum(1)                     # neighbouring strips share most of their photos
    kernel = lambda d: SWAY**2*np.exp(-.5*(d/EVEN)**2)
    noise = (sure**2+.004**2)*crowd
    for _ in range(4):
        fit = kernel(gap)@np.linalg.solve(kernel(gap)+np.diag(noise), v)
        noise = (sure**2+.004**2)*crowd*(1+((v-fit)/.015)**2)
    return kernel(np.abs(at[:, None]-x[None]))@np.linalg.solve(kernel(gap)+np.diag(noise), v)


def refit(points, seen):
    """The fewest even points whose curve runs through the measured places."""
    points = np.array(points, float)
    line, length = spline(points)
    t = np.linspace(0, length, int(length/.5)+2)
    d = line(t, 1)
    n = np.stack([-d[:, 1], d[:, 0]], 1)/np.linalg.norm(d, axis=1)[:, None]
    known = np.abs(t[:, None]-seen[None, :, 0]).min(1) < .6
    target = drift(seen, t)
    weight = 1/np.where(known, .004, .01)
    goal = line(t)+target[:, None]*n
    first = 2 if len(points) == 2 else 3
    for count in range(first, 60):
        u = np.linspace(0, length, count)
        base = np.stack([np.interp(u, t, goal[:, k]) for k in (0, 1)], 1)
        e = line(u, 1)
        m = np.stack([-e[:, 1], e[:, 0]], 1)/np.linalg.norm(e, axis=1)[:, None]

        # a small step of the points across the line moves the curve by cardinal splines
        new = base
        for _ in range(3):
            left, where = away(new, goal)
            each = CubicSpline(u, np.eye(count), bc_type='natural')(where*u[-1]/spline(new)[1]) if count > 2 else np.stack([1-where/length, where/length], 1)
            step = np.linalg.lstsq(np.r_[each*weight[:, None], np.eye(count)*1e-3], np.r_[left*weight, np.zeros(count)], rcond=None)[0]
            new = new+step[:, None]*m
        left = away(new, goal)[0]
        if np.abs(left[known]).max() < LOOSE and np.abs(left).max() < 2*LOOSE or length/count < 2.:
            return new, left, known
    return new, left, known


def line(name):
    """What to do with one row of markings.json."""
    kind, n = name.split('/')
    row = MARKINGS[kind][int(n)]
    old, dashed = row[1], len(row) > 2
    seen = strips(S['data'], S['group'], S['at'], S['by'][name], old, 3. if dashed else 1.5)
    steep = growth(old)
    state = dict(line=name, points=len(old), growth=round(float(steep), 2), at=np.round(np.mean(old, 0), 1).tolist())
    def spread():
        """The same curve on even points, where a small error of one point would swing it."""
        at = np.arange(0, spline(old)[1], 1.)
        new, left, _ = refit(old, np.stack([at, 0*at, 0*at+.002], 1))
        return dict(why='same place, points spread evenly', now=len(new), left=round(float(np.abs(left).max()), 3), measured=0, new=np.round(new, 3).tolist())
    if not len(seen):
        return state | (spread() if steep >= S['steep'] else dict(why='not measured'))
    if (seen[:, 4] > 0).any():
        seen = seen[seen[:, 4] > 0]             # July sees the line, so November alone does not move a part of it
    sure = (seen[:, 3] >= 2) & (seen[:, 2] < SURE[seen[:, 4].astype(int)]) & (abs(seen[:, 1]) < WILD)
    good = sure.copy()
    good[sure] = calm(seen[sure])
    state |= dict(strips=len(seen), good=int(good.sum()), worst=round(float(np.abs(seen[:, 1]).max()), 3))
    if good.sum() < min(3, len(seen)):
        return state | (spread() if steep >= S['steep'] else dict(why='one direction or one passage only, or the passages disagree'))
    q = seen[good]
    even = drift(q, q[:, 0])
    off = (np.abs(even) > LEAST) & (np.abs(even) > 2.2*q[:, 2])
    moved = off.sum() >= min(3, len(q))
    state |= dict(shift=round(float(np.median(q[:, 1])), 3), most=round(float(even[np.abs(even).argmax()]), 3), july=round(float((q[:, 4] == 2).mean()), 2), november=round(float((q[:, 4] == 0).mean()), 2))
    if not moved and steep < S['steep']:
        return state | dict(why='right' if np.abs(even).max() < LEAST else 'shift not larger than its uncertainty')
    new, left, known = refit(old, q)
    state |= dict(why='moved' if moved else 'same place, points spread evenly', now=len(new), left=round(float(np.abs(left[known]).max()), 3),
                  measured=round(float(known.mean()), 2), new=np.round(new, 3).tolist())
    mine = S['by'][name]
    return judged(state, dict(zip(mine, -away(new, np.array([S['data']['places'][n][2:4] for n in mine]))[0]))) if moved else state


def piece(name):
    """One bar or dash as a whole: shift to its left, uncertainty, passages that agree; None where that cannot be said."""
    mine = [i for n in S['part'].get(name, ()) for i in S['at'].get(n, ())]
    if len(mine) < 12:
        return None
    rows, places = S['data']['rows'], S['data']['places']
    along = np.array([places[rows[i][0]][4:6] for i in mine])
    side = np.stack([-along[:, 1], along[:, 0]], 1)
    found = place(np.array(mine), side)
    if not found:
        return None
    t, size, agree, base = found
    return (t, size, agree, base) if agree >= 2 and size < SURE[base] and abs(t) < WILD else None


def stands(found):
    """Share of the pieces that stand on two July passages, and on November alone."""
    base = np.array([v[3] for v in found])
    return dict(july=round(float((base == 2).mean()), 2), november=round(float((base == 0).mean()), 2))


def clear(v):
    return abs(v[0]) > max(LEAST, 2.2*v[1])


def crosswalk(n):
    """The row of bars moves as a whole; only bars that still stand aside get an entry of their own."""
    row = json.loads(json.dumps(MARKINGS['crosswalks'][n]))
    a, b, count, _, _, *turn = row
    moved = turn[-1] if turn and isinstance(turn[-1], dict) else {}
    u = np.subtract(b, a)/np.linalg.norm(np.subtract(b, a))
    angle = np.radians(turn[0]) if turn and not isinstance(turn[0], dict) else np.arctan2(u[0], -u[1])
    across = u@[-np.sin(angle), np.cos(angle)]
    seen = {i: v for i in range(count) if (v := piece(f'crosswalks/{n}/{i}'))}
    state = dict(line=f'crosswalks/{n}', at=np.round(np.mean([a, b], 0), 1).tolist(), strips=count, good=len(seen), points=count, growth=1)
    if len(seen) < max(3, count/3):
        return state | dict(why='too few bars measured')
    i, d, e = np.array([(i, v[0]/across, v[1]/abs(across)) for i, v in seen.items()]).T
    w = e**-2
    for _ in range(4):
        line = np.polyfit(i, d, 1, w=w**.5)
        w = np.where(abs(d-np.polyval(line, i)) > .03, 1e-4, 1)*e**-2
    ends = np.polyval(line, [0, count-1])
    state |= dict(shift=round(float(np.median(d)), 3), most=round(float(d[abs(d).argmax()]), 3), **stands(seen.values()))
    whole = abs(np.polyval(line, i)).max() > LEAST
    if whole:
        row[0], row[1] = np.round(a+ends[0]*u, 3).tolist(), np.round(b+ends[1]*u, 3).tolist()
    left = d-(np.polyval(line, i) if whole else 0)
    aside = [(int(k), v) for k, v, z in zip(i, left, e) if .03 < abs(v) < .12 and abs(v) > 3*z]
    for k, v in aside:
        out, ahead = np.resize(np.append(moved.get(str(k), 0.), 0.), 2)
        moved[str(k)] = round(out+v, 3) if not ahead else [round(out+v, 3), float(ahead)]
    if moved and not (turn and isinstance(turn[-1], dict)):
        row.append(moved)
    if not whole and not aside:
        return state | dict(why='right')
    moves = {m: (float(np.polyval(line, k))*whole+dict(aside).get(k, 0.))*across for k in range(count) for m in S['part'].get(f'crosswalks/{n}/{k}', ())}
    return judged(state | dict(why='moved' if whole else 'single bars moved', now=len(aside), left=round(float(abs(np.delete(left, [list(i).index(k) for k, _ in aside])).max(initial=0)), 3), measured=round(len(seen)/count, 2), new=row), moves)


def ring(name):
    colour, width, centre, radius, arcs = json.loads(json.dumps(MARKINGS['rings'][name]))
    report, most, moves, base = 0, [], {}, []
    for n, (start, end, *out) in enumerate(arcs):
        key = f'ring/{name}/{n}' if len(arcs) > 1 else f'ring/{name}'
        if np.radians(end-start)*radius < 6:
            v = piece(key)
            if v and clear(v) and abs(v[0]) < .15:
                arcs[n] = [start, end, *np.round(np.array(out or [0.])-v[0], 3).tolist()]     # left of the direction is towards the middle
                moves |= dict.fromkeys(S['part'][key], v[0])
                report += 1
            if v:
                most.append(v[0])
                base.append(v)
        elif key in S['part']:
            seen = strips(S['data'], S['group'], S['at'], S['part'][key], None, 1.5)
            good = (seen[:, 3] >= 2) & (seen[:, 2] < SURE[seen[:, 4].astype(int)]) & (abs(seen[:, 1]) < WILD) if len(seen) else np.zeros(0, bool)
            if good.sum() > 5:
                good[good] = calm(seen[good])
                q = seen[good]
                count = max(2, int(np.radians(end-start)*radius/4)+1)
                at = np.linspace(start, end, count)
                angle = (np.degrees(np.arctan2(*(q[:, 6:8]-centre).T[::-1]))-start) % 360+start
                gap = abs(at[:, None]-angle[None])*np.pi/180*radius
                gap = np.minimum(gap, abs(2*np.pi*radius-gap)) if end-start >= 359 else gap
                shift = [np.average(q[k, 1], weights=np.exp(-.5*(g[k]/1.5)**2)/q[k, 2]**2) if (k := g < 3).sum() >= 2 else 0. for g in gap]
                most += list(q[:, 1])
                base += [(*k[1:4], k[4]) for k in q]
                if max(map(abs, shift)) > LEAST:
                    old = np.interp(at, np.linspace(start, end, max(1, len(out))), out or [0.])
                    arcs[n] = [start, end, *np.round(old-shift, 3).tolist()]
                    for m in S['part'][key]:
                        a = (np.degrees(np.arctan2(*(np.array(S['data']['places'][m][2:4])-centre)[::-1]))-start) % 360+start
                        moves[m] = float(np.interp(a, at, shift))
                    report += 1
    state = dict(line=f'ring/{name}', at=np.round(centre, 1).tolist(), strips=len(arcs), good=len(most), points=len(arcs), growth=1)
    if not most:
        return state | dict(why='not measured')
    state |= dict(shift=round(float(np.median(most)), 3), most=round(float(max(most, key=abs)), 3), **stands(base))
    if not report:
        return state | dict(why='right')
    return judged(state | dict(why='moved', now=report, left=0, measured=round(len(most)/len(arcs), 2), new=[colour, width, centre, radius, arcs]), moves)


def hatch(n):
    """Bars of one bay stand each in a row of their own in markings.json."""
    corners, start, pitch, slope, *rest = json.loads(json.dumps(MARKINGS['hatches'][n]))
    seen = [v for i in range(rest[1]) if (v := piece(f'hatches/{n}/{i}'))]
    state = dict(line=f'hatches/{n}', at=np.round(start, 1).tolist(), strips=rest[1], good=len(seen), points=rest[1], growth=1)
    if len(seen) < max(1, rest[1]/2):
        return state | dict(why='not measured')
    d = np.average([v[0] for v in seen], weights=[v[1]**-2 for v in seen])
    state |= dict(shift=round(float(d), 3), most=round(float(d), 3), **stands(seen))
    if not clear((d, max(v[1] for v in seen))) or abs(d) > .12:
        return state | dict(why='right' if abs(d) < LEAST else 'shift not larger than its uncertainty')
    start[0] = round(start[0]-d*np.hypot(1, slope)/slope, 3) if abs(slope) > .3 else start[0]
    if abs(slope) <= .3:
        start[1] = round(start[1]+d*np.hypot(1, slope), 3)
    return judged(state | dict(why='moved', now=rest[1], left=0, measured=1, new=[corners, start, pitch, slope, *rest]),
                  {m: float(d) for i in range(rest[1]) for m in S['part'].get(f'hatches/{n}/{i}', ())})


def other(name):
    kind, n = name.split('/')
    return {'crosswalks': crosswalk, 'hatches': hatch}[kind](int(n)) if kind != 'ring' else ring(n)


def follow(report):
    """Ends of lines that touched a moved line go with it, so that no step or gap appears where two lines meet."""
    curves = {}
    for r in report:
        kind, n = r['line'].split('/')
        if 'new' in r and kind in ('white', 'yellow', 'blue'):
            row = MARKINGS[kind][int(n)]
            curves[r['line']] = row[0], spline(row[1]), spline(r['new'])
    known = {r['line']: r for r in report}
    for kind in ('white', 'yellow', 'blue'):
        for n, row in enumerate(MARKINGS[kind]):
            name, points = f'{kind}/{n}', None
            state = known.get(name, dict(line=name, points=len(row[1]), growth=1., at=np.round(np.mean(row[1], 0), 1).tolist()))
            now = np.array(state.get('new', row[1]), float)
            for end in (0, -1):
                for other, (width, (old, length), (new, length2)) in curves.items():
                    if other == name:
                        continue
                    t = np.linspace(0, length, max(50, int(length/.02)))
                    c = old(t)
                    k = np.linalg.norm(c-row[1][end], axis=1).argmin()
                    if np.linalg.norm(c[k]-row[1][end]) > (width+row[0])/2+.02:
                        continue
                    d = new(t[k]/length*length2)-c[k]
                    e = old(t, 1)[k] if len(t) > 1 else np.zeros(2)
                    side = np.array([-e[1], e[0]])/np.linalg.norm(e)
                    go = (d@side)*side
                    if np.linalg.norm(np.array(row[1][end])+go-now[end]) > .005:
                        points = now if points is None else points
                        points[end] = np.array(row[1][end])+go
                        state = state | dict(why=state.get('why', 'not measured')+f'; its end follows {other}')
                    break
            if points is not None:
                state |= dict(new=np.round(points, 3).tolist(), now=len(points), left=state.get('left', 0), measured=state.get('measured', 0))
                known[name] = state
    return list(known.values())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('readings', type=Path, nargs='+')
    ap.add_argument('--lines', nargs='*')
    ap.add_argument('--steep', type=float, default=1.9, help='refit lines whose curve makes more than this of a reading error of 1')
    ap.add_argument('--taken-on', type=Path, help='site.npz on which the readings were taken, if the ground was built again since')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--processes', type=int, default=4)
    ap.add_argument('--report', type=Path)
    opts = ap.parse_args()
    data = load(opts.readings)
    group = passages(data['rows'])
    at, by = {}, {}
    for i, r in enumerate(data['rows']):
        at.setdefault(r[0], []).append(i)
    for n, p in enumerate(data['places']):
        by.setdefault('/'.join(p[0].split('/')[:2]), []).append(n)
    path = ROOT/'layout/markings.json'
    names = sorted((k for k in by if k.split('/')[0] in ('white', 'yellow', 'blue') and (not opts.lines or k in opts.lines)), key=lambda k: (k.split('/')[0], int(k.split('/')[1])))
    part = {}
    for n, p in enumerate(data['places']):
        part.setdefault(p[0], []).append(n)
    xy, sunk = np.array([p[2:4] for p in data['places']]), np.zeros(len(data['places']))
    if opts.taken_on:
        new, edge_place.WORK = Top(), opts.taken_on.parent
        sunk = np.nan_to_num(Top()(xy)-new(xy))         # what the ground lies lower now looks like a height error of that size
    S.update(data=data, group=group, at=at, by=by, part=part, steep=opts.steep, sunk=sunk)
    with get_context('fork').Pool(opts.processes) as pool:
        report = pool.map(line, names, chunksize=2)
        report += pool.map(other, sorted(k for k in by if k.split('/')[0] in ('ring', 'crosswalks', 'hatches') and (not opts.lines or k in opts.lines)))
    report = follow(report)
    text, changed = path.read_text(), 0
    for s in report:
        if 'new' not in s:
            continue
        kind, n = s['line'].split('/')
        old = MARKINGS['rings'][n] if kind == 'ring' else MARKINGS[kind][int(n)]
        old = old[1] if kind in ('white', 'yellow', 'blue') else old
        for form in (dict(), dict(separators=(',', ':')), dict(separators=(', ', ': '))):
            if text.count(json.dumps(old, **form)) == 1:
                text = text.replace(json.dumps(old, **form), json.dumps(s['new']))
                changed += 1
                break
        else:
            raise SystemExit(f"{s['line']}: its points do not stand once in markings.json")
    for s in report:
        print(f"{s['line']:11} {s['why']:58} " + (f"most {100*s['most']:+5.1f} cm, median {100*s['shift']:+5.1f}, {s['good']}/{s['strips']} strips" if 'most' in s else f"worst strip {100*s.get('worst', 0):.0f} cm, {s.get('good', 0)}/{s.get('strips', 0)} strips")
              + (f", points {s['points']} -> {s['now']}, measured {100*s['measured']:.0f} %, left {100*s['left']:.1f} cm" if 'now' in s else '') + (f", growth {s['growth']}" if s['growth'] > 1.5 else ''))
    print(changed, 'rows changed; moved on November alone in part:', ', '.join(s['line'] for s in report if 'new' in s and s.get('november', 0) > .2) or 'none')
    if opts.report:
        opts.report.write_text(json.dumps(report))
    if opts.write:
        json.loads(text)
        path.write_text(text)


if __name__ == '__main__':
    main()
