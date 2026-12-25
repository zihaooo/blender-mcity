"""Backgrounds / buildings beyond the fence: simple shapes with the outlines, roofs and colours of the photos. Dimensions in metres.

All numbers are in layout/placements/far_buildings.json. Local X runs along the building, local Y away from the site, and z is a MAP height."""
import json

from mcity.blender.parts import Instance, Matrix, np, placements

SLAB = .28          # thickness of the pitched roofs at their edges

# Palette names by measured colour, against the asphalt in the July photos: grey-brown roof, dark grey sheets of the upper
# wall and the window panels, dull brown brick, the two pale walls, and the louvres.
ROOF,SHEET,BRICK,OFFICE,WHITE,LOUVRE = 'far_roof','slate','far_brick','store','aluminium','metal'


def prism(o, label, mat, section, a, b):
    """Closed body with a cross-section (y, z) between x = a and x = b."""
    n = len(section)
    area = sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(section,section[1:]+section[:1]))
    section = section if area > 0 else section[::-1]
    o.add(label,mat,[(x,y,z-o.start.z) for x in (a,b) for y,z in section],
          [tuple(range(n-1,-1,-1)),tuple(range(n,2*n)),*((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))])


def span(o, label, mat, x, y, z):
    """Box between two values on each axis."""
    x,y,z = sorted(x),sorted(y),sorted(z)
    o.box(label,mat,((x[0]+x[1])/2,(y[0]+y[1])/2,(z[0]+z[1])/2-o.start.z),(x[1]-x[0],y[1]-y[0],z[1]-z[0]))


def pitched(o, plan, foot, top):
    """Brick block under two roof slopes. The long slope rises above the short one and leaves a strip of upright metal between them.
    The four points of the roof are the short eave, the upper end of the short slope, the crest and the long eave."""
    (y0,z0),(y1,z1),(y2,z2),(y3,z3) = plan['roof']
    a,b = plan['ends']
    for label,(ye,ze),(yt,zt) in (('roof_short',(y0,z0),(y1,z1)),('roof_long',(y3,z3),(y2,z2))):
        section = [(ye,ze),(ye,ze+SLAB),(yt,zt),(yt,zt-SLAB)]
        prism(o,label,ROOF,section,a,b)
        for x in (a-.03,b):
            prism(o,'verge','iron',section,x,x+.03)
    short = lambda y: z0+(z1-SLAB-z0)*(y-y0)/(y1-y0)
    long = lambda y: z3+(z2-SLAB-z3)*(y-y3)/(y2-y3)
    front,rear = plan['walls']
    left,right = a+.35,b-.35
    out = 1 if y3 > y0 else -1                      # +1: the short slope faces the site
    s,l = (front+.25,rear) if out > 0 else (rear,front+.25)
    prism(o,'wall',BRICK,[(s,foot),(l,foot),(l,long(l)+.02),(y1,long(y1)+.02),(y1,z1-.1),(s,short(s)+.02)],left,right)
    span(o,'upper_wall',SHEET,(a+1.1,b-1.1),(y1-.03*out,y1+.02*out),(z1-.05,long(y1)))
    # Front to the site: brick piers with recessed brown panels between them, each with an upper and a lower pane.
    high = (short if out > 0 else long)(front)+.02
    edges = [left,*(x+s*.38 for x in plan['windows'] for s in (-1,1)),right]
    for p,q in zip(edges[::2],edges[1::2]):
        span(o,'pier',BRICK,(p,q),(front,front+.27),(foot,high))
    for x in plan['windows']:
        span(o,'panel',SHEET,(x-.38,x+.38),(front+.2,front+.27),(foot,high))
        for u,v in ((high-1.35,high-.1),(high-4.95,high-3.7)):
            span(o,'pane','zinc',(x-.26,x+.2),(front+.17,front+.21),(u,v))
    for x,side in ((left,-1),(right,1)):
        for y in plan['end_windows']:
            span(o,'panel',SHEET,(x,x+.03*side),(y-.48,y+.48),(foot,top))
            for u,v in ((top-1.35,top-.2),(top-4.6,top-3.45)):
                span(o,'pane','zinc',(x+.02*side,x+.045*side),(y-.4,y-.05),(u,v))


def brick(plan):
    foot = plan['foot']
    o = Instance('far_building',(*plan['at'],foot),plan['yaw'])
    for block in plan['blocks']:
        pitched(o,block,foot,plan['panel_top'])
    a,b,y,top = plan['porch']
    span(o,'porch',SHEET,(a,b),(y,1),(foot,top))
    # End of a roof that runs away from the site behind the rear block.
    x0,z0,x1,z1,near,far = plan['east_roof']
    v = [(x,y,z-foot) for y in (near,far) for x,z in ((x0,z0),(x0,z0+SLAB),(x1,z1),(x1,z1-SLAB))]
    o.add('roof_east',ROOF,v,[(0,1,2,3),(7,6,5,4),*((i+4,(i+1)%4+4,(i+1)%4,i) for i in range(4))])
    span(o,'wall_east',BRICK,(x1,x0-.9),(near+.35,far),(foot,z0+.1))
    o.finish()


def office(plan):
    """One storey under a flat roof with a high edge. The south end is a glazed hall behind posts."""
    foot,floor = plan['foot'],plan['floor']
    o = Instance('far_building',(*plan['at'],foot),plan['yaw'])
    length,depth,low,high = plan['roof']
    a,b,front,back = plan['wall']
    span(o,'roof',OFFICE,(0,length),(0,depth),(low,high))
    span(o,'wall',OFFICE,(a,b),(front,back),(foot,low))
    gate,jamb,door = plan['gate'],plan['jamb'],plan['door']
    for x in np.arange(a+.2,b,.36):
        if not (gate[0]-.05 < x < jamb[1]+.05 or door[0]-.05 < x < door[1]+.05):
            span(o,'rib',OFFICE,(x-.03,x+.03),(front-.03,front),(foot,low))
    for y in np.arange(front+.2,back,.36):
        span(o,'rib',OFFICE,(a-.03,a),(y-.03,y+.03),(foot,low))
    span(o,'gate_frame','slate',(gate[0]-.05,gate[1]),(front-.012,front),(floor,gate[2]+.05))
    span(o,'gate',OFFICE,gate[:2],(front-.025,front),(floor,gate[2]))
    span(o,'jamb','iron',jamb,(front-.02,front),(floor,gate[2]+.1))
    span(o,'door','slate',door[:2],(front-.03,front),(floor,door[2]))
    # South end: a hall behind brown posts. Its sides look closed; on the south one sees through the upper panes.
    end = plan['porch']
    span(o,'slab','concrete',(b,end+.1),(front-.05,back),(foot,floor+.05))
    span(o,'lintel','iron',(b,end),(front,back),(low-.35,low))
    for y0,y1 in ((front+.03,front+.08),(back-.08,back-.03)):
        span(o,'side','bronze',(b,end),(y0,y1),(floor,low-.35))
    for x in (b+1.35,end-.06):
        span(o,'post','weathered_wood',(x-.06,x+.06),(front,front+.12),(floor,low))
    posts = np.linspace(front+.06,back-.06,8)
    for y in posts:
        span(o,'post','weathered_wood',(end-.12,end),(y-.06,y+.06),(floor,low))
    sill = plan['sill']
    span(o,'lower_front','bronze',(end-.08,end-.03),(front+.08,back-.08),(floor,sill))
    for y0,y1 in zip(posts,posts[1:]):
        span(o,'glass','glass_bronze',(end-.07,end-.05),(y0+.06,y1-.06),(sill,low-.35))
    x,y,top = plan['vent']
    z = lambda v: v-foot
    o.post('vent','zinc',x,y,z(high),z(top-.3),.3,n=20)
    o.post('vent','zinc',x,y,z(top-.3),z(top),.36,n=20)
    x,y,top = plan['tripod']
    for k in range(3):
        o.rod('mast','metal',(x+.42*np.cos(2.1*k),y+.42*np.sin(2.1*k),z(high)),(x,y,z(top-.5)),.022,n=6)
    o.post('mast','trim',x,y,z(top-.85),z(top-.12),.045,n=8)
    o.box('camera','iron',(x,y,z(top-.07)),(.2,.2,.18))
    x,y,top = plan['mast']
    o.post('mast','metal',x,y,z(high),z(top),.03,n=8)
    o.box('radio','trim',(x,y,z(high+.42)),(.24,.34,.42))
    o.box('radio','trim',(x,y,z(top-.45)),(.14,.16,.7))
    x,y,top = plan['lamp']
    o.box('lamp','white',(x,y,z((high+top)/2)),(.3,.45,top-high))
    o.finish()


def laboratory(plan):
    """Tall white block with a louvred plant room on its roof."""
    foot = plan['foot']
    o = Instance('far_building',(*plan['at'],foot),plan['yaw'])
    a,b,front,back,top = plan['block']
    step,higher = plan['step']
    x0,x1,_,high = plan['band']
    span(o,'wall',WHITE,(a,step),(front,back),(foot,top))
    # The north side is open below a deep beam, with glass behind it.
    span(o,'wall',WHITE,(step,b-2.2),(front,back),(foot,higher))
    span(o,'wall',WHITE,(b-2.2,b),(front,front+x0),(foot,higher))
    span(o,'wall',WHITE,(b-2.2,b),(front+x0,back),(high,higher))
    span(o,'glass_wall','siding',(b-2.2,b-2.1),(front+x0,front+x1),(foot,high))
    p,q,u,v = plan['panel']
    span(o,'panel_frame','slate',(p-.12,q+.12),(front-.03,front),(u-.12,v+.12))
    span(o,'panel',WHITE,(p,q),(front-.06,front),(u,v))
    a,b,front,back,low,high = plan['upper']
    span(o,'plant_room',LOUVRE,(a+.15,b-.15),(front+.15,back-.15),(low,high-.05))
    pitch = (high-low)/10
    for k in range(10):
        v = low+(k+.5)*pitch-foot
        o.box('louvre',LOUVRE,((a+b)/2,front+.1,v),(b-a,.03,pitch*.9),Matrix.Rotation(.25,3,'X'))
        for x,s in ((a+.1,1),(b-.1,-1)):
            o.box('louvre',LOUVRE,(x,(front+back)/2,v),(.03,back-front,pitch*.9),Matrix.Rotation(-.25*s,3,'Y'))
    a,b,front,back,top = plan['rear']
    span(o,'rear_room',LOUVRE,(a,b),(front,back),(low,top))
    o.finish()


def steel_hall(plan):
    """Long hall of ribbed sheet under a flat gable. Local X runs south along its east wall, local Y points east."""
    foot = plan['foot']
    o = Instance('far_building',(*plan['at'],foot),plan['yaw'])
    n,w,r,edge = plan['length'],-plan['width'],-plan['ridge'],plan['fascia']
    east,top,west = plan['eaves']
    prism(o,'wall','siding',[(0,foot),(0,east-.05),(r,top-.05),(w,west-.05),(w,foot)],0,n)
    # The roof stands out a little, with a pale edge all round.
    prism(o,'roof','aluminium',[(.12,east-edge),(.12,east),(r,top),(w-.12,west),(w-.12,west-edge),(r,top-edge)],-.12,n+.12)
    for x in (-.15,n+.12):
        prism(o,'fascia','white',[(.15,east-edge),(.15,east+.02),(r,top+.02),(w-.15,west+.02),(w-.15,west-edge),(r,top-edge)],x,x+.03)
    for y,z in ((.12,east),(w-.15,west)):
        span(o,'fascia','white',(-.12,n+.12),(y,y+.03),(z-edge,z+.02))
    for x in plan['joints']:
        span(o,'downspout','slate',(x-.07,x+.07),(0,.08),(foot,east-edge))
    for y in plan['end_joints']:
        span(o,'downspout','slate',(-.08,0),(y-.07,y+.07),(foot,east))
    for x,y in plan['vents']:
        z = east+(top-east)*y/r-foot
        o.post('vent','trim',x,y,z-.1,z+plan['vent'],.08,n=10)
    o.finish()


def blocks(plan):
    """Plain buildings far away: boxes, rows of windows and one pitched roof."""
    foot = plan['foot']
    o = Instance('far_building',(*plan['at'],foot),plan['yaw'])
    for mat,a,b,front,back,top in plan['parts']:
        span(o,'wall',mat,(a,b),(front,back),(foot,top))
    for a,b,y,low,high in plan.get('bands',()):
        span(o,'window','window',(a,b),(y-.05,y+.04),(low,high))
    for a,b,x,low,high in plan.get('side_bands',()):
        span(o,'window','window',(x-.04,x+.05),(a,b),(low,high))
    if 'gable' in plan:
        a,b,back,front,eave,top = plan['gable']
        v = [(x,y,z-foot) for y in (back,front) for x,z in ((a,eave),((a+b)/2,top),(b,eave))]
        o.add('gable','white',v,[(2,1,0),(3,4,5),(4,3,0,1),(5,4,1,2),(3,5,2,0)])
    o.finish()


def far_buildings():
    plan = json.loads((placements/'far_buildings.json').read_text())
    brick(plan['brick'])
    office(plan['office'])
    laboratory(plan['laboratory'])
    steel_hall(plan['steel_hall'])
    for name in ('west_hall','grey_office','campus_entrance','brick_offices'):
        blocks(plan[name])
