"""Vegetation / tall grass. Unmown meadow, reeds, cattails and weeds seen in the July photos, from
layout/placements/tall_grass.json; the clumps from layout/fitted/grass_clumps.json. Every stand is one assembly of
shared clumps. Dimensions in metres."""
import zlib

from mathutils import Vector
from mathutils.bvhtree import BVHTree

from mcity.blender.parts import Instance, bpy, np, pi
from mcity.classes import CLASSES, family
from mcity.plan import grass_stands
from components.vegetation.plant_colour import add_tone, vary
from components.vegetation.tree.growth import join, leaves, unit

# Display sRGB of a blade in diffuse light, and the share of light that passes through it.
# The greens follow the July photos relative to sunlit asphalt: the brightness, and about half of the hue difference of
# scripts/score/leaf_colour.py. Its full difference makes grass blue-grey, because haze and sky are in it.
MATERIALS = {
    'leaf_meadow': ('7c9156', .42),
    'leaf_blade': ('6c805e', .42),
    'leaf_straw': ('a09771', .35),
    'leaf_hay': ('b8ad89', .2),                # clippings of the mower, bleached by the sun
    'leaf_reed': ('7e927d', .4),
    'leaf_cattail': ('667a5e', .36),
    'leaf_weed': ('7c8f56', .42),
    'leaf_plume': ('b09a78', .35),
    'leaf_mauve': ('d09fac', .35),
    'leaf_yellow': ('d0a93a', .3),
    'leaf_daisy': ('d9d8c6', .3),
    'leaf_young': ('849342', .45),
    'leaf_broad': ('889c5a', .42),
    'leaf_red': ('94524c', .25),
    'leaf_ear': ('ab9c84', .3),
    'leaf_sage': ('8a9774', .4),
    'leaf_thistle': ('9c6f92', .3),
}
# How much the colour of a plant varies: inputs of the node group in components/vegetation/plant_colour.py. The strengths follow the
# July photos: patches a few metres wide, and hue along one line from saturated green to greyish straw. Flowers keep one colour.
GREEN = dict(dry=.2, dry_colour='9a8c62', patch_dry=2, each=.2, each_hue=.07, along=.15, along_middle=.6,
             patch=.28, patch_hue=.12, patch_size=3, plant=.2, plant_hue=.05, blue=2.2)
VARIATION = {
    'leaf_meadow': GREEN, 'leaf_blade': GREEN, 'leaf_reed': GREEN, 'leaf_cattail': GREEN, 'leaf_weed': GREEN, 'leaf_young': GREEN, 'leaf_sage': GREEN,
    'leaf_broad': {**GREEN, **dict(dry=.08, each=.25, patch_hue=.06, plant_hue=.04)},
    'leaf_hay': dict(each=.25),
    'leaf_straw': dict(each=.2, patch=.2, patch_size=3, plant=.15), 'leaf_plume': dict(each=.2, patch=.2, patch_size=3, plant=.15),
}
# bushes: branching herbs, see bush(). Their count, height range, angle of the stems from upright, how far they bend over, branches per stem and
# their reach, leaves per stem and per branch, leaf length and width (with pairs: length of the leaf, length and width of its leaflets),
# flowers (count, length, width, colour). dome: how much lower the rim is than the middle. foot: width of the foot of a tuft as a share of its
# width, spread: how much its blades leave the outward direction.
# height and width: size of the model. blades: count, length range as a share of the height, width, lean, bend, colour.
# stalk: their width, stalk_colour: their colour, where these are not the usual ones. stems: count, height range, leaves per stem, leaf length and width, colour. heads: count, height range, length, width, colour.
KINDS = {
    # Crown vetch and other low herbs: mounds of tangled stems with small leaflets, pink and white flowers at any height.
    'meadow': dict(height=.6, width=2, dome=.3,
                   bushes=[dict(count=95, height=(.45, 1.), lean=(.1, .8), bend=(.1, .7), branches=3, reach=.45, leaves=(5, 4), pairs=4, loose=1.1,
                                size=(.08, .027, .015), leaf='leaf_weed', stem='leaf_meadow', thick=.004,
                                flowers=[(260, .028, .046, 'leaf_mauve'), (45, .025, .04, 'leaf_daisy'), (10, .016, .033, 'leaf_yellow')])],
                   blades=[(420, (.35, .95), .008, .5, .7, 'leaf_meadow'),
                           (90, (.5, 1.05), .006, .45, .6, 'leaf_straw')],
                   stems=[(45, (.4, .9), 14, .06, .02, 'leaf_broad')], lean=.45,
                   heads=[]),
    'flowers': dict(height=.6, width=2, dome=.3,
                    bushes=[dict(count=150, height=(.45, 1.), lean=(.15, .9), bend=(.1, .7), branches=3, reach=.45, leaves=(5, 4), pairs=4, loose=1.1,
                                 size=(.08, .027, .015), leaf='leaf_weed', stem='leaf_meadow', thick=.004,
                                 flowers=[(380, .022, .043, 'leaf_mauve'), (110, .02, .038, 'leaf_daisy')])],
                    blades=[(150, (.35, .95), .008, .5, .7, 'leaf_meadow'),
                            (45, (.5, 1.05), .006, .45, .6, 'leaf_straw')],
                    stems=[(40, (.35, .85), 14, .06, .02, 'leaf_weed')], lean=.45,
                    heads=[]),
    'gold': dict(height=.4, width=2, dome=.25,
                 bushes=[dict(count=120, height=(.45, 1.), lean=(.1, .8), bend=(.1, .6), branches=3, reach=.45, leaves=(9, 7),
                              size=(.024, .011), leaf='leaf_weed', stem='leaf_meadow', thick=.004,
                              flowers=[(520, .02, .028, 'leaf_yellow'), (6, .018, .024, 'leaf_daisy')])],
                 blades=[(420, (.4, 1), .007, .45, .6, 'leaf_meadow'),
                         (170, (.6, 1.1), .006, .4, .5, 'leaf_straw')],
                 stems=[],
                 heads=[]),
    # Grey-green weeds with thin branches and narrow leaves, over arching grass, with dock and a few thistles.
    'tall': dict(height=1, width=1.6, dome=.25,
                 bushes=[dict(count=32, height=(.45, 1.08), lean=(.03, .5), bend=(-.1, .5), branches=11, reach=.4, leaves=(18, 10),
                              size=(.042, .012), leaf='leaf_sage', thick=.005,
                              flowers=[(40, .024, .03, 'leaf_mauve'), (20, .02, .028, 'leaf_daisy')])],
                 blades=[(210, (.25, .85), .01, .6, .95, 'leaf_meadow'),
                         (40, (.3, .85), .006, .5, .7, 'leaf_straw')],
                 stems=[(16, (.4, .85), 14, .1, .024, 'leaf_weed')], lean=.35,
                 heads=[(3, (.6, 1.), .2, .018, 'leaf_red')]),
    # Broad-leaved weeds, bushy down to the ground.
    'weeds': dict(height=1, width=1.3, dome=.2,
                  bushes=[dict(count=34, height=(.45, 1.08), lean=(.03, .5), bend=(-.1, .4), branches=8, reach=.42, leaves=(14, 8),
                               size=(.066, .028), shape='broad', far='delta', leaf='leaf_broad', thick=.007, loose=.95,
                               flowers=[(7, .022, .026, 'leaf_mauve'), (6, .018, .024, 'leaf_daisy'), (4, .022, .026, 'leaf_yellow')])],
                  blades=[(260, (.14, .55), .009, .6, .8, 'leaf_meadow'),
                          (40, (.2, .6), .007, .5, .6, 'leaf_straw')],
                  stems=[], heads=[]),
    # Thistles and knapweed: leafy stems that branch near the top, purple heads there.
    'thistle': dict(height=1, width=1.6, dome=.2,
                    bushes=[dict(count=42, height=(.65, 1.05), lean=(.03, .3), bend=(-.05, .3), branches=7, reach=.34, leaves=(20, 5),
                                 size=(.075, .017), leaf='leaf_weed', thick=.006, **{'from': .45},
                                 flowers=[(210, .024, .02, 'leaf_thistle')])],
                    blades=[(260, (.2, .7), .009, .55, .8, 'leaf_meadow'),
                            (50, (.3, .8), .007, .5, .6, 'leaf_straw')],
                    stems=[], heads=[]),
    'stems': dict(height=1, width=1.2,
                  blades=[(150, (.1, .36), .009, .5, .5, 'leaf_meadow')],
                  stems=[(11, (.3, 1), 26, .13, .036, 'leaf_broad')],
                  heads=[(2, (.6, 1), .018, .024, 'leaf_daisy')]),
    'reed': dict(height=2.3, width=1.6,
                 blades=[(90, (.5, .85), .012, .06, .05, 'leaf_straw')],
                 stems=[(80, (.6, .95), 11, .36, .026, 'leaf_reed')],
                 heads=[(7, (.88, 1.06), .22, .04, 'leaf_ear')]),
    'cattail': dict(height=1.9, width=1.6,
                    blades=[(230, (.6, 1), .015, .08, .12, 'leaf_cattail'),
                            (80, (.5, .9), .012, .15, .2, 'leaf_straw')],
                    stems=[],
                    heads=[(10, (.72, .85), .15, .024, 'leaf_plume')]),
    # A tuft with a narrow foot, whose blades arch outwards.
    'clump': dict(height=1.9, width=2.2, foot=.62,
                  blades=[(1500, (.5, 1.05), .014, .16, .6, 'leaf_blade'),
                          (170, (.6, 1.05), .008, .16, .4, 'leaf_straw')],
                  stems=[],
                  heads=[(10, (.9, 1.08), .14, .024, 'leaf_plume')]),
    # Small mixed herbs that close the gaps between larger plants and the strip beside paving.
    'herbs': dict(height=.4, width=.6, dome=.25,
                  bushes=[dict(count=16, height=(.45, 1.), lean=(.1, .9), bend=(.1, .7), branches=3, reach=.45, leaves=(5, 4), pairs=4,
                               size=(.072, .023, .013), leaf='leaf_weed', stem='leaf_meadow', thick=.004,
                               flowers=[(12, .022, .034, 'leaf_mauve'), (5, .02, .03, 'leaf_daisy')]),
                          dict(count=9, height=(.4, 1.05), lean=(.1, .7), bend=(-.1, .5), branches=3, reach=.4, leaves=(7, 4),
                               size=(.055, .026), shape='broad', far='delta', leaf='leaf_broad', thick=.004, loose=.9)],
                  blades=[(75, (.4, 1.15), .009, .55, .95, 'leaf_meadow'),
                          (14, (.5, 1.1), .006, .5, .7, 'leaf_straw')],
                  stems=[], heads=[]),
    # Coarse grass whose long blades hang over to all sides.
    'tussock': dict(height=.7, width=1.3, foot=.7, spread=.9,
                    blades=[(520, (.6, 1.5), .009, .35, 1.25, 'leaf_meadow'),
                            (120, (.5, 1.4), .006, .35, 1.2, 'leaf_straw')],
                    stems=[], heads=[(8, (.85, 1.1), .09, .012, 'leaf_plume')]),
    # Low growth that closes the strip beside paving, and dry grass.
    'fringe': dict(height=.4, width=.5,
                   blades=[(110, (.4, 1), .008, .5, .6, 'leaf_meadow'),
                           (26, (.5, 1.1), .006, .4, .4, 'leaf_straw')],
                   stems=[(7, (.4, .9), 8, .055, .014, 'leaf_weed')],
                   heads=[(1, (.6, 1), .018, .024, 'leaf_daisy')]),
    'fringe_dry': dict(height=.4, width=.5,
                       blades=[(14, (.4, 1), .008, .5, .6, 'leaf_meadow'),
                               (130, (.5, 1.1), .006, .45, .45, 'leaf_straw')],
                       stems=[],
                       heads=[(8, (.8, 1.1), .05, .016, 'leaf_plume')]),
    'dry': dict(height=.55, width=2,
                blades=[(300, (.35, .95), .008, .5, .9, 'leaf_meadow'),
                        (760, (.45, 1.1), .006, .45, .85, 'leaf_straw')],
                stems=[(18, (.5, .9), 8, .06, .014, 'leaf_weed')],
                heads=[(70, (.75, 1.05), .055, .012, 'leaf_plume')]),
    # Low green carpet, and the single brown stalks of dock in it.
    'carpet': dict(height=.13, width=2,
                   blades=[(380, (.4, 1), .008, .5, .6, 'leaf_young'),
                           (70, (.7, 1.3), .006, .4, .4, 'leaf_straw')],
                   stems=[(340, (.35, 1), 6, .034, .022, 'leaf_young')],
                   heads=[]),
    'dock': dict(height=.45, width=.3,
                 blades=[(7, (.2, .4), .03, .6, .6, 'leaf_weed')],
                 stems=[(2, (.5, .8), 5, .08, .022, 'leaf_weed')],
                 heads=[(3, (.7, 1.05), .16, .022, 'leaf_plume')]),
    'mat': dict(height=.08, width=.5,
                blades=[(60, (.4, 1), .006, .7, .6, 'leaf_young')],
                stems=[(45, (.4, 1), 8, .026, .011, 'leaf_young')],
                heads=[]),
    # Broad-leaved weeds with little grass between them, at the foot of fences.
    'leafy': dict(height=1, width=1.3, lean=.4,
                  blades=[(140, (.06, .22), .009, .5, .5, 'leaf_meadow')],
                  stems=[(24, (.2, .6), 20, .1, .046, 'leaf_broad'),
                         (22, (.5, 1.05), 38, .085, .036, 'leaf_broad')],
                  heads=[(3, (.6, 1), .018, .024, 'leaf_daisy'),
                         (4, (.6, 1.05), .024, .028, 'leaf_mauve')]),
    # Plants in cracks and joints of the paving: grass, small leaves, dry grass.
    'joint': dict(height=.08, width=.1, stalk=.0025,
                  blades=[(26, (.35, 1.05), .0036, .7, .6, 'leaf_meadow'),
                          (5, (.5, 1.1), .003, .5, .5, 'leaf_straw')],
                  stems=[(3, (.4, .9), 5, .018, .006, 'leaf_weed')],
                  heads=[]),
    'joint_broad': dict(height=.08, width=.12, stalk=.0025,
                        blades=[(9, (.3, .8), .0036, .7, .6, 'leaf_meadow')],
                        stems=[(11, (.35, 1.05), 9, .021, .011, 'leaf_young'),
                               (4, (.35, 1), 7, .024, .013, 'leaf_broad')],
                        heads=[]),
    'joint_dry': dict(height=.08, width=.1, stalk=.0025,
                      blades=[(5, (.35, .9), .0036, .7, .6, 'leaf_meadow'),
                              (24, (.4, 1.1), .003, .8, .6, 'leaf_straw')],
                      stems=[],
                      heads=[]),
    # One tall upright stem with short leaves all the way up, and a few low leaves at its foot.
    'joint_tall': dict(height=.75, width=.2, stalk=.008,
                       blades=[(7, (.08, .3), .005, .6, .6, 'leaf_meadow')],
                       stems=[(1, (.95, 1.02), 75, .06, .016, 'leaf_weed'),
                              (4, (.1, .25), 7, .045, .02, 'leaf_broad')],
                       heads=[]),
    'joint_high': dict(height=.25, width=.18, stalk=.0035,
                       blades=[(14, (.2, .7), .0045, .5, .6, 'leaf_meadow'),
                               (4, (.3, .9), .0035, .4, .5, 'leaf_straw')],
                       stems=[(5, (.45, 1.05), 13, .034, .013, 'leaf_weed'),
                              (2, (.4, .9), 10, .042, .018, 'leaf_broad')],
                       heads=[]),
    # Weeds in crushed stone, and those with red stems along one stretch of the guardrail.
    'sprig': dict(height=.2, width=.4,
                  blades=[(5, (.2, .5), .005, .5, .5, 'leaf_straw')],
                  stems=[(5, (.4, 1.15), 14, .034, .011, 'leaf_young'),
                         (1, (.5, 1.1), 5, .02, .008, 'leaf_plume')],
                  heads=[]),
    'sprig_red': dict(height=.2, width=.4, stalk=.006, stalk_colour='leaf_red',
                      blades=[(4, (.2, .5), .005, .5, .5, 'leaf_straw')],
                      stems=[(5, (.55, 1.25), 9, .03, .01, 'leaf_young'),
                             (1, (.5, 1.1), 5, .02, .008, 'leaf_plume')],
                      heads=[]),
    # Small white and pink flowers beside posts, where the mower does not reach.
    'fleabane': dict(height=.22, width=.36, stalk=.0035,
                     blades=[(40, (.2, .6), .005, .5, .6, 'leaf_meadow')],
                     stems=[(12, (.35, .95), 9, .045, .013, 'leaf_weed')],
                     heads=[(11, (.8, 1.15), .012, .02, 'leaf_daisy'),
                            (4, (.8, 1.1), .012, .018, 'leaf_mauve')]),
    # Grass with thin seed stalks, and a few daisies, at the foot of fences.
    'bents': dict(height=1, width=1.2, stalk=.005,
                  blades=[(170, (.1, .45), .007, .4, .5, 'leaf_meadow'),
                          (60, (.3, .9), .004, .25, .3, 'leaf_straw')],
                  stems=[(3, (.4, .8), 16, .09, .022, 'leaf_weed')],
                  heads=[(34, (.55, 1.1), .09, .011, 'leaf_plume'),
                         (8, (.4, .75), .018, .024, 'leaf_daisy')]),
}
MODELS = 3
library = {}


def feet(n, radius, rng):
    """Scattered feet, thinning out towards the rim so that neighbouring clumps blend."""
    r, a = radius*np.sqrt(rng.random(n))*(1-.18*rng.random(n)), rng.random(n)*2*pi
    return np.c_[r*np.cos(a), r*np.sin(a), np.full(n, -.03)]


def ribbon(foot, length, width, lean, bend, rng, steps=(.38, .74), outward=None):
    """Tapered blades that rise from their foot and nod to one side. Five triangles each."""
    n = len(foot)
    a = rng.random(n)*2*pi
    if outward:                                                 # the blades of a tuft lean away from its middle, more or less
        a = np.arctan2(foot[:, 1], foot[:, 0])+outward*rng.normal(size=n)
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


def stalks(foot, height, rng, thick=.006, lean=.1):
    v, f, uv = ribbon(foot, height, thick, lean, .06, rng)
    return (v, f, uv), v.reshape(-1, 7, 3)


def arcs(foot, length, lean, bend, rng, nodes=5, turn=None, wobble=.16):
    """Curved stems as points (stem, node, xyz). lean: angle from upright at the foot, bend: how much it grows up to the tip."""
    n, k = len(foot), nodes-1
    turn = rng.random(n)*2*pi if turn is None else turn
    tilt = lean[:, None]+bend[:, None]*np.linspace(0, 1, k)+rng.normal(0, wobble, (n, k))
    turn = turn[:, None]+np.cumsum(rng.normal(0, 1.6*wobble, (n, k)), 1)
    step = np.stack([np.sin(tilt)*np.cos(turn), np.sin(tilt)*np.sin(turn), np.cos(tilt)], 2)*(length/k)[:, None, None]
    return np.concatenate([foot[:, None], foot[:, None]+np.cumsum(step, 1)], 1)


def strips(line, width, rng):
    """Flat stems along curves, thinner towards the tip. Two triangles from node to node."""
    n, k = line.shape[:2]
    along = unit(np.diff(line, axis=1, append=2*line[:, -1:]-line[:, -2:-1]).reshape(-1, 3)).reshape(n, k, 3)
    side = unit(np.cross(along, np.repeat(rng.normal(size=(n, 1, 3)), k, 1)).reshape(-1, 3)).reshape(n, k, 3)
    side *= width*np.linspace(1, .45, k)[None, :, None]/2
    v = np.stack([line-side, line+side], 2).reshape(-1, 3)
    j = np.arange(k-1)[:, None]*2
    tri = np.concatenate([j+[0, 1, 3], j+[0, 3, 2]])
    uv = np.stack([np.tile([0., 1.], k), np.repeat(np.linspace(0, 1, k), 2)], 1)[tri.ravel()]
    return v, (tri[None]+2*k*np.arange(n)[:, None, None]).reshape(-1, 3), np.tile(uv, (n, 1))


def on(line, i, t):
    """Point and direction at the share t of the curve number i."""
    k = line.shape[1]-1
    j = np.minimum((t*k).astype(int), k-1)
    a, b = line[i, j], line[i, j+1]
    return a+(b-a)*(t*k-j)[:, None], unit(b-a)


def feathered(p, d, normal, length, pairs, leaflet):
    """Compound leaves: pairs of leaflets along a midrib, and one at its tip. One triangle each."""
    n, side = len(p), unit(np.cross(d, normal))
    t = np.r_[np.repeat((np.arange(pairs)+.6)/pairs, 2), 1.]
    turn = np.r_[np.tile([1., -1.], pairs), 0.]
    stalk = p[:, None]+d[:, None]*(t[None, :, None]*np.broadcast_to(length, n)[:, None, None])
    out = d[:, None]*np.where(turn == 0, 1., .45)[None, :, None]+side[:, None]*turn[None, :, None]
    size = np.tile(1.1-.35*t, n)
    return leaves(stalk.reshape(-1, 3), out.reshape(-1, 3), np.repeat(normal, 2*pairs+1, 0), leaflet[0]*size, leaflet[1]*size, 'tri')


def bush(b, H, R, dome, rng, put):
    """Tangled herbs: curved stems that branch, leaves along both, flowers at the tips and at any height between them."""
    n = b['count']
    foot = feet(n, R, rng)
    height = H*rng.uniform(*b['height'], n)*(1-dome*(np.hypot(foot[:, 0], foot[:, 1])/R)**2)
    lean, bend = rng.uniform(*b['lean'], n), rng.uniform(*b['bend'], n)
    main = arcs(foot, height/np.maximum(np.cos(np.minimum(lean+.5*bend, 1.15)), .45), lean, bend, rng, 6)
    main[..., 2] = np.maximum(main[..., 2], np.linspace(-.03, .04, 6))              # a stem that lies down stays on the ground
    m = b['branches']
    i, t = np.repeat(np.arange(n), m), rng.uniform(b.get('from', .2), .92, n*m)
    p, d = on(main, i, t)
    side = arcs(p, height[i]*b['reach']*(1.15-t)*rng.uniform(.6, 1.25, n*m), rng.uniform(.45, 1.15, n*m), rng.uniform(-.7, .1, n*m), rng, 4)
    stem = b.get('stem', b['leaf'])
    put(stem, strips(main, b.get('thick', .006), rng))
    put(stem, strips(side, b.get('thick', .006)*.6, rng))
    for line, per, first in ((main, b['leaves'][0], .12), (side, b['leaves'][1], .15)):
        k = len(line)
        j, t = np.repeat(np.arange(k), per), rng.uniform(first, 1, k*per)
        p, d = on(line, j, t)
        a = rng.random(k*per)*2*pi
        out = unit(.45*d+np.c_[np.cos(a), np.sin(a), rng.uniform(-.15, .6, k*per)])
        normal = unit(np.array([0, 0, 1.])+b.get('loose', .55)*rng.normal(size=(k*per, 3)))
        size = rng.uniform(.65, 1.2, k*per)*(1.15-.45*t)
        if 'pairs' in b:
            put(b['leaf'], feathered(p, out, normal, b['size'][0]*size, b['pairs'], b['size'][1:]))
        else:
            put(b['leaf'], leaves(p, out, normal, b['size'][0]*size, b['size'][1]*size, b.get('shape', 'plain') if line is main else b.get('far', 'plain'), curl=.25))
    if 'flowers' in b:                                                              # they stand on the outside of the plant: at its top, and lower at the rim
        spots = np.concatenate([main[:, 2:].reshape(-1, 3), side[:, 1:].reshape(-1, 3)])
        cell = np.round(spots[:, :2]/.11).astype(int) @ [1, 1000]
        order = np.lexsort((-spots[:, 2], cell))
        first = np.r_[True, np.diff(cell[order]) != 0]
        top = np.maximum.accumulate(np.where(first, np.arange(len(order)), 0))
        outer = order[spots[order, 2] > spots[order[top], 2]-.06*H/.6]
        outer = rng.permutation(outer)
        for count, length, width, mat in b['flowers']:
            at, outer = spots[outer[:count]], outer[count:]
            put(mat, spindle(at+np.c_[rng.normal(0, .012, (len(at), 2)), rng.uniform(.4, 1.6, len(at))*length], length, width))


def clump(kind, seed):
    """Meshes of one clump by material."""
    s, rng, parts = KINDS[kind], np.random.default_rng((seed, len(kind))), {}
    H, R = s['height'], s['width']/2

    def put(mat, data):
        parts.setdefault(mat, []).append(data)
    for b in s.get('bushes', ()):
        bush(b, H, R, s.get('dome', .3), rng, put)
    for n, (lo, hi), width, lean, bend, mat in s['blades']:
        put(mat, ribbon(feet(n, R*s.get('foot', 1), rng), H*rng.uniform(lo, hi, n), width, lean, bend, rng, outward=s.get('spread', .35) if 'foot' in s else None))
    for n, (lo, hi), count, length, width, mat in s['stems']:
        h = H*rng.uniform(lo, hi, n)
        mesh, line = stalks(feet(n, R, rng), h, rng, s.get('stalk', .007 if H < 1.5 else .012), s.get('lean', .1))
        put(s.get('stalk_colour', mat), mesh)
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


def linear(code):
    c = np.array(list(bytes.fromhex(code)))/255
    return tuple(np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4))


def coloured(name):
    """A plant material with its natural variation."""
    from components.vegetation.tree.model import material
    known, mat = name in bpy.data.materials, material(name)
    if name in VARIATION and not known:
        strength = dict(VARIATION[name])
        dry = strength.pop('dry_colour', None)
        vary(mat, dry_colour=dry and linear(dry), **strength)
    return mat


def model(kind, seed):
    """One mesh per clump, with a slot for each colour."""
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
            mesh.materials.append(coloured(name))
        mesh.polygons.foreach_set('material_index', np.repeat(np.arange(len(parts)), [len(d[1]) for d in parts.values()]).astype('i'))
        mesh.update(calc_edges=True)
        if mesh.validate():
            raise ValueError(kind)
        add_tone(mesh, zlib.crc32(mesh.name.encode()))
        library[kind, seed] = mesh
    return library[kind, seed]


def grass_meshes():
    """All shared grass meshes for the library file: the clumps, and the lawn tiles once lawn() has run."""
    return list(library.values())


def slope(x, y, ground, reach=.6):
    """Tilt that lays a clump on the ground."""
    return np.arctan((ground(x, y+reach)-ground(x, y-reach))/(2*reach)), -np.arctan((ground(x+reach, y)-ground(x-reach, y))/(2*reach))


def on_paving(ground):
    """Height of the finished paving, with the strips of cracks and joints on it. Clumps in the paving stand on this surface."""
    v, f = [], []
    for o in bpy.context.scene.objects:
        if o.type == 'MESH' and o.parent and CLASSES[family(o.parent.name)]['group'].startswith('road/'):
            n = len(v)
            v += [o.matrix_world @ p.co for p in o.data.vertices]
            f += [[n+i for i in p.vertices] for p in o.data.polygons]
    tree = BVHTree.FromPolygons(v, f)

    def height(x, y):
        hit = tree.ray_cast(Vector((x, y, ground(x, y)+.6)), Vector((0, 0, -1)), 1.)[0]
        return ground(x, y) if hit is None else hit.z
    return height


def tall_grass():
    from components.vegetation.tree.model import ground as soil
    for stand in grass_stands():
        rows = stand['clumps']
        if not rows:
            continue
        ground = on_paving(soil) if stand.get('paving') else soil
        x0, y0 = np.mean([r[2:4] for r in rows], 0)
        z0 = soil(x0, y0)
        o = Instance('tall_grass', (x0, y0, z0))
        o.obj['stand'] = stand['name']
        o.obj['in_paving'] = bool(stand.get('paving'))
        for i, (kind, seed, x, y, height, width, yaw) in enumerate(rows):
            tilt = slope(x, y, soil)
            c = o.attach(f'{i:03}', model(kind, seed), o.path)
            if stand.get('paving') or 'plants' in stand or 'stone' in stand:
                c['hide_in_measurement_passes'] = True      # the passes measure the paving and the stone, and their edges, not the weeds in them
            c.location = x-x0, y-y0, ground(x, y)-z0
            c.rotation_euler = *tilt, yaw*pi/180
            c.scale = (width/KINDS[kind]['width'],)*2+(height/KINDS[kind]['height'],)
