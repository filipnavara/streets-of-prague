# Review of steps 2, 3 and 3b: go or stop (27 December 2026)

Folder: `$S/seams/next/review-2-3` (R below). S is `$S/seams`.

I read the plan, the probe, the critique, the reports and checks of steps 1 to 3b, and the code of the four final patches. I ran each step's key measure again with my own tools. Only tuning tiles were read or solved. I opened no Google Maps, Street View or photo mesh, so **every place named here is unverified**. I looked at one picture, the one for the weld's street name.

## 1. Decisions

| Step | Patch | Decision |
|---|---|---|
| 2, walls on the line | `S/next/s2/walls.diff` | **Go**, with the conditions of section 3 before it is wired in |
| 3, the weld | `S/next/s3-fix/patches/1-weld.patch` | **Go with conditions.** The patch is sound and may be carried behind its switch. It has **not passed the gate**: one item is missed and one street is named, not cured. It becomes the accepted base only by the owner's word |
| 3, one interpolation of the land | `S/next/s3-fix/patches/3-rim.patch` | **Stop.** It stays out |
| 3b, tile metres | `S/next/s3-fix/patches/2-grid.patch` | **Stop** as a change of its own. The switch is kept, off, because steps 4 and 5 need nodes on tile edges |

No limit was relaxed. Each missed limit is listed as missed in section 4.

## 2. What I ran again

| Measure | Result |
|---|---|
| The four patches together, with core.autocrlf=true | They apply in the order walls, 1, 2, 3 on `d20026251`, on `7447c3955` and on `442c021e2` (the worktree's HEAD now). `verdict.py` keeps its bytes on all three. The builders had tested the walls patch and the three others apart, never together |
| Suite, all four patches | `d20026251`: 785 tests pass on the second run. The first run had 1 error, "Bad CRC-32" on a gate test's own temporary file; that test file alone then passed 3 of 3. `7447c3955`: 787 pass. `442c021e2`: 807 pass. Each has the 2 expected failures. 785 is HEAD's 703 and 38 + 15 + 13 + 16 new ones |
| All switches off, all four patches, 163 set-tiles solved | The mesh digest is HEAD's (the kept run G) on 163 of 163. Everything else a kept solve holds (land, faces, surfaces, floors and the rest, compared piece by piece to the bit) is also equal on 163 of 163. This includes the walls patch's change to `corridors.py`, which has no switch |
| The weld on, 163 set-tiles solved | The mesh digest is the kept run W's on 163 of 163 |
| Kept runs W, T, T2, L read back | Each of the 4 x 163 files gives the digest its solve stored |
| Gate G to W, W to T and T to T2, with the photo-mesh comparison computed again | The gate's text is the same as the builder's, line for line, for all three. This confirms 2 names for W, 197 for T, 166 clusters and 1 label for the grid's place alone, and the six figures of the noise floor |
| Step 2 (a), all 161 tiles, by the walls' geometry (not the builder's count) | 0 m of 193,202 m of wall differs between records read 100 m and 150 m past the tile |
| Step 2 (b), all 120 edges, same count | 0 m of 39,761 m differs. Steps differ at 10 stations, all at the museum building (62_64, 62_65, 61_64); no wall changes there |
| Seven single changes to the new code | The six that were applied each make a unit test fail: two for the LiDAR-hole repair, three for the weld, one for the steepness of strips. The seventh was not applied, by my slip |

I did not run steps 2 (c), (d) and (e) again; the check had repeated them. I did not solve T, T2 or L again.

## 3. Step 2: go

Every limit of the plan is met at 1 m station spacing, and the one retune is used up. The repair after the check (the LiDAR hole beside a cover) holds, and the tests now catch what the check's mutants changed.

**New finding: the walls move with where LiDAR is sampled.** The solver samples LiDAR on its own metre grid. Step 3b moves that grid to tile metres, and `walls.py` then reads other samples. Nobody had measured this.

| Compared, wall inside tile + 72 m | Tiles | Wall in one run only, share of both runs' wall |
|---|---|---|
| LiDAR on map metres against tile metres | 40 tuning tiles (the nine station tiles, 62_62, and 30 by seed 2712) | **7.4 %** (7,246 of 98,475 m) |
| Tile metres against the same grid moved 1.25 m | the nine station tiles and 62_62 | **6.4 %** |
| For comparison, stations moved half a spacing, same tiles, same count | the 40 | 3.7 % (the builder's count on 161 tiles: 3.8 %) |

- The count is wall of one run lying over 3 cm from the other run's wall.
- The plan has no limit for this. Its limit for the other arbitrary choice, where stations stand, is 5 %, and this is above it.
- **Seams are not affected.** With all tiles on the tile-metre grid, 0 m of wall differs on the 13 edges between those ten tiles, at both grid places.
- What it means: about one wall metre in fourteen depends on a choice with no meaning. Floors beside those walls will move when the grid moves. This is the same kind of fault that stopped the 25 m lattice, though smaller (22 % there).

**Conditions before `walls.py` is wired in (step 4)**
1. Add a run with the grid moved (call it N-g) to the noise runs of step 6, under the same limit as the others.
2. Measure step 2 (c), (d) and (e) once more with LiDAR on tile metres, since N is built there. Every figure in the step 2 reports is for map metres.
3. Check for lost walls on the nine station tiles, with w1031507399 in 60_61 as a watch point. Step 1's check asked for this; neither step 2 nor its check did it. `walls.py` has less than half of today's wall length (about 47 against 114 km on 107 tiles).
4. Decide where the land is cut along a cover. 120 of 203 km of cover outline has no surveyed line within 1 m (in 60_62, 2,961 of 3,402 m). The plan's rule 5 allows the outline from the records, but nothing is built for it.
5. Find why a cover's outline depends on how far the records are read. It does on nine tuning tiles, three of them station tiles (59_62, 59_63, 60_63). Step 5 asks for 0 nodes over 5 mm and can fail on this.

**Known and left as they are:** even ground steeper than 0.7 m a metre reads as a wall (an estimated 193 m of 78,856 m); two lines 3 cm apart both become wall; a run stops at a 1 cm gap between two lines' ends; walls have 1,118 breaks of at most 5 m on 107 tiles, through which land will be joined.

**Not verified:** on the 23 photo tiles, the photo mesh alone shows 430 m of step where `walls.py` has no wall (today 406 m, AF 416 m). Nobody has looked at what these are.

## 4. Steps 3 and 3b by the plan's numbers

**The weld (G to W)**

| The plan asks | Result | Verdict |
|---|---|---|
| Every new street or track fault fixed or named | 1 fixed by a general rule (52_55). 1 named: 68_76 w537653024 | met as written, if the owner takes the name |
| Holes of 1 to 3 points fall by over 80 % | 11 to 5, which is 55 % | **missed** (a progress figure; above the 50 % that asks for a trace) |
| Footpaths nearer the photo mesh than further, regions | 3 m2 nearer, 5 m2 further | **missed** |
| The same, census | 0 against 0, nothing judged | open |
| Footpath faults grown | 1: 62_65 w851815920 | open, to name |
| Area over 1 m off does not grow by more than 4 m2 | at most +0.1 m2 | met |
| New places with no floor | 0 | met |

- The weld moved only 74 m2 of footpath and land in the regions, and the photo mesh could judge 22 % of it. So 3 against 5 m2 does not tell which run is better. It is still missed as written.
- At 68_76 the street's floor is the same in both runs; the picture shows the same floor and the same profile. The builder traced the name to the checker, which reads one point 0.14 mm past the floor's edge. I did not trace it myself.
- The blind sample and the imagery by eye that section 7 of the plan asks for before anything is accepted were not done for W.

**One interpolation of the land (W to L): stop.** It brings 18 names, among them a street over 0.5 m (75_45 w589250207) and 4 new footpath faults. It makes all 20 new points with no floor and loses 2.8 m2 of roof in 59_61. It also misses the census footpath item (0 against 2 m2).

**Tile metres (W to T): stop.**

| The plan asks | Result | Verdict |
|---|---|---|
| Street and track faults over 0.5 m fixed or named | 47 and 1 fallback stretch, none fixed | **missed** |
| New footpath faults over 1 m named | 47 | **missed** |
| Nearer than further, regions | footpath 1,003 against 1,057 m2; land 1,885 against 2,014 m2 | **missed** |
| Area over 1 m off, growth at most 4 m2 | +13.2, +6.4, +6.9 m2 by the photo mesh; +39 and +60 m2 by LiDAR on open land | **missed** in 5 of 6 |

- 38 of the 48 street and track names are also in the run with the grid moved, and 10 are not.
- The builder's rule sorts 11 of the 48 as headroom that falls just short when a floor moves by centimetres. That sorting is by a rule, not by reading.

## 5. What is now known that changes steps 4 to 6

1. **The grid's place alone makes many names.** Moving the grid by 1.25 m (T to T2) gives 33 street and track faults over 0.5 m, 1 fallback stretch and 166 clusters in all on 161 tiles. It moves the area over 1 m off by 15 to 66 m2 a set, while the allowed growth is capped at 4 m2. N is built on another grid than G. So G to N will probably show tens of names and miss the 4 m2 limit from the grid alone, unless the new sheet depends on the grid far less than today's land does. That is an estimate; nothing measures it yet.
2. **The limit of names for step 7 does not see this.** The plan sets it from the station-shift run only. With item 1 the route would probably stop at step 7 by its own rule, for a reason that has nothing to do with walls or the sheet.
3. **T is not an accepted run.** Step 4 measures N against T, and steps 6 and 7 use the "T-to-N area". T can serve as a kept run to measure against. What N is judged against for acceptance is G, and W if the owner accepts it.
4. **Step 3's second half is not delivered.** The plan's 4.2 counts on "`Land.at` interpolates one way only". With patch 3 out, the sheet of step 4 has to bring its own reading, or patch 3 comes back to be judged with it.
5. **The walls' dependence on the LiDAR grid** (section 3) needs the run N-g in step 6.
6. **Cover edges** (section 3, conditions 4 and 5) are the part of step 4 with least under it. The plan already names this as the rule that can stop the sheet.
7. **Walls are not the main cause of the seams.** Step 1's check found 520 of 579 m over 5 cm left on the 12 inner edges with no walls at all. Step 3's check found that on the tile-metre grid the two tiles' land still differs by over 5 mm at 53 % of shared nodes. Steps 4 and 5 carry the seams, as the plan expects.
8. **The checker is changing beside this work** (step 1c, 13 patches). The gate refuses to compare runs judged by different checkers. G, W, T and T2 were judged by HEAD's checker and must be judged again once (no solve) after the checker goes in. The weld's street name belongs there too. Step 1c's check found one blocking defect in patch 05.
9. **The parity tool** that steps 2, 6 and 8 use as their go test must be the repaired one (step 1c's patches 02 and 03). The first version called an edge exact when one tile lacked a route or a line.
10. **Rails across tile edges are already committed** (`7447c3955`). Step 10 is smaller by that.
11. **Step 8 repairs fewer faults than the ledger said.** By step 1's check, at most 59 of 402 clusters have a step that might repair them, and at most 7 of 96 for track and streets.

## 6. What the owner must be told or asked

**Asked**
1. **The weld.** Accept or refuse it with its two names (the street 68_76 w537653024 and the footpath 62_65 w851815920) and its missed footpath item of 3 against 5 m2. Neither place was compared with imagery.
2. **Noise from the grid.** Whether step 6 adds a run with the grid moved, and whether the limit of names for step 7 may be set from it as well as from the station shift. That would change a rule the plan wrote, so it needs his word. Without it he should expect step 7 to stop the route.
3. **The 4 m2 cap.** Whether it stands, knowing that the grid's place alone moves 15 to 66 m2. If it stands, expect "missed" on this item even for a good result.
4. **Too few unused blocks.** 3 R1 and 2 R2 blocks remain, below the plan's 6 and 3. The false-alarm rates of the sign rule were measured for 8 + 4 and no longer hold. Either they are computed again for 3 + 2 before step 7, or he decides how the unused blocks count.
5. **Order with the checker.** Whether step 1c's checker goes in first, so that every reference is judged once and not twice.

**Told**
1. Step 2 passes every limit, after the one allowed retune (stations 1 m apart). No retune is left.
2. One wall metre in fourteen moves with the LiDAR grid. This is new and above the plan's 5 % for the other arbitrary choice.
3. Tile metres and the one interpolation of the land failed the gate and stay off.
4. **This machine returns wrong file contents under parallel load.** Step 2's repair measured it without project code. I met it too: one suite run failed on a temporary file with a wrong checksum and passed when repeated. The cause is unknown. A wrong file could make or hide a name in the long runs of steps 6 and 7. Until it is found, every kept file should be read back against its stored digest before it is judged, as I did for W, T, T2 and L. The machine itself should be checked.
5. No place of steps 2, 3 or 3b was compared with Google Maps or Street View. The photo mesh covers 76 of the 161 tuning tiles.
6. The fresh draw is ready and unsolved. I did not look at it.

## 7. Not done, and slips

- No imagery was opened. Steps 2 (c), (d), (e) and the solves T, T2 and L were not run again.
- The LiDAR-grid figure is for 40 tiles, not 161, and for walls only. I did not measure what it does to floors.
- My first count for that figure used exact overlay of lines and overstated it (8.7 and 9.5 %); it also gave a meaningless 87 % for the station shift. `logs/phase.log` and `logs/phase2-exact-overlay.log` hold those. The figures above are from `logs/phase2.log` and `logs/phase3.log`.
- Two suites ran at once with pools of 5, so 10 workers and 2 parent processes. Solves and wall runs used 10 workers and 1 parent.
- The worktree was clean when I began. At the end `git status` showed changes that are not mine in `build.py`, `payload.py`, `verify.py`, `gate.py` and `test_terrain3_gate.py`. I ran only `git archive` and `git apply --check` there.
- My 21 junctions are removed without following them, my solves and tile reads are deleted, and no process of mine is running.

## 8. Files

- `R/tools/`: `ab2.py` (step 2 (a), (b)), `phase.py`, `phase2.py`, `phase3.py` (LiDAR grid), `run.py` (the builder's runner, copied), `same.py`, `deep.py`, `sound.py` (digests and whole solves), `suites.sh`, `capped.py`.
- `R/logs/`: `ab2.log`, `phase2.log`, `phase3.log`, `same.log`, `deep-off-G.log`, `sound.log`, `suite-*.log`, `gate-floors-alone.log`.
- `R/out/`: `gate-G-W.txt`, `gate-W-T.txt`, `gate-T-T2.txt` and their photo-mesh files.
- `R/trees/`: the three commits, each plain and with all four patches.
