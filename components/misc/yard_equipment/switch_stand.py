"""Stand with the switches and sockets of the event power supply. Dimensions in metres.

Two slotted posts carry slotted rails. The large main switch hangs on the south side; on the north side hang two small
switches, each with a red socket below it, and a flat wireway. Read on unrolled photos of both drives."""
from components.misc.cabinet.shell import smooth
from components.traffic_signs.panel.model import panel, rectangle
from mcity.blender.parts import Matrix, Vector

LEFT,RIGHT = -.480,.314      # posts, as seen from the front of the main switch
CASE,PLASTIC = 'zinc','trim'


def channel(o, label, a, b, size=.041):
    """Slotted steel channel: a U with a dark row of slots in its web."""
    o.beam(label,'zinc',a,b,size)
    a,b = Vector(a),Vector(b)
    n = int((b-a).length/.051)
    step = (b-a)/n
    upright = abs(step.z)>.01
    for i in range(n):
        p = a+step*(i+.5)
        for s in (-1,1):
            o.box('slot','slate',p+Vector((s*(size/2+.0004),0,0)),(.001,.011,.022) if upright else (.001,.022,.011))


def switch(o, y):
    """Small switch that faces north, with its handle on the west side, socket and plug below."""
    x0,x1,half,low,high = -.268,-.352,.115,.195,.645
    mid = (low+high)/2
    o.box('case',CASE,((x0+x1)/2,y,mid),(x0-x1,2*half,high-low))
    o.box('case_door',CASE,(x1-.008,y,mid),(.016,2*half-.006,high-low-.012))
    o.box('case_hood',CASE,((x0+x1)/2-.010,y,high+.004),(x0-x1+.030,2*half+.012,.012))
    face = x1-.0165
    o.box('window','iron',(face,y,.515),(.002,.088,.085))
    o.box('notice','trim',(face,y,.392),(.002,.095,.038))
    o.box('danger','vermilion',(face,y,.332),(.002,.090,.050))
    # Round operator with a hanging lever; its grip is red.
    side,x,z = y-half,-.300,.440
    o.rod('operator',CASE,(x,side,z),(x,side-.030,z),.068,n=28)
    o.rod('operator_hub','iron',(x-.020,side-.030,z+.010),(x-.020,side-.038,z+.010),.012,n=14)
    end = Vector((x-.080,side-.040,z-.145))
    start = Vector((x-.030,side-.038,z-.050))
    o.rod('lever','iron',start,end,.011,n=10)
    o.rod('lever_grip','vermilion',start.lerp(end,.45),end+(end-start)*.05,.014,n=10)
    # Socket box, socket with red collar, plug with its cable.
    s = y-.010
    o.box('socket_box',CASE,(-.310,s,-.083),(.110,.110,.172))
    o.rod('socket','vermilion',(-.365,s,-.075),(-.425,s,-.085),.046,n=24)
    o.rod('plug_ring','vermilion',(-.425,s,-.085),(-.455,s,-.090),.052,n=24)
    o.box('socket_lid','vermilion',(-.420,s,-.022),(.080,.070,.012),Matrix.Rotation(-.35,3,'Y'))
    o.rod('plug','slate',(-.455,s,-.090),(-.560,s,-.110),.036,.032,n=20)
    o.rod('plug_gland','iron',(-.560,s,-.110),(-.640,s,-.128),.024,.015,n=16)
    for dy,low_end in ((-.050,.005),(.060,-.344)):
        o.rod('conduit','aluminium',(-.300,y+dy,low),(-.300,y+dy,low_end),.0135,n=14)


def cable(o, points):
    o.tube('cable','rubber',smooth(points),.0115,10)


def stand(o, bottom):
    """Origin below the middle of the front of the main switch. bottom: MAP height of the lower edge of that switch."""
    base = o.start.z
    here = Vector((0,0,bottom-base))
    parts = o.parts
    foot = -1.065        # top of the slab
    for y,top in ((LEFT,.780),(RIGHT,.775)):
        channel(o,'post',(-.206,y,foot),(-.206,y,top))
        o.box('post_foot','zinc',(-.206,y,foot+.045),(.055,.055,.09))
        o.box('post_base','zinc',(-.206,y,foot-.15),(.041,.041,.30))
    for z in (.604,.227,.124,-.124,-.274):
        channel(o,'rail',(-.247,LEFT-.020,z),(-.247,RIGHT+.020,z))
    main_switch(o)
    for y in (-.363,-.060):
        switch(o,y)
    o.box('wireway',CASE,(-.320,-.100,-.392),(.100,.920,.096))
    o.box('wireway_lid',CASE,(-.372,-.100,-.392),(.004,.914,.090))
    cable(o,[(-.630,-.373,-.126),(-.695,-.370,-.200),(-.710,-.365,-.400),(-.650,-.430,-.700),(-.560,-.500,-.980),(-.500,-.560,-1.200)])
    cable(o,[(-.630,-.070,-.126),(-.700,-.010,-.200),(-.725,.040,-.400),(-.670,.055,-.700),(-.590,.030,-.980),(-.500,-.020,-1.200)])
    # Everything was read from the lower edge of the main switch.
    for verts,_ in parts.values():
        verts[:] = [Vector(v)+here for v in verts]
    o.smooth |= {'conduit','cable','riser','riser_joint','stub','hose','operator','plug','socket','plug_ring','lever_grip','handle_grip'}


def main_switch(o):
    w,h,d = .433,.747,.185
    flat = dict(rotation=Matrix.Identity(3))
    o.box('main_case',CASE,(-.030-(d-.030)/2,0,h/2),(d-.030,w,h))
    o.box('main_seam','iron',(-.029,0,h/2),(.004,w-.012,h-.012))
    o.box('main_door',CASE,(-.014,0,h/2),(.028,w,h))
    # Pressed field of the door with rounded corners and edges.
    centre = Vector((0,.007,.385))
    for x,cut in ((0,0),(.022,.004),(.030,.014)):
        depth = {0:.022,.022:.008,.030:.004}[x]
        panel(o,'door_field',CASE,x,0,rectangle(.335-2*cut,.438-2*cut,.034-cut),depth=depth,origin=centre,**flat)
    o.box('main_notice','trim',(.0345,.004,.356),(.002,.098,.100))
    o.box('main_notice_head','iron',(.0347,.004,.418),(.002,.098,.024))
    o.box('main_danger','flasher_red',(.001,-.012,.722),(.002,.088,.020))
    for z in (.095,.655):
        o.box('hinge','metal',(-.030,-w/2-.004,z),(.022,.010,.055))
    # Operator on the right side; its handle stands up and out while the switch is off or on.
    side = w/2
    o.rod('operator',CASE,(-.095,side,.430),(-.095,side+.028,.430),.062,n=28)
    a,b = Vector((-.090,side+.034,.440)),Vector((-.045,side+.088,.590))
    o.rod('handle','aluminium',a,b,.012,n=12)
    o.rod('handle_grip','vermilion',a.lerp(b,.72),b+(b-a)*.12,.016,n=12)
    # Service conduits: metal at the top, white plastic below, and three empty stubs beside them.
    o.rod('riser','aluminium',(-.130,0,0),(-.130,0,-.270),.034,n=20)
    o.rod('riser_joint',PLASTIC,(-.130,0,-.260),(-.130,0,-.330),.044,n=24)
    o.rod('riser',PLASTIC,(-.130,0,-.330),(-.130,0,-1.300),.038,n=24)
    o.rod('riser',PLASTIC,(-.130,.145,0),(-.130,.145,-.235),.017,n=16)
    o.rod('riser_joint',PLASTIC,(-.130,.145,-.235),(-.130,.145,-.450),.031,n=20)
    for y,top in ((-.267,-.683),(-.145,-.718),(.100,-.610)):
        o.rod('stub',PLASTIC,(-.110,y,-1.300),(-.110,y,top-.012),.044,n=24)
        o.rod('stub',PLASTIC,(-.110,y,top-.012),(-.110,y,top),.044,.034,n=24)
    # Flexible conduit from the wireway to the transformer behind.
    o.tube('hose','bollard_grey',smooth([(-.320,.220,-.430),(-.315,.240,-.600),(-.300,.310,-.760),(-.290,.420,-.880),(-.290,.560,-.960),(-.300,.720,-1.000)]),.030,14)
