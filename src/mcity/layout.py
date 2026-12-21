"""Survey API used by measurement, triangulation and evaluation scripts."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from components.roads.surface.layout import LAYOUT, EDGES, SITE, curve, rounded, disk, perimeter, surfaces
from components.roads.marking.model import paint
from components.roads.sidewalk.profile import height


def outlines(layers):
    """Plan boundaries, including the landings omitted by the pavement outline."""
    yield layers['segment']
    yield layers['island'].difference(layers['sidewalk_cut'])
    yield from (area for name, area in layers.items() if name.startswith('sidewalk'))
