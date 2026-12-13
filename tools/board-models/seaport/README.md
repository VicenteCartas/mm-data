# Container geometry and LODs

`source/container.glb` holds the editable detailed and medium container meshes, their paint slot and
valid links to the Material Maker exports. `container-placements.json` records the existing 17 models' container
positions, rotations, colours, slots and exposed faces. It was recovered from their original box geometry.
Fully hidden interior containers need no geometry. The machinery remains in the deployed models and is preserved
when rebuilding their container parts.

Run the generator from the mm-data root with Python, NumPy and Pillow.

```text
python tools/board-models/seaport/build_container_lods.py
```

Use `--output PATH` for a separate board-model directory and `--report FILE.json` for counts. The build uses the
existing rigid GLB exporter and writes only the 17 container-bearing GLBs and four shared `container-details` maps/material.

Individual containers, stacks and carried containers retain detailed LOD0 corner posts, rails, casting plates,
door leaves, locking rods, handles and hinges. The posts run to the edges of the rails and castings. The build
reads each prop's active LOD groups so it keeps the existing distance switches and the machinery at each level.
At reduced detail, props with separate steel hardware use the intact medium mesh. Atlas panels use a recessed
face with four rim strips at LOD1 and flat faces at LOD2. Suspended containers have a bottom quad.
The final plain boxes on the standalone container and stacks retain their authored geometry and paint slots.

The ten yard compositions have `yard/<name>` entries in `scenery/layouts.json`. Each budget covers the complete
yard mesh at that level.

- LOD0 uses recessed walls with top and bottom rail profiles, six triangles per exposed wall and two per roof.
- LOD1 retains the top rail profile with four triangles per exposed wall and two per roof.
- LOD2 uses flat exposed box faces with two triangles each.

All yard levels use the same padded 512-pixel atlas of sides, doors, back and roof. Vertical corner posts, castings
and door hardware use baked shading. Stack heights come from the roofs so a fully enclosed container still hides
its neighbours' interior walls. Every tier starts and ends at the full footprint. Recessed panels meet at the
same edge along rows and around corners, including where two stacks touch only at a corner.
The atlas bakes albedo, tangent normals and ORM from the detailed source without lighting. Its albedo alpha masks
paint tint on neutral metal hardware, never transparency.

The build enforces whole-yard mesh ceilings of 3,000/2,000/1,100 triangles.

| Asset | LOD0 | LOD1 | LOD2 |
| --- | ---: | ---: | ---: |
| Light rows | 1,268 | 860 | 452 |
| Heavy rows | 1,508 | 1,024 | 540 |
| Ultra rows | 2,268 | 1,532 | 796 |
| Ultra yard gantry containers | 1,656 | 1,120 | 584 |

These yard mesh counts exclude cranes and vehicles placed separately by the layout.
The build checks each yard mesh at export precision. Every directed triangle edge above ground must have a
matching reverse edge, even where the paint, UVs or normals change. Ground-facing bottoms are intentionally open.

Re-export `corrugated-painted` and `steel` through Material Maker first when changing those surfaces, then rebuild
this atlas so its distant finish agrees with the near geometry. The unpainted wall material is independent.

The ten compositions use LOD0 through LOD2. Some individual props skip LOD1 or include LOD3. The game reuses
the preceding mesh at a missing level. For a native render review use MegaMek's `GpuContainerYardSmokeTest`.
