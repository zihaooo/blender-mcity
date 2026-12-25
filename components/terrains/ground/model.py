"""Terrains / ground. Dimensions in metres."""

# Ground, islands, gravel and the beds are part of the same constrained triangulation. Material of each:
COVERS = {'grass': 'grass', 'gravel': 'gravel', 'island': 'grass', 'bare_earth': 'bare_earth', 'mulch': 'mulch'}


def cover(label):
    return COVERS[label]
