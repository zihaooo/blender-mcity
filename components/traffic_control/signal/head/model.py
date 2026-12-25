"""Traffic lights / head: three 12 inch sections in polycarbonate and their variants. Dimensions in metres.

Head frame: origin in the middle lens centre on the door face, x out of the face, y to the right seen from the front, z up.
The housing was measured on two photos of the user from straight below, its folds and lugs on photos from behind. Its depth is
the middle between these photos (165 mm) and nine side views of the drive (150 mm). Visor and lens follow the datasheets of
Econolite and GE and a fit to the photos of the user.
"""
from math import atan2, ceil, sqrt
from mcity.blender.parts import Instance, Matrix, Vector, cos, direction, materials, np, pi, sin, uv_map
from components.traffic_control.signal.head.pedestrian import TALL, pedestrian
from components.shared.panel.model import panel, rectangle
import bmesh
import bpy


HEAD = 'traffic_control/signal/head'
SECTION = .3556          # height of one section, 14 inches
CENTRE = dict(red=SECTION, amber=0., green=-SECTION)
DOOR = dict(width=.346, height=.3516, depth=.010)
RIM = dict(front=-.012, back=-.049, width=.336)
# Half cross-section of the back, (x, y) from the rim to the flat middle: at the joints, and where it is deepest.
JOINT = (-.049, .120), (-.137, .0525)
DEEP = (-.050, .162), (-.157, .063)
BAND = .040, .030          # half height of the deepest part, at the rim and at the back
GROOVE = .001          # half the seam between two sections
HUB = dict(x=-.0925, radius=.037, height=.0066)          # round seat of the hanger on both ends
LUG = dict(z=.122, height=.018, depth=.022, width=.181)          # small eyes on both sides, with a bolt on the right
VISOR = dict(length=.27, tilt=pi/60, inner=.146, wall=.00254, slot=52.5)          # slot: degrees left open at the bottom
LENS = dict(radius=.1375, rim=-.017, dome=.064, rings=16)          # the shell starts behind the door and rises 64 mm
FACET = .00465          # staggered pillow facets of the lens
ROUND = 96          # segments of a full circle
TINT = dict(red=(.10, .035, .035), amber=(.10, .07, .025), green=(.035, .055, .06))
LIGHT = dict(red=(1, .03, .02), amber=(1, .35, 0), green=(0, 1, .55))


def plain(name, colour, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    shader = m.node_tree.nodes['Principled BSDF'].inputs
    shader['Base Color'].default_value, shader['Roughness'].default_value = colour, rough
    return m


def lamp(name, tint, light):
    """Clear coat over tinted facets. The nodes lamp_colour and lamp_strength set the light; 0 is off."""
    m = plain(name, (.8, .8, .8, 1), .35)
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    shader = nodes['Principled BSDF'].inputs
    shader['Coat Weight'].default_value, shader['Coat Roughness'].default_value, shader['Coat IOR'].default_value = 1, .03, 1.58

    def op(kind, *values):
        n = nodes.new('ShaderNodeMath')
        n.operation = kind
        for socket, v in zip(n.inputs, values):
            if isinstance(v, (int, float)):
                socket.default_value = v
            else:
                link(v, socket)
        return n.outputs[0]

    def value(kind, label, content):
        n = nodes.new(kind)
        n.name = n.label = label
        n.outputs[0].default_value = content
        return n.outputs[0]

    split = nodes.new('ShaderNodeSeparateXYZ')
    link(nodes.new('ShaderNodeTexCoord').outputs['Object'], split.inputs[0])
    v = op('DIVIDE', split.outputs['Z'], FACET)
    # Every other row is offset by half a facet.
    u = op('ADD', op('DIVIDE', split.outputs['Y'], FACET), op('MULTIPLY', op('MODULO', op('FLOOR', v), 2), .5))
    pillow = op('MULTIPLY', *(op('SINE', op('MULTIPLY', op('FRACT', w), pi)) for w in (u, v)))
    scale = nodes.new('ShaderNodeVectorMath')
    scale.operation = 'SCALE'
    link(value('ShaderNodeRGB', 'lens_tint', (*tint, 1)), scale.inputs[0])
    link(op('ADD', .7, op('MULTIPLY', op('SUBTRACT', 1, pillow), 1.5)), scale.inputs['Scale'])          # light edges
    link(scale.outputs[0], shader['Base Color'])
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = .8, .0008
    link(pillow, bump.inputs['Height'])
    link(bump.outputs['Normal'], shader['Normal'])
    link(value('ShaderNodeRGB', 'lamp_colour', (*light, 1)), shader['Emission Color'])
    link(op('MULTIPLY', value('ShaderNodeValue', 'lamp_strength', 0), op('ADD', .75, op('MULTIPLY', pillow, .5))),
         shader['Emission Strength'])
    return m


def mesh(name, points, faces, mats, index=None, smooth=None):
    """Mesh with its normals outwards. index and smooth: material and shading of every face."""
    me = bpy.data.meshes.new(name)
    me.from_pydata(points, [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    for key, values in ('material_index', index), ('use_smooth', smooth):
        me.polygons.foreach_set(key, values or [0]*len(faces))
    uv_map(me)
    return me


def join(solids):
    """Points and faces of several solids, and the material of every face."""
    points, faces, index = [], [], []
    for p, f, m in solids:
        faces += [tuple(len(points)+i for i in q) for q in f]
        index += [m]*len(f)
        points += p
    return points, faces, index


def loft(rings):
    """Closed solid through rings with the same number of points."""
    n = len(rings[0])
    sides = [(a+i, a+(i+1)%n, a+n+(i+1)%n, a+n+i) for a in range(0, n*(len(rings)-1), n) for i in range(n)]
    return [p for r in rings for p in r], [tuple(range(n))[::-1], *sides, tuple(range(n*(len(rings)-1), n*len(rings)))]


def housing(count):
    """Housing of some sections above each other: folded back, lugs on both sides, seats of the hangers on both ends."""
    solids = []
    for z in (SECTION*((count-1)/2-i) for i in range(count)):
        rings = []
        for side in (-1, 1):
            low, high = z+side*(SECTION/2-GROOVE), [z+side*h for h in BAND]
            for profile, levels in [(JOINT, (low, low)), (DEEP, high)][::-side]:
                half = [(RIM['front'], RIM['width']/2, levels[0]), (RIM['back'], RIM['width']/2, levels[0]), *((*p, h) for p, h in zip(profile, levels))]
                rings.append(half+[(x, -y, h) for x, y, h in half[::-1]])
        solids.append((*loft(rings), 0))
        for side in (-1, 1):
            for h in (z-LUG['z'], z+LUG['z']):
                a, b = side*RIM['width']/2, side*LUG['width']
                solids.append((*loft([[(x, y, h+s*LUG['height']/2) for x, y in ((0, a), (0, b), (-LUG['depth'], b), (-LUG['depth'], a))]
                                      for s in (-1, 1)]), 0))
                if side > 0:
                    solids.append((*loft([[(x, .1765+.0045*cos(t), h+.0045*sin(t)) for t in np.linspace(0, 2*pi, 9)[1:]] for x in (-.034, .004)]), 1))
    top = count*SECTION/2-GROOVE
    for side in (-1, 1):
        solids.append((*loft([[(HUB['x']+HUB['radius']*cos(t), HUB['radius']*sin(t), side*h) for t in np.linspace(0, 2*pi, 25)[1:]]
                              for h in (top, top+GROOVE+HUB['height'])]), 0))
    return join(solids)


def circle():
    return np.linspace(0, 2*pi, ROUND, endpoint=False)


def strip(n, rows):
    """Faces between closed rings, whose points follow each other row by row."""
    return [(r*n+i, r*n+(i+1)%n, (r+1)*n+(i+1)%n, (r+1)*n+i) for r in range(rows-1) for i in range(n)]


def door():
    """Front of a section with the round hole for the visor, and its edge."""
    y, z = DOOR['width']/2, DOOR['height']/2
    turns = np.unique(np.concatenate([circle(), np.mod([atan2(b, a) for a in (-y, y) for b in (-z, z)], 2*pi)]))
    edge = [min(y/max(abs(cos(t)), 1e-9), z/max(abs(sin(t)), 1e-9)) for t in turns]
    rows = (0, [VISOR['inner']+VISOR['wall']]*len(turns)), (0, edge), (-DOOR['depth'], edge)
    return [(x, r*cos(t), r*sin(t)) for x, reach in rows for r, t in zip(reach, turns)], strip(len(turns), 3)


def visor():
    """Tunnel round the lens, tilted down, with a slot along its bottom. Points, faces, material and shading of every face."""
    n, gap = ceil(ROUND*(360-VISOR['slot'])/360), VISOR['slot']/360*pi
    reach, drop = VISOR['length']*cos(VISOR['tilt']), VISOR['length']*sin(VISOR['tilt'])
    points = [(x, r*cos(t), r*sin(t)-x/reach*drop) for t in np.linspace(-pi/2+gap, 3*pi/2-gap, n+1)
              for r in (VISOR['inner']+VISOR['wall'], VISOR['inner']) for x in (0, reach)]
    faces = [f for a in range(0, 4*n, 4) for f in ((a, a+4, a+5, a+1), (a+2, a+3, a+7, a+6), (a+1, a+5, a+7, a+3), (a, a+2, a+6, a+4))]
    ends = (0, 1, 3, 2), (4*n, 4*n+2, 4*n+3, 4*n+1)
    return points, [*faces, *ends], [0, 1, 0, 0]*n+[0, 0], [1, 1, 0, 0]*n+[0, 0]


def shell():
    """Lit front of the lamp: half an ellipse whose rim is hidden behind the door."""
    r, rim, dome, rings = (LENS[k] for k in ('radius', 'rim', 'dome', 'rings'))
    rows = [(rim+dome*sqrt(max(0, 1-q*q)), r*q) for q in np.sin(np.linspace(0, pi/2, rings+1)[1:])]
    points = [(rim+dome, 0, 0)]+[(x, q*cos(t), q*sin(t)) for x, q in rows for t in circle()]
    return points, [(0, 1+i, 1+(i+1)%ROUND) for i in range(ROUND)]+[tuple(1+i for i in f) for f in strip(ROUND, len(rows))]


def components():
    """Meshes shared by all heads. Doors, visors and lamps sit at the height of their colour in the stack of three."""
    yellow = plain('housing_yellow', materials['gold'].diffuse_color, .55)          # weathered, as measured in the photos
    black = plain('visor_inside_flat_black', (.012, .012, .012, 1), .9)
    parts = {}
    for name, count in ('housing', 3), ('section', 1):
        points, faces, index = housing(count)
        parts[name] = mesh(name, points, faces, [yellow, materials['metal']], index)
    for k, z in CENTRE.items():
        at = lambda points: [(x, y, h+z) for x, y, h in points]
        points, faces, index, smooth = visor()
        parts['visor_'+k] = mesh('visor_'+k, at(points), faces, [yellow, black], index, smooth)
        points, faces = door()
        parts['door_'+k] = mesh('door_'+k, at(points), faces, [yellow])
        points, faces = shell()
        parts['lit_'+k] = mesh('lit_'+k, at(points), faces, [lamp('lit_'+k, TINT[k], LIGHT[k])], smooth=[1]*len(faces))
        glass = LENS['radius']*sqrt(1-((-.001-LENS['rim'])/LENS['dome'])**2)          # where the lamp comes out of the door
        dark = [(-.001, r*cos(t), r*sin(t)) for r in (glass, VISOR['inner']) for t in circle()]
        parts['lens_'+k] = mesh('lens_'+k, at(dark), strip(ROUND, 2), [black])          # gap between lamp and door
    return dict(sorted(parts.items()))


def plate(o, width, height):
    """Backplate with round corners, black in front and yellow behind."""
    outline = rectangle(width,height,.05)
    panel(o,'plate','iron',-.0125,0,outline,depth=.0065)
    panel(o,'plate_back','gold',-.017,0,outline,depth=.0045)


def special(o,kind,template):
    if kind=='pedestrian':
        pedestrian(o)
        return
    if kind=='cluster':
        lamps = [(-.214,.2,'red'),(.214,.2,'amber'),(0,-.225,'green')]
    elif kind=='five':
        # The plate is flush with the doors. Its back is yellow.
        lamps = [(0,.395,'red')]+[(y,z,col) for y in (-.206,.206) for z,col in [(-.017,'amber'),(-.373,'green')]]
        plate(o,1.,1.335)
    else:
        cols = ['red','green'] if kind=='pair' else ['red','amber','green','green']
        lamps = [(0,SECTION*((len(cols)-1)*.5-i),c) for i,c in enumerate(cols)]
    for j,(y,z,col) in enumerate(lamps):
        o.attach(f'section_{j}',template['section'],HEAD).location=(0,y,z)
        for prefix in ('door','visor','lens','lit'):
            part=template[prefix+'_'+col]
            obj=o.attach(f'{prefix}_{col}_{j}',part,HEAD)
            obj.location=(0,y,z-CENTRE[col])
    if kind=='cluster':
        # A bridge joins the lower lamp to the pair, and a yoke hangs all three.
        o.box('bridge','gold',(-.075,0,.012),(.1,.52,.022))
        o.box('bridge','gold',(-.075,0,-.024),(.1,.3,.05))
        o.post('coupling','gold',-.08,0,.37,.44,.049)
        for side in (-1,1):
            o.beam('yoke','gold',(-.08,0,.392),(-.08,.25*side,.392),.036)


def body(o, kind, template):
    """Fill a head instance. Hangers and arms belong to the supports."""
    if kind not in ('plate','stack'):
        special(o,kind,template)
        return
    for name,mesh in template.items():
        if name!='section':
            o.attach(name,mesh,HEAD)
    if kind=='plate':
        plate(o,.616,1.328)


def twin(template, xyz, yaw):
    """Second face of a back-to-back pair. It is not in the list of heads. Returns the middle of its top."""
    o = Instance('span_head',xyz,yaw)
    body(o,'stack',template)
    o.finish()
    return o.start+Matrix.Rotation(yaw,3,'Z')@Vector((-.083,0,.54))


def heads_model(heads, hung):
    template = components()
    position, top, used = {}, {}, []
    for row in heads:
        i,kind = row['id'],row['kind']
        yaw = direction(row['facing_deg'])
        # A head that swings from a single hanger leans forward about its middle lens.
        lean = row.get('lean_deg',0)*pi/180
        o = Instance('head',row['xyz'],yaw,i)
        o.obj.rotation_euler.y = lean
        o.obj['variant'] = kind
        o.obj['fit_views'] = row['views']
        o.obj['bearing'] = row['facing_deg']
        body(o,kind,template)
        o.finish()
        position[i] = o.start - Vector((.12*cos(yaw),.12*sin(yaw),0))
        if i in hung:
            high = Vector((-.083,0,dict(four=.71,cluster=.44).get(kind,.54)))
            top[i] = o.start+Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(lean,3,'Y')@high
        else:
            top[i] = position[i]+Vector((0,0,dict(pair=.36,four=.71,cluster=.43,pedestrian=TALL/2).get(kind,.54)))
    return position,top,used,template
