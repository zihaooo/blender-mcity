"""Cross-section of the curbs at the open joints between their castings, from the photos of each drive on its own.

.venv/bin/python scripts/measure/curb_section.py OUT.json main_block 102.71 105.98 ... [--drive n24]

A joint is a dark line that follows the surface: along the gutter, up the face and over the top. From a camera beside it, its shape in the photo shows the
heights. The section of layout/road_edges.json (edges.levels) is laid over the photos with six unknowns, and the darkest line wins:
  level   height of the gutter at its joint with the road against our mesh
  fall    how far the foot of the curb lies below that
  rise    height of the top above the gutter joint
  face    shift of foot and face, positive away from the road
  along   shift of the joint along the street at the gutter and at the back; photos from both sides tell it from a height
"score" is the mean darkness along the line; "ours" are fall and rise of our mesh. Trust a joint when both drives agree."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

import edge_ortho
from components.road.surface.edges import DATA, TOP, knots, levels, stations
from components.road.surface.layout import outlines
from edge_place import Top

REACH, SIDE = 7.5, 5.5                                         # farthest camera from the joint, and farthest along the street, m
H = np.arange(-.09, .23, .004)                                 # heights above our gutter joint
ALONG = np.arange(-.20, .201, .01)
TAPS = np.array([-.04, -.03, 0, .03, .04])                     # the joint and the concrete beside it
SHARES = np.array([*DATA['section']['levels'], 1])
LOW, HIGH = np.array([-.035, -.02, .0, -.10, -.15, -.15]), np.array([.035, .055, .19, .10, .15, .15])


def darkness(photo, view, lens, spot):
    """How much darker than its sides the photo is at every place across the curb, height and shift along the street."""
    p0, across, along, t, z0 = spot
    xy = (p0+across*t[:, None])[:, None, None, None]+along*(ALONG[:, None]+TAPS)[None, None, :, :, None]
    xy = np.broadcast_to(xy, (len(t), len(H), len(ALONG), len(TAPS), 2))
    z = np.broadcast_to((z0+H)[None, :, None, None], xy.shape[:-1])
    uv, _ = edge_ortho.project(np.c_[xy.reshape(-1, 2), z.reshape(-1)], view['pose'], *lens)
    uv = uv.reshape(len(t)*len(H), -1, 2).astype('f')
    v = cv2.remap(photo, uv[..., 0], uv[..., 1], cv2.INTER_LINEAR).reshape(xy.shape[:-1])
    side = np.minimum(v[..., :2].mean(-1), v[..., 3:].mean(-1))
    return np.clip((side-v[..., 2])/(side+20), -.05, .30)


def line(p, t, bends):
    """Heights of the section with the unknowns p (n, 6) at the places t, and its shift along the street."""
    level, fall, rise, face, a, b = p.T[:, :, None]
    foot = bends[0]+face
    out = level-fall*np.clip(t/np.maximum(foot, .02), 0, 1)
    for k in range(len(SHARES)-1):
        lo, hi = bends[k]+face, bends[k+1]+(face if k+1 < len(SHARES)-1 else 0)
        part = np.clip((t-lo)/np.maximum(hi-lo, 1e-3), 0, 1)
        out = out+(SHARES[k+1]-SHARES[k])*part*(rise+fall)
    return out, a+(b-a)*t/t[-1]


def best(volume, t, bends, rng):
    """The unknowns with the darkest line."""
    grid, k = volume, np.arange(len(t))

    def value(p):
        h, o = line(p, t, bends)
        i, j = (h-H[0])/(H[1]-H[0]), (o-ALONG[0])/(ALONG[1]-ALONG[0])
        i0, j0 = np.clip(i.astype(int), 0, len(H)-2), np.clip(j.astype(int), 0, len(ALONG)-2)
        fi, fj = np.clip(i-i0, 0, 1), np.clip(j-j0, 0, 1)
        return ((grid[k, i0, j0]*(1-fi)+grid[k, i0+1, j0]*fi)*(1-fj)+(grid[k, i0, j0+1]*(1-fi)+grid[k, i0+1, j0+1]*fi)*fj).mean(1)
    p = rng.uniform(LOW, HIGH, (60000, 6))
    size = (HIGH-LOW)*.16
    for _ in range(9):
        v = np.concatenate([value(q) for q in np.array_split(p, max(1, len(p)//10000))])
        top = p[np.argsort(-v)[:150]]
        p = np.clip(np.vstack([top, np.repeat(top, 60, 0)+rng.normal(size=(9000, 6))*size]), LOW, HIGH)
        size *= .62
    v = value(top)
    good = top[v > v.max()-.004]                                # what fits nearly as well shows how sure it is
    return top[v.argmax()], float(v.max()), np.ptp(good, axis=0)


def measure(ring, station):
    """One joint, or None without enough photos."""
    curb = next((c for c in ITEM['curb'] if c[0] <= station <= c[1]), None)
    if curb is None:
        return None
    s, xy, normal = RING
    (width, top), here = ((knots(c, s) if isinstance(c, list) else np.full(len(s), c) for c in (*curb, TOP)[2:4])), int(round(station/(s[1]-s[0]))) % len(s)
    p0, across = xy[here], normal[here]/np.linalg.norm(normal[here])
    edge, along = EDGE[here], np.array([across[1], -across[0]])
    p0 = p0+across*edge
    pan, back = width[here]-top[here], width[here]
    bends = np.r_[pan+levels(ITEM, s, top)[:, here], back]
    t = np.arange(.03, back-.01, .01)
    z0 = float(TOPS((p0+across*.03)[None])[0])
    ours = TOPS(p0+across*t[:, None])-z0
    c = p0+across*pan
    away = c-EYE[:, :2]
    r, lever = np.hypot(*away.T), -away @ along
    use = []
    for i in np.flatnonzero((r < REACH) & (r > 1.5) & (abs(lever) < SIDE) & ((away*AXIS).sum(1) > .5)):
        ends = np.array([[*(p0-across*.02), z0], [*(p0+across*back), z0+.1]])
        uv, depth = edge_ortho.project(ends, VIEWS[i]['pose'], *LENS[VIEWS[i]['cam']])
        hood = HOODS[VIEWS[i]['cam']]
        if (depth < .5).any() or (uv < 30).any() or (uv > [1890, 1170]).any() or hood is not None and max(hood[int(y), int(x)] for x, y in uv):
            continue
        use.append((r[i], lever[i], i))
    kept = []
    for d, l, i in sorted(use):
        if all(abs(l-m) >= .35 for _, m, _ in kept):
            kept.append((d, l, i))
    if len(kept) < 3:
        return None
    volume = np.mean([darkness(cv2.GaussianBlur(cv2.imread(str(VIEWS[i]['file']), 0), (0, 0), .8).astype('f'), VIEWS[i], LENS[VIEWS[i]['cam']],
                               (p0, across, along, t, z0)) for _, _, i in kept], axis=0)
    p, score, spread = best(volume, t, bends, np.random.default_rng(0))
    near = [round(float(100*q), 1) for q in p]
    foot = int(np.argmin(abs(t-bends[0]+.01)))
    return dict(ring=ring, at=station, photos=len(kept), sides=[round(float(q), 1) for q in (min(l for _, l, _ in kept), max(l for _, l, _ in kept))],
                score=round(score, 3), **dict(zip(('level', 'fall', 'rise', 'face'), near)), along=near[4:], open=[round(float(100*q), 1) for q in spread[:4]],
                ours=[round(100*float(q), 1) for q in (-ours[foot], np.median(ours[t > back-.10]))], xy=[round(float(q), 2) for q in c])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('out', type=Path)
    parser.add_argument('ring')
    parser.add_argument('at', type=float, nargs='+', help='stations of the joints')
    parser.add_argument('--drive', choices=('fns', 'n24'), default='fns')
    opts = parser.parse_args()
    cv2.setNumThreads(1)
    ITEM, outline, TOPS = DATA['rings'][opts.ring], outlines()[opts.ring], Top()
    RING = stations(outline)
    EDGE = knots(ITEM['edge'], RING[0], outline.length)
    VIEWS, LENS = (edge_ortho.july_views if opts.drive == 'fns' else edge_ortho.november_views)(.3)
    VIEWS = edge_ortho.steady(VIEWS)
    HOODS = edge_ortho.hoods(VIEWS)
    EYE, AXIS = np.array([v['pose'][:3, 3] for v in VIEWS]), np.array([v['pose'][:2, 2] for v in VIEWS])
    found = [q for q in (measure(opts.ring, a) for a in opts.at) if q]
    opts.out.write_text(json.dumps(found))
