"""Site-wide assembly order. Each type owns its own model."""
from components.street_lamps.pole.model import lamps
from components.street_lamps.globe.model import globes
from components.roads.crossing.model import crossing
from components.traffic_signs.channelizer.model import channelizers
from components.traffic_signs.channelizer.divider import delineators, divider
from components.traffic_signs.regulatory.model import markers
from components.misc.boulder.model import stones
from components.misc.riprap.model import riprap
from components.misc.cabinet.model import cabinets
from components.misc.hydrant.model import hydrants
from components.misc.planter.model import planters
from components.misc.pail.model import pails
from components.misc.parking_meter.model import parking_meters
from components.misc.post_stub.model import post_stubs
from components.misc.street_furniture.model import furniture
from components.misc.bollard.model import bollards
from components.misc.pole_hardware.model import pedestrian_post, risers
from components.misc.steel_plate.model import steel_plates
from components.vegetation.tree.model import foliage
from components.misc.utility_pole.model import poles
from components.misc.blue_cabinet.model import blue_cabinets
from components.buildings.swing_gate.model import gates
from components.misc.snow_maker.model import snow_maker
from components.misc.covered_unit.model import covered_unit
from components.misc.radio.model import radios
from components.misc.yard_equipment.model import yard_equipment
from components.traffic_signs.warning.model import solar_crossings
from components.traffic_signs.guide.model import street_names
from components.traffic_signs.construction.model import work_zone
from components.traffic_signs.post.model import posted
from components.roads.guardrail.model import guardrails
from components.roads.barrier.model import barriers
from components.buildings.fence.model import fences


def build():
    lamps()
    globes()
    crossing()
    channelizers()
    divider()
    delineators()
    markers()
    stones()
    riprap()
    cabinets()
    hydrants()
    planters()
    pails()
    furniture()
    bollards()
    post_stubs()
    parking_meters()
    risers()
    pedestrian_post()
    steel_plates()
    foliage()
    poles()
    blue_cabinets()
    gates()
    snow_maker()
    covered_unit()
    radios()
    yard_equipment()
    solar_crossings()
    street_names()
    work_zone()
    posted()
    guardrails()
    barriers()
    fences()
