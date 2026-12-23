"""Small planted trees in the yard and on the south walk: tree lilacs, hornbeam, elm. Lengths in metres; see kinds/__init__.py for the fields.

Each of these trees is seen from close by, so it has its own outline, read from two photos (views). Plant them with yaw 0.
"""
MATERIALS = {
    'leaf_lilac': ('758451', .42),
    'leaf_lilac_new': ('8f9166', .45),
    'leaf_hornbeam': ('7a8a61', .42),
    'leaf_hornbeam_new': ('989f78', .45),
    'leaf_vetch': ('718349', .38),
    'leaf_vetch_new': ('d6b1c2', .3),
    'leaf_elm': ('7f8e5f', .36),
    'leaf_elm_new': ('a0a577', .4),
    'bark': ('6d6153', 0),
    'stem_vetch': ('7d7052', 0),
    'bark_lilac': ('6f675c', 0),
}

# Japanese tree lilac: one clean stem, a vase of limbs, large folded leaves that hang, and pale seed panicles above them.
LILAC = dict(habit='broadleaf', trunk=.044, tip=.0023, twiglets=4, twig=.45, twig_open=.8, twig_lift=.3, ease=4, sway=.006, fork=1.1, clumps=110, clump=.1, gap=.95, flat=.5, shell=1.8, shoots=540, shoot=.13, carry=.4, sprigs=True,
             leaves=11, leaf=(.092, .054), blade='arched', fold=.6, curl=.55, droop=.95, level=.6, outward=.6, back=.9, pad=.07, inset=.3, lift=.5, rise=1.1, lobes=.07, fresh=.1,
             plumes=100, plume=.2, plume_sprays=15, plume_width=.006, foliage='leaf_lilac', bark='bark_lilac')

SPECIES = {
    # In front of the office door: a low western shoulder and a top that leans north-east.
    'lilac': dict(LILAC, height=3.47, width=2.05, base=.36, leader=.4,
                  mains=[(75, .45, 1.3, 2.9), (200, .4, 1.3, 2.5), (300, .42, 1.35, 2.5), (20, .5, 1.35, 2.9)],
                  views=[(95, [(1.2, -.3, .15), (1.5, -.38, .24), (1.7, -.45, .26), (1.9, -.75, .68), (2.1, -1, 1), (2.6, -.97, 1.08), (2.9, -1.04, 1.06),
                               (3.05, -.55, 1.08), (3.2, -.27, 1.03), (3.38, -.15, .55), (3.5, 0, .48)]),
                         (12, [(1.2, -.1, .2), (1.5, -.2, .36), (1.8, -.48, .6), (2, -.75, .62), (2.5, -.73, .93), (2.75, -.6, .93), (3, -.38, 1.05),
                               (3.2, -.15, 1), (3.35, .1, .9), (3.5, .25, .6)])]),
    # By the garage: five limbs from a low fork, a cone of leaves.
    'lilac_low': dict(LILAC, height=3.8, width=2., base=.2, leader=.18, trunk=.052, shoots=600,
                      mains=[(272, .55, .68, 1.9), (90, .5, .68, 2.1), (215, .3, .68, 3.4), (20, .3, .68, 3.1), (330, .45, .68, 2.5)],
                      views=[(91, [(.8, -.35, .3), (.95, -.7, .4), (1.1, -1, .52), (1.3, -1.05, .82), (1.5, -.92, .98), (1.75, -.98, .9), (2, -.88, .8), (2.2, -.87, .68),
                                   (2.5, -.7, .7), (3, -.73, .52), (3.25, -.7, .45), (3.4, -.5, .25), (3.6, -.48, -.05), (3.76, -.4, -.2)]),
                             (2, [(.8, -.3, .3), (.95, -.42, .4), (1.2, -.56, .5), (1.4, -.62, .58), (1.6, -.73, .72), (1.8, -1.03, .85), (2, -1, .85), (2.1, -.62, .83),
                                  (2.7, -.74, .83), (2.85, -.68, .78), (3, -.62, .43), (3.3, -.68, .4), (3.6, -.6, .27), (3.8, -.4, .1)])]),
    # At the south end of the office: a broad goblet, with suckers up the stem (lilac_suckers).
    'lilac_round': dict(LILAC, height=3.49, width=2., base=.33, leader=.42, gap=.88,
                        mains=[(145, .5, 1.2, 2.7), (325, .5, 1.25, 2.7), (60, .4, 1.3, 2.9), (240, .45, 1.2, 2.8), (200, .15, 1.4, 3.1)],
                        views=[(145, [(1.15, -.25, .3), (1.4, -.25, .7), (1.6, -.35, 1), (1.75, -.45, 1.05), (2, -.77, 1.1), (2.25, -.85, 1.12), (2.5, -.92, 1.07), (2.85, -1.02, .92),
                                      (3.1, -.7, .83), (3.4, -.6, .62), (3.52, -.2, .35)]),
                               (21, [(1.15, -.35, .2), (1.45, -.45, .3), (1.55, -.7, .42), (1.75, -.93, .67), (2, -.78, .8), (2.15, -.92, .87), (2.5, -.84, .92), (3, -.93, .77),
                                     (3.2, -.8, .75), (3.35, -.65, .65), (3.52, -.3, .4)])]),
    'lilac_suckers': dict(LILAC, height=1.4, width=.62, base=.2, profile=[(0, .5), (.4, .9), (.7, 1), (1, .5)], trunk=.007, stems=6, splay=.16, leader=.85, clumps=22, clump=.16,
                          gap=.7, fork=.6, shoots=90, shoot=.09, leaves=8, plumes=0),
    # The middle one: an egg on a straight stem that runs up into the crown.
    'lilac_egg': dict(LILAC, height=3.24, width=2., base=.32, leader=.66,
                      mains=[(291, .5, .95, 2.), (120, .5, 1.2, 2.5), (200, .5, 1.25, 2.6), (20, .55, 1.25, 2.6)],
                      views=[(111, [(1.05, -.4, .08), (1.2, -.55, .18), (1.35, -.45, .33), (1.5, -.63, .73), (1.7, -.88, .8), (2, -.87, .84), (2.3, -.96, .9), (2.6, -.86, .82),
                                    (2.8, -.85, .7), (2.92, -.84, .57), (3, -.45, .35), (3.24, -.4, .3)]),
                             (24, [(1.05, -.35, .07), (1.25, -.48, .25), (1.4, -.63, .4), (1.6, -.9, .65), (1.8, -.83, .88), (2.1, -.95, .97), (2.25, -1.04, .98), (2.5, -.97, .72),
                                   (2.7, -.74, .66), (3, -.66, .65), (3.15, -.47, .38), (3.24, -.4, .3)])]),
    # North of the door: the tallest and most open, with the top to the north.
    'lilac_tall': dict(LILAC, height=4., width=2.05, base=.38, leader=.42, shoots=450, gap=1.15,
                       mains=[(285, .7, 1.4, 2.9), (250, .35, 1.45, 3.1), (85, .35, 1.6, 3.6), (30, .55, 1.5, 2.8), (170, .4, 1.55, 3.), (75, .35, 2.2, 3.85)], notches=[(99, -.28, .07, 3.35)],
                       views=[(99, [(1.4, -.3, .05), (1.6, -.35, .27), (1.8, -.42, .48), (2, -.88, .63), (2.25, -1, .82), (2.5, -.97, .9), (2.75, -1.17, .7), (3.2, -1.13, .68),
                                    (3.3, -.8, .67), (3.55, -.62, .57), (3.65, -.25, .58), (3.8, 0, .6), (4, .1, .5), (4.06, .18, .44)]),
                              (23, [(1.4, -.2, .1), (1.6, -.32, .1), (1.75, -.65, .26), (2, -.86, .68), (2.3, -1.05, .72), (2.5, -.86, .9), (2.75, -.77, .82), (3, -.98, 1), (3.25, -1.05, .75),
                                    (3.5, -.72, .68), (3.6, -.42, .45), (3.8, -.12, .45), (4, 0, .36), (4.06, .05, .3)])]),
    # Beside the bus shelter: older, with a stepped spire.
    'lilac_street': dict(LILAC, height=4.8, width=2.35, base=.36, leader=.8, trunk=.058, clumps=150, clump=.095, shoots=720, leaves=9, leaf=(.125, .07), fold=.5,
                         mains=[(12, .85, 1.6, 2.6), (195, .7, 1.9, 3.2), (300, .85, 1.8, 2.9), (110, .6, 1.9, 3.4), (30, .5, 2.3, 4.3)], notches=[(-168, -.72, .08, 4.3)],
                         views=[(-168, [(1.6, -.5, .45), (1.75, -.9, .65), (2, -1.2, .7), (2.15, -1.25, .95), (2.5, -1.23, .87), (2.75, -1.17, .98), (3, -1.1, 1), (3.4, -1.08, 1.15), (3.6, -1.05, .9),
                                        (4, -1.18, .78), (4.25, -1.1, .55), (4.4, -1.05, .5), (4.5, -.6, .5), (4.7, -.58, .23), (4.85, -.58, 0)]),
                                (121, [(1.6, -.4, .35), (2, -.9, .85), (2.5, -1, .95), (3, -1.28, .95), (3.2, -1.28, .95), (3.4, -.93, .93), (3.65, -.68, .83), (4, -.78, .87), (4.25, -.72, .82),
                                       (4.4, -.54, .52), (4.6, -.25, .42), (4.85, -.1, .15)])]),
    # Hornbeam on the south walk: leaves to the ground, with a narrow ragged top.
    'hornbeam': dict(habit='broadleaf', height=3.25, width=2.3, base=.08, trunk=.045, tip=.0032, leader=.12,
                     mains=[(120, .1, .1, 2.8), (20, .5, .15, 2.4), (200, .55, .2, 2.), (300, .6, .15, 1.8), (75, .7, .15, 1.7), (250, .3, .2, 2.6), (160, .75, .12, 1.4), (340, .75, .15, 1.3)],
                     clumps=170, clump=.09, gap=.88, flat=.7, shell=1.6, shoots=1250, shoot=.12, sprigs=True, leaves=15, leaf=(.078, .046), blade='plain', fold=.4, curl=.35,
                     droop=.6, level=.9, outward=.3, back=.9, pad=.05, inset=.45, lobes=.1, notches=[(-148, -.13, .09, 2.85), (150, .08, .06, 2.75)], rise=1., fresh=.2, foliage='leaf_hornbeam', bark='bark',
                     views=[(-148, [(.1, -.35, .25), (.3, -.45, .35), (.45, -.6, .55), (.6, -1.15, .75), (.75, -1.18, .88), (1, -1.18, 1.02), (1.25, -1.15, 1), (1.75, -1.08, .95), (2, -1, .8),
                                    (2.15, -.7, .55), (2.3, -.55, .32), (2.75, -.56, .2), (2.85, -.4, .2), (3, -.36, .18), (3.1, -.35, .03), (3.25, -.33, -.2)]),
                            (150, [(.1, -.35, .35), (.3, -.5, .5), (.45, -.8, .7), (.65, -1.08, .84), (.9, -1.02, 1.07), (1.25, -1.15, 1.04), (1.5, -1.15, .95), (1.8, -.93, .88), (2, -.82, .62),
                                   (2.15, -.62, .48), (2.3, -.65, .35), (2.5, -.66, .36), (2.7, -.57, .37), (2.85, -.4, .35), (3, -.3, .25), (3.1, -.3, 0), (3.25, -.27, -.17)])]),
    # A small elm in the tall grass by the railway road: many stems, small leaves on long loose shoots.
    'elm': dict(habit='broadleaf', height=3.4, width=2.3, base=.15, trunk=.045, tip=.003, leader=.08,
                mains=[(59, .75, .1, 3.2), (30, .3, .1, 3.), (100, .5, .1, 2.6), (239, .55, .1, 2.2), (324, .5, .1, 2.5), (150, .55, .1, 2.3), (0, .2, .1, 1.8)],
                clumps=150, clump=.09, gap=.85, flat=.7, shell=.6, shoots=1250, shoot=.2, sprigs=True, leaves=20, leaf=(.055, .03), blade='plain', fold=.3, curl=.2,
                droop=.4, level=1., back=.7, lift=0., pad=.1, inset=.4, lobes=.2, notches=[(59, .42, .1, 3.02), (-36, .28, .08, 2.75)], rise=.9, fresh=.25, foliage='leaf_elm', bark='bark',
                views=[(59, [(.0, -.6, .4), (.6, -.8, .55), (.8, -.73, .57), (1, -.82, .5), (1.2, -.8, .73), (1.5, -.83, .88), (1.7, -.92, .9), (1.95, -.78, .95), (2.1, -.75, 1.2),
                             (2.3, -.95, 1.3), (2.45, -1, 1.42), (2.6, -.73, 1.45), (2.72, -.45, 1.17), (3, -.35, 1.15), (3.1, .03, 1), (3.35, .13, .8), (3.5, .5, .73)]),
                       (-36, [(.0, -.6, .55), (1, -.85, .6), (1.5, -.9, .8), (1.75, -.83, .8), (2, -.83, .65), (2.2, -.9, .95), (2.5, -.8, 1), (2.65, -.75, .95), (2.75, -.72, .65),
                              (2.95, -.62, .6), (3.05, -.5, .3), (3.2, -.3, .1), (3.5, -.25, .05)])]),
    # Crown vetch: low flowering mounds around some of the stems.
    'vetch': dict(habit='broadleaf', height=.5, width=1.6, base=.08, profile=[(0, .95), (.4, 1), (.75, .8), (1, .3)], trunk=.004, tip=.0018, stems=9, splay=.3, leader=.7, clumps=90, clump=.08, gap=.6, shell=.8,
                  shoots=430, shoot=.09, leaves=18, leaf=(.036, .019), blade='plain', droop=.1, level=.8, back=.8, lobes=.12, rise=.3, fork=.2, plumes=230, plume=.036, plume_sprays=4, plume_width=.036, plume_side=0., plume_mix=.5, foliage='leaf_vetch', bark='stem_vetch',
                  bare=False, least=.0026),
}
