# Build plan: seam-exact 2x2 blocks (to CP2a)

26 December 2026, second version, after Fable's review ("go with changes"). The first is `PLAN.v1.md`; section 12 says how each change was handled. Base: HEAD 06de8ab48 + performance batch 1 (called BASE below). Design: `docs/terrain-v3-city.md`. Evidence: `seams/causes/CAUSES.md`, `seams/checker/BASELINE.md`, `seams/audit/AUDIT.md`, the test in section 2 (`seams/plan/`), the review's measurements (`seams/review/`) and four checks made for this version (`seams/revise/`). Numbers are measured unless marked "(est.)". No place was checked against imagery, so every place named here is **unverified**.

## 1. In short

- **Goal:** the blocks Wilsonova (59_62, 60_62, 59_63, 60_63) and platforms (60_61, 61_61, 60_62, 61_62) solved as separate tiles whose 8 shared edges are exact.
- **Method:** decide everything once per block, in memory. Then solve each tile's heights with its neighbours' values fixed, and let the later tile build any wall that stands on the edge.
- **Today's single-tile solve stays as it is.** All seam work sits behind a new entry point, `solve_block`. Only one layer (L2, a wall rule in Faces) changes today's results.
- **Eight layers, each its own commit.** After L4 the edges should be exact with heights still fitted per block, and that is the first look in the game. L5 and L6 then move the fits to single tiles.
- **A quality gate comes right after L2.** The shared-block solve is judged on the census and on R1 + R2 before L3 lands. L3 to L7 may be built meanwhile.
- **New finding that changes the order:** deciding Faces once is not safe on its own. It closes the edge, but puts about 120 m of a footpath up to 5.4 m below LiDAR. L2 fixes that first.
- **Two owner decisions** (section 11), both about steps on no surveyed line: leave the class-priority rule out of CP2a, and count only the walls that a tile edge itself causes.

## 2. What I tested before fixing the order

The scouts measured whether tiles agree, not whether the agreed floor is as good as today's. So I solved both blocks as one window on HEAD (without batch 1) and judged them with today's checker against the four single tiles, over the same area.

| Block | Solve | Track / street / footpath clusters | Footpath fault points |
|---|---|---|---|
| platforms | four tiles alone (today) | 2 / 26 / 93 | 3,513 |
| | one window, 6 m past the edge | 2 / 26 / 97 | 4,476 |
| | one window, 60 m past | 2 / 28 / 96 | 4,546 |
| | 6 m, with the L2 rule | 2 / 26 / 93 | 3,453 |
| | 60 m, with the L2 rule | 2 / 28 / 92 | 3,526 |
| Wilsonova | four tiles alone (today) | 3 / 46 / 106 | 4,185 |
| | one window, 6 m past | 3 / 45 / 105 | 4,316 |
| | one window, 60 m past | 3 / 47 / 105 | 4,308 |
| | 6 m, with the L2 rule | 3 / 46 / 106 | 4,338 |
| | 60 m, with the L2 rule | 3 / 48 / 106 | 4,341 |

- **The regression.** Footpath w1031507399 goes from 120 to 1,028 fault points. In 60_61 the floor under it falls to 223.1 m where LiDAR has 228.5 m and today's tile 228.6 m. East of the edge (61_61, 61_62) the joint solve is the better one: today's tile lies about 0.9 m below LiDAR there.
- **Its cause.** A thin strip that LiDAR does not see parts the rail yard (209.6 m) from the terrace (228.7 m). `Faces` compares only patches that touch, so it never learns these two are 19 m apart, and in a larger window a chain of other joins makes them one patch. This is the place of the worst seam in the baseline (60_61 / 61_61, 10.13 m).
- **The L2 rule:** also test for a step across a strip that thin. The path then has 0 fault points at 60 m.
- **L2 does not close seams by itself.** On 14 edges solved alone: over 1 cm 1,094 to 1,081 m, gap over 0.3 m 337 to 323 m. The worst at 60_61 / 61_61 falls from 10.13 to 1.49 m; at 61_61 / 61_62 it rises from 1.75 to 3.55 m.
- **The 60 m window adds 2 street clusters on each block.** The blocks share 60_62, so these may be partly the same faults. Not traced.
- **Other faults come with the block.** Points per route, today / 6 m with L2 / 60 m with L2:

| Block | Route | Points | Brought by |
|---|---|---|---|
| platforms | w838945789 | 0 / 18 / 18 | the block solve (23 without L2) |
| platforms | w431095582 | 92 / 92 / 120 | the 60 m window |
| platforms | w431095534 | 77 / 77 / 99 | the 60 m window |
| platforms | w1303211324 | 20 / 20 / 38 | the 60 m window |
| Wilsonova | w316285858 | 110 / 137 / 137 | the block solve |
| Wilsonova | w203160849 | 0 / 11 / 12 | L2 |
| Wilsonova | w37712708 | 0 / 9 / 9 | L2 |

  None is traced yet. The gate after L2 (section 6) does that.
- **Land against LiDAR.** Open land over 1 m off, m2, today / 60 m with L2: 60_61 23 / 17, 61_61 23 / 18, 61_62 30 / 29, 59_62 0 / 0, 59_63 0 / 0, 60_63 611 / 576. **60_62 gains: 34 / 39 in both blocks.** It gains 5 m2 without L2 too, so the block solve brings it. In 60_63 about 500 m2 lies 8.3 m below LiDAR in every run, today's included.
- **L2 is a general gain, not a fix for one path.** Counted: pairs of LiDAR-seen atoms that `Faces` puts in one patch, within 1.5 m of each other, whose planes differ by over 0.7 m. Pairs (metres) inside each tile:

| Tile | Alone, today | Alone, L2 | In its block, 60 m, L2 |
|---|---|---|---|
| 60_61 | 7 (154) | 3 (34) | 3 (32) |
| 61_61 | 9 (264) | 2 (18) | 3 (116) |
| 61_62 | 10 (176) | 6 (46) | 5 (32) |
| 60_62 | 2 (44) | 2 (44) | 2 (44) |
| 60_63 | 6 (72) | 4 (48) | 4 (48) |
| 59_62, 59_63 | 0 | 0 | 0 |

  The count may include real steep slopes. What L2 leaves is listed in `seams/revise/fold-*.log`.
- **Route status spreads with the plan.** Status is kept per chain, so one bad crossing in 60_63 makes two more chains fall back in the platforms block at 60 m.
- **Two separate plans still disagree.** 60_62 solved inside each block (60 m, L2 rule) differs by over 1 cm on 2,344 of 60,036 m2 and over 0.3 m on 166 m2, worst 2.65 m (3.67 m by the review's sampler, which compares lowest and highest floor). So the game map needs one plan over both blocks.

Files: `seams/plan/tools/{quality,q2,across,why,atoms,path}.py`, `seams/plan/runs/`.

## 3. Order by measured cause

Mismatch over 1 cm (over 0.3 m) on 17 edges, from CAUSES.md:

| Cause | Metres | Closed by | Then kept closed by |
|---|---|---|---|
| Land fitted with data only 6 m past the edge | 615.75 (181) | L3: 60 m window, one fit per block | L5: per tile, 50 m halo, fixed nodes |
| Faces partition | 388 (131.75) | L2 + L3 | decided once |
| Transport heights | 82 (20) | L3: one fit per block | L6: per tile, fixed coefficients |
| Platforms, subways, flights | 74 (0.25) | L3: made once per block | same |
| Ownership plan | 55 (26.25) | L3 | same |
| Land inputs | 11.25 (1) | L3 | same |
| Route evidence | 10.75 (1.5) | L3 | same |
| Left with every decision forced and records | 26.5 (1.5) | L4: edge vertices and walls | same |

Land is the largest cause but cannot go first alone. With fixed values and today's per-tile decisions, 225 m (47.5) stay open, and the later tile's floor bends to meet the record: a new rise over 0.3 m on 75 m of edge within 5 m of it. So decisions come first, and L3 closes the two largest causes together.

## 4. The layers

"BASE gate" means batch 1's landing gate (`perf/batch1/ref/tools/run.sh` + `compare.py`): 96 region tiles, 300 census tiles and 56 squares, byte-identical. It still applies to every layer except L2, because `solve_window` without a block must not change. After L2 its reference is refrozen.

### L0. The seam checker (checks only)

- **Files:** `terrain3_compare/seams.py`, `test_terrain3_seams.py`, from `seams/checker/code`.
- **Change:** freeze the limit for (e), land creases, before the first block result exists: 0.10 m per m over 10 m, as the checker scout proposed. Judge (a) per edge segment, both ends, not per vertex: one surface can have two real heights at a vertex. Two rules get a reference, the **one-go shell** (L4: the block's shell made in one piece from the same heights):
  - (b) a floor on one side only passes if walls close the opening and the one-go shell has the same. Today the checker fails it, walled or not.
  - (g) fails on a wall on a tile edge that the one-go shell lacks. Without a reference both rules stay as strict as today.
  - Steps on no surveyed line are counted alike on every 2.5 m grid line. The report gives metres per 1,000 m on tile edges and on the other grid lines, so an excess at tile edges shows even if the one-go shell had it too.
- **Also here:** the three new measures of section 6 (land against LiDAR, route status, cluster by cluster) and the fold count, from `seams/review/{landoff,falls,fold}.py`, made into checks with tests. Route status is read from full solves: the review's `falls.py` stops after transport and misses later fallbacks.
- **Tests:** the 39 existing ones, one record with two heights at a vertex, a one-sided floor with and without its walls and with and without the reference, a grid-line step at a tile edge that the reference has or lacks.
- **Shows it worked:** the baseline reproduces (24 of 24 edges fail; the six joint cuts are clean on 12 of 12).
- **May change:** nothing in the solver.
- **Stop:** the baseline does not reproduce on BASE.

### L1. Split `solve_window` (no result changes)

- **Files:** new `terrain3/evidence.py`, `plan.py`, `fill.py`; `build.py` keeps the order and `main`.
- **Interface:** one state object `Work` holds what the closure's locals hold today. The functions run in today's order:

```
evidence(w)  plan(w)  transport(w)  surfaces(w)  land(w)  afoot(w)  outlines(w)  shell(w, out) -> Result
```

  - The land and Faces window's reach past the output becomes a parameter, `past` (6 m by default). Changing `MARGIN` does not widen it, because it cancels out; that voided one scout run.
  - `shell` makes cells, stack and mesh for any `out` inside the plan, and `Result.status` is counted for that `out`.
- **Tests:** each stage callable alone on a synthetic window; `past=6` equals today; `shell` on the whole output equals `solve_window`.
- **Shows it worked:** BASE gate identical; suite as before (451 tests, 2 expected failures).
- **Stop:** any mesh differs. Find the cause; do not accept "equal within rounding".

### L2. Faces: a wall is seen across its own thickness

- **File:** `faces.py`.
- **Change:** for each thin atom LiDAR does not see (`THIN`, nothing in `seen`), the atoms on either side of it are compared with the same plane test and the same `STEP`. If they differ, they are kept apart. It adds "apart" pairs only, never joins. Prototype: `seams/plan/tools/across.py`.
- **Tests:**
  - yard and terrace parted by a 0.5 m strip, with a ramp joining them elsewhere, stay two patches;
  - the same result in a small and a large window;
  - a thin strip on level ground still joins;
  - a strip wider than `THIN` behaves as today;
  - two thin strips side by side, together still thin, act as one strip. The prototype compares only the two neighbours of one thin atom, so it fails this; the fix is to take touching thin atoms as one while their union is still thin (not prototyped);
  - two atoms that L2 parts but that touch level elsewhere, as at the witness (0.24 m of contact): they stay apart, and the false wall is no longer than that contact. Its length is reported per tile;
  - each test fails without the rule where it should.
- **Shows it worked:** the fold count (section 2) rises in no tile against BASE, alone on the 300 census and 96 region tiles and in block mode on the two blocks; what is left is listed with its places. It holds in the prototype on the seven block tiles. w1031507399 is one witness: 1,032 to 0 points at 60 m.
- **May change:** today's single-tile results. In the prototype 11 of 14 single tiles gained such pairs, 1 to 11 each. So this layer passes gate G2 (run G, section 6) on its own.
- **Stop:** a stratum gets worse on any kind, or the fold count rises in a tile. Rework once. If it still fails, use the rule in block mode only and report that.

### Gate after L2: is the block solve good enough to build on?

Runs W0 and B0 (section 6). They need only L1's `past` and L2, as the test in section 2 did. **L3 to L7 may be built meanwhile, but none lands until this gate passes.**

- Trace every new street cluster (+2 on each block at 60 m), the routes listed in section 2 and the 5 m2 in 60_62.
- **If the 60 m window is at fault** and no general rule fixes it: give the blocks a 6 m rim. All 8 judged edges lie inside a block, so the window past the rim does not touch them. With L2 and 6 m both blocks have exactly today's clusters (2 / 26 / 93 and 3 / 46 / 106), though not today's points. The wide rim then goes to CP2b, where two plans must meet.
- **If deciding once is at fault:** stop and report. L3 would build on it.

### L3. One plan per block

- **Files:** new `terrain3/block.py`; `spikes/records.py` (`read_box` in tile metres).
- **Interface:** `solve_block(tiles, records, past=60.0, margin=150.0) -> Block(work, results={(i, j): Result}, records={edge: EdgeRecord}, report)`.
- **Change:**
  - **Tile metres.** Records are shifted by the map's origin and LiDAR is sampled at whole tile metres, so land nodes and the 2.5 m grid lie exactly on tile edges. The verdict is attached before the shift and its points are shifted too. Meshes are shifted back on output.
  - **Once per block:** routes, cuts, groups, support, ownership, Faces, land regions, surfaces, `two`, levels, platforms, subways, flights and outlines.
  - **Heights:** still one transport fit and one land fit per block. This is scaffolding and also the reference J for L5 and L6.
  - **Shell:** once per tile, from the shared functions.
- **Tests:** the shift there and back is exact on the 0.01 m grid the records are snapped to (float64 cannot promise it for any number; the solver works wholly in tile metres and converts once, on output); a one-tile block with `past=6` in the map's frame equals `solve_window`; all tiles of a block carry the same ids and levels; no decision is taken in the per-tile part (a test that makes the planning functions raise there).
- **Shows it worked:** on the 8 edges, floors of the same surface or land region agree within 1 mm. What remains is listed as edge vertices, level changes without a wall, or one surface at two heights: L4's work.
- **May change:** nothing in today's path. Block results differ from today by the grid's phase, the wider window and the shared decisions; section 6 measures these apart. The second grid phase (run F2) needs the frame's origin as a parameter, for one-tile blocks only.
- **Stop:** over 10 m of the 8 edges still disagree by more than 1 cm for any other reason. That would be a decision still taken per tile: find it before L4.

### L4. The edge itself: vertices, records, walls

- **Files:** `solid.py`, `ground.py` (`at`, `meet`), `block.py`; `EdgeRecord` as in `seams.py`; a minimal `write_tile` in `payload.py`.
- **Interface:** `cells(lines, window, edge=None)`, `compile_(cells, stack, crest, edges=None)`. With `None`, both are today's code. `block.shell_whole()` makes the one-go shell for the checks.
- **Change:**
  - **Vertices.** All outlines, the 2.5 m grid and the tile edges are cut against each other **once per block**, snapped to 0.01 m. Each tile takes its part of that finished net. Cutting each tile's clipped outlines on their own is not enough: on 20 random line sets 177 of 8,129 cells came out different from the block cut whole, about 80 % of them not touching the edge. With the net made once, all 8,126 cells and their triangles were identical (`revise/onego.py`, synthetic lines).
  - **Rounding.** Heights are rounded to whole mm at every vertex on a tile-edge line, in every cell that touches it, also at one point only. Otherwise 0.5 mm slivers appear inside the earlier tile. The one-go shell rounds the same way.
  - **Record.** The earlier tile (A, then B, then C) writes, per segment, its open spaces from below: floor height, tag and kind, ceiling height and owner.
  - **Later tile.** Where tags match within 1 mm it takes the record's height. For everything else it uses `compile_`'s own rule: where one side is open and the other solid, a wall, lining or kerb. It builds all of them, whichever side is open. A floor on one side only is therefore allowed, for example the end of a subway floor at 60_62 / 61_62, 209.9 m.
  - **Seam conflict:** only where the result differs from the one-go shell. That fails the run.
  - **Land at the edge.** `at` ignores a missing neighbour whose weight is zero; `meet` looks at every region touching an edge point, not only those with cells in this tile.
  - **`write_tile`, minimal.** A tile's file holds exactly what that tile emitted. Today's `write` deals triangles by their middle, so a wall on an edge can land in the neighbour's file or be lost.
- **Tests:**
  - tiles compiled A then B give the same triangles as the one-go shell: flat, deck over street, kerb, storey-high wall, subway under land, a floor that ends on the edge;
  - the net made once gives both tiles the same edge vertices; two separately clipped line sets are also tried and reported, for U6;
  - a wall on the edge is in exactly one file, the later tile's; the height read at an edge point is the same from both files;
  - a planted difference from the one-go shell raises;
  - a corner of four tiles, and a cell with two edge segments.
- **Shows it worked:** on both blocks the merged tiles equal the one-go shell triangle by triangle, with owner, kind and level; (a), (b), (c), (e) and (g) pass. The logic for later tiles is also run on **real mismatched edges** (the 14 baseline tiles solved alone), because on a block all heights come from shared functions and never test it. **First look in the game**; reviewers are told that rails and shading still break at edges until L7.
- **May change:** nothing in today's path.
- **Steps on grid lines are expected.** Floors are chosen per cell, so the solver already puts upright faces on 2.5 m grid lines: 394 and 597 m in the two block meshes, 290 and 407 m of it over 0.3 m. In tile metres the tile edges are such lines, so about 4-6 m on the 2,000 m of block edges is normal (est.). They get no special treatment: cells at a tile edge choose their floors like all others.
- **Stop:** the tiles still differ from the one-go shell after one repair. Then make the cells once per block and deal them to tiles, and record U6 as unproven.

### L5. Land solved per tile

- **Files:** `ground.py`, `block.py`.
- **Interface:** `Land._fit` becomes `rows(region) -> LandRows` and `solve_rows(rows, nodes=None, fixed=None, weight=None)`. Called in sequence they are today's fit.
- **Change:** rows, the FLUSH gate, `sure` and robust weights come once from the block. Each tile solves its square plus 50 m with earlier tiles' nodes fixed. The assembled land is then read by all. Subways and flights are made once after it.
- **Tests:** `test_terrain3_exact` stays bit for bit; a fixed node is returned exactly; any solve order agrees at the edge; a node on an edge or corner belongs to the earliest tile.
- **Shows it worked:** edges still exact. Against J, at most 1 cm at every node LiDAR sees and at most **5 cm in blind ground**, each with its maximum and area. Blind ground is where the problem is: 483 of the 615.75 m of land mismatch. (The spike had under 1 cm at 50 m, on older code.)
- **Deep blind parts.** Every blind component more than 3 m from readable LiDAR that crosses a tile's 50 m halo is counted. The halo grows to hold it, inside the block's plan (the design's guard).
- **What this proves:** elimination and the halo only. Rows, gates and weights come from the block's joint fit, so each tile solves a part of that fit's last linear step. The city will have no such fit.
- **Reported, not judged:** a run with each tile's own weights, and a run with the solve order shifted by one tile (the design's "Order" test: land within 5 cm). Edges must be exact in both.
- **Stop:** over 5 cm anywhere, blind ground included, or a new crease under (e). Try a 100 m halo once, then the design's fallback (a 20 m band of the neighbour's land as soft observations).

### L6. Transport solved per tile

- **Files:** `block.py`; the ownership helper moves out of `spikes/pinned.py`. `fit.py` needs no change.
- **Change:** each tile takes the rows and limits within 150 m, with the block fit's weights frozen and earlier-owned coefficients fixed (anchor at (c - 1)h, b = 60 m). Everything after it reads the assembled coefficients. Working prototype: `seams/audit/shared_plan.py`.
- **Tests:** every coefficient has one owner; a tile that would have to drop a limit fails the block (`solve_window` hides this today as a fallback); crossfall is compared as well as height.
- **Shows it worked:** 0 dropped limits that the block fit keeps; against J at most 1 cm on roads and 2 mm on rail (prototype, heights only: 2.4 mm and 0.26 mm); edges still exact.
- **What this proves:** elimination and the 150 m reach only, for the same reason as L5.
- **Reported, not judged:** each tile's own weights (0.254 m on roads in the prototype) and the shifted order (the design's limit: 1 cm). Edges must be exact in both.
- **Stop:** any contradiction. It means a crossing whose coefficients need one owner. Do not re-solve around it.

### L7. Rails, steps and shading across the edge

- **Files:** `payload.py`, `seams.py` metric (f).
- **Interface:** L4's `write_tile(folder, tile, block)`, completed. The format stays 1.
- **Change:** rails, bed and railings are cut exactly at the edge; sleepers are spaced from the route's own start; a flight has one tread rhythm across tiles; no riser stands on an edge; normals use the neighbour's floors; no triangle is dealt out by its middle.
- **Tests:** a track, a flight and a railing across an edge; normals within 1 degree; (f) reads the written files and fires on planted faults.
- **Shows it worked:** (f) exact on both blocks.
- **May change:** nothing in `write`.
- **Stop:** (f) needs a decision the block does not hold. Add it to the plan object, never to `payload.py`.

### L8. The CP2a run

No new solver code: the runs, the judging and the game views of sections 5 to 7, and an update to `docs/terrain-v3-city.md`.

## 5. When CP2a passes

On both blocks, each with its own plan:

- (a), (b), (c), (e), (f) and (g) pass on all 8 edges; 0 seam conflicts; no wall on a tile edge that the one-go shell lacks;
- 0 dropped limits in any tile that the block fit keeps, and the L5 and L6 limits against J are met, the 5 cm limit in blind ground included;
- the run is repeatable: two runs give the same bytes;
- every run of section 6 passes;
- in the area shown in the game, **every new fault cluster over 0.5 m against BASE is fixed or accepted by name**, whatever brought it.

**Then the harder case:** one plan over the nine tiles i 59-61, j 61-63. It holds both blocks, has 12 interior edges and 4 corners, and gives one version of 60_62. It must pass the same seam checks, and it is what the game shows.

Told, not judged: open edges inside tiles (226 m in 60_62 today, mostly 1 mm hairlines), the count of steps on no surveyed line (tile edges and other grid lines apart), the own-weights and shifted-order runs, and (d) deck ends, which CP2a does not ask for.

**CP2a then proves the seam mechanics only.** L5 and L6 prove elimination and the halo, given a joint fit to take rows and weights from. CP2a does not prove that tiles can be solved without that fit, nor that two separately planned blocks meet.

**The rim of the nine tiles** is a block tile against a BASE tile. That is a new kind of edge, not today's mismatch, so it is measured with `seams.py` and told.

## 6. How regressions are judged

Byte identity guards today's path. For block results, every tile moves, so they are judged by faults and by distance to the photo mesh.

**References (BASE):**

| Set | Track / street / footpath clusters |
|---|---|
| Census 300 (g3r-300) | 177 / 600 / 933 |
| R1 + R2, 96 tiles | 101 / 320 / 1,095 |
| 56 squares | 30 / 95 / 262 |

Photo mesh, open streets, p95 and share over 0.5 m: R1 0.276 m and 2.41 %; R2 0.199 m and 2.30 %. Decks over 0.5 m: R1 6.2 %, R2 32.0 %.

**Each run is judged against the one before it, never all against BASE.** Every change is then seen alone, and the grid moves in one step only.

| Run | What it adds | Judged against | Frame | Sets | When |
|---|---|---|---|---|---|
| G | L2 on today's path | BASE | map | all three + photo mesh | L2 |
| W0 | the 60 m window, tile by tile | G | map | census, R1 + R2 + photo mesh | gate after L2 |
| B0 | one window per block (R1 as 16 blocks, R2 as 8) | W0 | map | R1 + R2 + photo mesh | gate after L2 |
| F1 | tile metres | W0 | tile | census, R1 + R2 + photo mesh | after L3 |
| F2 | a second grid phase, 1.25 m off in x and y | F1 | tile | census, the blocks' seven tiles, R2 + photo mesh | after L3 |
| B1 | L3's blocks | F1 | tile | R1 + R2 + photo mesh | after L3 |
| P | heights per tile, edges and records (L4 to L7) | B1 | tile | R1 + R2 + photo mesh | L8 |

The seven tiles of the two blocks also run in F2, so the noise is known where the seams are. From F1 on, the window is 60 m or whatever the gate after L2 settled. The platforms block is one of R1's 16; the Wilsonova block is not, so it is added to B0, B1 and P.

**Rule for G, W0, B0, B1 and P (same grid phase, so no noise to excuse):**

- The G2 rule: no stratum (census) or region (R1, R2) gets worse on track, street or footpath.
- **Cluster by cluster, not net.** Every new cluster over 0.5 m is fixed or accepted by name; smaller new ones are listed with their place. A net count would have hidden w1031507399: 5.4 m of error, but +4 on 1,095 footpath clusters.
- **Land against LiDAR.** Open land (level 0, outside buildings, LiDAR not steep) more than 1 m off, in m2. No tile may gain; each patch that does is fixed or accepted by name. 60_62 would fail this today (+5 m2).
- **Route status,** in metres inside each tile: `fallback`, `blind`, `not drawn`. No tile may gain `fallback` or `not drawn` metres; `blind` is told. Metres inside the tile, because the count of chains grows with the plan's area.
- Photo mesh: no class worse, and open streets still meet the bar.

**Rule for F1, written before any run (proposed; it is frozen with L0).** Moving the grid moves small faults both ways, and smaller changes than this have failed G2. So for each kind and set, with n+ new and n- gone clusters:

- n+ - n- is at most 2 x sqrt(n+ + n-), which is what chance alone would give about 98 times in 100 (est.);
- F2 against F1 passes the same test. If it does not, the test is too narrow or the grid matters more than thought: stop and report;
- land over 1 m off and the photo-mesh figures get worse by no more than F1 and F2 differ, and open streets still meet the bar;
- no new `fallback` or `not drawn` route in both F1 and F2;
- a new cluster over 0.5 m in **both** F1 and F2 is real: fixed or accepted by name. In one of them only it is noise and listed.

F1 and F2 never excuse anything in another run.

**Other points**

- **Squares** are solved as their own windows, so they judge G only. For P, the R1 result is clipped to the squares and compared with BASE clipped the same way (told).
- **Where floors moved:** the area that moved over 5 cm between P and BASE, split into within 60 m of a tile edge and further in. The 20 largest moves get views.

**Cost (est.), at 6 workers:** batch 1's full gate took 1,388 s (23 min). A 60 m window took 1.8-2 times as long to solve as a 6 m one on the two blocks.

| What | Machine time |
|---|---|
| G | 25 min |
| Gate after L2: W0 and B0 | about 1 h |
| F1, F2 and B1 | about 1.5-2 h |
| P | about 0.5 h |
| BASE gate before each of L1 and L3 to L7 | 6 x 23 min, about 2.3 h |
| **Together** | **about 6 h** |

The first version's 5-7 CPU-hours for its three runs was too low. The other workflow may hold 6 workers, which stretches this. No city build.

## 7. In the game

**Maps.** All-V3 clones only, with round 7's surfaces (`surf5/r7/code`) on a server of our own. Round 7 draws no skirt between two solved tiles, so an open seam cannot be hidden.

- **Station:** the nine-tile plan with BASE tiles around it. The 61_63 clone lacks 59_61, so this map is new.
- **72_42, 61_63, 53_59, 53_64, 86_72, 61_75:** each existing clone with the 3x3 tiles round its key tile replaced by one block plan. All four edges of the key tile are then inside a plan.
- **For comparison:** the same maps with BASE solves in those nine tiles. The `half` map is left out: with every tile solved it has no seam of its own.
- **Known limit:** the outer rim of the nine tiles is not joined. Its gaps are measured (section 5), and every sheet marks which edges are inside.

**Views.** Cameras are fixed in world coordinates and saved once (as in `mix8/adv/tools/shoot.js`), so both versions are shot from the same point.

| Set | Views |
|---|---|
| Seams | the worst place on each interior edge, the 10 worst of the baseline and all corners: along the edge both ways at 1.6 m, across it from both sides, from above at 30 m and 100 m |
| Regression set | the 74 spots of `regress/set.json` outside `half`, shot once on the BASE maps as the all-V3 reference |
| Layer witnesses | w1031507399 and the other routes of section 2; the largest pairs L2 leaves; the land 8.3 m below LiDAR in 60_63; the 20 largest floor moves |

**Numbers.** `seam.js` on every interior edge, all levels, not only the ground; and round 7's see-through scan. Interior edges must read 0 m. Today the scan has 75 m on 72_42, 120 m on 61_63, 34 m on 53_59 and 82 m on 53_64.

**Judging.** Two reviewers on images only: no white band, step or straight line on the tile grid, at normal top-down zoom and at eye height; no regression spot worse than its all-V3 reference. The seam views are compared with the photo mesh where it is cached (R1, R2). Where the tiles differed by metres, imagery must say which level is right:

- 60_61 / 61_61 at 222-236 m
- 60_62 / 60_63 at 50-53 m
- 60_63 / 61_63 at 217-248 m
- 61_63 / 61_64 at 86-88 m
- 61_62 / 61_63 at 179-215 m
- 53_59 / 53_60 at 39-50 m
- 71_42 / 72_42 at 221-227 m

An exact seam at the wrong height is still a fault. A place without imagery stays unverified.

**When:** after L4 (station map, seam views) and after L8 (everything).

## 8. Who builds what

One owner per file. Work starts once batch 1 has landed; its code overlaps `ground.py`, `solid.py` and `build.py`.

| Agent | Owns | First wave, in parallel | Then |
|---|---|---|---|
| 1 Core | `build.py`, `evidence.py`, `plan.py`, `fill.py`, `block.py`, `spikes/records.py` | L1 | L3, L6, joining L4 and L5 |
| 2 Ground | `faces.py`, `ground.py` | L2 with its new tests, then L5's split into rows and solve | L4's `at` and `meet`, L5 |
| 3 Solid | `solid.py` | L4's `cells` and `compile_` on synthetic tiles | L4 on the blocks |
| 4 Checks | `seams.py`, judging tools, gates | L0, the three new measures, the fold count, the rule for F1 | G, then W0 and B0, then F1, F2, B1, P |
| 5 Payload | `payload.py` | `write_tile`, minimal, for L4; L7 on synthetic tracks and flights | L7 on the blocks |
| 6 Game | maps, cameras, sheets | cameras and BASE pictures | views after L4 and L8 |

- **Landing order:** L0, L1, L2, **gate W0 + B0**, L3, **runs F1, F2, B1**, L4, L5, L6, L7, then P in L8. The BASE gate runs before each lands. If the gate after L2 fails, nothing later lands, however finished it is.
- **Who traces:** agent 2 traces the gate's new clusters, with agent 4's lists.
- **Each layer** gets an adversarial check by an agent that did not build it, including mutants of its new rules.
- **Limits on code:** no place names, coordinates or V2 heights (the existing test covers the new modules). No layer adds a LiDAR read under a deck, a roof or in a tunnel.
- **Block tiles stay out of batch 1's tile cache.** Its keys do not know the neighbour's record.

## 9. Plan sections followed, and departures

Followed: "The seam rule" (ownership, fixed values, edge record, A then B then C), "Seam and locality checks", Lane S and CP2a, "Payload rules at the edge".

| Departure | Why |
|---|---|
| No `atlas.py`, `city.py`, `store.py` or Phase 1. One plan per block, in memory | The smallest route to the seam mechanics. The tile-side code takes the plan as input, so it carries over to the atlas |
| CP0 and CP1 are not passed first | The owner has started the seam work now. Footpath work (Cause B), G3 and the atlas pass order remain owed |
| Robust weights are frozen from the block's fit | Both routes in the plan were tried and failed or were reverted. With each tile's own weights, roads were up to 0.254 m off |
| Faces is repaired before it is shared | Section 2 |
| Land runs before subways and flights; none of them owns land nodes | That is the code's real order; land never reads them. It settles that half of U9 |
| Heights are compared on the edge, not 1 mm inside | Otherwise a 1:1 slope reads as a 2 mm fault |
| A height difference over 1 mm in one surface becomes a wall, not an error | Floors are chosen per cell, so real steps exist inside one surface |
| Format 1 stays | A new format is not needed for exact edges |
| (g) compares with the one-go shell, not with zero | Floors are chosen per cell, so steps on grid lines exist everywhere, and tile edges are grid lines. Owner decision |
| A floor on one side only is no conflict by itself | A subway floor really ends on an edge at 60_62 / 61_62 |

**U6** (do two separately clipped line sets give the same vertices?) is measured in L4 but no longer relied on: the net is made once per block. **U8** is tested in L6 and **U9** in L5. **U22** (two crossings off by 1.07 and 3.85 mm) can no longer open a seam, because both tiles read the same coefficients; its cause stays unknown. **U7** gets timings from the nine-tile plan. **U18** stays for CP3.

**Kept as they are:** fix 2 (graded deck outlines, 48791312e) stays in, because every baseline includes it, although it failed its own gate.

**Left for CP2b, the largest open question:** over what area decisions are taken, and whose weights count, so that two plans meet. Section 2 shows that today they do not. With it go rows and weights without a joint fit, and edge vertices without one shared net.

## 10. When to stop altogether

- The gate after L2 fails for a reason that neither a general rule nor the 6 m rim removes.
- Two repairs of one layer fail its gate: stop and report. Do not add a third rule.
- A fix needs a place, a coordinate, a V2 height or LiDAR under a structure.
- After L4 the edges are exact but the game still shows a band on an interior edge: the payload or the loader is at fault. Find it before L5.
- The nine-tile plan takes over 30 min or 20 GB: keep the two blocks for CP2a and show them on separate maps. (Wilsonova with a 60 m window took 382 s in one process on HEAD, 62 s of it for the decisions.)

## 11. For the owner

**ANSWERED by the owner, 26 December 2026: yes to both.** CP2a only counts steps on no surveyed line and fails just the walls a tile edge itself causes; the class-priority rule gets its own layer and gate afterwards.

Both decisions are about steps that stand on no surveyed line. They change what CP2a asks for, so they are yours.

**1. May the class-priority rule move out of CP2a?** The city plan asks for it there: within 0.20 m the softer floor takes the harder one's height, and a step on no surveyed line is a fault. It is not built, it would change floors everywhere, and none of the measured seam mismatch is put down to it. **I recommend yes:** CP2a only counts such steps, and the rule gets its own layer and gate afterwards. If you want it kept, it becomes a layer after L7 and CP2a waits for its gate.

**2. May CP2a count only the walls that the tile edge itself causes?** The city plan asks for 0 walls on a tile edge that stand on no surveyed line. The solver puts small steps along its 2.5 m grid everywhere, and a tile edge is one of those grid lines, so about 4-6 m on the 2,000 m of block edges would fail (est.) even with a perfect seam. **I recommend yes:** the edge passes if the tiles together are exactly what the block gives when made in one piece. Those steps are still counted, at tile edges and elsewhere, and the class-priority rule is what would remove them. If you want 0 kept, CP2a has to wait for that rule.

**To know, no answer needed:** moving the grid onto the tile edges is judged by a statistical rule instead of "no stratum gets worse" (section 6, F1). In the area shown in the game every new fault over 0.5 m is still fixed or brought to you by name.

**May come later:** if the gate after L2 leaves named faults that no general rule fixes, you would be asked whether to accept them.

## 12. How the review's changes were handled

| # | Change | Handled |
|---|---|---|
| 1 | Judge the block reference first | Done: gate after L2 (W0, B0). Added a way out, the 6 m rim |
| 2 | Fix the reference and the noise rule | Done, with a different chain. The review's own change 1 needs W and B in the map's frame, before tile metres exist, so W0 is judged against G and B0 against W0; the grid then moves once, in F1. B1 is judged against F1. Same principle: every pair but F1 shares one grid phase |
| 3 | Three more measures | Done, in L0 and section 6. Land rule: 60_62 would fail it today by 5 m2, so patches may be accepted by name, as clusters may |
| 4 | General acceptance test for L2 | Done. Measured per tile: no tile rises, alone or in its block |
| 5 | (g) against the one-go shell; drop the remedy | Done. It needs the outlines cut once per block: with separately clipped outlines the shells differ. Second owner decision |
| 6 | Name the writer | Done: minimal `write_tile` in L4 |
| 7 | Say what L5 and L6 prove; blind ground | Done |
| 8 | One-sided floors | Done, in L4 and in the checker (L0), which failed them always |
| - | Shift test, real edges for the later tile, nine-tile rim, rounding, class priority | Done: L3, L4, section 5, L4, section 11 |

**Not checked for this version:** no imagery, no solver change built, no judge run repeated. The net test uses synthetic lines, not a real block. The thresholds for F1 are proposals.

## 13. Owner's decisions of 27 December 2026

These replace the acceptance rule of section 6 for any change that moves floors.

1. **Two-part rule.** Track and streets: every new or grown measured fault over 0.5 m and every new fallback stretch is fixed or named to the owner with a picture; nothing is netted. Footpaths and land: nearer the photo mesh over more area than further, the area over 1 m off must not grow, every new footpath fault over 1 m is named. A small noise floor was not put to the owner.
2. **A fallback is told only on the stretch with no room.** The baseline is told again in the same step.

Route 1 or 2 (build/ev-review/REVIEW.md, section 4) is not decided: it waits for the photo-mesh test of the Faces prototype (build/fx-*).

## 14. Next round (owner, 27 December 2026)

The owner asked that Fable plans the next round from everything gathered so far, including the earthonline session. Fable starts when both running workflows are done (build/fx-check, build/land-review). Inputs: build/ev-*/ , build/fx-*/ , build/land*/ , build/trace, build/refute, causes/CAUSES.md, audit/AUDIT.md, earthonline/earthonline-prior-art.md and earthonline/seam-test-results.md (scripts beside them).
