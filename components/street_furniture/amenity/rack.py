"""Racks for bicycles. Dimensions in metres."""
from mcity.blender.parts import np


def bike_rack(o, length=3.05):
    """Straight schoolyard rack. Local Y runs along the rails."""
    for y in (-length/2,length/2):
        o.post('post','iron',0,y,0,.74,.03,n=12)
        o.rod('foot','iron',(-.3,y,.03),(.3,y,.03),.024,n=10)
    for z in (.12,.69):
        o.rod('rail','iron',(0,-length/2,z),(0,length/2,z),.024,n=10)
    for y in np.linspace(-length/2,length/2,21)[1:-1]:
        o.post('bar','iron',0,y,.12,.69,.011,n=8)
