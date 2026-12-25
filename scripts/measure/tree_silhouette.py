"""Fit height, width and place of the woodland plants to the sky of the July photographs, on the whole outline of each crown.

  render.py FOLDER --sample VIEWS.json --assembly-pass --samples 1 --batch
  tree_silhouette.py --asm FOLDER --sample VIEWS.json --output ROWS.json [--write]

tree_skyline.py looks at the top edge only. Here every plant gets an upright board through its stem, turned to the camera. The photo sky and
the object pictures of the scene are laid on that board, for every view that shows the plant. A changed plant moves its own outline on the
board. Photo sky that it covers counts against it, and so do places where the photo shows no sky and nothing would stand any more. What lies
behind a nearer object is left out. Points on the leaves (crown_points.py) give the outline of a plant for any size, turn and seed of its kind,
seen in perspective. Trees with traced limbs are not judged. A plant moves at most 0.9 m, so that it keeps its colour in plant_tint.json,
unless --move and --names give a few plants more room.
Trees inside the site, landmarks and rows with a correction by hand are listed in the output, but never written. Check the result with new object pictures of views that were not used here.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

import cv2
import numpy as np
import shapely as sh

from mcity import ROOT, WORK
from mcity.camera import calibration, view_files
from mcity.passes import labels
from mcity.plan import WOODLAND, vegetation, write_woodland
from tree_heights import clear, lower

STEP, SIDE = 4, 56             # every fourth pixel; cells of a board
SKY, SOLID, NONE = 1, 0, 2     # photo
HOLE = 65535
FLAT = ('fence', 'gate', 'ground', 'lawn', 'tall_grass', 'segment', 'intersection', 'roundabout', 'highway', 'pad', 'bridge', 'curb', 'sidewalk', 'marking', 'guardrail', 'barrier', 'facade', 'hill')
OWN, EMPTY, FAR, NEAR = 0, 1, 2, 3   # scene
SCREEN, THROUGH = 2.5, .0005   # height of the fence with its screen; share of the leaves that may come through it


NAMES = []


def small(view):
    """Photo sky and object numbers of one view, on every fourth pixel."""
    cv2.setNumThreads(1)
    path, hood, mask = view_files(view)
    if mask is None or not Path(mask).exists():
        return None
    share = cv2.resize(cv2.imread(str(mask), 0), None, fx=1/STEP, fy=1/STEP, interpolation=cv2.INTER_AREA)
    photo = np.where(share > 200, SKY, np.where(share < 55, SOLID, NONE)).astype('u1')
    photo[hood[2::STEP, 2::STEP] != 0] = NONE
    seen = labels(OPTS.asm, view)
    front = building(view)
    if front is not None:                 # a wall or roof that the photograph shows must stay free as well, like the sky
        img = cv2.resize(cv2.imread(str(path)), None, fx=1/STEP, fy=1/STEP, interpolation=cv2.INTER_AREA).astype('f')
        img = cv2.GaussianBlur(img, (0, 0), 1.2)
        green = (2*img[..., 1]-img[..., 0]-img[..., 2])/(img.sum(2)+1)
        photo[(front > 0) & (green < OPTS.green) & (photo == SOLID)] = SKY
        seen[seen == NAMES.index('far_building_001')] = 0
    empty = (seen == 0).astype('u1')
    holes = (empty > 0) & (cv2.morphologyEx(empty, cv2.MORPH_OPEN, np.ones((25, 25), 'u1')) == 0)
    seen[holes] = HOLE                    # small gaps between leaves: the sky masks do not draw them
    return photo, seen[2::STEP, 2::STEP]


def building(view):
    """Outline of the brick building north of the fence in one view, on every fourth pixel."""
    b = json.loads((ROOT/'layout/placements/far_buildings.json').read_text())['brick']
    pose, (c, s) = np.array(view['pose']), (np.cos(b['yaw']), np.sin(b['yaw']))
    if np.hypot(b['at'][0]-pose[0, 3], b['at'][1]-pose[1, 3]) > 190:
        return None
    out = np.zeros((1200//STEP, 1920//STEP), 'u1')
    for part in b['blocks']:
        q = np.array([(x, *r) for x in part['ends'] for r in part['roof']]+[(x, y, 13.) for x in part['ends'] for y in part['walls']], float)
        q = np.c_[b['at'][0]+c*q[:, 0]-s*q[:, 1], b['at'][1]+s*q[:, 0]+c*q[:, 1], q[:, 2]]
        uv = pixels(q, pose, view['cam'])
        if (uv[:, 0] >= 0).all():
            cv2.fillConvexPoly(out, cv2.convexHull(uv.astype('i4')), 1)
    return out if out.any() else None


def pixels(points, pose, cam):
    """Image places of MAP points, on every fourth pixel. Points outside the image get -1."""
    q = (points-pose[:3, 3])@pose[:3, :3]
    k, d = CAL[cam]
    ok = (q[:, 2] > .3) & (np.abs(q[:, 0]) < 1.05*q[:, 2]) & (np.abs(q[:, 1]) < .75*q[:, 2])
    out = np.full((len(q), 2), -1)
    if ok.any():
        uv = cv2.projectPoints(q[ok], np.zeros(3), np.zeros(3), k, d)[0][:, 0]
        uv = np.floor(uv/STEP).astype(int)
        uv[(uv < 0).any(1) | (uv[:, 0] >= 1920//STEP) | (uv[:, 1] >= 1200//STEP)] = -1
        out[ok] = uv
    return out


def boards(number, row):
    """The photo and the scene on the board of one plant, for each view that shows it."""
    x, y, h, w = row[2:6]
    z = float(ground(x, y))
    lat = (np.arange(SIDE)+.5)/SIDE*1.8*w-.9*w
    up = (np.arange(SIDE)+.5)/SIDE*1.45*h
    a, b = np.meshgrid(lat, up)
    found = []
    for i in SEEN.get(number, ()):
        pose, cam = POSES[i], VIEWS[i]['cam']
        away = np.array([x, y])-pose[:2, 3]
        dist = float(np.hypot(*away))
        if dist < 1.2*w:
            continue
        side = np.array([away[1], -away[0]])/dist
        uv = pixels(np.c_[x+side[0]*a.ravel(), y+side[1]*a.ravel(), z+b.ravel()], pose, cam)
        ok = uv[:, 0] >= 0
        if ok.mean() < .25:
            continue
        photo, scene = np.full(SIDE*SIDE, NONE, 'u1'), np.full(SIDE*SIDE, NEAR, 'u1')
        photo[ok] = PHOTO[i][uv[ok, 1], uv[ok, 0]]
        n = SCENE[i][uv[ok, 1], uv[ok, 0]]
        hole = n == HOLE
        n = np.where(hole, 0, n)
        gap = np.where(hole, FAR, np.where(n == 0, EMPTY, np.where(n == number, OWN, np.where(reach(n, pose) >= dist, FAR, NEAR))))
        scene[ok] = gap
        size = 1.8*w*1.45*h/SIDE**2*(960/dist)**2                    # pixels of a cell
        if (scene == OWN).sum()*size < 150:
            continue
        found.append((photo.reshape(SIDE, SIDE), scene.reshape(SIDE, SIDE), size, dist, side, away/dist, float(pose[2, 3]-z), i))
    return found


def reach(numbers, pose):
    """Distance of the objects with these numbers from the camera."""
    return np.hypot(PLACE[numbers, 0]-pose[0, 3], PLACE[numbers, 1]-pose[1, 3])


def outline(points, row, at, view):
    """Cells of the board that a plant covers, seen in perspective. points: leaves in units of width and height. at: the place of the board."""
    _, _, _, dist, side, ahead, eye, _ = view
    kind, seed, x, y, h, w, turn = row
    c, s = np.cos(np.radians(turn)), np.sin(np.radians(turn))
    px, py = w*(c*points[:, 0]-s*points[:, 1])+x-at[2], w*(s*points[:, 0]+c*points[:, 1])+y-at[3]
    near = dist/np.maximum(dist+px*ahead[0]+py*ahead[1], .3*dist)
    j = np.floor(((px*side[0]+py*side[1])*near/at[5]+.9)/1.8*SIDE).astype(int)
    k = np.floor((eye+(h*points[:, 2]-eye)*near)/at[4]/1.45*SIDE).astype(int)
    ok = (j >= 0) & (j < SIDE) & (k >= 0) & (k < SIDE)
    count = np.bincount(k[ok]*SIDE+j[ok], minlength=SIDE*SIDE).reshape(SIDE, SIDE).astype('f')
    full = count.sum()/max((count > 0).sum(), 1)
    return cv2.blur(count, (3, 3)) > OPTS.dense*full


def gain(found, at, row, points):
    """Pixels that agree with the photographs when this row stands in place of the one that was drawn."""
    total = 0.
    for view in found:
        photo, scene, size = view[:3]
        new, now = outline(points, row, at, view), scene == OWN
        known = (scene != NEAR) & (photo != NONE)
        # Behind the crown that was drawn something else may stand, so an uncovered place counts less than a covered one.
        value = np.where(photo == SKY, -1., np.where(now, .6, np.where(scene == EMPTY, .7, 0.)))
        value[(photo == SKY) & (scene == FAR)] = 0
        total += size*min(1., 25000/max(size*now.sum(), 1))*(value*(new & known)).sum()
    return total


def one(job):
    number, row = job
    found = boards(number, row)
    if len(found) < 3:
        return number, None
    every = -(-len(found)//OPTS.most)
    found = [(*v[:2], v[2]*every, *v[3:]) for v in found[::every]]
    kind, seed, x, y, h, w, turn = row
    weight = [s*min(1., 25000/max(s*(c == OWN).sum(), 1)) for _, c, s, *_ in found]
    sky = sum(a*((p == SKY) & (c == OWN)).sum() for a, (p, c, *_) in zip(weight, found))
    own = sum(a*((p != NONE) & (c == OWN)).sum() for a, (p, c, *_) in zip(weight, found))
    shapes = {int(k.split('|')[1]): SHAPE[k] for k in SHAPE if k.startswith(kind+'|')}
    if seed not in shapes:
        return number, None
    if OPTS.test:
        inter = both = 0
        for v in found:
            new, now, free = outline(shapes[seed], row, row, v), v[1] == OWN, (v[1] == OWN) | (v[1] == EMPTY)
            inter, both = inter+(new & now).sum(), both+((new | now) & free).sum()
        return number, dict(overlap=round(float(inter/max(both, 1)), 3), size=float(own), kind=kind)
    cost = lambda r: .02*own*(abs(np.log(r[4]/h))+abs(np.log(r[5]/w))+.6*np.hypot(r[2]-x, r[3]-y)/w)
    value = lambda r: gain(found, row, r, shapes[r[1]])-cost(r)
    old = value(row)
    first = sorted(((value([kind, sd, x, y, h, w, (turn+t) % 360]), sd, (turn+t) % 360) for sd in shapes for t in range(0, 360, 15)), reverse=True)
    best, top = old, list(row)
    starts = [[kind, sd, x, y, h, w, t] for _, sd, t in [(0, seed, turn), *first[:3]]]
    if OPTS.move > .9:   # a plant that stands in the wrong place: look all round it, also for a lower one
        wide = [[kind, seed, x+m*np.cos(a), y+m*np.sin(a), h*f, w, turn] for m in (.45*OPTS.move, .9*OPTS.move) for a in np.arange(0, 2*np.pi, np.pi/4) for f in (1., .65)]
        starts += sorted(wide, key=value, reverse=True)[:4]
    for here in starts:
        step = np.array([.12, .12, .45, .45, 8.])
        at = value(here)
        while step[0] > .02:
            better = False
            for d in np.vstack([np.diag(step), -np.diag(step), [[step[0], step[1], 0, 0, 0], [-step[0], -step[1], 0, 0, 0]]]):
                r = [kind, here[1], here[2]+d[2], here[3]+d[3], np.clip(here[4]+d[0]*h, .5*h, 1.25*h), np.clip(here[5]+d[1]*w, .5*w, 1.25*w), here[6]+d[4]]
                if np.hypot(r[2]-x, r[3]-y) > OPTS.move:
                    continue
                v = value(r)
                if v > at+1e-6:
                    here, at, better = r, v, True
            if not better:
                step = step/2
        if at > best:
            best, top = at, here
    top = [kind, top[1], *(round(float(t), 2) for t in top[2:6]), int(round(top[6])) % 360]
    return number, dict(new=top, gain=round(float(best-old)), value=round(float(old)), without=round(float(-old)), sky=round(float(sky)), own=round(float(own)), views=len(found))


def limited(old, new, site):
    """The new row, but not nearer to the fence with half its width than the old one, and not in the gate shed or the water tower."""
    fence, new = site.exterior, list(new)
    before, now = (fence.distance(sh.Point(r[2:4])) for r in (old, new))
    if now < before and now < new[5]/2:
        new[2:4], now = old[2:4], before
    if new[5] > old[5] and now < new[5]/2:
        new[5] = round(max(old[5], min(new[5], 2*now+.4)), 2)
    return new if clear([new]) == [new] or clear([old]) != [old] else old


def through_fence(row, site):
    """Share of the leaves that would stand on the road side of the fence, below its top."""
    kind, seed, x, y, h, w, turn = row
    points = SHAPE.get(f'{kind}|{seed}')
    if points is None or site.exterior.distance(sh.Point(x, y)) > .75*w:
        return 0.
    c, s = np.cos(np.radians(turn)), np.sin(np.radians(turn))
    low = h*points[:, 2] < SCREEN
    return float((low & sh.contains_xy(site, w*(c*points[:, 0]-s*points[:, 1])+x, w*(s*points[:, 0]+c*points[:, 1])+y)).mean())


def behind_fence(row, site):
    """The same plant, moved away from the fence by up to 0.6 m or made narrower, so that no leaves come through the screen."""
    if through_fence(row, site) <= THROUGH or site.contains(sh.Point(row[2:4])):
        return row
    foot = site.exterior.interpolate(site.exterior.project(sh.Point(row[2:4])))
    away = np.array(row[2:4])-[foot.x, foot.y]
    away /= max(np.hypot(*away), 1e-6)
    for narrow in np.arange(1., .45, -.04):
        for m in (0., .2, .4, .6):
            new = [*row[:2], *(round(float(t), 2) for t in np.array(row[2:4])+m*away), row[4], round(float(row[5]*narrow), 2), row[6]]
            if through_fence(new, site) <= THROUGH:
                return new
    return new


def write(result, plan):
    """Changes the rows of woodland.json. Rows that a correction of vegetation.json names stay, or the correction would be lost."""
    rows, named, site = json.loads(WOODLAND.read_text())['rows'], [c[0] for c in plan['corrections']], sh.Polygon(plan['site_outline'])
    fitted, kept = [r for r in rows if r not in named] if OPTS.tidy else [], {}
    for name, r in result.items():
        if r['gain'] < OPTS.least:
            continue
        new = limited(r['row'], r['new'], site) if name.startswith('tree_line') else r['new']
        if r['row'] in rows and r['row'] not in named:
            rows[rows.index(r['row'])] = new
            fitted.append(new)
        else:
            kept[name] = [r['row'], new, r['gain']]
    # The outline counts all views together: no top may stand in open sky in the views that tree_heights.py takes, and no leaves in the fence.
    for old, new in zip(fitted, [behind_fence(r, site) for r in lower(fitted, OPTS.jobs)]):
        rows[rows.index(old)] = new
    write_woodland(rows)
    print(f'{len(fitted)} rows of the woodland written. For these the hand decides:')
    for name, k in kept.items():
        print(' ', name, *k)
    return kept


def main():
    global OPTS, NAMES, SHAPE, CAL, VIEWS, POSES, PHOTO, SCENE, SEEN, PLACE, ground
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--result', type=Path, help='only write what an earlier run found')
    ap.add_argument('--tidy', action='store_true', help='change nothing but plants that stand in open sky or push leaves through the fence')
    ap.add_argument('--asm', type=Path, help='folder of the object pictures')
    ap.add_argument('--sample', type=Path, help='their July views')
    ap.add_argument('--shapes', type=Path, default=WORK/'crown_points.npz', help='from crown_points.py')
    ap.add_argument('--dense', type=float, default=.08, help='share of the mean point count from which a cell of the board is covered')
    ap.add_argument('--test', action='store_true', help='only compare the outlines of the points with the object pictures')
    ap.add_argument('--only', type=Path, help='JSON list of the instants to use; the others stay for the check')
    ap.add_argument('--output', type=Path, help='what was found for each plant')
    ap.add_argument('--green', type=float, default=.03, help='a pixel in front of the building is a plant when it is greener than this')
    ap.add_argument('--least', type=float, default=2500, help='smallest gain in pixels, over all views, that changes a plant')
    ap.add_argument('--most', type=int, default=70, help='views per plant; more are thinned out evenly')
    ap.add_argument('--move', type=float, default=.9, help='largest move of a plant in metres; the board of a plant reaches 0.9 of its width to each side')
    ap.add_argument('--names', nargs='+', help='judge only these plants')
    ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--write', action='store_true', help='change layout/fitted/woodland.json')
    OPTS = ap.parse_args()
    data = np.load(OPTS.shapes)
    SHAPE = {k: data[k] for k in data.files}
    if OPTS.result or OPTS.tidy:
        write(json.loads(OPTS.result.read_text()) if OPTS.result else {}, vegetation())
        return
    NAMES = names = json.loads((OPTS.asm/'assemblies.json').read_text())
    use = set(json.loads(OPTS.only.read_text())) if OPTS.only else None
    VIEWS = [v for v in json.loads(OPTS.sample.read_text()) if v.get('drive', 'fns') == 'fns' and (v['g']+2) % 10 and (use is None or v['g'] in use)]
    CAL = {c: calibration(c) for c in (0, 1, 2, 3, 5)}
    with ProcessPoolExecutor(OPTS.jobs) as pool:
        data = list(pool.map(small, VIEWS, chunksize=8))
    VIEWS = [v for v, d in zip(VIEWS, data) if d]
    PHOTO, SCENE = np.stack([d[0] for d in data if d]), np.stack([d[1] for d in data if d])
    POSES = np.array([v['pose'] for v in VIEWS])
    grid = np.load(WORK/'foundations.npy')
    ground = lambda x, y: grid[np.clip(int((y+48)*4), 0, grid.shape[0]-1), np.clip(int((x+75)*4), 0, grid.shape[1]-1)]
    plan = vegetation()
    rows = {f'tree_line_{i:03d}': r for i, r in enumerate(plan['landmarks']+plan['outside'], 1)}
    rows.update({f'tree_{i:03d}': r for i, r in enumerate(plan['inside'], 1)})
    PLACE = np.full((len(names), 2), 1e6)
    for line in (ROOT/'layout/objects.csv').read_text().splitlines()[1:]:
        name, *rest = line.split(',')
        if name in names:
            PLACE[names.index(name)] = [float(t) for t in rest[:2]]
    index = {n: i for i, n in enumerate(names)}
    # The centre of a fence or of a piece of ground says nothing about which of the two is nearer. A plant that shows stands behind it.
    PLACE[[i for i, n in enumerate(names) if n.startswith(FLAT)]] = np.nan
    for name, r in rows.items():
        if name in index:
            PLACE[index[name]] = r[2:4]
    SEEN = {}
    for i in range(len(VIEWS)):
        n, c = np.unique(SCENE[i], return_counts=True)
        for a in n[(c > 9) & (n != HOLE)]:
            SEEN.setdefault(int(a), []).append(i)
    traced = {f.stem for f in (ROOT/'layout/placements/limbs').glob('*.json')}
    jobs = [(index[n], r) for n, r in rows.items() if index.get(n) in SEEN and n not in traced and (not OPTS.names or n in OPTS.names)]
    with ProcessPoolExecutor(OPTS.jobs) as pool:
        result = {names[n]: dict(row=rows[names[n]], **f) for n, f in pool.map(one, jobs, chunksize=4) if f}
    OPTS.output.write_text(json.dumps(result, indent=0))
    if OPTS.test:
        o, z = (np.array([r[k] for r in result.values()]) for k in ('overlap', 'size'))
        print(f'dense {OPTS.dense}: overlap of outlines {(o*z).sum()/z.sum():.3f} by size, median {np.median(o):.3f}')
        return
    total = lambda key: sum(r[key] for r in result.values())
    print(f"{len(VIEWS)} views, {len(result)} plants judged, photo sky under plants {total('sky'):,} of {total('own'):,} pixels")
    changed = {n: r for n, r in result.items() if r['gain'] >= OPTS.least}
    print(f"{len(changed)} plants change, expected gain {sum(r['gain'] for r in changed.values()):,} pixels")
    gone = {n: r for n, r in result.items() if r['value']+r['gain'] < 0 and r['own'] > OPTS.least}
    print(f'{len(gone)} plants cover more sky than crown in every size:', sorted(gone))
    if OPTS.write:
        write(result, plan)


if __name__ == '__main__':
    main()
