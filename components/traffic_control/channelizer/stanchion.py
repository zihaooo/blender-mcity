"""Black plastic posts that stand free on a flared foot, open and slotted at the top. Dimensions in metres.

Five of them stand in the gravel beside the manhole at (106, 42) in all three July passages; in November they are not there. What they
carried, perhaps a rope or a chain, is not known. Size and lean from fns g02637 to g02647/2, g05394, g05396 and g00374/1, g02656/5."""
from mcity.blender.parts import Instance, base, cos, direction, pi, sin, site
from components.shared.turned import turned

FOOT,NECK = .158,.029           # radius of the foot and of its upper end
TUBE,WALL = .0235,.0035
RISE = .125                     # upper end of the foot
SLOT = .013                     # width and depth of the slot across the open end
N = 48


def tube(o, top, lean):
    """Tube from inside the foot to the open end. The vertices of the end sink at the slot, which runs along local X."""
    turn = [(cos(2*pi*(i+.5)/N),sin(2*pi*(i+.5)/N)) for i in range(N)]
    verts = []
    for r,z in ((TUBE,RISE-.03),(TUBE,top-.03),(TUBE,top),(TUBE-WALL,top),(TUBE-WALL,top-.12)):
        for u,v in turn:
            h = z-SLOT if z == top and abs(r*v) < SLOT/2 else z
            verts.append((r*u+lean[0]*h,r*v+lean[1]*h,h))
    last = len(verts)-N
    faces = [tuple(reversed(range(N))),tuple(range(last,last+N))]
    faces += [(k+i,k+(i+1)%N,k+N+(i+1)%N,k+N+i) for k in range(0,last,N) for i in range(N)]
    o.add('tube','rubber',verts,faces)
    o.smooth.add('tube')


def stanchions():
    for x,y,slot,top,dx,dy in site['stanchions']:
        o = Instance('stanchion',base((x,y)),direction(slot))
        c,s = cos(direction(slot)),sin(direction(slot))
        lean = c*dx+s*dy,c*dy-s*dx
        flare = [(z,NECK+(FOOT-.004-NECK)*(1-z/RISE)**2.1) for z in (.009,.013,.018,.024,.031,.04,.051,.064,.08,.1,RISE)]
        turned(o,'foot','rubber',[(-.004,FOOT-.003),(0,FOOT),(.005,FOOT),*flare],lean=lean,n=N)
        tube(o,top,lean)
        o.finish()
