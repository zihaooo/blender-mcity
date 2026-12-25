"""Square walk and highway columns, including their monitoring equipment."""
from .foundation import anchor, lean, pier
from mcity.blender.parts import Instance, Matrix, Vector, atan2, base, cos, direction, ground, pi, sin, site
from components.street_lamps.arm.model import long_mount, mount
from components.street_lamps.luminaire.model import area_light, roadway_light, tip
from components.misc.pole_hardware.model import guy, weatherhead


# Side of the square columns, and radius of the round ones at the base and at the top.
# Read from the column edges in July photos at six heights.
SIDE = .119
ROUND = (.1,.044)
RADIO = (.155,.099)
# Half side of the cover over the foot of the square and of the round columns.
COVER = (.1445,.165)
# Radius of the timber pole that carries radio 32, at the ground and at the top.
TIMBER = (.138,.089)


def column_top(i):
    """Height of column i above the ground at its axis. lamp_tops holds the MAP heights of the caps, read against the sky."""
    x,y,_ = site['street_lamps'][i-1]
    return site['lamp_tops'][i-1]-ground(x,y)-.031


def axis(i,z):
    """MAP x and y of the axis of column i at the MAP height z. It stands on its footing and leans to lamp_lean at its top."""
    x,y,_ = site['street_lamps'][i-1]
    foot,top = site['lamp_footings'][i-1] or ground(x,y),site['lamp_tops'][i-1]
    share = max(z-foot,0)/(top-foot)
    dx,dy = site['lamp_lean'][i-1]
    return Vector((x+dx*share,y+dy*share))


def plumb(i,x,y,parts):
    """Device rows of devices.json, given from an upright column at (x,y), as they belong on the measured axis of column i.

    A body keeps its distance from the column, because a bracket sets it, and its measured place across that direction.
    The cameras of a pair keep their measured places. follow() then moves the finished parts onto the leaning column."""
    out = []
    for kind,dx,dy,z,*opts in parts:
        opts = dict(opts[0]) if opts else {}
        shift = axis(i,z)-Vector((x,y))
        if kind == 'cameras':       # bands and mounts stand on the axis itself
            opts['cameras'] = [[q[0]-shift.x,q[1]-shift.y,*q[2:]] for q in opts['cameras']]
        else:
            yaw = direction(opts['bearing']) if 'bearing' in opts else atan2(dy,dx)
            way = Vector((cos(yaw),sin(yaw)))
            side = shift-way*shift.dot(way)
            dx,dy = dx-side.x,dy-side.y
            for key in ('cable','foot'):
                if key in opts:
                    opts[key] = [opts[key][0]-side.x,opts[key][1]-side.y,*opts[key][2:]]
            if 'bends' in opts:
                opts['bends'] = [[q[0]-side.x,q[1]-side.y,*q[2:]] for q in opts['bends']]
        out.append([kind,dx,dy,z,opts])
    return out


def follow(o,i):
    """Move the parts on column i from the upright column at the origin of o to the leaning one."""
    at = lambda z: Vector((*(axis(i,z+o.start.z)-o.start.xy),0))
    for verts,_ in o.parts.values():
        verts[:] = [Vector(p)+at(p[2]) for p in verts]
    for child in o.obj.children:
        child.location += at(child.location.z)


def half_width(i,z,top):
    """Distance from the axis to the face of column i at height z."""
    if i not in site['round_lamps']:
        return SIDE/2
    a,b = RADIO if i==24 else ROUND
    return a+(b-a)*min(max(z/top,0),1)


def pedestal(o,h,exposed,round_shaft,radius,shift=(0,0)):
    """Footing and foot of a column. shift: MAP x and y of the middle of the footing against the column."""
    pier(o,h,radius,depth=.3,centre=(o.inv@Vector((*shift,0))).xy)
    o.obj['base_style'] = 'open' if exposed else 'cover'
    if exposed:
        # Painted plate on four bolts, read from its corners and bolts in close views of lamps 4, 7 and 15.
        o.box('plate','lamp_column',(0,0,h+.075),(.258,.258,.02))
        for x in (-.1,.1):
            for y in (-.1,.1):
                anchor(o,x,y,h,h+.085,.01,plate=.02,end=.04)
        o.box('weld','lamp_column',(0,0,h+.09),(.133,.133,.01))
        return h+.085
    # Folded cover with a narrow top bevel, corner seam and retaining screws.
    half = COVER[round_shaft]
    o.box('shoe','lamp_column',(0,0,h+.069),(2*half,2*half,.138))
    corners = [(s*r,t*r,h+z) for z,r in ((.138,half),(.155,half-.0185))
               for s,t in ((1,1),(-1,1),(-1,-1),(1,-1))]
    o.add('shoulder','lamp_column',corners,[(3,2,1,0),(4,5,6,7)]+
          [(i,(i+1)%4,4+(i+1)%4,4+i) for i in range(4)])
    for s in (-1,1):
        o.box('joint','wire',(s*(half+.0005),0,h+.069),(.002,.003,.136))
        for t in (-1,1):
            o.rod('rivet','wire',(s*(half-.0005),.7*half*t,h+.105),(s*(half+.0035),.7*half*t,h+.105),.004,n=8)
    if round_shaft:
        o.post('socket','lamp_column',0,0,h+.155,h+.174,.112,n=24)
    return h+.154


# Columns with a dark area light on a long arm.
LONG_ARMS = {2, 3, 33, 35}


def conduit(o,top):
    """Riser pipe on the tall radio pole, with its bands. All other equipment is placed in devices.json."""
    yaw = direction(268)-direction(site['street_lamps'][23][2])
    way = Vector((cos(yaw),sin(yaw),0))
    for a,b,r in ((-.05,1.77,.039),(1.75,8.12,.032)):
        p,q = (way*(half_width(24,z,top)+r+.002)+Vector((0,0,z)) for z in (a,b))
        o.rod('conduit','zinc',p,q,r,n=20)
    for z in (1.1,1.92,3.15,5.1,6.2,7.85):
        o.post('strap','metal',0,0,z-.011,z+.011,half_width(24,z,top)+.005,n=24)
        r = .039 if z < 1.77 else .032
        o.rod('strap','metal',way*(half_width(24,z,top)+r+.002)+Vector((0,0,z-.011)),way*(half_width(24,z,top)+r+.002)+Vector((0,0,z+.011)),r+.004,n=20)


def timber(o,row):
    """Meter box, white riser and sidewalk guy of the timber pole. The radios are placed in devices.json."""
    x,y,z,bearing = row['box']
    p = o.local((x,y,z))
    out = p.xy.normalized()
    turn = Matrix.Rotation(atan2(out.y,out.x),3,'Z')
    o.box('junction','aluminium',p,(.12,.183,.175),turn)
    o.box('junction_lid','aluminium',p+turn@Vector((.063,0,0)),(.008,.193,.185),turn)
    o.post('riser','zinc',p.x,p.y,-.1,p.z-.08,.024)
    path = [o.local(q) for q in row['conduit']]
    for a,b in zip(path,path[1:]):
        o.rod('conduit','white',a,b,.027,n=20)
    up = (path[2]-path[1]).normalized()
    o.rod('coupling','white',path[1]-up*.05,path[1]+up*.05,.034,n=20)
    for z in (.3,2.9,4.2):
        q = path[0].lerp(path[1],(z-path[0].z)/(path[1].z-path[0].z)) if z<path[1].z else path[1].lerp(path[2],(z-path[1].z)/(path[2].z-path[1].z))
        o.rod('clamp','metal',q-up*.012,q+up*.012,.032,n=20)
    weatherhead(o,path[2],Vector((*path[2].xy,0)).normalized(),.027,.027)
    guy(o,row)


def weather_cover(o,z,face,reach,mat='metal',half=.072,wide=.092):
    """Socket on the rear side (-x) under a deep cover that also closes over a plug. face, reach: from the axis to its back and front."""
    seam = face+.4*(reach-face)
    for name,colour,start,end,h,w,cut in (('rear_socket','slate',face-.012,seam+.004,.78*half,.85*wide,0),('rear_cover',mat,seam,reach,half,wide,.45*half)):
        side = [(start,-h+cut/3),(start+cut/3,-h),(end-cut,-h),(end,-h+cut),(end,h-cut),(end-cut,h),(start+cut/3,h),(start,h-cut/3)] if cut else \
               [(start,-h),(end,-h),(end,h),(start,h)]
        n = len(side)
        o.add(name,colour,[(-x,y,z+q) for y in (-w/2,w/2) for x,q in side],
              [tuple(range(n)),tuple(range(2*n-1,n-1,-1)),*[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]])


def handhole(o,z,face,size,bearing):
    """Oval plate over the hand hole of the column. bearing: side of the column, in radians from the side of the light."""
    d = Vector((cos(bearing),sin(bearing),0))
    ring = [(size[0]/2*cos(a),size[1]/2*sin(a)) for a in (k*pi/12 for k in range(24))]
    side = Vector((-d.y,d.x,0))
    verts = [d*x+side*u*q+Vector((0,0,z+v*q)) for x,q in ((face-.012,1),(face+.006,1),(face+.011,.88)) for u,v in ring]
    n = len(ring)
    o.add('handhole','lamp_column',verts,[tuple(reversed(range(n))),tuple(range(2*n,3*n)),
          *[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(2) for i in range(n)]])


# Heights above the footing: front socket below the light, socket on the rear side, hand hole. Other ones stand in site.json.
FRONT, REAR, HANDHOLE = .425, .62, .43


def lamps():
    for i,(x,y,az) in enumerate(site['street_lamps'],1):
        o=Instance('lamp',base((x,y)),direction(az))
        long_arm=i in LONG_ARMS
        o.obj['variant']='radio' if i==24 else 'long_arm' if long_arm else 'cutoff'
        circular = i in site['round_lamps']
        top = column_top(i)
        if i==32:
            # The utility timber and riser are embedded directly in the verge.
            o.post('shaft','wood',0,0,-.35,top,*TIMBER,20)
            lean(o,site['lamp_lean'][i-1],0,top)
            timber(o,site['timber_pole'])      # its parts stand at places read in the photos
            o.obj['base_style']='embedded'
        else:
            h = site['lamp_footings'][i-1]-o.start.z
            bottom = pedestal(o,h,i in site['open_shoe_lamps'],circular,site['lamp_footing_radius'].get(str(i),.305),site['lamp_footing_shift'].get(str(i),(0,0)))
            if circular:
                o.post('shaft','zinc' if i==24 else 'lamp_column',0,0,bottom,top,*(RADIO if i==24 else ROUND),n=32)
            else:
                o.box('shaft','lamp_column',(0,0,(bottom+top)/2),(SIDE,SIDE,top-bottom))
            if circular:
                o.post('cap','slate',0,0,top-.002,top+.031,half_width(i,top,top)+.006,n=32)
            else:
                o.box('cap','slate',(0,0,top+.015),(SIDE+.004,SIDE+.004,.032))
            q = h+site['lamp_outlets'].get(str(i),FRONT)
            dx = half_width(i,q,top)
            # [front box, its lid, cover of the rear socket]. The rear ones are smoked plastic, dark in the shade.
            box,lid,rear = site['lamp_socket_colours'].get(str(i),('metal','zinc','slate'))
            o.box('outlet',box,(dx+.02,0,q),(.052,.079,.127))
            o.box('outlet_lid',lid,(dx+.052,0,q),(.014,.06,.092))
            if circular and i!=24:
                handhole(o,h+.5,half_width(i,h+.5,top),(.13,.19),-pi/2)
            if not circular:
                handhole(o,h+HANDHOLE,SIDE/2,(.09,.14),pi)
                weather_cover(o,h+site['lamp_sockets'].get(str(i),REAR),SIDE/2,.2,rear)
        if i not in (24,32):
            if long_arm:
                long_mount(o,top,cable=i!=2,ring=site['lamp_cable_rings'].get(str(i)))
                area_light(o,top)
            else:
                roadway_light(o,mount(o,top,half_width(i,top-.12,top),circular),top)
            tip(o,site['lamp_tilt'][i-1],(.075,0,top-.127),('lighting/arm','lighting/luminaire'))
        if i==24:
            conduit(o,top)
        if i!=32:
            lean(o,site['lamp_lean'][i-1],h,top)
        o.finish()
