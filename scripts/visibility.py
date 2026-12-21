"""Sample visible parts in a saved scene for ranked comparison crops. No renders."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np


def mesh_rays():
    """One world-space tree for the current build. Include glyphs, exclude evaluation helpers."""
    vertices, faces, owners = [],[],[]
    groups = defaultdict(list)
    ids = {}
    offset = 0
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in sorted(bpy.context.scene.objects,key=lambda o:o.name):
        if not ob.parent or ob.type not in {'MESH','FONT'} or ob.hide_render:
            continue
        name = ob.parent.name
        group = ids.setdefault(name,len(ids))
        obj = ob.evaluated_get(dg)
        mesh = obj.to_mesh()
        xyz = np.empty((len(mesh.vertices),3),'f')
        mesh.vertices.foreach_get('co',xyz.ravel())
        m = np.array(obj.matrix_world)
        xyz = (xyz @ m[:3,:3].T + m[:3,3]).astype('f')
        mesh.calc_loop_triangles()
        tri = np.empty((len(mesh.loop_triangles),3),'i')
        mesh.loop_triangles.foreach_get('vertices',tri.ravel())
        obj.to_mesh_clear()
        if not len(tri):
            continue
        vertices.append(xyz)
        faces.append(tri+offset)
        owners.append(np.full(len(tri),group,'i'))
        offset += len(xyz)
        groups[name].append(len(vertices)-1)
    xyz = np.vstack(vertices)
    tri = np.vstack(faces)
    owner = np.concatenate(owners)
    tree = BVHTree.FromPolygons(xyz.tolist(),tri.tolist(),all_triangles=True)
    rng = np.random.default_rng(711)
    for name,indices in groups.items():
        pts = np.vstack([vertices[i] for i in indices])
        ls = np.vstack([faces[i] for i in indices])
        a,b,c = xyz[ls].transpose(1,0,2)
        area = np.linalg.norm(np.cross(b-a,c-a),axis=1)
        if area.sum()==0:
            continue
        # Area sampling keeps roofs and other large triangles represented.
        picked = rng.choice(len(ls),48,p=area/area.sum())
        u,v = rng.random((2,len(picked),1))
        q = np.sqrt(u)
        samples = a[picked]*(1-q) + q*((1-v)*b[picked]+v*c[picked])
        yield name,ids[name],samples,pts.min(0),pts.max(0),tree,owner


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--sample',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    views = json.loads(args.sample.read_text())
    poses = np.array([v['pose'] for v in views])
    pos = poses[:,:3,3]
    result = {}
    for name,idx,samples,lo,hi,tree,owner in mesh_rays():
        mid = (hi+lo)/2
        radius = float(np.linalg.norm(hi-lo)/2)
        rel = samples-pos[:,None]
        local = rel@poses[:,:3,:3]
        x,y,z = local.transpose(2,0,1)
        inside = (z>1) & (abs(x)<1.1*z) & (abs(y)<.74*z)
        distances = np.linalg.norm(mid-pos,axis=1)
        possible = np.flatnonzero(inside.any(axis=1)&(distances<max(85,3*radius)))
        row = []
        for i in possible:
            found = []
            for k in np.flatnonzero(inside[i]):
                # The front of the same assembly may hide the sampled point.
                # Keep the actual hit to compute the visible footprint later.
                point,_,face,_ = tree.ray_cast(pos[i],rel[i,k],float(np.linalg.norm(rel[i,k])+.02))
                if face is not None and owner[face]==idx:
                    found.append([round(v,4) for v in point])
            if found:
                row.append([int(i),found])
        result[name] = dict(low=lo.tolist(),high=hi.tolist(),visible=row)
        if len(result)%100==0:
            print('Scanned',len(result),'assemblies',flush=True)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,separators=(',',':')))
    print(len(result),'assemblies,',sum(bool(v['visible']) for v in result.values()),'with hits',flush=True)


if __name__=='__main__':
    main()
