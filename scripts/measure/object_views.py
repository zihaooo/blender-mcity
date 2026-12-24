"""Screen the full training drive for views of one or more inventory assemblies.
A projection is a candidate only. Actual visibility still needs a part detector or review.
"""
import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np

from mcity import BACKBONE, DRIVE, ROOT, WORK
from mcity.camera import CAMS, calibration, pinhole
from mcity.observe import index


class Drive:
    def __init__(self):
        with (DRIVE/'index/frames.csv').open() as f:
            self.rows = {int(r['g']): r for r in csv.DictReader(f) if not int(r['held_out'])}
        sfm = np.load(BACKBONE/'sfm_full.npz')
        g = list(self.rows)
        assert np.array_equal(sfm['g'][g], g)
        rig = {v['cam']: np.array(v['pose']) for v in index()[0] if v['g'] == 0}
        self.poses = np.stack([sfm['world_from_cam0'][g] @ (np.linalg.inv(rig[0]) @ rig[c])
                               for c in CAMS], axis=1).reshape(-1, 4, 4)
        self.keys = [(i, c) for i in g for c in CAMS]
        self.ids = {key: i for i, key in enumerate(self.keys)}
        self.intrinsics = {c: calibration(c) for c in CAMS}
        self.cam = np.tile(CAMS, len(g))

    def view(self, key):
        g, c = key
        r = self.rows[g]
        return dict(g=g, cam=c, base=f"chunks/{r['chunk']}/processed/native/000",
                    file=f"{int(r['t']):03d}_{c}.png", pinhole=pinhole(c),
                    pose=self.poses[self.ids[key]].tolist())

    def candidates(self, center, size, reach=65):
        delta = self.poses[:, :3, 3] - center
        local = -np.einsum('ni,nij->nj', delta, self.poses[:, :3, :3])
        dist = np.linalg.norm(delta, axis=1)
        angle = np.degrees(np.arctan2(delta[:, 0], delta[:, 1])) % 360
        for c in CAMS:
            ids = np.flatnonzero((self.cam == c) & (dist < reach) & (local[:, 2] > 1)
                                 & (np.abs(local[:, 0]) < 1.3*local[:, 2])
                                 & (np.abs(local[:, 1]) < .85*local[:, 2]))
            if not len(ids):
                continue
            k, d = self.intrinsics[c]
            uv = cv2.projectPoints(local[ids], np.zeros(3), np.zeros(3), k, d)[0][:, 0]
            for i, (u, v) in zip(ids, uv):
                if not (0 <= u < 1920 and 0 <= v < 1200):
                    continue
                # Prefer high sampling density, penalize truncation and severe barrel distortion.
                px = k[0, 0]/dist[i]
                margin = min(u, 1920-u, v, 1200-v)
                score = min(px, (2*margin+40)/size) * (local[i, 2]/dist[i])**.5
                g, cam = self.keys[i]
                yield dict(g=g, cam=cam, az=round(float(angle[i]), 2),
                           ppm=round(float(px), 1), score=round(float(score), 2))


def diverse(candidates, limit):
    result = []
    for item in sorted(candidates, key=lambda v: -v['score']):
        if any(abs((v['az']-item['az']+180) % 360-180) < 14 and
               .6 < item['ppm']/v['ppm'] < 1.67 for v in result):
            continue
        result.append(item)
        if len(result) == limit:
            break
    return result


def photo(v):
    base = DRIVE/v['base']
    im = cv2.imread(str(base/'images'/v['file']))
    if im is None:
        raise FileNotFoundError(base/'images'/v['file'])
    if v['cam'] in (0, 5):
        mask = cv2.imread(str(base/f"ego_masks/{v['cam']}.png"), 0)
        if mask is None:
            raise FileNotFoundError(base/'ego_masks')
        im[mask != 0] = 0
    return im


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inventory', type=Path, default=ROOT/'eval/stage1/library06/instances.csv')
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--objects', nargs='+', help='Exact assembly names, otherwise all')
    p.add_argument('--limit', type=int, default=12)
    p.add_argument('--include', nargs='*', default=[], help='Extra g/cam pairs such as 3936/2')
    args = p.parse_args()
    drive = Drive()
    keys = dict.fromkeys(tuple(map(int, x.split('/'))) for x in args.include)
    results = {}
    args.out.mkdir(exist_ok=True, parents=True)
    with args.inventory.open() as f:
        for r in csv.DictReader(f):
            name = r['object']
            if r['type'] != 'EMPTY' or (args.objects and name not in args.objects):
                continue
            bounds = np.array([[float(r[edge+'_'+a]) for a in 'xyz'] for edge in ('min', 'max')])
            size = float(np.ptp(bounds, axis=0).max())
            center = bounds.mean(axis=0)
            candidates = list(drive.candidates(center, max(.25, size), max(65, size*3)))
            selected = diverse(candidates, args.limit)
            results[name] = dict(center=center.tolist(), size=size, candidates=len(candidates),
                                 selected=selected)
            if args.objects:
                (args.out/(name+'.json')).write_text(json.dumps(candidates, indent=1))
            keys.update({(v['g'], v['cam']): None for v in selected})
    if args.objects and set(args.objects)-results.keys():
        p.error(f"Missing assemblies {set(args.objects)-results.keys()}")
    (args.out/'index.json').write_text(json.dumps(results, indent=1))
    (args.out/'views.json').write_text(json.dumps([drive.view(k) for k in keys], indent=1))
    print(len(results), 'assemblies,', len(drive.keys), 'training cameras,', len(keys), 'selected views')


if __name__ == '__main__':
    main()
