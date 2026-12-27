# Task C: the seam plan against the code

Code read: HEAD 06de8ab48 (worktree, read-only) and batch 1 (`perf/batch1/repair2/{solve,check,read}.diff`). Line numbers are HEAD's, in `pipeline/terrain3/`, unless marked L3 (`perf/batch1/repair2/L3/pipeline/terrain3/`). Nothing was changed in a worktree. No place was checked against imagery; all are unverified.

## In short

1. **Of the parts Lane S needs, one is built** (`fit.solve(fixed=)`). The survey verdict exists as a product, but the fit does not read it. Wall or kerb by line kind is built. The rest is partly built or missing.
2. **Spike (b)'s "0 Infeasible" no longer holds on HEAD.** Rerun on today's code, 5 of the 6 pinned windows contradict their limits. HEAD hides it: `solve_window` now drops the limit and calls the route a fallback (build.py:1166-1179) instead of raising. The same windows with nothing pinned drop no limit.
3. **The cause is the plan, not the elimination.** One 12.7 m street (w906205240) is cut in two in the A tile and whole in its neighbours, so the neighbours receive coefficients of two different splines.
4. **Making the plan once per block, with frozen robust weights, fixes it.** Measured on both blocks: 0 Infeasible, and pinned against joint within 2.4 mm on roads and 0.26 mm on rail at a 150 m margin, 0.03 mm at 300 m. With the shared plan but each tile's own reweighting, roads are still up to 0.254 m off.
5. **So the smallest route to CP2a is one in-memory plan per block**, not the atlas, the store or Phase 1. It proves the seam mechanics. It proves nothing about locality, which is what the atlas is for.

## 1. Status of each part

| Part | State | Where, and what is missing |
| --- | --- | --- |
| `build.py` split (Phase 0 step 6) | **Missing** | No evidence.py, plan.py or fill.py. `solve_window` is one closure, build.py:824-1619. Natural cuts: evidence and plan 830-1149; transport 1150-1194; surfaces, platforms, land, subways, flights 1195-1402; cells, stack, compile 1403-1597. Only `transport_only` (1192) stops early |
| Pre-fit survey verdict | **Built as a product, not used by the fit** | verdict.py (1,508 lines), `ensure_store` 1267, `attach` 1299, `cut` 1328. Judged over the whole store, so window-free. In the solver only the land reads it, to drop GROSSED, SPIKE and BLOCK stretches (`ADRIFT` build.py:99, `adrift` 102, used at 1326). The solver change (Part S) was reverted. `spikes/records.read_box` does not attach it: the caller must |
| Robust weights window-free | **No** | fit.py:180-187 is unchanged: at most 15 turns, exponent 1.5 from turn 3, no failure if it does not settle. Land: ground.py:52 and 245-247, 8 turns, documented as not converged. Three attempts to converge failed G2 |
| `fit.solve(fixed=)` | **Built** | fit.py:99, elimination 125-142 and 161; wired through `solve_window(fixed=)` at build.py:1150 and 1168. No argument for given weights |
| Global stations | **Partly** | Knot phase only: `Strip.shift/cshift` fit.py:51-52, `Profile` solid.py:34. Sampling is still `linspace(0, L)` per window (corridors.py:134-136), with every-other parity at build.py:160, corridors.py:1070, 1087 and 1094 |
| Route ids | **Missing** | `"+".join(ids)`, the window's chain (corridors.py:257, 290); parts are `@n` in window order (1937); `restrict` adds `~n` (build.py:62). The stand-in is `Pin.frame/key_of/lookup` (spikes/pinned.py:109-209) |
| Group and surface names | **Missing** | Group = smallest list index (build.py:136-151); name = the member longest inside `near` (1208-1211) |
| Levels | **Missing** | `layers(decks)` numbers the window's decks (build.py:1680-1689, used 1468), keyed by name. Land tags are `land/{index}` (1519) |
| Faces | **Window-bound** | faces.py:53-160. Atoms are cut at the window boundary, not at tile edges (57); the O(atoms x points) loop is still there (73-77) |
| Land-edge rows | **Window-bound** | `lie` samples build.py:1297-1314; the FLUSH gate reads the first fit (ground.py:249-253); `sure` 230-234 |
| Store | **Partly** | spikes/records.py: whole-survey pickles and `read_box` (97). No store.py, no R*Tree, no `store.window` |
| LiDAR and records in tile metres | **Missing** | All local metres. `restrict` still slices with `int()` (build.py:70): harmless on whole-metre boxes. The `nanmedian` fill is at corridors.py:175, edge reads at 188 |
| `cells(edge=)` | **Missing** | solid.py:131-139 |
| `compile_(edges=)` | **Missing** | solid.py:167; one-sided edges skipped at 205-206 |
| `Land(fixed=)`, halo, edge nodes | **Missing** | ground.py:87; `contains_xy` 140; IDW fallback 294-300; `meet` 267-277. The rehearsal is spikes/land_probe.py |
| Edge records, city.py, atlas.py, seams.py | **Missing** | No files |
| S3 elements | **Missing as jobs** | Platforms build.py:1228, subways 1356, flights 1367-1402, all per window |
| Class priority | **Partly** | Wall or kerb by line kind is built (`crest` build.py:349, solid.py:218-222). "Softer takes the harder one's height within 0.20 m" is not |
| Extras at edges, format 2 | **Missing** | `FORMAT = 1` payload.py:18; rails stop on 1 m samples (54-63); tread phase from the window's triangles (95-105); normals per call (217); centroid binning (252-256) |

`Seams.test_two_windows_agree_along_their_shared_edge` is still an expected failure (test_terrain3_build.py:3516).

## 2. What I measured

Scripts and outputs are in `seams/audit/`.

**Today's edges** (`edges_now.py`, on batch 1's landing-gate R1 meshes, reported identical to HEAD). The blocks' 8 edges, 2,000 m, floors 1 mm either side, every 0.25 m:

| Edge | > 1 mm | > 5 cm | > 0.3 m | max |
| --- | --- | --- | --- | --- |
| 59_62 / 60_62 | 134 m | 7 m | 3.8 m | 1.19 m |
| 59_62 / 59_63 | 208 | 82 | 18.8 | 0.53 |
| 59_63 / 60_63 | 218 | 86 | 38.0 | 1.35 |
| 60_62 / 60_63 | 176 | 66 | 35.5 | 8.99 |
| 60_61 / 61_61 | 224 | 69 | 31.0 | 10.24 |
| 60_61 / 60_62 | 118 | 12 | 0 | 0.19 |
| 60_62 / 61_62 | 66 | 12 | 0 | 0.08 |
| 61_61 / 61_62 | 206 | 42 | 16.5 | 1.67 |
| Total | 1,349 | 375 | 143.5 | |

Floor counts are equal at every station. I did not separate real level changes from solver differences.

**Spike (b)'s transport windows on HEAD** (`pin_head.py`; margin 300, plan 90, records reread with today's reader, no verdict attached):

| | 22 Dec | HEAD |
| --- | --- | --- |
| Pinned windows with contradicting limits | 0 of 6 | **5 of 6** (hidden as fallbacks; all but B_60_63) |
| The same windows unpinned | – | 0 of 6 |
| Edge crossings over 1 mm | 2 of 58, max 3.28 mm | 2 of 59, max 3.85 mm (U22's two, still unexplained) |
| Roads over 1 cm against joint (route and tile pairs) | 16 of 159, max 0.247 m | 24 of 229, max 0.292 m |
| Rail, max | 1.55 mm | 1.55 mm |

- All five are w906205240 (B_60_61 and C_61_61 also w199212244).
- Owned coefficients the neighbour could not find: 28-100 per window, against 0-3 before.

**One plan per block** (`shared_plan.py`). Evidence and plan ran once for the block. Each tile then solved A → B → C on the block's strips, using only rows and limits wholly within M of the tile, with earlier-owned coefficients fixed. Largest height-coefficient difference from the block's joint solve, over all tiles of both blocks:

| Weights | M | Infeasible | Road | Rail |
| --- | --- | --- | --- | --- |
| each tile's own | 150 m | 0 | 0.254 m | 0.26 mm |
| each tile's own | 300 m | 0 | 0.254 m | under 0.01 mm |
| block's, frozen | 150 m | 0 | **2.4 mm** | 0.26 mm |
| block's, frozen | 300 m | 0 | **0.03 mm** | under 0.01 mm |

- This meets the plan's pre-CP2a target (1 cm road, 2 mm rail) at 150 m.
- Limits: crossfall coefficients were solved but not reported. M selects rows from one shared plan, so it says nothing about how far evidence must be read. At 300 m a tile sees most of the block.

**One floor at two heights inside a tile.** In 60_62, 252 of 15,590 road vertices carry one (owner, level) at heights more than 1 mm apart, max 5.51 m; land 90 of 13,272, max 4.23 m. The other six tiles have 0-56 such road vertices. See 3.4.

## 3. Where the plan is out of date

### 3.1 Phase order
- Steps 6, 7 and 8 of Phase 0 have not started: the split, Cause B and G3, the written pass order and the pinned rerun. CP0 and CP1 have not passed. Going to CP2a now jumps them.
- Step 5 ended without its solver half. "Weights before the fit from the verdict" (the plan's primary) was tried and reverted, and "converge with a cap of 150" (its stopgap) failed three times. **Neither of the plan's two routes to window-free weights is open.** Freezing the weights of one wider fit is a third.

### 3.2 New decisions made in the window
All were added after the atlas product list was written, and none is on it:
- `sealed`: a tunnel is in scope only if its network in the window reaches open air (corridors.py:361)
- `matched`: one-to-one track matching (1627); `unsurveyed` (1696); `mend`: per-route fallbacks (1552)
- footbridges as decks: `decked_walks` 1159, `joined_ends` 1280, `landings` 1418. New `walk` corridors also add strips
- `clear_of` (build.py:418), `below_deck` (459), `beneath` (524), Land's hard pins (1317)
- `ungraded` with the window's axes (792, called 839-840). This is fix 2: it is in HEAD although it failed its gate (block under 53_58), while the plan reads as if it had been left out
- `faces_of`: a connected component of steep LiDAR over the window's raster (ground.py:55-66)
- the limit-dropping loop (build.py:1164-1179)

### 3.3 Statements that no longer hold
- "An Infeasible later tile is an error": HEAD never raises for it unless dropping limits also fails. CP2a must assert that no limit was dropped; `pinned.py` cannot see it.
- "0 of 7 with the plan on tile + 90 m" (U8 "answered"): superseded by section 2. Plan + 90 m is not enough while cuts are decided per window.
- "Silent blind-corridor drop (corridors.py:526)": fixed; blind routes are told (`r.blind`, build.py:890; `told`, corridors.py:1904).
- "Tile edges lie on the 0.01 m snap" is given as a gain of tile metres. It is already true: the origin is 17313.84, 13069.33. What tile metres buy is land nodes on the edge and grid lines that coincide with it.
- Moved lines: `Surface.name` 508-522 → 1208-1211; `layers` 879 → 1680; ownership 357-479 → 944-1149; fill 106 → 175; one-sided edge solid.py:194 → 205; reweighting fit.py:172 → 180; binning payload.py:243 → 253; `index.solved` build.py:909 → 1710.

### 3.4 Rules that will not work as written
- **"Assert |Δ| ≤ 1 mm for matching transport tags, then take the record."** `lie` and `on_side` choose per cell, from the cell's middle (build.py:1264-1270, solid.py:78). Two cells of one surface can therefore differ at a shared vertex by a real step (section 2). Across a tile edge that is not a conflict: it needs the wall `compile_(edges=)` would build. Compare the pinned *profiles* to 1 mm, and let the record win only below a stated step.
- **"seams.py (b): 1 mm either side of the edge, |Δz| ≤ 1 mm."** A floor with a 1:1 slope differs by 2 mm over those 2 mm although the edge is exact, and V3 now draws steep faces as slopes. Compare on the edge itself.
- **"S3 before S4, S3 owns its land nodes."** In the code the land is fitted before subways and flights and never reads them (build.py:1326, then 1356 and 1367). It needs only transport and platforms. So the order transport → platforms → land A → B → C → subways and flights → cells A → B → C needs no S3-owned land, and U9's S3 half falls away. The cost is one more barrier.
- **Land switches that act on a whole region.** `if clear.any(): good = clear` (ground.py:189-191), "too narrow" (204), `any(robust)` (227) and `sure` (234) flip with how much of a region the window holds. Calling `_fit` on a tile plus 50 m would change them. Build the rows on the whole region and select.

## 4. Batch 1 against the seam work

No conflict in behaviour. Textual overlap in three places, so **land batch 1 first and build on it**.

| Diff | Overlap |
| --- | --- |
| solve.diff, ground.py | `_fit` rewritten as arrays (L3 135-311, `design` 276, loop 288). Helps: rows as arrays are what `fixed=` and row selection need. A `Land(fixed=)` written on HEAD would not merge |
| solve.diff, solid.py | `Surface` is pruned and caches `pruned` and `_z` (L3 82 onwards). It relies on profiles being final: build `Surface`s only after all of S2 is assembled, and never change `h` or `f` in place. `cells` (L3 256) and `compile_` (L3 292) are untouched |
| solve.diff, build.py | `rough` and `nearest` became `group_rough` and `group_nearest`; `ahead` calls `nearest_of`. The split should start from this text |
| solve.diff, tests | `test_terrain3_exact.py` holds `_fit`, `at` and `on_side` bit for bit to `terrain3_reference.py`. Keep defaults (`fixed=None`) on the old path. Taking heights from the record belongs outside these functions |
| check.diff | Checker and oracle only: none |
| read.diff | `sources.osm_ways` and a new osm_index.py. The index refuses to be read after its code changes, so an edit there needs a rebuild |
| runner | Its units are independent tiles with no inputs from neighbours. Pinned tiles must not go through it: a key would miss the edge record |

The landing gate (byte-identical meshes) is a ready-made oracle for the split.

Surfaces round 7: from a grep only, its loader draws no skirt where another solved rectangle meets the edge (`src/solvedTerrain.ts` 111-122), so inside a region it relies on exact edges. I did not audit it further.

## 5. The smallest set of prerequisites

**Idea: one plan per block, held in memory.** Run evidence and plan once over the block plus margin. Every tile reads the same routes, cuts, groups, names, levels, Faces, land regions, rows and limits. Only the solves and the output are per tile. It is the atlas's local box with one box and no files.

Needed, in order:

1. **Batch 1 landed.**
2. **`solve_window` cut into four functions** at the lines in section 1, called in today's order. Oracle: batch 1's gate, byte-identical.
3. **Block records in tile metres.** A `read_box` variant that adds the origin and samples LiDAR at whole tile metres. Attach the verdict before the shift, then shift its `points` too. Subtract the origin when writing.
4. **Transport per tile on the block's strips:** select rows and limits within the margin, fix earlier-owned coefficients, freeze the block fit's weights. Key coefficients by (corridor, index): `Pin`'s matching is not needed. **Any dropped limit fails the run.** `shared_plan.py` is the working prototype.
5. **Surfaces, platforms, `two`, `extra`, levels: once per block**, from the assembled coefficients.
6. **Land as rows, then solve:** rows, FLUSH rows, `sure` and weights once per block and region; each tile solves its square plus 50 m with earlier-owned nodes fixed. Edge nodes included, `at` along the edge, `meet` skips fixed points.
7. **Subways and flights once per block**, reading the assembled land.
8. **`cells(edge=)`, edge record, `compile_(edges=)`**, A → B → C, with 3.4's rule for real steps. Tag by group id and level, since names are not guaranteed unique. Build each tile's cells independently, so check (a) and U6 stay real tests.
9. **`seams.py` (a)-(c), (e)-(g)**, with (b) on the edge.
10. **Extras at the edge, for (f):** ribbons cut at the edge station, sleepers phased from the route, one tread phase per flight, no rim risers on the edge, normals across it.
11. **Class priority with its unsupported-step count.** CP2a asks for it. It changes floors everywhere, so it needs its own gate. It could be deferred only by changing CP2a, which is the owner's decision.

**Not needed for CP2a on two blocks:** atlas.py and its files, locality tests, sha1 ids, store.py and the whole-map LiDAR grid, converged reweighting or a fit on the verdict, the level-keyed blind mask, long-structure and joint clearance jobs, regions.py, a general scheduler, format 2 (format 1 writes float32, and equal doubles give equal float32).

**Two cautions.**
- 60_62 is the A tile of both blocks. With a plan per block it is solved twice and the two results may differ. Either treat the blocks separately, as CP2a does, or make one plan over all seven tiles.
- Check (g), equal ids and equal levels pass by construction here. They are not evidence for the city.

## 6. What the shortcut costs later

| Cost | Why |
| --- | --- |
| Locality stays unproven | The 450 m halo, box borders and the grow and order tests are untouched. Section 3.2's decisions make the old reach results out of date |
| It does not scale | Evidence and plan took 82 s and 124 s for the two blocks at HEAD, and grow faster than area until the O(n²) loops go (U7) |
| Frozen weights are a block product | Two neighbouring blocks would weigh the same line differently. The city needs a rule for whose weights count, or a convex or verdict-based fit. This remains the largest open design question |
| Two blocks do not meet | Exactness holds inside one plan only. The edge between two plans is today's problem again until the atlas exists |
| Rework | Ids, serialisation, content keys and the scheduler are written later. Items 2, 4, 6, 8, 9 and 10 should carry over if they take a plan object as input and never compute a decision themselves |
| New baseline | Tile metres move every grid and lattice sample, so no solved tile stays byte-identical to HEAD. B1' is still owed before a rollout |
| Fallbacks stay per plan | A route refused in one block may be solved in the next |

**Recommendation:** take the shortcut, and state in the plan that CP2a then certifies the seam mechanics only, with CP2b certifying the decisions.

## 7. Not done
- No seam code was built and no tile was solved to a mesh with `fixed=`. Land pinning was not rerun on HEAD: the 2.3 cm and 1 cm halo figures are the spike's.
- U22's two crossings (B_60_63 / C_59_63, tram and w27335470) are still unexplained. They were not traced under the shared plan.
- The reach spike was not rerun; section 3.2 comes from reading the code.
- Batch 1's identity claim is its report's; I did not repeat the gate.
- The timings in sections 2 and 6 were taken while another workflow was running.
