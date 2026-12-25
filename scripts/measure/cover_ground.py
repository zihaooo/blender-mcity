"""Lets the ground meet the covers that lie in grass, soil or gravel. Lawn heights come from photos of the blades and are
some centimetres too high for a casting that lies on the soil.

.venv/bin/python scripts/measure/cover_ground.py        writes layout/fitted/cover_ground.json

Each cover in layout/placements/covers.json with a measured height z gives the height of the ground at its edge, z minus rise, and its slope
if that was measured, else the slope of the ground around it. Where the ground leaves this plane by more than WRONG at the middle or at the
rim of the iron, it is drawn to it. The change is blended out in every direction before the next pavement, curb or walk, which keep their
height. The lift of lawns beside curbs fades out there too (scripts/build/mesh.py), so the height holds as it is."""
import json

import numpy as np
import shapely as sh

from mcity import ROOT
from mcity.ground import surface
from mcity.layout import surfaces

WRONG, EDGE, WIDTH, STEEP = .025, .08, .8, .12     # least error, level rim round the iron, least width and mean slope of the blend
SOFT = 'gravel', 'bare_earth', 'mulch'          # these follow the ground, all other surfaces keep their height
LEAST = .15                                      # least room between the middle and paving
BESIDE = 1.                                      # closer to a curb the lawn is lifted: always use the measured height


DIP = .08                                        # largest slope taken from the ground around
WAYS = np.arange(16)*np.pi/8


def ring(radius, angle=WAYS):
    return np.c_[np.cos(angle), np.sin(angle)]*radius


def rooms(at, hard, most):
    """How far it is to the next paving in 16 directions, at most `most`. Each looks as wide as its two neighbours."""
    fine = np.arange(128)*np.pi/64
    way = [sh.LineString([at, at+r]).intersection(hard) for r in ring(most, fine)]
    free = np.array([most if w.is_empty else sh.Point(at).distance(w) for w in way])
    return np.array([free[np.arange(8*k-8, 8*k+9) % 128].min() for k in range(16)])


def slope_around(at, radius, base, hard):
    """Slope of the ground in a ring around the cover, without the paving."""
    q = np.concatenate([ring(r) for r in (radius, radius+.3)])
    q = q[~sh.contains_xy(hard, at+q)]
    if len(q) < 20:
        return np.zeros(2)
    tilt = np.linalg.lstsq(np.c_[q, np.ones(len(q))], base(at+q), rcond=None)[0][:2]
    return tilt*min(1, DIP/max(np.hypot(*tilt), 1e-9))


def main():
    layers = surfaces()
    hard = sh.union_all([s for k, s in layers.items() if k not in SOFT])
    sh.prepare(hard)
    base, spots, near = surface(covers=False), [], []
    for c in json.loads((ROOT/'layout/placements/covers.json').read_text())['covers']:
        at = np.array(c['at'], float)
        if c.get('z') is None or hard.contains(sh.Point(at)):
            continue
        z = c['z']-c['rise']
        size = np.array(c['size'])+2*(c.get('ring') or 0)
        iron = (np.hypot(*size) if c['shape'] == 'rectangular' else size[0])/2
        slope = np.array(c['slope']) if c.get('slope') else slope_around(at, iron+.4, base, hard)
        rim = np.r_[np.zeros((1, 2)), ring(iron)]
        rim = rim[~sh.contains_xy(hard, at+rim)]
        off = z+rim@slope-base(at+rim)
        off = off[abs(off).argmax()]
        room = hard.distance(sh.Point(at))
        if abs(off) < WRONG and room > BESIDE:
            continue
        outer = rooms(at, hard, iron+EDGE+max(WIDTH, abs(off)/STEEP))
        if outer.min() < LEAST:                  # paving below the iron
            near.append((c['number'], round(float(off)*100, 1)))
            continue
        spots.append([c['number'], *at.round(3), round(iron, 2), round(z, 3), *slope.round(3), *np.floor(outer*100)/100])
    note = ('Ground around covers in grass, soil or gravel, MAP metres: number of the cover, x, y, radius of the iron, height of '
            'the ground at the cover, its slope to the east and north, then the radius where the blend ends in 16 directions, from east over north. '
            'Written by scripts/measure/cover_ground.py.')
    rows = ',\n'.join('  '+json.dumps([float(v) if i else v for i, v in enumerate(s)]) for s in spots)
    (ROOT/'layout/fitted/cover_ground.json').write_text(f'{{\n "note": {json.dumps(note)},\n "spots": [\n{rows}\n ]\n}}\n')
    print(len(spots), 'spots; too close to paving, unchanged (number, cm):', near)


if __name__ == '__main__':
    main()
