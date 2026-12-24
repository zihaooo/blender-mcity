"""Buildings / cantilever. Dimensions in metres."""
from mcity.blender.parts import Instance, ground, site
from components.traffic_signs.overhead.model import exit_board


def cantilever():
    x,y,z = site['cantilever']
    o = Instance('cantilever',(x,y,z))
    o.post('pole','zinc',0,0,ground(x,y)-z-.25,.43,.264,.18)
    for level in (-1.45,-.08):
        o.rod('arm','zinc',(0,0,level),(7.61,0,level),.143,.085)
    o.finish()
    exit_board(x,y,z)
