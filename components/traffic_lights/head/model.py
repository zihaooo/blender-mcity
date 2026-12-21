"""Traffic lights / head. Dimensions in metres."""
from parts import Instance, ROOT, Vector, cos, direction, np, sin, uv_map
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
        bpy.data.objects.remove(ob)
    return parts


def special(o,kind,template):
    if kind=='pedestrian':
        o.box('case','gold',(-.10,0,0),(.2,.47,.46))
        o.box('face','iron',(.005,0,0),(.02,.436,.425))
        o.box('shade','iron',(.075,0,.225),(.16,.46,.02))
        for i in (-1,1):
            o.box('shade','iron',(.05,.224*i,0),(.11,.015,.45))
            o.post('hinge','metal',-.03,.232*i,-.186,.186,.012)
            o.box('latch','zinc',(.01,.236*i,0),(.04,.016,.076))
        for z in np.linspace(-.184,.184,15):
            o.box('louvre','slate',(.028,0,z),(.037,.407,.0025))
        return
    if kind=='cluster':
        lamps = [(-.212,.18,'red'),(.212,.18,'amber'),(0,-.18,'green')]
    elif kind=='five':
        lamps = [(0,.356,'red')]+[(y,z,col) for y in (-.2,.2) for z,col in [(0,'amber'),(-.356,'green')]]
        o.box('border','gold',(-.2,0,0),(.045,1.02,1.328))
        o.box('plate','iron',(-.17,0,0),(.018,.93,1.238))
    else:
        cols = ['red','green'] if kind=='pair' else ['red','amber','green','green']
        lamps = [(0,.3556*((len(cols)-1)*.5-i),c) for i,c in enumerate(cols)]
    # Same door, ring, tilted visor and curved LED cover as head 050.
    # Each original part is already centred on its own lamp in the stack.
    for j,(y,z,col) in enumerate(lamps):
        o.box('section','gold',(-.103,y,z),(.194,.353,.353))
        o.box('rear','gold',(-.205,y,z),(.028,.294,.31))
        for sign in (-1,1):
            o.post('hinge','gold',-.029,y-.181,z+sign*.11-.032,z+sign*.11+.032,.014)
            o.rod('latch','metal',(-.047,y+.18,z+sign*.11),(.025,y+.18,z+sign*.11),.009)
        for prefix in ('door','visor','lens','lit'):
            part=template[prefix+'_'+col]
            obj=o.attach(f'{prefix}_{col}_{j}',part,HEAD)
            obj.location=(0,y,z-{'red':.3556,'amber':0,'green':-.3556}[col])
    if kind=='cluster':
        o.box('frame','gold',(-.20,0,0),(.05,.56,.25))
        o.post('coupling','gold',-.12,0,.24,.4,.049)
        for side in (-1,1):
            o.beam('yoke','metal',(-.14,0,.30),(-.14,.22*side,.315),.046)
    elif kind=='five':
        o.box('spine','metal',(-.238,0,0),(.05,.06,1.17))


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
                if name!='backplate' or kind=='plate':
                    o.attach(name,mesh,HEAD)
        else:
            special(o,kind,template)
        o.finish()
        position[i] = o.start - Vector((.12*cos(yaw),.12*sin(yaw),0))
        top[i] = position[i]+Vector((0,0,dict(pair=.36,four=.71,cluster=.35,pedestrian=.23).get(kind,.54)))
    return position,top,used
