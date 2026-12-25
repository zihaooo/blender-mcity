"""Backgrounds / water tower: a painted spheroid tank. Dimensions in metres.

Shape, paint and antennas are in layout/placements/water_tower.json. The shell is one surface of revolution. It is cut along
the outlines of the paint, so every colour is part of the shell and nothing lies on top of it.
"""
import json
from math import cos, pi, radians, sin

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt
from mcity.blender.parts import Instance, base, placements, site

FONT_CAP = .7273      # height of a capital in Blender's own font, for size 1
WIDE = 8.4*pi/180     # metres per degree at the widest place


def shell(profile):
    """Rows (radius, height, length along the outline) from the foot to the crown, at most .38 m apart."""
    p = np.array(profile, float)
    steps = np.maximum(1, np.ceil(np.hypot(*np.diff(p, axis=0).T)/.38)).astype(int)
    rows = [a+(b-a)*k/n for a, b, n in zip(p, p[1:], steps) for k in range(n)]+[p[-1]]
    r, z = np.array(rows).T
    return r, z, np.r_[0, np.cumsum(np.hypot(np.diff(r), np.diff(z)))]


def letters(words):
    """Closed outlines (bearing, height) of all letters."""
    out = []
    high = words['top']-words['bottom']
    for glyph in words['letters']:
        font = bpy.data.curves.new('water_tower_letter', 'FONT')
        font.body, font.resolution_u, font.fill_mode = glyph['letter'], 5, 'NONE'
        font.offset = -words['thinner']*FONT_CAP/high
        obj = bpy.data.objects.new('water_tower_letter', font)
        mesh = bpy.data.meshes.new_from_object(obj)
        near = {}
        for edge in mesh.edges:
            a, b = edge.vertices
            near.setdefault(a, []).append(b)
            near.setdefault(b, []).append(a)
        pts = np.array([v.co[:2] for v in mesh.vertices])
        x0, x1 = pts[:, 0].min(), pts[:, 0].max()
        left, right = glyph['left'], glyph['right']
        place = np.c_[left+(right-left)*(pts[:, 0]-x0)/(x1-x0), words['bottom']+high*pts[:, 1]/FONT_CAP]
        seen = set()
        for first in near:
            loop, at = [], first
            while at is not None:
                seen.add(at)
                loop.append(at)
                at = next((n for n in near[at] if n not in seen), None)
            if len(loop) > 2:
                out += [place[loop]+[turn, 0] for turn in words['turns']]
        for data, store in ((obj, bpy.data.objects), (mesh, bpy.data.meshes), (font, bpy.data.curves)):
            store.remove(data)
    return out


def inside(points, loops):
    """Even-odd test, so the holes of the letters stay open."""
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
             'sign_ink': [flat(c) for c in letters(plan['words'])]}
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
    colour[inside(mid, paint['sign_ink'])] = 'sign_ink'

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

    # Crown: hatch, low rail and white antennas.
    crown_r, crown_z = plan['profile'][-1]
    o.post('hatch', 'tower_blue', 0, 0, crown_z-.05+down, crown_z+.22+down, crown_r+.03, crown_r+.03, 24)
    rail_r, rail_z = plan['roof']['ring']
    skin = lambda radius: float(np.interp(-radius, [-p[0] for p in plan['profile'][-22:]], [p[1] for p in plan['profile'][-22:]]))
    ring = [around(b, rail_r, rail_z+down) for b in range(0, 360, 15)]
    for a, b in zip(ring, ring[1:]+ring[:1]):
        o.rod('roof_rail', 'zinc', a, b, .025, n=6)
    for b in range(0, 360, 45):
        o.rod('roof_rail', 'zinc', around(b, rail_r, skin(rail_r)-.03+down), around(b, rail_r, rail_z+down), .022, n=6)
    for p in plan['roof']['panels']:
        (b, radius), (z0, z1), (wide, deep) = p['at'], p['z'], p['size']
        o.box('antenna', 'box_white', around(b, radius, (z0+z1)/2+down), (wide, deep, z1-z0), Matrix.Rotation(-radians(b), 3, 'Z'))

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
