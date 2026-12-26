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
from mcity import ids
from mcity.blender import finish
from mcity.blender.common import ROOT
from mcity.classes import GROUPS, UNCONFIRMED, device_group, group

placements = ROOT/'layout/placements'
site = json.loads((placements/'site.json').read_text())
dtm = np.load(ROOT/'work/feet.npy')            # ground without the slopes to covers, 25 cm grid from (-75, -48)
assert dtm.shape == (1712, 1104), 'rebuild the ground with scripts/build/mesh.py'
counts = Counter()
numbers = ids.Numbers(ids.rows())
materials = {}
palette = {
    'warning_yellow':'de9c13','crossing_yellow':'f3f102','sign_ink':'18191c','cast_alloy':'d6d5cf','led_off':'786448',
    'clear':'c9d5dc','lime':'e5ed24','work_orange':'e44f2a','oxide':'993824','street_green':'00665e','wrap':'0089c5',
    'zinc':'8f99a2','slate':'4c4c4f','aluminium':'b6babe','iron':'27282a','wire':'282626',
    "mint":"87bfb1","ply":"966846","dark_ply":"625044","cream":"e6d5af","box_white":"d3d8cb","window_back":"e4e5e6",
    'wood':'646459','brick':'8e6f61','store':'bdb6ab','ochre':'ce7342','siding':'657580',
    'plinth':'a99f91','trim':'e7e5db','window':'394450','awning':'605b58','metal':'7b8084',
    'navy':'272b3c','shield':'0a5e54','orange':'de6b51','vermilion':'ba3045','gold':'eead6d',
    'rubber':'252526','tank':'3e729f','red_dark':'391818','green_dark':'103028',
    'amber_dark':'462e15','fence':'454448','cloth':'2b2a2c','banner':'d7dbd9','banner_blue':'4c86ad','bronze':'483c32','soil':'614532',
    'leaf':'637054','pine':'434e39','bark':'69523b','pane':'94b0c1','rail':'666668',
    'roofing':'6a5a52','driftwood':'77706a','container':'cf8a70',
    # Ribbed steel walls at the corners of the shop rows, against their white door in both drives.
    'wall_panel':'d7d0bf',
    # Dusty insect screens beside them. Seen through, see finish.py.
    'screen_mesh':'8f8c86',
    # Shingle band and rear sheathing of the shop flats.
    'shingle':'75594c','sheathing':'7b8a80','membrane':'5c5f5d','deal':'907f5f',
    # Grey walls of the west row, against its mint, orange and white parts in July.
    'shop_grey':'737577','shop_slate':'686c6f',
    # Measured in both drives. These replace the swatches of the same name in build.py.
    # Walks, gutters and slabs have a colour of their own, 'walk_concrete'. 'concrete' is left for barriers, footings and plinths.
    'white':'ebe6e1','curb':'9e9586','walk_concrete':'9a9286','gravel':'958e82','yellow':'deab71','steel':'616c73','tactile':'aa7781',
    # Shredded bark under the yard lilacs (three beds) and dry bare earth beside them, against the asphalt of the same July photo in the sun.
    'mulch':'61513d','bare_earth':'706148',
    # The test pads are the same asphalt as the roads beside them, 2.1 % darker on average (scripts/measure/pavement_tone.py).
    'pad':'7a7069',
    # Cap and saddle under the street name blades: a little lighter than the post in the same light, g4043/1 and N24 408/1.
    'cast_grey':'888a8d',
    'sign_navy':'243a58',
    # Pale tan wall of the yard garage. 'siding' is the blue-grey of the painted facades.
    'garage_siding':'a79a8d',
    # Beige siding on the front of the yard office, against its white door in g1092 and g4329.
    'office_siding':'c8b9a8',
    # Dark lower siding of the yard garage, against the driveway in g1107, and the shaded foot of the office container.
    'garage_skirt':'524741','oxide_dark':'552420',
    # Roof and brick of the long building beyond the north fence, against sunlit asphalt in the photo and in the render: g689, g2409, g5591, g5627.
    'far_roof':'4c4947','far_brick':'7c6b60',
    # Office deck: brown rails and posts, bleached boards.
    'weathered_wood':'6b5546','deck_board':'9a8a7a',
    # Denim blue shop flat at (33.2,139-151), measured against its white window casing.
    'shop_blue':'637e9b',
    # Printed tones of labels, signs and sheets.
    'print_rose':'9b6870',
    'print_cream':'daccc0',
    'print_sky':'7f98b1',
    'print_pale':'becdd6',
    'print_door':'9a426e',
    'print_glass':'525259',
    'print_black':'3b3538',
    'print_ink':'70777f',
    'print_stone':'b0aab0',
    'print_slate':'858a95',
    'print_ivory':'d6d7cf',
    # Paint of the yellow lines: 'yellow' is the old, pale tone, also on the gate post and the crash cushion. Rows in layout/markings.json.
    'yellow_bright':'f0c757','yellow_deep':'e29c42','yellow_pale':'eac297',
    # Bronze tint of the bus shelter panes. finish.py lists how much of the light it stops.
    'glass_bronze':'59452c',
    # Yellow plastic of the sand barrels, bollard sleeve and snowmaker. 'yellow' is worn road paint.
    'barrel_yellow':'e2b648',
    # Bleached plastic of the two tall sand barrels at the gore, against the white ones beside them in July.
    'barrel_pale':'efe6c3',
    # Case of the box at the south gate, against the asphalt in two July views.
    'case_white':'cad4d4',
    # Fresh paint of the guard posts at the south gate; window casings and cornice of facade_002.
    'post_yellow':'efb81c',
    # The bleached chevron at (105.6,270.4): board and arrow against the sound one beside it, g2222/2.
    'faded_yellow':'c38f0d','faded_arrow':'ca820a',
    # Yield plates in three states of fading: red against the white of the same plate, g3547/2 to g3561/2, N24 7566/2, g2903/2 to g2909/2. Scuffs at g641/2.
    'vermilion_worn':'9a4544','vermilion_bleached':'de6a4a','vermilion_pale':'cebfbb','sign_scuff':'b4b3bf',
    # A faded sign plaque.
    'pale_yellow':'e9cc79',
    # Post of the light bollards, against its concrete footing in 88 July views.
    'bollard_grey':'87888a',
    # Field stones, mean of the ten boulders.
    'boulder':'86807a',
    # Broken limestone of the ditch at the south drain. Its shader takes the colour from layout/riprap.json.
    'riprap':'7c736c',
    # Dirty concrete of the pipe end between them, against the stones beside it in July g2806 and g171.
    'pipe_concrete':'766d61',
    # Weathered diagonals between the galvanised gantry columns.
    'gantry_brace':'7e746b',
    # Cream rubber foot of the in-street pedestrian sign at (70.3,56.7).
    'marker_base':'e2c195',
    # Freeway guide signs and route markers, measured against the white legend of the same board.
    'guide_green':'007263','route_blue':'0a68ca','route_red':'d2394e','advisory_yellow':'d4a02e',
    # Reflective bands of the yellow bollard sleeves.
    'navy_band':'24477c',
    # Green transformers of the yard: 88866f against a grey cabinet in July, 8c8878 against a white notice in November.
    'transformer_green':'8a8774',
    # Mail collection box, sunlit side against the pavement in n24 g4789.
    'mail_blue':'4a5f78',
    # Hydrants, their faded lower barrels, and the steel plate one of them stands on.
    # Sun-bleached lower barrel of hydrant_005, against the red above it in eight November views.
    'hydrant_worn':'b85a4b',
    'hydrant_red':'b81c34','hydrant_faded':'b5473f','rust':'74503c',
    # Railway signals, against the white of the gate arm in July: unlit lens and gate bands.
    'flasher_red':'7c2b30','gate_red':'e0444a',
    # Lenses of the marker lamps on the gate arms, in the sun beside the white of the arm in July. Glossy.
    'lens_red':'ae1631',
    # Weathered letters of the crossbucks. Middle of the strokes in five close July views: 0.13, 0.12, 0.19 of the light of the sheet.
    # Blue stays a little lower, because the shade is bluer in the render than in the photos.
    'crossbuck_ink':'59515e',
    # Blue parking meter at (60.0,175.2): sound paint of the head, worn paint of the lower casting.
    'meter_blue':'0a64b4','meter_worn':'556b7e',
    # Paint of the accessible stalls. 'blue' is the navy roundabout disk.
    'blue_paint':'8fd1e8',
    # Border of a few white lines: .28 of the light of the asphalt beside it, July g5002.
    'black_paint':'433e40',
    # Roads as they are used: bitumen in sealed cracks, open cracks and joints, weathered cast iron, stains and grey tape.
    # sealer: from its light against the asphalt beside it, photo against render, 260 places in 29 July photos.
    # cast_iron: set by render against photo in 38 July views, because the relief darkens it; a ratio read in photos alone gives a wrong value.
    # collar: the concrete round covers in the ground, from 12 of them against their iron, clean concrete and asphalt. shaft: the dark below grates.
    'sealer':'352c30','crack':'3d352e','joint':'5d5751','joint_light':'bcb7ad','cast_iron':'6d4f43','collar':'a2947b','shaft':'151413','stain':'7a6955','tape':'716c67',
    # Painting on the water tower, measured against its white in July: sky, clouds with their brush strokes. The hills at the foot, dark and light,
    # are measured against the blue above them and against sunlit asphalt.
    'tower_blue':'589dcb','tower_cloud':'e4e6e4','tower_shade':'a8bad7','tower_hill':'274d42','tower_field':'339067',
    # Nuts below the lid of the junction box, against its shaded side in July.
    'brass':'a9984e',
    # Columns, base covers and arms of the street lamps, against the concrete of the footing of lamp 11 and the sunlit radio boxes of lamps 7, 9 and 30 in July:
    # 'iron' has only 0.7 of their light.
    'lamp_column':'313234',
    # Boards round the door and the windows of the yard office, against the door leaf and the siding in the shade, N24 g12706/2, g12711/4, and July g4334/0.
    'casing_grey':'c9c1b7',
    # Plants in the town planters: photo against render in five July views, each against the sunlit side of the pot (single views differ by 30 %). petal_cream by eye.
    'leaf_planter':'5a7c4b','leaf_planter_yellow':'dac24b','petal_orange':'ee8c0a','petal_purple':'8e3a96','petal_cream':'f2e2a2',
    # Measured in July against white devices in the same picture: the square bases of signal posts (the access points on the lamp columns are 'cast_grey'), the cylinder antenna of
    # bridge_se, the small boxes of the two west posts, the cabinets and the small cast boxes on signal posts,
    # and the network cable on the post east_sw.
    'radio_grey':'98999a','radome':'d3d5c8','box_grey':'bab1a1','cabinet_cream':'cfc6a4','case_grey':'a9acac','cable_blue':'1f5f96'
}


def ground(x, y):
    u, v = (x+75)*4, (y+48)*4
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
    """Collection of this path. Only plants add their own ones below (wood, leaves, needles)."""
    top,*rest = path.split('/')
    coll = bpy.data.collections[top]
    for name in rest:
        coll = next(c for c in coll.children if c.name.split('.')[0]==name)
    return coll


def make_collections(scene):
    """The groups of layout/classes.json, in their order, and _eval for cameras and the sun."""
    for path in [*GROUPS,'_eval']:
        parent = scene.collection
        for name in path.split('/'):
            found = [c for c in parent.children if c.name.split('.')[0]==name]
            if not found:
                found = [bpy.data.collections.new(name)]
                parent.children.link(found[0])
            parent = found[0]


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
    def __init__(self, kind, xyz, yaw=0, idx=None):
        counts[kind]+=1
        name = f'{kind}_{numbers.take(kind,tuple(xyz),idx):03}'
        self.path = path = group(kind,name)
        self.obj = bpy.data.objects.new(name,None)
        self.obj['source'] = source()
        self.obj['class'] = kind
        self.sources = {}
        self.obj.empty_display_size = .12
        self.obj.location = xyz
        self.obj.rotation_euler.z = yaw
        collection(path).objects.link(self.obj)
        self.start = Vector(xyz)
        self.inv = Matrix.Rotation(-yaw,3,'Z')
        self.parts = defaultdict(lambda: ([],[]))
        self.prints = {}        # places on a print sheet, one (u, v) for each vertex of a part
        self.smooth = set()     # labels of rolled or cast parts, shaded round except at sharp edges

    @classmethod
    def on_surface(cls,parent,path):
        obj=cls.__new__(cls)
        obj.obj=parent
        obj.start=parent.location.copy()
        obj.path=path
        obj.inv=Matrix.Identity(3)
        obj.parts=defaultdict(lambda: ([],[]))
        obj.prints={}
        obj.sources={}
        obj.smooth=set()
        return obj

    def local(self, point):
        return self.inv @ (Vector(point)-self.start)

    def add(self, label, mat, verts, faces, path=None):
        self.sources.setdefault((path or self.path,label,mat),source())
        v,f = self.parts[(path or self.path,label,mat)]
        n = len(v)
        f.extend(tuple(n+i for i in face) for face in faces)
        v.extend(verts)

    def picture(self, label, sheet, verts, faces, uv, path=None):
        """Faces that show a part of a print sheet (prints.py). uv: place on the sheet for each vertex, 0 to 1, from its lower left corner."""
        if len(uv) != len(verts):
            raise ValueError(f'{self.obj.name}: {len(verts)} vertices, {len(uv)} places on {sheet}')
        self.add(label,sheet,verts,faces,path)
        self.prints.setdefault((path or self.path,label,sheet),[]).extend(tuple(q) for q in uv)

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

    def tube(self, label, mat, points, r, n=12, path=None):
        """Round bar along a path, closed and in one piece. r is one radius or a list with one per point."""
        pts = [Vector(p) for p in points]
        radii = r if isinstance(r,(list,tuple)) else [r]*len(pts)
        steps = [(q-p).normalized() for p,q in zip(pts,pts[1:])]
        side = steps[0].to_track_quat('Z','Y') @ Vector((1,0,0))
        verts = []
        for p,k,before,after in zip(pts,radii,[steps[0],*steps],[*steps,steps[-1]],strict=True):
            t = (before+after).normalized()
            side = (side-t*side.dot(t)).normalized()
            up = t.cross(side)
            verts += [p+k*(cos(i*2*pi/n)*side+sin(i*2*pi/n)*up) for i in range(n)]
        m = len(verts)
        faces = [(j+i,j+(i+1)%n,j+n+(i+1)%n,j+n+i) for j in range(0,m-n,n) for i in range(n)]
        self.add(label,mat,verts,[tuple(reversed(range(n))),tuple(range(m-n,m)),*faces],path)

    def post(self,label,mat,x,y,z0,z1,r,r2=None,n=12,path=None):
        self.rod(label,mat,(x,y,z0),(x,y,z1),r,r2,n,path)

    def attach(self, name, mesh, path):
        child = bpy.data.objects.new(self.obj.name+'_'+name,mesh)
        collection(path).objects.link(child)
        child.parent = self.obj
        child["source"] = source()
        if path in UNCONFIRMED:
            child['type_confirmed'] = False
        return child

    def made_of(self, path, label, mat):
        return finish.made_of(self.obj.name, self.obj.get('class'), path, label, mat)

    def text(self, words, pos, size, mat='white', path=None, side=1):
        mat = self.made_of(path or self.path,'legend',mat)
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
            name, made = self.obj.name+'_'+label, self.made_of(path,label,mat)
            pts = np.asarray(v,dtype=np.float64)
            origin = (pts.min(axis=0)+pts.max(axis=0))*.5
            local = pts-origin
            digest = hashlib.blake2b(np.round(local*1e6).astype('<i8').tobytes(),digest_size=20)
            digest.update(repr(f).encode())
            uv = self.prints.get((path,label,mat))
            if uv is not None:
                digest.update(np.round(np.array(uv)*1e6).astype('<i8').tobytes())
            key = (label,made,digest.digest())
            mesh = mesh_library.get(key)
            if mesh is None:
                mesh = bpy.data.meshes.new(name)
                mesh.from_pydata(local.tolist(),[],f)
                if mesh.validate():
                    raise ValueError(name)
                if label in self.smooth or finish.is_round(made):
                    mesh.shade_smooth()
                    mesh.set_sharp_from_angle(angle=.61)
                mesh.update()
                if uv is not None:
                    place = np.array(uv,'f')[[i for face in f for i in face]]
                    mesh.uv_layers.new(name='Print').data.foreach_set('uv',place.ravel())
                uv_map(mesh)
                mesh.materials.append(materials[made])
                mesh_library[key] = mesh
            child = self.attach(label,mesh,path)
            if rotation is not None:
                child.rotation_euler = rotation.to_euler()
                child.location = rotation @ Vector(origin)
            else:
                child.location = origin
            child['source'] = self.sources[path,label,mat]
        self.parts.clear()
        self.prints.clear()
