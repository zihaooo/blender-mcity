"""Distribution case with three electricity meters on its back, east of the transformer. Dimensions in metres.

The case hangs on slotted rails between two slotted posts; the meters face north. Read on unrolled photos of both drives."""
from components.misc.cabinet.shell import smooth
from mcity.blender.parts import Vector
from .switch_stand import channel

CASE = 'zinc'
WIDTH,HEIGHT,DEPTH = .537,1.160,.145
FOOT = -.705                     # top of the slab
POST,RAIL,FACE = -.166,-.166,-.312      # middle of the posts and of the rails, face of the meter sockets


def meter(o, y, low):
    """Meter socket of 32 x 47 cm with the round glass meter; it faces local -X."""
    back,high = RAIL-.021,low+.470
    o.box('socket',CASE,((back+FACE)/2,y,(low+high)/2),(back-FACE,.320,high-low))
    o.box('socket_cover',CASE,(FACE-.003,y,(low+high)/2),(.006,.306,high-low-.014))
    z = low+.240
    o.rod('meter_ring','slate',(FACE-.006,y,z),(FACE-.020,y,z),.090,n=32)
    o.rod('meter','metal',(FACE-.020,y,z),(FACE-.042,y,z),.079,.073,n=32)
    o.box('meter_plate','slate',(FACE-.0425,y,z+.010),(.002,.080,.040))
    o.box('meter_scale','case_grey',(FACE-.0430,y,z+.016),(.002,.060,.014))
    o.box('label','trim',(FACE-.0068,y,z+.140),(.002,.080,.014))


def meter_stand(o, bottom):
    """Origin below the middle of the front of the case. bottom: MAP height of its lower edge."""
    here = Vector((0,0,bottom-o.start.z))
    for y in (-.405,.432):
        channel(o,'post',(POST,y,FOOT),(POST,y,1.130))
        o.box('post_foot','zinc',(POST,y,FOOT+.045),(.055,.055,.09))
        o.box('post_base','zinc',(POST,y,FOOT-.15),(.041,.041,.30))
    for z in (1.000,.105,-.280):
        channel(o,'rail',(RAIL,-.3845,z),(RAIL,.4115,z))
    for y in (-.275,-.030):
        channel(o,'stay',(RAIL-.0005,y,.127),(RAIL-.0005,y,.978))
    # Case with one door, two lever latches on its left edge.
    o.box('main_case',CASE,(-.022-(DEPTH-.022)/2,0,HEIGHT/2),(DEPTH-.022,WIDTH,HEIGHT))
    o.box('main_seam','iron',(-.0205,0,HEIGHT/2),(.003,WIDTH-.012,HEIGHT-.012))
    o.box('main_door',CASE,(-.0095,0,HEIGHT/2),(.019,WIDTH,HEIGHT))
    o.box('main_hood',CASE,(-.062,0,HEIGHT+.003),(.150,WIDTH+.012,.006))
    for z in (.835,.285):
        o.rod('latch_hub','aluminium',(0,-.205,z),(.036,-.205,z),.015,n=16)
        o.box('latch','steel',(.026,-.205,z-.050),(.012,.018,.110))
    for y,low in ((.217,.645),(-.173,.645),(.217,.055)):
        meter(o,y,low)
    o.post('nipple','metal',-.250,.200,.520,.650,.030,n=16)
    # Three service conduits with the strap that ties them to the lowest rail.
    for y in (-.070,.055,.190):
        o.post('riser','aluminium',-.045,y,FOOT-.25,0,.036,n=20)
        o.post('strap','iron',-.045,y,-.288,-.274,.038,n=20)
    # Flexible conduit to the transformer; it sags almost to the slab.
    o.tube('hose','bollard_grey',smooth([(-.090,-.150,.010),(-.085,-.155,-.200),(-.060,-.210,-.400),(-.015,-.330,-.520),(.040,-.480,-.535),(.085,-.620,-.480),(.110,-.760,-.420)]),.026,14)
    for verts,_ in o.parts.values():
        verts[:] = [Vector(v)+here for v in verts]
    o.smooth |= {'riser','strap','hose','meter','meter_ring','nipple','latch_hub'}
