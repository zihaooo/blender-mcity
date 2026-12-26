"""Kinds of tree seen in the July photos, at the size each model is grown. Lengths in metres.

MATERIALS: display sRGB of a blade in diffuse light, and the share of light that passes through it.
VARIATION: how much the colour varies within a plant, by the start of the material's name, longer names on top of shorter ones.
The strengths are explained in components/vegetation/plant_colour.py. Together they give about the spread of hue in the July photos.
YELLOWED is the colour of the few dry leaves, as factors on the leaf's own colour. How plants of a kind differ from each other
stands in layout/fitted/plant_tint.json.
SPECIES: base, fork and leader are fractions of the height. profile gives the crown radius against the
height within the crown. leaf is length and width. leaves counts the blades of each shoot.
"""
import numpy as np

from components.vegetation.tree.kinds import conifer, shrub, street, woodland, yard

MATERIALS = {**yard.MATERIALS, **street.MATERIALS, **conifer.MATERIALS, **woodland.MATERIALS, **shrub.MATERIALS}
VARIATION = {
    'leaf_': dict(each=.15, each_hue=.18, patch=.18, patch_hue=.21, patch_size=1.3, most_green=.18, under=.3, dry=.045, patch_dry=1.),
    'leaf_cottonwood': dict(under=.6), 'leaf_willow': dict(under=.6), 'leaf_olive': dict(under=.6),
    'leaf_lilac': dict(dry=0., most_yellow=.1),         # the photos of the lilacs show no tan leaves
    'leaf_vine': dict(dry=0., most_yellow=.1),          # nor do those of the vines
    'leaf_light': dict(dry=.075), 'leaf_undergrowth': dict(dry=.075), 'leaf_withered': dict(dry=.105), 'leaf_sapling': dict(dry=.105),
    'needle_': dict(each=.12, each_hue=.15, patch=.18, patch_hue=.15, patch_size=1.3, most_green=.18, dry=.015, patch_dry=1.),
}
YELLOWED = 1.55, 1.12, 1.
SPECIES = {**yard.SPECIES, **street.SPECIES, **conifer.SPECIES, **woodland.SPECIES, **shrub.SPECIES}
SHARP = .0067    # a leaf that is longer than this share of its distance, about 8 pixels of a photo, shows its shape


def seen_near(row, paths):
    """The row with the near kind of its plant, where a camera came so close that the large leaves of the kind would show."""
    kind, _, x, y, _, width, _ = row
    if kind+'_near' not in SPECIES:
        return row
    s = SPECIES[kind]
    distance = max(np.hypot(*(paths-(x, y)).T).min()-width/2, .1)
    return [kind+'_near', *row[1:]] if s['leaf'][0]*width/s['width'] > SHARP*distance else row
