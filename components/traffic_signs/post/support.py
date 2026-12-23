"""Perforated sign post and anchor socket."""
from components.street_lamps.pole.foundation import grade
from components.traffic_signs.panel.model import IN, Matrix, Vector, pi, sin, cos


def mount(o,top):
    """Two-inch square post, with hollow walls and 7/16 inch holes on 1 inch pitch."""
    path='traffic_sign/post'
    # Build four pierced sheet walls. Use a regular grid around each opening
    # so each hole has a connected inner wall and the post remains hollow.
    import math
    n=12
    r=7/32*IN
    thick=.0027
    count=math.ceil(top/IN)
    verts,faces,ids=[],[],{}
    def vertex(x,y,z):
        key=tuple(round(value,7) for value in rot @ Vector((x,y,z)))
        if key not in ids:
            ids[key]=len(verts)
            verts.append(key)
        return ids[key]
    for side in range(4):
        rot=Matrix.Rotation(side*pi/2,3,'Z')
        for i in range(count):
            center=top-(i+.5)*IN
            loops=[]
            for x in [IN,IN-thick]:
                outer,inner=[],[]
                for j in range(n):
                    a=(j+.5)*2*pi/n
                    u,v=cos(a),sin(a)
                    d=max(abs(u),abs(v))
                    outer.append(vertex(x,x*u/d,center+IN*.5*v/d))
                    inner.append(vertex(x,r*u,center+r*v))
                loops.append((outer,inner))
            (a,b),(c,d)=loops
            for j in range(n):
                k=(j+1)%n
                faces.extend([(a[j],a[k],b[k],b[j]),(c[k],c[j],d[j],d[k]),
                              (b[j],b[k],d[k],d[j])])
                if (i==0 and j in (1,2,3)) or (i==count-1 and j in (7,8,9)):
                    faces.append((a[k],a[j],c[j],c[k]))
    o.add('perforated_post','metal',verts,faces,path)
    # Open galvanized slip sleeve, retaining bolt, washer and lock nut.
    # Align the cross pin with a through hole above the finished verge.
    z = grade(o)
    pin = top-(round((top-z-.1)/IN-.5)+.5)*IN
    for s in (-1,1):
        o.box('socket','zinc',(s*.029,0,z+.038),(.004,.062,.20),path=path)
        o.box('socket','zinc',(0,s*.029,z+.038),(.054,.004,.20),path=path)
        o.rod('washer','metal',(s*.031,0,pin),(s*.034,0,pin),.012,n=16,path=path)
        o.rod('pin','zinc',(s*.034,0,pin),(s*.042,0,pin),.009,n=6,path=path)
    o.rod('stud','iron',(-.046,0,pin),(.034,0,pin),.005,n=12,path=path)


