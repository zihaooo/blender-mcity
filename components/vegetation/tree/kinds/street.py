"""River birches, cottonwoods and willows inside the site. Lengths in metres; see kinds/__init__.py for the fields."""
MATERIALS = {
    'leaf_birch': ('84945f', .4),
    'leaf_birch_new': ('9fac74', .42),
    'leaf_cottonwood': ('758363', .46),
    'leaf_cottonwood_new': ('919c86', .48),
    'leaf_willow': ('798961', .4),
    'leaf_willow_new': ('96a383', .42),
    'leaf_undergrowth': ('596c4e', .3),
    'leaf_undergrowth_new': ('81917a', .35),
    'bark_birch': ('a48b78', 0),
    'twig_birch': ('876b5d', 0),
    'bark_cottonwood': ('a69c8d', 0),
    'bark_willow': ('84786a', 0),
}

SPECIES = {
    # The river birch at MAP (64.6, 94.8): a straight leader, arching limbs, fine leaves on hanging sprays. Local +x = east.
    # Its longest limbs were measured in three photos.
    'birch': dict(habit='broadleaf', height=6.9, width=4.4, base=.07, trunk=.075, leader=.95, sway=.02, least=.0032,
                  profile=[(0, .2), (.1, .24), (.17, .55), (.24, .98), (.32, .88), (.41, .72), (.54, .95), (.7, 1), (.84, .95), (.93, .7), (1, .25)],
                  limbs=dict(n=26, pitch=(.12, 1.), arch=.14, uneven=.55, spray=.3, narrowest=.15, flat=.6, sag=.35, bare=.16, fill=1.15, low=1.3,
                             tips=[(-.7, -.4, 6.9, 4.6, .03), (.5, 2.2, 6.1, 3.7, .06), (1.2, -2.2, 5.9, 3.4, .06), (-2.1, .1, 5.2, 3.4, .08), (2.15, .3, 5.8, 3.4, .08),
                                   (-2.3, -.5, 4.4, 2.7, .1), (1.65, -1.9, 4.5, 2.7, .1), (2.1, .4, 4.2, 2.6, .1), (-.7, 2.2, 3.7, 2.3, .1),
                                   (-.5, 2.2, 2.4, 1.5, .15), (2.25, 1.3, 2.2, 1.4, .15), (.3, -2., 3., 1.8, .12)]),
                  shoots=1650, shoot=.32, leaves=15, leaf=(.08, .05), blade='plain', droop=.75, level=.5, hang=.5, lift=.05, lobes=.2,
                  rise=.2, balance=.25, tip=.003, fresh=.3, foliage='leaf_birch', bark='bark_birch', twig_bark='twig_birch'),
    # The birch at MAP (36.6, 94.7), local +x = east. Its main limbs were measured in up to five photos each.
    'birch_low': dict(habit='broadleaf', height=5., width=3.83, base=.2, trunk=.075, leader=.84, lean=.07, bend=2.4, sway=.015, least=.0032,
                      profile=[(0, .85), (.12, 1), (.3, .85), (.5, .55), (.75, .3), (1, .1)],
                      limbs=dict(n=12, pitch=(.1, .8), arch=.12, uneven=.4, spray=.28, narrowest=.15, flat=.55, sag=.4, bare=.18, fill=1.4, low=1.3, crest=.08,
                                 tips=[(1.31, 2.36, 4.5, 1.3, .06), (1.89, -.29, 4.95, 1.4, .06), (-.42, .36, 3.75, 1.9, .05), (-1.57, -.27, 3.35, 1.4, .1),
                                       (1.79, 1.28, 1.2, 1.25, .2), (-1.6, .25, 1.45, 1.2, .2), (1.8, 1.02, 2.75, 1.4, .12),
                                       (1.7, 1.05, 1.9, 1.3, .15)]),
                      shoots=1250, shoot=.32, leaves=15, leaf=(.08, .05), blade='plain', droop=.75, level=.5, hang=.5, lift=.05, lobes=.2,
                      rise=.2, balance=.25, tip=.003, fresh=.3, foliage='leaf_birch', bark='bark_birch', twig_bark='twig_birch'),
    # Cottonwood saplings: a pointed leader, upright limbs and large shiny leaves down to the grass.
    'cottonwood': dict(habit='broadleaf', height=6.8, width=4.2, base=.03, trunk=.07, stems=3, splay=.13, leader=.96, least=.0032,
                       profile=[(0, .82), (.12, 1), (.32, .92), (.55, .7), (.78, .46), (.93, .24), (1, .06)],
                       limbs=dict(n=46, pitch=(.25, 1.05), arch=-.08, uneven=.4, spray=.34, narrowest=.22, flat=.9, bare=.02, fill=1.45, low=1.2, crest=.2),
                       shoots=2250, shoot=.32, leaves=12, leaf=(.108, .098), blade='delta', droop=.8, level=.25, lift=.4, lobes=.25,
                       rise=.4, balance=.25, tip=.003, fresh=.4, foliage='leaf_cottonwood', bark='bark_cottonwood'),
    'cottonwood_slim': dict(habit='broadleaf', height=8.3, width=3.2, base=.05, trunk=.07, leader=.97, least=.0032,
                            profile=[(0, .8), (.15, 1), (.4, .9), (.6, .74), (.8, .5), (.93, .26), (1, .04)],
                            limbs=dict(n=44, pitch=(.45, 1.1), arch=-.08, uneven=.4, spray=.34, narrowest=.18, flat=.9, bare=.1, fill=1.45, crest=.2),
                            shoots=1900, shoot=.32, leaves=12, leaf=(.108, .098), blade='delta', droop=.8, level=.25, lift=.4, lobes=.25,
                            rise=.4, balance=.25, tip=.003, fresh=.4, foliage='leaf_cottonwood', bark='bark_cottonwood'),
    # The tall cottonwood behind the east fence: an even oval crown with two tops.
    'cottonwood_oval': dict(habit='broadleaf', height=11.4, width=5., base=.1, profile=[(0, .5), (.15, .85), (.4, 1), (.65, .95), (.85, .68), (1, .2)],
                            trunk=.12, stems=2, splay=.1, leader=.95, clumps=80, clump=.13, gap=.85, shoots=2100, shoot=.36, leaves=9, leaf=(.15, .13),
                            blade='delta', droop=.6, level=.35, lobes=.16, rise=1.3, tip=.004, least=.006, fresh=.35, foliage='leaf_cottonwood', bark='bark'),
    # Willow thicket in the wet ground of the town block: several stems, narrow leaves on hanging shoots, foliage to the ground.
    'willow': dict(habit='broadleaf', height=6., width=4.4, base=.03, trunk=.04, stems=5, splay=.25, leader=.93, least=.004,
                   profile=[(0, .8), (.15, .95), (.4, 1), (.7, .92), (.88, .66), (1, .3)],
                   limbs=dict(n=60, pitch=(.4, 1.2), arch=-.03, uneven=.5, spray=.2, widest=.36, flat=.9, sag=.15, bare=.12, fill=1.1, low=1.2),
                   shoots=2400, shoot=.36, leaves=14, leaf=(.11, .034), blade='plain', droop=.9, level=.35, hang=.7, lift=.35, lobes=.2,
                   rise=.2, balance=.25, tip=.003, twiglets=2, twig_open=.6, fresh=.4, foliage='leaf_willow', bark='bark_willow'),
    # Low twiggy bush at the foot of the birches and beside the town block.
    'undergrowth': dict(habit='broadleaf', height=.8, width=1.5, base=.02, trunk=.012, stems=7, splay=.3, leader=.85, profile=[(0, .8), (.3, 1), (.65, .85), (1, .4)],
                        clumps=60, clump=.14, gap=.6, shoots=420, shoot=.14, leaves=11, leaf=(.05, .024), blade='plain', droop=.2, level=.6,
                        lift=.5, lobes=.2, rise=.8, tip=.002, fresh=.1, foliage='leaf_undergrowth', bark='bark',
                        winter=dict(stems=14, foot=.3, trunk=.008, tip=.0015, least=.004, sides=(4, 3, 3, 3), balance=.6, smooth=6, fin=.003, spray=7, twig=1., twig_width=.005, twig_open=1.1, suckers=(50, .3, .8, .9))),
}
