# Building kits

An asset `buildings/<family>/<name>` names its file here. A building without a look draws the standard kit of its
class and weight (`TilesetScenery.genericBuilding`), a fuel tank `fuel_tanks/fuel_tank_<weight>`
(`TilesetScenery.genericFuelTank`).

| Folder | Holds | Built by (`tools/buildings/`) |
| --- | --- | --- |
| `standard/` | `<class>-<weight>.json` and `<class>-<weight>-pieces.glb`: classes `building` and `hangar` (a fortress-class building draws its weight's `building` kit: the class is a rule, not a look); weights `civilian`, `light`, `medium`, `heavy`, `hard`, `castle-brian`. `gun-emplacement-<weight>.glb`: modelled kits, one hex and one level, their deck the roof's lowest surface, in the materials and tints of the wall of their weight; their core walls take the building colour and are closed from inside | see [Kits](#kits); the gun emplacements are modelled in Blender |
| `civic/`, `utopia/`, `frontier/`, `imperial/`, `heritage/`, `lunar_habitat/` | a look's kit, `<look>.json` and `<look>-pieces.glb` | see [Kits](#kits) |
| `fuel_tanks/` | `fuel_tank_<weight>.glb`, modelled connected kits, three levels of detail | `fuel_tanks.py [weight ...]` |
| `mobile/` | `mobile-structure.json` and its pieces GLB: the body of every mobile structure, whatever its type and class (`BoardFeatures#mobile`). Each hex is a module: joints, seams and chamfered corners. What it moves on is a board object under each hex, turned to its facing: `board/scenery/military/mobile-tracks` (tracked, its two undercarriage levels) and `mobile-jets` (VTOL in flight, one level). A vessel has none | `mobile_structures.py` |
| `walls/` | wall kits by weight | `walls/README.md` |
| `authored/`, `debug/` | fixed models with `building_volumes` helpers; `debug/debug-authored.glb` is a two-hex demo (a two-level wing and a four-level tower) | `README-authored.md`, `debug_authored.py` |
| `fittings/` | `aviation-light.glb` | `aviation_light.py` |
| `multihex/` | `lunar-equipment.glb` | `lunar_equipment.py` |

There are two kinds of kit: **modelled** (every module a mesh in one GLB) and **generated** (a JSON spec that lays
pieces of a pieces GLB along the footprint's walls). Both are connected kits.

## Modelled kits

- One building a file: a group `<name>-lod0` and, normally, `<name>-lod1` (a `-lod2` is used when present). A kit
  under 200 triangles needs only `lod0`.
- Each group holds mesh nodes ending in `-base#`, `-floor#` and `-roof#`, at least one of each, numbered from 0 (gaps
  allowed), the same roles in every level of detail. Optional `-top#` modules are the storey under the roof.
- A building N levels tall draws one base, N-1 floors and one roof, each chosen by placement; with `top` modules, one
  replaces the highest floor of a building two or more levels tall. Changing the height keeps the storeys below.
- Base and floor modules are exactly 18 units high, Z up. All modules and levels of detail share one XY origin; a
  module's saved Z is ignored: it stands on its lowest point.
- Enterable buildings have hollow walls. Interior floors are generated from the roof's outline cut by the closed
  mid-storey walls, so keep notches and courtyards in those surfaces.
- Names are checked on load: Blender's `.001` suffixes and unknown tags are errors.

## Connections

Buildings and fuel tanks connect across the hexsides their exits name; a lower neighbour ends the connection at its
top. A kit that changes shape with its connections tags its nodes after the module:
`<name>-lod0-<module>[-<tag>[-<tag>]]`, each tag `link-<dir>` or `end-<dir>`, `dir` one of `n`, `ne`, `se`, `s`, `sw`,
`nw` (for example `pier-lod0-floor0-link-n`).

- A node without tags always draws. `link-<dir>` draws where the hex connects that way, `end-<dir>` where it does
  not; both tags of a two-tag node must hold.
- A node tagged for all six directions is a whole-hex piece: it stands alone, in place of its module's other pieces,
  for exactly those connections.
- A corner roof node with two `end-` tags may have a `-bend` twin, drawn where the hex connects only across the two
  hexsides opposite it, so a roof's plating can mitre along a 60-degree bend.
- A piece stacks through the levels where its tags hold: a base on the ground (a floor where it starts higher), then
  its own roof where it stops.
- A symmetric kit tags `n` only (one-tag pieces) or `n` and `ne` (corner pieces, in all four link/end states); the
  runtime turns them in 60-degree steps. Any other kit tags all six directions for every piece.
- Every variant of a module type and every level of detail has the same tagged pieces. A type may have none.
- The hex is 72 across its flats and 83.125 across its corners (Blender: X east, Y north, Z up, one unit a board
  unit). A one-tag `link` piece ends on its edge line, within one unit.

An isolated building can pivot about Z in the editor; any connection disables that. A core-only authored GLB switches
to the standard kit of its class and weight when connected.

## Footprints

A building kit has two footprints, chosen per connected building (editor: Footprint; hex appearance `footprint`):

- **Angled** (default): a linked hexside opens from corner to corner; an unlinked one closes with two walls meeting two
  thirds of the way to its midpoint. A lone hex and a hex with one link are whole-hex pieces.
- **Square** (generated kits only): a hex's core, the rectangle between its north and south hexsides as wide as a
  hexside, always stands; the cell beside each slanted hexside fills where the hex connects that way.

An isolated generated kit is a compact square (Square) or an inset hex (Angled), its details inside the hex; the
editor's padding shrinks it further.

## Generated kits

One JSON spec per pieces GLB (`GeneratedKit`). A field the style does not know is an error on load. Heritage, shortened:

```json
{
  "style": "bays",
  "pieces": "heritage-pieces.glb",
  "shared": {"bay": 12.0, "sidewalk": {"width": 4.0}},
  "roofs": {
    "mansard": {"material": "structures/heritage/slate", "runs": [{"bays": ["mansard"], "far": {"bays": ["mansard-far"]}}]},
    "parapet": {"material": "structures/heritage/slate", "runs": [{"bays": ["parapet"]}]},
    "vault": {"material": "structures/heritage/copper", "vault": {"shape": "bow", "rise": 9.0}, "runs": [{"bays": ["cornice"]}]}
  },
  "variants": [
    {"name": "habitat", "roof": "mansard", "base": [{"bays": ["shop"], "entrance": "porch"}], "floor": [{"bays": ["sash"]}]},
    {"name": "hangar", "class": "hangar", "roof": "parapet", "vaulted": "vault", "base": [{"bays": ["hall"]}], "floor": [{"bays": ["hall"]}]}
  ]
}
```

| Field | Meaning |
| --- | --- |
| `style` | `bays` (`BayKit`) or `habitat` (`HabitatKit`) |
| `pieces` | the pieces GLB beside the file |
| `variants` | the kit's named looks, the first the default. Editor: Variant; stored as the appearance's `kitVariant`; an unknown name draws the first |
| `shared` | written like a variant and lying under every variant: objects merge key by key, other values replace. A role's object (`base`, `floor`, `top`) lies under each of that role's runs |
| `roofs` | the kit's roofs by name |
| variant `roof`, `vaulted` | the roof it draws, and its other one for a hangar-class building (see [Vaults](#vaults)) |
| variant `class` | `hangar` or `gun-emplacement`: the variant a building of that class draws where its author chose none. Standard kits need none |

Colours are `tint`s written `#rrggbb` (sRGB). A surface is a board `material` with its `repeat` (units a repeat),
textured from the board position, so floors run on across pieces without a seam. A flat roof's texture follows the
building as a real roof's courses do: each wing along its run, turning in valleys and hips at bends, and on the board's
axes only at corners inside a wider building.

### `bays` variants

| Field | Meaning |
| --- | --- |
| `base`, `floor`, `top` | the storeys by role, each a list of runs the game picks among by placement: the ground storey, those above, and the storey under the roof of a building two or more levels tall |
| `lone`, `bandEnd` | the Angled lone hex's outline (counter-clockwise from its front) and the end of a one-link band |
| `floors` | the interior slab: `material`, `repeat`, `inset` off the walls, `heights` per level of detail |
| `sidewalk` | `width`, `kerb` along the ground storey |
| `varyBays` | lay a bay fewer or more by the wall's place where both stretch between 0.7 and 1.5 |
| `cornerRadius`, `cornerSegments` | round convex corners into facets, each laid with the run's `round` stretch |
| `wallInsets` | per level of detail, where facade skins sit behind the wall line (default 0) |
| `largeDoor` | see [Large doors](#large-doors) |
| `hull` | its far level is a closed outer hull ([Far level](#far-level)): past the near level no roof body is laid |

A roof has the slab fields of `floors`, its own `runs`, and optionally `underlay` (a surface just under a glass roof),
`fittings`, `aviationLights` and `vault`.

| Run field | Meaning |
| --- | --- |
| `bays`, `bay` | the pieces laid (several: chosen by the wall's place) and a bay's length; whole bays, the nearest count, stretched to fit each side of the outline |
| `margin`, `ends` | room kept at each end of a wall, and the stretch (`piece`, `length`) that fills it. A wall too short for a bay is laid with `ends` alone |
| `under` | one stretch along the whole wall |
| `planar` | materials textured along the wall's line (units a repeat) |
| `entrance` | the ground storey's piece in a hub face's first bay and beside the middle of a whole hex's front |
| `solid` | a windowless piece of the same width for bays blocked by a slope. Without one the kit generates a plain wall panel. |
| `round`, `shallow` | the stretch at a rounded corner, and the one used where the walls turn less than 75 degrees |
| `joints` | for a kit of modules, one per hex's storey: `start` and `end` pieces (`length`) where a wall ends its module |
| `seam` | a roof run's stretch along each joint |
| `far` | the whole run the second level of detail lays; without one, every level lays the same |

Walls are split where they cross a corner piece's cut, each end a cut, joint, mitred corner, round or open end; bands
along a wall (sidewalk, skirt, parapet, eave) are mitred where it turns. A roof closes above lower neighbours
(`-closed-N`); where its edge meets the next hex at an inside corner it is mitred, meets in a valley (`-valley`) or
runs into the taller wall (`-wall`). A storey carries a sill (`-sill`) over a hex corner it turns only where it
closes links.

Roof `fittings` are a list of layouts, one drawn per hex by its place: each names pieces and where they stand
(`{"chimney": [[x, y], [x, y, turn in degrees]]}`; `{}` a bare roof); `{"square": [...], "angled": [...]}` where the
footprints differ. A kit without fittings or a vault has its Angled corner pieces built once and turned.

### `habitat` variants

`name`; board `materials` by role (`wall`, `roof`, `pier`, `concrete`); `cornerRadius` and `cornerSegments`; the roof:
a `parapet` (`height`, `width`), an `eave` (the rounded edge: `radius` and `segments` per level of detail) or a
`vault`; `skirt`; `piers`, their roof `tops` and `footings` (a `joint` and a `corner` piece each); the Angled `lone`
hex and single link band; the `storeys` above the ground (`windows` lit or dim, `shift`); `fittings` per
footprint; and `hull`, as a bays kit's: its far level is a closed outer hull, with no wall or roof body (but under a
parapet), its near level alone enterable. In the pieces GLB a pier stands on its storey's floor at the wall line and is
stretched to the storey; a pier top likewise on the roof; a footing, hatch or vent stands as modelled. The lunar
habitat's round fittings are eight-sided prisms round the near ones at its far level (`lunar_habitat_far.py` writes
them into the pieces GLB's `lod1`).

### Vaults

A roof's `vault` spans its hall in place of the flat slab: a hexside wide, rising `rise` (at most 9, half a level) in
the `shape` of a `gable`, `bow`, `arch` or `plates`, in `segments` facets a side per level of detail.

- A Square hex's vault runs north to south along its column; columns side by side meet in level valleys. An Angled
  hex's runs out along each link: two links meet in a valley, unlinked sides are hipped. Three mutually linked hexes
  of one height keep the crown's height at their shared corner (`-crown`). A lone hex's runs north to south.
- Walls under it are filled up to it in the `gable` surface (`material`, which may carry `#paint`, `repeat`, `tint`),
  with a `verge` high band of the `trim` surface; ribs of the trim cross it every `ribPitch` (`ribWidth`,
  `ribHeight`, 0: none). The four standard hangars' ribs and verge are pale and their gutter takes the roof's colour: dark ones read as rows
  of dark pixels along the roof at a far zoom.
- A variant's `vaulted` roof is drawn for a hangar-class building unless its author chooses the flat one
  (`building.appearance.roof`: `vaulted` or `flat`; editor: Roof). Other classes keep the variant's `roof`.

### Pieces GLB

- Each level of detail is a root `<name>-pieces-lod<n>` holding nodes `<piece>-lod<n>`. A node's position only lays
  the pieces out; its rotation and scale apply.
- A piece's x runs along its wall, left to right seen from outside; its facade faces -y, the wall line at y 0; z up
  from its storey's floor. Board units.
- Materials are named as board materials with their finish (`#paint`, `#emission-...`, `#night`, `#emission-off`);
  each finish draws as its own material. Vertex colours are linear shades.
- A cutout (alpha mode MASK) stays alpha tested. Glass on a blending board material is BLEND: drawn blended, casting
  no sun shadow.

### Far level

The bays kits but the placeholders (the [Kits](#kits) whose far level `far_levels.py` builds, after the script that builds
the kit) draw a closed outer hull from 80 pixels down (`TreeLod.PROPS`), their pieces GLB's `lod1`, and say so with `hull`
in the kit's `shared`; no run of theirs has a `far` of its own:

- Each wall piece (a bay, an entrance, an end, a module's joint, a rounded corner's facet) is one face on its storey's
  face: the median of its pieces' own outermost planes, so a porch or a canopy in one bay is drawn on the face; sloped
  where the storey leans out 1 or more over its height (a battered plinth). Storeys sharing a piece share one face. A
  storey standing out from the one on it by 0.5 or more closes its top with a ledge; less, and the one on it stands on its
  face. A ledge over a strip the near piece leaves hollow takes its storey face's colour, column by column; a roof edge strip whose view meets nothing (a hangar's step outside its gutter, where the near piece has nothing) is left out. A face more than 3 out of its wall line has the same face on the wall line behind it, which closes what shows
  where it meets the next hex's at a corner they turn round. Shapes follow a piece's solid surfaces: its cutouts (a
  planter's shrubs) are drawn on them.
- A roof's edge pieces (those of roofs sharing one together) take one profile round their section: the convex hull of the
  middle depth of the rows their bays cover half of, at most three faces (an eave's fascia and slope, a mansard's slope),
  then a face towards the roof, and a lid under it at the storey's top, which closes its section where the kit cuts the
  piece. Where it stands back from the storey under it, a step out closes that storey's top. A seam takes its own.
- What stands 1.5 or more out of a piece's far face, 9 or more high and filling half its bounds there (a turret, a
  spire), is a loft of up to three octagonal frusta, each side as close as encloses it; a rounded corner's piece is
  shaped as the kit stretches it along its facet. A roof fitting is one box where its mesh fills 60% of the box from
  above and the front, else a loft of up to two (a mast on a hut, a tree), or its near mesh where that is fewer
  triangles. A joint's fill keeps its near mesh. No wall thickness, no reveals, frames, sills or mullions.
- Past the near level a `hull` kit lays no roof body (`BayKit`).
- A wall piece whose lit glass lies 2 or more behind its far face (between fins, in deep reveals) and that has at most
  120 triangles keeps its near mesh at the far level.
- A wall or roof edge piece's lit panes (each flat part of a material that glows: a lit window, a sign; on a facade lit
  by its emission map, each lit window of it) within 8 of its far surface stand just outside it as geometry in their own
  near material, drawn in to what the iso camera sees of them past the near piece (15, 45 and 75 degrees aside): a lit
  window keeps its colour, brightness and edge, but does not hide behind fins or a grille as the view turns. A pane
  three-quarters hidden head on (behind a column or a grille) or deeper has none. A kit's panes grow towards their
  windows' full size, or shrink, by its `PANE_GROW` (`building-light` 0.65, `building-civilian` -0.4), so the far level
  lights as many window pixels as the near at the switch.
- Where the near's lit glass is under about 1.5 pixels wide at the switch (slits behind bars), its lit pixels are
  sub-pixel noise: which windows light depends on where they fall between pixel centres, and changes on a half-pixel
  pan. A far level is then matched to the supersampled near (rendered at 4 times the size and box-averaged down) by lit
  energy, not to one frame's lit pixels. Such a kit (`ATLAS_GLOW`: `fortress-light`, now the light building's variant `battlements`, whose slits show their
  glass between bars) has no panes: its glass glows in the far atlas as the far faces' own texels (filtered by the atlas's
  mips, so steady on a pan, and no triangles), times the kit's share, in the supersampled near's lit colour, and falls
  with the view as the near's slits do: the far material's `metadata/mmEmissionView = "scale offset"` multiplies its
  emission by clamp(scale (N.V - offset), 0, 1); share and pair are fitted to the supersampled near's lit energy at a
  hex's six rotations (`ATLAS_GLOW`); a material without the metadata glows as before.
- The far level's scene objects stay resident beside the near's, so the switch is instant: on the 48x48 city the live
  heap after load is 0.67-0.70 GB with these far levels, 0.63-0.66 GB with the kits before them (far levels for the six
  building kits only): 37-42 MB more (2026-11-19).
- Roof pieces a kit keeps at their near meshes (`NEAR_ROOF`): the roof fittings for `civic`; the roof fittings and every
  roof edge piece (planting, railings, eaves, dormers) for `utopia`, `frontier`, `imperial` and `heritage`.
- Every far face samples the kit's far atlas, the board material `structures/buildings/<kit>-far` (512 pixels, 2 a
  unit). It holds what the near piece shows through the face from the iso camera's height, head on: albedo dimmed by
  the sky the piece hides, times the kit's measured gain (`TONE`) and sharpened (an unsharp mask), the near `#paint`
  surfaces as a paint mask (`mmPaintMask`; its mip levels keep the painted share of their luminance), roughness,
  metallic and normals; no glow (a wall's or roof edge's light is its panes'). The game samples it with anisotropic
  filtering (`ModelTextures`).
- A piece no variant lays has no far node. `aviation-light.glb`'s far level is its lamp alone.

## Kits

A kit's variants and roofs are those its JSON lists.

| Kit | Style | Built by |
| --- | --- | --- |
| `standard/building-light` | bays | hand-made art (`art/building_light_00.glb`); its far level `far_levels.py`. Its variant `battlements` is the former light fortress kit (`art/fortress_light_a_52.glb`, pieces `battlements-<piece>`, far material `fortress-light-far`), merged into the file on 2026-12-11: `far_levels.py` still names it `fortress-light` and does not bake a variant of a file, so its far level is not regenerated by that tool |
| the other `standard/building-<weight>` | bays | `standard_buildings.py`; medium, heavy and hardened from `art/building_<weight>-proposal.glb`; their far level `far_levels.py` |
| `standard/hangar-light`, `-medium`, `-heavy`, `-hard` | bays | `hangar_kits.py`, from `art/hangar_<weight>_a-proposal.glb`; their far level `far_levels.py` |
| `standard/hangar-civilian`, `-castle-brian` | bays | `hangar_civilian_castle_brian.py`, its pieces modelled from Blender option prototypes; their far level `far_levels.py` |
| `civic/civic`, `utopia/utopia`, `frontier/frontier` | bays | `theme_kits.py`; their far level `far_levels.py` |
| `imperial/imperial` | bays | `imperial_kit.py`; its far level `far_levels.py` |
| `heritage/heritage` | bays | `heritage_kit.py`; its far level `far_levels.py` |
| `lunar_habitat/lunar_habitat` | habitat | the JSON alone; its pieces GLB's far round fittings `lunar_habitat_far.py` |
| `mobile/mobile-structure` | bays | `mobile_structures.py`; no far hull yet |

Every surface is a board material (Material Maker projects in `tools/materials/structures/`).

## Tint and lights

- A building's tint is colour slot 0 of its appearance; it multiplies only materials marked `mmBuildingPaint`. A mixed
  atlas's `.tres` sets `metadata/mmPaintMask` to protect its unpainted regions. Connected hexes share the tint.
- `.board2` stores rotation, tint, footprint and kit variant under `components.building.appearance`.
- A window `.tres` carries `metadata/mmEmission = "night"`; a model's material overrides it with `mmEmission`
  (`always`, `night`, `off`, `blink`). Mixed wall and window atlases emit only through their window mask.
- `"aviationLights": true` (a bays roof, a habitat variant) stands `fittings/aviation-light.glb` on every outer corner
  of a roof 7 levels high or more (`ConnectedKit.LIT_LEVELS`), each roof twin's lights a node of their own
  (`<twin>-aol`).
- A unit on a generated kit's roof stands on the roof's own surface (parts keyed `<material>#deck`), up to half a
  level over the roof's game height; parapets, fittings and lights never raise it.

## Large doors

A building hex may have a large door on any hexside its building does not continue across
(`building.appearance.doors`: a height in levels by direction, `{"n": 3, "se": 2}`; `doorLinks`: each linked door's
group, `{"n": 1, "ne": 1}`). Only generated kits draw them (`KitDoors`); rules and the 2D views ignore them. A
hangar-class building has no interior floors by default.

- A door stands in the longest straight stretch of wall within its sixth of the hex, with up to 12.5 of wall beside
  it. Linked doors side by side along a straight wall are one wide door with jambs only at its ends.
- The hex's pieces are cut open from the ground to the door's top level less the `lintel`, through the wall's `depth`
  and 9 out of the wall line.
- A variant's `largeDoor` is its look, every value optional: `leaf` and `frame` surfaces (`material`, `repeat`,
  `tint`, `paint`, `glow`); the frame's `jamb`, `header`, `out` and `depth`; the leaf's `recess`, `panel` height and
  `section` width (joints in the `seam` surface); `lintel`; `margin`; a `stripe` of `stripeHeight`; `windows` (`glass`,
  `width`, `height`, `sill`, `pitch`); a `threshold` reaching `apron` out; and `pieces` standing in for the generated
  frame: `jamb`, `header` (in stretches of `headerLength`) and `crown`.

## Multi-hex buildings and lunar equipment

- `buildings/multihex/dome` and `biodome` are generated over a whole building (`BoardMultiHexBuilding`), with no model
  per hex. Their surfaces are the board materials in `structures/lunar/`.
- `multihex/lunar-equipment.glb` holds their support pieces, one node per piece and level (`<piece>-lod0`,
  `<piece>-lod1`), each on its origin with its front to +Y: `tanks`, `plant`, `airlock` and `pylon`.
- `lunar_equipment.py` also writes the board objects of the editor's Buildings > Rooftop
  (`board/scenery/roofs/`) and Buildings > Colony (`board/scenery/colony/`) sections; wall-mounted ones have their
  back on y = 0.

## Heavy industry

Heavy-industrial hexes are laid out by `BoardIndustrial` from the pieces in `industrial/plant-pieces.glb`: machines
stacked from a base, courses and a top to the hex's height, pipes to neighbouring industrial hexes, no interior floors.
The GLB holds one node per piece and level (`<piece>-lod0` to `-lod2`), each on its origin. Its materials are the
`structures/industrial/plant-*` atlases: `pipes`, `process`, `reactor`, `shafts`, `smelter`, `tower` and `works`.
