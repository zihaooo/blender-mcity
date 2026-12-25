"""Height of the finished ground, with curbs, walks and ramps, below an object."""
from functools import lru_cache
from mathutils.bvhtree import BVHTree
from components.road.sidewalk.profile import height
from mcity.blender.parts import ROOT, np


@lru_cache(maxsize=1)
def finished_surface():
    # Use the same lifted, graded triangles as build_surfaces, including
    # ramps and the transition between grass and concrete at a walk.
    with np.load(ROOT/'work/site.npz') as data:
        tri = data['tri']
        vertices = data['xyz'][tri]
        vertices[:,:,2] += height(data,data['delta'][:,None],tri)
    faces = np.arange(tri.size).reshape(-1,3)
    return BVHTree.FromPolygons(vertices.reshape(-1,3).tolist(),faces.tolist(),all_triangles=True)


def grade(o):
    x,y,z = o.start
    hit = finished_surface().ray_cast((x,y,z+1),(0,0,-1),2)[0]
    if hit is None:
        raise ValueError(f'Missing foundation surface for {o.obj.name}')
    rise = max(0,hit.z-z)
    o.obj['finished_grade_m'] = rise
    return rise
