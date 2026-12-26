"""Moves joints and seams onto their dark lines in single July photos. Run it after joints.py wherever the height of the ground or a lane line changed.

.venv/bin/python scripts/measure/joint_place.py X0 Y0 X1 Y1 [X0 Y0 X1 Y1 ...] [--write] [--report work/joint_place.json]

joints.py finds the joints in overhead maps that mix all photos. Here every photo gives its own reading across the joint, so that an error of the ground,
of a pose and of the place are apart (paint_solve.py). A joint of the boxes moves only where at least two July passages agree, the shift is larger than LEAST
and than twice its uncertainty, and the dark line then lies closer to it in the photos of every passage. The shift changes smoothly along the joint.
Borders between two surfaces stay: they belong to the outlines. Boxes in MAP metres.
"""
import argparse
import json
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np

from mcity import ROOT
import edge_ortho
from edge_place import Top
import paint_shift
from paint_refit import calm, drift
from paint_solve import passages, solve

FITTED = ROOT/'layout/fitted/pavement_joints.json'
ACROSS = np.arange(-.12, .121, .01)
PIECE, STEP = 6., 3.          # length of a piece that is read at once, and the distance between pieces, metres
LEAST, SURE = .02, (.013, .02)   # smallest shift that is corrected, largest uncertainty that is allowed: of a short joint, of a piece of a long one
LONG = 12.                    # a longer joint may bend, metres
NEAR = 8.                     # farthest photo, metres
DARK = .03                    # how much darker the line must be than the paving beside it
RIM = np.r_[0:4, -4:0]
P = []


def cut(joints, boxes, top):
    """Pieces of all joints in the boxes: joint, way along it, middle, direction, side, points on the ground across it."""
    for n, joint in enumerate(joints):
        line = np.array(joint['line'], float)[:, :2]
        way = np.r_[0, np.linalg.norm(np.diff(line, axis=0), axis=1).cumsum()]
        for a in np.arange(0, max(way[-1]-1.5, .1), STEP):
            t = np.arange(a, min(a+PIECE, way[-1]), .06)
            p = np.stack([np.interp(t, way, line[:, k]) for k in (0, 1)], 1)
            m = p.mean(0)
            if joint['name'].startswith('border') or len(t) < 20 or not any(x0 < m[0] < x1 and y0 < m[1] < y1 for x0, y0, x1, y1 in boxes):
                continue
            d = (p[-1]-p[0])/np.linalg.norm(p[-1]-p[0])
            side = np.array([-d[1], d[0]])
            grid = (p[:, None]+ACROSS[None, :, None]*side).reshape(-1, 2)
            z = top(grid)
            if np.isfinite(z).mean() > .98:
                yield n, t.mean(), m, d, side, np.c_[grid, np.where(np.isfinite(z), z, np.nanmedian(z))]


def read(i):
    """Where one photo shows the dark lines: piece, shift to the left, slope against the height, size of a pixel, moment."""
    cv2.setNumThreads(1)
    views, lens, hoods = paint_shift.V['fns']
    v = views[i]
    c, ahead = v['pose'][:3, 3], v['pose'][:2, 2]
    middle = np.array([p[2] for p in P])
    near = [k for k in np.flatnonzero(np.hypot(*(middle-c[:2]).T) < NEAR) if (middle[k]-c[:2])@ahead > -1]
    if not near:
        return []
    image = np.log(np.maximum(cv2.cvtColor(cv2.imread(str(v['file'])), cv2.COLOR_BGR2GRAY).astype('f'), 3))
    hood, out = hoods[v['cam']], []
    for k in near:
        _, _, m, _, side, grid = P[k]
        uv, depth = edge_ortho.project(grid, v['pose'], *lens[v['cam']])
        ok = (depth > .6) & (uv > 3).all(1) & (uv < [1916, 1196]).all(1)
        if hood is not None:
            ok &= np.asarray(hood)[np.clip(uv[:, 1], 0, 1199).astype(int), np.clip(uv[:, 0], 0, 1919).astype(int)] == 0
        a = np.where(ok, cv2.remap(image, uv[:, 0].astype('f'), uv[:, 1].astype('f'), cv2.INTER_LINEAR).ravel(), np.nan).reshape(-1, len(ACROSS))
        whole = np.isfinite(a).all(1)
        u = uv.reshape(-1, len(ACROSS), 2)
        pixel = np.median(np.linalg.norm(u[:, -1]-u[:, 0], axis=1))/(len(ACROSS)-1)
        if whole.sum() < 20 or pixel < .33:                   # a centimetre across must cover a third of a pixel
            continue
        q = np.median(a[whole]-a[whole][:, RIM].mean(1, keepdims=True), 0)
        q -= np.polyval(np.polyfit(ACROSS[RIM], q[RIM], 1), ACROSS)
        e = int(q.argmin())
        if not 1 <= e <= len(q)-2 or q[e] > -DARK or q[e] > np.delete(q, range(max(e-2, 0), min(e+3, len(q)))).min()-DARK/2:
            continue
        bend = q[e-1]-2*q[e]+q[e+1]
        at = ACROSS[e]+.01*np.clip((q[e-1]-q[e+1])/(2*bend) if bend else 0, -1, 1)
        out.append([k, float(at), float((m-c[:2])@side/(c[2]-grid[:, 2].mean())), .01/pixel, paint_shift.moment(str(v['file']))])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('boxes', type=float, nargs='+')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--report', type=Path, default=ROOT/'work/joint_place.json')
    ap.add_argument('--jobs', type=int, default=6)
    opts = ap.parse_args()
    boxes = np.array(opts.boxes).reshape(-1, 4)
    data = json.loads(FITTED.read_text())
    P.extend(cut(data['joints'], boxes, Top()))
    paint_shift.load_views(.6, (*boxes[:, :2].min(0), *boxes[:, 2:].max(0)))
    with get_context('fork').Pool(opts.jobs) as pool:
        rows = [r for part in pool.imap_unordered(read, range(len(paint_shift.V['fns'][0])), 4) for r in part]
    piece = np.array([r[0] for r in rows])
    group = passages([[0]*8+['fns', 0, r[4]] for r in rows])
    shift, slope, size = np.array([r[1:4] for r in rows]).T
    found = {}
    for k in np.unique(piece):
        i = np.flatnonzero(piece == k)
        if len(i) < 8:
            continue
        x, cov, _, left = solve(shift[i], slope[i], size[i], group[i], ground=.010)
        per = [np.median(left[group[i] == g]) for g in np.unique(group[i]) if (group[i] == g).sum() >= 3]
        agree = sum(abs(v) < max(.012, .4*abs(x[0])) for v in per)
        n, way = P[k][:2]
        found.setdefault(n, []).append((way, x[0], np.hypot(cov[0, 0]**.5, .003), agree, len(per), k, x[1]))
    report = []
    for n, seen in sorted(found.items()):
        seen = np.array(seen)
        joint = data['joints'][n]
        line = np.array(joint['line'], float)[:, :2]
        way = np.r_[0, np.linalg.norm(np.diff(line, axis=0), axis=1).cumsum()]
        length = way[-1]
        row = dict(joint=n, name=joint['name'], at=np.round(np.mean(joint['line'], 0)[:2], 1).tolist())
        row['pieces'] = np.round(seen[:, [0, 1, 2, 3, 4, 6]], 3).tolist()      # way along it, shift, uncertainty, passages that agree, passages, height error
        report.append(row)
        good = (seen[:, 3] >= 2) & (seen[:, 3] > seen[:, 4]/2) & (seen[:, 2] < SURE[int(length > LONG)])
        good[good] = calm(seen[good])
        if not good.any():
            row['why'] = 'one passage only, or the passages disagree'
            continue
        q = seen[good]
        even = drift(q, q[:, 0])
        row |= dict(shift=round(float(np.median(q[:, 1])), 3), most=round(float(even[np.abs(even).argmax()]), 3), sure=round(float(np.median(q[:, 2])), 3), ground=round(float(np.median(q[:, 6])), 3))
        if not ((np.abs(even) > LEAST) & (np.abs(even) > 2.2*q[:, 2])).any():
            row['why'] = 'right' if np.abs(even).max() < LEAST else 'shift not larger than its uncertainty'
            continue
        # only where it moves: the rest of a long joint would hide the change
        was, now = [], []
        off = [(np.flatnonzero(piece == k), v) for k, v in zip(q[:, 5], even) if abs(v) > .01]
        mine = np.concatenate([i for i, _ in off])
        moved = np.concatenate([np.full(len(i), v) for i, v in off])
        sharp = 1/np.hypot(1, slope[mine])
        for g in np.unique(group[mine]):
            m = group[mine] == g
            if m.sum() >= 5:
                was.append(np.median(np.abs(shift[mine][m])*sharp[m]))
                now.append(np.median(np.abs(shift[mine][m]-moved[m])*sharp[m]))
        row |= dict(was=round(float(np.mean(was or [0])), 4), now=round(float(np.mean(now or [0])), 4), passages=len(was))
        if len(was) < 2 or np.mean(now) > .85*np.mean(was) or any(b > a+.005 for a, b in zip(was, now)):
            row['why'] = 'the dark line is not closer to the new place in every passage'
            continue
        if length <= LONG:
            # a joint across the lanes stays straight: a shift and a small turn, weighted by what was measured
            w = 1/np.hypot(q[:, 2], .004)
            fit = np.polyfit(q[:, 0], q[:, 1], 1, w=w) if np.ptp(q[:, 0]) > 3 else [0, np.average(q[:, 1], weights=w**2)]
            step = np.polyval(fit, way)
        else:
            step = drift(q, way)
        d = np.gradient(line, axis=0) if len(line) > 2 else np.repeat(np.diff(line, axis=0), 2, 0)
        side = np.stack([-d[:, 1], d[:, 0]], 1)/np.linalg.norm(d, axis=1)[:, None]
        row |= dict(why='moved', line=np.round(line+step[:, None]*side, 3).tolist())
    opts.report.write_text(json.dumps(report))
    for why in sorted({r['why'] for r in report}):
        print(f"{sum(r['why'] == why for r in report):4} joints: {why}")
    for r in report:
        if r['why'] == 'moved':
            print(f"  {r['name']:20} {r['joint']:4} at {r['at']}  by {100*r['shift']:+.1f}, most {100*r['most']:+.1f} cm, sure to {100*r['sure']:.1f}; off {100*r['was']:.1f} before, {100*r['now']:.1f} cm after, {r['passages']} passages")
            if opts.write:
                data['joints'][r['joint']] |= dict(line=r['line'], placed='July photos')
    if opts.write:
        FITTED.write_text(json.dumps(data))


if __name__ == '__main__':
    main()
