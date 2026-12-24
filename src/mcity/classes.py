"""The one list of object types, layout/classes.json: group, scoring row and properties of every type."""
import json

from mcity import ROOT

DATA = json.loads((ROOT/'layout/classes.json').read_text())
CLASSES, DEVICES = DATA['classes'], DATA['roadside_unit']
GROUPS = list(dict.fromkeys([*(c['group'] for c in CLASSES.values()), *DATA['part_groups'],
                             *(f'roadside_unit/{k}' for k, d in DEVICES.items() if d['devices'])]))
UNCONFIRMED = {f'roadside_unit/{k}' for k, d in DEVICES.items() if d.get('confirmed') is False}
_device = {name: f'roadside_unit/{k}' for k, d in DEVICES.items() for name in d['devices']}


def family(name):
    """Type of an object: cone_012 is a cone."""
    return str(name).rsplit('_', 1)[0]


def group(kind, name=None):
    """Collection of an object. A few objects belong elsewhere than their type (list `objects`)."""
    if name in DATA['objects']:
        return DATA['objects'][name]['group']
    if kind not in CLASSES:
        raise ValueError(f'{kind} is no known object type: add it to layout/classes.json')
    return CLASSES[kind]['group']


def device_group(kind, own=None):
    """Collection of a device on a pole. own: its type where that differs from its shape."""
    if own:
        assert own in DEVICES, own
        return f'roadside_unit/{own}'
    if kind in DATA['pole_fittings']:
        return DATA['pole_fittings'][kind]
    if kind not in _device:
        raise ValueError(f'{kind} is no known device: add it to layout/classes.json')
    return _device[kind]


def having(key, value=True):
    """Types with this property."""
    return {k for k, c in CLASSES.items() if c.get(key) == value}
