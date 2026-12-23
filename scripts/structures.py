"""Assemble the surveyed structures and distant landmarks."""
from parts import site
from components.buildings.facade.model import facade
from components.buildings.tunnel.model import tunnel
from components.buildings.service_yard.model import service_yard
from components.buildings.bus_stop.model import shelter
from components.buildings.pavilion.model import pavilion
from components.buildings.gantry.model import gantry
from components.buildings.cantilever.model import cantilever
from components.buildings.test_frame.model import frames
from components.backgrounds.water_tower.model import water_tower


def build():
    for row,sections in zip(site['facades'],site['facade_sections'],strict=True):
        facade(*row,sections)
    tunnel()
    service_yard()
    shelter()
    pavilion()
    for args in site['gantries']:
        gantry(*args)
    cantilever()
    frames()
    water_tower()
