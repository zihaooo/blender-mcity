"""Carries the joints of the curbs along after a change of their widths in layout/road_edges.json. Changes layout/fitted/pavement_joints.json.

.venv/bin/python scripts/measure/curb_joints.py [--dry]

Joints between two castings reach from the road to the rear edge of the curb; they keep their place and direction. Lines between curb and walk lie on the new
border. Which joints there are and how they look comes from scripts/measure/joints.py, whose full run does this too, but needs the maps of both drives."""
import argparse
import json

import numpy as np
import shapely as sh
from shapely.ops import substring

from components.road.surface.edges import DATA, knots, sideways, stations
from components.road.surface.layout import outlines
from joints import border
from mcity import ROOT

TABLE = ROOT/'layout/fitted/pavement_joints.json'
NEAR = .25                                                     # farthest a line may lie from the new border, m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dry', action='store_true', help='show the changes, write nothing')
    opts = ap.parse_args()
    text = TABLE.read_text()
    table = json.loads(text)
    for name, line in outlines().items():
        rows = [r for r in table['joints'] if r['name'] == 'curb_'+name and len(r['line']) == 2]
        if not rows:
            continue
        item = DATA['rings'][name]
        s, xy, n = stations(line)
        joint, n = sideways(item, xy, n, knots(item['edge'], s, line.length))
        n = n/np.linalg.norm(n, axis=1)[:, None]
        change = []
        for row in rows:
            a, b = np.array(row['line'], float)
            i = int(np.argmin(np.hypot(*(joint-a).T)))
            run = next((r for r in item['curb'] if r[0]-.3 <= s[i] <= r[1]+.3), None)
            if run is None:
                continue
            width = knots(run[2], s[i:i+1])[0] if isinstance(run[2], list) else run[2]
            length = np.linalg.norm(b-a)
            way = (b-a)/length
            new = (width-(a-joint[i]) @ n[i])/max(abs(way @ n[i]), .5)
            change.append(new-length)
            row['line'][1] = [round(float(v), 3) for v in a+way*new]
        change = np.array(change)*100
        print(f'{name:12} {len(rows):3} joints, longer by {np.median(change):+.1f} cm ({change.min():+.1f} to {change.max():+.1f})')
    moved, lost = [], 0
    borders = {}
    for row in table['joints']:
        pair = tuple(row.get('between', ()))
        if 'curb' not in pair:
            continue
        lines = borders.setdefault(pair, [part for part in sh.get_parts(border(*pair)) if part.length > .1])
        old = sh.LineString(row['line'])
        middle = old.interpolate(.5, normalized=True)
        line = min(lines, key=middle.distance)
        a, b = (line.project(sh.Point(p)) for p in (row['line'][0], row['line'][-1]))
        if line.is_ring and abs(b-a) > line.length/2 or middle.distance(line) > NEAR or abs(abs(b-a)-old.length) > .1+.05*old.length:
            lost += 1
            continue
        moved.append(middle.distance(line)*100)
        row['line'] = [[round(float(v), 3) for v in p] for p in substring(line, a, b).simplify(.001).coords]
    print(f'{len(moved)} lines beside walks, moved by {np.median(moved):.1f} cm, up to {max(moved):.1f}; {lost} left as they are')
    if not opts.dry:
        TABLE.write_text(text[:text.index('"joints"')]+'"joints": [\n '+',\n '.join(json.dumps(r) for r in table['joints'])+'\n]}\n')


if __name__ == '__main__':
    main()
