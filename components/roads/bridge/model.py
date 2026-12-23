"""Graded steel grid between two concrete approach strips."""
import json
import numpy as np
from parts import ROOT, ground, materials


def deck(o, surface, coords, faces):
    x0,y0,x1,y1=json.loads((ROOT/'layout/roads.json').read_text())['grate']
    # Vertical seams are constraints in scripts/mesh.py. Select complete faces.
    triangles=coords[faces,0]
    mask=(triangles.mean(1)>x0)&(triangles.mean(1)<x1)
    assert triangles[mask].min()>=x0-1.e-5 and triangles[mask].max()<=x1+1.e-5
    surface.data.materials.append(materials['iron'])
    surface.data.polygons.foreach_set('material_index',mask.astype('i'))
    edges=np.concatenate([coords[faces[mask]][:,[a,b],:2] for a,b in((0,1),(1,2),(2,0))])

    def span(axis,value):
        """Extent of the grate along the other axis: its ends are cut on the slant."""
        a,b=edges[:,0],edges[:,1]
        hit=((a[:,axis]-value)*(b[:,axis]-value)<=0)&(np.abs(a[:,axis]-b[:,axis])>1.e-6)
        a,b=a[hit],b[hit]
        t=(value-a[:,axis])/(b[:,axis]-a[:,axis])
        across=a[:,1-axis]+t*(b[:,1-axis]-a[:,1-axis])
        return (across.min(),across.max()) if len(across) else (0.,0.)

    # Narrow rib and bearing bar tops follow the rolling surface. The dark
    # closure beneath preserves a continuous drivable surface in Stage 1.
    def rib(label,a,b,width,h):
        n=int(np.ceil(np.linalg.norm(np.subtract(b,a))/.55))
        points=[o.local((x,y,ground(x,y)+h*.5)) for x,y in np.linspace(a,b,n+1)]
        for p,q in zip(points,points[1:]):
            o.beam(label,'zinc',p,q,width,h)
    # Bay seams at y=158 and 170.2 are visible in the rear and forward views.
    for x in np.linspace(x0+.007,x1-.007,48):
        a,b=span(0,x)
        rib('bearing_bar',(x,a),(x,b),.014,.007)
    for y in np.linspace(y0+.005,y1-.005,204):
        a,b=span(1,y)
        if b-a>.1:
            rib('cross_bar',(a,y),(b,y),.01,.006)
    for y in (158.,164.1,170.2):
        rib('joint',(x0,y),(x1,y),.042,.008)
    o.finish()
