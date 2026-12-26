"""Spruces and the Scots pines. Lengths in metres; see kinds/__init__.py and growth.conifer for the fields."""
MATERIALS = {
    'needle_blue': ('64706f', .3),
    'needle_blue_new': ('85918d', .3),
    'needle_pale': ('677373', .3),
    'needle_pale_new': ('869290', .3),
    'needle_grey': ('6d7974', .3),
    'needle_grey_new': ('8e9c95', .3),
    'needle_green': ('575e46', .3),
    'needle_green_new': ('6d7557', .3),
    'needle_norway': ('76825c', .3),
    'needle_norway_new': ('919f6d', .3),
    'needle_yellow': ('7c865a', .3),
    'needle_yellow_new': ('949e69', .3),
    'needle_olive': ('6a7266', .3),
    'needle_olive_new': ('838c81', .3),
    'needle_dull': ('6d7164', .3),
    'needle_dull_new': ('7e8574', .3),
    'needle_ash': ('595f53', .3),
    'needle_ash_new': ('6d7464', .3),
    'needle_pine': ('637165', .3),
    'needle_pine_new': ('7b8a7d', .3),
    'bark_pine': ('7d5f4a', 0),
    'bark_spruce': ('6a5b4d', 0),
}

# Spruces planted on the lawns. Most of them have a character of their own and are used once.
LAWN = dict(habit='conifer', whorl=6, between=4, side=.08, fan=.5, span=.7, bare=.07, pitch_shoot=.027, shoot=.13, needle=.042, least=.003, bark='bark_spruce')
BLUE = dict(LAWN, pitch=(-.06, .04, .3, .85), bend=(.14, .16, .2), perk=.05, roll=.22, lift=.2, fresh=.45, foliage='needle_blue')
GREEN = dict(LAWN, pitch=(.02, .1, .35, .85), bend=(-.2, -.1, .1), perk=.02, roll=.3, hang=.12, lift=.08, fresh=.35, foliage='needle_green')

PINE = dict(habit='conifer', side=.13, fan=.5, span=1.1, bare=.22, pitch_shoot=.05, shoot=.2, needle=.1, roll=.6, perk=.25, lift=.45, wild=.3, leader=.1, fresh=.3, least=.004,
            stout=.012, twig_wood=.6, foliage='needle_pine', bark='bark_pine')

SPECIES = {
    # B2 and B4: even cones of thin level shelves.
    'blue_spruce': dict(BLUE, height=6.15, width=3.6, pitch_shoot=.03, base=.05, trunk=.085, tier=.33, whorl=7, between=3, rough=.3, uneven=.25, lobes=.1, leader=.3,
                        profile=[(0, .8), (.1, 1), (.3, .84), (.5, .6), (.7, .35), (.85, .16), (1, .02)]),
    # The one with long limbs down to the lawn and a slim top.
    'blue_spruce_wide': dict(BLUE, height=5.45, width=3.35, shoot=.12, needle=.034, pitch_shoot=.024, base=.04, trunk=.085, tier=.33, whorl=8, between=4, rough=.22, uneven=.2, lobes=.1,
                             leader=.3, profile=[(0, .62), (.08, .9), (.18, .98), (.36, .86), (.45, .74), (.55, .57), (.64, .45), (.73, .33), (.82, .22), (.91, .1), (1, .01)]),
    # B1: a dense lower half, a gap in the tiers, then a slimmer cone.
    'blue_spruce_tiered': dict(BLUE, height=6.45, width=3.45, base=.03, trunk=.09, tier=.34, whorl=8, between=1.2, rough=.12, uneven=.12, lobes=.06, leader=.3, roll=.15,
                               pitch_shoot=.045, shoot=.145, needle=.05,
                               gaps=[(.55, .6)], profile=[(0, .94), (.1, 1), (.3, .9), (.54, .74), (.6, .52), (.75, .36), (.88, .15), (1, .02)]),
    # B3: single long limbs that rise towards their tips.
    'blue_spruce_open': dict(BLUE, height=6.3, width=3.9, base=.04, trunk=.085, tier=.4, between=2.5, rough=.45, uneven=.35, lobes=.25, leader=.35, missing=.12, stretch=1.42,
                             pitch=(.02, .15, .45, .9), bend=(.3, .3, .1), roll=.4, foliage='needle_pale',
                             profile=[(0, .85), (.12, 1), (.3, .84), (.45, .7), (.56, .45), (.75, .27), (.9, .1), (1, .02)]),
    # E1: wide level tiers, a second top and a bare leader.
    'spruce': dict(GREEN, height=6.7, width=5., base=.03, trunk=.1, tier=.4, whorl=8, between=3, side=.12, span=1., pitch_shoot=.045, shoot=.17, needle=.055,
                   rough=.4, uneven=.4, lobes=.12, missing=.08, leader=.6, stretch=1.35, pitch_leader=.12, arms=[(.6, 140, .85, .75, .7, 1.)], foliage='needle_olive',
                   profile=[(0, .9), (.12, 1), (.3, .9), (.42, .74), (.58, .46), (.73, .27), (.87, .11), (1, .02)]),
    # N1: separate shelves with sagging tips above a clear trunk; the lowest twigs are bare.
    'spruce_shelf': dict(GREEN, height=5.35, width=2.8, base=.09, trunk=.09, tier=.4, whorl=8, between=1.5, rough=.25, uneven=.3, lobes=.12, leader=.1, stretch=1.35,
                         pitch=(-.15, .12, .3, .8), bend=(-.25, -.3, -.1), roll=.25, hang=.3, dead=.14, alive=.05,
                         profile=[(0, .75), (.12, 1), (.35, .92), (.55, .7), (.75, .44), (.9, .26), (1, .1)]),
    # N2: a thin spire over broad soft shoulders.
    'spruce_broad': dict(GREEN, height=4.6, width=3.4, base=.07, trunk=.075, tier=.31, between=4.5, rough=.25, uneven=.2, lobes=.06, leader=.35, roll=.45, stretch=1.3,
                         pitch=(-.02, .2, .4, .9), bend=(-.1, .05, .1), foliage='needle_norway', fresh=.25,
                         profile=[(0, .88), (.12, 1), (.3, .95), (.45, .74), (.56, .48), (.65, .24), (.75, .15), (.88, .1), (1, .02)]),
    # N3: slim and thin of foliage, bare below.
    'spruce_thin': dict(BLUE, height=5.5, width=2.9, base=.1, trunk=.08, tier=.33, between=3.5, rough=.4, uneven=.35, lobes=.15, leader=.3, missing=.1, stretch=1.45,
                        pitch=(-.25, .05, .3, .85), bend=(-.2, .05, .15), dead=.42, alive=.12, foliage='needle_grey',
                        profile=[(0, .85), (.12, 1), (.3, .82), (.45, .6), (.6, .42), (.8, .2), (.9, .1), (1, .02)]),
    # N4: a slim top and wide curtains of hanging branchlets below.
    'spruce_curtain': dict(GREEN, height=6.15, width=3.8, base=.05, trunk=.085, tier=.38, between=3.5, rough=.45, uneven=.3, lobes=.2, leader=.4, stretch=1.35,
                           pitch=(-.1, .12, .4, .9), bend=(-.1, .1, .2), hang=.45, foliage='needle_norway', fresh=.15,
                           profile=[(0, .92), (.1, 1), (.3, .9), (.45, .74), (.58, .48), (.7, .29), (.8, .18), (.92, .07), (1, .02)]),
    # N5: broad and yellow-green, with a small spire.
    'spruce_yellow': dict(GREEN, height=4.75, width=3.7, pitch_shoot=.03, base=.03, trunk=.075, tier=.33, between=3.5, rough=.3, uneven=.2, lobes=.08, leader=.25, roll=.35, stretch=1.3,
                          pitch=(-.05, .12, .3, .8), bend=(0, .05, .1), hang=.3, foliage='needle_yellow', fresh=.4,
                          profile=[(0, .88), (.15, 1), (.4, .92), (.57, .68), (.66, .38), (.73, .18), (.88, .14), (1, .02)]),
    # E2: topped, wide and flat, in level layers.
    'spruce_flat': dict(GREEN, height=3.65, width=5.3, base=.04, trunk=.1, tier=.42, whorl=13, between=4, side=.09, span=1.1, pitch_shoot=.029, shoot=.125, needle=.034,
                        rough=.2, uneven=.2, lobes=.1, leader=.05, stretch=1.1, top=.94, roll=.28, hang=.45, lift=.08, pitch=(0, .06, .12, .25), bend=(-.15, -.05, .15), foliage='needle_olive',
                        profile=[(0, .9), (.2, .97), (.4, .9), (.52, .8), (.68, .68), (.82, .56), (.93, .42), (1, .25)]),
    # E3: the leader is broken; limbs took over and the rest hangs.
    'spruce_broken': dict(GREEN, height=3.6, width=2.8, base=.04, top=.86, trunk=.07, tier=.28, between=4, rough=.45, uneven=.3, lobes=.2, leader=.03, shoot=.11, needle=.034, stretch=1.25,
                          pitch=(-.1, -.2, -.1, .1), bend=(-.4, -.8, -.4), hang=.7, foliage='needle_dull', fresh=.2,
                          arms=[(.76, 223, .8, .5, .6, 1.3), (.78, 210, .55, .6, .7, 1.3), (.77, 43, .55, .6, .6, 1.5), (.8, 25, .4, .9, .4, 1.5), (.77, 60, .85, .15, -.2, 1.2),
                                (.8, 130, .4, .9, .1, 1.5), (.8, 300, .45, .8, 0, 1.5), (.75, 250, .5, .2, -.3, 1.4)],
                          profile=[(0, .95), (.15, 1), (.4, .8), (.6, .58), (.75, .4), (1, .25)]),
    # Tall Norway spruces behind the service yard: rising limbs with hanging branchlets.
    'spruce_tall': dict(GREEN, height=20., width=9.5, base=.08, trunk=.22, tier=1.05, whorl=7, between=1.2, side=.3, fan=.42, span=1.8, pitch_shoot=.09, shoot=.4, needle=.115,
                        rough=.4, uneven=.35, lobes=.2, leader=1., pitch_leader=.06, stretch=1.2, pitch=(-.3, -.1, .15, .6), bend=(.35, .4, .35), hang=.7, twig_wood=9, least=.012,
                        stout=.007, fresh=.15, dead=.25, alive=.4, foliage='needle_green', profile=[(0, .85), (.12, 1), (.35, .88), (.55, .7), (.75, .43), (.88, .19), (.96, .06), (1, .01)]),
    # Greyer white and blue spruces of the same rows.
    'spruce_tall_grey': dict(GREEN, height=17.5, width=7.5, base=.08, trunk=.18, tier=.68, between=3, side=.27, fan=.5, span=1.3, pitch_shoot=.09, shoot=.38, needle=.13,
                             rough=.35, uneven=.25, lobes=.2, leader=.8, pitch_leader=.06, stretch=1.2, pitch=(-.25, -.05, .2, .7), bend=(.05, .15, .25), hang=.25, twig_wood=9, least=.012,
                             stout=.007, fresh=.3, dead=.35, alive=.4, foliage='needle_ash', profile=[(0, .85), (.12, 1), (.35, .84), (.55, .64), (.75, .37), (.88, .16), (.96, .05), (1, .01)]),
    # The lone spruces by the water tower.
    'spruce_open': dict(GREEN, height=8.9, width=5.2, base=.05, trunk=.12, tier=.48, between=2.5, side=.13, span=.9, pitch_shoot=.045, shoot=.19, needle=.06,
                        rough=.35, uneven=.3, lobes=.15, leader=.45, stretch=1.3, pitch=(-.15, .02, .3, .85), bend=(0, .1, .2), hang=.3, twig_wood=.6, foliage='needle_green',
                        profile=[(0, .9), (.1, 1), (.3, .84), (.5, .62), (.7, .38), (.87, .16), (1, .02)]),
    # A lone pine with a clear stem and a flat crown of a few wide plates.
    'scots_pine': dict(PINE, height=7., width=6.6, base=.36, trunk=.14, tip=.03, tier=.6, whorl=6, between=2, top=.88, rough=.45, uneven=.3, lobes=.25, missing=.1, stretch=1.25,
                       pitch=(-.15, 0, .02, .1), bend=(.15, .25, .3), profile=[(0, .7), (.2, 1), (.4, .72), (.6, .95), (.8, .8), (1, .5)]),
    # Pines at the edge of the wood: soft heads of foliage on rising limbs.
    'scots_pine_full': dict(PINE, height=9.5, width=5.4, base=.12, trunk=.13, tier=.6, whorl=5, between=3, rough=.45, uneven=.3, lobes=.25, missing=.1, stretch=1.25,
                            top=.95, pitch=(-.1, .1, .35, .6), bend=(.3, .4, .4), profile=[(0, .8), (.15, 1), (.4, .9), (.62, .66), (.8, .38), (1, .1)]),
    # Pines of a closed stand: a long bare trunk and a deep, ragged crown.
    'scots_pine_tall': dict(PINE, height=13., width=4.8, base=.34, trunk=.13, tip=.03, tier=.62, whorl=5, between=2, top=.93, rough=.5, uneven=.4, lobes=.3, missing=.18, stretch=1.25,
                            pitch=(-.12, .02, .15, .35), bend=(.2, .3, .35), profile=[(0, .55), (.12, .95), (.35, 1), (.6, .86), (.82, .6), (1, .16)]),
}
