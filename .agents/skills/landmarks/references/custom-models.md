# Custom landmark models

The National Theatre (`divadlo`) uses the same model in top-down, first-person
and third-person views.
Its existing landmark entry still determines which tile loads it. The survey
bake remains available as a fallback and for comparisons.

## Shape and surface detail

Before replacing the model, capture its silhouette at normal top-down driving
zoom. Use first person to inspect openings at eye height and third person to
see their scale beside the player. Pick a street angle that shows what needs
to change, such as daylight through a carriage porch. Record the camera position, heading, zoom
or pitch, time and weather so you can repeat each shot.

Take the plan and roof heights from IPR's city model. Horizontal sections at the
eaves and ridge reveal tapered wings and changes of roof pitch. Check entrances,
porches and towers against their OSM outlines and passages. Use photographs from
several sides to resolve openings and count the bays on each elevation.

Use whole-building photographs as references for proportions and placement.
Give doors and windows recessed openings, project cornices from the wall, and
build the gaps between balcony rails or belfry louvres into the mesh. Apply
this to side walls, courtyard elevations, roofs and towers as well as the main
entrance.

Check the façade obliquely at pedestrian eye height. As you walk past a window,
the near jamb should hide part of the glass. If the jamb, glass and shadow move
together like a picture on the wall, cut the opening and set the glass back.

## Materials and window reflections

Use the shared finish shader for common surfaces. Give each substance a small
base-colour swatch in the existing atlas. The shader adds detail at metre scale,
so a broad wall and a narrow pier keep the same grain. Model returns, sills and
overhangs so the exporter can bake contact shading from nearby faces. Leave
directional shadows and metal highlights to the renderer.

[The finish classifier](../../../../pipeline/landmark_finishes.py) matches the
tile name or its final hyphenated suffix. Use 48 × 48 swatches like those in
the city landmark builders. A colour alone cannot identify the material.

| Surface | Example atlas key |
| --- | --- |
| Plaster | `butter-render` |
| Coursed stone | `pink-stone` |
| Cut stone or concrete | `window-sill` |
| Brick | `straw-brick` |
| Wood | `dark-wood` |
| Metal | `blue-metal` |
| Clay roofing | `red-tile` |

Keep signs, photographs, painted details and glazing on dedicated tiles with
distinct names. Most tiles with a stored UV width over 50 skip the shared
finish, but some keys such as `oak` are exceptions. Check `family(key, atlas.tiles[key][2])`
when unsure. A result of zero preserves the artwork with contact shading only.
Split vertices at material seams so each triangle uses one finish.

A material texture can cover a large surface. Tile stone grain, copper patina
or clay tiles at their real-world scale so they stay sharp from the pavement.
Photographed, procedural and generated materials are all suitable, including
seamless textures made with Codex ImageGen. A tightly cropped image also works
for lettering on a clock dial or fine carving on a modeled shield. When packing
these into an atlas, pad the regions to prevent colour bleed. Record photo
sources and licences, or how a material was generated, in
[the asset credits](../../../../assets/SOURCES.md).

For reflective glazing, give the pane its own tile such as `pane0` or
`entry-glass`. Use a separate key such as `oak-frame` for the surround.
[The pane selector](../../../../pipeline/landmark_glass.py) treats `sash` as
glass by default. Keep opaque lettering and posters off the pane tile so they
stay legible as the camera moves.

[The loader](../../../../src/landmarkGlass.ts) chooses reflections by GLB
filename stem for the whole model. Historic glazing defaults to 0.14. Add
predominantly modern glazing to `modern` for 0.56. Existing `glassUV` models
keep full strength. Choose the surroundings in `streets` if the default
`oldtown` panorama looks wrong, for example `river` for a waterfront façade.

Rebuild the affected GLB after changing its atlas or geometry.
[Building.save](../../../../pipeline/landmark_geometry.py) writes mesh
`extras.finishView` for finishes and occlusion and node `extras.glassPanes`
for reflective UV rectangles. Check that the expected panes are present before
removing a legacy entry from `assets/landmark-glass.json`. Inspect the result
from two angles in both renderers. Reflections should move across the glass,
frames should stay solid and the grain should keep its scale at corners.

## Build and placement

The theatre's [editable sources](../../../../assets/national-theatre/) include
the geometry, statuary and atlas builder. From the repository root, rebuild the
tracked `public/national-theatre.glb` with

```sh
uv run --project pipeline python assets/national-theatre/build.py
```

The builder samples the rear copper roofs from
`pipeline/.cache/landmarks/praha/divadlo.mesh.glb`. If that input is missing,
the survey bake's `uv run landmarks.py praha divadlo` command in `pipeline/`
produces it. This also writes the area's survey GLB and manifest, so follow the
[worktree instructions](../SKILL.md#adding-a-survey-landmark) when the map data is shared.
Commit the editable sources and exported app asset together. Area-specific
survey GLBs under `public/data/` are generated map data.

For placement, choose a geographic origin, a second point along the model's
positive X axis and a surveyed base elevation. The [custom landmark loader](../../../../src/customLandmark.ts)
projects both points into the active map's grid, uses their direction for
rotation, maps north to negative world Z, and subtracts the area's `iprRef`
from the base elevation. The default full-city dataset (`praha`) and the optional
historic-centre dataset (`centrum`) have different grid origins. Projecting the
anchors keeps the model beside the same pavement in either dataset.

Keep the authored normals when applying the game's cutaway material and shadows.
The ordinary photo loader points every normal upward because its textures already
contain sunlight. In [the tile loader](../../../../src/tiles.ts), use the
landmark name to select the model and keep the positioned mesh in the rooftop
lookup. When replacing a survey bake, keep its load fallback. Include subsidiary
OSM buildings in `LANDMARKS` in `pipeline/landmarks.py`. Check existing maps as
well as new builds. The theatre's carriage porch had a separate OSM way outside
the old landmark footprint, so a second building filled the new arches. The
loader includes that way's rings in the footprint used to hide overlapping buildings.

## In-game checks

Repeat the baseline shots and compare them side by side. Inspect the silhouette
from a distance, the entrance at eye height and the materials after dark. A
successful fallback can hide an asset-loading error. For example, this
[scene runner](../../scene-testing/SKILL.md) check visits the theatre in the
default full-city game and confirms that the authored mesh loaded.

```sh
node scripts/scene.mjs eval --fresh \
  "await t.go([50.08148,14.41290]); const m = await window.__drive.world.landmarkModels.get('divadlo'); return !!m?.getObjectByName('Národní_divadlo')"
```

Expect `true`. When changing placement, also run the check with
`--extra '&area=centrum'` to exercise the historic-centre grid. For material
changes, compare the default WebGPU renderer with `?renderer=webgl`. Look
through each open porch for leftover walls and check `world.rooftopAt(x, y)`
at a surveyed roof point. A visual opening also
needs a mapped passage for the player to walk through it.

Compare triangles, draw calls per pass, GLB bytes and atlas dimensions. The
theatre went from 452 to 26,182 triangles while keeping one draw call per pass
and shrinking the atlas from 4096² to 1024². To measure frame cost, use
`scripts/bench.mjs --ab` with a switch that alternates the old and new models
at the same camera after both have warmed up. Report the renderer, device and
variation across runs. See the [performance skill](../../performance/SKILL.md).

## Tunnel portals

A model standing against the ground, not a building (Žižkovský tunel's north portal,
`assets/zizkov-portal`), meets the tiles' coarse depth (`depthOnlyGround` in
`src/tiles.ts`): the lattice without its steps, depth only, drawn before the landmarks
in a tile with a tunnel. It slopes across a face, and the headwall behind the slope
vanished as a triangle of sky from above and in third person (first person hides the
coarse depth). The loader draws the front first (`splitTube`, `FRONT_FIRST`) and leaves
the tube in the hill in the usual order, so the coarse depth still hides it from above.
Such a model also needs the map to have its ground: `hasFace` keeps it off maps
without the face it stands on. It has no footprint and no `solid`: the face's wall
already stops you, and its doorway lets you through.
