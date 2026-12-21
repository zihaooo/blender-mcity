"""R15-1 two-blade railway crossing assembly."""
from math import pi
from mathutils import Matrix
from components.traffic_signs.panel.model import IN
from components.traffic_signs.panel.alphabet import legend


def crossbuck(o,z):
    path='traffic_sign/other'
    for sign in (-1,1):
        rot=Matrix.Rotation(sign*pi/4,3,'X')
        x=.132+sign*.008
        o.box('blade','white',(x,0,z),(.012,48*IN,9*IN),rot,path)
        if sign>0:
            labels=[('CROSSING',0,1.121)]
        else:
            labels=[('RAIL',-.363,.386),('ROAD',.363,.403)]
        for word,y,w in labels:
            # Series D stroke silhouettes approximated with width-adjusted highway capitals.
            # Rotate the whole local plate about its own centre.
            legend(o,word,x+.006,z,5.5*IN,width=w,y=y,angle=rot,path=path)
