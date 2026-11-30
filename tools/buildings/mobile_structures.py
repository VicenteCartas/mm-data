"""Mobile structures (TO:AUE pp.75-82): the kit every mobile structure's body draws, and what it moves on.

Run: blender -b --factory-startup --python mobile_structures.py   (or exec it in a running Blender: it builds in scenes
of its own, `mobile-structure-pieces`, `mobile-tracks` and `mobile-jets`).
Writes data/models/buildings/mobile/mobile-structure-pieces.glb and mobile-structure.json, a bays kit (GeneratedKit,
BayKit) drawn for a mobile structure of any type and class, and two board objects the game stands under each of its
hexes (BoardFeatures#mobile), turned to its facing (+Y the front): data/models/board/scenery/military/mobile-tracks.glb,
a tracked one's undercarriage, its two lowest levels (a truck of two track runs in skirts, turning under a king-pin
mount), and mobile-jets.glb, an airborne VTOL one's lift jets, one level (a ducted lift fan and three thrusters, each on
a mount of its own). Their mounts meet the body within SAFE of the hex's middle, under it whatever its outline. A vessel
moves on nothing drawn.

The body is a hull, not a building: one armour plate a bay, bolted over a dark backing between the hull's rails; a heavy
armour belt along its lowest storey; vision blocks, shuttered firing ports, engine grilles, stowage bins, spare track
links, ladders, headlights and an armoured hatch; its top edge an armour chamfer round a steel deck, which carries
cupolas, hatches, engine-deck grilles, exhausts, masts, aerials and a searchlight, kept off the hex's middle, where an
armed hex stands its turret.
"""
import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import authored_examples as shared
import civic_habitat as h
import theme_kits as k
from civic_habitat import add, cuboid, disc, round_prism
from glb_geometry import write_glb
from theme_kits import LEVEL, W, facade, glass

KIT = 'mobile-structure'
PLATE = 'structures/turret/turret-paint'  # The armed hexes' turrets wear it too: hull and turrets match.
MATTE = 'structures/common/matte-steel'
DECK = 'structures/common/worn-diamond-plate'
HAZARD = 'structures/common/hazard-stripes'
SLATS = h.SLATS
OLIVE = (1.0, 1.0, 1.0)  # The hull's paint as the turrets' material holds it: the building's tint multiplies it.
TRIM = (.26, .28, .30)  # Rails, frames, lids: unpainted, darker than the plate.
JOINT = (.18, .19, .20)  # The backing that shows in the plates' joints.
DARK = (.16, .17, .18)
GEAR = (.25, .26, .27)  # Running gear and jet steel, under the hull's shadow.
STEEL_GREY = (.52, .54, .54)
PALE = (.80, .80, .76)
BELT = 5.5  # The lowest storey's armour belt, along its foot.
GROOVE = 3.0  # How deep a module's vertical edge is bevelled where it meets the next hex's (BayKit joints).
SEAM = 4.8  # How far in from a module's walls its roof's armoured edge runs: the deck starts there.
ROUND = 6.0  # A chamfered corner's facet piece, stretched to each facet.
PLANAR = {PLATE: 12.0}
MILITARY = k.DATA/'models/board/scenery/military'
EXHAUST = (1.0, .55, .22)  # A thruster's flame, lit day and night.
DOWNWASH = (.62, .84, 1.0)  # The lift fan's glow.


# -- Hull ---------------------------------------------------------------------------------------------

def rivets(z, x0=1.5, x1=W-1.5, step=3.0, y=-.75):
    x = x0
    while x <= x1+1e-6:
        cuboid('rivet', x-.25, x+.25, y-.3, y, z-.25, z+.25, MATTE, TRIM, omit='bk', detail=True)
        x += step


def belt(p, q):
    """The lowest storey's armour belt along its foot, from p to q on the wall's plating (x, y), standing out from it
    to the left of the way it runs (outward), its top bevelled back to the plating."""
    d = (q[0]-p[0], q[1]-p[1])
    n = math.hypot(*d)
    o = (d[1]/n*1.7, -d[0]/n*1.7)
    a, b = (p[0]+o[0], p[1]+o[1]), (q[0]+o[0], q[1]+o[1])
    add('armour belt', PLATE, OLIVE, [(*a, 0), (*b, 0), (*b, BELT-.6), (*a, BELT-.6)], [(0, 1, 2, 3)])
    add('armour belt', PLATE, OLIVE, [(*a, BELT-.6), (*b, BELT-.6), (*q, BELT+.6), (*p, BELT+.6)], [(0, 1, 2, 3)])
    add('belt underside', MATTE, JOINT, [(*p, 0), (*q, 0), (*b, 0), (*a, 0)], [(0, 1, 2, 3)])


def joint(rng, base):
    """Where a hex's module ends at the next hex's (BayKit joints), built for a wall's end and mirrored for its start:
    its vertical edge bevelled GROOVE deep, so neighbouring modules part in a V groove from the deck to the ground; the
    lowest storey's belt turned round the bevel."""
    p, q = (0, -.7), (GROOVE, GROOVE-.7)
    add('armour joint', PLATE, OLIVE, [(*p, 0), (*q, 0), (*q, LEVEL), (*p, LEVEL)], [(0, 1, 2, 3)])
    if base:
        belt(p, q)


def joint_fill(rng):
    """What a joint gains where another storey stands on it (BayKit#fill): the storeys' rail turned into the groove."""
    p, q, o = (0, -1.1), (GROOVE, GROOVE-1.1), .4
    add('hull rail', MATTE, TRIM, [(*p, LEVEL-1.5), (*q, LEVEL-1.5), (*q, LEVEL), (*p, LEVEL)], [(0, 1, 2, 3)])
    add('hull rail', MATTE, TRIM, [(p[0], p[1], LEVEL), (q[0], q[1], LEVEL), (q[0], q[1]+o, LEVEL), (p[0], p[1]+o, LEVEL)], [(0, 1, 2, 3)])


def hull_bay(rng, kind, base, length=W):
    """A hull bay of `kind`, `length` long: one armour plate over a dark backing between the hull's rails; `base`, the
    lowest storey's, standing on the heavy belt along its foot."""
    L = length
    facade('hull backing', [], 0, LEVEL, length=L, colour=JOINT, du=12, dv=9, key=MATTE, amount=.2)
    z0, z1 = (BELT+.6 if base else 1.0), LEVEL-1.9
    cuboid('armour plate', .45, L-.45, -.7, 0, z0, z1, PLATE, OLIVE, omit='bk')
    rivets(z0+.7, x1=L-1.5)
    rivets(z1-.7, x1=L-1.5)
    # The rail along the storey's top: the joint of two storeys, the roof's chamfer over the highest.
    cuboid('hull rail', 0, L, -1.1, 0, LEVEL-1.5, LEVEL, MATTE, TRIM, omit='bklr')
    if base:
        belt((0, -.7), (L, -.7))
        rivets(BELT-1.6, x1=L-1.5, y=-2.45)
    if kind == 'vision':
        for x0, x1 in ((4, 10), (14, 20)):
            cuboid('vision frame', x0-.6, x1+.6, -1.6, -.7, 11.2, 13.6, MATTE, TRIM, omit='bk')
            glass('vision block', x0, x1, 11.7, 13.1, -1.62, rng.random() < .75)
    elif kind == 'port':
        # A shuttered firing port: an armoured lid on its hinge over a dark slot.
        cuboid('armour port lid', 8, 16, -1.7, -.7, 8.0, 12.6, PLATE, OLIVE, omit='bk')
        cuboid('port hinge', 7.4, 16.6, -2.1, -1.5, 12.6, 13.3, MATTE, TRIM, omit='bk')
        add('port slot', MATTE, DARK, [(9, -.74, 7.0), (15, -.74, 7.0), (15, -.74, 8.0), (9, -.74, 8.0)], [(0, 1, 2, 3)])
    elif kind == 'grille':
        top = 13.0
        cuboid('grille frame', 4.5, 19.5, -1.8, -.7, z0+.8 if base else 4.0, top, MATTE, TRIM, omit='bk')
        lo = (z0+.8 if base else 4.0)+.7
        add('grille', SLATS, h.LOUVRE, [(5.2, -1.82, lo), (18.8, -1.82, lo), (18.8, -1.82, top-.7), (5.2, -1.82, top-.7)], [(0, 1, 2, 3)])
    elif kind == 'stowage':
        for x0, x1 in ((2.5, 10.8), (13.2, 21.5)):
            cuboid('stowage bin', x0, x1, -3.6, -.7, 9.0, 13.4, MATTE, (.40, .43, .31))
            cuboid('stowage lid', x0-.2, x1+.2, -3.8, -.7, 13.4, 14.0, MATTE, TRIM, omit='b')
            for x in (x0+1.6, x1-1.6):
                cuboid('stowage strap', x-.3, x+.3, -3.7, -3.55, 9.0, 13.4, MATTE, DARK, omit='bkt', detail=True)
    elif kind == 'links':
        # Spare track links hung on the plate, shoe by shoe.
        cuboid('spare track hanger', 2.5, 21.5, -2.2, -.7, 15.0, 15.6, MATTE, TRIM, omit='bk')
        for i in range(4):
            x = 3.2+i*4.6
            cuboid('spare track', x, x+4.0, -1.9, -.7, 9.2, 15.0, MATTE, (.19, .19, .2), omit='bk')
            cuboid('spare track grouser', x+.3, x+3.7, -2.4, -1.9, 11.6, 12.4, MATTE, (.24, .24, .25), omit='bk', detail=True)
    elif kind == 'ladder':
        for x in (10.6, 13.4):
            cuboid('ladder stile', x-.25, x+.25, -2.0, -.7, 0, LEVEL, MATTE, TRIM, omit='bk')
        z = 1.2
        while z < LEVEL:
            cuboid('ladder rung', 10.6, 13.4, -1.9, -1.5, z, z+.35, MATTE, STEEL_GREY, omit='bk', detail=True)
            z += 2.2
    elif kind == 'lights':
        for x in (6.5, 17.5):
            cuboid('lamp housing', x-2.2, x+2.2, -2.2, -.7, 9.0, 12.6, MATTE, TRIM, omit='bk')
            disc('headlight', x, -2.22, 10.8, 1.5, '-y', MATTE, PALE, sides=10, light='night')
        cuboid('hazard plate', 9.6, 14.4, -1.0, -.7, 7.6, 13.4, HAZARD, (1, 1, 1), omit='bk')
    elif kind == 'hatch':
        # The armoured side hatch: its leaf in a hazard frame, a lamp over it, rungs down the belt.
        cuboid('hatch frame', 7.0, 17.0, -1.3, -.7, z0, z0+9.6, HAZARD, (1, 1, 1), omit='bk')
        cuboid('hatch leaf', 8.0, 16.0, -1.9, -1.3, z0, z0+8.8, MATTE, (.37, .39, .34), omit='bk')
        cuboid('hatch handle', 14.2, 14.8, -2.3, -1.9, z0+4.0, z0+5.8, MATTE, DARK, omit='bk', detail=True)
        cuboid('hatch lamp', 11.2, 12.8, -1.7, -1.1, z0+9.9, z0+10.6, MATTE, PALE, omit='bk', light='night')
        z = .9
        while z < z0-.4:
            cuboid('hatch rung', 10.4, 13.6, -3.1, -2.4, z, z+.35, MATTE, STEEL_GREY, omit='bk')
            z += 1.6
    k.back_wall(L, 0, LEVEL, colour=k.DARK_BACK)


# -- Roof ---------------------------------------------------------------------------------------------

def edge(rng, kind, length=W, out=-1.2):
    """The module's top edge, `length` long: an armour chamfer from `out` (over the wall's top rail; 0 on a joint, where
    the next module's chamfer meets it in a V groove: a seam) in to the deck, SEAM in, and its inner lip."""
    L = length
    add('armour chamfer', PLATE, OLIVE, [(0, out, -3.8), (L, out, -3.8), (L, SEAM, 1.1), (0, SEAM, 1.1)], [(0, 1, 2, 3)])
    add('chamfer back', MATTE, TRIM, [(L, SEAM, 0), (0, SEAM, 0), (0, SEAM, 1.1), (L, SEAM, 1.1)], [(0, 1, 2, 3)])
    if kind == 'rail':
        h.rail('edge rail', (0, SEAM+.8, 0), (L, SEAM+.8, 0), height=3.0, spacing=6)
    elif kind == 'lamp':
        cuboid('marker lamp', 11.2, 12.8, SEAM-1.4, SEAM-.2, .6, 1.6, MATTE, PALE, light='night')
    elif kind == 'chevron':
        add('chevron', HAZARD, (1, 1, 1), [(2, -.75, -3.4), (22, -.75, -3.4), (22, .15, -2.66), (2, .15, -2.66)], [(0, 1, 2, 3)])


def strut(name, a, b, r, key, colour, detail=False, sides=4):
    """A bar from a to b: square, r its half width, open-ended; or round, `sides` sided, r its radius, closed."""
    d = [b[i]-a[i] for i in range(3)]
    n = math.sqrt(sum(v*v for v in d))
    d = [v/n for v in d]
    up = (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)
    s = (d[1]*up[2]-d[2]*up[1], d[2]*up[0]-d[0]*up[2], d[0]*up[1]-d[1]*up[0])
    m = math.sqrt(sum(v*v for v in s))
    s = [v/m for v in s]
    t = [(d[1]*s[2]-d[2]*s[1]), (d[2]*s[0]-d[0]*s[2]), (d[0]*s[1]-d[1]*s[0])]
    reach, start = (r*math.sqrt(2), math.pi/4) if sides == 4 else (r, 0.0)
    angles = [start+i*math.tau/sides for i in range(sides)]
    offsets = [tuple(reach*(s[i]*math.cos(a)+t[i]*math.sin(a)) for i in range(3)) for a in angles]
    verts = [tuple(a[i]+o[i] for i in range(3)) for o in offsets]+[tuple(b[i]+o[i] for i in range(3)) for o in offsets]
    faces = [(i, (i+1) % sides, (i+1) % sides+sides, i+sides) for i in range(sides)]
    if sides > 4:
        faces += [tuple(reversed(range(sides))), tuple(range(sides, 2*sides))]
    add(name, key, colour, verts, faces, detail=detail)


def ring(x, y, z, r, sides, start=0.0):
    return [(x+r*math.cos(start+i*math.tau/sides), y+r*math.sin(start+i*math.tau/sides), z) for i in range(sides)]


def frustum(name, x, y, z0, z1, r0, r1, key, colour, sides=12, cap=True, bottom=False, inward=False, start=0.0, **flags):
    """A ring's sides from radius r0 at z0 to r1 at z1, facing out (or in); its top closed (cap), its bottom too."""
    verts = ring(x, y, z0, r0, sides, start)+ring(x, y, z1, r1, sides, start)
    faces = [(i, (i+1) % sides, (i+1) % sides+sides, i+sides) for i in range(sides)]
    if inward:
        faces = [tuple(reversed(f)) for f in faces]
    if cap and r1 > 0:
        faces.append(tuple(range(sides, 2*sides)))
    if bottom and r0 > 0:
        faces.append(tuple(reversed(range(sides))))
    add(name, key, colour, verts, faces, **flags)


def mast(rng):
    """A lattice mast with a radar bar on its platform."""
    feet, heads = 3.0, 1.1
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        strut('mast leg', (sx*feet, sy*feet, 0), (sx*heads, sy*heads, 20), .28, MATTE, STEEL_GREY)
    for z0, z1 in ((0, 6.5), (6.5, 13), (13, 20)):
        f0, f1 = feet+(heads-feet)*z0/20, feet+(heads-feet)*z1/20
        for (ax, ay), (bx, by) in (((1, 1), (-1, 1)), ((-1, 1), (-1, -1)), ((-1, -1), (1, -1)), ((1, -1), (1, 1))):
            strut('mast brace', (ax*f0, ay*f0, z0), (bx*f1, by*f1, z1), .14, MATTE, STEEL_GREY, detail=True)
    cuboid('mast platform', -2.2, 2.2, -2.2, 2.2, 20, 20.6, MATTE, TRIM)
    cuboid('radar', -6, 6, -.5, .5, 21.4, 23.4, MATTE, PALE)
    cuboid('radar neck', -.5, .5, -.5, .5, 20.6, 21.4, MATTE, DARK, omit='bt')
    cuboid('mast foot', -3.6, 3.6, -3.6, 3.6, 0, .8, MATTE, TRIM, omit='b')


def cupola(rng):
    """A commander's cupola: an armoured drum with vision blocks round it and a hatch on top."""
    round_prism('cupola ring', 0, 0, 0, 1.0, 5.2, MATTE, TRIM, 10)
    frustum('armour cupola', 0, 0, 1.0, 4.6, 4.6, 3.8, PLATE, OLIVE, sides=10, cap=False)
    add('cupola top', MATTE, TRIM, ring(0, 0, 4.6, 3.8, 10), [tuple(range(10))])
    for i in range(5):
        a = i*math.tau/5
        cx, cy = 4.15*math.cos(a), 4.15*math.sin(a)
        verts = [(cx-1.0*math.sin(a)*s+.1*math.cos(a), cy+1.0*math.cos(a)*s+.1*math.sin(a), z) for z in (2.4, 3.3) for s in (1, -1)]
        add('cupola vision', h.DARK_GLASS, (.30, .40, .42), [verts[0], verts[1], verts[3], verts[2]], [(0, 1, 2, 3)])
    cuboid('cupola hatch', -2.0, 2.0, -2.0, 2.0, 4.6, 5.2, PLATE, OLIVE, omit='b')


def roof_hatch(rng):
    cuboid('hatch coaming', -3, 3, -3, 3, 0, 1.2, MATTE, TRIM, omit='b')
    cuboid('armour hatch lid', -2.6, 2.6, -2.6, 2.6, 1.2, 1.7, PLATE, OLIVE, omit='b')
    cuboid('hatch handle', -1, 1, -.2, .2, 1.7, 2.2, MATTE, DARK, omit='b', detail=True)


def engine_grille(rng):
    """An engine-deck grille: louvres in a raised frame."""
    cuboid('grille frame', -7, 7, -4.5, 4.5, 0, .9, MATTE, TRIM, omit='b')
    add('deck grille', SLATS, h.LOUVRE, [(-6.3, -3.8, .92), (6.3, -3.8, .92), (6.3, 3.8, .92), (-6.3, 3.8, .92)], [(0, 1, 2, 3)])
    for x in (-2.1, 2.1):
        cuboid('grille bar', x-.25, x+.25, -4.2, 4.2, .92, 1.3, MATTE, TRIM, omit='b', detail=True)


def exhausts(rng):
    """Two exhaust stacks behind a heat shield, soot-dark at their lips."""
    cuboid('exhaust shield', -4.4, 4.4, 1.4, 2.0, 0, 6.5, MATTE, TRIM)
    for x in (-2.2, 2.2):
        frustum('exhaust', x, 0, 0, 7.5, 1.3, 1.1, MATTE, (.33, .32, .30), cap=False, sides=8)
        add('exhaust mouth', MATTE, (.05, .05, .05), ring(x, 0, 7.2, 1.0, 8), [tuple(range(8))])


def dome(rng):
    """A sensor radome on a short drum."""
    round_prism('dome drum', 0, 0, 0, 2.4, 5.4, MATTE, TRIM, 12)
    rings = [(0, 5.2), (1.6, 4.9), (3.0, 4.1), (4.0, 2.9), (4.6, 1.5), (4.8, 0)]
    for (za, ra), (zb, rb) in zip(rings, rings[1:]):
        frustum('dome', 0, 0, 2.4+za, 2.4+zb, ra, rb, PLATE, PALE, cap=False)


def crates(rng):
    """Ammunition crates lashed on the deck."""
    for x0, y0, x1, y1, z0 in ((-4, -3, 1, 1, 0), (1.4, -3, 5.4, .6, 0), (-3, -2.6, .6, .8, 3.2)):
        cuboid('crate', x0, x1, y0, y1, z0, z0+3.2, MATTE, (.36, .39, .28), omit='b')
        cuboid('crate band', x0-.05, x1+.05, y0-.05, y1+.05, z0+1.3, z0+1.8, MATTE, DARK, omit='bt', detail=True)


def searchlight(rng):
    round_prism('searchlight pedestal', 0, 0, 0, 3.0, .8, MATTE, TRIM, 8)
    cuboid('searchlight housing', -1.6, 1.6, -1.4, 1.8, 3.0, 5.6, MATTE, (.36, .38, .34))
    add('searchlight lens', MATTE, PALE, [(-1.3, -1.45, 3.3), (1.3, -1.45, 3.3), (1.3, -1.45, 5.3), (-1.3, -1.45, 5.3)], [(0, 1, 2, 3)],
        light='night')


def aerial(rng):
    cuboid('aerial base', -1.2, 1.2, -1.2, 1.2, 0, 1.6, MATTE, TRIM, omit='b')
    strut('aerial', (0, 0, 1.6), (0, 0, 17), .12, MATTE, DARK)


BAYS = ('plain', 'vision', 'port', 'grille', 'stowage', 'links', 'ladder', 'lights')
PIECES = {**{name: (lambda rng, name=name: hull_bay(rng, name, False)) for name in BAYS},
          **{'base-'+name: (lambda rng, name=name: hull_bay(rng, name, True)) for name in BAYS+('hatch',)},
          **{'edge-'+name: (lambda rng, name=name: edge(rng, name)) for name in ('plain', 'rail', 'lamp', 'chevron')},
          # A hex's module: its joints with the next hex's, its chamfered corners, its roof's seams along the joints.
          'joint-end': lambda rng: joint(rng, False), 'joint-start': k.mirrored(lambda rng: joint(rng, False), GROOVE),
          'base-joint-end': lambda rng: joint(rng, True), 'base-joint-start': k.mirrored(lambda rng: joint(rng, True), GROOVE),
          **{name+'-fill': fill for name, fill in (('joint-end', joint_fill), ('joint-start', k.mirrored(joint_fill, GROOVE)),
                                                    ('base-joint-end', joint_fill), ('base-joint-start', k.mirrored(joint_fill, GROOVE)))},
          'corner': lambda rng: hull_bay(rng, 'plain', False, ROUND), 'corner-base': lambda rng: hull_bay(rng, 'plain', True, ROUND),
          'edge-corner': lambda rng: edge(rng, 'plain', ROUND), 'roof-seam': lambda rng: edge(rng, 'plain', out=0.0),
          'cupola': cupola, 'hatch': roof_hatch, 'deck-grille': engine_grille, 'exhausts': exhausts, 'mast': mast, 'dome': dome,
          'crates': crates, 'searchlight': searchlight, 'aerial': aerial}
# Kept off the hex's middle (about 9 units round it), where an armed hex stands its turret.
FITTINGS = [
    {'cupola': [[-10, 9, 0]], 'deck-grille': [[10, -9, 30]]},
    {'mast': [[11, 8, 0]], 'hatch': [[-11, -8, 0]]},
    {'deck-grille': [[-10, -9, 30]], 'exhausts': [[11, 9, 0]]},
    {'dome': [[-11, 9, 0]], 'aerial': [[12, -10, 0]], 'hatch': [[3, -13, 0]]},
    {'crates': [[10, 10, 0]], 'searchlight': [[-11, -9, 0]]},
    {'cupola': [[11, -9, 0]], 'aerial': [[-12, 10, 0]]},
]
def storey(bays, base):
    """A storey's run: its bays, its corners' facets, its module's joints GROOVE long (a ground storey's door among them)."""
    result = k.run(bays, PLANAR, 'base-hatch' if base else None, 'corner-base' if base else 'corner',
                   'base-joint' if base else 'joint')
    result['joints']['length'] = GROOVE
    return result


ROOFS = {'deck': {'material': DECK, 'repeat': 12.0, 'inset': SEAM, 'heights': [0.3],
                  'runs': [k.run(['edge-plain', 'edge-rail', 'edge-chevron', 'edge-plain', 'edge-lamp'], PLANAR,
                                 round_piece='edge-corner', seam='roof-seam')]}}
VARIANT = {
    'name': 'default', 'roof': 'deck', 'lone': k.LONE, 'bandEnd': 1.75, 'varyBays': True,
    'cornerRadius': ROUND, 'cornerSegments': 1,
    'floors': {'material': MATTE, 'repeat': 12.0, 'inset': 2.0, 'heights': [0.05]},
    'fittings': FITTINGS,
    'base': [storey(['base-plain', 'base-lights', 'base-links', 'base-plain', 'base-grille'], True),
             storey(['base-stowage', 'base-plain', 'base-port', 'base-ladder', 'base-plain'], True)],
    'floor': [storey(['plain', 'vision', 'stowage', 'port', 'plain'], False),
              storey(['links', 'plain', 'grille', 'plain', 'vision'], False),
              storey(['port', 'ladder', 'plain', 'stowage', 'plain'], False)],
}


def build_kit():
    k.KITS[KIT] = (PIECES, ROOFS, [VARIANT])
    # The hull's armour takes a building's tint; trims, glass, the deck and the equipment keep theirs.
    k.build(KIT, folder='mobile', painted=lambda obj: obj.name.startswith('armour'))


# -- What it moves on ---------------------------------------------------------------------------------

# How far from a hex's middle what meets the body may reach, whatever the hex's outline: an Angled hex's smallest is the
# hexagon of its noses, two thirds of the way to its sides' middles (KitOutline.NOSE), whose sides stand 20.8 from the
# middle; toward a side's middle, its corner, there is more room (TOWARD_SIDE). The running gear below may reach past,
# under the hull's edge, as a tank's tracks do.
SAFE = 18.0
TOWARD_SIDE = 16.0  # A mount's middle toward a side's middle: 3.6 round it stays 3.3 inside the nose's two walls.

TRACK_X = 13.0  # Each track run's middle, east and west of the hex's.
TRACK_HALF = 6.0  # Half a run's width.
END_Y, END_Z, END_R = 16.0, 11.0, 11.0  # The loop's end wheels' centres and its radius: 22 high, 54 long.
TRACK_BELT = 1.6
ROAD_WHEELS = (-9.0, -3.0, 3.0, 9.0)
CARRIAGE = 36.0  # Two levels: the truck, then its king-pin mount up to the body's foot.


def loop(radius, arc):
    """The belt's line round the loop, counter-clockwise seen from +x: the bottom run forward, up round the front."""
    points = [(-END_Y+2*END_Y*i/10, END_Z-radius) for i in range(10)]
    points += [(END_Y+radius*math.sin(a), END_Z-radius*math.cos(a)) for a in (math.pi*i/arc for i in range(arc))]
    points += [(END_Y-2*END_Y*i/10, END_Z+radius) for i in range(10)]
    points += [(-END_Y-radius*math.sin(a), END_Z+radius*math.cos(a)) for a in (math.pi*i/arc for i in range(arc))]
    return points


def x_cylinder(name, x0, x1, y, z, r, sides, key, colour, **flags):
    ring_at = lambda x: [(x, y+r*math.cos(i*math.tau/sides), z+r*math.sin(i*math.tau/sides)) for i in range(sides)]
    verts = ring_at(x0)+ring_at(x1)
    faces = [(i, (i+1) % sides, (i+1) % sides+sides, i+sides) for i in range(sides)]
    faces += [tuple(reversed(range(sides))), tuple(range(sides, 2*sides))]
    add(name, key, colour, verts, faces, **flags)


def track_run(cx, level):
    x0, x1 = cx-TRACK_HALF, cx+TRACK_HALF
    arc = 8 if level == 0 else 5
    outer, inner = loop(END_R, arc), loop(END_R-TRACK_BELT, arc)
    count = len(outer)
    verts, faces = [], []
    for x in (x0, x1):
        verts += [(x, y, z) for y, z in outer]
    for x in (x0, x1):
        verts += [(x, y, z) for y, z in inner]
    o0, o1, i0, i1 = 0, count, 2*count, 3*count
    for i in range(count):
        j = (i+1) % count
        faces.append((o0+i, o0+j, o1+j, o1+i))  # The tread, facing out of the loop.
        faces.append((i0+i, i1+i, i1+j, i0+j))  # Its inside, facing the wheels.
        faces.append((o0+i, i0+i, i0+j, o0+j))  # The belt's edges.
        faces.append((o1+i, o1+j, i1+j, i1+i))
    add('track belt', MATTE, (.15, .15, .16), verts, faces)
    sides = 14 if level == 0 else 8
    wheel = (.36, .38, .33)
    for y, r in ((-END_Y, END_R-TRACK_BELT-.2), (END_Y, END_R-TRACK_BELT-.6)):
        x_cylinder('track end wheel', x0+.8, x1-.8, y, END_Z, r, sides, MATTE, wheel)
    for y in ROAD_WHEELS:
        x_cylinder('track road wheel', x0+.8, x1-.8, y, END_Z-END_R+TRACK_BELT+4.6, 4.6, sides, MATTE, wheel)
    if level == 0:
        a, b = (x1-.8, x1-.3) if cx > 0 else (x0+.3, x0+.8)
        for y, r in ((-END_Y, 3.6), (END_Y, 3.2), *((y, 1.8) for y in ROAD_WHEELS)):
            z = END_Z if abs(y) == END_Y else END_Z-END_R+TRACK_BELT+4.6
            x_cylinder('track hub', a, b, y, z, r, 8, MATTE, DARK, detail=True)
    # The run's frame between its wheels, so nothing shows through the loop.
    cuboid('track frame', cx-.6, cx+.6, -END_Y, END_Y, END_Z-END_R+TRACK_BELT+2, END_Z+END_R-TRACK_BELT-1, MATTE, DARK, omit='bt')
    # The armoured skirt over the run's outer side, down to its wheels' hubs, its ends cut back.
    side = x1+.2 if cx > 0 else x0-1.2
    length, top, low = END_Y+END_R, 2*END_R+1, END_Z
    profile = [(-length+2, top), (length-2, top), (length-6, low), (-length+6, low)]
    for x, flip in ((side, False), (side+1.0, True)):  # Its faces toward -x, then +x.
        quad = [(x, y, z) for y, z in profile]
        add('armour skirt', PLATE, OLIVE, quad[::-1] if flip else quad, [(0, 1, 2, 3)])
    add('skirt edge', MATTE, TRIM, [(side, length-6, low), (side+1, length-6, low), (side+1, -length+6, low), (side, -length+6, low)],
        [(0, 1, 2, 3)])


def jack(foot, head, level):
    """A hydraulic levelling jack from its foot up to its head: its barrel, then its polished rod."""
    sides = 8 if level == 0 else 5
    middle = tuple(foot[i]+(head[i]-foot[i])*.55 for i in range(3))
    strut('jack barrel', foot, middle, 1.3, MATTE, GEAR, sides=sides)
    strut('jack rod', middle, head, .65, MATTE, PALE, sides=sides)


def build_tracks(level):
    """A tracked structure's undercarriage under a hex, two levels: a truck of two track runs in their skirts, whose
    bolster bears a slewing ring under the king-pin drum; four levelling jacks; the round flange that meets the body."""
    sides = 24 if level == 0 else 10
    for cx in (-TRACK_X, TRACK_X):
        track_run(cx, level)
    deck = 2*END_R+1
    cuboid('chassis spine', -TRACK_X+TRACK_HALF+.4, TRACK_X-TRACK_HALF-.4, -END_Y, END_Y, 6, deck, MATTE, DARK, omit='b')
    bolster = deck+2.4
    cuboid('truck bolster', -TRACK_X-TRACK_HALF-1.2, TRACK_X+TRACK_HALF+1.2, -9, 9, deck, bolster, MATTE, GEAR, omit='b')
    flange = CARRIAGE-2.4
    frustum('slewing ring', 0, 0, bolster, bolster+2.2, 15.5, 15.0, MATTE, TRIM, sides=sides)
    round_prism('king-pin drum', 0, 0, bolster+2.2, flange, 10.5, MATTE, GEAR, sides)
    round_prism('armour mount flange', 0, 0, flange, CARRIAGE, SAFE-1, PLATE, OLIVE, sides)
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        jack((sx*17.5, sy*6.5, bolster), (sx*11, sy*11, flange), level)


JET_LEVEL = 18.0
FAN = 11.0  # The lift fan's cowl, round the hex's middle.
THRUSTERS = 3  # Toward alternate sides' middles, a vectoring nozzle each.


def build_jets(level):
    """A VTOL structure's lift jets under a hex, one level: a ducted lift fan in its middle, hung from the body by its
    gearbox's flange, and three vectoring thrusters toward alternate sides (TOWARD_SIDE), each in its gimbal on a pylon
    and pad of its own; their flames and the fan's downwash lit."""
    sides = 18 if level == 0 else 10
    small = 12 if level == 0 else 8
    # The lift fan: its cowl, its duct's inner wall and the lip between, its glow below, its fairing up to the gearbox.
    frustum('fan cowl', 0, 0, 4.0, 11.0, FAN-.6, FAN, MATTE, GEAR, sides=sides, cap=False)
    frustum('fan duct', 0, 0, 4.0, 11.0, FAN-1.8, FAN-1.8, MATTE, DARK, sides=sides, cap=False, inward=True)
    outer, inner = ring(0, 0, 4.0, FAN-.6, sides), ring(0, 0, 4.0, FAN-1.8, sides)
    add('fan lip', MATTE, TRIM, outer+inner, [(i, i+sides, (i+1) % sides+sides, (i+1) % sides) for i in range(sides)])
    frustum('fan downwash', 0, 0, 0, 4.0, 6.0, FAN-2.0, MATTE, (1, 1, 1), sides=sides, cap=False, bottom=True, light=DOWNWASH)
    frustum('armour fan fairing', 0, 0, 11.0, 13.6, FAN, 5.6, PLATE, OLIVE, sides=sides, cap=False)
    round_prism('fan gearbox', 0, 0, 13.6, 16.6, 5.2, MATTE, GEAR, small)
    round_prism('armour fan mount', 0, 0, 16.6, JET_LEVEL, 8.0, PLATE, OLIVE, small)
    for i in range(THRUSTERS):
        a = math.pi/2+i*math.tau/THRUSTERS
        cx, cy = TOWARD_SIDE*math.cos(a), TOWARD_SIDE*math.sin(a)
        frustum('thruster', cx, cy, 6.5, 11.6, 3.0, 3.4, MATTE, GEAR, sides=small)
        frustum('nozzle', cx, cy, 5.0, 6.5, 2.5, 3.0, MATTE, DARK, sides=small, cap=False)
        frustum('flame', cx, cy, 0, 5.0, .4, 2.3, MATTE, (1, 1, 1), sides=10 if level == 0 else 6, cap=False, light=EXHAUST)
        round_prism('gimbal ring', cx, cy, 10.4, 11.8, 3.9, MATTE, TRIM, small)
        round_prism('thruster pylon', cx, cy, 11.8, 16.6, 1.8, MATTE, GEAR, 8 if level == 0 else 6)
        round_prism('armour thruster pad', cx, cy, 16.6, JET_LEVEL, 3.4, PLATE, OLIVE, small)
        if level == 0:
            strut('feed line', (cx*.45, cy*.45, 17.2), (cx*.86, cy*.86, 13.0), .45, MATTE, DARK, sides=6)


def write_object(name, build):
    """A board object: one piece at two levels of detail, in a scene of its own, its own file under scenery/military."""
    levels = {}
    for level in (0, 1):
        shared.fresh(name)
        h.bins.clear()
        h.fixtures.clear()
        build(level)
        h.flush()
        for obj in shared.objects:
            obj['module'] = name
        bpy.context.view_layer.update()
        model = shared.export_model(list(shared.objects), name, level=level, exact=True)
        model['nodes'][0]['id'] = name
        for material in model['materials']:
            for texture in material['textures']:
                # Its maps lie two folders up, beside models/board's other objects.
                texture['filename'] = texture['filename'].replace('../../board/textures/', '../../textures/')
        levels[level] = {'meshes': model['meshes'], 'nodes': model['nodes'], 'materials': model['materials']}
        print('PIECE', name, f'lod{level}', sum(len(p['indices'])//3 for m in model['meshes'] for p in m['parts']))
    path = MILITARY/f'{name}.glb'
    path.parent.mkdir(parents=True, exist_ok=True)
    write_glb(path, levels=levels)
    print('RESULT', path, path.stat().st_size, 'bytes')


if __name__ == '__main__':
    build_kit()
    write_object('mobile-tracks', build_tracks)
    write_object('mobile-jets', build_jets)
