"""Build surveyed heads and connect every head to a support."""
import json
from mcity.blender.parts import base, placements
from components.traffic_control.signal.head.model import heads_model
from components.traffic_control.signal.wire.model import spans
from components.traffic_control.signal.support.model import hardware


def build():
    heads = json.loads((placements/'traffic_light_heads.json').read_text())
    supports = json.loads((placements/'signal_supports.json').read_text())
    hung = {i for *_,ids in supports['spans'] for i in ids}
    position,top,used,template = heads_model(heads,hung)
    poles = {k:base(p) for k,p in supports['posts'].items()}
    heights = {k:p.z+6.5 for k,p in poles.items()}
    spans(supports,poles,position,top,template,heights,used)
    hardware(heads,supports,poles,position,top,heights,used)
