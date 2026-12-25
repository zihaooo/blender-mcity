"""Assemble the surveyed structures and distant landmarks."""
from mcity.blender.parts import site
from components.structure.town_front.model import facade
from components.structure.town_front.link import end_wall
from components.structure.tunnel.model import tunnel
from components.structure.building.gate_shed import gate_shed
from components.structure.building.service_yard import service_yard
from components.structure.building.bus_stop import shelter
from components.structure.building.pavilion import pavilion
from components.structure.building.container_shed import container_shed
from components.structure.frame.gantry import gantry
from components.structure.frame.cantilever import cantilever
from components.structure.frame.test_frame import frames
from components.structure.building.water_tower import water_tower
from components.structure.building.far_building import far_buildings
from components.utility.pole.far_post import far_posts


def build():
    for row,sections in zip(site['facades'],site['facade_sections'],strict=True):
        facade(*row,sections)
    end_wall()
    tunnel()
    service_yard()
    gate_shed()
    shelter()
    pavilion()
    container_shed()
    for args,frame in zip(site['gantries'],site['gantry_frames'],strict=True):
        gantry(*args,frame)
    cantilever()
    frames()
    water_tower()
    far_buildings()
    far_posts()
