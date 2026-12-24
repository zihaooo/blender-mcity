"""Compare the objects of a scene with layout/objects.csv, the list that keeps their numbers fixed.

blender -b SCENE --python scripts/check/register.py [-- --write]

Lists new, missing and moved objects. --write enters them; a missing object keeps its row with today's date in 'removed',
so that its number is never used again. An object that moved by more than half a metre shows up as one missing and one
new: enter its new position under the old name by hand and build again.
"""
import argparse
import csv
from datetime import date
from math import dist
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'src'))
from mcity import ids
from mcity.classes import having


def objects(scene):
    """Name and position of every numbered object. The pieces of the ground and what scripts place in lists are left out."""
    skip = ids.LISTED | having('ground')
    return {o.name: tuple(o.matrix_world.translation) for o in scene.objects if o.type == 'EMPTY' and o.get('class', 'ground') not in skip}


def differences(found, listed):
    here = {n: r for n, r in listed.items() if not r['removed']}
    place = lambda r: tuple(float(r[k]) for k in 'xyz')
    moved = {n: dist(found[n], place(here[n])) for n in found.keys() & here.keys()}
    return sorted(found.keys()-here.keys()), sorted(here.keys()-found.keys()), {n: d for n, d in sorted(moved.items()) if d > .005}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--file', type=Path, default=ids.FILE)
    ap.add_argument('--write', action='store_true')
    opts = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    found, listed = objects(bpy.context.scene), ids.rows(opts.file)
    new, missing, moved = differences(found, listed)
    for title, names in (('NEW', new), ('MISSING', missing), ('MOVED', [f'{n} {d:.3f} m' for n, d in moved.items()])):
        print(title, len(names), ', '.join(names[:200]))
    if opts.write:
        for n, p in found.items():
            if n in new or n in moved:
                listed[n] = dict(name=n, **{k: f'{v:.3f}' for k, v in zip('xyz', p)}, removed='')
        for n in missing:
            listed[n]['removed'] = date.today().isoformat()
        with opts.file.open('w', newline='') as file:
            out = csv.DictWriter(file, ids.FIELDS, lineterminator='\n')
            out.writeheader()
            out.writerows(sorted(listed.values(), key=lambda r: ids.split(r['name'])))
        print(len(listed), 'rows written')
    sys.exit(0 if opts.write or not (new or missing or moved) else 1)


if __name__ == '__main__':
    main()
