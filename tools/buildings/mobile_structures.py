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

The body is a vehicle's hull, not a building (after astra's concepts, 2026-11-30), its storeys' armour by role
(PROFILES): the lowest on an undercut belly and a heavy belt with tow points and chevrons at its corners, the storeys
between flush plating with fins, stowage, lamps and pipe runs, the storey under the roof a glacis up to the deck; no
windows, doors or ladders. The deck, welded and strapped across the joints between modules, carries a vehicle's deck
gear, not a building's roof: faceted cupolas with periscopes, flush round hatches, louvred engine decks, armoured
exhaust cowls, intakes and mushroom ventilators, telescopic sensor masts, sensor balls, an armoured searchlight and
whip antennas, kept off the hex's middle, where an armed hex stands its turret.
"""
import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import authored_examples as shared
import civic_habitat as h
import theme_kits as k
from civic_habitat import add, cuboid, round_prism
from glb_geometry import write_glb
from theme_kits import LEVEL, W

KIT = 'mobile-structure'
PLATE = 'structures/turret/turret-paint'  # The armed hexes' turrets wear it too: hull and turrets match.
MATTE = 'structures/common/matte-steel'
DECK = MATTE  # Plain steel plates: diamond plate glares nearly white in the battle view's sun.
HAZARD = 'structures/common/hazard-stripes'
SLATS = h.SLATS
OLIVE = (1.0, 1.0, 1.0)  # The hull's paint as the turrets' material holds it: the building's tint multiplies it.
TRIM = (.26, .28, .30)  # Rails, frames, lids: unpainted, darker than the plate.
JOINT = (.18, .19, .20)  # The backing that shows in the plates' joints.
DARK = (.16, .17, .18)
GEAR = (.25, .26, .27)  # Running gear and jet steel, under the hull's shadow.
STEEL_GREY = (.52, .54, .54)
PALE = (.80, .80, .76)
GROOVE = 3.0  # How deep a module's vertical edge is bevelled where it meets the next hex's (BayKit joints).
SEAM = 9.0  # How far in from a module's walls the glacis under its roof reaches the deck.
ROUND = 6.0  # A chamfered corner's facet piece, stretched to each facet.
PLANAR = {PLATE: 12.0}
MILITARY = k.DATA/'models/board/scenery/military'
EXHAUST = (1.0, .55, .22)  # A thruster's flame, lit day and night.
DOWNWASH = (.62, .84, 1.0)  # The lift fan's glow.


# -- Hull ---------------------------------------------------------------------------------------------

# A storey's armour seen end-on, (y, z), y out from the wall's line negative. The storeys between stand flush; the
# lowest stands on an undercut belly and a heavy belt; the one under the roof leans back from a short skirt to the deck,
# SEAM in from the wall, a glacis; a one-storey hex's runs from a lower belly and belt straight into its glacis, steep
# enough to stay a wall (BayKit#planar textures a face leaning back more than 45 degrees as a roof).
PROFILES = {
    'base': [(4.0, 0.0), (-3.4, 5.6), (-3.4, 7.4), (-.7, 8.1), (-.7, LEVEL)],
    'floor': [(-.7, 0.0), (-.7, LEVEL)],
    'top': [(-.7, 0.0), (-.7, 1.5), (SEAM, LEVEL)],
    'single': [(4.0, 0.0), (-3.4, 3.4), (-3.4, 4.4), (-.7, 5.0), (SEAM, LEVEL)],
}
BELTS = {'base': (-3.4, 5.6, 7.4), 'single': (-3.4, 3.4, 4.4)}  # A belt's face and its foot and head.
DECK_Z = .3  # The deck over the roof line.


def plate(role):
    """The storey's main plate as a line, (y, z) at its foot and head: what is fitted to it stands out of it."""
    return tuple(PROFILES[role][-2:])


def slab_on(name, key, colour, x0, x1, z0, z1, depth, line, omit='', **flags):
    """A block standing `depth` out of a plate `line` ((y, z) at two heights), from x0 to x1 and heights z0 to z1 on it.
    omit: of its faces b(ottom), t(op), l(eft), r(ight)."""
    (ya, za), (yb, zb) = line
    n = math.hypot(yb-ya, zb-za)
    ny, nz = -(zb-za)/n, (yb-ya)/n
    v = []
    for d in (0, depth):
        for z in (z0, z1):
            y = ya+(yb-ya)*(z-za)/(zb-za)
            v += [(x, y+ny*d, z+nz*d) for x in (x0, x1)]
    faces = {'f': (4, 5, 7, 6), 't': (2, 6, 7, 3), 'b': (0, 1, 5, 4), 'l': (0, 4, 6, 2), 'r': (1, 3, 7, 5)}
    add(name, key, colour, v, [f for k_, f in faces.items() if k_ not in omit], **flags)


def chevrons_on(x, z, line, size=1.8):
    """A hazard chevron plate on a plate."""
    slab_on('chevron', HAZARD, (1, 1, 1), x-size, x+size, z-size*.6, z+size*.6, .12, line, omit='blrt')


def tow_eye(x, belt):
    """A towing shackle on the belt, whose face is `belt` (y, z0, z1)."""
    y, z0, z1 = belt
    cuboid('tow eye', x-1.5, x+1.5, y-1.3, y, z0-.3, z0+.3, MATTE, TRIM, omit='k')
    for a, b in ((x-1.5, x-.9), (x+.9, x+1.5)):
        cuboid('tow eye', a, b, y-1.3, y, z0+.3, z1+.3, MATTE, TRIM, omit='bk')


def joint(rng, role):
    """Where a hex's module ends at the next hex's (BayKit joints), built for a wall's end and mirrored for its start:
    its armour turned GROOVE deep, so neighbouring modules part in a V groove from belly to deck."""
    points = PROFILES[role]
    for (ya, za), (yb, zb) in zip(points, points[1:]):
        add('armour joint', PLATE, OLIVE, [(0, ya, za), (GROOVE, ya+GROOVE, za), (GROOVE, yb+GROOVE, zb), (0, yb, zb)],
            [(0, 1, 2, 3)])


def joint_fill(rng, role):
    """What a joint gains where another storey stands on it (BayKit#fill): a weld bead along its groove's head."""
    y = PROFILES[role][-1][0]-.2
    add('weld bead', MATTE, TRIM, [(0, y, LEVEL-.3), (GROOVE, y+GROOVE, LEVEL-.3), (GROOVE, y+GROOVE, LEVEL), (0, y, LEVEL)],
        [(0, 1, 2, 3)])


def hull_bay(rng, kind, role, length=W):
    """A hull bay of `kind`, `length` long, in a storey of `role` (PROFILES): its armour and what is fitted to it, as on a
    vehicle, not a building: louvres, cooling fins, stowage, spare track links, lamps, pipe runs, a tow point and its
    chevrons; no windows, doors or ladders."""
    L = length
    points = PROFILES[role]
    for (ya, za), (yb, zb) in zip(points, points[1:]):
        add('armour belly' if ya > 0 else 'armour plate', PLATE, OLIVE, [(0, ya, za), (L, ya, za), (L, yb, zb), (0, yb, zb)],
            [(0, 1, 2, 3)])
    line = plate(role)
    lo, hi = line[0][1], line[1][1]
    glacis = role in ('top', 'single')
    belt = BELTS.get(role)
    if belt:
        x, row = 1.5, (belt[1]+belt[2])/2
        while x <= L-1.5+1e-6:
            cuboid('rivet', x-.25, x+.25, belt[0]-.3, belt[0], row-.25, row+.25, MATTE, TRIM, omit='k', detail=True)
            x += 3.0
    if glacis:
        # The glacis' head under the deck's rim, its plates bolted along it.
        x = 1.5
        while x <= L-1.5+1e-6:
            slab_on('rivet', MATTE, TRIM, x-.25, x+.25, hi-1.6, hi-1.1, .3, line, omit='b', detail=True)
            x += 3.0
    # A plate's joint with the next, upright, so the hull reads as plated, not as storeys.
    slab_on('panel seam', MATTE, JOINT, L-.15, L+.15, lo+.5, hi-1.8, .06, line, omit='blrt', detail=True)
    span = hi-lo
    if kind == 'louvre':
        z0, z1 = lo+span*.12, lo+span*.62
        slab_on('louvre frame', MATTE, TRIM, 2.6, L-2.6, z0, z1, .8, line)
        slab_on('louvre', SLATS, h.LOUVRE, 3.3, L-3.3, z0+.7, z1-.7, .84, line, omit='blrt')
    elif kind == 'fins':
        # Cooling fins in the hull's own armour: ribbing, not openings.
        x = 3.6
        while x <= L-3.6+1e-6:
            slab_on('armour fin', PLATE, OLIVE, x-.3, x+.3, lo+span*.18, hi-span*.18, 1.8, line)
            x += 2.4
    elif kind == 'stowage':
        for x0, x1 in ((2.5, 10.8), (13.2, 21.5)):
            z0 = lo+span*.25
            slab_on('stowage bin', MATTE, (.40, .43, .31), x0, x1, z0, z0+4.4, 2.6, line)
            slab_on('stowage lid', MATTE, TRIM, x0-.2, x1+.2, z0+4.4, z0+5.0, 2.8, line, omit='b')
    elif kind == 'lights':
        z0 = lo+span*.35
        for x in (6.5, 17.5):
            slab_on('lamp housing', MATTE, TRIM, x-2.3, x+2.3, z0, z0+3.2, 1.5, line)
            slab_on('headlight', MATTE, PALE, x-1.6, x+1.6, z0+.6, z0+2.6, 1.56, line, omit='blrt', light='night')
    elif kind == 'pipes':
        for z in (lo+span*.4, lo+span*.52):
            slab_on('pipe run', MATTE, (.33, .34, .33), .1, L-.1, z-.45, z+.45, 1.0, line)
        for x in (4.0, 12.0, 20.0):
            z = lo+span*.46
            slab_on('pipe bracket', MATTE, DARK, x-.4, x+.4, z-1.6, z+1.6, 1.25, line, detail=True)
    elif kind in ('tow', 'corner') and belt:
        # A tow point on the belt, hazard chevrons over it: a lowest storey's front, and every corner of its hull.
        for x in ((L/2,) if kind == 'corner' else (L/2-4.5, L/2+4.5)):
            chevrons_on(x, lo+(3.0 if glacis else 2.4), line, size=1.4 if kind == 'corner' else 1.8)
        tow_eye(L/2, belt)
    k.back_wall(L, 0, LEVEL, colour=k.DARK_BACK)


# -- Roof ---------------------------------------------------------------------------------------------

def edge(rng, kind, length=W):
    """The deck's rim, where the storey under the roof ends SEAM in from the wall (its glacis' head): a low coaming,
    and on some lengths a handrail or a marker lamp."""
    L = length
    cuboid('deck coaming', 0, L, SEAM-.3, SEAM+.6, -.4, DECK_Z+.45, MATTE, TRIM, omit='bk')
    if kind == 'rail':
        h.rail('edge rail', (0, SEAM+1.4, DECK_Z), (L, SEAM+1.4, DECK_Z), height=3.0, spacing=6)
    elif kind == 'lamp':
        cuboid('marker lamp', 11.2, 12.8, SEAM-.5, SEAM+.3, DECK_Z+.45, DECK_Z+1.1, MATTE, PALE, light='night')


def roof_seam(rng):
    """The deck across a joint between modules: a strip of deck, a weld bead along the joint, strap halves across it."""
    add('deck seam', DECK, (1, 1, 1), [(0, 0, DECK_Z-.02), (W, 0, DECK_Z-.02), (W, SEAM, DECK_Z-.02), (0, SEAM, DECK_Z-.02)],
        [(0, 1, 2, 3)])
    cuboid('weld bead', 0, W, 0, .35, DECK_Z-.02, DECK_Z+.18, MATTE, TRIM, omit='b', detail=True)
    for x in (5.0, 19.0):
        cuboid('seam strap', x-1.0, x+1.0, 0, 3.4, DECK_Z-.02, DECK_Z+.35, MATTE, TRIM, omit='bk')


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


def block(name, key, colour, cx, cy, z0, z1, half_x, half_y, angle=0.0, omit='', **flags):
    """A box half_x by half_y about (cx, cy), turned `angle` radians, from z0 to z1 (faces as cuboid's)."""
    c, s = math.cos(angle), math.sin(angle)
    corners = [(cx+c*x-s*y, cy+s*x+c*y) for x, y in ((-half_x, -half_y), (half_x, -half_y), (half_x, half_y), (-half_x, half_y))]
    v = [(x, y, z) for z in (z0, z1) for x, y in corners]
    faces = {'b': (3, 2, 1, 0), 't': (4, 5, 6, 7), 'f': (0, 1, 5, 4), 'r': (1, 2, 6, 5), 'k': (2, 3, 7, 6), 'l': (3, 0, 4, 7)}
    add(name, key, colour, v, [f for k_, f in faces.items() if k_ not in omit], **flags)


def mast(rng):
    """A telescopic sensor mast: its hinge block, three tube sections and their collars, an optics head under a flat
    radar panel."""
    block('mast hinge', MATTE, TRIM, 0, 0, 0, 1.6, 2.0, 1.5, omit='b')
    for z0, z1, r in ((1.6, 9.0, .8), (9.0, 15.0, .6), (15.0, 19.0, .45)):
        frustum('mast tube', 0, 0, z0, z1, r, r, MATTE, STEEL_GREY, sides=8)
        frustum('mast collar', 0, 0, z1-.5, z1, r+.25, r+.25, MATTE, TRIM, sides=8, detail=True)
    block('sensor head', MATTE, (.36, .38, .34), 0, 0, 19.0, 20.8, 1.3, 1.0)
    block('sensor optics', h.DARK_GLASS, (.20, .26, .28), 0, -1.02, 19.5, 20.3, .8, .04, omit='bk')
    block('radar neck', MATTE, DARK, 0, 0, 20.8, 21.4, .3, .3, omit='bt')
    block('radar panel', MATTE, PALE, 0, 0, 21.4, 23.6, 3.2, .25)


def cupola(rng):
    """A commander's cupola: a low faceted armour ring leaning in, periscope heads round its rim, a domed round hatch
    on its hinge block."""
    frustum('armour cupola', 0, 0, 0, 2.6, 4.4, 3.5, PLATE, OLIVE, sides=8, cap=False, start=math.pi/8)
    add('cupola rim', MATTE, TRIM, ring(0, 0, 2.6, 3.5, 8, math.pi/8), [tuple(range(8))])
    for i in range(6):
        a = math.pi/6+i*math.tau/6
        block('periscope', MATTE, DARK, 2.9*math.cos(a), 2.9*math.sin(a), 2.6, 3.4, .45, .9, a, omit='b')
    frustum('armour hatch', 0, 0, 2.6, 3.0, 2.0, 1.7, PLATE, OLIVE, sides=12)
    frustum('armour hatch', 0, 0, 3.0, 3.3, 1.7, 1.0, PLATE, OLIVE, sides=12)
    block('hatch hinge', MATTE, DARK, -2.1, 0, 2.6, 3.3, .4, 1.2, omit='b')


def roof_hatch(rng):
    """A flush round armoured hatch: its coaming, its domed lid, the hinge block and a grab handle."""
    frustum('hatch coaming', 0, 0, 0, .5, 3.0, 2.8, MATTE, TRIM, sides=14)
    frustum('armour hatch lid', 0, 0, .5, .9, 2.6, 2.2, PLATE, OLIVE, sides=14)
    block('hatch hinge', MATTE, DARK, 0, 2.7, .3, 1.1, 1.3, .5, omit='b')
    block('hatch handle', MATTE, DARK, 0, -1.1, .9, 1.25, .8, .15, omit='b', detail=True)


def engine_deck(rng):
    """An engine deck: armoured louvre plates leaning over the cooling grille in a bolted frame."""
    cuboid('engine deck frame', -4.4, 4.4, -2.9, 2.9, 0, .6, MATTE, TRIM, omit='b')
    add('deck grille', SLATS, h.LOUVRE, [(-4.0, -2.5, .62), (4.0, -2.5, .62), (4.0, 2.5, .62), (-4.0, 2.5, .62)], [(0, 1, 2, 3)])
    for i in range(4):
        x0 = -3.9+i*1.95
        add('armour louvre', PLATE, OLIVE, [(x0, 2.5, .65), (x0, -2.5, .65), (x0+1.6, -2.5, 1.35), (x0+1.6, 2.5, 1.35)], [(0, 1, 2, 3)])
        add('armour louvre', PLATE, OLIVE, [(x0+1.6, -2.5, .65), (x0+1.6, 2.5, .65), (x0+1.6, 2.5, 1.35), (x0+1.6, -2.5, 1.35)],
            [(0, 1, 2, 3)])
    for x in (-4.2, 4.2):
        for y in (-2.7, 0.0, 2.7):
            cuboid('deck bolt', x-.2, x+.2, y-.2, y+.2, .6, .85, MATTE, DARK, omit='b', detail=True)


def exhausts(rng):
    """The engine's exhaust: a sloped armour cowl, two short stacks leaning aft with their rain caps, soot behind."""
    add('armour exhaust cowl', PLATE, OLIVE, [(-3.0, -1.8, 0), (3.0, -1.8, 0), (3.0, -.6, 2.4), (-3.0, -.6, 2.4)], [(0, 1, 2, 3)])
    add('armour exhaust cowl', PLATE, OLIVE, [(-3.0, -.6, 2.4), (3.0, -.6, 2.4), (3.0, 1.8, 2.4), (-3.0, 1.8, 2.4)], [(0, 1, 2, 3)])
    add('armour exhaust cowl', PLATE, OLIVE, [(3.0, 1.8, 0), (-3.0, 1.8, 0), (-3.0, 1.8, 2.4), (3.0, 1.8, 2.4)], [(0, 1, 2, 3)])
    for x in (-3.0, 3.0):
        side = [(x, -1.8, 0), (x, 1.8, 0), (x, 1.8, 2.4), (x, -.6, 2.4)]
        add('armour exhaust cowl', PLATE, OLIVE, side if x > 0 else side[::-1], [(0, 1, 2, 3)])
    for x in (-1.5, 1.5):
        strut('exhaust stack', (x, .6, 2.0), (x, 1.6, 4.6), .55, MATTE, (.33, .32, .30), sides=8)
        block('exhaust cap', MATTE, (.20, .19, .18), x, 1.8, 4.9, 5.1, .75, .75, omit='', detail=True)
    add('soot', MATTE, (.08, .08, .08), [(-3.2, 1.8, .02), (3.2, 1.8, .02), (3.6, 4.6, .02), (-3.6, 4.6, .02)], [(0, 1, 2, 3)])


def sensor(rng):
    """An armoured sensor ball: its faceted mount and the ball, a dark optics window facing forward."""
    frustum('armour sensor mount', 0, 0, 0, 1.4, 3.0, 2.4, PLATE, OLIVE, sides=8, start=math.pi/8)
    rings = [(1.4, 1.2), (1.9, 2.0), (2.7, 2.3), (3.5, 2.0), (4.0, 1.2), (4.2, 0)]
    for (za, ra), (zb, rb) in zip(rings, rings[1:]):
        frustum('sensor ball', 0, 0, za, zb, ra, rb, MATTE, (.40, .42, .38), sides=12, cap=False)
    block('sensor window', h.DARK_GLASS, (.20, .26, .28), 0, -2.25, 2.3, 3.1, .9, .06, omit='bk')


def ventilators(rng):
    """Air intakes: an armoured intake box, its mesh facing aft, and two mushroom ventilator heads."""
    block('armour intake', PLATE, OLIVE, -1.4, 0, 0, 2.4, 2.4, 2.2, omit='b')
    add('intake mesh', SLATS, h.LOUVRE, [(-3.0, 2.22, .4), (.2, 2.22, .4), (.2, 2.22, 2.0), (-3.0, 2.22, 2.0)], [(3, 2, 1, 0)])
    for y in (-1.3, 1.3):
        frustum('ventilator stem', 2.6, y, 0, 1.3, .55, .55, MATTE, TRIM, sides=8, cap=False)
        frustum('ventilator head', 2.6, y, 1.3, 1.7, 1.3, 1.3, MATTE, TRIM, sides=10, cap=False)
        frustum('ventilator head', 2.6, y, 1.7, 2.2, 1.3, .7, MATTE, TRIM, sides=10)


def searchlight(rng):
    """An armoured searchlight: its pedestal, the yoke and the lamp drum between it, an armoured shutter over the lens."""
    round_prism('searchlight pedestal', 0, 0, 0, 1.8, 1.2, MATTE, TRIM, 8)
    for x in (-1.9, 1.9):
        block('searchlight yoke', MATTE, TRIM, x, 0, 1.8, 4.6, .25, .7, omit='b')
    strut('searchlight drum', (0, 1.4, 3.6), (0, -1.6, 3.6), 1.6, MATTE, (.36, .38, .34), sides=12)
    add('searchlight lens', MATTE, PALE, [(-1.3, -1.62, 2.6), (1.3, -1.62, 2.6), (1.3, -1.62, 4.6), (-1.3, -1.62, 4.6)], [(0, 1, 2, 3)],
        light='night')
    block('searchlight shutter', MATTE, DARK, 0, -1.4, 4.7, 5.0, 1.6, .9, omit='b', detail=True)


def aerial(rng):
    """Two whip antennas on spring mounts on their armoured base."""
    block('antenna base', MATTE, TRIM, 0, 0, 0, 1.2, 1.8, 1.0, omit='b')
    for x in (-1.0, 1.0):
        frustum('antenna spring', x, 0, 1.2, 2.4, .35, .3, MATTE, DARK, sides=6)
        strut('aerial', (x, 0, 2.4), (x*1.6, 0, 16.0), .1, MATTE, DARK)


# A storey's bays by role: the lowest storey's and a one-storey hex's carry their tow point where a building's door
# would stand; the storeys between plain plating, fins and pipe runs; the glacis under the roof a big louvre now and then.
BAYS = {'base': ('plain', 'lights', 'stowage', 'pipes', 'tow'), 'floor': ('plain', 'fins', 'pipes'),
        'top': ('plain', 'louvre'), 'single': ('plain', 'louvre', 'tow')}
PIECE_PREFIX = {'base': 'base-', 'floor': '', 'top': 'top-', 'single': 'single-'}


def role_pieces(role):
    """A storey role's bays, joints (and their fills) and rounded corners' facets."""
    prefix, pieces = PIECE_PREFIX[role], {}
    for kind in BAYS[role]:
        pieces[prefix+kind] = lambda rng, kind=kind: hull_bay(rng, kind, role)
    end, fill = (lambda rng: joint(rng, role)), (lambda rng: joint_fill(rng, role))
    pieces[prefix+'joint-end'] = end
    pieces[prefix+'joint-start'] = k.mirrored(end, GROOVE)
    pieces[prefix+'joint-end-fill'] = fill
    pieces[prefix+'joint-start-fill'] = k.mirrored(fill, GROOVE)
    pieces['corner'+('-'+role if prefix else '')] = lambda rng: hull_bay(rng, 'corner', role, ROUND)
    return pieces


PIECES = {**{name: piece for role in PROFILES for name, piece in role_pieces(role).items()},
          **{'edge-'+name: (lambda rng, name=name: edge(rng, name)) for name in ('plain', 'rail', 'lamp')},
          'edge-corner': lambda rng: edge(rng, 'plain', ROUND), 'roof-seam': roof_seam,
          'cupola': cupola, 'hatch': roof_hatch, 'engine-deck': engine_deck, 'exhausts': exhausts, 'mast': mast, 'sensor': sensor,
          'ventilators': ventilators, 'searchlight': searchlight, 'aerial': aerial}
# Kept off the hex's middle (about 9 units round it), where an armed hex stands its turret, and near enough to it to stay
# on the deck of a hex whose sides are mostly open (the glacis takes SEAM of it).
FITTINGS = [
    {'cupola': [[-7, 5.5, 0]], 'engine-deck': [[6.5, -6, 30]]},
    {'mast': [[7, 5.5, 0]], 'hatch': [[-7, -5.5, 0]]},
    {'engine-deck': [[-6.5, -6, 30]], 'exhausts': [[7, 5.5, 0]]},
    {'sensor': [[-7, 5.5, 0]], 'aerial': [[8, -5, 0]], 'hatch': [[1.5, -9, 0]]},
    {'ventilators': [[7, 6, 0]], 'searchlight': [[-7, -5.5, 0]]},
    {'cupola': [[7, -5.5, 0]], 'aerial': [[-8, 5, 0]]},
]


def storey(bays, role):
    """A storey's run of `role`: its bays, its corners' facets, its module's joints GROOVE long (a ground storey's tow
    point among them, where a building's door would be)."""
    prefix = PIECE_PREFIX[role]
    result = k.run([prefix+bay for bay in bays], PLANAR, prefix+'tow' if 'tow' in BAYS[role] else None,
                   'corner'+('-'+role if prefix else ''), prefix+'joint' if prefix else 'joint')
    result['joints']['length'] = GROOVE
    return result


DECK_RUN = k.run(['edge-plain', 'edge-plain', 'edge-rail', 'edge-plain', 'edge-lamp'], PLANAR, round_piece='edge-corner',
                 seam='roof-seam')
DECK_RUN['seam']['deck'] = True  # A flat strip of deck: it stops where the deck does at a wall (BayKit.Stretch#deck).
ROOFS = {'deck': {'material': DECK, 'repeat': 12.0, 'inset': SEAM, 'heights': [DECK_Z], 'runs': [DECK_RUN]}}
VARIANT = {
    'name': 'default', 'roof': 'deck', 'lone': k.LONE, 'bandEnd': 1.75, 'varyBays': True,
    'cornerRadius': ROUND, 'cornerSegments': 1,
    'floors': {'material': MATTE, 'repeat': 12.0, 'inset': 4.5, 'heights': [0.05]},
    'fittings': FITTINGS,
    'base': [storey(['plain', 'lights', 'plain', 'stowage', 'plain'], 'base'),
             storey(['stowage', 'plain', 'pipes', 'plain'], 'base')],
    'floor': [storey(['plain', 'fins', 'plain', 'plain', 'pipes'], 'floor'),
              storey(['plain', 'plain', 'plain', 'fins'], 'floor')],
    'top': [storey(['plain', 'plain', 'louvre', 'plain', 'plain'], 'top'),
            storey(['plain', 'louvre', 'plain', 'plain'], 'top')],
    'single': [storey(['plain', 'louvre', 'plain', 'plain'], 'single'),
               storey(['plain', 'plain', 'louvre', 'plain'], 'single')],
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
