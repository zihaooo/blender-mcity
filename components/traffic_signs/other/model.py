"""R15-1 two-blade railway crossing assembly."""
from math import cos, pi, sin
from mathutils import Matrix, Vector
from components.traffic_signs.panel.model import IN, panel
from .letters import glyph

HEIGHT = .141
# Left and right edge of every letter along its plank from the crossing point, measured on the straightened photos of both signs.
CROSSING = [('C',-.561,-.469),('R',-.401,-.309),('O',-.249,-.153),('S',-.088,-.001),('S',.063,.149),('I',.2155,.2375),('N',.313,.405),('G',.469,.560)]
RAILROAD = [('R',-.576,-.4845),('A',-.445,-.330),('I',-.293,-.2705),('L',-.2075,-.124),('R',.1165,.208),('O',.236,.3315),('A',.3445,.4595),('D',.477,.570)]


def crossbuck(o,at,turn=0,yaw=0,spread=0):
    """Two crossed planks around the point at, the CROSSING plank in front. turn is the clockwise lean of the whole sign,
    yaw its turn about the vertical and spread the angle by which each plank is steeper than 45 degrees."""
    path = 'traffic_control/sign/other'
    c = Vector(at)
    about = Matrix.Rotation(yaw*pi/180,3,'Z')
    for sign,x,word,middle in ((1,0,CROSSING,.001),(-1,-.013,RAILROAD,-.006)):
        rot = about @ Matrix.Rotation((sign*(45+spread)-turn)*pi/180,3,'X')
        put = lambda *p: c+rot@Vector(p)
        o.box('blade','white',put(x-.002,0,0),(.004,48*IN,9*IN),rot,path)
        for h in (-.062,.062):
            # Extruded ribs on the back of the plank.
            o.box('blade_rib','aluminium',put(x-.0085,0,h),(.009,48*IN,.022),rot,path)
        for ch,a,b in word:
            loops = [[(a+HEIGHT*u,middle+HEIGHT*(v-.5)) for u,v in loop] for loop in glyph(ch,(b-a)/HEIGHT)]
            panel(o,'legend','crossbuck_ink',x,0,loops[0],holes=loops[1:],path=path,rotation=rot,origin=c)
    # The two bolts sit above and below the crossing point, where the planks overlap at the mast.
    t = -turn*pi/180
    for s in (-1,1):
        p = Vector((0,-s*.139*sin(t),s*.139*cos(t)))
        o.rod('blade_bolt','metal',c+about@(p-Vector((.03,0,0))),c+about@(p+Vector((.012,0,0))),.0165,.014,14,path)
