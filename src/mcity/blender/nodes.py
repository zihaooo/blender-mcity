"""Short way to write shader nodes, and the one place where pictures for road materials are loaded.

    net = Net(material)                  position in MAP metres is net.p
    grain = net.noise(90., 3.)
    net.put(net.scale(colour, grain), net.shader.inputs['Base Color'])
"""
from pathlib import Path

import bpy

pictures = {}


def picture(path, colour=False):
    """The picture of this file, packed into the scene, each file once. colour=False: plain values, such as a mask.

    All pictures of roads and prints come through here, so that they can move into a linked library later."""
    path = Path(path).resolve()
    if path not in pictures:
        image = bpy.data.images.load(str(path))
        image.name = ('print_' if path.parent.name == 'prints' else 'road_')+path.stem
        image.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
        image.pack()
        pictures[path] = image
    return pictures[path]


class Net:
    """The nodes of one material or node group. Values may be numbers or outputs of other nodes."""

    def __init__(self, owner, place=None):
        self.tree = getattr(owner, 'node_tree', owner)
        self.n, self.l = self.tree.nodes, self.tree.links
        self.shader = self.n.get('Principled BSDF')
        self.p = place or self.new('ShaderNodeNewGeometry').outputs['Position']

    def new(self, kind, **settings):
        node = self.n.new(kind)
        for k, v in settings.items():
            setattr(node, k, v)
        return node

    def put(self, value, socket):
        if hasattr(value, 'node'):
            self.l.new(value, socket)
        else:
            socket.default_value = value

    def math(self, op, *values, clamp=False):
        node = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for socket, v in zip(node.inputs, values):
            self.put(v, socket)
        return node.outputs[0]

    def noise(self, scale, detail=3., rough=.55, place=None):
        node = self.new('ShaderNodeTexNoise')
        self.put(place or self.p, node.inputs['Vector'])
        for k, v in (('Scale', scale), ('Detail', detail), ('Roughness', rough)):
            node.inputs[k].default_value = v
        return node.outputs[0]

    def ramp(self, value, low, high):
        """0 at low, 1 at high, straight between, clamped. low may be the larger one."""
        return self.math('MULTIPLY_ADD', value, 1/(high-low), -low/(high-low), clamp=True)

    def scale(self, colour, factor):
        node = self.new('ShaderNodeVectorMath', operation='SCALE')
        self.put(colour, node.inputs[0])
        self.put(factor, node.inputs['Scale'])
        return node.outputs[0]

    def mix(self, factor, a, b):
        """a where factor is 0, b where it is 1, for colours."""
        node = self.new('ShaderNodeMix', data_type='RGBA')
        for v, k in ((factor, 0), (a, 6), (b, 7)):
            self.put((*v, 1.) if isinstance(v, tuple) and len(v) == 3 else v, node.inputs[k])
        return node.outputs[2]

    def on_map(self, image, corner, size, extension='EXTEND'):
        """Value of a picture that lies on the site: corner = MAP x, y of its lower left corner, size = metres."""
        xy = self.new('ShaderNodeSeparateXYZ')
        self.put(self.p, xy.inputs[0])
        uv = self.new('ShaderNodeCombineXYZ')
        for i in (0, 1):
            self.put(self.math('MULTIPLY_ADD', xy.outputs[i], 1/size[i], -corner[i]/size[i]), uv.inputs[i])
        node = self.new('ShaderNodeTexImage', image=image, extension=extension)
        self.put(uv.outputs[0], node.inputs[0])
        return node.outputs[0]
