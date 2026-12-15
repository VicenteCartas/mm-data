"""Shared metalwork and Material Maker coating for the Marauder studio and game export."""
from math import pi, cos, sin
import bpy
from mathutils import Vector
from glb_geometry import linear

# sRGB, roughness, metallic. The three neutral plating values go through the same camouflage role.
FINISH = {
    'Primer':   ('a3a7ac', .47, .36),
    'Inset':    ('85898b', .49, .38),
    'Shadow':   ('60666a', .55, .36),
    'Rubber':   ('20262b', .71, .04),
    'Carbon':   ('30373d', .59, .18),
    'Graphite': ('454d54', .46, .57),
    'Steel':    ('646d73', .41, .70),
    'Nickel':   ('909599', .38, .78),
    'Chrome':   ('c6c6bd', .23, .89),
    'Copper':   ('ac7246', .37, .75),
    'Ivory':    ('ece7d6', .58, .06),
    'Rescue':   ('e2682b', .50, .09),
    'Ochre':    ('ebae47', .46, .19),
    'Glass':    ('9b2a0d', .095, .66),
    'Ceramic':  ('8a1812', .24, .28),
    'Amber':    ('ff781e', .17, .24),
    'Quartz':   ('9edeea', .13, .37),
}
ARMOUR_PRIMER = 'units/armour-primer'
COAT = ('Primer', 'Inset', 'Shadow')
LIGHTS = {'Amber': 2.7, 'Quartz': 2.15, 'Glass': .048}


def pigment(hex_color):
    return tuple(linear(c/255) for c in bytes.fromhex(hex_color)) + (1.0,)


def project(n, p):
    # Rest-space UVs follow each plate through animation. Invert V when writing glTF.
    if abs(n.z) >= max(abs(n.x),abs(n.y)):
        return (p.x if n.z>0 else -p.x)/8.5, p.y/8.5
    if abs(n.x) >= abs(n.y):
        return (p.y if n.x>0 else -p.y)/8.5, p.z/8.5
    return (-p.x if n.y>0 else p.x)/8.5, p.z/8.5


def paintwork(root):
    images = {}
    for code in ('albedo', 'orm', 'normal'):
        path = root / f'data/models/board/textures/{ARMOUR_PRIMER}_{code}.png'
        image = bpy.data.images.load(str(path))
        if code != 'albedo':
            image.colorspace_settings.name = 'Non-Color'
        image.pack()
        images[code] = image
    # A single swatch dyes all plating in the studio. The runtime uses its owner's camo instead.
    dye = bpy.data.node_groups.new('Marauder  /  livery', 'ShaderNodeTree')
    dye.interface.new_socket(name='Paint', in_out='OUTPUT', socket_type='NodeSocketColor')
    swatch = dye.nodes.new('ShaderNodeRGB')
    swatch.name = 'Livery'
    swatch.label = 'White leaves the neutral base'
    swatch.outputs[0].default_value = (1,1,1,1)
    output = dye.nodes.new('NodeGroupOutput')
    output.location.x = 260
    dye.links.new(swatch.outputs[0], output.inputs[0])
    result = {}
    for name, (hex_code, rough, metal) in FINISH.items():
        mat = bpy.data.materials.new('MAD  /  ' + name)
        result[name] = mat
        rgb = pigment(hex_code)
        mat.diffuse_color, mat.roughness, mat.metallic = rgb, rough, metal
        mat.use_nodes = True
        tree = mat.node_tree
        nodes, link = tree.nodes, tree.links.new
        bsdf = next(node for node in nodes if node.type == 'BSDF_PRINCIPLED')
        output = next(node for node in nodes if node.type == 'OUTPUT_MATERIAL')
        bsdf.location = (670, 480)
        output.location = (1040, 480)
        inputs = bsdf.inputs
        def node(kind, x, y, label):
            n = nodes.new('ShaderNode' + kind)
            n.location = (x, y)
            n.label = label
            return n
        inputs['Base Color'].default_value = rgb
        inputs['Roughness'].default_value = rough
        inputs['Metallic'].default_value = metal
        if name in LIGHTS:
            inputs['Emission Color'].default_value = rgb
            inputs['Emission Strength'].default_value = LIGHTS[name]
        if name in ('Glass', 'Amber', 'Quartz'):
            inputs['Coat Weight'].default_value = .72
            inputs['Coat Roughness'].default_value = .065
            if name == 'Glass':
                facing = node('LayerWeight', -200, 480, 'Polarised safety glass')
                ramp = node('ValToRGB', 70, 480, 'Ruby laminate')
                ramp.color_ramp.elements[0].color = pigment('370d0a')
                ramp.color_ramp.elements[1].color = pigment('fa8936')
                ramp.color_ramp.elements.new(.28).color = pigment('b9360a')
                ramp.color_ramp.elements.new(.59).color = pigment('ef721e')
                link(facing.outputs['Facing'], ramp.inputs[0])
                link(ramp.outputs[0], inputs['Base Color'])
            continue
        coord = node('TexCoord', -1060, 50, 'Rest projection / 2.36 m')
        tex = {}
        for i, code in enumerate(images):
            sample = node('TexImage', -800, 520-i*365, 'Material Maker  ·  ' + code.upper())
            sample.image = images[code]
            link(coord.outputs['UV'], sample.inputs[0])
            tex[code] = sample.outputs[0]
        multiply = node('MixRGB', -150, 410, 'Mottling and abrasion')
        multiply.blend_type = 'MULTIPLY'
        multiply.inputs[0].default_value = .72 if name in COAT else .32
        multiply.inputs[1].default_value = rgb
        link(tex['albedo'], multiply.inputs[2])
        channels = node('SeparateColor', -450, 65, 'R  AO     G  Roughness     B  Steel')
        link(tex['orm'], channels.inputs[0])
        if name in COAT:
            livery = node('Group', -790, 790, 'Preview paint')
            livery.node_tree = dye
            tone = node('MixRGB', -446, 598, 'Undercoat')
            tone.blend_type = 'MULTIPLY'
            tone.inputs[0].default_value = 1
            tone.inputs[1].default_value = rgb
            link(livery.outputs[0], tone.inputs[2])
            link(tone.outputs[0], multiply.inputs[1])
            reveal = node('MixRGB', 118, 510, 'Chips reveal bare alloy')
            reveal.inputs[2].default_value = pigment('79716a')
            link(channels.outputs[2], reveal.inputs[0])
            link(multiply.outputs[0], reveal.inputs[1])
            link(reveal.outputs[0], inputs['Base Color'])
            alloy = node('Math', 104, 34, 'Bare metal')
            alloy.operation = 'MAXIMUM'
            alloy.inputs[1].default_value = metal
            link(channels.outputs[2], alloy.inputs[0])
            link(alloy.outputs[0], inputs['Metallic'])
        else:
            link(multiply.outputs[0], inputs['Base Color'])
        gloss = node('Math', 122, 218, 'Satin finish')
        gloss.operation = 'MULTIPLY_ADD'
        gloss.inputs[1].default_value = .73
        gloss.inputs[2].default_value = rough - .385
        link(channels.outputs[1], gloss.inputs[0])
        link(gloss.outputs[0], inputs['Roughness'])
        normal = node('NormalMap', 313, -184, 'Rolled finish')
        normal.inputs['Strength'].default_value = .78
        link(tex['normal'], normal.inputs['Color'])
        link(normal.outputs[0], inputs['Normal'])
    return result


def camo_preview(root, control, parts, bounds):
    """Give the studio a switchable MegaMek pattern. The game computes these coordinates itself."""
    # GpuUnitCamouflage normalizes the rest pose across the whole unit. unit-material.vert
    # chooses the dominant projection at each vertex. Blender's UV origin is at the bottom.
    low, high = Vector(bounds['min']), Vector(bounds['max'])
    span = high - low
    for obj in parts:
        if obj['surface'] not in COAT:
            continue
        mesh = obj.data
        layer = mesh.uv_layers.new(name='Rest paint', do_init=False)
        for face in mesh.polygons:
            nx, ny, nz = map(abs, face.normal)
            for i in face.loop_indices:
                p = obj.matrix_world @ mesh.vertices[mesh.loops[i].vertex_index].co
                x, y, z = ((p[k] - low[k]) / span[k] for k in range(3))
                layer.data[i].uv = (y, z) if nx > max(ny, nz) else (x, z) if ny > nz else (x, y)
        mesh.uv_layers.active_index = 0
        mesh.uv_layers[0].active_render = True

    tree = bpy.data.node_groups['Marauder  /  livery']
    coord = tree.nodes.new('ShaderNodeUVMap')
    coord.uv_map = 'Rest paint'
    coord.location = (-540, -245)
    sample = tree.nodes.new('ShaderNodeTexImage')
    sample.name = 'MegaMek camo'
    sample.label = 'Choose a MegaMek camo image'
    sample.location = (-290, -245)
    sample.extension = 'MIRROR'
    sample.image = bpy.data.images.load(str(root / 'data/images/camo/Standard Camouflage/Digital/Woodland.png'))
    sample.image.pack()
    mix = tree.nodes.new('ShaderNodeMixRGB')
    mix.location = (325, 0)
    mix.label = 'Preview camo on root'
    control['Preview camo'] = False
    control.id_properties_ui('Preview camo').update(description='Show the studio image instead of the solid swatch')
    driver = mix.inputs[0].driver_add('default_value').driver
    driver.type = 'AVERAGE'
    target = driver.variables.new().targets[0]
    target.id = control
    target.data_path = '["Preview camo"]'
    # The solid swatch multiplies neutral primer. Normalize an image against that same primer.
    gain = tree.nodes.new('ShaderNodeVectorMath')
    gain.operation = 'SCALE'
    gain.inputs['Scale'].default_value = 1 / pigment(FINISH['Primer'][0])[1]
    gain.location = (47, -240)
    gain.label = 'Neutral pigment compensation'
    output = next(n for n in tree.nodes if n.type == 'GROUP_OUTPUT')
    output.location.x = 595
    link = tree.links.new
    link(coord.outputs[0], sample.inputs[0])
    link(sample.outputs[0], gain.inputs[0])
    link(tree.nodes['Livery'].outputs[0], mix.inputs[1])
    link(gain.outputs[0], mix.inputs[2])
    link(mix.outputs[0], output.inputs[0])


def studio(scene):
    """A long key strip puts clean highlights on the canopy and the leading edges."""
    world = bpy.data.worlds.new('Drydock  /  softbox')
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (.31, .38, .5, 1)
    bg.inputs['Strength'].default_value = .74
    collection = bpy.data.collections.new('99  /  Studio   ·   excluded from export')
    scene.collection.children.link(collection)
    target = Vector((0, 1, 25))
    def aim(name, data, pos, focus=target):
        obj = bpy.data.objects.new(name, data)
        obj.location = pos
        obj.rotation_euler = (focus - obj.location).to_track_quat('-Z', 'Y').to_euler()
        collection.objects.link(obj)
        return obj
    for name, pos, size, power, color in [
        ('Overhead strip', (-33, 36, 77), (42, 16), 63000, (1, .92, .79)),
        ('Cool return', (42, 38, 47), (33, 43), 37000, (.66, .81, 1)),
        ('Back edge', (-18, -47, 62), (28, 9), 134000, (.7, .86, 1)),
        ('Warm kicker', (45, -25, 41), (10, 35), 50000, (1, .66, .43)),
        ('Visor strip', (31, 51, 16), (4, 25), 8500, (1, .96, .89)),
        ('Bounce', (-41, 22, 21), (18, 42), 15600, (.81, .86, 1)),
    ]:
        light = bpy.data.lights.new(name, 'AREA')
        light.energy, light.color = power, color
        light.shape = 'RECTANGLE'
        light.size, light.size_y = size
        aim(name, light, pos)
    ground = bpy.data.meshes.new('Sweep')
    # Long circular studio cyclorama. The horizon stays clear from the back and both sides too.
    profile = [(210+88*sin(i*pi/36),87.988-88*cos(i*pi/36)) for i in range(19)] + [(298,230)]
    pts = [(radius*cos(i*pi/48),radius*sin(i*pi/48),height) for radius,height in profile for i in range(96)]
    faces = [tuple(range(96))]
    for j in range(len(profile)-1):
        for i in range(96):
            a,b = j*96+i,j*96+(i+1)%96
            faces.append((b,a,a+96,b+96))
    ground.from_pydata(pts, [], faces)
    for poly in ground.polygons:
        poly.use_smooth = poly.index > 0
    floor = bpy.data.objects.new('Studio sweep', ground)
    collection.objects.link(floor)
    mat = bpy.data.materials.new('Studio  /  slate')
    mat.use_nodes = True
    node = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    node.inputs['Base Color'].default_value = (.027,.039,.054,1)
    node.inputs['Roughness'].default_value = .73
    node.inputs['Emission Color'].default_value = (.009,.014,.022,1)
    node.inputs['Emission Strength'].default_value = .77
    floor.data.materials.append(mat)
    camera = bpy.data.cameras.new('Portrait')
    camera.lens = 84
    camera.clip_end = 1500
    scene.camera = aim('Marauder  /  three-quarter', camera, (-88, 132, 75), Vector((0, 4, 25)))
    scene.render.engine = 'CYCLES'
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 2000
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.render.image_settings.file_format = 'PNG'
    return collection
