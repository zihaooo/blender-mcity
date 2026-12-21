"""Detectable warnings on surveyed pedestrian ramp panels."""
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np


def domes(o,coords,faces):
    # Section 705.1. One-inch base, 60% crown, 0.2 inch relief, 2 inch pitch.
    tree=BVHTree.FromPolygons(coords.tolist(),faces.tolist(),all_triangles=True)
    mid=(coords.min(0)+coords.max(0))/2
    # Orient the lattice with the panel, including the diagonal ramps.
    # Search the triangle edge directions for the minimum-area rectangle.
    xy=coords[:,:2]-mid[:2]
    edges=np.diff(xy[faces[:,[0,1,2,0]]],axis=1).reshape(-1,2)
    axes=edges/np.linalg.norm(edges,axis=1)[:,None]
    perp=axes[:,::-1]*[-1,1]
    best=(np.ptp(xy@axes.T,axis=0)*np.ptp(xy@perp.T,axis=0)).argmin()
    u,v=axes[best],perp[best]
    r=.0127
    def hit(p):
        return tree.ray_cast(Vector((*p,mid[2]+1)),Vector((0,0,-1)),2)[0]
    # Reject clipped domes at the rounded margins and cut-through.
    radius=int(np.ceil(np.linalg.norm(np.ptp(coords[:,:2],axis=0))/.1016))
    for i in range(-radius,radius+1):
        for j in range(-radius,radius+1):
            p=mid[:2]+.0508*(i*u+j*v)
            point=hit(p)
            if point is None or any(hit(p+r*d) is None for d in (u,v,-u,-v)):
                continue
            x,y,z=o.local(point)
            o.post('dome','tactile',x,y,z-.0009,z+.00508,r,.60*r,n=12)
    o.finish()
