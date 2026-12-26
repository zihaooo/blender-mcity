"""Position and height error of the markings, from the readings of paint_shift.py. It changes no layout file.

.venv/bin/python scripts/measure/paint_solve.py work/paint_shift.json [--output work/paint_solve.json] [--length 2]

For every piece of a line: `across` is the shift of the marking in metres, `up` the height error of the ground (+ = the ground must go up),
both with one standard deviation. All photos of one passage share an unknown error of their pose (about 1 cm), and the November
drive as a whole another one, so many photos of one passage do not make a result sure. `one sided` means that the photos cannot tell both causes apart.
`gain` is the share of the readings' squared sum that each explanation alone takes away: position, height, both.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np

SIDE, RISE = .010, .007       # error of the pose of one passage, metres: sideways, height
MOVED = .015, .020            # the same for the whole November drive at one place: it was laid onto the July drive, which defines the map
NOVEMBER = 1000               # number of the first passage in November
PAUSE = 15                    # a longer gap between photos starts a new passage, in tenths of a second


def passages(rows):
    """Number of the passage of each reading."""
    out = np.zeros(len(rows), int)
    count = 0
    for drive in sorted({r[8] for r in rows}):
        mine = np.flatnonzero([r[8] == drive for r in rows])
        t = np.array([rows[i][10] for i in mine])
        order = np.argsort(t)
        out[mine[order]] = count+np.r_[0, np.cumsum(np.diff(t[order]) > PAUSE)]
        count = NOVEMBER
    return out


def solve(shift, slope, size, group, columns=(0, 1), ground=None):
    """Weighted fit of shift = t + up x slope with one offset and one height error per passage. Returns values, covariance, weights.
    ground: how well the height of the ground is known by itself, metres."""
    base = np.stack([np.ones_like(slope), slope], 1)[:, list(columns)]
    names = np.unique(group)
    late = (group >= NOVEMBER)*1.
    extra = np.concatenate([(group[:, None] == names)*1., (group[:, None] == names)*slope[:, None], late[:, None], (late*slope)[:, None]], 1)
    a = np.concatenate([base, extra], 1)
    prior = np.r_[np.zeros(base.shape[1]), np.full(len(names), SIDE**-2), np.full(len(names), RISE**-2), MOVED[0]**-2, MOVED[1]**-2]
    if ground:
        prior[1] = ground**-2
    noise = np.hypot(.008, .5*size)
    w = np.ones(len(shift))
    # readings of one camera and one passage follow each other closely: count them as fewer
    crowd = np.maximum(1, np.array([(group == g).sum() for g in group])/25)
    for _ in range(12):
        c = w/noise**2/crowd
        n = a.T@(a*c[:, None])+np.diag(prior)
        x = np.linalg.solve(n, a.T@(c*shift))
        r = (shift-a@x)/noise
        s = max(1., 1.48*np.median(np.abs(r)))
        w = 1/(1+(r/(2.5*s))**2)**2
    cov = np.linalg.inv(n)*s**2
    k = base.shape[1]
    return x[:k], cov[:k, :k], w, shift-a[:, :k]@x[:k]


def load(files, drive=None):
    """Readings of several parts of the site as one; drive: only those of fns (July) or n24 (November)."""
    out = dict(places=[], rows=[])
    for f in files:
        part = json.loads(f.read_text())
        n = len(out['places'])
        out['places'] += part['places']
        out['rows'] += [[r[0]+n, *r[1:]] for r in part['rows'] if drive in (None, r[8])]
    return out


def pieces(data, length):
    by = defaultdict(list)
    for n, row in enumerate(data['places']):
        by[row[0], int(row[1]//length)].append(n)
    rows = data['rows']
    at = defaultdict(list)
    for i, r in enumerate(rows):
        at[r[0]].append(i)
    group = passages(rows)
    for (name, part), strips in sorted(by.items(), key=lambda k: (k[0][0], k[0][1])):
        mine = [i for n in strips for i in at[n]]
        if len(mine) < 12:
            continue
        along = np.mean([data['places'][n][4:6] for n in strips], 0)
        out = np.array([-along[1], along[0]])
        middle = np.mean([data['places'][n][2:4] for n in strips], 0)
        shift = np.array([rows[i][1] for i in mine])
        away = np.array([rows[i][6:8] for i in mine])
        yield name, part, middle, along, shift, away@out, np.array([rows[i][5] for i in mine]), group[mine], mine


def judge(t, up, st, su, slope, group):
    """Words for one result."""
    spread = np.quantile(slope, .9)-np.quantile(slope, .1)
    if su > .012 or spread < 1.5:
        return 'one sided'
    place, height = abs(t) > max(.015, 2*st), abs(up) > max(.008, 2*su)
    return 'both' if place and height else 'position' if place else 'height' if height else 'right'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('readings', type=Path, nargs='+')
    ap.add_argument('--length', type=float, default=2.)
    ap.add_argument('--output', type=Path)
    ap.add_argument('--drive', choices=('fns', 'n24'), help='readings of one drive only')
    ap.add_argument('--move', type=float, default=0., help='test: metres that every reading is moved across')
    ap.add_argument('--lift', type=float, default=0., help='test: height error that is added to every reading, metres')
    opts = ap.parse_args()
    out = []
    for name, part, middle, along, shift, slope, size, group, mine in pieces(load(opts.readings, opts.drive), opts.length):
        shift = shift+opts.move+opts.lift*slope
        (t, up), cov, w, _ = solve(shift, slope, size, group)
        st, su = np.sqrt(np.diag(cov))
        base = (w*shift**2).sum()
        gain = [1-(w*(shift-f)**2).sum()/base for f in ((w*shift).sum()/w.sum(), slope*(w*shift*slope).sum()/(w*slope**2).sum(), t+up*slope)]
        word = judge(t, up, st, su, slope, group)
        passes = len(np.unique(group))
        out.append(dict(name=name, part=part, xy=middle.round(3).tolist(), along=along.round(4).tolist(), across=round(float(t), 4), up=round(float(up), 4),
                        sure=[round(float(st), 4), round(float(su), 4)], cause=word, gain=np.round(gain, 2).tolist(), photos=len(mine), passages=passes,
                        slopes=np.quantile(slope, [.1, .5, .9]).round(1).tolist()))
        print(f'{name:14} {part:3d} at {middle[0]:7.2f} {middle[1]:7.2f}  across {100*t:+5.1f} +-{100*st:3.1f} cm  ground {100*up:+5.1f} +-{100*su:3.1f} cm  {word:10} '
              f'gain {gain[0]:4.2f} {gain[1]:5.2f} {gain[2]:4.2f}  slopes {np.quantile(slope, .1):+4.1f} {np.quantile(slope, .9):+4.1f}  {len(mine):4d} readings, {passes} passages')
    if opts.output:
        opts.output.write_text(json.dumps(out))


if __name__ == '__main__':
    main()
