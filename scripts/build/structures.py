"""Assemble the surveyed structures and distant landmarks."""
from mcity.blender.parts import site
from components.buildings.facade.model import facade
from components.buildings.facade.link import end_wall
from components.buildings.tunnel.model import tunnel
from components.buildings.gate_shed.model import gate_shed
from components.buildings.service_yard.model import service_yard
from components.buildings.bus_stop.model import shelter
from components.buildings.pavilion.model import pavilion
from components.buildings.container_shed.model import container_shed
from components.buildings.gantry.model import gantry
from components.buildings.cantilever.model import cantilever
from components.buildings.test_frame.model import frames
from components.backgrounds.water_tower.model import water_tower
from components.backgrounds.far_building.model import far_buildings
from components.backgrounds.far_post.model import far_posts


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
