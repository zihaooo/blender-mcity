"""Site-wide assembly order. Each type owns its own model."""
from components.lighting.pole.model import lamps
from components.lighting.pole.globe import globes
from components.traffic_control.signal.crossing.model import crossing
from components.road.surface.rail_track import track
from components.traffic_control.channelizer.model import channelizers
from components.traffic_control.channelizer.divider import delineators, divider
from components.traffic_control.sign.regulatory.model import markers
from components.terrain.rock.boulder import stones
from components.terrain.rock.riprap.model import riprap
from components.roadside_unit.cabinet.model import cabinets
from components.utility.water.hydrant import hydrants
from components.street_furniture.planter.model import planters
from components.misc.pail import pails
from components.street_furniture.amenity.parking_meter import parking_meters
from components.road_protection.bollard.post_stub import post_stubs
from components.road_protection.bollard.model import bollards
from components.utility.power.pole_risers import risers
from components.traffic_control.signal.support.pedestrian_post import pedestrian_post
from components.misc.steel_plate import steel_plates
from components.vegetation.tree.model import foliage
from components.utility.pole.utility_pole import poles
from components.roadside_unit.cabinet.blue_cabinet import blue_cabinets
from components.enclosure.gate.sliding_gate import far_gate
from components.enclosure.gate.swing_gate import gates
from components.misc.snow_maker import snow_maker
from components.misc.covered_unit import covered_unit
from components.roadside_unit.mount.model import radios
from equipment import furniture, yard_equipment
from components.traffic_control.sign.warning.model import solar_crossings
from components.traffic_control.sign.guide.model import street_names
from components.traffic_control.sign.construction.model import work_zone
from components.traffic_control.sign.post.model import posted
from components.road_protection.guardrail.model import guardrails
from components.road_protection.barrier.model import barriers
from components.enclosure.fence.model import fences


def build():
    lamps()
    globes()
    crossing()
    track()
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
    far_gate()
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
