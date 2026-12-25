"""Backgrounds / water tower: a painted spheroid tank. Dimensions in metres.

Shape, paint and antennas are in layout/placements/water_tower.json. The shell is one surface of revolution. It is cut along
the outlines of the paint, so every colour is part of the shell and nothing lies on top of it.
"""
import json
from math import cos, pi, radians, sin

import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt
from components.traffic_control.signal.wire.model import tube
from mcity.blender.parts import Instance, base, placements, site

WIDE = 8.4*pi/180     # metres per degree at the widest place


def shell(profile):
    """Rows (radius, height, length along the outline) from the foot to the crown, at most .38 m apart."""
    p = np.array(profile, float)
    steps = np.maximum(1, np.ceil(np.hypot(*np.diff(p, axis=0).T)/.38)).astype(int)
    rows = [a+(b-a)*k/n for a, b, n in zip(p, p[1:], steps) for k in range(n)]+[p[-1]]
    r, z = np.array(rows).T
    return r, z, np.r_[0, np.cumsum(np.hypot(np.diff(r), np.diff(z)))]


def band(line, pen, thin):
    """Outline of a pen stroke along a line: full width on upright parts, thinner on level ones."""
    p = np.array(line, float)
    way = np.gradient(p, axis=0)
    way /= np.hypot(*way.T)[:, None]
    half = (thin+(pen-thin)*np.abs(way[:, 1:]))/2
    side = np.c_[-way[:, 1], way[:, 0]]*half
    return np.r_[p+side, (p-side)[::-1]]


def bow(centre, wide, high, first, last, n=12):
    """Part of an ellipse; angles in degrees, 0 to the right and 90 up."""
    t = np.radians(np.linspace(first, last, n))
    return np.c_[centre[0]+wide*np.cos(t), centre[1]+high*np.sin(t)]


def strokes(letter, w, h, x, pen, thin):
    """The pen strokes of a letter as closed outlines, in metres from its lower left corner. w is its width, h its height and x
    the height of the small letters."""
    e = pen/2
    if letter == 'A':
        foot, top, y = pen*1.1, pen*.72, h*.345
        inner = lambda at: w/2-(w/2-foot*.7)*(1-at/h)
        return [np.array([(0, 0), (foot, 0), (w/2+top*.45, h), (w/2-top, h)]), np.array([(w-foot, 0), (w, 0), (w/2+top, h), (w/2-top*.45, h)]),
                np.array([(inner(y), y-thin/2), (w-inner(y), y-thin/2), (w-inner(y), y+thin/2), (inner(y), y+thin/2)])]
    stem = lambda top: np.array([(0, 0), (pen, 0), (pen, top), (0, top)])
    if letter == 'n':
        top, knee = h-thin/2, h*.66
        crest = e+(w-pen)*.58
        return [stem(h), band([*bow((crest, h*.7), crest-e, top-h*.7, 180, 90), *bow((crest, knee), w-e-crest, top-knee, 90, 0)[1:], (w-e, knee*.5), (w-e, 0)], pen, thin)]
    if letter == 'r':
        return [stem(h), band(bow((w*1.08, h*.6), w*1.08-e, h-thin/2-h*.6, 180, 96), pen, thin)]
    ring = lambda left, high: [band(bow(((left+w)/2, high/2), (w-left)/2-e, high/2-thin/2, a-4, a+184, 26), pen, thin) for a in (90, -90)]
    if letter == 'b':
        return [stem(h), *ring(0, x)]
    if letter == 'o':
        return ring(0, h)
    raise ValueError(letter)


def letters(words, along):
    """Closed outlines (bearing, length along the shell) of all pen strokes. A stroke may cross others: the paint is their union."""
    pen, thin = words['pen']
    out = []
    for again, (common, lift) in enumerate(words['turns']):
        for g in words['letters']:
            # A letter of the second word that stands apart from the common angle has its own.
            turn = g.get('second', common) if again else common
            low, high = along(g['bottom']+lift), along(g['top']+lift)
            x = along(g['bowl']+lift)-low if 'bowl' in g else 0
            for loop in strokes(g['letter'], (g['left']-g['right'])*WIDE, high-low, x, pen, thin):
                # Bearings fall towards the right of the reader.
                out.append(np.c_[g['left']+turn-loop[:, 0]/WIDE, low+loop[:, 1]])
    return out


def inside(points, loops):
    """Even-odd test, so a hollow outline stays open."""
    x, y = points.T
    odd = np.zeros(len(points), bool)
    for loop in loops:
        for (a, b), (c, d) in zip(loop, np.roll(loop, -1, axis=0)):
            if b != d:
                odd ^= ((b > y) != (d > y)) & (x < a+(y-b)*(c-a)/(d-b))
    return odd


def cut(profile, plan):
    """The shell as triangles, and the paint of each triangle."""
    r, z, s = shell(profile)
    along = lambda h: np.interp(h, z, s)
    flat = lambda loop: np.c_[np.asarray(loop, float)[:, 0], along(np.asarray(loop, float)[:, 1])]
    paint = {'tower_cloud': [flat(c) for c in plan['clouds']], 'tower_shade': [flat(c) for c in plan['strokes']],
             'sign_ink': letters(plan['words'], along)}
    # The same outline once more on both sides, so that one crossing north is whole.
    paint = {k: [loop+[turn, 0] for loop in v for turn in (-360, 0, 360)] for k, v in paint.items()}
    paint = {k: [p for p in v if p[:, 0].max() > 0 and p[:, 0].min() < 360] for k, v in paint.items()}
    bands = {k: np.array([[b+turn, h] for turn in (-360, 0, 360) for b, h in sorted(v)]) for k, v in
             dict(top=plan['collar']['top'], bottom=plan['collar']['bottom'], **plan['hills']).items()}

    points, edges = [], []

    def line(pts, closed):
        n = len(points)
        points.extend((b*WIDE, h) for b, h in pts)
        edges.extend((n+i, n+(i+1) % len(pts)) for i in range(len(pts)-(not closed)))
    for loop in sum(paint.values(), []):
        line(loop, True)
    for band in bands.values():
        line(flat(band[(band[:, 0] > -40) & (band[:, 0] < 400)]), False)
    fixed = np.array(points)
    ends = np.array(edges)
    a, b = fixed[ends[:, 0]], fixed[ends[:, 1]]
    walls = np.concatenate([a+(b-a)*t for t in np.linspace(0, 1, 6)])
    for i, (radius, at) in enumerate(zip(r, s)):
        step = 3 if radius > 3 else 6
        for bearing in range(0, 360, step):
            p = np.array([bearing*WIDE, at])
            if 0 < i < len(r)-1 and bearing and np.hypot(*(walls-p).T).min() < .07:
                continue
            points.append(tuple(p))
            if bearing == 0:
                points.append((360*WIDE, at))
    n = len(points)
    points += [(0, s[0]), (360*WIDE, s[0]), (360*WIDE, s[-1]), (0, s[-1])]
    edges += [(n, n+1), (n+1, n+2), (n+2, n+3), (n+3, n)]
    verts, _, faces, *_ = delaunay_2d_cdt([Vector(p) for p in points], edges, [], 0, 1e-5)
    verts = np.array(verts)
    faces = np.array([f for f in faces if len(f) == 3])
    x, y = verts[faces].mean(axis=1).T
    keep = (x > 0) & (x < 360*WIDE) & (y > s[0]) & (y < s[-1])
    faces, mid = faces[keep], np.c_[x[keep]/WIDE, y[keep]]

    colour = np.full(len(faces), 'tower_blue', dtype=object)
    level = {k: np.interp(mid[:, 0], v[:, 0], along(v[:, 1])) for k, v in bands.items()}
    colour[mid[:, 1] < level['dark']] = 'tower_hill'
    colour[mid[:, 1] < level['light']] = 'tower_field'
    colour[(mid[:, 1] < level['top']) & (mid[:, 1] > level['bottom'])] = 'tower_cloud'
    for loop in paint['tower_cloud']:
        colour[inside(mid, [loop])] = 'tower_cloud'
    for loop in paint['tower_shade']:
        colour[inside(mid, [loop]) & (colour == 'tower_cloud')] = 'tower_shade'
    for loop in paint['sign_ink']:
        colour[inside(mid, [loop])] = 'sign_ink'

    turn = np.radians(np.where(verts[:, 0] > 360*WIDE-1e-4, 0, verts[:, 0]/WIDE))
    radius = np.interp(verts[:, 1], s, r)
    solid = np.c_[radius*np.sin(turn), radius*np.cos(turn), np.interp(verts[:, 1], s, z)]
    p, q, t = (solid[faces[:, k]] for k in range(3))
    out = (np.cross(q-p, t-p)*np.c_[p[:, :2], np.zeros(len(p))]).sum(axis=1)
    if (out > 0).mean() < .5:
        faces = faces[:, ::-1]
    return solid, faces, colour


def around(bearing, radius, z=0.):
    a = radians(bearing)
    return Vector((radius*sin(a), radius*cos(a), z))


def water_tower():
    plan = json.loads((placements/'water_tower.json').read_text())
    o = Instance('water_tower', base(site['water_tower']))
    down = -o.start.z
    names = {'tower_blue': 'shell', 'tower_cloud': 'cloud', 'tower_shade': 'cloud_shade', 'sign_ink': 'lettering',
             'tower_hill': 'hill', 'tower_field': 'field'}
    solid, faces, colour = cut(plan['profile'], plan)
    # The two edges of the unrolled shell meet in the north: one vertex for each place.
    _, first, same = np.unique(np.round(solid, 5), axis=0, return_index=True, return_inverse=True)
    faces = same.reshape(-1)[faces]
    good = (faces != np.roll(faces, 1, axis=1)).all(axis=1)
    faces, colour, solid = faces[good], colour[good], solid[first]+[0, 0, down]
    for mat, label in names.items():
        part = faces[colour == mat]
        used, new = np.unique(part, return_inverse=True)
        o.add(label, mat, [Vector(v) for v in solid[used]], [tuple(int(i) for i in f) for f in new.reshape(-1, 3)])
        o.smooth.add(label)

    # Crown: hatch, ring rail with cables and radio units, white antennas on their masts.
    roof = plan['roof']
    crown_r, crown_z = plan['profile'][-1]
    o.post('hatch', 'tower_blue', 0, 0, crown_z-.05+down, crown_z+.22+down, crown_r+.03, crown_r+.03, 24)
    skin = lambda radius: float(np.interp(-radius, [-p[0] for p in plan['profile'][-22:]], [p[1] for p in plan['profile'][-22:]]))
    ring = roof['ring']
    circle = lambda radius, z: [around(b, radius, z+down) for b in range(0, 360, 6)]
    for z in ring['rails']:
        tube(o, 'roof_rail', 'tower_blue', circle(ring['radius'], z), .032, 8, closed=True)
    for b in ring['posts']:
        o.rod('roof_rail', 'tower_blue', around(b, ring['radius'], skin(ring['radius'])-.03+down), around(b, ring['radius'], ring['rails'][0]+down), .03, n=8)
    tray = roof['cables']
    tube(o, 'cables', 'slate', circle(tray['radius'], tray['z']), tray['thick'], 8, closed=True)
    for p in roof['panels']:
        (b, radius), (z0, z1), (wide, deep) = p['at'], p['z'], p['size']
        face = around(p['faces'], 1)
        middle = around(b, radius, down)
        o.box('antenna', 'box_white', middle+Vector((0, 0, (z0+z1)/2)), (wide, deep, z1-z0), Matrix.Rotation(-radians(p['faces']), 3, 'Z'))
        # Mast behind the antenna, and two arms from it to the ring.
        back = middle-face*(deep/2+.07)
        o.rod('antenna_mast', 'zinc', back+Vector((0, 0, skin(min(radius, 3.4))-.05)), back+Vector((0, 0, z0+(z1-z0)*.72)), .045, n=12)
        for z in (z0+.18, z0+(z1-z0)*.62):
            o.rod('antenna_mount', 'slate', back+Vector((0, 0, z)), middle-face*(deep/2-.01)+Vector((0, 0, z)), .035, n=8)
        for z in ring['rails']:
            o.rod('antenna_mount', 'slate', back+Vector((0, 0, z)), around(b, ring['radius'], z+down), .03, n=8)
    for p in roof['rods']:
        (b, radius), (z0, z1) = p['at'], p['z']
        o.rod('rod_antenna', 'box_white', around(b, radius, z0+.35+down), around(b, radius, z1+down), p['radius'], n=12)
        o.rod('antenna_mast', 'zinc', around(b, radius, skin(radius)-.05+down), around(b, radius, z0+.6+down), .03, n=10)
        o.rod('antenna_mount', 'slate', around(b, ring['radius'], ring['rails'][0]+down), around(b, radius, ring['rails'][0]+down), .025, n=8)
    for p in roof['units']:
        (b, radius), (z0, z1), (wide, deep) = p['at'], p['z'], p['size']
        turn = Matrix.Rotation(-radians(b), 3, 'Z')
        o.box('radio_unit', p['paint'], around(b, radius, (z0+z1)/2+down), (wide, deep, z1-z0), turn)
        for k in (-.3, 0, .3):
            o.box('radio_unit', p['paint'], around(b, radius+deep/2+.02, (z0+z1)/2+down)+turn@Vector((k*wide, 0, 0)), (.02, .045, (z1-z0)*.86), turn)

    # Antenna frames on the stem: straight rails, held off the stem by two arms each.
    stem = 1.5
    for f in plan['frames']:
        face, side = around(f['bearing'], 1), around(f['bearing']+90, 1)
        for h in f['rails']:
            up = Vector((0, 0, h+down))
            a, b = (face*f['out']+side*k+up for k in f['ends'])
            o.rod('antenna_frame', 'tower_blue', a, b, .05, n=8)
            for k in (-.7, .7):
                o.rod('antenna_frame', 'tower_blue', face*(stem**2-k*k)**.5+side*k+up, face*f['out']+side*k*1.4+up, .045, n=8)
    for p in plan['panels']:
        (b, radius), (z0, z1) = p['at'], p['z']
        turn = Matrix.Rotation(-radians(b), 3, 'Z')
        o.box('antenna', p['paint'], around(b, radius+.12, (z0+z1)/2+down), (.3, .14, z1-z0), turn)
        o.rod('antenna_frame', 'tower_blue', around(b, radius, min(z0, z1-2)+down), around(b, radius, z1+down), .035, n=8)
        o.box('radio_unit', 'metal', around(b, radius-.2, z0+.5+down), (.32, .2, .55), turn)
        o.rod('antenna_frame', 'tower_blue', around(b, stem, z0+.15+down), around(b, radius, z0+.15+down), .03, n=8)
    o.finish()
