"""Open steel grid between two concrete approach strips. Dimensions in metres.

The deck is made of panels. Every cell has one diagonal, and the diagonals meet
at every second node. Spacing and joints were read from photos of both drives
that were resampled onto the deck.
"""
import json
import bmesh
import numpy as np
from mcity.blender.parts import ROOT, ground, materials

BARS = 48                       # along the road, .101 apart
CELL = .094                     # between the cross bars
JOINTS = (158.02,160.69,165.40,170.17,174.63)       # MAP y between two panels
PLATES = (158.02,170.17)        # joints under a flat strip
DEPTH, FLOOR = .05, .065        # bars, dark ground below their tops


def pit(o, surface, coords, faces, mask):
    """Take the faces under the grid out of the road surface and lay a dark floor below them."""
    mesh = bmesh.new()
    mesh.from_mesh(surface.data)
    mesh.faces.ensure_lookup_table()
    gone = [mesh.faces[int(i)] for i in np.flatnonzero(mask)]
    bmesh.ops.delete(mesh,geom=gone,context='FACES')
    mesh.to_mesh(surface.data)
    mesh.free()
    used, floor = np.unique(faces[mask],return_inverse=True)
    floor = floor.reshape(-1,3)
    top = [o.local(p) for p in coords[used]]
    low = [p.copy() for p in top]
    for p in low:
        p.z -= FLOOR
    directed = {(int(a),int(b)) for t in floor for a,b in zip(t,np.roll(t,-1))}
    rim = [(a,b) for a,b in directed if (b,a) not in directed]
    n = len(top)
    o.add('floor','iron',low+top,[tuple(map(int,t)) for t in floor]+[(b,a,a+n,b+n) for a,b in rim])


def deck(o, surface, coords, faces, painted):
    """Grid over the open area. The road stays under painted faces, which lie on the bars."""
    x0,y0,x1,y1=json.loads((ROOT/'layout/roads.json').read_text())['grate']
    # Vertical seams are constraints in scripts/build/mesh.py. Select complete faces.
    triangles=coords[faces,0]
    mask=(triangles.mean(1)>x0)&(triangles.mean(1)<x1)
    assert triangles[mask].min()>=x0-1.e-5 and triangles[mask].max()<=x1+1.e-5
    edges=np.concatenate([coords[faces[mask]][:,[a,b],:2] for a,b in((0,1),(1,2),(2,0))])
    pit(o,surface,coords,faces,mask&~painted)

    def span(axis,value):
        """Extent of the grate along the other axis: its ends are cut on the slant."""
        a,b=edges[:,0],edges[:,1]
        hit=((a[:,axis]-value)*(b[:,axis]-value)<=0)&(np.abs(a[:,axis]-b[:,axis])>1.e-6)
        a,b=a[hit],b[hit]
        t=(value-a[:,axis])/(b[:,axis]-a[:,axis])
        across=a[:,1-axis]+t*(b[:,1-axis]-a[:,1-axis])
        return (across.min(),across.max()) if len(across) else (0.,0.)

    def rib(label,a,b,width,drop,height=DEPTH,mat='zinc'):
        """Bar whose top follows the road. Crossing bars differ by a millimetre in height."""
        n=max(1,int(np.ceil(np.linalg.norm(np.subtract(b,a))/.55)))
        points=[o.local((x,y,ground(x,y)+.004-drop-height/2)) for x,y in np.linspace(a,b,n+1)]
        for p,q in zip(points,points[1:]):
            o.beam(label,mat,p,q,width,height)

    xs=np.linspace(x0+.007,x1-.007,BARS)
    ends=[span(0,x) for x in xs]
    for x,(a,b) in zip(xs,ends):
        rib('bearing_bar',(x,a),(x,b),.007,0)
    limits=[min(a for a,b in ends)+.005,*JOINTS,max(b for a,b in ends)-.005]
    for k,(low,high) in enumerate(zip(limits,limits[1:])):
        # The end bars of two panels stand side by side at a joint.
        low,high=low+(.025 if k else 0),high-(.025 if k<len(limits)-2 else 0)
        ys=np.linspace(low,high,round((high-low)/CELL)+1)
        for y in ys:
            a,b=span(1,y)
            if b-a>.1:
                rib('cross_bar',(max(a,x0),y),(min(b,x1),y),.008,.001)
        inside=np.array([[a-.001<=y<=b+.001 for y in ys] for a,b in ends])
        for turn in (1,-1):
            # A line of diagonals runs through all nodes with an even sum.
            for start in range(-len(ys)-BARS,len(ys)+BARS):
                if start%2:
                    continue
                run=[]
                for i in range(BARS+1):
                    j=start+turn*i
                    if i<BARS and 0<=j<len(ys) and inside[i,j]:
                        run.append((xs[i],ys[j]))
                        continue
                    if len(run)>1:
                        rib('diagonal',run[0],run[-1],.007,.002)
                    run=[]
    for y in PLATES:
        a,b=span(1,y)
        rib('joint',(max(a,x0),y),(min(b,x1),y),.12,-.004,.008,'aluminium')
    o.finish()
