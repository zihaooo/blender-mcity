"""Buildings / gantry. Dimensions in metres.

Two square columns stand on a footing at each end, joined by a rolled beam,
ties and one diagonal per bay, which are bolted to plates on the columns.
The beam carries a box truss. Its chords are square tubes with bolted flanges
where the shop lengths meet. Webs, laterals and cross diagonals are single
angles, bolted to plates that are welded to the chords.
Each face of the truss is a plain zigzag; the back face is shifted by one
node, so every node of one chord faces a node of the opposite chord.
Heights in the site data are MAP z, fitted to photos of both drives.
"""
from mcity.blender.parts import Instance, Matrix, Vector, atan2, cos, ground, np, pi, sin
from components.traffic_control.signal.wire.model import curve, tube
from components.traffic_control.sign.guide.overhead import guide_boards

TUBE = .254
CHORD, SPLICE, DEEP = .1016, .254, .2               # side of a chord, of its flanges, height of the beam
# Angles of the end frames: bolted leg, free leg, way behind the middle of the plate, bolt line to heel.
TIE, BRACE, ROD = (.089,.089,.0069,.0445), (.127,.1016,.0069,.0635), (.051,.051,.0069,.025)
SHEET, PLATE = .008, .0127
UP = Vector((0,0,1))


def prism(o, label, mat, outline, normal, thick, path=None):
    """Plate with a flat outline, centred on the outline's plane."""
    pts = [Vector(p) for p in outline]
    shift = Vector(normal).normalized()*thick/2
    area = sum((a.cross(b) for a,b in zip(pts,pts[1:]+pts[:1])),Vector())
    if area.dot(shift) < 0:
        pts.reverse()
    n = len(pts)
    faces = [tuple(reversed(range(n))),tuple(range(n,2*n))]
    faces += [(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
    o.add(label,mat,[p-shift for p in pts]+[p+shift for p in pts],faces,path)


def bar(o, label, mat, a, b, outline, u, v):
    """Straight member from a to b with the cross-section `outline`, given along the directions u and v."""
    a, b, u, v = Vector(a), Vector(b), Vector(u), Vector(v)
    prism(o,label,mat,[(a+b)/2+u*p+v*q for p,q in outline],b-a,(b-a).length)


def angle(o, label, mat, a, b, face, heel, wide, deep, seat, gauge, trim=0):
    """L-section whose bolt line runs from a to b.

    One leg lies flat, `seat` behind the line as seen from `face`. The other leg stands behind it,
    along the edge that points to `heel`."""
    a, b = Vector(a), Vector(b)
    along = (b-a).normalized()
    face = Vector(face)
    face = (face-along*face.dot(along)).normalized()
    side = along.cross(face)
    if side.dot(Vector(heel)) < 0:
        side.negate()
    outline = [(gauge,-seat),(gauge-wide,-seat),(gauge-wide,-seat-SHEET),(gauge-SHEET,-seat-SHEET),(gauge-SHEET,-seat-deep),(gauge,-seat-deep)]
    bar(o,label,mat,a+along*trim,b-along*trim,outline,side,face)
    return along


def hollow(size, radius=.014, n=3):
    """Outline of a square tube with rounded corners."""
    h = size/2-radius
    return [(a*h+radius*cos(t0+pi/2*i/n),b*h+radius*sin(t0+pi/2*i/n))
            for a,b,t0 in ((1,1,0),(-1,1,pi/2),(-1,-1,pi),(1,-1,3*pi/2)) for i in range(n+1)]


def bolt(o, p, axis, out=.022, back=.012, r=.0165):
    """Hexagon head or nut on a plate, with its shank: `out` along the axis from p, `back` behind it."""
    o.rod('bolt','iron',p-axis*back,p+axis*out,r,n=6)


def footing(o, x, y0, y1, grade, seat):
    """Block that widens by a tenth of its depth. All four are alike."""
    low = min(grade,seat)-.35
    corners = [(-1,-1),(1,-1),(1,1),(-1,1)]
    mid, half = (y0+y1)/2, (y1-y0)/2+.41
    points = [(x+a*(.33+more),mid+b*(half+more),level)
              for level,more in ((low,(seat-low)/10),(seat,0)) for a,b in corners]
    o.add('footing','concrete',points,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])


def column(o, x, y, seat, top):
    outline = hollow(TUBE,.025)
    bar(o,'column','metal',(x,y,seat),(x,y,top),outline,(1,0,0),(0,1,0))
    o.box('base_plate','zinc',(x,y,seat+.055),(.64,.64,.04))
    o.box('cap','zinc',(x,y,top+.005),(TUBE,TUBE,.01))
    half = TUBE/2
    for a in (-1,1):
        for b in (-1,1):
            # Two flared stiffeners per side, in line with the walls of the tube.
            wing = [(half,.075),(.305,.075),(.305,.09)]+[(half+.012+.17*(1-sin(t)),.45-.36*cos(t)) for t in np.linspace(.12,pi/2,8)]+[(half,.45)]
            prism(o,'stiffener','metal',[(x+a*u,y+b*(half-.02),seat+h) for u,h in wing],(0,1,0),.014)
            prism(o,'stiffener','metal',[(x+a*(half-.02),y+b*u,seat+h) for u,h in wing],(1,0,0),.014)
            o.post('anchor','metal',x+.24*a,y+.24*b,seat-.02,seat+.12,.016,n=8)
            o.post('nut','iron',x+.24*a,y+.24*b,seat+.004,seat+.034,.03,n=6)


def end(o, x, columns, top, seat, beam, frame, chords, inward):
    """End frame. The plates on the columns face the road (`inward` along x); ties and braces are bolted to their far side."""
    z = min(ground(o.start.x+x,o.start.y+y) for y in columns)-o.start.z
    footing(o,x,*columns,z,seat)
    for y in columns:
        column(o,x,y,seat,top)
    road = Vector((inward,0,0))
    inner = (columns[0]+TUBE/2,columns[1]-TUBE/2)
    def at(side, u, h, out=0):
        """Point beside the inner face of a column (0 south, 1 north), at height h."""
        return Vector((x+out*inward,inner[side]+u*(1-2*side),h))
    def plate(side, width, low, high):
        prism(o,'gusset','metal',[at(side,u,h) for u,h in ((0,low),(width,low),(width,high),(0,high))],road,PLATE)
    # Rolled beam between the columns, on a plate at each of them.
    b, h, web, flange = .0825, DEEP/2, .004, .012
    outline = [(-b,-h),(b,-h),(b,flange-h),(web,flange-h),(web,h-flange),(b,h-flange),(b,h),(-b,h),(-b,h-flange),(-web,h-flange),(-web,flange-h),(-b,flange-h)]
    bar(o,'beam','gantry_brace',at(0,.012,beam),at(1,.012,beam),outline,(1,0,0),UP)
    for y in chords:
        # Two bolts bent over the chord hold it on the beam.
        r, level = CHORD/2+.012, beam+h+CHORD-.02
        for side in (-1,1):
            path = [(y-r,beam+h-.04),*((y-r*cos(t),level+.03*sin(t)) for t in np.linspace(0,pi,9)),(y+r,beam+h-.04)]
            o.tube('u_bolt','aluminium',[(x+side*.05,u,v) for u,v in path],.009,8)
    for side,low,high in frame['plates']:
        plate(side,.21,low,high or beam+h-.01)
    for y in (0,1):
        for h in frame.get('lugs',()):
            o.box('lug','metal',at(y,-TUBE/2,h,TUBE/2+.02),(.06,.012,.15))
    for level,side,mat in frame['ties']:
        # An angle between the plate of a brace and a small plate at column `side`.
        plate(side,.155,level-.058,level+.058)
        angle(o,'tie',mat,at(0,.03,level),at(1,.03,level),road,UP,*TIE)
        for q,us in ((side,(.055,.12)),(1-side,(.085,.15))):
            for u in us:
                bolt(o,at(q,u,level,PLATE/2),road)
    for south,north,mat in frame['braces']:
        p, q = at(0,.12,south), at(1,.12,north)
        along = angle(o,'diagonal',mat,p,q,road,(0,frame['heel'],0),*BRACE,-.085)
        across = road.cross(along)
        for c in (p,q):
            for a in (-.0325,.0325):
                for d in (-.0325,.0325):
                    bolt(o,c+along*a+across*d+road*PLATE/2,road)
    return z


def lattice(o, truss):
    """Box truss from the axis of the front top chord between the end posts, its width, its depth,
    its rise at midspan (`camber`) and the height by which the back chords lie lower (`fall`).
    `web`, `lateral` and `sway` describe the angles: width of the bolted leg, width of the free leg, way from the heel to the bolt line.
    The last number of `sway` is the side of the plates on which they lie: 1 west, -1 east."""
    a, b = (Vector(p)-o.start for p in truss['front'])
    along = (b-a).normalized()
    back = Vector((-along.y,along.x,0)).normalized()
    if back.y < 0:
        back.negate()
    x0, x1 = truss['front'][0][0], truss['front'][1][0]
    def at(x, rear, low):
        """Axis of a chord at MAP x."""
        t = (x-x0)/(x1-x0)
        return a.lerp(b,t)+back*truss['width']*rear+UP*(4*truss['camber']*t*(1-t)-truss['depth']*low-truss['fall']*rear)
    into = lambda low: UP if low else -UP             # from a chord towards the middle of the truss
    inside = lambda rear: -back if rear else back
    turn = Matrix((along,back,along.cross(back))).transposed()
    for rear in (0,1):
        for low in (0,1):
            # The shop lengths are straight; the camber lies in the flanged joints.
            stops = [truss['chords'][0],*truss['splices'],truss['chords'][1]]
            for x,y in zip(stops,stops[1:]):
                bar(o,'chord','metal',at(x,rear,low),at(y,rear,low),hollow(CHORD),back,UP)
            for x in truss['splices']:
                s = at(x,rear,low)
                for side in (-1,1):
                    o.box('splice','metal',s+along*side*.017,(.0325,SPLICE,SPLICE),turn)
                for u in (-.09,.09):
                    for v in (-.09,.09):
                        c = s+back*u+UP*v
                        o.rod('splice_bolt','iron',c-along*.053,c+along*.053,.0165,n=6)
    def plate(c, out, normal, w0, w1, reach):
        """Plate in the middle plane of a chord, from its wall outward."""
        prism(o,'node_plate','metal',[c+along*u+out*v for u,v in ((w0,CHORD/2-.006),(w1,CHORD/2-.006),(w1,CHORD/2+reach),(w0,CHORD/2+reach))],normal,PLATE)
    def corner(c, rear, low, size):
        """Plate across the truss in the corner between the two others."""
        prism(o,'node_plate','metal',[c+into(low)*u+inside(rear)*v for u,v in ((.007,CHORD/2-.006),(.007,size),(size/2,size),(size,size/2),(size,.007),(CHORD/2-.006,.007))],along,PLATE)
    steel = lambda *key: 'gantry_brace' if list(key) in truss['weathered'] else 'metal'
    def member(label, a, b, face, heel, wide, deep, gauge, mat='metal', first=.17):
        """Angle between two nodes, bolted to the far side of their plates. `first` is the way from a node to its first bolt."""
        way = angle(o,label,mat,a,b,face,heel,wide,deep,PLATE/2+.0005,gauge,first-.045)
        for node,out in ((a,way),(b,-way)):
            for d in (first,first+.066):
                bolt(o,node+out*d+face*PLATE/2,face)
    web, web_free, web_line = truss['web']
    lateral, lateral_free, lateral_line = truss['lateral']
    sway, sway_free, sway_line, side = truss['sway']
    # Even nodes: front bottom and back top. Odd nodes: front top and back bottom.
    xs = [truss['node']+k*truss['pitch'] for k in range(truss['panels'])]
    nodes = [x0,*xs,x1]
    for k,(x,y) in enumerate(zip(nodes,nodes[1:])):
        for rear in (0,1):
            low = (k+rear)%2
            member('web',at(x,rear,low),at(y,rear,1-low),-inside(rear),UP,web,web_free,web_line,steel(k,rear))
        for low in (0,1):
            # Laterals lie above the upper plates and below the lower ones, their free leg away from the truss.
            rear = (k+low)%2
            member('lateral',at(x,rear,low),at(y,1-rear,low),into(low),-back,lateral,lateral_free,lateral_line,first=.205)
    for k,x in enumerate(xs):
        for rear in (0,1):
            low = (k+1+rear)%2
            c = at(x,rear,low)
            plate(c,into(low),back,-.19,.19,truss['node_plate'])
            plate(c,inside(rear),UP,-.19,.19,truss['node_plate'])
            corner(c,rear,low,.24)
        angle(o,'sway','metal',at(x,0,(k+1)%2),at(x,1,k%2),along*side,-UP,sway,sway_free,PLATE/2+.0005,sway_line,.12)
    for x,out,k in ((x0,-along,0),(x1,along,len(xs)+1)):
        s, reach = out.x, truss['end_plate']
        for rear in (0,1):
            face, last = -inside(rear), (k+rear)%2
            for low in (0,1):
                # The plate at the end of the last web is wider.
                c = at(x,rear,low)
                plate(c,into(low),back,*sorted((-.195*s if low==last else -.08*s,.06*s)),reach)
                plate(c,inside(rear),UP,*sorted((-.19*s,.06*s)),truss['node_plate'])
                corner(c,rear,low,.24)
                for d in (.1,.034):
                    bolt(o,c+into(low)*(CHORD/2+reach-d)+face*PLATE/2,face)
            p, q = (at(x,rear,low)+into(low)*(CHORD/2+reach-.145) for low in (0,1))
            angle(o,'end_post',steel('post',k,rear),p,q,face,out,web,web_free,PLATE/2+.0005,web_line)
        for low in (0,1):
            angle(o,'end_tie','metal',at(x,0,low),at(x,1,low),into(low),out,lateral,lateral_free,PLATE/2+.0005,lateral_line,.13)
            angle(o,'end_brace','metal',at(x,0,low),at(x,1,1-low),-out if low else out,UP,*ROD,.18)
    return along, at


def gantry(x1,x2,y,top,frame):
    o = Instance('gantry',(x1,y,0))
    o.smooth |= {'column','chord','u_bolt','conduit','cable','riser','strut'}
    west,east = ([v-y for v in pair] for pair in frame['columns'])
    along, at = lattice(o,frame['truss'])
    grade = None
    for k,(x,columns) in enumerate(((0,west),(x2-x1,east))):
        lower = [at(x+x1,rear,1) for rear in (0,1)]
        z = end(o,x,columns,top+frame['caps'][k],frame['seats'][k],min(p.z for p in lower)-(CHORD+DEEP)/2,frame['ends'][k],[p.y for p in lower],1-2*k)
        if grade is None:
            grade = z
        for rear,yy in enumerate(columns if 'seat_plate' in frame['truss'] else ()):
            # The upper chord rests on an upright plate that is welded to the inner face of the column.
            c, inward = at(x+x1,rear,0), 1-2*rear
            near, far = yy+inward*(TUBE/2-.004), c.y+inward*CHORD/2
            low, high = c.z-frame['truss']['seat_plate'], c.z-CHORD/2
            prism(o,'seat_plate','metal',[(x,near,low),(x,far,low),(x,far,high),(x,near,high)],(1,0,0),PLATE)
    for h in frame['struts']:
        # Two pipes between the west columns carry the radio injectors.
        o.rod('strut','zinc',(.17,west[0],h),(.17,west[1],h),.021,n=10)
    for yy in west if frame['risers'] else ():
        # Cables from the radios run down the road side of the west columns, in a guard that ends above the boxes.
        low, high = frame['risers']
        face = TUBE/2
        guard = [(-.065,0),(-.065,.045),(-.045,.065),(.045,.065),(.065,.045),(.065,0)]
        bar(o,'guard','zinc',(face,yy,low),(face,yy,high),guard,(0,1,0),(1,0,0))
        for v in (-.045,-.0225,0,.0225,.045):
            tube(o,'riser','wire',curve([(face+.03,yy+v*.8,low+.05),(face+.03,yy+v*.7,low-.12),(face+.03,yy+v,low-.6),(face+.035,yy+v,grade+.75)]),.011,8,'utility/power')
        for z in np.arange(low+.25,high,.9):
            o.box('strap','iron',(face+.033,yy,z),(.069,.134,.012),path='utility/power')
    for radius,run,clamps,face in frame['conduits']:
        # Bright conduit up one face of a column. It swings clear of the base at its foot.
        tube(o,'conduit','aluminium',curve([o.local(p) for p in run]),radius,16,'utility/power')
        for cx,cy,z,*coupling in clamps:
            # Channel across the face of the column and a clip around the conduit.
            c = o.local((cx,cy,z))
            if coupling:
                o.post('coupling','zinc',c.x,c.y,c.z-.055,c.z+.055,radius+.007,n=16,path='utility/power')
                continue
            o.box('channel','zinc',c+Vector((face*(radius+.012),0,0)),(.024,radius*2+.1,.04),path='utility/power')
            o.post('clip','zinc',c.x,c.y,c.z-.014,c.z+.014,radius+.005,n=16,path='utility/power')
    for x,yy,z,d,w,h,feed in frame.get('boxes',()):
        # Small box on the side of the base, fed from below. The conduit ends in a fitting beside it.
        q = Vector((x-x1,yy-y,z))
        o.box('small_box','white',q,(d,w,h),path='utility/power')
        o.box('lid','white',q-Vector((d/2+.005,0,0)),(.01,w+.012,h+.012),path='utility/power')
        o.box('fitting','cast_alloy',q+Vector((-.01,w/2+.045,.07)),(.06,.07,.13),path='utility/power')
        o.post('feed','zinc',q.x,q.y-.06,ground(x,yy)-.15,z-h/2,feed,n=12,path='utility/power')
    for outline,low,high,holes in frame.get('plates',()):
        # Drilled steel plate bolted to the side of a column, its outer edge slightly bent.
        path = [o.local((*p,0)) for p in outline]
        for p,q in zip(path,path[1:]):
            normal = Vector((q.y-p.y,p.x-q.x,0))
            prism(o,'drilled_plate','zinc',[(p.x,p.y,low),(q.x,q.y,low),(q.x,q.y,high),(p.x,p.y,high)],normal,.01,'utility/power')
        for yy,z in holes:
            o.rod('hole','concrete',(path[0].x-.0056,yy-y,z),(path[0].x+.0056,yy-y,z),.011,n=12,path='utility/power')
    for x,yy,low,w,d,h,mat in frame['cabinets']:
        # Service boxes at the west end. The large one stands on a pad, the others hang on the frame.
        q = Vector((x-x1,yy-y,low+h/2))
        o.box('cabinet',mat,q,(d,w,h),path='utility/power')
        o.box('hood',mat,q+Vector((0,0,h/2+.006)),(d+.03,w+.02,.012),path='utility/power')
        for side in (-1,1):
            o.box('door',mat,q+Vector((side*(d/2+.005),0,0)),(.01,w-.03,h-.03),path='utility/power')
        floor = ground(x,yy)
        if low-floor < .2:
            o.box('pad','concrete',(q.x,q.y,(floor-.2+low)/2),(d+.2,w+.2,low-floor+.2),path='utility/power')
    for x,yy,low,high in frame.get('rails',()):
        o.box('rail','zinc',(x-x1,yy-y,(low+high)/2),(.041,.041,high-low),path='utility/power')
    for radius,count,pitch,run in frame['cables']:
        # Row of cables, side by side along y.
        for k in range(count):
            shift = Vector((0,pitch*(k-(count-1)/2),0))
            tube(o,'cable','wire',curve([o.local(p)+shift for p in run]),radius,8,'utility/power')
    o.finish()
    def reach(bx,by):
        front, back = (at(bx,rear,0).y+y for rear in (0,1))
        return min(abs(by-front),abs(by-back))
    guide_boards(frame['boards'],atan2(along.y,along.x),reach)
