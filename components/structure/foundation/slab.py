"""Concrete footings and slabs that stand on their own. Dimensions in metres."""



def footing(o, top, radius, bolts=(), stub=None):
    """Round concrete footing that carries nothing. top is its MAP height, bolts and stub are places from its axis along the
    MAP axes: two anchor bolts and the cut end of the conduit (with its radius)."""
    z = top-o.start.z
    o.post('footing','concrete',0,0,min(z,0)-.35,z-.012,radius,n=48)
    o.post('footing','concrete',0,0,z-.012,z,radius,radius-.012,48)
    for x,y in bolts:
        o.post('bolt','iron',x,y,z-.02,z+.045,.011,n=12)
        o.post('nut','iron',x,y,z,z+.018,.021,n=6)
    if stub:
        x,y,r = stub
        o.post('stub','metal',x,y,z-.02,z+.022,r,n=20)
    o.smooth |= {'footing','stub'}


def equipment_slab(o, top, length, width):
    """Level concrete slab under free-standing equipment. top is its MAP height, the length runs along local Y."""
    z,edge = top-o.start.z,.012
    v = [(x*(width/2-c),y*(length/2-c),h) for c,h in ((0,z-.45),(0,z-edge),(edge,z)) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
    f = [(3,2,1,0),(8,9,10,11)]+[(k+i,k+(i+1)%4,k+4+(i+1)%4,k+4+i) for k in (0,4) for i in range(4)]
    o.add('slab','plinth',v,f)
