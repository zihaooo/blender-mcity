"""Galvanized W beam, rolled steel posts and standoffs along surveyed runs."""
from math import cos, pi, sin
import numpy as np
from .layout import stations
from mathutils import Vector
from parts import Instance, angle, base, site
from components.roads.surface.sweep import sweep

IN=.0254
UP = Vector((0,0,1))


def curved_run(knots, spec):
    samples = stations(knots,spec)
    o = Instance('guardrail','road/guardrail',base(knots[0]),angle(*knots[:2]))
    points = [o.local(Vector((x,y,z-31*IN))) for x,y,z in samples]
    normals = [UP.cross(b-a).normalized() for a,b in zip(points,points[1:])]
    return o,points,[(a+b)/(1+a.dot(b)) for a,b in zip(normals[:1]+normals,normals+normals[-1:])]


def terminal(o,point,front,out):
    """Rolled return with a short overlapping plate at the last upright."""
    center = point-.142*front+.117*out+.632*UP
    arc = [center+.215*((cos(a)*front)+(sin(a)*out)) for a in np.linspace(0,pi,25)]
    arc.insert(0,arc[0]-.13*out)
    arc.append(arc[-1]-.06*out)
    edges = [UP.cross(b-a).normalized() for a,b in zip(arc,arc[1:])]
    normals = [(a+b)/(1+a.dot(b)) for a,b in zip(edges[:1]+edges,edges+edges[-1:])]
    sweep(o,'end_return','zinc',[(-.002,-.175),(.002,-.175),(.002,.175),(-.002,.175)],arc,normals)
    for z in (-.104,0,.104):
        q = arc[0]+.055*out+z*UP
        o.rod('end_fastener','metal',q-.009*front,q+.012*front,.013,n=12)


def flare(o,point,front,out):
    """Fishtail end section: the W beam flattens, widens and curls away from the road."""
    side = front.cross(UP).normalized()
    side = side if side.dot(out)>0 else -side
    stations = [(-.16,.155,0),(.0,.155,0),(.14,.16,-.004),(.30,.185,-.012),(.44,.215,-.03),(.52,.225,-.07),(.55,.225,-.13),(.53,.225,-.19)]
    middle = point+.632*UP
    verts = []
    for s,half,back in stations:
        q = middle+s*front+(.03+back)*side
        verts += [q+half*UP,q-half*UP,q-half*UP-.004*side,q+half*UP-.004*side]
    faces = [(3,2,1,0),tuple(range(len(verts)-4,len(verts)))]
    for k in range(0,len(verts)-4,4):
        for i in range(4):
            j = (i+1)%4
            faces.append((k+i,k+j,k+j+4,k+i+4))
    o.add('end_flare','zinc',verts,faces)


def support(o,p,n):
    """W6 steel section, open-web blockout, bolt, washer and nut."""
    t = n.cross(UP)
    world = o.start + o.inv.transposed() @ (p-.28*n)
    height = .856 + world.z-base(world.xy).z
    post = p+(.815-height/2)*UP
    for delta in (-.074,.074):
        a = post-(.28+delta)*n
        o.beam('flange','metal',a-.051*t,a+.051*t,.008,height)
    o.beam('web','metal',post-.206*n,post-.354*n,.006,height)
    q = p+.632*UP
    # The dark spacer is visibly open at the top. Two sides and
    # recessed ribs join the two bearing plates.
    for dist in (-.196,0):
        a = q+dist*n
        o.beam('block_plate','slate',a-.067*t,a+.067*t,.014,.322)
    for side in (-1,1):
        a = q+side*.055*t
        o.beam('blockout','slate',a-.196*n,a,.012,.322)
    for dist in (-.073,-.142):
        a = q+dist*n
        o.beam('rib','slate',a-.05*t,a+.05*t,.01,.293)
    o.rod('through_bolt','metal',q-.39*n,q+.023*n,.0095)
    o.rod('washer','zinc',q-.365*n,q-.358*n,.025,n=16)
    o.rod('nut','metal',q-.381*n,q-.365*n,.018,n=6)
    o.rod('button','metal',q+.012*n,q+.027*n,.021,.014,16)


def splice(o,p,n,profile):
    # Overlapping sheet and four pairs of low-profile carriage bolts.
    t = n.cross(UP)
    sweep(o,'lap','zinc',[(u+.004,h) for u,h in profile],
          [p-.16*t,p+.16*t],[n,n])
    for sign in (-1,1):
        for z,u in ((1.42,1.38),(4.86,1.87),(7.39,1.87),(10.83,1.38)):
            q = p+sign*.102*t+(31-z)*IN*UP+u*IN*n
            o.rod('splice_bolt','metal',q-.012*n,q+.013*n,.017,.012,12)


def guardrails():
    for idx,pts in enumerate(site['guardrails'],1):
        spec = site['guardrail_profiles'][str(idx)]
        o,points,normals = curved_run(pts,spec)
        side = spec['traffic_side']
        for end in spec['terminals']:
            place,_,style = end.partition(':')
            a,b = (0,1) if place=='start' else (-1,-2)
            out = points[a]-points[b]
            out.z = 0
            if style=='flare':
                flare(o,points[a],out.normalized(),normals[a].normalized()*side)
                continue
            terminal(o,points[a],normals[a].normalized()*side,out.normalized())
        # Coordinates in inches from the rail top. Ease the two crests
        # and the recessed bolt channel, retaining straight sloped webs.
        half = [(0,0),(.04,.53),(.12,.77),(.29,.97),(2.79,2.29),
                (2.99,2.45),(3.10,2.66),(3.13,2.88),(3.13,3.64),
                (3.09,3.86),(2.98,4.02),(2.79,4.18),(.62,5.39),
                (.48,5.51),(.39,5.68),(.36,5.87)]
        contour = half+[(u,12.25-z) for u,z in reversed(half)]
        profile = [((u+dx)*IN,(31-z)*IN) for dx,curve in
                   [(0,contour),(.12,contour[::-1])] for u,z in curve]
        sweep(o,'w_beam','zinc',[(side*u,h) for u,h in profile],points,normals)
        for j,(p,n) in enumerate(zip(points,normals)):
            n = n.normalized()*side
            support(o,p,n)
            if j%2==0 and 0<j<len(points)-1:
                splice(o,p,n,profile)
        o.finish()
