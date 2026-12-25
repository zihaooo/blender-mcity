"""Everything that makes the built roads look used. Each step works on the finished surfaces of the scene, so it can also be tried on a saved scene."""


def steps():
    from components.road.cover.model import covers
    from components.road.detail.crack.model import cracks
    from components.road.detail.dirt.model import dirt
    from components.road.detail.joint.model import joints
    from components.road.marking.wear import wear
    from components.road.surface.gravel import stone
    from components.road.surface.look import dress
    from components.terrain.ground.look import loose_ground
    return {'look': dress, 'gravel': stone, 'loose_ground': loose_ground, 'wear': wear, 'covers': covers, 'joints': joints, 'cracks': cracks,
            'dirt': dirt}


def build(names=None):
    for name, step in steps().items():
        if names is None or name in names:
            step()
