ADVERSARIAL CHECK of the game patches (items 1, 2, 4, 5, 6, 8) and the solver patches (PIT, COVERS)

RESULT
- Ready to commit: 01, 02, 03, 04, 06 and PIT.
- Not ready: 05 (drive-through scenario). It moves a sample point off a real fault in the solved road, and neither the report nor the commit message says so.
- COVERS: do not apply. It is already in HEAD as a43d0caa2, in a slightly changed form.

Order (S = $S). Apply each with `git -c core.autocrlf=true apply`:
1. S/codex/game-fixes/patches/01-item1-height-before-a-tile-loads.patch
2. S/codex/game-fixes/patches/02-item5-load-time.patch
3. S/codex/game-fixes/patches/03-item2-stop-shelters-solid.patch
4. S/codex/game-fixes/patches/04-item8-stop-sign-knocked-over.patch
5. (05-item4-drive-through-scenario.patch belongs here once corrected. It touches only scenarios/drive-through.ts, so the others do not need it.)
6. S/codex/game-fixes/patches/06-item6-passage-lining.patch
7. S/seams/next/g2/pit.diff. It touches only pipeline files, so its place is free.
Patches 03 and 06 do not apply on their own; they need the earlier ones.

WHICH HEAD
- The task names 26a5f83ee. The worktree was at a43d0caa2 when I tested, so all results below are for that commit unless stated.
- During my cleanup HEAD moved to 20764d684 (solid.py, terrain3_reference.py, test_terrain3_exact.py). All seven patches still apply there in this order.
- On 20764d684 the islands, covers and exact tests pass with the patches (86 tests). The full set of terrain3 tests reached my 9-minute limit with no failure printed. I did not solve any tile or run the game there.

PER PATCH

01, height before a tile loads: READY.
- Without it, 7 of 9 stops put the player 15 to 60 m too low, and 4 of 10 passages or roofs 15 to 49 m too low. With it, all 19 are at the right height.

02, load time: READY.
- Loading fell from 36.8 to 6.4 s at Mustek, 17.0 to 13.0 s at 50.0838, 14.4349, and 16.2 to 6.3 s at 50.0755, 14.431. This was one run each on a shared machine, so treat the times as rough.
- The longest single task fell from 2.8-6.0 s to 0.6-0.9 s. That is more than the 0.26-0.57 s in the report.
- The new outline lookup gave the same answer as the old test at 480,000 random points in 8 tiles.
- Hedges are not sped up (minor).

03, stop shelters solid: READY.
- Seven shelters that were intact when measured are 86-100 % solid. Six of them broke when hit by a car and were then 0-13 % solid. At the seventh the car did not break it.
- The other two of the nine were already broken by my test car, so I have no intact figure for them.
- The report's own open point stands: 79 of 246 marked shelters are not flagged as missing from IPR's model and may stay solid after breaking.

04, stop sign: READY.
- `sign-knock` on unpatched HEAD fails (the sign tips only 16 degrees). With the patch it falls to 92 degrees. The new unit test fails when the fix is undone (thrown 32 m up).
- The commit is also relevant to main according to the report; I did not check that.

05, drive-through scenario: NOT READY.
- It moves the first sample from 14.43372686 to 14.43375, about 1.65 m east.
- At the original point the solved Wilsonova surface is at 26.25 m in game heights. The road just beside it is at 29.73 m, and the photo mesh shows the carriageway about 3.4 m above the solved surface there.
- With the original point put back, the patch's own check "the full width of both carriageways" fails, on a map with the PIT tile. As shipped it passes.
- The low part is a strip of road/w8102867@4 along the west edge, about 2 m wide on two of my cross-sections 3 m apart. My automatic count of low road surface nearby is 32.5 of 1,180 m2. That is an estimate and may include some trees or edges.
- PIT does not touch it: the count is the same with and without PIT.
- To make it ready: restore 14.43372686, let the scenario fail on solved ground until the solver is fixed, and state the fault in the message. Judging by heights instead of level numbers is sound.

06, passage lining: READY, with a gap in its tests.
- Three mutants that disconnect the solved floor from the lining or the walls all survive. The unit test covers the floor function, not its use.
- Where a passage runs into a neighbouring tile, the lining uses an offset from the edge, not the neighbour's own floor (minor).

PIT: READY.
- All 161 tuning tiles solve without error. With HEAD's default weld, only 60_62 and 64_65 change.
- On the 15 gate tiles with the weld off, all digests equal the report's. With HEAD's checker the problems are identical with and without PIT (footpath 87, street 73, track 42, platform edge 2). Pits go from 36 to 35, spikes stay at 23, and none are new.
- Photo mesh at Wilsonova: 210.07 m; the surface goes from 205.62 to 210.45 m. At 64_65 the mesh shows 196-199 m; the surface goes from 194.39 to 196.34 m.
- With the PIT tile in the map, both Wilsonova drives in `drive-through` reach the end. Without it the southbound car stops.
- The rule keeps to "LiDAR is not read under cover": changing the raw LiDAR there by +3 or -5 m left both digests unchanged.
- "Only two tiles change" is true of the tuning tiles, not the city. The rule also fires at 50.061316, 14.517165 (0.03 m2, 243.47 to 250.13 m), in tile 84_53, which I may not solve. There is no photo mesh there, so it is unverified.
- Weakness: under a deck the rule reads a filled-in height from the nearest open cell, so a real light well much under 1 m2 could be filled. I found no such case. The code comment is inexact on this.

COVERS: ALREADY COMMITTED.
- covers.diff neither applies nor reverses on a43d0caa2. The commit differs from it in the 4 m margin round decks. Its tests killed all 4 of my mutants.

FAULTS NO PATCH FIXES
1. The low strip on Wilsonova described under 05.
2. A second pit at 50.082889, 14.434023 in 60_62 (0.44 m2, 4.56 m deep). Three test cars starting at street level stopped 2 to 7 m short of it.
3. A 5.7 m passage footway in 60_62, from local (-2294.73, 2597.76) to (-2299.11, 2601.41). The solved floor drops from 27.7 to 24.45 m within 0.5 m, so one cannot walk in. It can be walked on the old ground. The mesh piece at that height is `walk/subway`. PIT does not change it. I did not check what is really there, so it is unverified.

MUTANTS (the unmutated controls passed)
- Game: 18 mutants, 11 killed, 7 survived. The survivors are the three for 06 above; the raw shelter mark used in tiles.ts (03); surveyed shelters still treated as buildings (03); hedges no longer solid; and the terrain revision never stored (01).
- PIT: 11 mutants, 6 killed, 5 survived. The survivors are BELOW at 0.05, BELOW at 0.5, the LiDAR height used instead of the street's, the rim widened to 5 m, and the highest line used instead of the median. The tests therefore do not hold the 1.5 m threshold from below.
- I would add tests for these, but none of them shows a wrong result in the patches.

TEST RUNS
- Python suite with all patches: 163 modules, 2,181 tests. Only test_build_cache, test_raster_cache and test_young_woods fail, and the same three fail on plain HEAD.
- tsc passes. A production build works.
- Node checks: the same scripts fail with and without the patches. Seven had differed by timeout; rerun singly, all seven fail on both sides. A script that already fails on HEAD proves nothing about the patches. check-solved-terrain and check-stop-sign-knock pass.
- Seven scenarios on solved ground: six pass. `drive-through` fails on the current map because of the pit, and passes with the PIT tile only because of the moved point. Some objects in `sign-knock` and `furniture-knock` were skipped because none was found nearby.
- Stops, my own seed: 9 of 9 at the right height; all could be walked and driven. The pool had only 9 stops, not 10, even after I added tiles 57_61 and 58_60.
- Passages and roofs: 9 of 10 walked to the end; the tenth is fault 3. One roof, way/492398501, has 3 of 654 cells blocked on its middle line.
- I found no place-specific rule in any solver or game source. The scenario has coordinates, as it did before.

NOT DONE
- The 13 solved tiles are not listed anywhere I found. I used the 13 tiles of the 47-tile map nearest the station, so my choice may differ from the intended one.
- I did not compare the stops, passages and roofs with Google Maps, Street View or the photo mesh. They are unverified against reality.
- No city build, no fresh-draw tile, no visual review of the passage linings.

STATE LEFT BEHIND
- I changed nothing in the worktree, and its git status is clean. My servers are stopped and my junctions removed. Two python test processes still running (49544, 40996) are not mine, so I left them.
- My copies, tools and logs are in $S/codex/game-fixes-check.
