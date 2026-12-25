"""Roads / marking. Dimensions in metres."""
import json
import numpy as np
import shapely as sh
import shapely.affinity
from shapely.ops import substring
from components.roads.surface.layout import curve
from components.roads.marking.stencils import place, stencil
from mcity import ROOT

MARKINGS = json.loads((ROOT/'layout/markings.json').read_text())


def bar(line, width):
    return line.buffer(width/2, cap_style='flat')


def strokes():
    """Every painted shape before it is cut at the curbs, as (name, colour, centreline, width, shape). The name says where the shape stands
    in layout/markings.json. Letters and symbols get the middle line of their box, in the direction of travel."""
    def stripe(name, colour, coords, width=.13, dash=None):
        line = curve(coords)
        if not dash:
            yield name, colour, line, width, bar(line, width)
            return
        for n, (start, end) in enumerate(dash):
            part = substring(line, start, min(end, line.length))
            yield f'{name}/{n}', colour, part, width, bar(part, width)

    def symbol(name, colour, kind, x, y, bearing):
        x0, y0, x1, y1 = stencil(kind).bounds
        c, s = np.cos(np.radians(bearing)), np.sin(np.radians(bearing))
        middle = sh.LineString([(c*(x0+x1)/2+s*v+x, -s*(x0+x1)/2+c*v+y) for v in (y0, y1)])
        yield name, colour, middle, x1-x0, place(kind, x, y, bearing)

    # The circles of the north roundabout, each with its own middle. arcs: start and end in degrees from +X; how far a dash lies outside its circle,
    # or that at several places, evenly spread from its start to its end.
    for name, (colour, width, centre, radius, arcs) in MARKINGS['rings'].items():
        for n, (start, end, *out) in enumerate(arcs):
            t = np.radians(np.linspace(start, end, max(5, 1+int((end-start)/.64))))
            line = sh.LineString(centre + (radius+np.interp(t, np.linspace(t[0], t[-1], max(1, len(out))), out or [0.]))[:, None]*np.c_[np.cos(t), np.sin(t)])
            yield f'ring/{name}/{n}' if len(arcs) > 1 else f'ring/{name}', colour, line, width, bar(line, width)
    for n, row in enumerate(MARKINGS['stencils']):
        yield from symbol(f'stencils/{n}', 'white', *row)

    # Bars are square to the row unless their own direction is given,
    # in degrees from +X. Some rows cross the road at a slant. moved: bars out of step, metres along the row, or that and metres along the bar.
    for n, (a, b, count, length, width, *turn) in enumerate(MARKINGS['crosswalks']):
        moved = turn.pop() if turn and isinstance(turn[-1], dict) else {}
        step = np.subtract(b, a)
        angle = np.radians(turn[0]) if turn else np.arctan2(step[0], -step[1])
        axis = .5*length*np.array([np.cos(angle), np.sin(angle)])
        for i, p in enumerate(np.linspace(a, b, count)):
            out, ahead = np.resize(np.append(moved.get(str(i), 0.), 0.), 2)
            p = p+step/np.linalg.norm(step)*out+axis/(.5*length)*ahead
            yield from stripe(f'crosswalks/{n}/{i}', 'white', [p-axis, p+axis], width)
    # Light blue: the two lines of the accessible stall and its symbol.
    for n, row in enumerate(MARKINGS['blue_stencils']):
        yield from symbol(f'blue_stencils/{n}', 'blue_paint', *row)
    for colour in ('white', 'yellow', 'blue'):
        for n, (width, points, *pattern) in enumerate(MARKINGS[colour]):
            yield from stripe(f'{colour}/{n}', 'blue_paint' if colour == 'blue' else colour, points, width, *pattern)
    # Dark borders beside white paint.
    for n, (width, points, *aside) in enumerate(MARKINGS['black']):
        line = curve(points).offset_curve(sum(aside))
        yield f'black/{n}', 'black_paint', line, width, bar(line, width)
    # Hatched bays: parallel bars clipped at the outline of the bay.
    for n, (corners, start, pitch, slope, width, count, *colour) in enumerate(MARKINGS['hatches']):
        bay = sh.Polygon(corners)
        for i in range(count):
            x, y = start[0] + i*pitch, start[1]
            axis = sh.LineString([(x-4,y-4*slope),(x+4,y+4*slope)])
            yield f'hatches/{n}/{i}', *(colour or ['white']), axis, width, bar(axis, width).intersection(bay)

    # The symmetrical block M on the blue disk.
    plan = MARKINGS['logo']
    half = sh.Polygon(plan['half'])
    logo = sh.affinity.rotate(half.union(sh.affinity.scale(half, -1, 1, origin=(0, 0))), plan['turn_deg'], origin=(0, 0))
    logo = sh.affinity.translate(logo, *plan['centre'])
    x0, y0, x1, y1 = logo.bounds
    yield 'logo', 'logo', sh.LineString([((x0+x1)/2, y0), ((x0+x1)/2, y1)]), x1-x0, logo


def tones():
    """Tone of each yellow row or circle and the box where it holds, None for the whole row."""
    out = {}
    for tone, rows in MARKINGS['yellow_tones'].items():
        for row in rows if tone != 'note' else ():
            row, box = (row[0], sh.box(*row[1:])) if isinstance(row, list) else (row, None)
            out[row if isinstance(row, str) else f'yellow/{row}'] = tone, box
    return out


def paint(layers):
    """Painted areas by colour. Yellow lines have four tones, listed in layout/markings.json."""
    keep = layers['segment'].difference(sh.union_all([
        v for k,v in layers.items() if k.startswith('sidewalk') or k in ('curb','island')]))
    shapes, toned = {}, tones()
    for name, colour, _, _, shape in strokes():
        tone, box = toned.get('/'.join(name.split('/')[:2]), (colour, None))
        if box is not None:
            shapes.setdefault(colour, []).append(shape.difference(box))
            shape = shape.intersection(box)
        shapes.setdefault(tone, []).append(shape)
    whole = {colour: sh.union_all(shapes[colour])
             for colour in ('white', 'yellow', 'yellow_bright', 'yellow_deep', 'yellow_pale', 'logo', 'blue_paint', 'black_paint')}
    out = {colour: shape if colour == 'logo' else shape.intersection(keep) for colour, shape in whole.items()}
    for colour in ('blue_paint', 'black_paint'):
        out[colour] = out[colour].difference(out['white'])
    return out
