"""Buildings / gantry. Dimensions in metres.

Two square columns stand on a footing at each end, joined by ties and one
diagonal per bay. A box truss of steel angles rests on a beam between them.
Each face of the truss is a plain zigzag; the back face is shifted by one
node, so every node of one chord faces a node of the opposite chord.
Heights in the site data are MAP z, measured on photos of both drives that
were unrolled onto the faces of the truss and of the end frames.
"""
from mcity.blender.parts import Instance, Matrix, Vector, atan2, cos, ground, np, pi, sin
from components.traffic_lights.wire.model import curve, tube
from components.traffic_signs.overhead.model import guide_boards

TUBE = .254
CHORD, WEB, SHEET = .102, .076, .01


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


def angle(o, label, mat, a, b, face, leg, trim=0):
    """L-section from a to b: one leg flat on the face, the other behind it."""
    a, b = Vector(a), Vector(b)
    along = (b-a).normalized()
    a, b = a+along*trim, b-along*trim
    out = Vector(face)
    out = (out-along*out.dot(along)).normalized()
    side = along.cross(out)
    turn = Matrix((along,-side,out)).transposed()     # right-handed, so the faces point outward
    mid, length = (a+b)/2, (b-a).length
    o.box(label,mat,mid,(length,leg,SHEET),turn)
    o.box(label,mat,mid+side*(leg-SHEET)/2-out*(leg-SHEET)/2,(length,SHEET,leg),turn)


def footing(o, x, y0, y1, grade, seat):
    """Block with a slight batter."""
    low = min(grade,seat)-.35
    corners = [(-1,-1),(1,-1),(1,1),(-1,1)]
    mid, half = (y0+y1)/2, (y1-y0)/2
    points = [(x+a*(.40 if level==low else .38),mid+b*(half+(.47 if level==low else .45)),level)
              for level in (low,seat) for a,b in corners]
    o.add('footing','concrete',points,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])


def column(o, x, y, seat, top):
    o.box('column','metal',(x,y,(seat+top)/2),(TUBE,TUBE,top-seat))
    o.box('base_plate','zinc',(x,y,seat+.055),(.64,.64,.04))
    o.box('cap','zinc',(x,y,top+.01),(TUBE+.03,TUBE+.03,.02))
    half = TUBE/2
    for a in (-1,1):
        for b in (-1,1):
            # Two flared stiffeners per side, in line with the walls of the tube.
            wing = [(half,.075),(.305,.075),(.305,.09)]+[(half+.012+.17*(1-sin(t)),.45-.36*cos(t)) for t in np.linspace(.12,pi/2,8)]+[(half,.45)]
            prism(o,'stiffener','metal',[(x+a*u,y+b*(half-.02),seat+h) for u,h in wing],(0,1,0),.014)
            prism(o,'stiffener','metal',[(x+a*(half-.02),y+b*u,seat+h) for u,h in wing],(1,0,0),.014)
            o.post('anchor','metal',x+.24*a,y+.24*b,seat-.02,seat+.12,.016,n=8)
            o.post('nut','iron',x+.24*a,y+.24*b,seat+.004,seat+.034,.03,n=6)


def end(o, x, columns, top, seat, ties, beam, first):
    """End frame. The diagonals start under the beam at column `first`."""
    z = min(ground(o.start.x+x,o.start.y+y) for y in columns)-o.start.z
    footing(o,x,*columns,z,seat)
    for y in columns:
        column(o,x,y,seat,top)
    inner = (columns[0]+TUBE/2,columns[1]-TUBE/2)
    o.beam('beam','metal',(x,inner[0],beam),(x,inner[1],beam),.1,.2)
    for side,y in zip((1,-1),inner):
        o.box('bracket','metal',(x,y+side*.09,beam-.1),(.014,.18,.4))
    for h in ties:
        angle(o,'tie','zinc',(x,inner[0],h),(x,inner[1],h),(1,0,0),WEB)
    level, side = [beam-.1,*sorted(ties,reverse=True)], first
    for k,h in enumerate(level):
        # Bolted plate where two diagonals meet at the column.
        y, into = inner[side], 1-2*side
        low, high = (h-.4,h) if k==0 else (h-.28,h+.28)
        if k == len(level)-1:
            low = h
        o.box('gusset','metal',(x+.014,y+into*.09,(low+high)/2),(.012,.18,high-low))
        for v in np.arange(low+.06,high-.03,.11):
            for u in (.05,.11):
                o.rod('bolt','iron',(x+.018,y+into*u,v),(x+.032,y+into*u,v),.012,n=6)
        if k+1 < len(level):
            other = inner[1-side]
            o.beam('diagonal','gantry_brace',(x,y+into*.05,h-.24),(x,other-into*.05,level[k+1]+.18),.04,.1)
        side = 1-side
    return z


def lattice(o, truss):
    """Box truss from the two ends of the front top chord, its width and its depth."""
    a, b = (Vector(p)-o.start for p in truss['front'])
    along = (b-a).normalized()
    back = Vector((-along.y,along.x,0)).normalized()
    if back.y < 0:
        back.negate()
    up = Vector((0,0,1))
    def at(x, rear, low):
        """Node on a chord at MAP x."""
        t = (x-truss['front'][0][0])/(b.x-a.x)
        return a.lerp(b,t)+back*truss['width']*rear-up*truss['depth']*low
    x0, x1 = truss['front'][0][0], truss['front'][1][0]
    for rear in (0,1):
        for low in (0,1):
            face = back if rear else -back
            p, q = (at(x,rear,low) for x in truss['chords'])
            angle(o,'chord','metal',p,q,face,CHORD)
            for x in truss['splices']:
                # Bolted flanges where the shop lengths meet.
                s = at(x,rear,low)
                turn = Matrix.Rotation(atan2(along.y,along.x),3,'Z')
                for d in (-.022,.022):
                    o.box('splice','metal',s+along*d,(.018,.2,.24),turn)
                for u in (-.07,.07):
                    for v in (-.09,.09):
                        c = s+back*u+up*v
                        o.rod('splice_bolt','iron',c-along*.05,c+along*.05,.012,n=6)
    # Even nodes: front bottom and back top. Odd nodes: front top and back bottom.
    xs = [truss['node']+k*truss['pitch'] for k in range(truss['panels'])]
    nodes = [x0,*xs,x1]
    inset = back*.012
    for k,(x,y) in enumerate(zip(nodes,nodes[1:])):
        odd = (k-1)%2
        for rear in (0,1):
            face = back if rear else -back
            low = 1-odd if rear==0 else odd
            shift = -face*.014
            angle(o,'web','metal',at(x,rear,low)+shift,at(y,rear,1-low)+shift,face,WEB,.07)
        # Laterals of the top and bottom faces zigzag between the same nodes.
        for low in (0,1):
            rear = 1-odd if low==0 else odd
            angle(o,'lateral','metal',at(x,rear,low),at(y,1-rear,low),up if low==0 else -up,WEB*.85,.07)
    for k,x in enumerate(xs):
        odd = k%2
        angle(o,'sway','metal',at(x,0,1-odd),at(x,1,odd),along,WEB*.8,.09)
        for rear in (0,1):
            # Node plate: wide along the chord, narrowing towards the webs.
            low = 1-odd if rear==0 else odd
            into = up if low else -up
            face = back if rear else -back
            c = at(x,rear,low)-face*.004
            outline = [c+along*u+into*v for u,v in ((-.2,-.03),(.2,-.03),(.2,.06),(.11,.2),(-.11,.2),(-.2,.06))]
            prism(o,'node_plate','metal',outline,face,.01)
            for u in (-.13,-.08,.08,.13):
                p = c+along*u*(.95 if abs(u)>.1 else .9)+into*(.07 if abs(u)>.1 else .13)
                o.rod('bolt','iron',p+face*.004,p+face*.019,.011,n=6)
    for x in (x0,x1):
        for rear in (0,1):
            angle(o,'end_post','metal',at(x,rear,0),at(x,rear,1),along*(1 if x==x1 else -1),WEB)
        for low in (0,1):
            angle(o,'end_tie','metal',at(x,0,low),at(x,1,low),along*(1 if x==x1 else -1),WEB)
            o.rod('end_brace','metal',at(x,0,low)+inset,at(x,1,1-low)-inset,.017,n=8)
    return along, at


def gantry(x1,x2,y,top,frame):
    o = Instance('gantry',(x1,y,0))
    west,east = ([v-y for v in pair] for pair in frame['columns'])
    grade = None
    for k,(x,columns) in enumerate(((0,west),(x2-x1,east))):
        z = end(o,x,columns,top,frame['seats'][k],frame['ties'][k],frame['beam'],frame['first'][k])
        if grade is None:
            grade = z
    along, at = lattice(o,frame['truss'])
    # Packing between the beam and the lower chords.
    under = frame['beam']+.1
    for x in (0,x2-x1):
        for rear in (0,1):
            c = at(x+x1,rear,1)
            o.box('packing','metal',(c.x,c.y,(under+c.z-CHORD/2)/2),(.12,.12,max(.02,c.z-CHORD/2-under)))
    for h in frame['struts']:
        # Two pipes between the west columns carry the radio injectors.
        o.rod('strut','zinc',(.17,west[0],h),(.17,west[1],h),.021,n=10)
    for yy in west:
        # Cables from the radios run down the inside of the west columns.
        o.post('riser','wire',.17,yy,grade+1.0,top-.4,.02,n=8,path='equipment')
    for radius,run,clamps,face in frame['conduits']:
        # Bright conduit up one face of a column. It swings clear of the base at its foot.
        tube(o,'conduit','aluminium',curve([o.local(p) for p in run]),radius,16,'equipment')
        for cx,cy,z,*coupling in clamps:
            # Channel across the face of the column and a clip around the conduit.
            c = o.local((cx,cy,z))
            if coupling:
                o.post('coupling','zinc',c.x,c.y,c.z-.055,c.z+.055,radius+.007,n=16,path='equipment')
                continue
            o.box('channel','zinc',c+Vector((face*(radius+.012),0,0)),(.024,radius*2+.1,.04),path='equipment')
            o.post('clip','zinc',c.x,c.y,c.z-.014,c.z+.014,radius+.005,n=16,path='equipment')
    for x,yy,z,d,w,h,feed in frame.get('boxes',()):
        # Small box on the side of the base, fed from below. The conduit ends in a fitting beside it.
        q = Vector((x-x1,yy-y,z))
        o.box('small_box','white',q,(d,w,h),path='equipment')
        o.box('lid','white',q-Vector((d/2+.005,0,0)),(.01,w+.012,h+.012),path='equipment')
        o.box('fitting','cast_alloy',q+Vector((-.01,w/2+.045,.07)),(.06,.07,.13),path='equipment')
        o.post('feed','zinc',q.x,q.y-.06,ground(x,yy)-.15,z-h/2,feed,n=12,path='equipment')
    for outline,low,high,holes in frame.get('plates',()):
        # Drilled steel plate bolted to the side of a column, its outer edge slightly bent.
        path = [o.local((*p,0)) for p in outline]
        for p,q in zip(path,path[1:]):
            normal = Vector((q.y-p.y,p.x-q.x,0))
            prism(o,'drilled_plate','zinc',[(p.x,p.y,low),(q.x,q.y,low),(q.x,q.y,high),(p.x,p.y,high)],normal,.01,'equipment')
        for yy,z in holes:
            o.rod('hole','concrete',(path[0].x-.0056,yy-y,z),(path[0].x+.0056,yy-y,z),.011,n=12,path='equipment')
    for x,yy,foot,w,d,h,mat in frame['cabinets']:
        # Service boxes at the west end. Those at grade stand on a pad.
        q = Vector((x-x1,yy-y,ground(x,yy)+foot+h/2))
        o.box('cabinet',mat,q,(d,w,h),path='equipment')
        o.box('hood','zinc',q+Vector((0,0,h/2+.02)),(d+.05,w+.05,.04),path='equipment')
        for side in (-1,1):
            o.box('door',mat,q+Vector((side*(d/2+.006),0,0)),(.012,w-.06,h-.08),path='equipment')
        if foot<.2:
            o.box('pad','concrete',q-Vector((0,0,h/2+.02)),(d+.2,w+.2,.14),path='equipment')
        else:
            for v in (-.1,0,.1):
                o.post('cable','wire',q.x,q.y+v,q.z-h/2-.32,q.z-h/2,.012,n=6,path='equipment')
    o.finish()
    def reach(bx,by):
        front, back = (at(bx,rear,0).y+y for rear in (0,1))
        return min(abs(by-front),abs(by-back))
    guide_boards(frame['boards'],atan2(along.y,along.x),reach)
