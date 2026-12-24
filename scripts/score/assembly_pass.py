"""In-memory Cycles material override for visibility of each physical assembly."""
import bpy


def configure(scene):
    # One ID per parent. Encode in 4-bit channels for tolerance to quantization.
    names = [''] + sorted(o.name for o in scene.objects if o.type == 'EMPTY')
    assert len(names) < 4096
    index = {name: i for i, name in enumerate(names)}
    for obj in scene.objects:
        if obj.type in {'MESH','FONT'}:
            k = index[obj.parent.name]
            obj.color = (*[((k >> n) & 15)/15 for n in (0, 4, 8)], 1.)
    mat = bpy.data.materials.new('assembly_index')
    if not mat.node_tree:
        mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    info = tree.nodes.new('ShaderNodeObjectInfo')
    emission = tree.nodes.new('ShaderNodeEmission')
    output = tree.nodes.new('ShaderNodeOutputMaterial')
    tree.links.new(info.outputs['Color'], emission.inputs['Color'])
    tree.links.new(emission.outputs[0], output.inputs['Surface'])
    for layer in scene.view_layers:
        layer.material_override = mat
    scene.world = bpy.data.worlds.new('Index background')
    scene.world.color = (0., 0., 0.)
    scene.view_settings.view_transform = 'Raw'
    scene.render.dither_intensity = 0
    scene.cycles.samples = 1
    scene.cycles.max_bounces = 0
    scene.cycles.pixel_filter_type = 'BOX'
    return names
