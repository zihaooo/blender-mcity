"""White lidded utility pail inside the cone group by the gravel apron."""
from mcity.blender.parts import Instance, base, cos, direction, pi, sin, site


def pails():
    for x,y,bearing in site['pails']:
        o=Instance('pail',base((x,y)),direction(bearing))
        o.post('body','white',0,0,0,.337,.124,.146,n=64)
        for z,r in ((.006,.129),(.263,.148),(.276,.151),(.313,.151)):
            o.post('rib','white',0,0,z,z+.005,r,n=64)
        o.post('lid','white',0,0,.331,.354,.155,.156,n=64)
        o.post('rim','white',0,0,.352,.358,.157,n=64)
        # The recessed lid and rolled lip are concentric with the bucket.
        from components.traffic_control.channelizer.cone import turn
        turn(o,'lip','white',[(.147,.358),(.157,.358),(.156,.364),(.148,.364)])
        for s in (-1,1):
            o.rod('pivot','white',(0,s*.139,.287),(0,s*.156,.287),.014,n=20)
        def point(i):
            a=pi*i/32
            return (.155*sin(a),.158*cos(a),.287-.116*sin(a))
        for i in range(32):
            o.rod('bail','zinc',point(i),point(i+1),.0025,n=8)
        o.rod('grip','white',point(13),point(19),.005,n=12)
        o.finish()
