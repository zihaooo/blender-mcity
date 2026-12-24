"""Boxes, cable channels and cables strapped to a steel signal pole.

pole_boxes in site.json, one row per part: support, kind, then dx and dy from the pole axis (m, MAP axes) and
MAP z. A box has its centre, compass bearing of its front and size (depth, width, height). A channel and a cable
have their points. A band has its height, and a clamp holds the cable run.
"""
from mcity.blender.parts import Instance, Matrix, Vector, direction, np, site
from components.traffic_signs.guide.mast import shaft


def smooth(points, steps=6):
    """Catmull-Rom curve through the points."""
    p = [Vector(q) for q in points]
    p = [2*p[0]-p[1],*p,2*p[-1]-p[-2]]
    run = [p[1]]
    for a,b,c,d in zip(p,p[1:],p[2:],p[3:]):
        for t in np.arange(1,steps+1)/steps:
            run.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return run


def box(o, kind, centre, bearing, size):
    d,w,h = size
    rot = Matrix.Rotation(direction(bearing),3,'Z')
    at = lambda x,y,z: centre+rot @ Vector((x,y,z))
    part = lambda label,mat,x,y,z,s: o.box(label,mat,at(x,y,z),s,rot)
    if kind=='switch':
        part('case','aluminium',-.006,0,0,(d-.012,w-.008,h-.008))
        part('cover','aluminium',d/2-.005,0,0,(.01,w,h))
        part('label','trim',d/2+.0005,0,.02,(.001,w*.42,h*.3))
        part('hub','metal',-.01,.02,-h/2-.012,(.05,.05,.024))
        lever = w/2+.012
        part('switch_base','metal',.01,lever-.005,h*.18,(.05,.016,.12))
        o.rod('lever','hydrant_red',at(.012,lever,h*.16),at(.04,lever+.03,h*.3),.011,n=10)
    elif kind=='junction':
        part('case','trim',-d/4,0,0,(d/2-.012,w,h))
        part('lid','trim',d/4-.004,0,0,(d/2-.008,w-.03,h-.03))
        part('seam','trim',-.002,0,0,(.018,w+.018,h+.018))
        for z in (-.12,-.04,.04,.12):
            for s in (-1,1):
                part('latch','trim',-d/2+.03,s*(w/2+.007),z,(.045,.02,.03))
        for s in (-1,1):
            part('lid_panel','trim',d/2-.006,s*(w-.03)/4,-.005,(.006,(w-.07)/2,h-.08))
        part('ridge','trim',-.002,0,h/2+.016,(.02,.05,.02))
        part('gland_plate','iron',-.02,0,-h/2-.012,(.12,w-.06,.026))
        part('bracket','aluminium',-d/2-.035,0,0,(.08,.09,h*.72))
    elif kind=='radio':
        part('plate','aluminium',-d/2+.004,0,0,(.008,w+.05,h+.05))
        part('case','trim',.012,0,0,(d-.03,w,h-.01))
        for i in range(6):
            for s in (-1,1):
                part('fin','trim',-d/2+.018+i*.011,s*(w/2+.006),0,(.004,.014,h-.03))
        part('bracket','aluminium',-d/2-.012,0,0,(.03,.14,h*.6))
    elif kind=='elbow':
        part('case','zinc',0,0,0,(d,w,h-.03))
        part('cap','zinc',0,0,0,(d-.014,w-.014,h))
    else:
        mat = 'store'
        part('case',mat,-.008,0,0,(d-.016,w,h))
        part('door',mat,d/2-.008,0,0,(.016,w+.008,h+.008))
        for s in (-1,1):
            part('hinge','metal',d/2-.006,w/2+.008,s*h*.3,(.018,.01,.04))
        part('lock','metal',d/2+.004,-w/2+.03,0,(.008,.02,.05))


def strapped(k, p, h):
    """All parts on support k, whose foot is at p and whose top is h above it."""
    rows = [row[1:] for row in site['pole_boxes'] if row[0]==k]
    if not rows:
        return
    o = Instance('pole_boxes',p)
    skin = lambda z: shaft(h,z)
    place = lambda q: Vector((q[0],q[1],q[2]-p.z))
    for kind,*row in rows:
        if kind=='band':
            for z in row:
                z -= p.z
                o.post('band','aluminium',0,0,z-.007,z+.007,skin(z)+.0025,n=32)
        elif kind=='clamp':
            c = place(row)
            o.box('clamp','aluminium',c,(.05,.045,.04),Matrix.Rotation(np.arctan2(c.y,c.x),3,'Z'))
        elif kind=='channel':
            # Pressed cable cover, open towards the pole.
            a,b = place(row[0]),place(row[1])
            run = (b-a).normalized()
            out = Vector((a.x+b.x,a.y+b.y,0))
            out = (out-run*out.dot(run)).normalized()
            turn = Matrix((out,run.cross(out),run)).transposed()
            mid, length = (a+b)/2, (b-a).length
            o.box('cover','zinc',mid+out*.028,(.004,.086,length),turn)
            for t in (.12,.88):
                # Spacers from the pole to the cover.
                q = a.lerp(b,t)
                o.rod('spacer','zinc',(0,0,q.z),q+out*.027,.012,n=10)
            for s in (-1,1):
                o.box('cover_side','zinc',mid+turn @ Vector((0,s*.041,0)),(.052,.004,length),turn)
        elif kind=='cable':
            run = smooth([place(q) for q in row[1:]])
            for a,b in zip(run,run[1:]):
                o.rod('cable','wire',a,b,row[0],n=8)
        else:
            x,y,z,bearing,size = row
            box(o,kind,place((x,y,z)),bearing,size)
            c = place((x,y,z))
            back = Vector((x,y,0)).length-size[0]/2-skin(c.z)
            if kind in ('switch','enclosure','small') and back>.004:
                u = Vector((c.x,c.y,0)).normalized()
                q = skin(c.z)-.004
                o.box('bracket','iron' if kind=='enclosure' else 'zinc',u*(q+back/2+.012)+Vector((0,0,c.z)),
                      (back+.032,.06,size[2]*.8),Matrix.Rotation(np.arctan2(u.y,u.x),3,'Z'))
    o.finish()
