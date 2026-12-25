"""Fire extinguisher and red case on a post of the pavilion. Dimensions in metres.

Local +X points away from the post, +Y reads right from there. Triangulated in five July views; both are there in November too."""
from components.misc.cabinet.shell import smooth
from components.misc.turned import turned
from mcity.blender.parts import cos, np, pi, sin


def fire_extinguisher(o, bottom, r=.068):
    """Red cylinder with a white label, its valve with the handle to the right and a short hose. bottom is a MAP height."""
    z = bottom-o.start.z
    body = [(0,r-.012),(.010,r-.002),(.020,r),(.415,r),(.435,r-.006),(.452,r-.020),(.463,r-.042),(.468,.018)]
    turned(o,'cylinder','hydrant_red',[(z+h,k) for h,k in body],n=36)
    turned(o,'label','trim',[(z+.270,r+.0008),(z+.360,r+.0008)],n=36)
    o.post('neck','metal',0,0,z+.465,z+.490,.017,n=20)
    o.box('valve','metal',(0,.004,z+.503),(.030,.050,.030))
    o.beam('lever','iron',(.004,-.012,z+.522),(.016,.130,z+.536),.007,.020)
    o.beam('handle','iron',(.004,.010,z+.500),(.016,.118,z+.500),.007,.020)
    o.rod('gauge','metal',(.015,0,z+.503),(.026,0,z+.503),.015,n=20)
    o.tube('hose','rubber',smooth([(0,-.012,z+.503),(.020,-.060,z+.500),(.040,-.082,z+.440),(.045,-.080,z+.330),(.045,-.076,z+.230)]),.0085,10)
    o.box('bracket','iron',(-r-.004,0,z+.250),(.008,.045,.300))
    o.smooth |= {'neck','gauge'}


def safety_case(o, bottom, width=.225, height=.417, depth=.110):
    """Flat red case with a straight side at the post and a round upper corner away from it; a white shield on its front.
    What it holds is not known. bottom is a MAP height, the origin lies below the middle of its front."""
    z,left,right = bottom-o.start.z,-width/2,width/2
    a,b = .150,.175                              # half axes of the round corner
    ring = [(left,0),(right,0),(right,height)]
    ring += [(left+a-a*sin(t),height-b+b*cos(t)) for t in np.linspace(0,pi/2,10)]
    n = len(ring)
    v = [(x,y,z+h) for x in (0,-depth) for y,h in ring]
    o.add('case','flasher_red',v,[tuple(range(n)),tuple(range(2*n-1,n-1,-1)),*[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]])
    def shield(name, mat, k, x):
        half = [(0,.050),(.018,.043),(.038,.041),(.038,-.004),(.028,-.028),(0,-.050)]
        pts = [(y*k,h*k) for y,h in half]+[(-y*k,h*k) for y,h in half[-2:0:-1]]
        o.add(name,mat,[(x,.022+y,z+.171+h) for y,h in pts],[tuple(range(len(pts)))[::-1]])
    shield('emblem','trim',1.,.0012)
    shield('emblem','aluminium',.42,.0018)
