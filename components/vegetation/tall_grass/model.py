"""Vegetation / tall grass. Unmown meadow, reeds, cattails and weeds seen in the July photos, from
layout/placements/tall_grass.json; the clumps from layout/fitted/grass_clumps.json. Every stand is one assembly of
shared clumps. Dimensions in metres."""
from mcity.blender.parts import Instance, bpy, np, pi
from mcity.plan import grass_stands
from components.vegetation.tree.growth import join, leaves, unit

# Display sRGB of a blade in diffuse light, and the share of light that passes through it.
# The greens follow the July photos relative to sunlit asphalt: the brightness, and about half of the hue difference of
# scripts/score/leaf_colour.py. Its full difference makes grass blue-grey, because haze and sky are in it.
MATERIALS = {
    'leaf_meadow': ('7b8d54', .42), 'leaf_blade': ('6b7d5b', .42), 'leaf_straw': ('9f946f', .35), 'leaf_reed': ('738967', .4),
    'leaf_cattail': ('6f8269', .36), 'leaf_weed': ('7b8b54', .42), 'leaf_plume': ('b09a78', .35), 'leaf_mauve': ('d0a4a9', .35),
    'leaf_yellow': ('d0a93a', .3), 'leaf_daisy': ('d9d8c6', .3),
    'leaf_young': ('849342', .45),      # low weeds, relative to the bright stone they stand in, in close July photos
}
# height and width: size of the model. blades: count, length range as a share of the height, width, lean, bend, colour.
# stems: count, height range, leaves per stem, leaf length and width, colour. heads: count, height range, length, width, colour.
KINDS = {
    'meadow': dict(height=.6, width=2., blades=[(950, (.45, .95), .009, .25, .35, 'leaf_meadow'), (120, (.6, 1.05), .007, .2, .3, 'leaf_straw')],
                   stems=[(75, (.5, .95), 9, .075, .017, 'leaf_weed')],
                   heads=[(80, (.75, 1.05), .034, .036, 'leaf_mauve'), (40, (.65, 1.), .03, .038, 'leaf_daisy'), (8, (.6, .95), .035, .045, 'leaf_yellow')]),
    'flowers': dict(height=.6, width=2., blades=[(650, (.45, .9), .009, .25, .35, 'leaf_meadow'), (90, (.6, 1.), .007, .2, .3, 'leaf_straw')],
                    stems=[(95, (.5, .95), 9, .075, .017, 'leaf_weed')], heads=[(300, (.72, 1.08), .036, .04, 'leaf_mauve'), (30, (.6, .95), .03, .036, 'leaf_daisy')]),
    'gold': dict(height=.4, width=2., blades=[(850, (.45, 1.), .008, .25, .35, 'leaf_meadow'), (260, (.6, 1.1), .007, .25, .3, 'leaf_straw')],
                 stems=[(50, (.5, .9), 8, .06, .014, 'leaf_weed')], heads=[(90, (.65, 1.05), .026, .036, 'leaf_yellow'), (14, (.6, .95), .024, .03, 'leaf_daisy')]),
    'tall': dict(height=1., width=1.6, blades=[(520, (.35, 1.), .011, .38, .6, 'leaf_blade'), (130, (.5, 1.1), .008, .3, .35, 'leaf_straw')],
                 stems=[(45, (.45, .9), 12, .1, .02, 'leaf_weed')], heads=[(45, (.7, 1.08), .06, .024, 'leaf_plume'), (45, (.6, 1.05), .034, .036, 'leaf_mauve')]),
    'weeds': dict(height=1., width=1.3, blades=[(130, (.12, .42), .009, .45, .5, 'leaf_meadow')],
                  stems=[(30, (.25, 1.), 22, .12, .034, 'leaf_weed')], heads=[(9, (.6, 1.), .034, .036, 'leaf_daisy'), (6, (.6, 1.), .034, .036, 'leaf_mauve')]),
    'stems': dict(height=1., width=1.2, blades=[(60, (.1, .3), .009, .5, .5, 'leaf_meadow')],
                  stems=[(11, (.3, 1.), 26, .13, .036, 'leaf_weed')], heads=[(4, (.6, 1.), .036, .04, 'leaf_daisy')]),
    'reed': dict(height=2.3, width=1.6, blades=[(90, (.5, .85), .012, .06, .05, 'leaf_straw')],
                 stems=[(80, (.6, .95), 11, .36, .026, 'leaf_reed')], heads=[(42, (.86, 1.), .2, .045, 'leaf_plume')]),
    'cattail': dict(height=1.9, width=1.6, blades=[(260, (.6, 1.), .015, .08, .12, 'leaf_cattail'), (45, (.5, .85), .012, .15, .2, 'leaf_straw')],
                    stems=[], heads=[(10, (.72, .85), .15, .024, 'leaf_plume')]),
    'clump': dict(height=1.9, width=2.2, blades=[(620, (.55, 1.05), .014, .28, .55, 'leaf_blade'), (90, (.75, 1.1), .008, .2, .3, 'leaf_straw')],
                  stems=[], heads=[(55, (.9, 1.1), .14, .03, 'leaf_plume')]),
    # Low growth that closes the strip beside paving, and dry grass.
    'fringe': dict(height=.4, width=.5, blades=[(110, (.4, 1.), .008, .5, .6, 'leaf_meadow'), (26, (.5, 1.1), .006, .4, .4, 'leaf_straw')],
                   stems=[(7, (.4, .9), 8, .055, .014, 'leaf_weed')], heads=[(4, (.6, 1.), .026, .03, 'leaf_daisy')]),
    'fringe_dry': dict(height=.4, width=.5, blades=[(14, (.4, 1.), .008, .5, .6, 'leaf_meadow'), (130, (.5, 1.1), .006, .45, .45, 'leaf_straw')],
                       stems=[], heads=[(8, (.8, 1.1), .05, .016, 'leaf_plume')]),
    'dry': dict(height=.55, width=2., blades=[(110, (.35, .8), .009, .3, .4, 'leaf_meadow'), (900, (.5, 1.05), .007, .3, .4, 'leaf_straw')],
                stems=[(18, (.5, .9), 8, .06, .014, 'leaf_weed')], heads=[(110, (.8, 1.1), .06, .016, 'leaf_plume')]),
    # Low green carpet, and the single brown stalks of dock in it.
    'carpet': dict(height=.13, width=2., blades=[(380, (.4, 1.), .008, .5, .6, 'leaf_young'), (70, (.7, 1.3), .006, .4, .4, 'leaf_straw')],
                   stems=[(340, (.35, 1.), 6, .034, .022, 'leaf_young')], heads=[]),
    'dock': dict(height=.45, width=.3, blades=[(7, (.2, .4), .03, .6, .6, 'leaf_weed')],
                 stems=[(2, (.5, .8), 5, .08, .022, 'leaf_weed')], heads=[(3, (.7, 1.05), .16, .022, 'leaf_plume')]),
    # Weeds in crushed stone: upright shoots, and low mats.
    'sprouts': dict(height=.2, width=.9, blades=[(12, (.2, .5), .005, .5, .5, 'leaf_straw')],
                    stems=[(11, (.4, 1.15), 14, .034, .011, 'leaf_young'), (3, (.5, 1.1), 5, .02, .008, 'leaf_plume')], heads=[]),
    'mat': dict(height=.08, width=.5, blades=[(60, (.4, 1.), .006, .7, .6, 'leaf_young')],
                stems=[(45, (.4, 1.), 8, .026, .011, 'leaf_young')], heads=[]),
}
MODELS = 3
library = {}


def feet(n, radius, rng):
    """Scattered feet, thinning out towards the rim so that neighbouring clumps blend."""
    r, a = radius*np.sqrt(rng.random(n))*(1-.18*rng.random(n)), rng.random(n)*2*pi
    return np.c_[r*np.cos(a), r*np.sin(a), np.full(n, -.03)]


def ribbon(foot, length, width, lean, bend, rng, steps=(.38, .74)):
    """Tapered blades that rise from their foot and nod to one side. Five triangles each."""
    n = len(foot)
    a = rng.random(n)*2*pi
    out = np.c_[np.cos(a), np.sin(a), np.zeros(n)]
    side = np.c_[-np.sin(a), np.cos(a), np.zeros(n)]
    lean, bend = lean*rng.random(n), bend*rng.random(n)
    ring = []
    for t, w in ((0, .7), (steps[0], 1.), (steps[1], .72)):
        c = foot+out*(length*(lean*t+bend*t*t))[:, None]+np.array([0, 0, 1.])*(length*(t-.5*(lean+bend)*t*t*bend))[:, None]
        ring += [c-side*width*w/2, c+side*width*w/2]
    ring.append(foot+out*(length*(lean+bend))[:, None]+np.array([0, 0, 1.])*(length*(1-.5*(lean+bend)*bend))[:, None])
    v = np.stack(ring, 1)
    tri = np.array([(0, 1, 3), (0, 3, 2), (2, 3, 5), (2, 5, 4), (4, 5, 6)])
    uv = np.array([(0, 0), (1, 0), (0, steps[0]), (1, steps[0]), (0, steps[1]), (1, steps[1]), (.5, 1)])[tri.ravel()]
    return v.reshape(-1, 3), (tri[None]+7*np.arange(n)[:, None, None]).reshape(-1, 3), np.tile(uv, (n, 1))


def spindle(tip, length, width):
    """Flower heads, seed heads and plumes: a stretched octahedron."""
    n = len(tip)
    k = np.array([(0, 0, -1), (1, 0, -.1), (0, 1, -.1), (-1, 0, -.1), (0, -1, -.1), (0, 0, 1)])
    v = tip[:, None]+k[None]*np.array([width/2, width/2, length/2])
    tri = np.array([(0, 2, 1), (0, 3, 2), (0, 4, 3), (0, 1, 4), (5, 1, 2), (5, 2, 3), (5, 3, 4), (5, 4, 1)])
    uv = np.array([(.5, 0), (0, .5), (.25, .5), (.5, .5), (.75, .5), (.5, 1)])[tri.ravel()]
    return v.reshape(-1, 3), (tri[None]+6*np.arange(n)[:, None, None]).reshape(-1, 3), np.tile(uv, (n, 1))


def stalks(foot, height, rng, thick=.006):
    v, f, uv = ribbon(foot, height, thick, .1, .06, rng)
    return (v, f, uv), v.reshape(-1, 7, 3)


def clump(kind, seed):
    """Meshes of one clump by material."""
    s, rng, parts = KINDS[kind], np.random.default_rng((seed, len(kind))), {}
    H, R = s['height'], s['width']/2

    def put(mat, data):
        parts.setdefault(mat, []).append(data)
    for n, (lo, hi), width, lean, bend, mat in s['blades']:
        put(mat, ribbon(feet(n, R, rng), H*rng.uniform(lo, hi, n), width, lean, bend, rng))
    for n, (lo, hi), count, length, width, mat in s['stems']:
        h = H*rng.uniform(lo, hi, n)
        mesh, line = stalks(feet(n, R, rng), h, rng, .007 if H < 1.5 else .012)
        put(mat, mesh)
        t = np.sort(rng.uniform(.14, .98, (n, count)), 1).ravel()
        i = np.repeat(np.arange(n), count)
        low, mid, top = line[i, :2].mean(1), line[i, 2:4].mean(1), line[i, 6]
        p = np.where((t < .38)[:, None], low+(mid-low)*(t/.38)[:, None], mid+(top-mid)*((t-.38)/.62)[:, None])
        a = rng.random(n*count)*2*pi
        d = unit(np.c_[np.cos(a), np.sin(a), rng.uniform(.25, .95, n*count) if H < 1.5 else rng.uniform(.7, 1.5, n*count)])
        size = (1.1-.55*t)*rng.uniform(.75, 1.2, n*count)
        put(mat, leaves(p, d, unit(np.array([0, 0, 1.])+.3*rng.normal(size=(n*count, 3))), length*size, width*size, 'plain', curl=.25))
    for n, (lo, hi), length, width, mat in s['heads']:
        h = H*rng.uniform(lo, hi, n)
        mesh, line = stalks(feet(n, R*.95, rng), h, rng, .004 if H < 1.5 else .008)
        put(s['blades'][0][5], mesh)
        put(mat, spindle(line[:, 6], length, width))
    return {m: join(*d) for m, d in parts.items()}


def model(kind, seed):
    """One mesh per clump, with a slot for each colour."""
    from components.vegetation.tree.model import material
    if (kind, seed) not in library:
        parts = clump(kind, seed)
        verts, faces, uv = join(*parts.values())
        mesh = bpy.data.meshes.new(f'{kind}_{seed}')
        n = len(faces)
        mesh.vertices.add(len(verts))
        mesh.vertices.foreach_set('co', verts.astype('f').ravel())
        mesh.loops.add(3*n)
        mesh.loops.foreach_set('vertex_index', faces.astype('i').ravel())
        mesh.polygons.add(n)
        mesh.polygons.foreach_set('loop_start', np.arange(0, 3*n, 3, dtype='i'))
        mesh.uv_layers.new(name='UV').data.foreach_set('uv', uv.astype('f').ravel())
        for name in parts:
            mesh.materials.append(material(name))
        mesh.polygons.foreach_set('material_index', np.repeat(np.arange(len(parts)), [len(d[1]) for d in parts.values()]).astype('i'))
        mesh.update(calc_edges=True)
        if mesh.validate():
            raise ValueError(kind)
        library[kind, seed] = mesh
    return library[kind, seed]


def grass_meshes():
    """All shared grass meshes for the library file: the clumps, and the lawn tiles once lawn() has run."""
    return list(library.values())


def slope(x, y, ground, reach=.6):
    """Tilt that lays a clump on the ground."""
    return np.arctan((ground(x, y+reach)-ground(x, y-reach))/(2*reach)), -np.arctan((ground(x+reach, y)-ground(x-reach, y))/(2*reach))


def tall_grass():
    from components.vegetation.tree.model import ground
    for stand in grass_stands():
        rows = stand['clumps']
        if not rows:
            continue
        x0, y0 = np.mean([r[2:4] for r in rows], 0)
        z0 = ground(x0, y0)
        o = Instance('tall_grass', (x0, y0, z0))
        o.obj['stand'] = stand['name']
        for i, (kind, seed, x, y, height, width, yaw) in enumerate(rows):
            tilt = slope(x, y, ground)
            c = o.attach(f'{i:03}', model(kind, seed), o.path)
            c.location = x-x0, y-y0, ground(x, y)-z0
            c.rotation_euler = *tilt, yaw*pi/180
            c.scale = (width/KINDS[kind]['width'],)*2+(height/KINDS[kind]['height'],)
