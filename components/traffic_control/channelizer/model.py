"""Traffic signs / channelizer. Dimensions in metres."""
from mcity.blender.parts import Instance, base, direction, site
from .cone import cones
from .drum import drums
from .sandbag import sandbag
from .stanchion import stanchions
from components.road_protection.crash_cushion.sand_barrel import impact_barrels


def channelizers():
    cones()
    drums()
    impact_barrels()
    stanchions()
    for xy,(make,bearing) in zip(site['ballast'],site['ballast_makes'],strict=True):
        sandbag(Instance('sandbag',base(xy)),make,(0,0,0),direction(bearing))
