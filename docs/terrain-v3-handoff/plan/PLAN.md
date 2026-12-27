# Next round: walls judged on the surveyed line, land as one sheet, then owned edge values

27 December 2026. Base: the worktree's HEAD `d20026251` (section 2, row N0). S is `$S/seams`. This plan replaces `S/next/PLAN.draft.md`. It was corrected from two reports: a probe that sketched the design and measured it (`S/next/probe/REPORT.md`) and a critique of the logic (`S/next/critique/CRITIQUE.md`). Numbers are measured by the lane cited unless marked "(est.)". The probe's code is throwaway sketches, not the solver change. No place was compared with Google Maps or Street View for this plan. IPR's photo mesh was used where stated. Every place named is **unverified**.

Names: **G** is today's solve (each tile alone, ground read 6 m past the tile). **AF** is the Faces prototype with a 25 m lattice. **S** is G with slivers cured. **T** is S on the tile-metre grid. **N** is the solve this round builds. **B** is N with owned edge values. A **station** is a point on a surveyed line where a wall is judged.

## 1. Summary for the owner

- **What is wrong today.** Two neighbouring tiles decide separately where the ground has a wall and how high the land is. They see different amounts of the same wall, so they decide differently and the edge between them opens.
- **What we learned before.** A prototype that decides each wall from nearby data is nearer the photo mesh than today on about two thirds of the area that can be judged. It cannot be finished as built, because it cuts the map into 25 m squares and a fifth of its walls move when the squares move.
- **What the probe showed today.** The same idea without squares was sketched and measured. A wall is judged every 2 m along the surveyed line, from the ground within a few metres.
  - Two tiles then find the same walls: 0 m differs on 25 edges, where today the three known bad edges differ by 35, 0 and 77 m.
  - They are better walls. Against the photo mesh, false walls fall from 700 m (today) and 134 m (prototype) to 16 m, and missed steps from 64 and 36 m to 22 m. The photo mesh could judge only 386 m of step, so this is a small sample.
  - Land fitted as one sheet, read 50 m past the tile, agrees at the edge to under 1 mm on all 18 edges tested, if both tiles are given the same street and track heights.
- **What the probe refuted.** I had planned a special job for areas with no evidence, such as ground under a large building, and assumed they are mostly under 60 m. They are not: areas over 60 m hold 82 % of that ground. But the special job was also not needed, because the one sheet already agrees there. It is now only a fallback.
- **What the probe found wrong.** The one sheet makes about 1,100 m2 of new bad ground on 16 tiles, half of it within 3 m of a deck or roof and mostly too low. The design now has a rule for the edge of a deck or roof. That rule is not tested yet, and it can stop the land design.
- **What is honest about exact seams.** Walls and land that agree are only the first half. The second half, where each edge height gets one owner and the neighbour copies it, was never built. The draft said it was "already rehearsed"; that was wrong. Only a small part was rehearsed (street and track heights on a shared plan). The second half is new, unproven work, and it needs one shared record of all street and track decisions for the nine station tiles first.
- **What you get in the game.** First a "before" map of the nine station tiles with today's solve. Then the new solve on the same tiles, with every edge marked as not yet exact. Exact edges, with rails and shading across them, come at the end.
- **What this round will not do.** It does not by itself meet the absolute bar. Today the two blocks have 26 and 46 street fault clusters and 2 and 3 track clusters. The plan now keeps a ledger of every one of them with its cause, and tells you after each stage which are gone, which are named and which wait for the city-wide step.
- **What I need from you.** One confirmation and four decisions (section 8).
- **Cost (est.).** About 13 builder lanes and 8 checking lanes of agent work, and 16 to 19 hours of computer time at 4 processes. No city build, no deployment, no commit without your word.
- **When we stop.** If the deck-edge rule cannot bring the new bad ground under today's, if real walls are lost against the photo mesh, or if the names left for streets and track exceed the limit set from the noise run, the route stops and you get the station-only alternative (route 2) to decide.

## 2. What each criticism changed

| # | Criticism | What changed, or why not |
|---|---|---|
| P1 | Walls agree only when decided out to tile + 72 m; reach adds up to 92 m | 3.1 and 3.5: walls are decided to tile + 72 m and records are read to tile + 100 m. Step 2 tests 100 against 150 m |
| P2 | Limits (c) and (e) of step 2 fail as written; 40 % of walls cross unseen strips and no ruler sees them | Design: a run's end is placed between stations where the step crosses the end bar, so a shift of stations moves it less (est.). Limits restated before the run (step 2). The strip test is added. The steepness condition is kept (N4) |
| P3 | Evidence-free areas are large, and the job was not needed at a 50 m halo | Design changed: no M, no bounded and wide jobs. The sheet with a 50 m halo is the rule. A job per area is a fallback only if an edge exceeds 5 mm (step 5) |
| P4 | The FLUSH gate is harmless only with a rim rule; rim heights must be shared | 3.2 states both rules. Step 5 measures the edge once with shared rims and once with each tile's own |
| P5 | New bad ground beside decks and roofs; "undecided cuts nothing" is unsafe there | Design changed: the cover-edge rule (3.1 rule 5). Step 4 has a stop measure on ground within 3 m of a deck or roof |
| P7, N0 | HEAD is `d20026251`; the six patches are committed | Step 0 and D1 are dropped. The owner is asked to confirm the commits were by his word (section 8). The line references to `faces.py` hold |
| P8, B6 | Held-out tiles leak: the count was wrong, they were used early and more than once, and the probe has read some | Section 5 "Tiles": redrawn. The old held-out set is renamed "not used for thresholds". A fresh draw that no lane has solved is added. Steps 3 and 6c stay on tuning tiles; repairs happen only in step 6 |
| B1 | Step 6 required what step 8 delivers | Step 6 requires only walls at 0 m. Floor count, level, owner and surface are told there and are step 8's go |
| B2 | Decisions between "walls agree" and "seams exact" had no step | Step 8 is one decision record for the nine tiles with everything listed in 3.4. Its go is parity at 0 m on all 12 edges before any value is fixed |
| B3 | "Already rehearsed" was false | Section 1 corrected. Step 9 is costed and listed as new, unproven work |
| B4 | The bounded rule missed most areas; the job's inputs differ per tile in part A | Followed in part: the bounded variant is dropped. Not followed: making the job the rule for every area that crosses an edge. The probe, which is newer and measured the land itself, found at most 1.4 mm without jobs. The crease check is kept for the fallback. The final edge run is after step 8, as asked |
| B5 | The weighed part stays open under D2 even for AF | The plan no longer waits for a pass that cannot come. What happens to an open item is decision D4 |
| B7 | "Same sign for each class" is noise | Sign rule only for footpath and land. Streets: stop only if the whole range over blocks lies below one half. Track and decks: direct comparison with G and named places |
| B8 | Tile metres came after the full gate | New step 3b: tile metres after slivers, judged with a second grid phase. N is built and gated once on the final grid |
| B9 | Step 10 could not pass with rails and shading parked | Rails, steps and shading across edges are step 10 of part B. If it fails, the claim is "exact floors" only, and said so |
| B10 | No step led to the bar | A ledger of absolute faults in the nine tiles: written in step 1, updated after steps 6 and 11 |
| B11 | Noise tests varied the wrong thing | A station-shift run in steps 2 and 6. N' is split in two: window alone, record reach alone |
| B12 | Step 3 contradicted itself | Every new street or track fault is fixed or named. The 80 % is a progress figure |
| N1 | The third witness lies outside the nine tiles | For part B the witness with blind ground is 59_63 / 60_63 (79.75 m blind, 38.25 m over 0.3 m). 61_62 / 62_62 stays a witness for part A as a pair, and stays open at the rim in part B |
| N2, N3 | The LiDAR ruler can hardly fail; nothing was said between 668 and 890 m | The LiDAR ruler is a bug check. The photo mesh decides, with numbers written first (step 2 (d)). Between go and stop: one retune, then a decision |
| N4 | Rule 4 dropped AF's steepness condition | Kept: over 0.6 m a metre |
| N5 | "20 names" had no basis | Set from the station-shift run in step 6, frozen before N is judged |
| N6 | Step-to-step judging lets small growth add up | G to N and G to B are also judged once |
| N7 | The covered-way check treats footpaths as strict | The owner is told (section 8, "told, not asked"). Those names are counted apart |
| N8, N9 | Cautions of fx-check left out | Facts 6 and 2 now carry them |
| N10 | Whole straight pieces in the store | Closed: read in `records.read_box` and confirmed by the probe's station keys. One test is kept |
| Drop | 240 m record read; second wall witness; bounded job | All three dropped. The second witness comes back only if step 2 shows missed walls it would catch |

## 3. What we know that steers the plan

| # | Fact | Source |
|---|---|---|
| 1 | Sharing decisions in blocks is about equal to today in quality, and two block plans still disagree in their shared tile by up to 2.65 m. | ev-review |
| 2 | Deciding walls from nearby data works on a lattice: AF is nearer the photo mesh on 65 % of the judged area outside buildings (58-71), streets 69 % (51-81). fx-check cautions that this does not carry over by itself to a design without a lattice. | fx-check |
| 3 | The 25 m lattice is the blocker: 22 % of wall length moves with it. | fx-causes, fx-check |
| 4 | The share-of-length rule in `faces.py` opens a real seam of 1.19 m; dropping it alone makes another edge worse. | seam test |
| 5 | Station walls are the same from two tiles: 0 m differs within 5.5 m of 25 edges, and 0 of 7,551 m in the 100 m band when walls are decided to tile + 72 m. Decided only to tile + 50 m, 9 of 25 edges differ by 1.8 to 29.5 m. | probe 2 |
| 6 | Station walls are better by both rulers (section 1). AF's lost walls are real losses where the mesh can tell (10 to 0), but that counts fault points only; round one of them AF is nearer on 60 m2 against 27. | probe 3; fx-causes; fx-check |
| 7 | 40 % of station wall (20.8 of 52.3 km) crosses an unseen strip. Of 4,597 m tested against the photo mesh, 956 m could be judged: 843 m abrupt, 14 m with no step. | probe 3 |
| 8 | Bars moved by 10 % move 5.2 to 5.7 % of wall length; stations shifted by up to 0.5 m move 7.5 %. Mostly walls of 0.35 to 0.7 m. | probe 3 |
| 9 | 6.8 % of open line is undecided; only 1.3 % has neither a building nor a deck within 12 m. In 60_62, 4,170 of 6,957 m is undecided, nearly all under roofs and decks. | probe 3 |
| 10 | Evidence-free areas over 60 m are 229 of 1,236 but hold 82 % of that ground; the largest is 424 m. 95 % or more lies under buildings (est.). | probe 4; critique B4 |
| 11 | One sheet of land, two tiles, shared rim heights: largest edge difference 0.914 m at a 6 m halo, 0.175 m at 20 m, 0.063 m at 30 m, 0.0008 m at 50 m (11 edges), and 0.8 mm on 8 more edges picked for large evidence-free areas. Without the rim rule, 25 nodes differed by up to 6.7 m. | probe 5 |
| 12 | Part of the long reach the seam test found comes from `Faces` patches, which go. Today's `Land` adds more that nobody traced. | probe 4 |
| 13 | The sheet beats G where G and AF differ (land 1,372 to 377 m2, footpath 2,059 to 319). Where they agree, land over 1 m off rises from 673 to 1,181 m2 and footpath from 90 to 297. About 1,100 m2 is newly bad; 557 m2 within 3 m of a deck or roof, 501 of them too low. 16 tiles, not a random sample; the sketch had no deck rule, pins or route heights. | probe 6 |
| 14 | 10 of AF's 27 new street and track clusters are cracks from slivers 1-2 cm wide. G has them too, and any change moves them. | fx-causes |
| 15 | One shared Faces plus fixed values still leaves 148.75 m over 1 cm (worst 6.15 m). With all decisions shared it is 26.5 m, until edge vertices are stored as values. The ownership plan is the main cause on 55 m, on five edges inside the nine tiles. | CAUSES; critique B1, B2 |
| 16 | With one transport plan and frozen weights, tiles with fixed neighbour values agree with the joint fit to 2.4 mm on roads and 0.26 mm on rail. L4 to L6 were never built. | AUDIT 4, 7 |
| 17 | Street clusters still move with the window through route chains and street groups; one cause was over 60 m away. Subways, platforms and flights are made per window (0.068 m on one edge). | ev-faces; fx-check; TRACE; seam test |
| 18 | The photo mesh judges about a quarter of moved ground and nothing covered. For G to AF the unjudged ground moved over 0.5 m (footpath 3,663 m2, land 12,340 m2) exceeds the margin (2,272 and 2,058 m2). | fx-truth; critique B5 |
| 19 | A random split of blocks disagrees in sign for decks in 56 % of draws and streets in 7.5 %; footpath 0.3 %, land 0 %. | critique B7 |

## 4. The design

### 4.1 Walls, judged on the line (replaces `Faces.__init__` lines 85-150)

1. **Stations on the surveyed line.** Every straight piece between two surveyed vertices gets stations at most 2 m apart, placed from the piece's own end points in a fixed order. A station's place is a fact of the survey.
2. **The step at a station.** LiDAR is read on each side in a box 5 m across and 4 m either way along the line, more than 1 m from the line, on ground reachable without crossing another surveyed line. Not under a deck, not in a survey building, not where LiDAR is a smear. Each side's height is today's `plane` fit.
3. **Start bar and end bar.** A station over 0.7 m starts a wall. The wall runs on through stations over 0.35 m, up to 20 m from a starting station. **Changed:** the run's end is placed between the last station over 0.35 m and the next one, where the step crosses 0.35 m by straight interpolation. The share of length and the 2 m rule are gone.
4. **Unseen strips.** Where one side has no readable LiDAR, the station looks across the strip, up to 12 m. If the two seen sides differ by over 0.7 m **and by over 0.6 m a metre across the strip**, the strip is a wall's thickness: the wall stands on the low side's line and the strip goes with the high side.
5. **Undecided stations.** A station with no seen ground on one side within 12 m is undecided.
   - **Cover edge (new).** If the unseen side lies under a deck or roof, or in a survey building, the line there becomes a cover edge. The land sheet is cut along it, so open ground is fitted from what was seen and covered ground takes its heights from its own rim and from the survey. No wall is claimed. A face is drawn only if the two sides come out over 0.35 m apart, and its length is reported. The deck's or roof's outline comes from the records within the same reach, so the decision stays local.
   - **Open (1.3 % of line).** With neither a building nor a deck near, the station cuts nothing and is counted.
6. **No bars between patches, no merge order.** A wall is a stretch of line.
7. **Reach.** Walls are decided out to tile + 72 m (the 50 m land halo plus 20 m of run plus 2 m). Records are read to tile + 100 m.

### 4.2 Land, fitted as one sheet

- One fit per tile on the tile-metre grid (step 3b), over the tile plus 50 m, for all ground the transport does not own. Smoothness rows join grid neighbours except across a wall stretch, a cover edge, a LiDAR face (as today) and between ground open under a deck and ground solid up to it (the PIN rule).
- **Rim rule 1.** Every height on the rim of a street, pavement or track comes from the transport solve. In part B that is the shared decision record; in part A it is each tile's own, and the difference is measured.
- **Rim rule 2.** A piece of land with no evidence but its rim takes the rim's height. It never falls back to a height that depends on the window.
- **No job for evidence-free areas.** They are part of the sheet. Fallback, only if step 5 finds an edge over 5 mm: each area that crosses a tile edge is fitted once from its own read of a 20 m ring, whatever its size; tiles only read its record; a crease at its rim over 0.10 m a metre fails.
- For the rest of `build.py`, a piece of land is an atom of the surveyed lines cut at the tile's edges. Tile edges are always joined, never a wall.
- Slivers narrower than 2 cm are welded when cells are cut, and `Land.at` interpolates one way only (step 3).
- Never LiDAR under decks, roofs or in tunnels. Covered ways keep their heights from the survey, the map and clearance.

### 4.3 Who owns what (part B)

| Thing | Owner |
|---|---|
| Transport decisions: chains, stations, cuts, support class, street groups, ownership polygons, surface members, levels, names, fallback status, robust weights | one decision record over the nine station tiles (stand-in for the atlas); tiles only read it |
| Route height and crossfall coefficients | the tile holding the anchor, read from the record's plan |
| Subway networks, platforms, flights | one job per footprint, owned by the tile with its lowest node |
| Land node on a tile edge or in a neighbour's halo | the earlier-stage tile; the later tile fixes every earlier node in its 50 m halo |
| A wall standing on an edge | the later tile builds it |
| Edge vertices | cut once per edge from all outlines, snapped to 0.01 m, stored as values |
| Rails, steps and shading across an edge | read from the same record and edge net (step 10) |

### 4.4 Still reaching further, and not solved by this round

Route chains and their ids, street groups, a chain's fallback status, long structures, and what longer records do to chain names. These are the atlas's city reductions. For the nine tiles the decision record stands in for them. Nothing in this round shows that the record's method carries to the city; step 8 reports its time and memory so that this can be judged.

### 4.5 From Earth Online

Used: decide only what lies whole in the window (wall runs look 20 m and no further; undecided stations); owner by lowest index (subways, platforms, flights); freeze shared decisions once (the decision record); test decisions apart from heights at 5 mm (steps 1, 2, 8). Rejected as in the draft: its lattice unit, walls inferred from paving, hand-listed heights, the sideways probe that hides cracks, damage rates as a pass bar, and any of its code.

## 5. The work, in order

**Tiles.**
- *Station tiles:* nine, i 59-61, j 61-63, with 12 inner edges. They touch four R1 blocks.
- *Tuning:* those four R1 blocks, 4 other R1 blocks, 4 R2 blocks, the 60 census tiles of `ev-faces/tiles.json`, and every tile the probe read (ev-check's 40 and its 16 region tiles). A block holding a probe tile goes to tuning whole.
- *Not used for thresholds:* the remaining R1 and R2 blocks (at most 8 and 4) and the remaining census tiles. AF was already traced on all of them, so they are not unseen. If fewer than 6 R1 and 3 R2 blocks remain, that is reported before step 7.
- *Fresh draw:* 24 tiles (est.) by seed 27122026 from solvable tiles outside the 396, which no lane has solved. They have no photo mesh, so they judge walls by the LiDAR ruler, the strict part against G, and LiDAR on open land. They are solved once, in step 7. A repair after step 7 needs a new draw.
- Thresholds are written to a file with its hash before step 7.
- *Witnesses:* 59_62 / 60_62 (1.19 m), 60_62 / 61_62 (subway, 0.068 m), 59_63 / 60_63 (blind ground, part B), and 61_62 / 62_62 (0.34 m and the 0.14 m crack; part A only).

**Part A: decisions from nearby evidence**

| Step | What | Go / stop | Computer (est.) |
|---|---|---|---|
| 1. Parity tool, ledger, "before" map | `parity.py`: per edge, metres where two tiles differ in (a) walls at stations, (b) floor count, level, owner, surface, (c) transport decisions, (d) heights over 5 mm, 1 cm, 5 cm. A ledger of every absolute fault in the nine tiles with its cause. The nine tiles in the game with G | Go: the witnesses reproduce (35.25, 0 and 76.75 m of wall; 1.191, 0.068 and 0.342 m). Stop and repair the tool if not | 40 min, and 1 h for the map |
| 2. Walls without a solve | `walls.py` as solver code: stations and verdicts only | (a) Records 100 against 150 m: 0 m of wall differs inside tile + 72 m. (b) Parity (a): 0 m on every tuning edge, in the whole 100 m band. (c) Bars moved 10 %: under 3 % of the length of walls over 0.7 m moves, and under 8 % of all wall (est. limits; measured 5.2 to 5.7 % of all). Stations shifted by half a spacing: under 5 % of all wall (measured 7.5 % before the interpolated end). (d) Photo mesh, 23 tiles: missed steps at most 36 m and false walls at most 134 m (AF's); **stop** if missed exceeds 64 m (G's); between, one retune and then a decision. Strip test: at most 5 % of judged strip wall has no step (measured 14 of 956 m). LiDAR ruler as a bug check: at most 250 m missed and 800 m false on the 67 tiles (measured 188 and 586). (e) Undecided line with neither building nor deck within 12 m: under 2 % (measured 1.3 %). Stop the route if (a) or (b) cannot be brought to 0 | 15 min a pass, about 1.5 h |
| 3. Slivers (parallel to 2) | weld under 2 cm in `solid.cells`; one interpolation in `Land.at` | G to S by the gate, tuning tiles: every new street or track fault is fixed or named. Progress figure: 1-3 point holes fall by over 80 %; if under 50 %, trace 10 before going on | 45 min |
| 3b. Tile metres | the land grid on tile metres, so nodes lie on tile edges | S to T, with a second grid phase T' as the noise run. T' against T sets the noise floor for grid movement. Every new street or track fault T has and T' has too is fixed or named | 1.5 h |
| 4. Land as one sheet, with the cover-edge rule | new fit behind a switch; today's path byte-identical when off | On 12 tuning tiles that include 61_64, 60_61 and 60_62: median difference from T under 2 cm on ground with no wall within 10 m; land and footpath over 1 m off the photo mesh **not above G's**, also where G and AF agree (the sketch failed this: 1,181 against 673 m2); the same within 3 m of a deck or roof; at wall ends no floor steeper than 1:1 over more than 1 m2 that G lacks. **Stop the sheet** and fall back to linked pieces on atoms if this fails after one repair of the cover-edge rule | 1 h |
| 5. Land at edges, real code | two tiles, 50 m halo, no jobs; once with shared rim heights, once with each tile's own | Shared rims: 0 nodes over 5 mm on all tuning edges with land and on the edges of the 10 largest evidence-free areas (424 m included); 0 nodes fall back to a window-dependent height. Own rims: told, and passed to step 9. If an edge exceeds 5 mm, add the per-area job and its crease check, then repeat | 20 min; 1 h more with jobs |
| 6. N on the tuning tiles, with noise and all repairs | N; N-w (window 7 m); N-r (records + 50 m); N-s (stations shifted half a spacing); `covered.py` (6c) | Each noise run against N: under 5 % of the T-to-N area moves over 0.1 m, and for N-w and N-r 0 m of wall differs. Parity (a) at 0 m; (b), (c), (d) told. Photo mesh, N against G: nearer on more area for street, footpath and land, share at least AF's lower range (street 51 %, all 58 %). Known street losses gone or traced. `test_all_routes_pass` at its limit of 5. 6c: a covered floor with a step over 0.2 m in 1 m, clearance under need, or within 0.5 m of the deck above, that G lacks, fails; w30761383 must fail on AF's moved lattice and pass on N. **The limit of names** for step 7 is set here: twice the new street and track clusters N-s has against N (est.), frozen. Ledger updated. Second look in the game | 2.5 h |
| 7. The full gate, once | T to N and G to N on all 396 tiles and Wilsonova; the fresh draw; blind sample of 20 new and 20 gone faults; imagery for every name | Section 7. Sets not used for thresholds: footpath and land must agree in sign with tuning; streets stop only if the whole range over blocks lies below one half; track and decks by direct comparison with G. Stop and report if names exceed the frozen limit; no repair is tuned on these tiles | 3.5 h |

**Part B: owned values** (starts when step 6 has walls at 0 m; new, unproven work)

| Step | What | Go | Computer (est.) |
|---|---|---|---|
| 8. One decision record for nine tiles | everything in the first row of 4.3, decided once; tiles read it | Parity (b) and (c) at 0 m on all 12 edges before any value is fixed; 0 dropped limits; roads within 1 cm and rail within 2 mm of the joint fit. Time and memory reported | 1 h |
| 9. Owned values | halo nodes fixed, edge net cut once and stored, walls on an edge by the later tile, one job per subway, platform and flight; step 5 repeated with the record's rims | All 12 inner edges: 0 m over 5 mm, 0 seam conflicts; `seams.py` (a)-(c), (e), (g) pass; 59_63 / 60_63 and the subway witness at 0. A block solved in one piece is only a reference | 1.5 h |
| 10. Rails, steps and shading across edges | L7, reduced to what the record and edge net give | `seams.py` (f) passes on the 12 edges. If it cannot after one repair, the round claims "exact floors" only | 1 h |
| 11. Station map, gate and ledger | all-V3 clone, round 7 surfaces; N to B and G to B on the nine tiles | Two reviewers see no band, step or grid line from above and at eye height; gate under section 7; ledger closed: every fault gone, named, or listed for the city step | 1.5 h |

At most 4 processes at any time. Data is linked, never copied through junctions. Each lane ends with no process running. Each step is checked by an agent that did not build it.

## 6. In the game

1. **Before (step 1):** nine station tiles with G, fixed cameras, each inner edge marked with its measured gap.
2. **New solve, tiles alone (after step 6):** the same views with N. Sheets say that seams are not yet exact and give metres over 1 cm and 5 cm per edge beside G's.
3. **Exact seams (step 11):** the same views with B. Every inner edge reads 0 m; the rim against old tiles, with 61_62 / 62_62, is marked as not joined.

Each sheet marks which places were compared with imagery. The others are unverified.

## 7. The gate

Each change that moves floors is judged against the run before it: G to S, S to T, T to N, N to B. G to N and G to B are judged once more, so that small growth cannot add up unseen.
- **Strict part, track and streets.** Every new or grown measured fault over 0.5 m, every new fallback stretch and every failure of the covered-way check is fixed by a general rule or named to the owner with a picture. Nothing is netted. A fault a noise run lacks is still named.
- **Weighed part, footpaths and land.** Nearer the photo mesh over more area than further, per set and class; the area over 1 m off does not grow; every new footpath fault over 1 m is named. An item with too little evidence is handled as decision D4 says.
- **Before anything is accepted:** a blind sample of new and gone faults, and imagery by eye for every named place. A place without imagery stays unverified and is listed.

## 8. Decisions for the owner

**To confirm.** The six landing patches are in the worktree as commits `d62ec41d3` to `d20026251` (27 December, 12:40). I did not find who asked for them. Please confirm they were made on your word; if not, say whether they stay.

| # | Decision | Choices | Recommendation |
|---|---|---|---|
| D1 | The route | (a) Finish the design without a lattice, as planned here. (b) Route 2: decide the station area as one block and leave the rest as today | **(a).** The probe confirmed its two kill premises on walls and on land at edges. The deck-edge rule and part B are unproven and each has a stop |
| D2 | A noise floor for "the area over 1 m off must not grow" | (a) None: any growth fails. (b) Growth under 4 m2 in a set is told, not failed. (c) The floor is what the grid-phase run (step 3b) itself moves, at most 4 m2 | **(c).** It is the only relaxation in the gate, and it is then tied to a measured figure |
| D3 | Faults within 5 m of each other count as one fault | (a) Yes, with every member listed under the name. (b) No, each is named alone | **(a).** It is less than your words, so it is yours to allow; the list keeps nothing hidden |
| D4 | What happens when footpaths or land stay open for lack of evidence (expected: the photo mesh judges a quarter of moved ground) | (a) A blind sample of 40 places of the unjudged moved ground, drawn by seed and weighted by area, checked with LiDAR on open land and imagery by eye, brought to you as one open item to accept or refuse. (b) The item fails until more evidence exists. (c) The judged part alone decides | **(a).** With (b) the round cannot end even on a good result; with (c) three quarters of the moved ground is never looked at |

**Told, not asked** (all equal to or stricter than your decision of 27 December): getting worse counts as "further" also where both floors are off the mesh; what is open today fails until named; sets and classes are judged apart; decks stay out of the weighed areas; covered footpaths are judged strictly in the covered-way check and their names are counted apart.

## 9. Risks, and what stays unproven

| Risk or gap | Sign | Then |
|---|---|---|
| The cover-edge rule does not cure the bad ground beside decks and roofs. It was designed today and never run | step 4's measure within 3 m of a deck or roof | One repair; then the sheet stops and linked pieces on atoms are used |
| The sheet makes land worse where G and AF agree (1,181 against 673 m2 in the sketch, which had no pins or route heights) | step 4 | Same |
| Real `Land` code reaches further than the sketch (0.084 m at 50 m in the seam test, not traced) | step 5 over 5 mm | Per-area jobs; trace the read that reaches |
| Rim heights differ between tiles and pass straight into the land | step 5 with own rims | Expected in part A; closed only by steps 8 and 9 |
| Station placement is the new arbitrary choice (7.5 % of wall moved in the sketch) | step 2 (c), step 6 N-s | Retune once; if floors still move over 5 %, stop |
| Walls across unseen strips: 40 % of all wall, of which the photo mesh judged about a fifth of a sample | strip test | Stays partly unverified; reported as such |
| Covered ways at the station rest wholly on step 6c; in 60_62 60 % of line is undecided | 6c fails | Fix by a general rule or name; no LiDAR under cover |
| Part B is new: the decision record, owned nodes, edge net, subway jobs, rails across edges | steps 8 to 10 | Each has its own go; part A stands without it |
| The decision record is a stand-in for nine tiles; nothing shows it carries to the city | step 8's time and memory | Reported; the atlas round decides |
| Route chains, street groups, fallback status, subways, platforms, flights at edges were not probed | step 1 (c), step 8 | If (c) is large, part B waits for the atlas's reductions |
| The strict part never passes | names over the frozen limit | Stop and report; no third rule |
| The photo mesh cannot see covered places or three quarters of moved ground | always | D4, 6c, LiDAR on open land, imagery by eye; the rest stays unverified |
| No truly unseen region tiles exist; the fresh draw has no photo mesh | step 7 | Said in the gate report |
| The absolute bar | ledger after step 11 | The round reports what is left and why; it does not claim the bar unless the ledger is empty or every entry is in a class the owner accepted |
| Cost: N over 3 times G's time a tile (sketch: fit 8 s, walls 1.6 s a tile) | step 6 | Report before step 7 |
| A fix needs a place, a coordinate, a V2 height or LiDAR under a structure | any | Stop that fix |

**Not checked for this plan.** I ran nothing; the figures are the probe's and the critique's. The cover-edge rule, the interpolated run end and every limit marked (est.) are reasoning. The redrawn tile sets were not computed. No imagery was opened.

## 10. Parked

| Item | Until |
|---|---|
| Blocks as the product | Not coming back; a block in one piece is a reference in step 9 |
| Per-area jobs for evidence-free ground | Only if step 5 exceeds 5 mm |
| Second wall witness (surveyed top and foot heights); the 54_58 foot-line rule | Only if step 2 shows missed walls it would catch |
| Earth Online ideas 5 and 6 (feasibility envelope; stairs bottom to top) | After this round |
| Surfaces round 7 | Used as they are |
| 61_66 tangled street group; w170663946 in 54_55; walls by streams (64_68, 92_31) | Named in step 7 if N still has them |
| Atlas, store, class priority, payload format 2, city build | After part B passes |

## 11. Owner's answers, 27 December 2026

D1 (a), D2 (c), D3 (a), D4 (a): the plan starts as recommended. The commits `d62ec41d3` to `d20026251` were made on his word. Committing this round's work still needs a new word.

**Later on 27 December.** O1 (a) and O2: walks two storeys down or more and the metro stay undrawn, listed with metres, not faults; the parallel metro station work must line up with this (note in docs/terrain-v3-city.md). O3: the photo mesh decides on open streets in the checker only, where survey and LiDAR disagree. The owner may pivot to the solver reading it there if it settles remaining faults: measure that and bring it to him. Both follow as patches on top of S/next/s1c.
