"""Misc / covered unit. A block of cast foam painted blue, with "M City" on its south face. Dimensions in metres."""
import json

from mcity.blender.parts import Instance, Vector, base, direction, np, pi, placements, site

COLUMNS, ROWS = 216, 76
FOOT = -.12         # the block stands a little in the soil


def shape(data):
    """Radius of the block at angles t and heights z, from the measured sections."""
    turn = np.linspace(0,2*pi,len(data['radii'][0])+1)
    rows = [np.append(r,r[0]) for r in data['radii']]
    levels = data['heights']

    def radius(t,z):
        t,z = np.broadcast_arrays(np.mod(t,2*pi),np.asarray(z,float))
        at = np.stack([np.interp(t,turn,r) for r in rows])
        i = np.clip(np.searchsorted(levels,z)-1,0,len(levels)-2)
        w = np.clip((z-np.take(levels,i))/np.diff(levels)[i],0,1)
        w = w*w*(3-2*w)
        low = np.take_along_axis(at,i[None],0)[0]
        high = np.take_along_axis(at,i[None]+1,0)[0]
        # The top edge is rounded.
        edge = np.clip((z-data['top']+.05)/.05,0,1)
        return low+(high-low)*w-.05*(1-np.sqrt(1-.98*edge**2))
    return radius


def on_face(face,radius,a,z):
    """Point of the surface behind the point a, z of a side view."""
    p,q = (Vector((*v,0)) for v in face)
    along = (q-p).normalized()
    out = Vector((along.y,-along.x,0))
    foot = p+along*a
    low,high = -.5,.6
    for _ in range(30):
        mid = (low+high)/2
        s = foot+out*mid
        if s.length<float(radius(np.arctan2(s.y,s.x),z)):
            low = mid
        else:
            high = mid
    return foot+out*low+Vector((0,0,z)),out


def covered_unit():
    x,y,az = site['blue_cover']
    data = json.loads((placements/'covered_unit.json').read_text())
    o = Instance('covered_unit',base((x,y)),direction(az))
    radius = shape(data)
    top = data['top']
    z = np.concatenate([[FOOT],np.linspace(0,top-.05,ROWS-6),top-.05+.05*np.sin(np.linspace(0,pi/2,6)[1:])])
    t = np.arange(COLUMNS)*2*pi/COLUMNS
    T,Z = np.meshgrid(t,z)
    R = radius(T,np.maximum(Z,0))
    points = np.stack([R*np.cos(T),R*np.sin(T),Z],-1)
    for name,depth,width,line in data['creases']:
        line = np.array([on_face(data['faces'][name],radius,*v)[0] for v in line])
        near = np.full(R.shape,9.)
        for a,b in zip(line,line[1:]):
            w = np.clip(((points-a)@(b-a))/((b-a)@(b-a)),0,1)
            near = np.minimum(near,np.linalg.norm(points-a-w[...,None]*(b-a),axis=-1))
        R = R-depth*np.exp(-(near/width)**2)
    points = np.stack([R*np.cos(T),R*np.sin(T),Z],-1)
    n,m = COLUMNS,len(z)
    faces = [(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(m-1) for i in range(n)]
    o.smooth = {'block'}
    o.add('block','tank',[Vector(p) for p in points.reshape(-1,3)],
          [tuple(reversed(range(n))),tuple(range((m-1)*n,m*n)),*faces])
    letters = data['letters']
    face = data['faces'][letters['face']]
    half = letters['width']/2
    for stroke in letters['strokes']:
        for a,b in zip(stroke,stroke[1:]):
            a,b = np.array(a),np.array(b)
            d = (b-a)/np.linalg.norm(b-a)
            side = np.array([-d[1],d[0]])*half
            a,b = a-d*half*.6,b+d*half*.6
            steps = max(2,int(np.linalg.norm(b-a)/.03))
            rows = [(a+(b-a)*k/steps+s*side) for k in range(steps+1) for s in (-1,1)]
            pair = [on_face(face,radius,*p) for p in rows]
            points = [p+out*lift for lift in (.006,-.045) for p,out in pair]
            k = len(rows)
            quads = [(2*i,2*i+1,2*i+3,2*i+2) for i in range(steps)]
            o.add('letter',letters['color'],points,
                  [tuple(reversed(q)) for q in quads]+[tuple(k+v for v in q) for q in quads]
                  +[(2*i+2,2*i,k+2*i,k+2*i+2) for i in range(steps)]
                  +[(2*i+1,2*i+3,k+2*i+3,k+2*i+1) for i in range(steps)]
                  +[(0,1,k+1,k),(k-1,k-2,2*k-2,2*k-1)])
    o.finish()
