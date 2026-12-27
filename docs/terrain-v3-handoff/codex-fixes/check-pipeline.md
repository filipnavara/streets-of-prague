# Pipeline side of the Codex fixes (3, 4 and 5)

**Verdict.** All three findings are real. I found no blocking defect in the three fixes: they do what they say on real solves and break nothing I could measure. There are seven minor points below. The most useful to act on are 1 (the census and area tools still hide drawn railings that stand in streets), 2 (no test guards the build half of fix 3) and 3 (the new check cannot see a missing tile file, which is the very fault of finding 4).

HEAD is 442c021e2. "The fix" is the working tree, copied; the six changed or new pipeline files were still byte for byte the same as my copy at the end. The 14 tiles are tuning tiles of run U: 52_54 52_57 53_55 54_56 54_58 55_54 55_58 58_60 58_64 59_61 59_62 60_62 61_62 61_63.

## Blocking defects

None.

## Minor defects

1. **The census and area tools judge one mesh as both and hide real drawn faults (there before the change, not touched by it).** `terrain3/spikes/census.py:225`, `terrain3_compare/area.py:70` and `terrain3_compare/measures.py:198` give `judge` the solve's own mesh twice and drop every "render" problem. That mesh has no railings, steps, rails or sleepers, because `payload.write` adds them. Judging the files' drawn and stood-on triangles apart on the 14 tiles shows 19 more places (479 points), in 2 tiles: 11 in 59_61 and 8 in 60_62. All are drawn railings inside a route's envelope: 6 on streets and 13 on footpaths. Examples: OSM/w32563422 at (-2490.4, 2261.8), a rail 0.25 to 0.99 m above a street that needs 4.20 m; OSM/w27124955 at (-2264.1, 2574.0). Counted as the tools count clusters, 59_61 goes from 108 to 113 and 60_62 from 93 to 95, because some places join a cluster that was there. The other 12 tiles have the same number. On the floors one mesh hides almost nothing: one support point in 14 tiles (OSM/w1564631555 in 59_61, a floor 0.31 m off where 0.30 m is allowed). No fault of the old way disappears in the new way. If these tools are changed, the filter `p.mesh != "render"` has to go too, or the railings and every wall in the way are lost. `terrain3_compare/drawn.py` also judges one mesh as both, on purpose: it has only what the game draws.

2. **No test guards the build half of fix 3 (new).** No test calls `build.main`. Two mutants that bring finding 3 back pass `test_terrain3_payload` and `test_terrain3_build`: the build without `--data` keeping the solve's mesh as both, and the build with `--data` keeping the drawn triangles as the floors.

3. **`payload.loaded` joins all tiles' floors, so verify cannot see a floor that is missing from one tile's file (a limit of fix 3).** The game stands on the file of the tile it is in. I took from each file the floors whose middle is in another tile, on six tiles laid over four map tiles: the game then has holes of 269 to 301 m2 along the edges, and `loaded` returns exactly the same floors. So verify would also pass finding 4's own fault, a missing neighbour file. The levels are joined too: a floor missing from level 0 and present on level 1 is not seen.

4. **Fix 4 can write a file for a tile that has no floor inside the output (new, made-up case only).** The test is by bounding boxes that may only touch. A floor from x = 0 to 100, tiles of 100 m and an output to x = 150 now give a file 1_0 with the rectangle [100, 0, 150, 90], nothing drawn and two floor triangles that only touch the edge. HEAD wrote no file. By reading `src/solvedTerrain.ts` (I did not run it), the game would then cut its own ground there and make all 50 x 90 m solid. It did not occur in real solves: in all 14 tiles level 0 covers the whole output, with 0.00 m2 left open. Asking for a real overlap with the rectangle would close it.

5. **A miss of the bar is not "always fail" (there before the change).** If the run before has no photo report of a region, or F1 has none, the verdict is "open" although F1 or F2 misses the bar. This is so under all three rules. It never passes, so nothing slips through; the sentence in the fix's description is too strong.

6. **F2's photo report is not checked for its number of tiles (there before the change).** An F2 report of 3 tiles beside F1's 64 is taken as the noise and as F2 meeting the bar: the item passes. In the same way F1 with 60 tiles against 64 is only "open" when F2 is missing, though that is no noise.

7. **Other mutants the tests do not catch (new tests).** Every payload test has the origin at 0,0, one output box and a strip along x only. These pass: the origin's sign turned round; y using x's origin; the y axis not walked; only the first output box; a limit of 1 m instead of 1 cm; `loaded` reading level 0 only; `loaded` adding floors to what is drawn; all owners the same; the skip looking at level 0 only; the gate leaving the bar's miss out of the names. The code itself is right on these: the real origin (17313.84, 13069.33) with strips along both axes worked. (A mutant without `ground` in the skip also passes, but in the 14 tiles it changes nothing, as those triangles have a level anyway.)

## Fix 3: verify judges what the files hold

- The finding is real: HEAD's verify gives one mesh as both, so it cannot see a drawn street with no floor.
- The floors are complete. In all 14 tiles, whole and shifted four ways, every triangle with a level that reaches into a file's part of the output is in that file at its level, and those that are also ground are in level 0. None is missing. No drawn street, path, land or ballast lacks its floor: each is itself a floor triangle.
- Negative tests: I dropped one floor triangle (0.55 to 3.12 m2) from the files under 5 streets or paths in each of 3 tiles. All 15 gave new faults, "support" on the collision side only (1 to 11 points).
- `loaded`: equal triangles are kept once, and the last owner's name is used; that touches only the words of a problem. Degenerate triangles are kept and do no harm. No tile has two triangles that are equal after float32. Rounding moves a corner by 0.23 mm at most. 60_62 has 6 triangles that become flat by rounding.
- Sites, HEAD against the fix: italska has the same faults and exit code 1 in both; prague has none in both. wilsonova fails in both: its clearance faults go from 1238 to 1650 on the drawn side and from 1238 to 515 on the floors, the rest is the same.
- Other readers of build.py's pickle are `terrain3_compare/traverse.py` and `terrain3_compare/photo.py`. They read keys that are unchanged. Old pickles are refused by verify with a clear message.

## Fix 4: the tiles the output reaches into

- The finding is real but small on real meshes, whose faces are about 2.5 m or less.
- Whole tiles: all 14 are byte for byte the same with HEAD and with the fix, the same files and no more (60_62 also writes small files for 60_63 and 61_62 in both). The sites italska and prague, written over the built map's grid, are the same too.
- Windows that are not whole tiles: I laid each solve on a grid shifted along x by 2 m, 0.5 m, 1 cm and 5 mm, and along both axes by 125 m, -3 m and 0.2 m. Every file HEAD writes is the same byte for byte. Only the shift of 0.2 m differs, by 15 added files: 14 corners of 0.2 x 0.2 m (2 or 3 floor triangles each) and one strip of 249.8 x 0.2 m (54_58 into 54_59, 252 floor triangles). All 15 draw nothing, as their faces are drawn by the tile next door.
- A strip of 5 mm still gets a file, in HEAD too, because triangles have their middle in it. The 1 cm limit is only for tiles without one.

## Fix 5: the photo mesh under the rule "grid"

- The finding is real. I ran `judge_photo` on 126 mixes: the run before present or missing; F1 missing, or the same, worse or better, with the bar met or missed; the same for F2; and the rules same, floors and grid.
- Exactly five states change, all under grid with F2 missing: F1 the same or better with the bar met goes from pass to open (2), and F1 same, worse or better with the bar missed goes from open to fail (3). F1 worse with the bar met stays open.
- With F2 present nothing changes: a miss by either run fails, and a loss within F1 and F2's difference passes. Under same and floors nothing changes. This is what the rule's text asks for: the bar met in both runs.

## Tests

The payload, gate, gate_floors, gate_labels and census tests pass with the fix (105 tests). Of 27 mutants tried on the new and gate tests, 13 were caught there and one more (the embankment's deck left out of level 0) by `test_terrain3_build`. I did not run the whole suite.
