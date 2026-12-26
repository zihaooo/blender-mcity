"""Shrubs inside the site, and the vines on the perimeter fence. Lengths in metres; see kinds/__init__.py for the fields."""
MATERIALS = {
    'leaf_sapling': ('7f7a60', .3), 'leaf_sapling_new': ('9a8f7a', .32),
    'leaf_withered': ('a07764', .3), 'leaf_withered_new': ('b59a84', .32),
    'leaf_vine': ('728153', .42), 'leaf_vine_new': ('87975a', .45), 'bark_vine': ('6f5c4c', 0), 'twig_vine': ('8c6350', 0),
}

# The dying row beside the road at (90, 336): slim upright stems, half of them with dry red leaves.
SAPLING = dict(habit='broadleaf', height=3., width=1.7, base=.04, profile=[(0, .6), (.12, .8), (.35, .95), (.65, 1), (.85, .8), (1, .35)], trunk=.026, stems=4,
               splay=.16, leader=.96, fork=.3, clumps=110, clump=.15, gap=.6, shoots=1000, shoot=.19, leaves=11, leaf=(.065, .023), droop=.3, level=.5, lobes=.2, rise=1.2, tip=.003,
               fresh=.3, bark='bark', evergreen=True,                # arborvitae: green or browned in November, never bare
               # Wood of the November photos: straight stems and many short side branches. See winter() in growth.py.
               winter=dict(stems=4, foot=.12, splay=.1, leader=.97, trunk=.024, tip=.0025, least=.006, sides=(5, 4, 3, 3), balance=.3, smooth=5, fin=.004,
                           spray=5, twig=.8, twig_width=.006, twig_open=1.2))
ROADSIDE = dict(habit='broadleaf', base=.03, fork=.2, gap=.75, flat=.8, blade='plain', droop=.3, level=.6, back=.8, lobes=.22, rise=1., tip=.0018, twiglets=2, fresh=.3, bark='bark')
SPECIES = {
    'sapling': dict(SAPLING, shoots=2600, foliage='leaf_sapling'),
    'sapling_dry': dict(SAPLING, foliage='leaf_withered'),
    # Shrubs beside the roads, seen from 3 m. They are grown at their true size, so that their leaves are as large as in the photos.
    # Many slender stems with round leaves, loose at the top: buckthorn.
    'buckthorn': dict(ROADSIDE, height=2.3, width=1.4, profile=[(0, .6), (.2, .92), (.45, 1), (.7, .74), (.88, .4), (1, .14)], trunk=.016, stems=9, splay=.2, leader=.96, clumps=110, clump=.12,
                      shoots=1150, shoot=.17, leaves=9, leaf=(.058, .042), lift=.5, foliage='leaf_elm'),
    # Arching grey-green shoots with narrow leaves: autumn olive.
    'silverberry': dict(ROADSIDE, height=1.4, width=1.45, profile=[(0, .7), (.2, .95), (.45, 1), (.7, .8), (.88, .5), (1, .2)], trunk=.013, stems=9, splay=.24, leader=.95, clumps=60, clump=.13,
                        shoots=520, shoot=.22, leaves=13, leaf=(.062, .021), lift=.8, foliage='leaf_olive'),
    # Upright wands with narrow yellow-green leaves: sandbar willow among the reeds.
    'willow_wands': dict(ROADSIDE, height=1.7, width=1.2, profile=[(0, .5), (.3, .8), (.6, 1), (.85, .75), (1, .3)], trunk=.011, stems=10, splay=.2, leader=.97, clumps=60, clump=.12,
                         shoots=700, shoot=.24, leaves=12, leaf=(.088, .015), lift=1.1, droop=.1, foliage='leaf_vine', bark='bark_willow'),
    # Low creepers and saplings that cover the ground up to the curb with broad leaves.
    'bramble': dict(ROADSIDE, height=.7, width=1.45, profile=[(0, .95), (.3, 1), (.6, .86), (.85, .6), (1, .3)], trunk=.007, stems=14, foot=.3, splay=.3, leader=.85, clumps=95, clump=.09,
                    shoots=850, shoot=.13, leaves=8, leaf=(.05, .037), blade='broad', level=.9, lift=.4, foliage='leaf_vine', bark='bark_vine'),
    # A vine that has grown over a dead shrub.
    'tangle': dict(ROADSIDE, height=1.9, width=1.35, profile=[(0, .75), (.25, .95), (.5, 1), (.75, .75), (.9, .45), (1, .15)], trunk=.014, stems=7, splay=.2, leader=.9, clumps=65, clump=.13,
                   shoots=720, shoot=.15, leaves=7, leaf=(.075, .058), blade='broad', droop=.6, level=.4, outward=.5, lift=.2, foliage='leaf_vine', bark='bark_vine'),
    # A vine is grown by ../vine.py, not by growth.py. leaf: length and width of a middle leaf, where the place does not say otherwise.
    # apart: distance between strands in cells of 10 cm. thick: half thickness of the leaves over the rail and in the curtain.
    # loose: how far the leaves turn from hanging straight. shoots: share of the leaves whose stalk or side shoot is drawn.
    # densest: a cell is never filled further than this share.
    'vine': dict(habit='broadleaf', leaf=(.09, .088), fresh=.25, apart=1.9, thick=(.17, .09), loose=.6, shoots=.35, densest=.93,
                 trunk=.013, tip=.0016, sides=(5, 4, 3, 3), twig_width=.005, foliage='leaf_vine', bark='bark_vine', twig_bark='twig_vine'),
}
