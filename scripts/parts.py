"""Small local-coordinate assemblies for the Stage 1 Blender builder."""
from collections import Counter, defaultdict
from functools import lru_cache
import json
import sys
import hashlib
from pathlib import Path
from math import atan2, pi, sin, cos

import bpy
import numpy as np
from mathutils import Vector, Matrix
from blender_common import ROOT

placements = ROOT/'layout/placements'
site = json.loads((placements/'site.json').read_text())
dtm = np.load(ROOT/'work/foundations.npy')
counts = Counter()
materials = {}
palette = {
    'warning_yellow':'ee9402','crossing_yellow':'fff405','sign_ink':'18191c','cast_alloy':'d6d5cf','led_off':'786448',
    'clear':'c9d5dc','lime':'e5ed24','work_orange':'f04620','oxide':'993824','street_green':'08644e','wrap':'0089c5',
    'zinc':'92999c','slate':'494d50','aluminium':'b7babe','iron':'27282a','wire':'282626',
    "mint":"87bfb1","ply":"966846","dark_ply":"625044","cream":"e6d5af","window_back":"cbcbd1",
    'wood':'756051','brick':'935443','store':'b9b8b1','ochre':'ce7342','siding':'657580',
    'plinth':'a99f91','trim':'e7e5db','window':'394450','awning':'605b58','metal':'7b8084',
    'navy':'172c4b','shield':'135f48','orange':'ed6116','vermilion':'bf2b25','gold':'efae26',
    'rubber':'252526','tank':'58a9d5','red_dark':'391818','green_dark':'103028',
    'amber_dark':'462e15','fence':'454448','bronze':'483c32','soil':'614532','hedge':'455f30',
    'leaf':'58733d','pine':'35503a','bark':'69523b','pane':'94b0c1','rail':'666668'
}


def ground(x, y):
    u, v = (x+55)*4, (y+48)*4
    i,j = int(u),int(v)
    a,b = u-i,v-j
    return float((1-b)*((1-a)*dtm[j,i]+a*dtm[j,i+1])+b*((1-a)*dtm[j+1,i]+a*dtm[j+1,i+1]))


def base(xy, h=0):
    return Vector((*xy,ground(*xy)+h))


def angle(a,b):
    return atan2(b[1]-a[1],b[0]-a[0])


def direction(bearing):
    return pi/2 - bearing*pi/180


@lru_cache(None)
def collection(path):
    top,*rest = path.split('/')
    coll = bpy.data.collections[top]
    for name in rest:
        coll = next(c for c in coll.children if c.name.split('.')[0]==name)
    return coll


def uv_map(mesh):
    """Metric box projection per face, including imported components with no UVs."""
    if mesh.uv_layers:
        return
    coords = np.empty(len(mesh.vertices)*3,'f')
    mesh.vertices.foreach_get('co',coords)
    index = np.empty(len(mesh.loops),'i')
    mesh.loops.foreach_get('vertex_index',index)
    normal = np.empty(len(mesh.polygons)*3,'f')
    mesh.polygons.foreach_get('normal',normal)
    sizes = np.empty(len(mesh.polygons),'i')
    mesh.polygons.foreach_get('loop_total',sizes)
    axis = np.repeat(np.abs(normal.reshape(-1,3)).argmax(axis=1),sizes)
    vert = coords.reshape(-1,3)[index]
    uv = vert[np.arange(len(index))[:,None],(axis[:,None]+[1,2])%3]
    mesh.uv_layers.new(name='Metres').data.foreach_set('uv',uv.ravel())


mesh_library = {}
legend_library = {}


def source():
    frame = sys._getframe(1)
    while frame.f_code.co_filename == __file__:
        frame = frame.f_back
    return str(Path(frame.f_code.co_filename).resolve().relative_to(ROOT))


class Instance:
    def __init__(self, kind, path, xyz, yaw=0, idx=None):
        counts[kind]+=1
        self.path = path
        if idx is None:
            idx = counts[kind]
        self.obj = bpy.data.objects.new(f'{kind}_{idx:03}',None)
        self.obj['source'] = source()
        self.sources = {}
        self.obj.empty_display_size = .12
        self.obj.location = xyz
        self.obj.rotation_euler.z = yaw
        collection(path).objects.link(self.obj)
        self.start = Vector(xyz)
        self.inv = Matrix.Rotation(-yaw,3,'Z')
        self.parts = defaultdict(lambda: ([],[]))

    @classmethod
    def on_surface(cls,parent,path):
        obj=cls.__new__(cls)
        obj.obj=parent
        obj.start=parent.location.copy()
        obj.path=path
        obj.inv=Matrix.Identity(3)
        obj.parts=defaultdict(lambda: ([],[]))
        obj.sources={}
        return obj

    def local(self, point):
        return self.inv @ (Vector(point)-self.start)

    def add(self, label, mat, verts, faces, path=None):
        self.sources.setdefault((path or self.path,label,mat),source())
        v,f = self.parts[(path or self.path,label,mat)]
        n = len(v)
        f.extend(tuple(n+i for i in face) for face in faces)
        v.extend(verts)

    def box(self, label, mat, pos, size, rot=None, path=None):
        x,y,z = Vector(size)/2
        pts = [Vector((a*x,b*y,c*z)) for c in (-1,1) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        if rot is not None:
            pts = [rot @ p for p in pts]
        self.add(label,mat,[p+Vector(pos) for p in pts],
                 [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],path)

    def beam(self, label, mat, a, b, width, height=None, path=None):
        a,b = Vector(a),Vector(b)
        d = b-a
        self.box(label,mat,(a+b)/2,(d.length,width,height or width),d.to_track_quat('X','Z'),path)

    def rod(self, label, mat, a, b, r, r2=None, n=12, path=None, phase=0):
        a,b = Vector(a),Vector(b)
        d = b-a
        if d.length < .0001:
            return
        q = d.to_track_quat('Z','Y')
        ring = [q @ Vector((cos(phase+i*2*pi/n),sin(phase+i*2*pi/n),0)) for i in range(n)]
        pts = [a+r*p for p in ring]+[b+(r if r2 is None else r2)*p for p in ring]
        sides = [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        self.add(label,mat,pts,[tuple(reversed(range(n))),tuple(range(n,2*n)),*sides],path)

    def post(self,label,mat,x,y,z0,z1,r,r2=None,n=12,path=None):
        self.rod(label,mat,(x,y,z0),(x,y,z1),r,r2,n,path)

    def attach(self, name, mesh, path):
        child = bpy.data.objects.new(self.obj.name+'_'+name,mesh)
        collection(path).objects.link(child)
        child.parent = self.obj
        child["source"] = source()
        return child

    def text(self, words, pos, size, mat='white', path=None, side=1):
        key = words,size,mat
        if key not in legend_library:
            font = bpy.data.curves.new('legend','FONT')
            font.body = words.replace(' / ','\n')
            font.align_x, font.align_y = 'CENTER','CENTER'
            font.size = size
            font.space_line = .91
            font.extrude = .001
            font.materials.append(materials[mat])
            legend_library[key] = font
        font = legend_library[key]
        obj = self.attach('legend',font,path or self.path)
        obj.location = pos
        obj.rotation_euler = (pi/2,0,side*pi/2)
        return obj

    def finish(self, rotation=None):
        for (path,label,mat),(v,f) in self.parts.items():
            name = self.obj.name+'_'+label
            pts = np.asarray(v,dtype=np.float64)
            origin = (pts.min(axis=0)+pts.max(axis=0))*.5
            local = pts-origin
            digest = hashlib.blake2b(np.round(local*1e6).astype('<i8').tobytes(),digest_size=20)
            digest.update(repr(f).encode())
            key = (label,mat,digest.digest())
            mesh = mesh_library.get(key)
            if mesh is None:
                mesh = bpy.data.meshes.new(name)
                mesh.from_pydata(local.tolist(),[],f)
                if mesh.validate():
                    raise ValueError(name)
                mesh.update()
                uv_map(mesh)
                mesh.materials.append(materials[mat])
                mesh_library[key] = mesh
            child = self.attach(label,mesh,path)
            if rotation is not None:
                child.rotation_euler = rotation.to_euler()
                child.location = rotation @ Vector(origin)
            else:
                child.location = origin
            child['source'] = self.sources[path,label,mat]
        self.parts.clear()
