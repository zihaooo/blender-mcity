"""Shrubs inside the site. Lengths in metres; see kinds/__init__.py for the fields."""
MATERIALS = {
    'leaf_sapling': ('737550', .3), 'leaf_sapling_new': ('8c8a65', .32),
    'leaf_withered': ('8e5645', .3), 'leaf_withered_new': ('a3715e', .32),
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
}
