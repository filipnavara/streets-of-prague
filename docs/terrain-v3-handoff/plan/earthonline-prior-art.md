# Earth Online as prior art for Terrain V3

Read on 27 December 2026 at commit `cfca5542` (main, 25 December). Read only: nothing was built, installed or run.

## Verdict

**Useful for a few ideas, not for its terrain.** Its height problem is much easier than ours: one 8 m bare-earth grid, no surveyed lines, and structure heights mostly invented from OSM tags and design standards. Two things are worth taking for our seams: a rule that a decision may only be made about a feature small enough to lie whole inside the window, and a city pass that freezes shared decisions before any tile is built. The second supports the atlas plan we already have. It has no answer for our land fit, surveyed walls or stacked floors at a tile edge.

## What it is

- **Product.** A Rust and wgpu desktop game of San Francisco. The earlier browser version was removed, so there is no three.js code.
- **Data.** OSM, DataSF, USGS 3DEP 1 m bare-earth heights reduced to an 8 m grid, and NOAA seabed. LiDAR points are used for roofs, trees and a hand-listed set of bridges and ramps.
- **Maturity.** Created 18 November 2026, 79 stars, changing daily. Its README calls it early, and its own visual verdict is REJECT. Its CI list marks both street geometry scorecards, a surface-closure test (241 holes) and three citywide structure tests as [known failures](https://github.com/duolahypercho/earthonline/blob/cfca5542316ca1e15ea61868279e33dab655925b/scripts/ci/test-expectations.txt#L115-L121).
- **Licence.** Its own code is Apache-2.0: we may reuse it with the licence, notices and a statement of changes. Parts of `eo-render`, `eo-kit` and `eo-agents` are adapted from Unreal Engine and fall under Epic's EULA: **do not copy from those, including its Nanite-style simplification and streaming** ([licence map](https://github.com/duolahypercho/earthonline/blob/cfca5542316ca1e15ea61868279e33dab655925b/native/eo-render/LICENSE.md)). I found no Unreal marker in the street and structure crates cited below. OSM-derived data is ODbL.

## How it works

- **Levels.** The OSM `layer` tag decides. A bridge without one is 1, a tunnel is at most -1. Two decks on the same level that cross with no shared node are refused as unknown.
- **Bridges and tunnels.** Each chain gets one height profile for its whole length, lowest level first: the lowest line that clears what it crosses within a grade limit; tunnels are the mirror image. Chains that can't be solved are held with a reason and not drawn. Railways are not among the things a deck must clear.
- **Streets.** They follow the 8 m ground under the centreline. In the optional newer street builder, junction heights are fixed city-wide first.
- **Walls.** They are inferred where a paving edge and the ground differ by more than a threshold. No surveyed wall is read.
- **Stairs.** OSM steps get treads and landings from building rules, between the two walk heights at their ends.
- **Subways.** One station (Embarcadero) is built from OSM indoor mapping with assumed depths. I found no general pedestrian underpass.
- **Tile edges.** Streets and structures are planned for the whole city, then cut into 128 m tiles. The 2 m ground beside streets is computed per tile, with a fixed margin that makes both tiles see the same inputs.
- **Height sources.** There is no fusion by weight. Laser ground wins over seabed data, and hand-listed readings replace the solver at chosen places.

## Ideas worth taking

Effort is relative: small is one contained change, medium touches several modules. All rows cite Apache-2.0 code; the ideas are free to use, copied code needs the notices.

| # | Idea | Source | Our problem | Effort |
| --- | --- | --- | --- | --- |
| 1 | **Bounded decisions.** Only treat a patch as a unit if it is at most 12 lattice steps across, and search 13 steps past the tile. A patch that touches the search border is left undecided. Every tile it touches then finds it whole. | [ground.rs 145-150](https://github.com/duolahypercho/earthonline/blob/cfca5542316ca1e15ea61868279e33dab655925b/native/eo-street/src/ground.rs#L145-L150), [1016-1058](https://github.com/duolahypercho/earthonline/blob/cfca5542316ca1e15ea61868279e33dab655925b/native/eo-street/src/ground.rs#L1016-L1058) | `Faces` merges change with the window | Medium |
| 2 | **An owner without a scheduler.** The tile holding the patch's lowest global lattice index draws it. | [ground.rs 1152-1158](https://github.com/duolahypercho/earthonline/blob/cfca5542316ca1e15ea61868279e33dab655925b/native/eo-street/src/ground.rs#L1152-L1158) | One owner for flights, small blind patches and wall pieces | Small |
| 3 | **Freeze shared decisions once.** A city pass fixes ids, junction heights and which block is enclosed. Tiles inherit them and load each bounded block whole. | [lib.rs 436-465](https://github.com/duolahypercho/earthonline/blob/cfca5542316ca1e15ea61868279e33dab655925b/native/eo-streetscape/src/lib.rs#L436-L465), [697-709](https://github.com/duolahypercho/earthonline/blob/cfca5542316ca1e15ea61868279e33dab655925b/native/eo-streetscape/src/lib.rs#L697-L709) | Confirms the atlas; loading a bounded feature whole could replace part of the 450 m halo | Already planned |
| 4 | **Test decisions apart from heights.** Match features in both tiles by a signature without the id, count id mismatches, then compare heights on the edge itself with a 5 mm limit. | [streetscape_tile_seams.rs 174-240](https://github.com/duolahypercho/earthonline/blob/cfca5542316ca1e15ea61868279e33dab655925b/native/eo-street/tests/streetscape_tile_seams.rs#L174-L240) | Says whether a seam comes from a decision or from the fit | Small |
| 5 | **Quick feasibility envelope.** Two sweeps give the lowest profile that keeps the clearance and grade limits; comparing it with the fixed ends shows whether a solution can exist. | [profile.rs 21-71](https://github.com/duolahypercho/earthonline/blob/cfca5542316ca1e15ea61868279e33dab655925b/native/eo-structures/src/profile.rs#L21-L71) | A fast check and a clear reason before the coupled fit; bridge ends | Small |
| 6 | **Stairs run bottom to top.** Steps are always built from the lower end, whatever way OSM draws them. | [stairway.rs 437-444](https://github.com/duolahypercho/earthonline/blob/cfca5542316ca1e15ea61868279e33dab655925b/native/eo-streetscape/src/stairway.rs#L437-L444) | Tread phase where a flight crosses tiles; needs a tie-break for level ends | Small |
| 7 | **Damage rates per km² of paving:** stacked paving, ground poking through, cliff edges, sunken gaps, junction steps. | [geometry_gate.rs 1-47](https://github.com/duolahypercho/earthonline/blob/cfca5542316ca1e15ea61868279e33dab655925b/native/eo-street/tests/geometry_gate.rs#L1-L47) | A trend measure beside our absolute bar, never in place of it | Small to medium |
| 8 | **Lock open edges when simplifying,** using the MIT meshopt library. Do not copy its [fallback](https://github.com/duolahypercho/earthonline/blob/cfca5542316ca1e15ea61868279e33dab655925b/native/eo-props/src/auto_lod.rs#L160-L175), which retries with the edges unlocked. | [auto_lod.rs 56-82](https://github.com/duolahypercho/earthonline/blob/cfca5542316ca1e15ea61868279e33dab655925b/native/eo-props/src/auto_lod.rs#L56-L82) | Payload format 2, already planned; needs our 0.02 m height check on top | Small to medium |
| 9 | **Floor queries start from the body's height** and take the nearest surface below; a step sideways follows the walker's own level. | [world.rs 2039-2078](https://github.com/duolahypercho/earthonline/blob/cfca5542316ca1e15ea61868279e33dab655925b/native/eo-player/src/world.rs#L2039-L2078) | Checking physics on layered floors | Small, as a comparison |

## How idea 1 would apply to `Faces`

This is my reading of our code, not something Earth Online does, and it is untested. Three steps in `pipeline/terrain3/faces.py` reach beyond any fixed distance:

- **Line 114** judges a wall by the share of steps along the whole shared edge, so cutting the edge at the window changes the answer. Judge fixed-length pieces with global anchors instead.
- **Lines 120-131** merge in order of step size and refuse a merge if any two members are known to be apart. One far atom can change a near merge. Keep the wall verdict per piece of line, and let the merge only name patches.
- **Lines 134-146** pass unseen atoms along by group medians over four turns. Apply the bounded rule here: settle a small unseen cluster from its whole surroundings, and give any larger one to the atlas.

A good first test is idea 4 on one bad tile pair, before and after making line 114 local.

## What it does not solve

- **Land fitted to scattered evidence.** Its ground is a fixed grid sampled at points, so there is no fit that could differ by window.
- **Surveyed walls** and the choice between survey and LiDAR.
- **Level tags at a tile edge.** Its seam test compares only the highest paved surface, at about a dozen listed tile pairs, and skips points where the two sides have different surface types.
- **Shading at edges.** In the newer street builder, smooth normals are summed from each tile's own triangles, so shading can still break at an edge.
- **Heights without location-specific fixes.** Bay Bridge, Mariposa, toll plaza and other sites have hand-listed ways and height bands. Our rules forbid that.
- **Cracks between structure pieces.** Its floor query [probes 15 cm sideways](https://github.com/duolahypercho/earthonline/blob/cfca5542316ca1e15ea61868279e33dab655925b/native/eo-player/src/world.rs#L2107-L2114) to get over hairline gaps.
- **Web payload.** It is a desktop program that builds meshes on the player's machine and keeps several gigabytes of cache. Its renderer does not carry over to three.js.

## Not verified

- No code was run, so "bit-identical" edges, the 5 mm result, timings and scorecard numbers are the authors' claims. I checked only that the window arithmetic in idea 1 holds.
- The known failures come from its CI list, not from a run of mine. Its README describes a different, shorter list.
- I read the street, structure and height crates closely, and the player and renderer only in part. I did not study the Unreal-derived code.
- I did not check any San Francisco location against imagery.
- The absence of Unreal markers in the cited crates is not proof of origin. Check each file again before copying code.
