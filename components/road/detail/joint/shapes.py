"""Roads / joint. The outlines as triangles on the ground. Dimensions in metres.

Lines: layout/fitted/pavement_joints.json, from scripts/measure/joints.py. Width and material of each look: layout/pavement_joints.json.
Patches with an outline of their own stand in the same file. Seams and borders that are also traced as sealed cracks belong to components/road/detail/crack:
only the rest of each is drawn here. All lines of one material are joined before they are cut into triangles, so nothing lies double where joints cross.
A joint over a curb lies on the sloping triangles of the ground mesh, whatever the cross-section is, and ends at the crest of the back. Covers and inlets stay free."""
from collections import defaultdict
import json

import numpy as np
import shapely as sh
from shapely.ops import substring

from mcity import ROOT
from components.road.cover.shapes import outlines
from components.road.detail.crack import shapes as crack
from components.road.drape import PAVED, drape, flat, ground
from components.road.lifts import JOINT, PAINT

TILE, CORNER = 32, (-52, -42)
CURBS = ('curb', 'curb_gutter', 'curb_drop', 'curb_path')
ASPHALT = ('segment', 'highway', 'pad_northeast', 'pad_southeast', 'pad_office', 'pad_west_apron', 'roundabout_north', 'roundabout_south', 'intersection')
TRACED = .20       # a seam or border this close to a sealed crack is the same line
PIECE = 1.         # shorter rests between two traced cracks are left out
REST, BACK = 1., .10       # a joint that ends this close before, or this little behind, the next joint or the edge of its paving ends there
MEET = .10         # two joint ends this close to each other are one place
STEP = .05         # distance of the places at which a long line is looked at
UNDER = PAINT-.002 # lift of joints that were painted over, or lie beside and below a stripe: letters and lines hide them
LOW = .003         # lift of a strip on the border of two surfaces. Higher up it shows, from the side, a line of the paler surface behind it
CLEAR = .003       # distance to covers and inlets
THIN = 2e-4        # triangles lower than this are left out: rounding turns some of them over


def parts(surface):
    """Names of the ground surfaces that a word of the layout file means."""
    if surface == 'curb':
        return CURBS
    if surface == 'apron_and_slope':                               # the apron of the roundabout with the slope up to the disk, which the mesh counts as a gutter
        return 'roundabout_apron', 'curb_gutter'
    if surface == 'asphalt':
        return tuple(n for n in np.unique(ground()[2]) if n in ASPHALT or n.startswith('intersection'))
    return surface,


def areas():
    """Outline of each surface of the ground mesh that can have joints. The outlines of the layout lie over each other, the triangles of the mesh do not."""
    corners, _, names = ground((*PAVED, 'bridge'))
    return {str(name): sh.coverage_union_all(sh.polygons(corners[names == name][:, :, :2])) for name in np.unique(names)}


def border(one, other):
    """Line where two surfaces of the ground mesh meet."""
    corners, _, names = ground()
    edges = defaultdict(list)
    for side, surface in enumerate((one, other)):
        for t in np.round(corners[np.isin(names, parts(surface))][:, :, :2], 4):
            for a, b in ((0, 1), (1, 2), (2, 0)):
                edges[tuple(sorted((tuple(t[a]), tuple(t[b]))))].append(side)
    return sh.line_merge(sh.MultiLineString(sorted(e for e, sides in edges.items() if len(set(sides)) == 2)))


def runs(flags, close, least):
    """Runs (first, end) of True among places STEP apart. Gaps shorter than close are closed, then runs shorter than least are left out, both in metres."""
    out = []
    for a, b in np.flatnonzero(np.diff(np.r_[0, np.asarray(flags, int), 0])).reshape(-1, 2):
        if out and (a-out[-1][1])*STEP < close:
            out[-1][1] = b
        else:
            out.append([a, b])
    return [(a, b) for a, b in out if (b-a)*STEP >= least]


def untraced(lines):
    """The parts of seams and borders that no sealed crack follows. A crack that only crosses a line does not cut it."""
    path = ROOT/'layout/fitted/pavement_cracks.json'
    if not path.exists():
        raise FileNotFoundError(f'{path} is missing: without it seams would be drawn twice, as joints and as sealed cracks')
    traces = sh.STRtree([sh.LineString(points[:, :2]) for kind, points in crack.rows() if kind == 'sealed'])
    for line in lines:
        at = np.linspace(0, line.length, int(line.length/STEP)+2)
        places = sh.line_interpolate_point(line, at)
        near = sh.MultiLineString(list(traces.geometries[np.sort(traces.query(line, predicate='dwithin', distance=TRACED))]))
        free = np.ones(len(at), bool) if near.is_empty else sh.distance(places, near) > TRACED
        yield sh.MultiLineString([substring(line, at[a], at[b-1]) for a, b in runs(free, 3*TRACED, PIECE)])


def whole(lines, areas):
    """Joints without loose ends. Two ends closer than MEET, of a joint in pieces or of the lanes on both sides of a long joint, are one place: their middle.
    The other ends go on to the next joint or to the edge of their paving, if one of them is near."""
    tree = sh.STRtree(lines)
    joints = [np.array(line.coords) for line in lines]
    ends = [(k, end) for k, p in enumerate(joints) for end in (0, -1)]
    places = sh.points([joints[k][end] for k, end in ends])
    met = {ends[a]: ends[b] for a, b in zip(*sh.STRtree(places).query(places, predicate='dwithin', distance=MEET)) if ends[a][0] != ends[b][0]}
    middle = {(k, end): (joints[k][end]+joints[m][other])/2 for (k, end), (m, other) in met.items()}
    for k, end in ends:
        p, inner = joints[k], 1 if end == 0 else -2
        if (k, end) in met:
            p[end] = middle[k, end]
            continue
        if np.linalg.norm(p[0]-p[-1]) < REST:                      # a circle
            continue
        way = (p[end]-p[inner])/np.linalg.norm(p[end]-p[inner])
        start = sh.Point(p[end]-way*BACK)
        ray = sh.LineString([start, p[end]+way*REST])
        inside = [part for part in sh.get_parts(ray.intersection(areas[k])) if part.distance(start) < 1e-6]
        if not inside:
            continue
        stops = [start.distance(tree.geometries[i].intersection(inside[0])) for i in tree.query(inside[0], predicate='intersects') if i != k]
        if inside[0].length < ray.length-1e-6:
            stops.append(inside[0].length)
        if stops:
            p[end] += way*(min(stops)-BACK)
    return [sh.LineString(p) for p in joints]


def changed(row, hand):
    """The parts of a joint between two surfaces with the look they have there: the hand file names boxes with another look or with no joint."""
    line, whole = sh.LineString(row['line']), row
    for border in hand['borders']:
        for place in border.get('other', []) if border['between'] == row['between'] and border.get('look', 'border') == row['look'] else []:
            box = sh.box(*place['box'])
            if 'look' in place:
                yield from ((part, row | {k: place[k] for k in ('look', 'width')}) for part in sh.get_parts(line.intersection(box)) if part.length > 0)
            line = line.difference(box)
    yield from ((part, whole) for part in sh.get_parts(line) if part.length > 0)


def rows(ways, hand):
    """All lines to draw as (line, row of the file). ways: outlines of the surfaces by name."""
    kinds, seams = defaultdict(list), []
    for row in json.loads((ROOT/'layout/fitted/pavement_joints.json').read_text())['joints']:
        kinds['border' if 'between' in row else row['look'] if row['look'] in ('seam', 'curb') else 'slab'].append(row)
    edges = {pair: border(*pair) for pair in sorted({tuple(row['between']) for row in kinds['border']})}
    for row in kinds['seam']:
        seams.append((sh.LineString(row['line']), row))
    for line, row in (part for row in kinds['border'] for part in changed(row, hand)):     # the file says where a joint shows, the mesh where the two surfaces meet now
        shown = edges[tuple(row['between'])].intersection(line.buffer(.10, cap_style='flat'))
        seams += [(part, row) for part in sh.get_parts(sh.line_merge(shown) if shown.geom_type == 'MultiLineString' else shown) if part.length > 0]
    yield from zip(untraced([line for line, _ in seams]), (row for _, row in seams))
    paved = {name: sh.union_all([ways[n] for n in parts(name)]) for name in sorted({row['surface'] for row in kinds['slab']})}
    yield from zip(whole([sh.LineString(row['line']) for row in kinds['slab']], [paved[row['surface']] for row in kinds['slab']]), kinds['slab'])
    for row in kinds['curb']:
        yield sh.LineString(row['line']), row


def sheets():
    """Yields (number, material, points (n, 3, 3), uv (n, 3, 2)) for scripts/build/road_details.py. The number belongs to a tile of 32 m."""
    hand = json.loads((ROOT/'layout/pavement_joints.json').read_text())
    looks = hand['looks']
    covers = outlines(CLEAR)
    ways = {name: way.difference(covers) for name, way in areas().items()}
    strips, points = defaultdict(list), defaultdict(list)
    under = {group['name'] for group in hand['joints'] if group.get('along_under_paint')}
    through = {group['name']: group['through_paint'] for group in hand['joints'] if 'through_paint' in group}
    for line, row in rows(ways, hand):
        look = looks[row['look']]
        width = row['width'] if 'width' in row else look['width']
        painted = look.get('painted') or row['name'] in under and len(row['line']) > 2        # a long line, not a joint across
        lift = UNDER if painted else LOW if 'between' in row else JOINT
        for name in [n for surface in row.get('between', [row['surface']]) for n in parts(surface)]:
            strips[look['material'], name, lift].append(line.buffer(width/2, cap_style='flat', join_style='mitre'))
            if row['name'] in through:                             # paint has filled a part of the joint: a finer line on top of it
                strips[look['material'], name, JOINT].append(line.buffer(through[row['name']]/2, cap_style='flat', join_style='mitre'))
    for row in hand['patches']:
        shape, mat = sh.Polygon(row['outline']).difference(covers), looks[row['look']]['material']
        for name in ways:
            strips[mat, name, JOINT].append(shape)
    order = list(dict.fromkeys(look['material'] for look in looks.values() if 'material' in look))
    free = dict(ways)                                              # where strips of two materials cross, the one that comes first in the file is on top
    for (mat, name, lift), shapes in sorted(strips.items(), key=lambda strip: order.index(strip[0][0])):
        strip = sh.union_all(shapes)
        p, _, _ = drape(flat(strip.intersection(free[name])), lift, kinds=(name,))
        if lift != UNDER:                                          # a strip below paint and the finer one above it lie over each other
            free[name] = free[name].difference(strip)
        points[mat] += list(p)
    for order, mat in enumerate(sorted(points)):
        p = np.round(points[mat], 5)
        area = np.linalg.norm(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]), axis=1)/2
        longest = np.linalg.norm(p-np.roll(p, 1, axis=1), axis=2).max(1)
        p = p[2*area > THIN*longest]
        cell = np.floor((p[:, :, :2].mean(1)-CORNER)/TILE).astype(int)
        tile = cell[:, 1]*8+cell[:, 0]+1
        for k in np.unique(tile):
            yield order*500+int(k), mat, p[tile == k], p[tile == k][:, :, :2]
