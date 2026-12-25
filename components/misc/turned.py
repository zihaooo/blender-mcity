"""Round solids turned around an axis that may lean. Dimensions in metres."""
from mcity.blender.parts import cos, pi, sin


def turned(o, label, mat, profile, foot=0., lean=(0.,0.), n=32, ribs=None, at=(0.,0.)):
    """profile: ascending (height, radius) pairs. The axis passes the local point `at` at the height `foot` and moves by
    `lean` metres per metre of height in local X and Y. ribs: radius factors around the part, one per vertex, instead of a plain circle."""
    ribs = ribs or [1.]*n
    n = len(ribs)
    turn = [(k*cos(2*pi*i/n),k*sin(2*pi*i/n)) for i,k in enumerate(ribs)]
    verts = [(at[0]+r*u+lean[0]*(z-foot),at[1]+r*v+lean[1]*(z-foot),z) for z,r in profile for u,v in turn]
    last = len(verts)-n
    faces = [tuple(reversed(range(n))),tuple(range(last,last+n))]
    for k in range(0,last,n):
        faces += [(k+i,k+(i+1)%n,k+n+(i+1)%n,k+n+i) for i in range(n)]
    o.add(label,mat,verts,faces)
    o.smooth.add(label)
