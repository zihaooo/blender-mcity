"""Trees and thicket outside the fence. The near kinds have finer leaves than the far ones. Lengths in metres; see kinds/__init__.py for the fields.

These kinds are built for a small triangle count. Their foliage is made of fronds, flat sprays of single-triangle
leaflets: frond = leaflets, length, half angle, droop. leaves counts the fronds of a shoot. core = count, length,
width and distance range of the large blades that close the inside of the crown. boughs = count, lowest and highest start on the
trunk, reach over the crown radius, and climb. sides gives the corners of the wood from thin to thick.
"""
MATERIALS = {
    'leaf_wood': ('657257', .4),
    'leaf_wood_new': ('74845c', .42),
    'leaf_light': ('788769', .42),
    'leaf_light_new': ('8a996c', .45),
    'leaf_walnut': ('708057', .42),
    'leaf_walnut_new': ('83925c', .45),
    'leaf_ash': ('73836d', .4),
    'leaf_ash_new': ('849471', .42),
    'leaf_olive': ('7d8b74', .32),
    'leaf_olive_new': ('8e9e7f', .35),
    'leaf_hedge': ('637062', .36),
    'leaf_hedge_new': ('7c8a59', .45),
    'bark_dark': ('544a40', 0),
    'bark_thicket': ('7b7063', 0),
    'twig_thicket': ('8d7a6a', 0),
    'bark_wood': ('6e655b', 0),
    'twig_wood': ('8a7c6f', 0),
    'bark_cottonwood_old': ('95836d', 0),
    'twig_cottonwood': ('a8968a', 0),
    'bark_pale': ('a59c8e', 0),
    'bark_plane': ('cbc2b0', 0),
    'twig_plane': ('94705f', 0),
}

ROUND = [(0, .4), (.15, .82), (.4, 1), (.65, .92), (.85, .62), (1, .18)]
VASE = [(0, .35), (.2, .68), (.5, .95), (.7, 1), (.88, .74), (1, .25)]
MOUND = [(0, .78), (.15, .96), (.4, 1), (.65, .85), (.85, .6), (1, .2)]
THIN = (5, 4, 3, 3)

# Wood of the kinds planted in rows and woods, as the November photos show it: several slender stems that lean apart,
# straight limbs and a haze of fine twigs. See winter() in growth.py. The leaves do not depend on these fields.
WINTER = {
    'thicket': dict(stems=8, foot=.5, splay=.25, leader=.78, trunk=.05, tip=.0045, least=.011, sides=(4, 3, 3, 3), balance=.55, rise=.45, smooth=8, fin=.008,
                    spray=6, twig=.85, twig_width=.01, twig_open=1., suckers=(50, .12, .4, .8)),
    'olive': dict(stems=9, foot=.45, splay=.26, leader=.78, trunk=.03, tip=.003, least=.009, sides=(4, 3, 3, 3), balance=.5, rise=.35, smooth=6, fin=.006,
                  spray=8, twig=.9, twig_width=.008, twig_open=1., suckers=(70, .2, .5, .85)),
    'olive_tall': dict(stems=9, foot=.5, splay=.25, leader=.78, trunk=.055, tip=.004, least=.013, sides=(5, 4, 3, 3), balance=.5, rise=.35, smooth=6, fin=.008,
                       spray=7, twig=.85, twig_width=.01, twig_open=1.1, suckers=(70, .1, .35, .8)),
    'scrub': dict(stems=7, foot=.4, splay=.25, leader=.78, trunk=.026, tip=.004, least=.011, sides=(3, 3, 3, 3), balance=.5, rise=.4, smooth=6, fin=.02,
                  spray=8, twig=1.05, twig_width=.012, twig_open=1.1, suckers=(50, .15, .5, .85)),
    'far_oak': dict(stems=2, foot=1., splay=.1, leader=.8, trunk=.19, tip=.009, least=.028, sides=(5, 4, 3, 3), boughs=(8, .32, .7, .6, 1.5), balance=.6, rise=.7, smooth=8,
                    fin=.05, spray=4, twig=1.1, twig_width=.022, twig_open=1.1),
    'far_ash': dict(stems=3, foot=.9, splay=.14, leader=.86, trunk=.15, tip=.009, least=.028, sides=(5, 4, 3, 3), boughs=(7, .35, .7, .5, 2.), balance=.6, rise=1., smooth=8,
                    fin=.05, spray=4, twig=1.1, twig_width=.022, twig_open=1.),
    'far_thicket': dict(stems=6, foot=.6, splay=.25, leader=.78, trunk=.055, tip=.006, least=.022, sides=(3, 3, 3, 3), balance=.5, rise=.45, smooth=6, fin=.05,
                        spray=6, twig=1.1, twig_width=.02, twig_open=1.1, suckers=(40, .12, .4, .85)),
}

SPECIES = {
    # Mature trees over the thicket: bare trunk, visible limbs, separate foliage masses.
    'oak': dict(habit='broadleaf', height=16., width=9.6, base=.28, profile=ROUND, trunk=.25, leader=.72, boughs=(6, .26, .6, .7, 1.), clumps=50, clump=.125, gap=1.,
                flat=.8, shoots=2150, shoot=.36, leaves=4, frond=(5, .34, 1.1, .22), leaf=(.2, .155), droop=.3, level=1., lobes=.2, rise=.45, balance=.3, tip=.012,
                least=.018, sides=(6, 5, 3, 3), fresh=.2, core=(1300, .42, .3, (.5, .9)), dead=(2, .09), ruffle=.45, foliage='leaf_wood', bark='bark_wood', twig_bark='twig_wood', twiglets=6, twig=.9, twig_flat=True, bow=.08),
    'ash': dict(habit='broadleaf', height=16., width=9., base=.32, profile=VASE, trunk=.2, stems=2, splay=.16, leader=.8, boughs=(5, .3, .6, .72, 1.5), clumps=46, clump=.125,
                gap=1., flat=.9, shoots=2150, shoot=.38, leaves=4, frond=(5, .36, .85, .3), leaf=(.2, .125), droop=.45, level=.8, lobes=.22, rise=.9, tip=.012,
                least=.018, sides=(6, 5, 3, 3), fresh=.25, core=(1200, .42, .28, (.5, .9)), dead=(3, .09), foliage='leaf_ash', bark='bark_wood', twig_bark='twig_wood', twiglets=6, twig=.9, twig_flat=True, bow=.08),
    # Black walnut and locust: long pinnate leaves hanging in layers.
    'walnut': dict(habit='broadleaf', height=15., width=10., base=.16, profile=[(0, .55), (.2, .9), (.45, 1), (.7, .85), (.88, .58), (1, .2)], trunk=.24, leader=.75,
                   boughs=(6, .2, .55, .72, .8), clumps=75, clump=.125, gap=.85, flat=.5, shoots=1650, shoot=.5, leaves=4, frond=(7, .62, 1.05, .4), leaf=(.21, .105),
                   droop=.45, level=1., outward=.7, lobes=.18, rise=.6, tip=.012, least=.02, sides=(6, 5, 3, 3), fresh=.3, core=(1500, .42, .28, (.4, .85)), fan=.6,
                   blunt=.35, foliage='leaf_walnut', bark='bark_wood', twig_bark='twig_wood', twiglets=6, twig=.9, twig_flat=True, bow=.08),
    'locust': dict(habit='broadleaf', height=7.5, width=6.2, base=.12, profile=[(0, .6), (.2, .9), (.5, 1), (.75, .82), (1, .3)], trunk=.12, stems=2, splay=.16, leader=.74,
                   clumps=60, clump=.135, gap=.85, flat=.5, shoots=1300, shoot=.34, leaves=4, frond=(7, .4, 1.05, .4), leaf=(.14, .072), droop=.45, level=1., outward=.7,
                   lobes=.2, rise=.6, tip=.008, least=.012, sides=(6, 4, 3, 3), fresh=.3, core=(1500, .28, .19, (.3, .8)), fan=.6, blunt=.35, foliage='leaf_walnut', bark='bark_wood', twig_bark='twig_wood', twiglets=6, twig=.9, twig_flat=True, bow=.08),
    'sparse_ash': dict(habit='broadleaf', height=16., width=11.5, base=.3, profile=[(0, .75), (.12, 1), (.3, .92), (.55, .62), (.8, .45), (1, .22)], trunk=.2, stems=2, splay=.07, leader=.9,
                       boughs=(9, .3, .72, .85, .45), clumps=95, clump=.09, gap=.95, shoots=1900, shoot=.45, leaves=4, frond=(5, .36, .75, .55), leaf=(.145, .068), droop=.6,
                       level=.6, outward=.5, lobes=.25, rise=.35, tip=.008, least=.009, sides=(6, 5, 3, 3), fresh=.4, dead=(9, .09), foliage='leaf_light', bark='bark_wood', twig_bark='twig_wood', twiglets=6, twig=.9, twig_flat=True, bow=.08),
    # Thicket along the fences: box elder, buckthorn and autumn olive, several stems, foliage to the ground.
    'thicket': dict(habit='broadleaf', height=5.8, width=5., base=.02, profile=MOUND, trunk=.07, stems=4, splay=.2, leader=.72, clumps=85, clump=.14, gap=.65, flat=.6,
                    shoots=1100, shoot=.3, leaves=4, frond=(5, .27, .95, .3), leaf=(.122, .088), droop=.4, level=.9, outward=.4, lobes=.22, rise=.8, tip=.006, least=.012,
                    sides=THIN, fresh=.35, core=(2200, .3, .2, (.15, .8)), fan=.7, patch=1.2, foliage='leaf_light', bark='bark'),
    'olive': dict(habit='broadleaf', height=3.4, width=3.5, base=.02, profile=MOUND, trunk=.045, stems=5, splay=.26, leader=.72, clumps=70, clump=.14, gap=.65, flat=.7,
                  shoots=900, shoot=.24, leaves=3, frond=(7, .24, .8, .2), leaf=(.09, .038), droop=.2, level=.5, outward=.4, lobes=.24, rise=.8, tip=.005, least=.009,
                  sides=THIN, fresh=.35, core=(1600, .2, .13, (.15, .8)), foliage='leaf_olive', bark='bark'),
    # The wall of autumn olive and buckthorn along the north-west wood, green to the grass.
    'olive_tall': dict(habit='broadleaf', height=7.5, width=5.6, base=.01, profile=[(0, .82), (.15, .95), (.4, 1), (.65, .9), (.85, .66), (1, .25)], trunk=.08, stems=5,
                       splay=.22, leader=.75, clumps=110, clump=.14, gap=.62, flat=.65, shoots=1500, shoot=.32, leaves=4, frond=(6, .27, .95, .25), leaf=(.098, .076), droop=.3,
                       level=.8, outward=.5, lobes=.2, rise=.8, tip=.006, least=.014, sides=THIN, fresh=.27, patch=2.2, core=(3000, .15, .1, (.15, .8)), foliage='leaf_hedge', bark='bark'),
    'scrub': dict(habit='broadleaf', height=3.1, width=3.3, base=.01, profile=MOUND, trunk=.03, stems=4, splay=.24, leader=.7, clumps=42, clump=.17, gap=.65, flat=.7,
                  shoots=420, shoot=.24, leaves=3, frond=(5, .24, .9, .3), leaf=(.125, .075), droop=.35, level=.8, outward=.4, lobes=.24, rise=.8, tip=.006, least=.011,
                  sides=(3, 3, 3, 3), fresh=.35, core=(900, .28, .19, (.1, .8)), patch=1., foliage='leaf_light', bark='bark'),
    # The same kinds beyond some 30 m.
    'far_oak': dict(habit='broadleaf', height=16., width=9.6, base=.14, profile=ROUND, trunk=.26, leader=.68, boughs=(5, .22, .55, .65, .9), clumps=56, clump=.13, gap=.96,
                    flat=.85, shoots=1020, shoot=.42, leaves=3, frond=(4, .42, 1.1, .22), leaf=(.32, .25), droop=.3, level=1., lobes=.2, rise=.5, tip=.02, least=.045,
                    sides=THIN, fresh=.2, core=(900, .8, .55, (.4, .85)), ruffle=.45, foliage='leaf_wood', bark='bark_dark'),
    'far_ash': dict(habit='broadleaf', height=15.5, width=8.8, base=.14, profile=[(0, .5), (.15, .8), (.4, .95), (.65, 1), (.85, .72), (1, .25)], trunk=.22, leader=.78,
                    boughs=(5, .24, .6, .7, 1.3), clumps=52, clump=.13, gap=.96, flat=.95, shoots=1020, shoot=.42, leaves=3, frond=(4, .44, .85, .3), leaf=(.33, .22), droop=.4,
                    level=.8, lobes=.2, rise=.9, tip=.02, least=.045, sides=THIN, fresh=.25, core=(900, .8, .5, (.4, .85)), foliage='leaf_ash', bark='bark'),
    'far_thicket': dict(habit='broadleaf', height=6.3, width=5.4, base=.02, profile=MOUND, trunk=.08, stems=3, splay=.2, leader=.72, clumps=55, clump=.155, gap=.7, flat=.65,
                        shoots=560, shoot=.38, leaves=3, frond=(4, .36, .95, .3), leaf=(.22, .145), droop=.4, level=.8, outward=.3, lobes=.22, rise=.8, tip=.012, least=.03,
                        sides=(3, 3, 3, 3), fresh=.35, core=(750, .5, .34, (.1, .8)), patch=1.2, foliage='leaf_light', bark='bark'),
    # The lone cottonwood by the east lot: low heavy limbs that carry foliage in tiers.
    'cottonwood_old': dict(habit='broadleaf', height=19., width=24., base=.08, profile=[(0, .66), (.15, .86), (.35, .98), (.55, 1), (.75, .88), (.9, .62), (1, .25)], trunk=.5,
                           leader=.8, boughs=(12, .1, .5, .82, .95), clumps=105, clump=.074, gap=1.02, flat=.85, shoots=3650, shoot=.4, leaves=4, frond=(5, .38, 1.1, .2),
                           leaf=(.245, .215), droop=.4, level=.8, lobes=.2, rise=.35, balance=.25, tip=.012, least=.035, sides=(9, 6, 4, 3), fresh=.2, core=(1700, .55, .4, (.65, .93)), fan=.8,
                           ruffle=.45, twiglets=6, twig=1.3, twig_flat=True, twig_lift=.35, foliage='leaf_wood', bark='bark_cottonwood_old', twig_bark='twig_cottonwood'),
}

for name, wood in WINTER.items():
    SPECIES[name].update(winter=wood, bark='bark_wood' if name in ('far_oak', 'far_ash') else 'bark_thicket',
                         twig_bark='twig_wood' if name in ('far_oak', 'far_ash') else 'twig_thicket')

SPECIES['olive_tall'].update(blade='plain', frond=(8, .27, .95, .25), leaf=(.083, .06))

# Oaks, ashes and locusts that stand near enough for their twigs to show.
NEAR_WINTER = {
    'oak': dict(sides=(5, 4, 3, 3), balance=0.6, smooth=8, fin=0.012, spray=4, twig=1.1, twig_open=1.0, leader=0.8, trunk=0.24, tip=0.0065, least=0.016, boughs=(9, 0.3, 0.72, 0.65, 1.5), rise=0.7, twig_width=0.012),
    'ash': dict(sides=(5, 4, 3, 3), balance=0.6, smooth=8, fin=0.012, spray=4, twig=1.1, twig_open=1.0, stems=2, foot=0.35, splay=0.13, leader=0.85, trunk=0.19, tip=0.0065, least=0.016, boughs=(7, 0.32, 0.7, 0.6, 1.9), rise=0.9, twig_width=0.012),
    'locust': dict(sides=(5, 4, 3, 3), balance=0.6, smooth=8, fin=0.012, spray=5, twig=1.4, twig_open=1.0, stems=3, foot=0.3, splay=0.2, leader=0.82, trunk=0.1, tip=0.004, least=0.011, rise=0.5, twig_width=0.01),
}
for name, wood in NEAR_WINTER.items():
    SPECIES[name].update(winter=wood)

# The same plants where a leaf can be told apart: the crown of the seed with small folded leaflets, more of them, and leaves
# instead of the large blades inside. The number of shoots must stay that of the kind, because it decides the crown. The rows of a
# layout name the kind without _near; components/vegetation/woodland/model.py takes the near one where a camera comes close.
# tight: size of the leaf masses against that of the kind. Small leaves need the wider gaps between them, or the crown looks like haze.
# The sprays are short and level: long drooping ones turn every tree into a willow. With a third less leaf area than the kind,
# light comes through a crown that is seen against the sun, as in the photos.
NEAR = {
    'ash': dict(tight=.82, leaves=8, frond=(6, .28, .85, .12), leaf=(.1, .056), droop=.2, core=(1600, .14, .085, (.4, .9))),
    'oak': dict(tight=.82, leaves=9, frond=(6, .26, 1.1, .08), leaf=(.11, .066), droop=.1, core=(1600, .15, .095, (.4, .9))),
    'far_ash': dict(tight=.82, shoot=.46, leaves=13, frond=(6, .32, .85, .12), leaf=(.105, .06), droop=.2, core=(1600, .15, .09, (.4, .85))),
    'far_oak': dict(tight=.82, shoot=.46, leaves=14, frond=(6, .3, 1.1, .08), leaf=(.115, .068), droop=.1, core=(1600, .16, .1, (.4, .85))),
    'far_thicket': dict(leaves=8, frond=(7, .28, .95, .15), leaf=(.09, .055), droop=.25, core=(1200, .13, .08, (.1, .8)),
                        winter=dict(fin=.012, least=.013, twig_width=.01, trunk=.055)),
    'walnut': dict(tight=.82, leaves=7, frond=(9, .5, 1.05, .25), leaf=(.115, .046), droop=.25, core=(1600, .15, .08, (.4, .85))),
    'locust': dict(tight=.82, leaves=7, frond=(8, .34, 1.05, .25), leaf=(.08, .036), droop=.25, core=(1200, .11, .06, (.3, .8)), winter=dict(fin=.012, least=.011, twig_width=.01)),
    'sparse_ash': dict(leaves=5, frond=(7, .4, .75, .4), leaf=(.1, .042)),
    'cottonwood_old': dict(blade='delta', leaves=8, frond=(6, .34, 1.1, .1), leaf=(.125, .108), droop=.25, core=(1700, .16, .13, (.65, .93))),
    'thicket': dict(leaves=6, frond=(6, .22, .95, .15), leaf=(.078, .049), droop=.25, core=(1600, .11, .07, (.15, .8)), winter=dict(spray=8, twig_width=.006)),
    'scrub': dict(leaves=6, frond=(6, .2, .9, .15), leaf=(.076, .045), droop=.2, core=(600, .1, .06, (.1, .8)), winter=dict(spray=8, twig_width=.008)),
    'olive': dict(leaves=4, frond=(8, .22, .8, .15), leaf=(.074, .03), core=(1000, .09, .045, (.15, .8)),
                  winter=dict(spray=8, twig_width=.01, trunk=.035, suckers=(170, .25, .75, .85))),      # mostly hedges a third of this height
}
for name, own in NEAR.items():
    s = SPECIES[name]
    SPECIES[name+'_near'] = {**s, 'blade': 'plain', **own}
    if 'winter' in s:
        SPECIES[name+'_near']['winter'] = {**s['winter'], **own.get('winter', dict(fin=.012, least=.016, twig_width=.012))}
