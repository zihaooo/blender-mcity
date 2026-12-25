"""Misc / covered unit. A block of cast foam painted blue, with "M City" on its south face. Dimensions in metres."""
import json

from mcity.blender.parts import Instance, Vector, base, direction, np, pi, placements, site

COLUMNS, ROWS = 360, 110
FOOT = -.12         # the block stands a little in the soil


def through(p, x):
    """Smooth curve through four neighbouring values, between the second and the third."""
    a,b,c,d = p
    return .5*(2*b+(c-a)*x+(2*a-5*b+4*c-d)*x*x+(3*b-a-3*c+d)*x**3)


def shape(data):
    """Radius of the block at angles t and heights z, from the measured table."""
    table = np.array(data['radii'])/1000
    levels = np.array(data['heights'])
    last,turn = len(levels)-1,table.shape[1]
    edge = data['edge']

    def radius(t,z):
        t,z = np.broadcast_arrays(np.mod(t,2*pi)*turn/(2*pi),np.asarray(z,float))
        i = np.floor(t).astype(int)
        v = np.interp(z,levels,np.arange(last+1))
        j = np.minimum(np.floor(v).astype(int),last-1)
        rows = [through([table[np.clip(j+m,0,last),(i+k)%turn] for k in (-1,0,1,2)],t-i) for m in (-1,0,1,2)]
        # The top edge is rounded.
        e = np.clip((z-data['top']+edge)/edge,0,1)
        return through(rows,v-j)-edge*(1-np.sqrt(1-.98*e**2))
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
    top,edge = data['top'],data['edge']
    z = np.concatenate([[FOOT],np.linspace(0,top-edge,ROWS-8),top-edge+edge*np.sin(np.linspace(0,pi/2,8)[1:])])
    t = np.arange(COLUMNS)*2*pi/COLUMNS
    T,Z = np.meshgrid(t,z)
    R = radius(T,np.maximum(Z,0))
    points = np.stack([R*np.cos(T),R*np.sin(T),Z],-1)
    for name,depth,width,line in data['creases']:
        line = np.array([on_face(data['faces'][name],radius,*v)[0] for v in line])
        steps = np.linalg.norm(np.diff(line,axis=0),axis=1)
        near,cut = np.full(R.shape,9.),np.zeros(R.shape)
        for i,(a,b) in enumerate(zip(line,line[1:])):
            w = np.clip(((points-a)@(b-a))/((b-a)@(b-a)),0,1)
            far = np.linalg.norm(points-a-w[...,None]*(b-a),axis=-1)
            # A crease fades out over the last 5 cm.
            along = steps[:i].sum()+w*steps[i]
            fade = np.clip((np.minimum(along,steps.sum()-along)+.01)/.05,0,1)
            near,cut = np.where(far<near,far,near),np.where(far<near,fade,cut)
        R = R-depth*cut*np.exp(-(near/width)**2)
    points = np.stack([R*np.cos(T),R*np.sin(T),Z],-1)
    n,m = COLUMNS,len(z)
    faces = [(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(m-1) for i in range(n)]
    o.smooth = {'block'}
    o.add('block','tank',[Vector(p) for p in points.reshape(-1,3)],
          [tuple(reversed(range(n))),tuple(range((m-1)*n,m*n)),*faces])
    letters = data['letters']
    face = data['faces'][letters['face']]
    for stroke,width in zip(letters['strokes'],letters['widths'],strict=True):
        half = width/2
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
