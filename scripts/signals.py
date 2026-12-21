"""Build surveyed heads and connect every head to a support."""
import json
from parts import base, placements
from components.traffic_lights.head.model import heads_model
from components.traffic_lights.wire.model import spans
from components.traffic_lights.pole.model import hardware


def build():
    heads = json.loads((placements/'traffic_light_heads.json').read_text())
    supports = json.loads((placements/'signal_supports.json').read_text())
    position,top,used = heads_model(heads)
    poles = {k:base(p) for k,p in supports['posts'].items()}
    heights = {k:p.z+6.5 for k,p in poles.items()}
    spans(supports,poles,position,top,heights,used)
    hardware(heads,supports,poles,position,top,heights,used)
