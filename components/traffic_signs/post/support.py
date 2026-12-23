"""Perforated sign post and anchor socket."""
import math
from components.street_lamps.pole.foundation import grade
from components.traffic_signs.panel.model import IN, Matrix, Vector, pi, sin, cos


def perforated(o,top,count,half=IN):
    """Square tube with hollow walls and 7/16 inch holes on 1 inch pitch. Half is half its width."""
    path='traffic_sign/post'
    # Build four pierced sheet walls. Use a regular grid around each opening
    # so each hole has a connected inner wall and the post remains hollow.
    n=12
    r=7/32*IN
    thick=.0027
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
            for x in [half,half-thick]:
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


def mount(o,top):
    """Two-inch square post in an anchor socket."""
    path='traffic_sign/post'
    perforated(o,top,math.ceil(top/IN))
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


def telescoped(o,z,drop,ground_joint):
    """Three nested tubes on one hole grid, in inches from the plate centre z.

    The 1 3/4 inch upper tube carries the plate on two bolts 21 inches apart and ends drop inches
    below its centre. A 1 1/2 inch tube slides out of it into a 1 3/4 inch ground sleeve.
    """
    path='traffic_sign/post'
    wide,slim = .875*IN,.75*IN
    perforated(o,z+11*IN,11+drop,wide)
    perforated(o,z-(drop-6)*IN,ground_joint-drop+12,slim)
    sleeve = z-ground_joint*IN
    perforated(o,sleeve,math.ceil(sleeve/IN)+1,wide)
    bolt = z-(drop-1.5)*IN
    o.rod('bolt','zinc',(wide,0,bolt),(wide+.007,0,bolt),.0105,.006,n=16,path=path)
