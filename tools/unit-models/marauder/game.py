"""Convert the Marauder's editable Blender plates to indexed rigid joints, retaining weighted normals."""
from collections import defaultdict
from math import sin, cos, sqrt, pi
from pathlib import Path
from unit_model_geometry import MODEL_UNITS_PER_METRE

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from finish import ARMOUR_PRIMER, FINISH, COAT, pigment, project
from glb_geometry import write_glb


def role(surface):
    if surface in COAT:
        return 'paint'
    if surface in ('Chrome','Nickel','Steel','Copper'):
        return 'authored/alloy'
    if surface in ('Glass','Amber','Quartz','Ceramic'):
        return 'authored/glazing'
    if surface in ('Rubber','Carbon','Ivory','Rescue','Ochre'):
        return 'detail'
    return 'authored/chassis'


def finishes():
    # The GpuUnitCamouflage paint role requests a monochrome plate. Its .tres supplies normal and ORM
    # to the board shader under the livery. Other surfaces retain their own pigment in every scheme.
    result = []
    for key, sample in (('paint','Primer'),('detail','Carbon'),('authored/chassis','Graphite'),
                        ('authored/glazing','Glass'),('authored/alloy','Nickel')):
        _, roughness, metallic = FINISH[sample]
        entry = dict(id=key, roughness=roughness, metallic=metallic)
        if key == 'paint':
            prefix = f'../../../board/textures/{ARMOUR_PRIMER}_'
            entry['textures'] = [dict(type=kind, filename=prefix+name+'.png')
                                 for kind,name in [('DIFFUSE','albedo'),('NORMAL','normal'),('METALLIC_ROUGHNESS','orm')]]
        result.append(entry)
    return result


def reduce_rings(mesh, sides, keep):
    """Reduce round profiles before triangulation. Leave the source mesh and cap boundaries intact."""
    result = mesh.copy()
    bm = bmesh.new()
    bm.from_mesh(result)
    bm.verts.ensure_lookup_table()
    mapping = {}
    for start in range(0,len(bm.verts),sides):
        for i in range(sides):
            target = round(round(i*keep/sides)*sides/keep) % sides
            if target != i:
                mapping[bm.verts[start+i]] = bm.verts[start+target]
    bmesh.ops.weld_verts(bm,targetmap=mapping)
    bm.normal_update()
    bm.to_mesh(result)
    bm.free()
    result.update()
    return result


def shell_meshes(parts, level):
    """Use one radius segment on primary panels for LOD0. Fine fittings disappear before the silhouette."""
    dg = bpy.context.evaluated_depsgraph_get()
    temporary = []
    for obj in parts:
        tier = obj['tier']
        if tier > (4,1,0)[level]:
            continue
        sides = obj.get('sides',0)
        capped = min(sides, ((32,24,14,10,6),(12,10),(8,))[level][tier])
        if level == 0 and not sides and tier <= 1 and obj.modifiers:
            yield obj, obj.evaluated_get(dg).data, True
        elif sides > capped:
            mesh = reduce_rings(obj.data,sides,capped)
            yield obj,mesh,False
            temporary.append(mesh)
        else:
            yield obj,obj.data,False
    if temporary:
        bpy.data.batch_remove(temporary)


def shade_cavities(vertices, points, grouped):
    """Soft contact darkening baked into linear vertex pigment, with one blocker set per arm form."""
    # Sample the same sphere for every point. Nearby faces matter more than far-away ones.
    rays = []
    for i in range(56):
        z = 1-(2*i+1)/56
        r,a = sqrt(1-z*z),i*pi*(3-sqrt(5))
        rays.append(Vector((r*cos(a),r*sin(a),z)))
    by_form = defaultdict(list)
    for (joint, material), indices in grouped.items():
        if '#vent-' in joint:
            continue
        by_form[joint.partition('@')[2]].extend(zip(*[iter(indices)]*3))
    positions = [p for p,_ in points]
    def blockers(*options):
        return BVHTree.FromPolygons(positions, by_form[''] + [tri for k in options for tri in by_form[k]],
                                    all_triangles=True)
    stock = blockers('forearm','wrist')
    short = blockers('elbow')
    hand = blockers('forearm','hand')
    for (group, material), indices in grouped.items():
        scene = short if group.endswith('@elbow') else hand if group.endswith('@hand') else stock
        for i in set(indices):
            p,n = points[i]
            total = blocked = 0.
            source = p+n*.019
            for ray in rays:
                cosine = ray.dot(n)
                if cosine <= 0:
                    continue
                total += cosine
                distance = scene.ray_cast(source,ray,3.75)[3]
                if distance is not None:
                    blocked += cosine*(1-distance/3.75)
            shade = 1-.52*blocked/total
            v = vertices[i]
            vertices[i] = (*v[:6], *(c*shade for c in v[6:9]), *v[9:])


def assemble(joints, parts, level):
    vertices, grouped, samples = [], defaultdict(list), []
    for obj,mesh,bevel in shell_meshes(parts,level):
        g, surface = obj.parent.name, obj['surface']
        material = role(surface)
        tris = grouped[g,material]
        colors = pigment(FINISH[surface][0])[:3]
        if material == 'paint':
            colors = tuple(min(1,c/.35) for c in colors)
        if surface == 'Glass':
            colors=(.65,.068,.018)
        uv = material == 'paint'
        fitting = obj['tier'] >= 3
        smooth = obj.get('sides',0) > 8 or bevel
        normals = mesh.corner_normals if smooth else None
        points = [v.co+obj.location for v in mesh.vertices]
        rest = [p+obj.parent.matrix_world.translation for p in points]
        # Triangle fans from the original quads share position, normal, pigment and projection.
        indices = {}
        width = obj.modifiers[0].width if bevel else 0
        for tri in mesh.loop_triangles:
            if tri.area < 1e-9:
                continue
            f = mesh.polygons[tri.polygon_index]
            # Project the broad plates per face. Only narrow fillets interpolate between the two
            # UV islands, sharing vertices with both plates instead of adding a seam on each edge.
            fillet = False
            if bevel and uv:
                a,b,c = (points[i] for i in tri.vertices)
                fillet = 2*tri.area < 2*width*max((a-b).length,(b-c).length,(c-a).length)
            for i, loop in zip(tri.vertices,tri.loops):
                n = mesh.vertices[i].normal if fitting else normals[loop].vector if smooth else f.normal
                if n.length_squared < .8:
                    n = f.normal
                u,v = project(n if fillet else f.normal,rest[i]) if uv else (0,0)
                key = i, tuple(round(x,4) for x in n), u, v
                if key not in indices:
                    indices[key] = len(vertices)
                    vertices.append((*points[i], *n, *colors, 1, u, -v))
                    samples.append((rest[i],n.copy()))
                tris.append(indices[key])
    shade_cavities(vertices, samples, grouped)
    print('LOD',level,len(vertices),'vertices',sum(len(t)//3 for t in grouped.values()),'triangles',flush=True)

    def node(obj):
        return dict(id=obj.name,translation=list(obj.location),
                    parts=[dict(meshpartid=group+'/'+material,materialid=material) for group,material in grouped
                           if group == obj.name],
                    children=[node(child) for child in joints.values() if child.parent == obj])
    mesh = dict(attributes=['POSITION','NORMAL','COLOR','TEXCOORD0'],
                vertices=[x for v in vertices for x in v],
                parts=[dict(id=g+'/'+m,type='TRIANGLES',indices=faces) for (g,m), faces in grouped.items()])
    return dict(id='marauder',nodes=[node(joints['root'])],meshes=[mesh],materials=finishes())


def viewer_copy(model, root, work):
    """A portable, metre-scale bare MAD-3R for viewers without the runtime's anatomy and LOD selection."""
    mesh, = model['meshes']
    # Only the display copy is changed here, after the complete game file was written.
    def select(node):
        node['children'] = [c for c in node['children'] if not c['id'].endswith(('@hand','@elbow'))]
        keep.update(p['meshpartid'] for p in node['parts'])
        for child in node['children']:
            select(child)

    keep = set()
    body, = model['nodes']
    select(body)
    body['scale'] = [1 / MODEL_UNITS_PER_METRE] * 3
    mesh['parts'] = [part for part in mesh['parts'] if part['id'] in keep]
    remap = {}
    for part in mesh['parts']:
        part['indices'] = [remap.setdefault(i,len(remap)) for i in part['indices']]
    mesh['vertices'] = [v for i in remap for v in mesh['vertices'][i*12:i*12+12]]
    paint = next(m for m in model['materials'] if m['id']=='paint')
    paint.update(diffuse=[.55,.55,.55],roughness=1,metallic=1)
    for texture in paint['textures']:
        name = Path(texture['filename']).name
        texture.update(filename=name,data=(root/'data/models/board/textures/units'/name).read_bytes())
    review = work/'review'
    review.mkdir(exist_ok=True)
    write_glb(review/'Marauder-unarmed.glb',model=model,linear_colors=True)


def export(joints, parts, root, work):
    beveled = [(o.modifiers[0],o.modifiers[0].segments) for o in parts if o.modifiers]
    try:
        for mod, segments in beveled:
            mod.segments=1
            mod.harden_normals=False
        bpy.context.view_layer.update()
        levels={level:assemble(joints,parts,level) for level in range(3)}
    finally:
        for mod,segments in beveled:
            mod.segments=segments
            mod.harden_normals=True
        bpy.context.view_layer.update()
    if any(len(model['meshes'][0]['vertices'])//12 > 65535 for model in levels.values()):
        raise ValueError('An LOD exceeds the 16-bit index range of RigidGlb')
    write_glb(work / 'marauder.glb',levels=levels,linear_colors=True)
    viewer_copy(levels[0],root,work)
