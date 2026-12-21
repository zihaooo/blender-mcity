"""Galvanized W beam, rolled steel posts and standoffs along surveyed runs."""
from mathutils import Vector
from parts import site
from components.roads.surface.sweep import run, sweep

IN=.0254


def guardrails():
    # Handedness of the traffic side, relative to each surveyed run.
    for pts,side in zip(site['guardrails'],[1,-1,-1,-1,-1,-1,-1],strict=True):
        o,points,normals=run('guardrail','road/guardrail',pts,75*IN)
        # Two raised lobes and a recessed bolt channel. Nominal envelope
        # 12.25 by 3.25 in, 12 gauge. Coordinates measured down from the rail top.
        contour=[(0,0),(.09,.68),(.34,1.03),(2.83,2.35),(3.11,2.74),(3.11,3.78),
                 (2.86,4.14),(.52,5.46),(.36,5.7),(.36,6.55),(.52,6.79),
                 (2.86,8.11),(3.11,8.47),(3.11,9.51),(2.83,9.9),(.34,11.22),(.09,11.57),(0,12.25)]
        profile=[((u+dx)*IN*side,(31-z)*IN) for dx,curve in [(0,contour),(.14,contour[::-1])] for u,z in curve]
        sweep(o,'w_beam','zinc',profile,points,normals)
        up=Vector((0,0,1))
        for p,n in zip(points,normals):
            n=n.normalized()*side
            t=n.cross(up)
            for delta in (-.074,.074):
                a=p-(.28+delta)*n
                o.beam('flange','metal',a-.054*t+.34*up,a+.054*t+.34*up,.009,.831)
            o.beam('web','metal',p-.206*n+.34*up,p-.354*n+.34*up,.007,.831)
            q=p+.632*up
            o.beam('blockout','slate',q-.206*n,q+.008*n,.147,.314)
            o.rod('through_bolt','metal',q-.366*n,q+.024*n,.011)
            o.rod('button','zinc',q+.012*n,q+.033*n,.026,.018,16)
        o.finish()
