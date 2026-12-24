"""Fixed numbers of the objects, from layout/objects.csv: name, position, and when it was removed.

An object keeps its number as long as it stands within SAME metres of its row, whatever the order of the layout rows.
A new object gets the next number that was never used. After objects were added, moved or removed, run
scripts/check/register.py on the new scene: it lists the changes and, with --write, enters them.
"""
import csv
from collections import defaultdict
from math import dist

from . import ROOT
from .classes import having

FILE = ROOT/'layout/objects.csv'
FIELDS = 'name', 'x', 'y', 'z', 'removed'
SAME = .5
# Scripts place these by the thousand. Their number is the place in the list, and other scripts count on that.
LISTED = having('numbered_by_order')


def rows(path=FILE):
    if not path.exists():
        return {}
    with path.open() as file:
        return {r['name']: r for r in csv.DictReader(file)}


def split(name):
    kind, number = name.rsplit('_', 1)
    return kind, int(number)


class Numbers:
    def __init__(self, registry):
        self.free, self.highest, self.new = defaultdict(dict), defaultdict(int), []
        for name, r in registry.items():
            kind, n = split(name)
            self.highest[kind] = max(self.highest[kind], n)
            if not r['removed']:
                self.free[kind][n] = tuple(float(r[k]) for k in 'xyz')

    def take(self, kind, xyz, fixed=None):
        """The number of the object of this type at this place. fixed: the layout itself carries the number."""
        free = self.free[kind]
        if fixed is None and kind not in LISTED:
            # Rounded, so that objects with a common origin take their numbers in order.
            near = min(((round(dist(p, xyz), 2), n) for n, p in free.items()), default=(SAME, 0))
            fixed = near[1] if near[0] < SAME else None
        if fixed is None or fixed not in free:
            fixed = self.highest[kind]+1 if fixed is None else fixed
            self.new.append(f'{kind}_{fixed:03}')
        free.pop(fixed, None)
        self.highest[kind] = max(self.highest[kind], fixed)
        return fixed

    def missing(self):
        return [f'{kind}_{n:03}' for kind, free in self.free.items() for n in sorted(free)]
