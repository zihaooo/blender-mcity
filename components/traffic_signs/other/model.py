"""R15-1 two-blade railway crossing assembly."""
from math import pi
from mathutils import Matrix, Vector
from components.traffic_signs.panel.model import IN
from components.traffic_signs.panel.alphabet import legend


def crossbuck(o,z,turn=0):
    """Two crossed planks. turn is the clockwise lean of the whole sign in degrees."""
    path='traffic_control/sign/other'
    for sign in (-1,1):
        rot=Matrix.Rotation(sign*pi/4-turn*pi/180,3,'X')
        x=.132+sign*.008
        o.box('blade','white',(x,0,z),(.004,48*IN,9*IN),rot,path)
        for h in (-.062,.062):
            # Extruded ribs on the back of the plank.
            o.box('blade_rib','aluminium',Vector((x-.006,0,z))+rot@Vector((0,0,h)),(.009,48*IN,.022),rot,path)
        if sign>0:
            labels=[('CROSSING',0,1.16)]
        else:
            labels=[('RAIL',-.345,.49),('ROAD',.345,.5)]
        for word,y,w in labels:
            # Series D stroke silhouettes approximated with width-adjusted highway capitals.
            # Rotate the whole local plate about its own centre.
            legend(o,word,x+.002,z,5.*IN,width=w,y=y,angle=rot,path=path)
