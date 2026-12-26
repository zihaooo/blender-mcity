"""Third height correction of the paving, from the edges themselves. Writes layout/fitted/edge_grade.json.

.venv/bin/python scripts/measure/edge_grade.py work/all_edges.json --mesh work/site.npz

The readings come from edge_judge.py --all: every painted line, crack, joint and flat border that the page views show, looked for in all other July photos. An edge that
lies wrong looks shifted the same way from everywhere; ground that lies wrong shifts all edges, and more the flatter the view. So every edge keeps an unknown place of its
own, and the edges within 2.5 m share one height. Each passage of the car then answers alone; how far the answers lie apart says how sure the height is.
Tested in a rendered scene with ground moved by 2 cm: read back as 1.9 cm where photos look from both sides, 1.5 cm over all.

The file holds two rounds (December 2026), the second one on readings of the corrected ground; it adds only three small areas. Photos that no fit had
seen ask for 1.0 of the first round. DOUBT names the areas that they, the camera track or the texture between the edges (ground_height.py) contradict.

Only proven areas are corrected: at least two passages, all with the same sign, above --least together, and three edges or more. The camera track,
which uses no edge, must confirm it where it crosses the area, unless three passages or more agree on it: braking and pulling away lift the camera by
a centimetre or two. Curbs, walks and lawns are carried along on the paving and run out beside it.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, label
from scipy.spatial import cKDTree

from mcity import BACKBONE, ROOT
from edge_ortho import JUMPS
from paving_grade import POSES, X, Y, above, beside

SOFT = 'lawn', 'gravel', 'bare', 'mulch'                       # borders without a sharp edge
UPRIGHT = 'curb', 'island', 'sidewalk'                          # borders at a step: their height is not the height of the paving
STEP, REACH = 2., 2.5                                          # grid of the answers, metres; edges that share one height
REAL, FADE = .9, 5.                                            # size of the real error, cm, and how fast it changes, metres
SHARE = .25                                                    # least part of a correction that the camera track must confirm where it crosses it
DOUBT = [(113, 280, 121, 292), (1, -39, 21.5, -31.5),        # photos that were kept out of the fit, or the camera track, contradict it here
         (18, 22, 26, 30), (28, 38, 34, 45), (16, 56, 25, 70), (125.5, 114, 130.5, 122), (10, 136, 14.5, 143),
         (65, 177.5, 74, 187), (-29, 209, -20, 219), (110, 225, 118, 241)]      # the texture between the edges shows less than a quarter of it
TABLE = ROOT/'layout/fitted/edge_grade.json'


def flat(p):
    border, sides = p['name'].startswith('border'), p['between']
    return not any(w in sides for w in SOFT) and not (border and any(w in sides for w in UPRIGHT) and 'curb_gutter|segment' not in sides)


def shared(place, slope, shift):
    """The one height, in cm, that readings of several edges want; each edge keeps its own place. Also how firmly they hold it."""
    _, k = np.unique(place, return_inverse=True)
    first = 1/np.sqrt(np.bincount(k)[k])
    w, h = first, 0.
    for _ in range(20):
        total = np.bincount(k, w)
        s, e = slope-(np.bincount(k, w*slope)/total)[k], shift-(np.bincount(k, w*shift)/total)[k]
        h = (w*s*e).sum()/max((w*s*s).sum(), 1e-9)
        w = first/np.maximum(1, abs(e-h*s)/.8)
    return h, (w*s*s).sum()


def answers(judged):
    """One row per grid point: x, y, height, number of edges, answers of the single passages."""
    places = judged['places']
    good = np.array([flat(p) for p in places])
    r = np.array(judged['rows'], float)
    r = r[good[r[:, 0].astype(int)] & ~np.any([(r[:, 6] >= a) & (r[:, 6] <= b) for a, b in JUMPS], axis=0)]
    place, at, instant, shift, slope = r[:, 0].astype(int), r[:, 1:3], r[:, 6], r[:, 8], r[:, 9]
    tree, out = cKDTree(at), []
    low, high = np.floor(at.min(0)/STEP)*STEP, at.max(0)+STEP
    for x in np.arange(low[0], high[0], STEP):
        for y in np.arange(low[1], high[1], STEP):
            m = np.array(tree.query_ball_point((x, y), REACH), int)
            if len(m) < 80 or len(np.unique(place[m])) < 3:
                continue
            m = m[np.argsort(instant[m], kind='stable')]
            single = []
            for part in np.split(m, np.flatnonzero(np.diff(instant[m]) > 60)+1):
                if len(part) > 25:
                    h, firm = shared(place[part], slope[part], shift[part])
                    if firm > 4:
                        single.append(h)
            out.append((x, y, shared(place[m], slope[m], shift[m])[0], len(np.unique(place[m])), single))
    return out


def proven(row, least):
    h, single = row[2], np.array(row[4])
    return len(single) > 1 and abs(h) >= least and abs(single.mean()) >= .8*least and (single*np.sign(h) > .15).all() and single.std(ddof=1)/len(single)**.5 < .5*abs(h)


def surface(rows, at):
    """Smooth height at the points `at`: small and unsure answers count little, and far from all of them it is zero."""
    p = np.array([r[:2] for r in rows])
    h = np.array([np.clip(r[2], -3, 3) for r in rows])
    noise = np.array([max(.3, np.std(r[4], ddof=1)/len(r[4])**.5) if len(r[4]) > 1 else 1. for r in rows])*1.6      # neighbours share readings
    like = lambda a, b: REAL**2*np.exp(-((a[:, None]-b[None])**2).sum(-1)/2/FADE**2)
    return like(at, p)@np.linalg.solve(like(p, p)+np.diag(noise**2), h)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('judged', type=Path)
    ap.add_argument('--mesh', type=Path, default=ROOT/'work/site.npz', help='the ground on which the edges were read')
    ap.add_argument('--least', type=float, default=.7, help='least height error that is corrected, cm')
    ap.add_argument('--output', type=Path, default=TABLE)
    opts = ap.parse_args()
    rows = answers(json.loads(opts.judged.read_text()))
    sure = np.array([r[:2] for r in rows if proven(r, opts.least)])
    print(f'{len(rows)} answers, {len(sure)} of them prove an error above {opts.least} cm')
    x, y = (np.arange(a, b+1) for a, b in (X, Y))
    at = np.stack(np.meshgrid(x, y), -1).reshape(-1, 2).astype(float)
    far = cKDTree(sure).query(at)[0]
    near = far < 6.5
    field = np.zeros(len(at))
    share = np.clip((6.5-far[near])/4, 0, 1)
    field[near] = surface(rows, at[near])*share*share*(3-2*share)
    field = (field*beside(at, near)).reshape(len(y), len(x))
    camera = np.load(BACKBONE/'sfm_full.npz')['world_from_cam0'][:, :3, 3]
    height = above(opts.mesh, camera)
    fine = np.isfinite(height)
    for x0, y0, x1, y1 in POSES:
        fine &= ~((camera[:, 0] > x0) & (camera[:, 0] < x1) & (camera[:, 1] > y0) & (camera[:, 1] < y1))
    height = 100*(height-np.median(height[fine]))
    parts, count = label(abs(field) > .4, np.ones((3, 3)))
    row, column = (np.clip(np.rint(camera[:, k]).astype(int)-lo[0], 0, len(ax)-1) for k, lo, ax in ((1, Y, y), (0, X, x)))
    asked = field[row, column]
    for k in range(1, count+1):
        j, i = np.nonzero(parts == k)
        most = field[j, i][abs(field[j, i]).argmax()]
        on = np.flatnonzero(fine & (abs(asked) > .3) & (parts[row, column] == k))
        track = [(float(height[q].mean()), float(asked[q].mean())) for q in np.split(on, np.flatnonzero(np.diff(on) > 60)+1) if len(q) > 4]
        share = sum(a*b for a, b in track)/sum(b*b for _, b in track) if track else None
        mine = [r for r in rows if proven(r, opts.least) and parts[int(np.rint(r[1]))-Y[0], int(np.rint(r[0]))-X[0]] == k]
        sound = np.mean([len(r[4]) > 2 and min(np.array(r[4])*np.sign(r[2])) > .35*abs(r[2]) for r in mine]) > .5 if mine else False      # three passages or more agree
        against = (share < SHARE and not sound) if track else len(j) < 15 or abs(most) < .6       # without a track only areas of some size
        against |= any(a <= x[i].mean() <= c and b <= y[j].mean() <= d for a, b, c, d in DOUBT)
        found = f'{"left" if against else "kept"} {10*most:+4.0f} mm, {len(j):4d} m2 at x {x[i].min()}..{x[i].max()}, y {y[j].min()}..{y[j].max()}'
        if track:
            passages, wanted = [round(a, 1) for a, _ in track], [round(b, 1) for _, b in track]
            print(f'{found}; the camera asks for {share:.1f} of it, passages {passages} against {wanted} cm' + ('; three passages agree' if sound else ''))
        else:
            print(f'{found}; no camera track')
        if against:
            field[parts == k] = 0
    field = gaussian_filter(field, .8)*(beside(at, near).reshape(field.shape) > 0)
    if opts.output.exists():                                   # the readings were taken on ground that already contains it
        for x0, y0, mm in json.loads(opts.output.read_text())['rows']:
            field[y0-Y[0], x0-X[0]:x0-X[0]+len(mm)] += np.array(mm)*.1
    mm, lines = np.rint(field*10).astype(int), []
    for j in np.flatnonzero(mm.any(1)):
        used = np.flatnonzero(mm[j])
        for run in np.split(used, np.flatnonzero(np.diff(used) > 3)+1):
            lines.append([int(x[run[0]]), int(y[j]), mm[j, run[0]:run[-1]+1].tolist()])
    note = 'MAP metres. Third correction of the paving in millimetres on a 1 m grid, on top of paving_grade.json: x of the first value, y, values eastward. Written by scripts/measure/edge_grade.py.'
    opts.output.write_text(json.dumps(dict(frame=note, x=X, y=Y))[:-1]+', "rows": [\n '+',\n '.join(json.dumps(r, separators=(',', ':')) for r in lines)+'\n]}\n')
    print(f'corrected {(abs(mm) > 5).sum()} m2 by more than 5 mm, {(abs(mm) > 10).sum()} m2 by more than 10 mm; from {mm.min()} to {mm.max()} mm')


if __name__ == '__main__':
    main()
