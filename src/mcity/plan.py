"""Reads the layout files that have two sources.

layout/placements/ holds what was measured and decided by hand, layout/fitted/ what scripts wrote. A script never writes
into a file with hand-measured values: it writes its own file, and both come together here.
"""
import json

from . import ROOT

PLACED, FITTED = ROOT/'layout/placements', ROOT/'layout/fitted'
WOODLAND, CLUMPS, LAWN_AVERAGE, TINT, PATHS = (FITTED/f'{n}.json' for n in ('woodland', 'grass_clumps', 'lawn_average', 'plant_tint', 'camera_paths'))


def read(path):
    return json.loads(path.read_text())


def lines(rows, indent='  '):
    """One row per line, so that a changed row is one changed line."""
    return '[\n'+indent+(',\n'+indent).join(json.dumps(r) for r in rows)+'\n ]'


def vegetation(woodland=WOODLAND, trees=PLACED/'vegetation.json'):
    """Trees and shrubs of vegetation.json, and as 'outside' the woodland written by the scripts, with the corrections made by hand."""
    plan, outside = read(trees), read(woodland)['rows']
    for old, new, why in plan.get('corrections', []):
        if old in outside:                                           # not there: the scripts have written the woodland again since
            i = outside.index(old)
            outside[i:i+1] = [new] if new else []
        elif old is None and new not in outside:
            outside.append(new)
    return {**plan, 'outside': outside}


def write_woodland(rows, path=WOODLAND):
    path.write_text('{"about": "Woodland outside the fence. Written by scripts/measure/vegetation.py and tree_skyline.py, then fitted to the open sky of the July photos by tree_cover.py. Rows as in placements/vegetation.json.",\n'
                    f' "rows": {lines(rows)}}}\n')


def plant_tint(path=TINT):
    """How single trees and shrubs differ in colour from the others of their kind."""
    return read(path)


def write_tint(spread, rows, path=TINT):
    path.write_text('{"about": "Colour of single plants against their kind. Written by scripts/measure/plant_tint.py. Rows: leaf material, x, y, brightness, hue. spread: largest shift of a plant that was not measured.",\n'
                    f' "spread": {json.dumps(spread)},\n "plants": {lines(rows)}}}\n')


def grass_stands(plan=PLACED/'tall_grass.json', clumps=CLUMPS):
    """The stands of tall_grass.json, each with the clumps that scripts/build/tall_grass.py placed in it."""
    stands, placed = read(plan)['stands'], read(clumps)['stands']
    names = [s['name'] for s in stands]
    if names != list(placed):
        raise ValueError(f'{clumps.name} belongs to other stands. Run scripts/build/tall_grass.py')
    return [{**s, 'clumps': placed[s['name']]} for s in stands]


def write_clumps(stands, path=CLUMPS):
    body = ',\n  '.join(f'{json.dumps(name)}: {lines(rows, "   ")}' for name, rows in stands.items())
    path.write_text('{"about": "Clumps of the tall stands. Written by scripts/build/tall_grass.py. Rows: kind, model, x, y, height, width, yaw in degrees.",\n'
                    f' "stands": {{\n  {body}}}}}\n')


def lawn(plan=PLACED/'lawn.json', average=LAWN_AVERAGE):
    """Settings of the mown lawns, with the measured average colour of their texture."""
    return {**read(plan), 'average': read(average) if average.exists() else None}
