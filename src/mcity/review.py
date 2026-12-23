"""Stable photo and sheet names shared by Blender and the evaluation tools."""
from itertools import groupby

# Frame numbers are local. Both rigs observed a different place at g05951.
RIGS = {'fns': (0, 1, 2, 3, 5), 'n24': (0, 1, 2, 3, 4, 5)}


def instant(view):
    drive = view.get('drive', 'fns')
    prefix = '' if drive == 'fns' else drive + '_'
    return f"{prefix}g{view['g']:05}"


def stem(view):
    return f"{instant(view)}_cam{view['cam']}"


def instants(sample):
    """Validate the ordered manifest and return one camera group per instant."""
    groups = {}
    for key, views in groupby(sample, instant):
        group = list(views)
        first = group[0]
        drive = first.get('drive', 'fns')
        if drive not in RIGS or key in groups or tuple(v['cam'] for v in group) != RIGS[drive]:
            raise ValueError(f'Duplicate or invalid camera group {key}')
        if (first['g'] + (2 if drive == 'fns' else 0)) % 10 == 0:
            raise ValueError(f'Held-out instant {key}')
        groups[key] = group
    if not groups:
        raise ValueError('Empty camera sample')
    return groups
