"""The closest photos of a place from different sides, laid flat on our ground, with all drawn lines on top: the last word on an edge.

.venv/bin/python scripts/measure/edge_look.py OUT.jpg 0.004 26.6,121.8 129.5,139 ...

One row for each place (east,north), up to five photos from different directions; up = north, right = east. The second number is the size of a pixel of
the flat photo in metres: 0.004 shows 1.04 m, 0.01 shows 2.6 m. Everything is drawn 1.4 times larger. Dashed lines are the scene: borders of surfaces
cyan, paint red, joints yellow, cracks green. Pale areas without detail are the hood of the car.

The line lies beside the edge to the same side in all photos: the line is misplaced. To opposite sides in photos from opposite directions: the ground has
the wrong height. July decides; November (--drive n24) only where July does not see the place, and it lies a few centimetres
beside July in places. Shadows, blades of grass, overexposed paint (use its middle) and the parallel edges of a curb look like errors and are none.
The lines are kept in work/edge_look/ and are drawn anew after a change of the layout."""
import argparse
import hashlib
import pickle
import sys
from pathlib import Path

import cv2
import numpy as np
import shapely as sh

import edge_ortho
from components.road.detail.crack import shapes as cracks
from components.road.detail.joint import shapes as joints
from components.road.marking.model import strokes
from components.road.surface.layout import surfaces
from edge_place import Top
from mcity import ROOT

SIZE, LARGER, PHOTOS = 260, 1.4, 5


def outlines(o):
    """All outlines and lines in nested tables."""
    if isinstance(o, dict):
        o = list(o.values())
    if isinstance(o, (list, tuple)):
        return [q for v in o for q in outlines(v)]
    return [o.boundary if 'Polygon' in o.geom_type else o] if hasattr(o, 'geom_type') else []


# what is drawn: colour, how to get it, the layout files it depends on
PARTS = {'surface': ((255, 230, 0), lambda: outlines(surfaces()), 'roads road_edges pedestrian edges ground_beds hill'),
         'paint': ((0, 0, 255), lambda: [r[4].boundary for r in strokes()], 'markings roads'),
         'joint': ((0, 230, 255), lambda: [sh.union_all(sh.polygons(np.asarray(r[2])[:, :, :2])).boundary for r in joints.sheets()],
                   'pavement_joints fitted/pavement_joints roads road_edges pedestrian'),
         'crack': ((0, 220, 0), lambda: [q.boundary for v in cracks.drawn().values() for q in v],
                   'pavement_cracks fitted/pavement_cracks fitted/pavement_sealer fitted/crack_shift')}


def drawn():
    """All lines with their colours. Working them out takes a minute, so each part is kept until one of its files changes."""
    lines = []
    for name, (colour, make, files) in PARTS.items():
        key = hashlib.md5(b''.join((ROOT/'layout'/(f+'.json')).read_bytes() for f in files.split())).hexdigest()[:12]
        kept = ROOT/'work/edge_look'/f'{name}_{key}.pkl'
        if not kept.exists():
            kept.parent.mkdir(parents=True, exist_ok=True)
            kept.write_bytes(pickle.dumps(make()))
        lines += [(g, colour) for g in pickle.loads(kept.read_bytes()) if not g.is_empty]
    return lines


def dashes(picture, middle, scale):
    """Draw the lines around a place onto its flat photo."""
    n = len(picture)
    window = sh.box(*(middle-SIZE*scale/2), *(middle+SIZE*scale/2))
    gaps = np.add.outer(np.arange(n), np.arange(n))//9 % 3 == 0
    for k in TREE.query(window):
        for part in sh.get_parts(sh.intersection(LINES[k][0], window)):
            if part.geom_type == 'LineString':
                at = (np.asarray(part.coords)[:, :2]-middle)*[1, -1]/scale*LARGER+n/2
                mask = np.zeros((n, n), 'u1')
                cv2.polylines(mask, [np.round(at*8).astype(int)], False, 1, 1, cv2.LINE_8, 3)
                picture[(mask > 0) & gaps] = LINES[k][1]


def row(place, scale):
    """Flat photos of one place, the closest from each direction."""
    middle = np.array([float(q) for q in place.split(',')])
    b = (np.arange(SIZE)-SIZE/2)*scale
    ground = np.stack(np.meshgrid(middle[0]+b, middle[1]-b), -1).reshape(-1, 2)
    z = TOP(ground)
    z = np.where(np.isfinite(z), z, np.nanmedian(z))
    to = middle-EYE[:, :2]
    r = np.hypot(*to.T)
    near = np.flatnonzero((r < 9) & (r > 1) & ((to*AXIS).sum(1) > .5))
    sides, out = [], []
    for i in near[np.argsort(r[near])]:
        side = np.arctan2(*-to[i])
        if any(abs(np.angle(np.exp(1j*(side-e)))) < .5 for e in sides):
            continue
        uv, depth = edge_ortho.project(np.c_[ground, z], VIEWS[i]['pose'], *LENS[VIEWS[i]['cam']])
        uv = uv.reshape(SIZE, SIZE, 2).astype('f')
        if (uv < 2).any() or (uv > [1917, 1197]).any() or (depth < .5).any():
            continue
        flat = cv2.remap(cv2.imread(str(VIEWS[i]['file'])), uv[..., 0], uv[..., 1], cv2.INTER_LINEAR)
        if flat.mean() > 215 or flat.std() < 6:       # the hood, or nothing but white
            continue
        sides.append(side)
        flat = cv2.resize(flat, None, fx=LARGER, fy=LARGER, interpolation=cv2.INTER_CUBIC)
        dashes(flat, middle, scale)
        cv2.putText(flat, f"{place} {Path(VIEWS[i]['file']).stem}", (3, 12), 0, .38, (255, 0, 255), 1, cv2.LINE_AA)
        out.append(cv2.copyMakeBorder(flat, 1, 1, 1, 1, cv2.BORDER_CONSTANT))
        if len(out) == PHOTOS:
            break
    n = int(SIZE*LARGER)+2
    return np.hstack(out+[np.zeros((n, n, 3), 'u1')]*(PHOTOS-len(out)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('out', type=Path)
    parser.add_argument('pixel', type=float, help='metres per pixel of the flat photo')
    parser.add_argument('--drive', choices=('fns', 'n24'), default='fns', help='photos of July or of November')
    parser.add_argument('places', nargs='+', help='east,north')
    opts = parser.parse_args([' '+a if a[:1] == '-' and a[1:2].isdigit() else a for a in sys.argv[1:]])      # places west of the origin
    TOP, LINES = Top(), drawn()
    TREE = sh.STRtree([g for g, _ in LINES])
    VIEWS, LENS = (edge_ortho.july_views if opts.drive == 'fns' else edge_ortho.november_views)(.5)
    EYE, AXIS = np.array([v['pose'][:3, 3] for v in VIEWS]), np.array([v['pose'][:2, 2] for v in VIEWS])
    cv2.imwrite(str(opts.out), np.vstack([row(p.strip(), opts.pixel) for p in opts.places]), [cv2.IMWRITE_JPEG_QUALITY, 88])
