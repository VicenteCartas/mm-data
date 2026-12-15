# Marauder

The authoring model uses the MAD-3R as the bare reference. The sloping canopy, twin cooling pods,
toothed shoulders, two stacked forearm covers, reverse knees and split toes belong to the chassis.
All equipment is separate. The game uses the unit record to assemble and pose the result.

## Inspect the result

Run the Blender command below from the mm-data root. Blender 5.2 is the tested version.
Use a clean background process so the rig names are available.

```powershell
blender --background --factory-startup --python-exit-code 1 --python tools/unit-models/marauder/marauder.py -- export save
```

The command writes three outputs under `.work/marauder/`.

| File | Use |
|---|---|
| `Marauder.blend` | Editable castings, panel layers, live bevels, packed maps, camera, lights and independent arm controls |
| `marauder.glb` | All three runtime levels and all interchangeable parts, using the game’s external board materials |
| `review/Marauder-unarmed.glb` | Metre-scale, self-contained LOD0 with the standard MAD-3R forearms for a generic glTF viewer |

Use the portable copy for other viewers. A generic loader shows all the game file’s detail levels and mutually
exclusive components at once. The game’s model space uses +Y forward, +Z up and 3.6 units per metre. The neutral
body stands 14.01 m from sole to the capped dorsal mount. The Blender scene has its unit scale set accordingly.
Neither export includes the studio or a hex base.

### Arms and attachments

In the Blender Outliner, select `LA` or `RA` under **00 / Biped rig** and change **Object Properties → Custom
Properties → Arm form**. Each side is independent. The control drives the display and render visibility of
the corresponding meshes.

| Arm form | MegaMek selection | Parts drawn |
|---|---|---|
| 0 | No lower-arm actuator or hand | `@elbow` |
| 1 | Lower-arm actuator only | `@forearm` and `@wrist` |
| 2 | Hand actuator | `@forearm` and `@hand` |

The MAD-3R uses 1 on each side. The MAD-3H uses 2 on the left and 1 on the right. Bounty Hunter 3015 uses 0 on
both. These are examples from the unit files. The assembly code reads the actual actuator inventory, so a refit
needs no new chassis or variant lookup. The hand is a rigid assembly with separate finger castings. It replaces
the blank cuff and follows the forearm.

Enable **01 / Attachment guides** and viewport overlays to see the local axes. Each guide uses the parent joint,
position and rotation in the current body descriptor. The green +Y axis points forward. The source for socket
positions is the Marauder entry in [chassis.json](../chassis.json). Changing the guides in the review scene
does not change the recipe.

### Finish

The shared [armour primer](../../materials/units/armour-primer/armour-primer.ptex) supplies a neutral surface with
mottling, fine scratches and exposed metal. The maps repeat on UV0 in the rest pose. The colour map is sRGB.
The normal and packed surface maps are linear. Roughness is in green and metallic in blue. The Blender
material group **Marauder / livery** has a **Livery** swatch. White displays the bare primer.
In Material Preview or Rendered mode, switch on **Preview camo** on the `root` object to preview the
game's Digital Woodland pattern. Change **MegaMek camo** inside that group to use a different image.
The second UV layer holds the unposed projection, so the preview stays on the armour when a joint moves.
This switch starts off. Neither the preview image nor its UV layer is exported to either GLB.

Only the `paint` material takes the unit’s camouflage or its owner’s default. Both board renderers project
the chosen image in the assembled unit’s rest pose with the selected rotation and scale.
`detail`, `authored/alloy`, `authored/glazing` and `authored/chassis` retain their colours.

The OpenGL board keeps the plate’s normal and finish maps. The primer’s relative brightness shades
the paint, and metallic chips expose the substrate. Vulkan uses the unit artwork array for the pattern,
the mesh’s vertex shading and the plate’s mean roughness and metalness. It fits the pattern to one artwork
layer and rotates it using the original aspect ratio. Its instanced unit pass omits the fine surface maps.

## Rebuild and install

1. Change the shape in [marauder.py](marauder.py), the Blender finish in [finish.py](finish.py), or the level
   selection and export in [game.py](game.py). If the material graph changed, run
   `python tools/materials/export.py units/armour-primer/armour-primer.ptex`.
2. Run the Blender command above. This recreates the working files, so save manual studies under a different name.
   Compare the portable copy with the studio model.
3. Copy the game export into place and rebuild the library. The
   [unit model guide](../../../data/models/units/README.md#rebuilding) explains how to get the equipment catalog.

   ```powershell
   Copy-Item -LiteralPath .work/marauder/marauder.glb -Destination data/models/units/modular/bodies/marauder.glb
   python tools/build_modular_unit_models.py
   ```

   The regular library build reads the authored GLB to recover the real pivot hierarchy, bounds and vent faces.
   It regenerates the sockets, assembly recipe and manifest while preserving the indexed mesh, UVs, normals and
   individually authored levels. It needs no Blender installation. After a socket or pivot change run the
   Blender command with `-- save` again to refresh the guides from the regenerated descriptor.
4. From the MegaMek checkout, run `./gradlew :megamek:stageDataFiles` to stage the GLB, descriptors and board maps.
   The `UnitModelDescriptorTest`, `GpuUnitModelsCpuTest` and `GpuCamouflageMappingSmokeTest` fixtures check
   the deployed asset, arm combinations and primer. The `:megamek:vulkanBoard -PcheckUnits=true` check
   changes the angle and scale of a resident pattern, then tests a solid repaint on the same geometry.

### Detail levels

The artist model keeps curved bevels. The game export keeps a single bevel segment on major edges up close,
removes small fittings at a distance, and rebuilds circular profiles with fewer sides before triangulation.
Each level shares the same pivot names. Vertex colours carry cavity shading baked against the assembled plates.

| Packaged geometry including alternate arms | Triangles | Vertices |
|---|---:|---:|
| LOD0 | 74,240 | 54,039 |
| LOD1 | 17,232 | 26,248 |
| LOD2 | 7,904 | 12,988 |

The portable bare MAD-3R displays 68,224 triangles at LOD0. Runtime totals depend on selected arm parts,
visible cooling vents and the fitted equipment. The 16-bit renderer uses at most 65,535 distinct vertices
per detail level. The authored mesh shares indexed vertices within its panels to stay inside that limit.
