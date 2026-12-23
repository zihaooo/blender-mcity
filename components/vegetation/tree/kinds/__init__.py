"""Kinds of tree seen in the July photos, at the size each model is grown. Lengths in metres.

MATERIALS: display sRGB of a blade in diffuse light, and the share of light that passes through it.
SPECIES: base, fork and leader are fractions of the height. profile gives the crown radius against the
height within the crown. leaf is length and width. leaves counts the blades of each shoot.
"""
from components.vegetation.tree.kinds import conifer, shrub, street, woodland, yard

MATERIALS = {**yard.MATERIALS, **street.MATERIALS, **conifer.MATERIALS, **woodland.MATERIALS, **shrub.MATERIALS}
SPECIES = {**yard.SPECIES, **street.SPECIES, **conifer.SPECIES, **woodland.SPECIES, **shrub.SPECIES}
