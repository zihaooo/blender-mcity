"""Power supply beside the yard gate at (146, 220). Dimensions in metres, local +X is the front, +Y its right side as seen from there.

Heights are MAP heights, because the ground of the model does not meet every foot. Sizes from corners picked in six
November views; the July drive saw the same objects from 26 m."""
from mcity.blender.parts import Matrix, Vector, np


def louvres(box, x, y, low, high, columns=4, rows=12, width=.104, pitch=.122):
    """Fields of pressed air slots on a door."""
    for i in range(columns):
        for z in np.linspace(low,high,rows):
            box('louvre','aluminium',(x+.006,y+(i-(columns-1)/2)*pitch,z),(.014,width,.013))


def switch_cabinet(o, foot, right=0, forward=0):
    """Tall switch cabinet with a door over its whole front. foot is the height of the bottom of the case. right and forward
    say how far its top at 2.2 m has moved: the slab has settled."""
    w,d,h = .905,.95,2.2
    start = foot-o.start.z
    lean = Matrix.Rotation(-np.arctan2(right,h),3,'X') @ Matrix.Rotation(np.arctan2(forward,h),3,'Y')

    def box(label,mat,pos,size):
        o.box(label,mat,Vector((0,0,start))+lean @ Vector(pos),size,lean)

    box('case','aluminium',(-.01,0,h/2),(d-.02,w-.01,h))
    box('door','aluminium',(d/2-.006,0,h/2),(.026,w,h-.01))
    for s in (-1,1):
        # Three wall panels with narrow joints on each side.
        for a,b in ((-.475,-.122),(-.116,.116),(.122,.452)):
            box('wall','aluminium',((a+b)/2,s*(w/2-.004),h/2),(b-a,.008,h-.012))
    box('roof','aluminium',(.03,0,h+.022),(d+.1,w+.025,.044))
    front = d/2+.007
    louvres(box,front,.012,1.79,2.085)
    louvres(box,front,.012,.122,.44)
    box('maker_plate','metal',(front+.002,.015,1.674),(.006,.16,.07))
    box('handle_boss','aluminium',(front+.02,.375,1.077),(.04,.05,.05))
    box('handle','aluminium',(front+.05,.372,1.012),(.02,.024,.18))
    box('notice','trim',(-.3,-w/2-.001,1.42),(.045,.003,.08))
    top = 6.971-o.start.z
    o.box('slab','concrete',(.035,0,top-.15),(1.27,1.2,.3))


def panel(o, y, z, w, h, d=.165):
    """Shallow steel cabinet with a small door in its cover. y, z: middle and bottom of the cover, whose face lies at x = 0."""
    o.box('panel','case_grey',(-d/2,y,z+h/2),(d,w,h))
    o.box('panel_hood','case_grey',(-d/2+.011,y,z+h-.007),(d+.022,w+.006,.014))
    low,high,side = z+.11,z+h-.135,.1275
    o.box('door_joint','rust',(.0005,y+.012,(low+high)/2),(.001,2*side+.008,high-low+.008))
    o.box('panel_door','case_grey',(.002,y+.012,(low+high)/2),(.004,2*side,high-low))
    for v in (low+.14,(low+high)/2,high-.14):
        o.box('hinge','case_grey',(.005,y+.012+side,v),(.01,.035,.055))
    o.box('latch','aluminium',(.012,y-.09,z+.735),(.024,.022,.06))
    o.box('label','trim',(.0045,y,z+h-.19),(.003,.1,.038))


def meter_rack(o, level):
    """Electric meter, its breaker box and two panels on three steel posts. The origin lies in the face of the left panel,
    level is the height of its bottom."""
    base = level-o.start.z
    panel(o,0,base,.523,1.514)
    panel(o,.55,base-.01,.515,1.523)
    # Breaker box with its lever on the right side.
    o.box('breaker','cast_alloy',(-.1005,-.504,base+1.1465),(.135,.4,.713))
    o.box('label','trim',(-.0315,-.518,base+1.429),(.003,.1,.035))
    o.box('label','trim',(-.0315,-.42,base+1.233),(.003,.148,.14))
    o.rod('knob','flasher_red',(-.1,-.304,base+1.36),(-.1,-.276,base+1.36),.022,n=16)
    o.rod('lever','trim',(-.1,-.284,base+1.35),(-.085,-.284,base+1.12),.012)
    # Meter in its socket.
    o.box('socket','case_grey',(-.1115,-.923,base+1.2465),(.109,.337,.485))
    y,z = -.907,base+1.265
    o.rod('meter_ring','metal',(-.057,y,z),(-.037,y,z),.088,n=28)
    o.rod('meter','cast_alloy',(-.037,y,z),(.045,y,z),.078,.072,n=28)
    o.box('meter_plate','slate',(.0455,y,z+.022),(.003,.07,.024))
    o.box('label','trim',(-.0555,-1.03,base+1.439),(.003,.055,.024))
    o.box('label','trim',(-.0555,-.93,base+1.074),(.003,.07,.03))
    for y,x,top in ((-1.164,-.137,1.669),(-.815,-.12,1.004),(.867,-.097,1.669)):
        o.post('post','zinc',x,y,-.45,base+top,.0445,n=20)
        if top>1.5:
            o.post('cap','zinc',x,y,base+top-.03,base+top+.012,.049,.044,20)
    for z in (1.458,.858):
        o.box('strut','slate',(-.187,-.148,base+z),(.041,2.05,.041))
    o.rod('rail','zinc',(-.15,-1.164,base+.035),(-.15,.867,base-.03),.021)
    for y in (.519,.602,.686,.759):
        o.post('conduit','zinc',-.08,y,-.45,base,.028,n=14)


def brick_transformer(o, level, w, d, h):
    """Green transformer: a cable compartment with two doors in front, the tank behind it on bricks. level is the height of the
    bottom of the front part."""
    green,x,z = 'transformer_green',d/2,level-o.start.z
    o.box('front','transformer_green',(0,0,z+.047),(d,w,.094))
    o.box('front',green,(-.004,0,z+(.1+h-.108)/2),(d-.008,w-.004,h-.208))
    seam = .148
    for a,b in ((-w/2,seam-.003),(seam+.003,w/2)):
        o.box('door',green,(x-.03,(a+b)/2,z+(.1+h-.108)/2),(.06,b-a,h-.212))
    o.box('lid',green,(0,0,z+h-.052),(d+.012,w+.012,.104))
    for s in (-1,1):
        for v in (.2,.66,1.17):
            o.box('hinge',green,(x-.05,s*(w/2+.008),z+v),(.05,.018,.09))
    o.box('handle','iron',(x+.018,.25,z+.695),(.036,.06,.034))
    o.box('handle','aluminium',(x+.03,.238,z+.64),(.014,.02,.1))
    o.box('notice','trim',(x+.001,.003,z+.758),(.003,.113,.2))
    o.box('notice','trim',(x+.001,.262,z+.77),(.003,.075,.045))
    o.box('number','pale_yellow',(x+.001,.496,z+1.16),(.003,.234,.045))
    for y,v,width in ((-.272,1.16,.045),(-.285,1.1,.14),(-.262,1.035,.05)):
        o.box('mark','aluminium',(x+.001,y,z+v),(.003,width,.033))
    # Tank with two lifting hooks on each side, held up by a dark frame on bricks.
    a,b,low,top = -.73,-d/2-.006,z+.133,z+1.25
    o.box('tank',green,((a+b)/2,0,(low+top-.03)/2),(b-a,w-.03,top-.03-low))
    o.box('tank_lid',green,((a+b)/2,0,top-.015),(b-a+.01,w-.015,.03))
    o.box('skid','iron',((a+b)/2,0,low-.032),(b-a-.03,w-.06,.064))
    for s in (-1,1):
        for u in (a+.045,b-.05):
            o.box('hook',green,(u,s*(w/2+.018),top-.095),(.012,.066,.1))
            o.box('hook',green,(u,s*(w/2+.044),top-.15),(.012,.016,.05))
        for u in (a+.12,b-.12):
            o.box('brick','brick',(u,s*(w/2-.13),z+.034),(.205,.2,.07))
    o.box('slab','concrete',((a+x)/2,0,z-.151),(x-a+.13,w+.12,.3))


BUILD = {'switch_cabinet':switch_cabinet,'meter_rack':meter_rack}
