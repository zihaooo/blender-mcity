"""Shrubs inside the site, and the vines on the perimeter fence. Lengths in metres; see kinds/__init__.py for the fields."""
MATERIALS = {
    'leaf_sapling': ('7f7a60', .3), 'leaf_sapling_new': ('9a8f7a', .32),
    'leaf_withered': ('a07764', .3), 'leaf_withered_new': ('b59a84', .32),
    'leaf_vine': ('728153', .42), 'leaf_vine_new': ('87975a', .45), 'bark_vine': ('6f5c4c', 0), 'twig_vine': ('8c6350', 0),
}

# The dying row beside the road at (90, 336): slim upright stems, half of them with dry red leaves.
SAPLING = dict(habit='broadleaf', height=3., width=1.7, base=.04, profile=[(0, .8), (.12, 1), (.4, .92), (.7, .7), (.9, .4), (1, .1)], trunk=.02, stems=5,
               splay=.16, leader=.96, fork=.3, clumps=60, clump=.17, gap=.7, shoots=850, shoot=.2, leaves=10, leaf=(.08, .024), droop=.3, level=.6, lobes=.2, rise=1.2, tip=.003,
               fresh=.3, bark='bark', evergreen=True,                # arborvitae: green or browned in November, never bare
               # Wood of the November photos: straight stems and many short side branches. See winter() in growth.py.
               winter=dict(stems=4, foot=.12, splay=.1, leader=.97, trunk=.024, tip=.0025, least=.006, sides=(5, 4, 3, 3), balance=.3, smooth=5, fin=.004,
                           spray=5, twig=.8, twig_width=.006, twig_open=1.2))
SPECIES = {
    'sapling': dict(SAPLING, shoots=1200, foliage='leaf_sapling'),
    'sapling_dry': dict(SAPLING, foliage='leaf_withered'),
    # A vine is grown by ../vine.py, not by growth.py. leaf: length and width of a middle leaf, where the place does not say otherwise.
    # apart: distance between strands in cells of 10 cm. thick: half thickness of the leaves over the rail and in the curtain.
    # loose: how far the leaves turn from hanging straight. shoots: share of the leaves whose stalk or side shoot is drawn.
    # densest: a cell is never filled further than this share.
    'vine': dict(habit='broadleaf', leaf=(.09, .088), fresh=.25, apart=1.9, thick=(.17, .09), loose=.6, shoots=.35, densest=.93,
                 trunk=.013, tip=.0016, sides=(5, 4, 3, 3), twig_width=.005, foliage='leaf_vine', bark='bark_vine', twig_bark='twig_vine'),
}
