"""Marauder. Author the shell and mechanisms in Blender, in the modular rig's +Y forward coordinates.

Run with Blender in background. See README.md. The assembled equipment belongs to MegaMek.
"""
from math import cos, sin, pi, radians
from pathlib import Path
import json
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
ROOT = TOOLS.parent
WORK = ROOT / '.work/marauder'
WORK.mkdir(parents=True, exist_ok=True)
sys.path[:0] = [str(TOOLS), str(HERE)]
from unit_mek_chassis import section
from unit_model_geometry import MODEL_UNITS_PER_METRE
from finish import camo_preview, paintwork, studio, project

recipe = next(r for r in json.loads((HERE.parent / 'chassis.json').read_text())['chassis'] if r['id'] == 'marauder')
SCALE = recipe['bodyScale']
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
scene = bpy.data.scenes.new('Marauder  |  bare chassis')
bpy.context.window.scene = scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1 / MODEL_UNITS_PER_METRE
mats = paintwork(ROOT)
parts, joints, origin, bins = [], {}, {}, {}
rig = bpy.data.collections.new('00  /  Biped rig')
scene.collection.children.link(rig)
side = 1


def mirror(p):
    return Vector((side * p[0], p[1], p[2]))


def joint(code, pivot, parent=None):
    p = mirror(pivot) * SCALE
    ob = bpy.data.objects.new(code, None)
    rig.objects.link(ob)
    ob.empty_display_type = 'PLAIN_AXES'
    ob.empty_display_size = .48
    if parent:
        ob.parent = joints[parent]
    ob.location = p - origin.get(parent, Vector())
    joints[code], origin[code] = ob, p
    group = bpy.data.collections.new(code + '  /  plating & structure')
    scene.collection.children.link(group)
    bins[code] = group


def piece(group, name, mat, points, faces, radius, tier, *, smooth=False):
    """One editable casting or sheet. Tiers run from silhouette (0) to close inspection (4)."""
    tag = group + '  ·  ' + name
    mesh = bpy.data.meshes.new(tag)
    verts = [mirror(p) * SCALE - origin[group] for p in points]
    center = sum(verts, Vector()) / len(verts)
    mesh.from_pydata([v - center for v in verts], [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if any(not e.is_manifold for e in bm.edges):
        raise ValueError('Open shell: ' + tag)
    for face in bm.faces:
        face.smooth = bool(radius or smooth)
    if smooth:
        for e in bm.edges:
            e.smooth = e.calc_face_angle() < radians(49)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    uv = mesh.uv_layers.new(name='Surface')
    for face in mesh.polygons:
        for i in face.loop_indices:
            uv.data[i].uv = project(face.normal, verts[mesh.loops[i].vertex_index]+origin[group])
    mesh.materials.append(mats[mat])
    obj = bpy.data.objects.new(tag, mesh)
    bins[group].objects.link(obj)
    obj.parent = joints[group]
    obj.location = center
    obj['tier'] = tier
    obj['surface'] = mat
    if radius:
        mod = obj.modifiers.new('Machined arris', 'BEVEL')
        mod.width = radius * SCALE
        mod.segments = 3 if radius >= .046 else 2
        mod.limit_method = 'ANGLE'
        mod.angle_limit = radians(26 if smooth else 16)
        mod.harden_normals = True
        mod.use_clamp_overlap = True
        mod.face_strength_mode = 'FSTR_AFFECTED'
        bn = obj.modifiers.new('Plate normals', 'WEIGHTED_NORMAL')
        bn.keep_sharp = True
        bn.weight = 75
        bn.use_face_influence = True
    parts.append(obj)
    return obj


def loft(g, name, mat, rings, r=.075, t=1, loop=False, smooth=False):
    """Loft matched profiles. A closed path through the profiles makes an open duct or a gasket."""
    n = len(rings[0])
    if any(len(ring) != n for ring in rings):
        raise ValueError(name)
    faces = []
    for k in range(len(rings) if loop else len(rings)-1):
        a, b = k*n, ((k+1) % len(rings))*n
        for i in range(n):
            j = (i + 1) % n
            faces.append((a+i, a+j, b+j, b+i))
    if not loop:
        faces.extend([tuple(range(n)), tuple(range((len(rings)-1)*n, len(rings)*n))])
    return piece(g, name, mat, [p for ring in rings for p in ring], faces, r, t, smooth=smooth)


def hull(g, name, mat, rows, r=.105, t=0, cut=.48, *, loop=False):
    # Station, half-breadth centre, keel, crest, full beam, optional chamfer and rake.
    rings = []
    for y, x, bottom, top, w, *options in rows:
        c = options[0] if options else cut
        slope = options[1] if len(options) > 1 else 0
        rings.append([(x+u, y+v*slope, (bottom+top)/2+v) for u, v in section(w, top-bottom, c)])
    return loft(g, name, mat, rings, r, t, loop)


def stack(g, name, mat, rows, r=.1, t=0, cut=.48):
    # Cross sections in XY rising from the ground.
    return loft(g, name, mat,
                [[(x+u, y+v, z) for u, v in section(w, d, opts[0] if opts else cut)]
                 for z, x, y, w, d, *opts in rows], r, t)


def plate(g, name, mat, axis, profile, a, b, r=.055, t=2, skew=(0, 0)):
    """Extruded outline on a principal plane. Skew follows the slope of the supporting skin."""
    def point(s, u, v):
        q = s + skew[0]*u + skew[1]*v
        return (q, u, v) if axis == 'x' else (u, q, v) if axis == 'y' else (u, v, q)
    return loft(g, name, mat, [[point(s, u, v) for u, v in profile] for s in (a, b)], r, t)


def box(g, name, mat, center, dims, r=.04, t=2, cut=0, rot=None):
    q = Matrix.Identity(3) if rot is None else rot
    return loft(g, name, mat, [[Vector(center) + q @ Vector((u, v, z)) for u, v in section(*dims[:2], cut)]
                               for z in (-dims[2]/2, dims[2]/2)], r, t)


def spun(g, name, mat, center, axis, profile, n=32, r=.025, t=2, ring=False):
    """Turn a profile of (axial offset, radius) about an axle."""
    d = Vector(axis).normalized()
    u = d.cross(Z if abs(d.z) < .95 else Y).normalized()
    v = d.cross(u)
    circle = [u*cos(2*pi*i/n) + v*sin(2*pi*i/n) for i in range(n)]
    obj = loft(g, name, mat, [[Vector(center) + s*d + w*a for a in circle] for s, w in profile],
               r, t, ring, smooth=n > 8)
    obj['sides'] = n
    return obj


def rod(g, name, mat, a, b, w, n=16, r=.02, t=2, end=None):
    d = Vector(b) - Vector(a)
    return spun(g, name, mat, a, d, [(0, w), (d.length, w if end is None else end)], n, r, t)


def fastener(g, p, axis, w=.105, t=4):
    # Recessed hex socket and a narrow burnished head.
    d = Vector(axis).normalized()
    rod(g, 'Lock ring', 'Steel', Vector(p)-.037*d, Vector(p)+.018*d, w, 12, .006, t)
    rod(g, 'Hex recess', 'Rubber', Vector(p)+.01*d, Vector(p)+.022*d, w*.59, 6, 0, t)


def conduit(g, name, mat, coords, radius, t=3, n=10):
    path = list(map(Vector, coords))
    prev = X if abs((path[1]-path[0]).normalized().x) < .9 else Y
    rings = []
    for i, p in enumerate(path):
        d = (path[min(i+1, len(path)-1)] - path[max(0, i-1)]).normalized()
        u = (prev - prev.dot(d)*d).normalized()
        v = d.cross(u)
        rings.append([p + radius*(u*cos(2*pi*j/n) + v*sin(2*pi*j/n)) for j in range(n)])
        prev = u
    loft(g, name, mat, rings, 0, t, smooth=True)


def cylinder(g, a, b, w, t=2):
    """A hydraulic link with a telescoping ram and ferrules."""
    length = (Vector(b)-Vector(a)).length
    direction = (Vector(b)-Vector(a)).normalized()
    def at(f):
        return Vector(a) + f*length*direction
    rod(g, 'Servo ram', 'Chrome', at(.01), b, w*.61, 18, .015, t)
    rod(g, 'Servo sleeve', 'Steel', a, at(.57), w, 20, .025, t)
    for f in (.07, .49):
        rod(g, 'Retaining collar', 'Graphite', at(f), at(f+.065), w*1.16, 20, .02, t+1)
    rod(g, 'Wiper seal', 'Copper', at(.57), at(.60), w*.91, 20, .01, t+1)


def bearing(g, center, radius, width, *, clock=0, t=1):
    """Annular covers with an inset service key. All offsets are measured from the bearing centre."""
    c = Vector(center)
    w, a = width/2, radius
    spun(g, 'Trunnion', 'Graphite', c, X, [(-w, .87*a), (-w+.14, a), (w-.1, a), (w, .92*a)], 48, .04, t)
    spun(g, 'Bearing race', 'Steel', c, X, [(w-.07,.92*a), (w+.1,.91*a), (w+.2,.84*a),
                                             (w+.2,.76*a), (w-.12,.73*a)], 48, .022, t+1, True)
    spun(g, 'Oil seal', 'Rubber', c, X, [(w-.02,.76*a),(w+.12,.76*a)], 48, .018, t+1)
    spun(g, 'Inspection cover', 'Nickel', c, X, [(w+.08,.65*a),(w+.2,.65*a),(w+.22,.56*a)], 40, .016, t+1)
    spun(g,'Cap witness','Graphite',c,X,[(w+.19,.53*a),(w+.23,.53*a),(w+.23,.507*a),(w+.19,.507*a)],44,.005,3,True)
    for k in (-1, 1):
        h = Matrix.Rotation(radians(clock),3,'X')
        box(g,'Cover key','Rubber',c+Vector((w+.226,0,0))+h@Vector((0,k*.293*a,0)),
            (.032,.54*a,.058*a),.009,t+2,rot=h)
        if k == 1 and a>2:
            box(g,'Index enamel','Rescue',c+Vector((w+.25,0,0))+h@Vector((0,k*.244*a,0)),
                (.019,.35*a,.035*a),.004,3,rot=h)
    for i in range(6):
        ang = 2*pi*i/6 + .18
        fastener(g, c + Vector((w+.2, .80*a*cos(ang), .80*a*sin(ang))), X, .043*a)


def spine():
    g = 'CT'
    # Narrow central keel, with a deep shadow beneath the joined dorsal plates.
    hull(g,'Pressure hull','Graphite',[
        (-15.8,0,40.5,46.6,4.86),(-12.36,0,37.8,48.05,7.49),
        (-4.2,0,35.54,49.5,8.03),(3.73,0,34.47,48.69,7.84),
        (10.72,0,33.96,45.72,6.16),(17.05,0,34.75,41.76,4.52),
        (19.41,0,35.58,39.65,3.25)],.175,0,.51)
    hull(g,'Ventral longeron','Shadow',[
        (-13.72,0,37.64,41.37,5.68),(-8.48,0,35,40.04,7.76),(-1.44,0,33.55,39.12,8.11),
        (6.58,0,33.25,37.54,8.36),(12.34,0,33.08,36.21,6.4),(18.81,0,34.92,37.49,3.24)],.152,0,.51)
    hull(g,'Stern cap','Inset',[(-16.44,0,41.08,46.75,5.45),(-13.63,0,40.09,49.63,7.43),
        (-9.89,0,40.76,50.52,8.26,.44,-.15)],.145,0)
    hull(g,'Armoured crown','Primer',[(-9.68,0,40.87,50.52,8.37,.44,-.15),
        (-6.64,0,41.68,50.87,8.45),(-1.16,0,41.17,50.54,8.13,.43,-.19)],.169,0)
    hull(g,'Nape','Inset',[(-.9,0,41.05,50.55,8.12,.44,-.19),(3.14,0,40.47,49.53,7.48),
        (5.44,0,40.87,48.76,6.77,.45,-.23)],.14,0)
    hull(g,'Vestibule','Primer',[(5.72,0,40.86,48.68,6.68,.45,-.23),
        (9.49,0,39.61,46.83,6.05),(12.17,0,39.33,45.19,5.48)],.112,0)
    # Lower deck remains dark between the waist and the rear cooling pack.
    hull(g,'Exchanger','Graphite',[(-16.53,0,40.13,44.66,4.81),
        (-13.09,0,37.26,44.12,6.43),(-9.08,0,35.5,42.9,7.46)],.122,0,.36)
    box(g,'Hatch rebate','Steel',(0,-16.5,43),(4.43,.37,4.12),.119,1)
    box(g,'Hatch well','Rubber',(0,-16.71,43),(4.15,.17,3.67),.071,1)
    for i in range(8):
        box(g,'Heat baffle','Graphite',(0,-16.85,41.46+.43*i),(3.89,.51,.147),.037,2,rot=Matrix.Rotation(-.36,3,'X'))
    for x in (-1.43,1.43):
        box(g,'Louvre bar','Steel',(x,-17,42.96),(.117,.24,3.59),.032,3)
    # A low, empty attachment saddle. The top of the saddle sets the physical scale.
    g = 'RT'
    spun(g,'Saddle footing','Carbon',(.88,-5.96,50.34),Z,[(-.56,3.04),(.55,3.04),(.86,2.88)],36,.047,0)
    spun(g,'Turntable rim','Steel',(.88,-5.96,51.05),Z,[(-.11,2.95),(.2,2.95),(.34,2.64)],44,.033,1)
    spun(g,'Slip ring','Graphite',(.88,-5.96,51.29),Z,[(0,2.32),(.44,2.32)],36,.034,1)
    hull(g,'Carrier','Primer',[(-8.84,.88,51.43,52.38,3.68),(-7.7,.88,51.42,53,4.43),
        (-4.34,.88,51.43,53,4.43),(-3.16,.88,51.49,52.36,4.17)],.097,0)
    box(g,'Saddle insert','Steel',(.88,-6,52.96),(2.82,3.08,.08),.031,2,.43)
    for s in (-1,1):
        box(g,'Guide shoe','Graphite',(.88+s*1.62,-6,52.971),(.24,3.43,.08),.021,2,.31)
        for y in (-7.06,-4.94):
            fastener(g,(.88+s*1.01,y,53),Z,.109)
    for k in range(12):
        v = k*2*pi/12
        fastener(g,(.88+2.57*cos(v),-5.96+2.57*sin(v),51.39),Z,.103)


def canopy():
    g = 'HD'
    # The canopy sits inside a long armoured beak. Only a skylight, the slit side windows
    # and a small deep-set pane face the exterior.
    hull(g,'Flight cell','Carbon',[(10.79,0,38.93,45.6,4.63),(14.91,0,37.47,43.55,4.41),
          (19.72,0,36.83,41.39,3.48),(21.63,0,37.42,40.98,2.94)],.112,0,.47)
    hull(g,'Canopy deck','Primer',[(10.67,0,42.49,46.18,5.62),(14.88,0,41.37,44.93,4.72),
          (18.97,0,40.7,43.31,3.79),(21.68,0,41.05,41.95,3.35)],.096,0,.52)
    hull(g,'Escape hatch surround','Graphite',[(9.96,0,45.51,46.59,3.28),(14.48,0,44.23,45.31,2.91)],.071,1)
    hull(g,'Escape hatch','Inset',[(10.21,0,46.08,46.65,2.91),(14.29,0,44.74,45.44,2.54)],.062,1)
    box(g,'Hatch catch','Graphite',(0,13.1,45.886),(1.14,.58,.24),.064,2,.26,Matrix.Rotation(-.26,3,'X'))
    # Opaque sill and cheekbones flanking the narrow side panes.
    hull(g,'Canopy sill','Inset',[(12.41,0,36.11,41.16,5.23),(17.68,0,35.94,39.65,4.54),
         (20.14,0,36.62,39.14,3.91),(21.68,0,37.3,38.58,3.39)],.095,0,.38)
    for s in (-1,1):
        def pane(name,mat,profile,inner,outer,r,t):
            plate(g,name,mat,'x',profile,s*inner,s*outer,r,t,skew=(-.095*s,0))
        pane('Pillar','Primer',[(11.64,39.35),(11,44.09),(15.98,43.29),
             (17.33,41.43),(16.54,39.47),(13.81,38.74)],3.04,3.91,.109,0)
        pane('Window reveal','Graphite',[(15.68,41.51),(16.81,42.25),(21.15,40.63),
             (21.66,38.84),(20.64,38.51),(19.81,39.15),(17.84,39.55),(16.19,40.09)],3.22,3.89,.07,1)
        pane('Quarterlight','Glass',[(16.22,41.4),(16.87,41.93),(20.76,40.43),
             (21.01,39.18),(19.96,39.51),(17.8,39.91),(16.45,40.27)],3.76,3.96,.054,0)
        pane('Window strut','Steel',[(18.14,41.61),(18.33,41.49),(18.64,39.45),(18.41,39.57)],
             3.82,3.999,.027,2)
        pane('Brow ridge','Primer',[(14.31,43.45),(15.19,44.07),(18.55,42.84),(21.8,41.52),
             (22.04,40.31),(20.58,40.51),(16.74,42.13),(15.93,41.81)],3.41,4.02,.091,1)
        pane('Jaw brace','Primer',[(15.9,38.42),(16.56,40.52),(18.59,39.55),
             (20.14,39.31),(21.17,38.47),(22.07,38.36),(21.69,37.21),(20.42,36.69),
             (18.07,37.43)],3.02,4.064,.096,1)
        for y,z in ((17.05,38.94),(20.66,37.67)):
            fastener(g, (s*(4.064-.095*y),y,z),X*s,.088)
    # Deep front visor with a substantial brow. The top light has a different rake from the front.
    def port(y,w,h,z,cut=.27):
        return [(u,y-.14*v,z+v) for u,v in section(w,h,cut)]
    loft(g,'Nose armour','Primer',[port(20.94,3.91,4.46,39.48),port(22.23,3.59,4.16,39.49),
        port(22.23,2.15,2.77,39.77),port(20.94,2.04,2.49,39.77)],.073,0,True)
    loft(g,'Forward reveal','Carbon',[port(21.67,2.41,3.02,39.79),port(22.11,2.29,2.79,39.77),
        port(22.09,1.91,2.42,39.74),port(21.68,1.88,2.32,39.77)],.035,1,True)
    loft(g,'Vision block','Glass',[port(21.61,2,2.53,39.73),port(21.93,1.97,2.46,39.72)],.054,0)
    plate(g,'Skylight seal','Graphite','z',[(-1.41,16.46),(1.41,16.46),(1.09,20.73),(-1.09,20.73)],
        50.51,51.0,.048,1,skew=(0,-.397))
    plate(g,'Skylight','Glass','z',[(-1.16,16.75),(1.16,16.75),(.89,20.44),(-.89,20.44)],
        50.95,51.063,.047,0,skew=(0,-.397))
    hull(g,'Chin fairing','Shadow',[(16.5,0,33.98,37.36,3.96),(19.79,0,34.82,37.97,3.85),
         (21.31,0,35.89,38.14,3.22)],.112,0)
    hull(g,'Chin shield','Inset',[(19.86,0,34.77,36.96,2.95),(21.68,0,35.69,37.75,2.81),
        (22.04,0,36.39,37.51,2.4)],.064,1)
    for s in (-1,1):
        fastener(g,(s*.89,22.05,36.98),Y,.11)
    box(g,'Chin camera','Graphite',(0,22.06,36.94),(1.13,.29,.64),.074,2)
    box(g,'Optical filter','Amber',(0,22.218,36.94),(.53,.079,.22),.038,3)


def duct(g):
    # The cooling pods ride high and separate from the swept shoulder bridges.
    x = 7.67
    def lip(y,w,h,z=47.15):
        return [(x+u,y-.16*u-.12*v,z+v) for u,v in section(w,h,.62)]
    loft(g,'Intake plenum','Shadow',[lip(-16.56,4.59,4.64,46.62),lip(-15.14,5.84,5.23),
          lip(-11.26,5.99,5.61),lip(-6.67,5.63,5.38)],.117,0)
    loft(g,'Aft cladding','Inset',[lip(-16.59,4.71,4.97,46.72),lip(-15.53,6.12,5.87),
          lip(-14.12,6.42,6.05)],.117,0)
    loft(g,'Pod jacket','Primer',[lip(-13.91,6.41,6.12),lip(-10.55,6.53,6.16),
          lip(-7.79,6.59,6.09)],.118,0)
    loft(g,'Pod lip','Primer',[lip(-7.57,6.79,6.21),lip(-6.12,6.54,6.14),
          lip(-5.62,6.02,5.7),lip(-5.62,4.95,4.47),lip(-7.57,4.67,4.22)],.089,0,True)
    loft(g,'Weather seal','Graphite',[lip(-5.73,4.97,4.59),lip(-5.59,4.86,4.46),
          lip(-5.62,4.52,4.01),lip(-7.64,4.19,3.74),lip(-7.59,4.79,4.24)],.047,1,True)
    loft(g,'Intake shadow','Rubber',[lip(-7.24,4.98,4.5),lip(-6.61,4.78,4.21)],.061,1)
    # Fixed folded blades visible from above and below, meeting a dark horizontal throat.
    for j in range(-2,3):
        u = j*.799
        h = 2.22-.39*max(abs(j)-1,0)
        for k in (1,-1):
            def blade(depth,v):
                return [(x+u+t,y-.16*(u+t)-.12*v,47.15+v+n)
                        for t,y,n in ((-.348,depth,.09),(.348,depth,.09),(.348,depth-.24,-.09),(-.348,depth-.24,-.09))]
            loft(g,'Louvre blade','Nickel' if k==-1 else 'Steel',
                 [blade(-6.19,.26*k),blade(-5.76,h*.86*k),blade(-5.82,h*k)],.037,2)
    plate(g,'Pod side rail','Shadow','x',[(-14.02,46.68),(-13.69,47.03),(-8.65,47.03),
         (-8.2,46.43),(-8.56,45.66),(-13.73,45.66)],10.51,11.05,.063,1)
    for y in (-12.62,-9.94):
        box(g,'Rail plate','Inset',(11.08,y,46.37),(.22,2.41,1.12),.059,2)
        for d in (-.8,.8):
            fastener(g,(11.199,y+d,46.36),X,.092)
    for y in (-13.55,-8.24):
        box(g,'Pod splice','Steel',(x,y,50.23),(2.73,.14,.086),.026,2)
    for y in (-12.28,-10.43,-8.92):
        box(g,'Pod rib','Inset',(x,y,50.193),(3.19,.171,.127),.026,2)
    plate(g,'Tail cover','Carbon','y',[(5.82,45.41),(6.8,44.78),(8.71,44.78),(9.71,45.63),
          (9.71,47.76),(8.65,48.61),(6.68,48.61),(5.82,47.83)],-9.82,-9.02,.087,1,(-.16,-.12))
    for i in range(5):
        box(g,'Rear heat sink','Graphite',(x,-16.68,45.64+.47*i),(3.22,.57,.21),.04,2,rot=Matrix.Rotation(-.39,3,'X'))


def fairing(g):
    # A compact shoulder paired with a long inward-swept cheek. The shoulders sit well below
    # the centre spine, leaving the drive housings and cooling pods distinct in silhouette.
    hull(g,'Trunk','Carbon',[(-15.37,4.02,39.95,45.05,4.76),(-11.5,4.34,37.72,46.74,6.51),
          (-1.89,4.56,36.1,44.57,6.36),(6.92,4.49,34.93,43.62,6.04),
          (14.02,3.61,34.88,40.42,4.05)],.133,0)
    hull(g,'Lower quadrant','Inset',[(-15.69,4.92,40.73,45.28,4.31),(-11.52,5.29,38.12,46.22,6.21),
         (-5.9,5.41,37.26,45.8,6.41),(-.8,5.61,37.62,44.26,6.27,.51,-.31)],.137,0,.56)
    hull(g,'Shoulder bridge','Primer',[(-8.32,6.71,40.4,44.85,5.31),(-5.41,7.18,40.52,45.27,6.41),
         (-1.4,7.28,40.27,45.04,6.38,.44,-.16)],.152,0)
    hull(g,'Spar joint','Graphite',[(-2.47,7.29,40.65,44.87,6.02),(1.41,7.65,40.28,44.42,5.22)],.119,1)
    hull(g,'Shoulder cap','Primer',[(-1.19,7.34,40.64,45.04,6.27,.44,-.16),
         (2.19,7.56,40.84,44.53,6.49),(5.16,7.58,40.64,43.71,6.04,.52,-.25)],.121,0)
    hull(g,'Shoulder peak','Inset',[(3.29,8.84,41.41,44.01,4.75),(4.55,9.03,41.44,43.89,5.06),
         (6.48,8.99,41.44,43.36,4.64)],.091,1)
    # Concentric plates describe the shoulder socket, keyed into the fuselage ahead of the wing root.
    center = Vector((7.57,5.86,39.28))
    spun(g,'Shoulder drum','Shadow',center,X,[(-2.16,3.91),(.13,4.06),(1.22,3.78)],40,.096,0)
    spun(g,'Shoulder lip','Primer',center,X,[(.76,3.55),(1.35,3.73),(1.58,3.37),
         (1.58,2.78),(1.12,2.7)],40,.066,1,True)
    spun(g,'Shoulder socket','Steel',center,X,[(1.26,2.98),(1.89,2.82),(2.13,2.44),
         (2.11,1.89),(1.26,1.77)],36,.05,1,True)
    spun(g,'Socket lining','Rubber',center,X,[(1.31,2.18),(1.94,2.1)],32,.05,1)
    for j in range(14):
        angle = 2*pi*j/14
        q=Matrix.Rotation(angle,3,'X')
        box(g,'Socket lug','Nickel',center+q@Vector((1.94,2.65,0)),(.55,.55,.81),.046,2,rot=q)
    # Two-stage flared cheeks. Cutaway leading edges have recessed triangular air slots.
    hull(g,'Zygoma liner','Carbon',[(4.02,5.47,35.56,42.06,5.33),(9.81,5.23,34.94,41.65,5.09),
        (14.84,4.47,35.21,40.12,4.79),(18.25,3.96,36.47,39.33,3.66)],.137,0,.58)
    hull(g,'Cheek root','Primer',[(4.41,5.81,35.68,42.64,5.52),(7.61,5.87,35.55,43.11,5.63),
         (11.81,5.28,35.3,41.93,5.72,.54,-.25)],.13,0,.54)
    hull(g,'Cheek plate','Primer',[(12,5.24,35.36,41.86,5.63,.54,-.25),
         (15.61,4.74,35.8,40.51,4.98),(17.29,4.52,36.14,40.27,4.31)],.102,0)
    def inlet(y,w,h):
        return [(4.61+u*(1+.093*v),y-.25*u,38.21+v+.102*u) for u,v in section(w,h,.49)]
    loft(g,'Cheek intake','Inset',[inlet(16.53,4.62,4.42),inlet(18.16,4.02,3.84),
         inlet(19.29,3.44,3.19),inlet(19.28,2.58,2.29),inlet(17.01,2.17,1.69)],.065,0,True)
    loft(g,'Inlet reveal','Graphite',[inlet(19.19,2.7,2.36),inlet(19.31,2.53,2.24),
         inlet(19.33,2.22,1.98),inlet(17.5,2.08,1.67),inlet(17.53,2.61,2.21)],.027,1,True)
    loft(g,'Inlet recess','Rubber',[inlet(17.33,3.31,2.79),inlet(18.15,2.65,2.19)],.027,1)
    for i in range(3):
        box(g,'Inlet vane','Steel',(4.57+.53*(i-1),18.37-.132*(i-1),38.18),
            (.121,.58,1.91),.02,2,rot=Matrix.Rotation(.11,3,'Y'))
    # The crown carries a toothed crescent above each shoulder.
    plate(g,'Fairing bed','Graphite','x',[(-6.79,44.17),(-5.69,48.48),(-.61,49.53),
        (3.36,48.64),(8.12,46.56),(12.06,43.6),(14.31,41.23),(10.85,39.69),
        (5.08,40.54),(-2.94,42.39)],2.29,3.73,.101,0,(-.059,0))
    plate(g,'Crown frame','Inset','x',[(-7.18,44.63),(-7.48,47.68),(-5.74,49.61),
        (-1.27,49.35),(.12,48.29),(-.36,45.03),(-3.92,44.36)],3.03,4.68,.106,1)
    plate(g,'Drive fairing','Primer','x',[(-.08,44.38),(.21,48.77),(2.99,48.42),
        (4.49,47.78),(5.48,46.94),(4.5,43.74),(1.51,43.35)],3.11,4.58,.093,1)
    plate(g,'Arch segment','Primer','x',[(4.52,43.7),(5.81,46.92),(7.69,46.29),(10.33,44.81),
         (12.76,42.56),(11.89,41.33),(8.63,42.16),(6.42,43.27)],2.21,4.22,.098,1,(-.056,0))
    plate(g,'Cheekbone','Inset','x',[(11.84,41.11),(13.05,42.86),(14.02,43.62),
         (16.42,42.12),(16.17,41.36),(17.84,39.98),(16.46,39.37),
         (15.09,40.28),(13.47,40.86)],1.96,3.47,.081,1,(-.028,0))
    for j in range(7):
        a=radians(14+j*10)
        rot=Matrix.Rotation(-a,3,'X')
        box(g,'Arch tooth','Steel',(3.87,4.36+4.96*sin(a),41.97+4.97*cos(a)),
            (1.08,.49,.44),.069,2,rot=rot)
    # Corrugated radiator high on the shoulder, between the crescent and the pod.
    slope = Matrix.Rotation(radians(27),3,'Y')
    box(g,'Shoulder heat exchanger','Carbon',(4.72,.3,46.98),(1.36,3.11,4.11),.12,1,.14,slope)
    for j in range(9):
        box(g,'Fin','Steel',(5.21,-.99+.323*j,46.79),(.65,.13,3.65),.028,2,rot=slope)
    rod(g,'Shoulder feed','Graphite',(5.46,-2.42,45.67),(7.64,-2.42,45.67),.66,20,.05,1)
    for x in (5.64,7.41):
        rod(g,'Feed flange','Steel',(x-.12,-2.42,45.67),(x+.11,-2.42,45.67),.78,20,.03,2)
    duct(g)


def waist():
    g = 'pelvis'
    spun(g,'Hip shaft','Graphite',(0,-3,29),X,[(-7.79,2.18),(-6.25,2.77),(6.25,2.77),(7.79,2.18)],32,.085,0)
    stack(g,'Pelvic shield','Shadow',[(25.99,0,-2.95,6.5,4.4),(27.83,0,-2.93,10.57,7.1),
         (30.71,0,-3.01,10.72,7.22),(31.64,0,-3,8.95,6.44)],.145,0,.56)
    plate(g,'Codpiece','Inset','y',[(-3.37,30.64),(3.37,30.64),(2.86,28.48),
          (1.44,27.47),(-1.44,27.47),(-2.86,28.48)],-.23,1.06,.119,1)
    for j in range(4):
        box(g,'Waist louvre','Carbon',(0,1.078,28.41+.46*j),(2.83+j*.44,.19,.22),.05,2)
    for s in (-1,1):
        spun(g,'Hip gasket','Rubber',(s*5.77,-3,29),X,[(-1.54,3.10),(1.54,3.10)],32,.05,1)
        for i in range(4):
            spun(g,'Hip flexure','Steel',(s*(4.92+.54*i),-3,29),X,[(-.19,3.11),(.16,3.11)],32,.04,2)
        fastener(g,(s*2.64,1.07,30.15),Y,.136)
    spun(g,'Twist track','Steel',(0,-3,31.44),Z,[(-.7,4.39),(.27,4.84),(.68,4.84)],48,.059,0)
    spun('CT','Azimuth ring','Graphite',(0,-3,31.88),Z,[(0,4.52),(.97,4.52),(1.23,4.22)],48,.049,0)
    spun('CT','Waist wiper','Nickel',(0,-3,32.68),Z,[(-.18,4.62),(.065,4.62)],48,.019,1)
    for i in range(24):
        q = Matrix.Rotation(pi*i/12,3,'Z')
        box('CT','Slew lock','Carbon',Vector((0,-3,32.27))+q@Vector((4.49,0,0)),
            (.22,.48,.53),.04,3,rot=q)
    stack('CT','Reactor cradle','Shadow',[(32.8,0,-3,9.62,8.66),(34.27,0,-3,12.63,10.25),
        (36.08,0,-3,12.85,11.04),(37.86,0,-3,9.77,11.61)],.146,0,.54)
    for i in range(7):
        box('CT','Coupler','Graphite',(-3.3+i*1.1,2.136,34.74),(.66,.37,1.51),.072,2)


HIP = 7.69, -3, 29
KNEE = 10.92, -10.2, 19.32
ANKLE = 14.83, 1.2, 4.15


def thigh(g):
    # The heavy end of each leg sits by the waist. A slender strut folds aft to the hock.
    stack(g,'Femur yoke','Graphite',[(18.96,10.92,-10.2,3.71,3.82),(21.59,10.81,-9.71,4.33,4.51),
        (25.67,8.93,-6.1,4.68,6.18),(28.93,7.7,-3.14,4.26,5.05)],.139,0)
    bearing(g,HIP,3.31,5.3,clock=-54,t=0)
    spun(g,'Hip cast','Inset',HIP,X,[(-1.98,3.1),(-1.45,3.72),(1.49,3.79),
        (2.17,3.6),(2.67,3.16),(2.63,2.95),(1.86,3.2),(-1.98,2.91)],44,.066,1,True)
    plate(g,'Haunch armour','Primer','x',[(-9.92,27.57),(-7.18,31.27),(-4.86,32.37),
        (-2.67,32.47),(-.61,31.19),(-.35,28.38),(-1.68,25.99),(-4.89,23.37),
        (-8.14,22.29),(-10.53,24.51)],4.87,8.41,.153,0,(-.216,0))
    plate(g,'Haunch arch','Inset','x',[(-10.64,23.77),(-11.61,26.44),(-9.12,29.99),
        (-6.57,31.59),(-5.7,31.11),(-6.63,28.46),(-6.39,26.79),(-8.64,23.66)],
        7.74,9.56,.106,1,(-.173,0))
    plate(g,'Trailing panel','Shadow','x',[(-10.77,26.43),(-8.88,29.37),(-7.18,30.46),
        (-7.21,28.28),(-8.23,26.37),(-9.58,25.87)],9.48,9.77,.068,2,(-.173,0))
    plate(g,'Haunch fairing','Primer','x',[(-8.81,22.91),(-6.12,26.01),(-4.31,25.48),
        (-2.74,25.26),(-3.11,24.38),(-6.75,21.37),(-8.08,21.62)],7.67,10.26,.107,1,(-.26,0))
    plate(g,'Haunch split','Graphite','x',[(-7.37,22.06),(-5.01,25.73),
        (-4.81,25.63),(-7.15,21.98)],10.21,10.31,.017,2,(-.26,0))
    for y,z in ((-9.89,26.47),(-7.68,29.3)):
        fastener(g,(9.77-.173*y,y,z),X,.115)
    for angle in (16,109,185,299):
        q = Matrix.Rotation(radians(angle),3,'X')
        box(g,'Radial split','Carbon',Vector(HIP)+q@Vector((0,3.743,0)),
            (2.96,.16,.107),.034,3,rot=q)
    cylinder(g,(6.94,-3.75,26.18),(9.22,-8.31,20.14),.444)
    cylinder(g,(9.69,-4.39,25.64),(11.83,-8.51,20.16),.446)
    for i in range(4):
        box(g,'Hock gaiter','Rubber',(10.84-.18*i,-8.13+.48*i,20.72+i*.58),
            (3.52,1.94,.76),.097,2,.4,rot=Matrix.Rotation(-.61,3,'X'))
    stack(g,'Knee socket','Shadow',[(19.44,10.93,-10.23,4.53,4.12),(21.32,10.91,-10.22,4.52,5.45),
        (23.48,10.18,-9.21,4.89,4.95),(24.7,9.63,-8.62,4.41,4.68)],.122,0)
    for i in range(3):
        box(g,'Socket rib','Steel',(10.82-.12*i,-12.72+i*.25,21.62+i*.53),
            (2.45,.45,.19),.028,2,rot=Matrix.Rotation(-.46,3,'X'))


def calf(g):
    ankle, hock = Vector(ANKLE), Vector(KNEE)
    d = (hock-ankle).normalized()
    v = d.cross(X).normalized()
    u = v.cross(d)
    def p(w,y,z):
        return ankle + w*u + y*v + z*d
    def sleeve(name,mat,rows,r=.095,t=1):
        # Distance up the diagonal, width, fore and aft surfaces, chamfer.
        loft(g,name,mat,[[p(x, .5*(f+b)+y, z) for x,y in section(width,f-b,c)]
                          for z,width,f,b,c in rows],r,t)
    def cheek(name,mat,outline,a,b,r=.044,t=2):
        loft(g,name,mat,[[p(x,y,z) for y,z in outline] for x in (a,b)],r,t)

    bearing(g,hock,2.63,5.36,clock=54,t=0)
    inner = hock-X*2.68
    spun(g,'Hock bearing','Steel',inner,-X,[(-.05,2.21),(.16,2.11),(.21,1.74)],32,.046,1)
    spun(g,'Hub recess','Carbon',inner,-X,[(.17,1.5),(.27,1.43),(.35,1.16)],30,.05,2)
    spun(g,'Kingpin cap','Graphite',inner,-X,[(.28,1.09),(.47,.91)],10,.045,2)
    sleeve('Tibia','Carbon',[(.01,3.74,1.45,-1.37,.41),(5.31,5.12,2.47,-2.54,.48),
        (12.84,3.93,1.96,-2.37,.46),(19.19,3.73,1.36,-1.94,.48)],.118,0)
    sleeve('Strut','Shadow',[(11.87,4.19,1.63,-2.17,.36),(15.58,4.21,2.1,-2.03,.33),
        (16.82,3.96,1.96,-1.76,.46)],.085,0)
    sleeve('Knee brace','Inset',[(13.43,4.12,2.42,-.64,.4),(15.56,4.11,2.63,-.49,.41),
        (16.31,3.23,2.2,-.12,.34)],.091,1)
    sleeve('Sleeve clip','Steel',[(12.83,4.28,2.27,-2.25,.38),(13.38,4.39,2.35,-2.18,.41)],.051,1)
    for s in (-1,1):
        cheek('Gaiter plate','Graphite',[(-1.56,14.04),(-1.27,15.51),(-1.84,16.79),
            (-1.73,19.14),(.93,18.42),(1.48,16.67),(.48,14.31)],1.71*s,2.28*s,.087,1)
        cheek('Leg coupler','Inset',[(-.65,14.04),(-.93,15.8),(.57,17.7),(1.49,17.24),
            (1.08,14.77),(.46,14.03)],2.15*s,2.44*s,.071,1)
        for a,b in ((-.12,14.46),(.63,16.86)):
            fastener(g,p(s*2.43,a,b),s*u,.119)
        cylinder(g,p(1.43*s,-2.34,9.72),p(1.5*s,-2.02,18.2),.423)
    sleeve('Heel guard','Shadow',[(1.68,4.53,.42,-2.42,.57),(5.51,6.32,-.91,-3.21,.53),
        (9.22,6.39,-1.36,-3.49,.51),(12.69,4.62,-1.3,-2.76,.43)],.105,1)
    sleeve('Ankle guard','Inset',[(1.86,5.18,2.3,-1.33,.47),(3.63,6.97,2.87,-2.28,.53),
        (5.46,7.66,3.27,-2.81,.52)],.119,0)
    sleeve('Flexure','Carbon',[(5.26,7.41,3.23,-2.7,.5),(6.11,7.57,3.35,-2.82,.51)],.045,1)
    sleeve('Greave','Primer',[(5.71,7.87,3.46,-2.92,.51),(8.03,7.52,3.31,-3.02,.48),
        (11.68,6.26,2.91,-2.59,.47),(13.04,5.23,2.34,-2.1,.42)],.121,0)
    sleeve('Shin strap','Inset',[(5.61,8.02,3.54,-2.97,.51),(6.12,8.04,3.54,-3.06,.52)],.048,1)
    for s in (-1,1):
        cheek('Calf seam','Carbon',[(-2.69,6.11),(-2.76,8.21),(-1.97,11.36),
            (-.54,10.56),(.2,8.96),(.51,6.15)],2.64*s,3.11*s,.067,2)
        cheek('Greave side','Inset',[(-2.65,6.12),(-2.7,8.02),(-1.86,11.16),
             (-.63,10.46),(.12,8.88),(.39,6.15)],2.66*s,3.24*s,.086,1)
        for z in (7.02,7.51,8):
            cheek('Calf inlet','Graphite',[(-2.64,z),(-1.81,z+.11),(-1.77,z+.32),
                (-2.61,z+.21)],3.07*s,3.29*s,.019,2)
        cheek('Calf rib','Shadow',[(-1.71,2.54),(-2.46,4.72),(-2.32,5.49),
            (-1.75,5.44),(-1.31,4.12),(-.24,3.28),(-.75,2.46)],2.31*s,3.21*s,.07,1)
        fastener(g,p(s*3.21,-1.42,3.51),s*u,.113)
    # Each slot is a physical opening through the outer shield. The dark liner is separate
    # from the paintable rim, including at distance.
    def slot(z0,z1,w0,w1,f0,f1):
        mid=.5*(z0+z1)
        f=.5*(f0+f1)
        def rim(depth):
            return [p(s*w,front+depth,z) for s,z,front,w in
                [(-1,z0,f0,w0),(-.72,z0,f0,w0),(.72,z0,f0,w0),(1,z0,f0,w0),
                 (1,z1,f1,w1),(.72,z1,f1,w1),(-.72,z1,f1,w1),(-1,z1,f1,w1)]]
        def hole(w,h,depth):
            k=(f1-f0)/(z1-z0)
            return [p(x,f+depth+a*k,mid+a) for x,a in
                    [(-w,-h*.44),(-w+.17,-h),(w-.17,-h),(w,-h*.44),
                     (w,h*.44),(w-.17,h),(-w+.17,h),(-w,h*.44)]]
        loft(g,'Slotted shield','Primer',[rim(-1.08),rim(0),hole(1.43,.21,0),
             hole(1.34,.166,-.18),hole(1.34,.166,-1.08)],.031,0,True)
        loft(g,'Slot shadow','Carbon',[hole(1.59,.28,-.57),hole(1.59,.28,-.162)],.023,1)
    slot(1.98,3.65,1.78,2.16,2.76,3.46)
    slot(3.69,5.4,2.18,2.31,3.47,3.85)
    slot(5.68,7.95,2.44,2.37,4.06,3.96)
    slot(7.99,10.24,2.36,2.19,3.958,3.71)
    slot(10.28,12.71,2.18,1.91,3.7,3.08)
    for s in (-1,1):
        for z,f,w in [(2.64,3.033,1.71),(6.47,4.02,2.12),(11.57,3.37,1.83)]:
            fastener(g,p(w*s,f,z),v,.096)
    # Exposed yoke at the heel and two return lines at the rear.
    for s in (-1,1):
        cheek('Ankle fork','Shadow',[(-1.68,.16),(-1.62,3.08),(.09,3.52),
            (1.2,1.16),(.89,-.57),(-.74,-.88)],1.13*s,1.87*s,.092,0)
        conduit(g,'Return line','Graphite',[p(s*.91,-2.88,4.98),p(s*.94,-3.58,6.29),
             p(s*.94,-3.64,8.63),p(s*.94,-3.32,10.36),p(s*1.15,-2.54,11.89)],.127,2)


def foot(g):
    # The two fore toes and the heel are separate load pads. All soles touch z = 0.
    x = ANKLE[0]
    bearing(g,ANKLE,1.64,4.64,clock=-52,t=1)
    axis = x,1.2,0
    spun(g,'Sole','Rubber',axis,Z,[(0,3.37),(.39,3.79),(1.01,3.79)],36,.062,0)
    spun(g,'Foot pan','Inset',axis,Z,[(.53,3.78),(.77,4.08),(2.51,4.06),(2.98,3.73),
        (2.98,3.06),(2.59,2.95),(2.39,1.96),(.61,1.94)],40,.093,0,True)
    spun(g,'Boot','Graphite',axis,Z,[(.42,2.74),(1.74,3.18),(2.64,2.96),(3.44,2.67)],36,.065,0)
    spun(g,'Tread ring','Shadow',axis,Z,[(2.78,3.87),(3.11,3.8),(3.22,3.67),(3.22,3.37),(2.72,3.21)],40,.044,1,True)
    for i in range(10):
        a = 2*pi*i/10
        fastener(g,(x+3.5*cos(a),1.2+3.5*sin(a),3.22),Z,.105)
    hull(g,'Heel spur','Shadow',[(-8.02,x,.17,1.17,3.11),(-4.29,x,.33,2.99,4.42),(-1.2,x,.98,3.54,4.63)],.114,0,.46)
    hull(g,'Heel tread','Rubber',[(-8.34,x,0,.62,3.26),(-6.65,x,0,.98,3.77),(-3.54,x,.38,1,4.1)],.069,1)
    for sign in (-1,1):
        x1, x2, x3 = x+sign*2.15,x+sign*2.63,x+sign*3.79
        hull(g,'Toe joint cover','Inset',[(2.42,x1,1.12,2.96,2.97),(3.68,x1,1.06,3.03,3.13),
             (4.44,x1,.97,2.78,3.12)],.089,1)
        spun(g,'Toe pivot','Steel',(x1,4.18,1.67),X,[(-1.64,1.21),(1.64,1.21)],24,.075,1)
        hull(g,'Digit root','Shadow',[(3.23,x1,.61,2.59,3.08),(4.55,x1,.39,3.11,3.55),
             (5.72,x2,.21,2.57,3.47)],.099,1)
        hull(g,'Toe shoe','Rubber',[(5.21,x2,.04,1.17,3.49),(9.49,x3,0,.79,3.11),
             (10.42,x3,.06,.56,2.94)],.066,0)
        hull(g,'Split toe','Primer',[(5.63,x2,.83,2.51,3.27),(7.04,x2+sign*.38,.62,2.12,3.25),
             (10.24,x3,.35,1.07,2.96)],.083,0)
        hull(g,'Toe cap','Nickel',[(9.77,x3,.48,1.23,3.06),(10.38,x3,.37,1.00,2.96),
             (10.61,x3,.29,.68,2.84)],.052,2)
        for y in (5.94,6.29):
            box(g,'Flex boot','Carbon',(x2,y,2.454-(y-5.82)*.28),(1.57,.236,.114),
                .022,3,rot=Matrix.Rotation(-.28,3,'X'))
        for k in range(5):
            y = 5.81+.82*k
            box(g,'Traction lug','Graphite',(x2+sign*(.08+.221*k),y,.34),(3.38-.038*k,.32,.419),.051,3,.24)
        for i in (-1,1):
            fastener(g,(x2+sign*.27+i*1.06,6.67,2.237),Z,.095)
        hull(g,'Talon ridge','Inset',[(6.49,x2+sign*.23,2.13,2.36,1.73),
             (9.78,x3-sign*.09,1.04,1.28,1.35)],.042,2)
    spindle = (x,1.4,4.04)
    rod(g,'Ankle pin','Steel',spindle,(x,.18,5.86),1.25,22,.065,1)


SHOULDER = 9.52, 5.86, 39.28
ELBOW = 15.66, 6.86, 26.63
WRIST = 15.66, 20.42, 26.63


def upper_arm(g):
    # A slim, canted link, well clear of the hip. The elbow and forearm are independent pivots.
    spun(g,'Shoulder ball','Steel',SHOULDER,X,[(-.6,1.12),(.25,1.55),(1.32,1.6),(2.2,1.1)],32,.059,0)
    spun(g,'Shoulder bush','Graphite',SHOULDER,X,[(.94,1.6),(1.44,1.86),(2.73,1.98)],32,.07,1)
    stack(g,'Upper arm beam','Carbon',[(26.17,15.66,6.86,3.26,3.41),(30.13,14.89,6.09,3.68,3.53),
        (34.41,13.05,5.12,3.37,4.29),(39.56,11.76,5.86,2.81,4.19)],.119,0)
    stack(g,'Upper yoke','Inset',[(33.98,13.38,5.21,3.69,4.73),(38.31,12.03,5.74,3.68,5.12),
        (40.85,11.85,5.47,2.88,4.42),(41.89,11.71,5.39,2.15,3.32)],.111,0,.52)
    plate(g,'Arm escutcheon','Primer','x',[(2.9,36.56),(3.58,39.57),(4.31,41.61),
         (6.37,41.58),(7.39,40.52),(8.15,38.73),(7.34,34.72),
         (4.61,34.62)],19.45,23.48,.102,1,(0,-.245))
    plate(g,'Yoke rail','Inset','x',[(4.06,39.23),(4.48,40.52),(5.18,40.94),
        (5.57,40.47),(4.67,35.77),(4.21,35.36),(3.73,36.32)],23.31,23.78,.051,2,(0,-.245))
    plate(g,'Sleeve seam','Carbon','x',[(6.31,40.83),(6.47,40.68),(6,37.36),
        (6.87,36.01),(6.79,35.68),(5.82,37.34)],23.42,23.51,.016,3,(0,-.245))
    for y,z in ((4.24,36.08),(6.97,38.93)):
        fastener(g,(23.49-.245*z,y,z),X,.107)
    stack(g,'Bicep guard','Primer',[(31.52,14.32,6.72,4.18,3.26),(33.54,13.63,6.42,4.54,4.32),
        (34.19,13.49,6.25,3.87,4.29)],.123,0,.33)
    stack(g,'Elbow gaiter','Steel',[(30.13,14.88,6,3.82,4.01),(32.68,14.22,5.53,4.08,4.26)],.104,1)
    stack(g,'Elbow block','Inset',[(27.18,15.68,7,3.87,4.02),(28.61,15.48,6.59,4.39,4.83),
          (30.71,14.92,6.17,4.23,4.77),(31.29,14.46,6.06,3.83,4.46)],.134,0,.48)
    plate(g,'Elbow gimbal','Primer','x',[(4.4,30.03),(5.16,31.01),(7.96,30.91),
        (8.89,29.17),(7.76,27.71),(4.94,28.19)],23.49,23.89,.083,1,(0,-.216))
    plate(g,'Cuff seam','Graphite','x',[(4.88,29.54),(5.62,30.34),(7.67,30.29),
        (7.74,30.17),(5.71,30.21),(4.97,29.42)],23.84,23.91,.014,3,(0,-.216))
    cylinder(g,(12.19,3.81,36.24),(14.36,4.39,29.19),.48)
    conduit(g,'Elbow flex','Carbon',[(11.99,4.19,34.86),(12.37,3.22,32.89),
          (13.61,3.33,29.46),(14.94,4.45,28.11)],.261,2,12)
    bearing(g,ELBOW,2.18,4.23,clock=65,t=0)


def forearm(g):
    # The two stacked enclosures are the shape of the bare arm. Both terminate in flush
    # covers, so the chassis is complete even when it has no equipment fitted.
    x = WRIST[0]
    hull(g,'Ulna','Shadow',[(6.66,x,24.49,28.78,3.63),(9.01,x,23.67,29.82,4.24),
          (12.79,x,22.78,30.36,4.51),(20.47,x,23.12,30.31,4.27)],.112,0,.53)
    hull(g,'Proximal boot','Graphite',[(7.42,x,24.15,29.02,4.19),(8.04,x,23.69,29.55,4.44),
        (10.67,x,23.57,29.77,4.73)],.091,1)
    hull(g,'Elbow shroud','Inset',[(8.16,x,24.06,29.61,4.67),(9.28,x,23.01,30.38,5.56),
         (12.59,x,22.79,30.63,5.68,.52,-.056)],.128,0,.47)
    for s in (-1,1):
        # Inset lower rail, short ventilator slits and a flat cover above the elbow.
        def skin(name,material,points,low,high,r,t):
            plate(g,name,material,'x',points,x+s*low,x+s*high,r,t)
        skin('Lower yoke','Shadow',[(8.58,25.08),(10.4,25.16),(11.43,26.28),
             (12.68,26.13),(12.63,23.82),(10.84,22.96),(9.49,23.83)],2.14,2.846,.054,1)
        skin('Yoke seal','Carbon',[(9.16,25.03),(10.33,25.12),(11.36,26.27),
             (12.63,26.31),(12.64,26.16),(11.42,26.11),(10.47,24.99),(9.16,24.9)],2.75,2.869,.016,2)
        for j in range(4):
            y=9.37+.783*j
            skin('Elbow vent','Graphite',[(y,28.97),(y+.32,28.99),(y+.21,27.51),(y-.078,27.28)],2.45,2.874,.038,2)
            skin('Elbow vane','Steel',[(y+.021,28.02),(y+.226,28.04),(y+.19,27.68),(y,27.55)],2.81,2.897,.014,3)
        for y,z in ((10.01,26.54),(12.04,26.73),(11.91,24.06)):
            fastener(g,(x+s*(2.806 if y<11 else 2.856),y,z),s*X,.096)
    hull(g,'Upper housing','Primer',[(12.79,x,25.94,30.68,5.5,.46,-.056),(17.22,x,25.91,30.76,5.65),
        (20.49,x,25.94,30.64,5.43)],.107,0,.43)
    hull(g,'Lower housing','Inset',[(12.92,x,22.5,25.68,4.6),(15.04,x,22.41,25.71,4.61),
        (20.47,x,22.61,25.74,4.33)],.102,0,.41)
    hull(g,'Separator','Graphite',[(12.27,x,25.4,26.17,4.67),(20.4,x,25.38,26.18,4.69)],.04,1,.28)
    for s in (-1,1):
        skin('Cuff plate','Primer',[(13.37,28.66),(13.4,27.61),(14.09,26.87),
             (19.83,26.91),(20.32,27.47),(20.32,29.52),(14.33,29.52)],
             2.52,2.904,.047,1)
        skin('Cuff groove','Graphite',[(14.32,29.56),(20.21,29.56),
             (20.22,29.41),(14.29,29.42),(13.78,28.94),(13.74,29.03)],2.68,2.919,.016,2)
        skin('Lower panel','Shadow',[(13.48,24.14),(14.25,25.18),(19.82,25.16),
             (20.36,24.71),(20.36,23.31),(14.36,23.27)],2.02,2.348,.06,1)
        skin('Catch','Steel',[(14.98,26.16),(15.39,26.16),(15.39,25.5),(14.98,25.5)],2.05,2.46,.035,2)
        for y in (14.37,19.87):
            fastener(g,(x+s*2.91,y,27.44),s*X,.099)
            fastener(g,(x+s*2.35,y,24.54),s*X,.093)
    plate(g,'Forearm hatch','Inset','z',[(x-1.38,13.34),(x+1.38,13.34),(x+1.38,19.97),
          (x+1.14,20.19),(x-1.14,20.19),(x-1.38,19.97)],30.55,30.821,.067,2)
    for y in (13.89,14.31):
        box(g,'Cuff lock','Graphite',(x,y,30.833),(1.29,.137,.094),.03,3)


def wrist(g, y):
    x=WRIST[0]
    for height,width,depth,cut in ((28.28,5.41,4.73,.46),(24.12,4.37,3.1,.47)):
        def end(s,w,d):
            return [(x+u,y+s,height+v) for u,v in section(width-w,depth-d,cut)]
        loft(g,'Dust seal','Carbon',[end(-.53,.24,.25),end(.23,.21,.21)],.069,1)
        loft(g,'Cuff rim','Inset',[end(.04,0,0),end(.73,.27,.19),end(.74,1.03,.97),
             end(.16,1.21,1.13),end(.1,.72,.61)],.052,0,True)
        loft(g,'Slip cover','Graphite',[end(.08,.81,.74),end(.39,1.04,.9)],.043,0)
        loft(g,'Service insert','Shadow',[end(.35,1.32,1.22),end(.43,1.51,1.37)],.031,1)
        for s in (-1,1):
            fastener(g,(x+s*(width-1.99)*.5,y+.422,height),Y,.114)
        box(g,'Latch','Carbon',(x,y+.448,height),(.84,.048,.28),.034,2)
        box(g,'Index','Ochre',(x,y+.481,height),(.42,.042,.112),.012,3)


def elbow(g):
    # Alternative short housing for a record with no lower arm actuator.
    x=ELBOW[0]
    hull(g,'Fixed bell','Inset',[(6.61,x,24.65,28.76,3.51),(8.93,x,23.43,29.71,4.84),
         (10.17,x,23.47,29.77,4.73)],.113,0,.52)
    hull(g,'Short cover','Shadow',[(10.11,x,23.51,29.73,4.71),(10.54,x,23.76,29.51,4.34)],.077,1)
    for z in (25.31,27.95):
        box(g,'Service panel','Graphite',(x,10.53,z),(3.17,.23,2.18),.082,1,.35)
        for s in (-1,1):
            fastener(g,(x+s*1.14,10.64,z),Y,.117)
    for s in (-1,1):
        for j in range(3):
            box(g,'Breather','Steel',(x+s*2.38,9.09+.388*j,26.86),(.12,.167,1.46),.041,2,
                rot=Matrix.Rotation(-.1,3,'X'))


def gauntlet(g):
    # Closed, opposable left/right gauntlet, scaled to the same wrist. Thumb is medial.
    x = WRIST[0]
    spun(g,'Wrist coupler','Graphite',(x,20.55,26.63),Y,[(-.49,2.2),(.28,2.14),(.71,1.73)],28,.049,0)
    spun(g,'Wrist bearing','Nickel',(x,21.12,26.63),Y,[(-.33,2.09),(.01,2.03)],28,.045,1)
    hull(g,'Palm','Carbon',[(20.94,x,25.11,28.29,3.55),(21.89,x,24.30,28.60,3.98),
         (23.41,x,24.43,28.34,3.94)],.16,0)
    hull(g,'Gauntlet back','Inset',[(21.22,x+1.33,24.64,28.58,1.34),(21.96,x+1.47,24.09,28.99,1.49),
          (23.22,x+1.5,24.20,28.82,1.41)],.133,1)
    for i in range(4):
        z = 28.12-i*1.045
        y = 23.82 - (0,.07,.19,.42)[i]
        rod(g,'Knuckle','Steel',(x+1.11,y-.35,z-.49),(x+1.11,y-.35,z+.49),.673,16,.049,1)
        box(g,'Proximal phalanx','Graphite',(x+.47,y+.37,z),(2.33,1.49,.997),.15,0,.46,
            rot=Matrix.Rotation(.052,3,'Z'))
        box(g,'Digit armour','Inset',(x+.46,y+1.06,z),(1.74,.36,.873),.067,1,.36)
        box(g,'Medial phalanx','Steel',(x-.94,y+.49,z),(1.43,1.39,.94),.124,1,.51,
            rot=Matrix.Rotation(-.45,3,'Z'))
        box(g,'Fingertip','Graphite',(x-1.51,y-.15,z),(.99,1.03,.89),.086,2,.57)
        fastener(g,(x+.82,y+1.236,z),Y,.096)
    box(g,'Thenar joint','Graphite',(x-1.89,22.51,27.25),(1.57,1.93,1.94),.133,1,.49)
    box(g,'Thumb','Inset',(x-1.83,23.61,27.30),(1.36,2.28,1.29),.144,1,.38,
        rot=Matrix.Rotation(-.436,3,'X'))
    box(g,'Thumb tip','Steel',(x-1.71,24.52,26.49),(1.19,1.04,1.58),.113,2,.58,
        rot=Matrix.Rotation(.4,3,'Y'))


def surface(g, axis, names):
    """Lay seams, stencils and studs on their actual plate, including across changes of slope."""
    from mathutils.bvhtree import BVHTree
    vertices, faces = [], []
    for o in parts:
        if o.parent != joints[g] or not any(('·  '+name) in o.name for name in names):
            continue
        offset = len(vertices)
        vertices.extend(mirror((v.co+o.location+origin[g])/SCALE) for v in o.data.vertices)
        faces.extend(tuple(offset+i for i in face.vertices) for face in o.data.polygons)
    skin = BVHTree.FromPolygons(vertices,faces)
    a,b = (Y,Z) if axis==X else (X,Z) if axis==Y else (X,Y)
    def hit(x,y):
        p,n,index,dist = skin.ray_cast(a*x+b*y+axis*80,-axis)
        if p is None:
            raise ValueError((g, names, x,y))
        return p, n if n.dot(axis)>0 else -n
    def mark(path, width=.075, material='Carbon', label='Break line', tier=3):
        # Ink follows even a concave profile, with a little depth so the cut line can never flicker.
        for (x,y),(x1,y1) in zip(path,path[1:]):
            vector = Vector((x1-x,y1-y))
            slope = vector.normalized()
            cross = Vector((-slope.y,slope.x))*width*.5
            count = 1+int(vector.length/1.1)
            rings=[]
            for i in range(count+1):
                xy = Vector((x,y)) + vector*(i/count)
                back,front=hit(*(xy-cross))[0],hit(*(xy+cross))[0]
                rings.append([back-.074*axis,front-.074*axis,front+.028*axis,back+.028*axis])
            loft(g,label,material,rings,0,tier)
    def rivets(coords, w=.105):
        for x,y in coords:
            p,n=hit(x,y)
            fastener(g,p,n,w)
    return mark,rivets




def vent(parent, centre, rear, size, index):
    # A separate grille for the game's existing heat-sink visibility logic. The backing behind
    # each grille is solid armour, so the variant without any slotted sink has a finished plate.
    x,y,z = centre
    w,h = size
    g = parent+'#vent-'+('rear' if rear else 'front')+'-'+str(index)
    joint(g,centre,parent)
    face = -1 if rear else 1
    def rim(d,cut):
        return [(x+a,y+face*d,z+b) for a,b in section(w-cut,h-cut,.32)]
    loft(g,'Radiator bezel','Inset',[rim(-.44,.14),rim(.08,0),rim(.19,.22),
        rim(.19,.53),rim(-.39,.57)],.037,0,True)
    loft(g,'Cooling well','Rubber',[rim(-.22,.34),rim(.081,.43)],.039,0)
    for j in range(5):
        box(g,'Radiator vane','Steel',(x,y+face*.161,z+(h-.88)*(j/4-.5)),
            (w-.67,.25,.141),.019,1,rot=Matrix.Rotation(-.38*face,3,'X'))
    for k in (-1,1):
        fastener(g,(x+k*(w*.5-.201),y+face*.171,z),Y*face,.067)


def stern(g):
    # Each side of the reactor housing carries an angled cover and a removable radiator.
    hull(g,'Heat sink shroud','Shadow',[(-16.05,4.87,40.82,45.27,4.48),
         (-15.43,4.93,40.21,45.56,5.04),(-13.33,5.21,39.47,45.89,5.64)],.123,1,.56)
    vent(g,(4.93,-16.12,42.99),True,(3.58,3.02),0)
    hull(g,'Service valance','Graphite',[(-14.84,4.91,39.75,41.14,3.19),
         (-14.02,5.07,39.32,41.51,3.73),(-11.21,5.42,37.75,41,3.46)],.096,1)
    for i in range(3):
        box(g,'Rear shutter','Steel',(4.9,-14.78+.57*i,39.93-.37*i),
            (2.24,.66,.184),.033,2,rot=Matrix.Rotation(-.39,3,'X'))
    plate(g,'Quarter plate','Inset','x',[(-14.69,41.93),(-13.67,43.68),(-9.09,43.83),
        (-7.99,42.02),(-6.89,40.32),(-7.4,38.62),(-10.61,38.32),(-13.39,39.82)],
        8.98,10.49,.107,1,(.19,0))
    plate(g,'Hatch gasket','Carbon','x',[(-13.12,41.52),(-12.39,42.62),(-9.21,42.58),
        (-8.98,41.43),(-9.73,39.55),(-11.47,39.51),(-12.79,40.39)],10.39,10.56,.048,2,(.19,0))
    plate(g,'Service hatch','Shadow','x',[(-12.99,41.49),(-12.31,42.49),(-9.33,42.44),
        (-9.12,41.42),(-9.83,39.69),(-11.41,39.65),(-12.68,40.46)],10.45,10.66,.045,2,(.19,0))
    for y,z in ((-12.47,41.64),(-10.13,40.03),(-9.81,42.03)):
        fastener(g,(10.66+.19*y,y,z),X,.085)
    # A relief channel breaks up the transition from the shoulder bridge to the belly.
    plate(g,'Return plenum','Graphite','x',[(-7.74,40.99),(-6.28,41.7),(-3.18,41.26),
        (-2.33,40.08),(-3.04,38.47),(-6.93,38.38)],7.65,8.81,.096,1)
    for j in range(6):
        box(g,'Return vane','Steel',(8.863,-6.4+.493*j,39.63),(.26,.25,1.76),
            .051,2,rot=Matrix.Rotation(-.34,3,'X'))
    # Relieve the gap between cheek and crest with a sloped plate and three inspection tabs.
    hull(g,'Fillet','Inset',[(.03,4.48,42.21,44.89,2.54),(5.61,4.7,40.07,43.89,2.91),
        (9.28,4.29,40.27,43.39,2.38),(13.25,3.1,39.41,41.41,1.56)],.086,1,.48)
    for i in range(3):
        box(g,'Panel clip','Graphite',(4.6-.09*i,6.76+1.1*i,43.74-.137*i),
             (.89,.31,.21),.034,2,rot=Matrix.Rotation(-.127,3,'X'))
    rod(g,'Torsion tube','Steel',(5.41,-2.42,45.67),(7.82,-2.42,45.67),.456,20,.034,2)
    for i in range(4):
        rod(g,'Tube fin','Nickel',(5.92+i*.304,-2.42,45.67),(6.045+i*.304,-2.42,45.67),.693,16,.022,3)
    spun(g,'Cap','Nickel',(7.76,-2.42,45.67),X,[(-.14,.59),(.16,.58),(.26,.5)],16,.031,2)
    # Short diagonal cut in each rear manifold and a small pair of marker lights.
    mark,studs = surface(g,X,['Pod jacket'])
    mark([(-13.67,48.47),(-11.81,48.47),(-11.13,49.38),(-10.86,49.64)])
    studs([(-12.89,48.93),(-8.72,48.43)])
    mark,studs = surface(g,Z,['Pod jacket'])
    mark([(6.47,-12.99),(6.47,-9.12),(7.12,-8.36)])
    mark([(8.86,-12.99),(8.86,-9.12),(8.21,-8.36)])
    studs([(7.07,-13.16),(8.25,-13.16)])
    for k in (-1,1):
        light=(4.91+k*1.18,-16.24,44.72)
        box(g,'Light bezel','Carbon',light,(.85,.55,.33),.043,2,.32)
        box(g,'Running light','Ceramic',(light[0],-16.525,light[2]),(.56,.052,.179),.023,3)


def cheeks(g):
    # Short breaks at the edges of the armour keep large, uninterrupted planes for livery.
    mark,studs = surface(g,Z,['Shoulder bridge','Shoulder cap'])
    mark([ (5.52,-5.97),(5.89,-5.14),(8.94,-5.14),(9.84,-4.34) ])
    mark([(6.43,-.61),(8.76,-.61),(9.44,.08),(9.44,1.51),(8.91,2.01)])
    studs([(6.39,-4.71),(8.59,-4.71),(9.17,1.33),(7.03,-.18)])
    mark,studs = surface(g,X,['Shoulder bridge'])
    mark([(-5.93,42.11),(-5.16,42.69),(-2.17,42.69)],.092)
    mark([(-5.88,42.33),(-5.17,42.88),(-3.61,42.88)],.082,'Nickel','Upper lip')
    studs([(-3.91,41.94),(-2.9,41.94)])
    mark,studs = surface(g,Z,['Cheek root'])
    mark([(4.71,9.48),(5.92,9.48),(6.71,10.26),(7.8,10.26)],.09)
    mark([(5.13,8.96),(5.94,8.96)],.145,'Graphite','Panel latch')
    studs([(5.89,10.56),(6.81,10.86)])
    mark,studs = surface(g,X,['Cheek plate'])
    mark([(13.24,36.51),(14.22,37.38),(15.76,37.38),(16.49,38.16)],.082)
    mark([(15.01,40.15),(16.16,39.12),(17.01,39.11)])
    studs([(13.3,38.01),(13.63,39.06),(15.94,36.83)])
    mark,studs = surface(g,X,['Cheek root'])
    mark([(9.71,35.93),(10.29,37.32),(11.46,37.96)],.079)
    studs([(10.24,39.17),(10.8,38.6),(10.93,36.35)])
    # Radio repeater and maintenance marking tucked against the head of the shoulder.
    box(g,'Telemetry rail','Graphite',(9.26,6.37,42.66),(2.17,.69,.63),.062,2,.28)
    for s in (-1,1):
        box(g,'Status lamp','Quartz' if s==1 else 'Amber',(9.26+s*.47,6.733,42.67),
            (.54,.079,.24),.026,3)
    mark,studs = surface(g,Z,['Shoulder peak'])
    mark([(8.49,4.81),(9.83,4.81),(9.14,5.83),(8.49,4.81)],.074,'Ochre','Lift point')
    studs([(8.12,5.67),(10.21,5.67)])
    mark,studs = surface(g,X,['Drive fairing','Crown frame'])
    mark([(1.51,48.05),(1.93,47.45),(1.89,45.21),(2.32,44.78),(3.74,44.8)])
    studs([(2.64,45.09),(3.44,45.09),(-3.07,47.67)])
    stern(g)


def details():
    # Belly and waist access plates and the two forward cooling options. The high shoulder
    # pods and the fixed engine grilles remain part of the silhouette in every variant.
    for k in (-1,1):
        vent('CT',(k*2.51,2.52,34.48),False,(3.46,2.16),0 if k==1 else 1)
    g='CT'
    plate(g,'Belly sump','Graphite','y',[(-3.2,36.66),(3.2,36.66),(3.89,35.21),
          (2.76,33.62),(-2.76,33.62),(-3.89,35.21)],-8.79,-7.38,.097,1)
    for k in (-1,1):
        plate(g,'Sump port','Steel','y',[(k*1.02,35.97),(k*2.72,35.97),(k*3.04,35.19),
             (k*2.59,34.43),(k*1.02,34.43)],-8.98,-8.38,.063,2)
        rod(g,'Heat link','Carbon',(k*1.87,-8.92,35.21),(k*1.87,-9.28,35.21),.57,10,.034,2)
        conduit(g,'Return','Steel',[(k*1.88,-9.12,35.25),(k*1.89,-9.87,35.82),
             (k*2.12,-10.12,36.59),(k*2.19,-10.14,38.68)],.236,2)
    for j in range(4):
        box('pelvis','Backplate','Graphite',(0,-6.46,28.06+.63*j),(6.42,.83,.51),
            .084,1,.31,rot=Matrix.Rotation(.34,3,'X'))
    mark,studs = surface(g,Z,['Vestibule'])
    for s in (-1,1):
        mark([(s*2.25,5.47),(s*2.25,7.47),(s*1.67,8.31),(s*1.67,9.89)])
        mark([(s*2.54,6.12),(s*2.54,7.14)],.157,'Steel','Release')
        studs([(s*1.84,6.28),(s*1.14,9.12)])
    mark([(-2.37,8.81),(-1.88,9.38),(-1.31,9.74),(1.31,9.74),(1.88,9.38),(2.37,8.81)])
    mark,studs = surface(g,Z,['Stern cap'])
    mark([(-2.06,-14.58),(-2.06,-12.49),(-1.41,-11.82),(1.41,-11.82),(2.06,-12.49),(2.06,-14.58)])
    for i in range(4):
        mark([(-1.43,-12.56-.40*i),(1.43,-12.56-.40*i)],.186,'Carbon','Bleed slot',2)
    studs([(-2.55,-12.69),(2.55,-12.69)])
    mark,studs = surface('HD',Z,['Canopy deck'])
    mark([(-1.76,15.02),(-1.34,15.57),(1.34,15.57),(1.76,15.02)])
    studs([(-1.43,16.18),(1.43,16.18),(-1.17,21.04),(1.17,21.04)],.083)
    mark,studs = surface('HD',Z,['Escape hatch'])
    for s in (-1,1):
        mark([(s*.83,10.49),(s*.83,11.61),(s*.39,12.13)])
        studs([(s*.78,13.61)],.089)


def build():
    global side
    joint('root',(0,0,0))
    joint('pelvis',(0,-3,29),'root')
    joint('CT',(0,-3,32),'pelvis')
    joint('HD',(0,13,42),'CT')
    for side, prefix in ((1,'R'),(-1,'L')):
        joint(prefix+'T',(7,-1,42),'CT')
        arm, leg = prefix+'A', prefix+'L'
        joint(arm,SHOULDER,'CT')
        joint(arm+'-forearm',ELBOW,arm)
        joint(arm+'@elbow',ELBOW,arm)
        joint(arm+'@forearm',ELBOW,arm+'-forearm')
        joint(arm+'@wrist',WRIST,arm+'-forearm')
        joint(arm+'@hand',WRIST,arm+'-forearm')
        joint(leg,HIP,'pelvis')
        joint(leg+'-shin',KNEE,leg)
        joint(leg+'-foot',ANKLE,leg+'-shin')
    side=1
    spine()
    canopy()
    waist()
    details()
    for side,prefix in ((1,'R'),(-1,'L')):
        arm, leg = prefix+'A', prefix+'L'
        fairing(prefix+'T')
        cheeks(prefix+'T')
        thigh(leg)
        calf(leg+'-shin')
        foot(leg+'-foot')
        upper_arm(arm)
        forearm(arm+'@forearm')
        wrist(arm+'@wrist',WRIST[1])
        elbow(arm+'@elbow')
        gauntlet(arm+'@hand')
    side=1
    studio(scene)
    bpy.context.view_layer.update()


def arm_controls():
    # Each upper arm drives the visibility of its own optional modules. No Python callback
    # is stored in the file. This also works with Blender's automatic script execution off.
    for key in ('LA','RA'):
        arm = joints[key]
        arm['Arm form'] = 1
        arm.id_properties_ui('Arm form').update(min=0,max=2,
            description='0  Elbow only     1  Forearm with blank cuff     2  Forearm with hand')
        for part, hide in (('elbow','mode != 0'),('forearm','mode == 0'),('wrist','mode != 1'),('hand','mode != 2')):
            for obj in bins[key+'@'+part].objects:
                for setting in ('hide_render','hide_viewport'):
                    driver = obj.driver_add(setting).driver
                    var = driver.variables.new()
                    var.name = 'mode'
                    var.targets[0].id = arm
                    var.targets[0].data_path = '["Arm form"]'
                    driver.expression = hide
    bpy.context.view_layer.update()


def studio_controls():
    """Mirror the deployed rig's sockets as non-rendering guides for the person editing the .blend."""
    data = json.loads((ROOT/'data/models/units/modular/bodies/marauder.json').read_text(encoding='utf-8'))
    camo_preview(ROOT, joints['root'], parts, data['bounds'])
    guides = bpy.data.collections.new('01  /  Attachment guides')
    scene.collection.children.link(guides)
    for point in data['hardpoints']:
        g = bpy.data.objects.new('Mount  /  '+point['id'],None)
        guides.objects.link(g)
        g.parent = joints[point['node']]
        g.location = point['position']
        x,y,z,w = point['rotation']
        g.rotation_mode = 'QUATERNION'
        g.rotation_quaternion = (w,x,y,z)
        g.empty_display_type = 'ARROWS'
        g.empty_display_size = 1.28
        g.show_in_front = True
        g.hide_render = True
    guides.hide_viewport = True
    # An unframed factory viewport would put the camera between the feet of a 14 m model.
    bpy.context.view_layer.update()
    bpy.context.view_layer.objects.active = joints['LA']
    for screen in bpy.data.screens:
        if not screen.name.startswith(('Layout','Modeling','Shading')):
            continue
        for area in screen.areas:
            if area.type != 'VIEW_3D':
                continue
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.clip_end = 1200
            space.lens = 63
            space.shading.type = 'SOLID'
            space.shading.light = 'STUDIO'
            space.shading.color_type = 'MATERIAL'
            space.shading.show_cavity = True
            space.shading.cavity_type = 'BOTH'
            space.shading.curvature_ridge_factor = 1.18
            space.shading.curvature_valley_factor = 1.39
            view = space.region_3d
            view.view_perspective = 'PERSP'
            view.view_location = (0,3,25)
            view.view_distance = 89
            view.view_rotation = scene.camera.rotation_euler.to_quaternion()
    note = bpy.data.texts.new('Marauder  /  controls')
    note.use_fake_user = True
    note.write("""MARAUDER      MAD-3R     /     75 t

Select LA or RA under 00 / Biped rig. In Object Properties, change the Arm form custom property.
0   Fixed elbow
1   Lower arm with blank covers
2   Lower arm with a hand

Both arms start at 1. The MAD-3H has LA at 2 and RA at 1. Bounty Hunter 3015 uses 0 on both.
The collection 01 / Attachment guides mirrors the deployed body descriptor. Enable the
collection and turn on overlays to inspect it. Each local +Y arrow points forward at its socket.

In Material Preview or Rendered mode, select root under 00 / Biped rig and enable Preview camo.
This previews MegaMek's Digital Woodland image. To use another pattern, open the Marauder / livery
shader group and replace the image on MegaMek camo. Livery is the solid swatch. White with Preview
camo off shows the unpainted metal and primer. The game takes paint from the unit or its owner.
The studio belongs only to this file. F12 renders the neutral camera view.
""")
    bpy.context.view_layer.update()


if __name__ == '__main__':
    build()
    if '--' in sys.argv:
        opts = sys.argv[sys.argv.index('--')+1:]
        if 'export' in opts:
            from game import export
            export(joints, parts, ROOT, WORK)
        if 'save' in opts:
            arm_controls()
            studio_controls()
            destination = WORK / 'Marauder.blend'
            if bpy.app.background:
                # The background process starts with Blender's factory scene.
                for other in list(bpy.data.scenes):
                    if other != scene and other.name == 'Scene' and set(other.objects.keys()) == {'Cube','Light','Camera'}:
                        bpy.data.scenes.remove(other)
                bpy.context.preferences.filepaths.save_version = 0
                bpy.ops.wm.save_as_mainfile(filepath=str(destination),compress=True)
            else:
                bpy.data.libraries.write(str(destination),{scene},fake_user=True,compress=True)
