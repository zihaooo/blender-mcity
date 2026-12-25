"""Everything that makes the built roads look used. Each step works on the finished surfaces of the scene, so it can also be tried on a saved scene."""


def steps():
    from components.roads.cover.model import covers
    from components.roads.crack.model import cracks
    from components.roads.dirt.model import dirt
    from components.roads.joint.model import joints
    from components.roads.marking.wear import wear
    from components.roads.surface.gravel import stone
    from components.roads.surface.look import dress
    from components.terrains.ground.look import loose_ground
    return {'look': dress, 'gravel': stone, 'loose_ground': loose_ground, 'wear': wear, 'covers': covers, 'joints': joints, 'cracks': cracks,
            'dirt': dirt}


def build(names=None):
    for name, step in steps().items():
        if names is None or name in names:
            step()
