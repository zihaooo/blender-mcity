"""Terrains / ground. Dimensions in metres."""



def cover(label):
    # Ground, islands and gravel are part of the same constrained triangulation.
    return {'grass':'grass','gravel':'gravel','island':'grass'}[label]
