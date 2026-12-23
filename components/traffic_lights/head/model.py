"""Traffic lights / head. Dimensions in metres."""
from parts import Instance, Matrix, ROOT, Vector, cos, direction, materials, np, sin, uv_map
from components.traffic_signs.panel.model import panel, rectangle
import bmesh
import bpy


HEAD = 'traffic_light/head'
POLE = 'traffic_light/pole'
WIRE = 'traffic_light/wire'


def components():
    source = ROOT/'components/traffic_lights/head/econolite_3x12_backplate.blend'
    with bpy.data.libraries.load(str(source),link=False) as (_,assets):
        assets.objects = _.objects
    parts = {}
    for ob in assets.objects:
        mesh = ob.data
        uv_map(mesh)
        parts[ob.name] = mesh
        for m in mesh.materials:
            if m.node_tree and (node:=m.node_tree.nodes.get('lamp_strength')):
                node.outputs[0].default_value = 0
            if m.name.startswith('housing_yellow'):
                # The weathered housing colour measured in the photographs.
                m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = materials['gold'].diffuse_color
        bpy.data.objects.remove(ob)
    parts['section'] = section(parts['housing'])
    return parts


def section(housing):
    """One lamp's length of the faceted housing, closed at both ends."""
    bm = bmesh.new()
    bm.from_mesh(housing)
    for side in (-1,1):
        bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=(0,0,side*.1765),
                               plane_no=(0,0,side),clear_outer=True)
        bmesh.ops.holes_fill(bm,edges=[e for e in bm.edges if e.is_boundary
                                       and all(abs(v.co.z-side*.1765)<1e-5 for v in e.verts)],sides=0)
    mesh = bpy.data.meshes.new('section')
    bm.to_mesh(mesh)
    bm.free()
    for m in housing.materials:
        mesh.materials.append(m)
    uv_map(mesh)
    return mesh


def special(o,kind,template):
    if kind=='pedestrian':
        # A 14 in single-section case, with the black egg-crate shade.
        panel(o,'case','gold',-.156,0,rectangle(.362,.354,.043),depth=.154)
        panel(o,'face','iron',-.002,0,rectangle(.336,.327,.029),depth=.015)
        panel(o,'back','gold',-.169,0,rectangle(.305,.299,.037),depth=.013)
        panel(o,'shade','iron',-.009,0,rectangle(.361,.353,.039),depth=.089,
              holes=[rectangle(.337,.328,.027)])
        for i in (-1,1):
            o.post('hinge','metal',-.023,.179*i,-.143,.143,.01)
            o.box('latch','zinc',(.008,.182*i,0),(.031,.013,.059))
        for z in np.linspace(-.142,.142,15):
            o.box('louvre','slate',(.032,0,z),(.037,.313,.002))
        return
    if kind=='cluster':
        lamps = [(-.214,.2,'red'),(.214,.2,'amber'),(0,-.225,'green')]
    elif kind=='five':
        # The plate is flush with the doors. Its back is yellow.
        lamps = [(0,.395,'red')]+[(y,z,col) for y in (-.206,.206) for z,col in [(-.017,'amber'),(-.373,'green')]]
        o.box('border','gold',(-.0145,0,0),(.005,1.,1.335))
        o.box('plate','iron',(-.009,0,0),(.006,1.,1.335))
    else:
        cols = ['red','green'] if kind=='pair' else ['red','amber','green','green']
        lamps = [(0,.3556*((len(cols)-1)*.5-i),c) for i,c in enumerate(cols)]
    # Same door, ring, tilted visor and curved LED cover as head 050.
    # Each original part is already centred on its own lamp in the stack.
    for j,(y,z,col) in enumerate(lamps):
        o.attach(f'section_{j}',template['section'],HEAD).location=(0,y,z)
        for sign in (-1,1):
            o.post('hinge','gold',-.029,y-.181,z+sign*.11-.032,z+sign*.11+.032,.014)
            o.rod('latch','metal',(-.047,y+.18,z+sign*.11),(.025,y+.18,z+sign*.11),.009)
        for prefix in ('door','visor','lens','lit'):
            part=template[prefix+'_'+col]
            obj=o.attach(f'{prefix}_{col}_{j}',part,HEAD)
            obj.location=(0,y,z-{'red':.3556,'amber':0,'green':-.3556}[col])
    if kind=='cluster':
        # A bridge joins the lower lamp to the pair, and a yoke hangs all three.
        o.box('bridge','gold',(-.075,0,.012),(.1,.52,.022))
        o.box('bridge','gold',(-.075,0,-.024),(.1,.3,.05))
        o.post('coupling','gold',-.08,0,.37,.44,.049)
        for side in (-1,1):
            o.beam('yoke','gold',(-.08,0,.392),(-.08,.25*side,.392),.036)
    elif kind=='five':
        o.box('spine','metal',(-.15,0,-.06),(.045,.04,.72))


def heads_model(heads):
    template = components()
    position, top, used = {}, {}, []
    for row in heads:
        i,kind = row['id'],row['kind']
        yaw = direction(row['facing_deg'])
        o = Instance('head',HEAD,row['xyz'],yaw,i)
        o.obj['variant'] = kind
        o.obj['fit_views'] = row['views']
        o.obj['bearing'] = row['facing_deg']
        if kind in ('plate','stack'):
            for name,mesh in template.items():
                if name!='section' and (name!='backplate' or kind=='plate'):
                    o.attach(name,mesh,HEAD)
        else:
            special(o,kind,template)
        o.finish()
        position[i] = o.start - Vector((.12*cos(yaw),.12*sin(yaw),0))
        top[i] = position[i]+Vector((0,0,dict(pair=.36,four=.71,cluster=.43,pedestrian=.177).get(kind,.54)))
    return position,top,used
