STATION STREETS (60_62): two of the three faults are cured. The third, the passage, is only partly cured. There are three patches, one per cause. The gate against H still says FAIL, and one grown fault needs a decision from you.

The worktree HEAD is now aad4be932, which already contains pit.diff, and my base has the same content (line ends aside). The patches apply in order on that base, under both line-end settings. verdict.py is unchanged. No place was checked in Google Maps or Street View. The photo mesh was used only as judge, so all places stay **unverified** in the sense of AGENTS.md.

## Causes and cures
**1. Wilsonova strip** (`1-turns.diff`: solid.py, plan.py, terrain3_reference.py)
- **Cause:** road/w8102867@4 has an upper ramp (about 209.4) and a lower loop (about 206) in one surface. `lie` took the level of the nearest line, even across the wall. The low carriageway at 205.9 is right (LiDAR and photo mesh agree). The wrong part was a shelf at about 209.5 along the wall.
- **Rule:** a cell takes the level of the line its own paving goes on to. This applies only when the two lines are over SAME (1.2 m) apart and the line is within 7 m.
- **Result:** the shelf is gone. The changed patches there are 8.1, 2.9 and 0.4 m2 nearer the photo mesh and 0.3 m2 further.
- **Rejected:** a threshold of 0.8 m raised the steps over 0.5 m in 58_60 from 4.7 to 23.9 m. With 1.2 m, 58_60 does not change.

**2. Pit of 0.44 m2** (`2-slots.diff`: plan.py)
- **Cause:** the solver cuts one ramp in two where it lands. The halves are then in two groups, and the joint between them was never closed. pit.diff does not cure this.
- **Rule:** a gap is closed if it is no wider than a joint, has paving all round, lies on that route's lanes and has both sides at one height.
- **Result:** 206.21 becomes 210.77, and the pit is gone.
- **Rejected:** a first form also cut off the tip of an island in 69_78, whose corner then sank 2 m. That is fixed and has a test.

**3. Passage w1335929231** (`3-ways-out.diff`: afoot.py)
- **Cause:** every building passage at a subway's end was taken as its way out and dug open to the sky.
- **Rule:** if both ends meet only ways below ground, the passage is roofed.
- **Result:** the open pit is gone (204.45 becomes 207.87, 2.1 m2 nearer the photo mesh).
- **Not cured:** the passage floor is solved at 204.45, while the survey suggests about 205.9. The land over the western end is too low to roof a passage at that depth, so about 2.6 m of it is not drawn. It ends blind, towards stairs (level -2;-1) that we do not draw anyway. The depth of the subway is a separate cause, which I did not work on.

## How often, on the 161 tiles
These are the tiles whose mesh each patch changes, from solving each patch alone:

| Patch | Tiles | Which |
|---|---|---|
| 1 | 8 | 55_58, 55_59, 58_65, 60_61, 60_62, 60_63, 61_63, 69_78 |
| 2 | 3 | 51_17, 60_62, 60_63 |
| 3 | 2 | 60_62, 60_64 |

- The single-patch solves covered the 11 tiles that changed in the full solve, not all 161.
- Top floors move by over 5 cm only in 51_17, 58_65, 60_62, 60_63, 60_64 and 64_65. 64_65 is pit.diff alone.
- Places where one street stands on two heights go from 50 (580 m) to 47 (544 m).

## Tests
- **New tests:** 29 in three modules. Each module fails on the base.
- **Mutants:** all 19 are killed. Two survived at first (b5, b6), and I sharpened their tests.
- **Terrain3 suite:** 950 tests pass, with the 2 expected failures.
- **Whole pipeline suite:** 3 other modules fail, and they fail the same way on the base: test_build_cache, and test_raster_cache and test_young_woods (skimage is not installed).

## Gate H to G
All 163 units were solved with the final code. 12 units (11 tiles) differ, and only those 12 reports differ. H is without pit.diff, so its effect is included. **VERDICT: FAIL** (35 pass, 2 fail, 3 open).
- **FAIL:** footpaths are nearer the photo mesh over 1 m2 and further over 2 m2, all by up to 0.25 m.
- **FAIL:** land over 1 m off the photo mesh goes from 68.9 to 69.0 m2. This passes with the 4 m2 allowance; total growth is 0.1 m2.
- **OPEN, to accept or refuse by name:** regions/60_62 OSM/w1335929231, a footpath fault that grew from 4 to 26 points (worst -3.05 m before, +3.15 m now). This is the blind passage of item 3.
- **OPEN:** 51_17 and 69_78 cannot be judged by the photo mesh. For land, only 8 % of the 1 m2 that moved could be judged.
- **Better:** streets are nearer over 19 m2 and further over 0. Street area over 1 m off falls from 117 to 91 m2. Two street faults are gone (58_65 w482307411, 60_62 w906205234). There are no new track or street faults.

## Left open
- **Ramp road/w121243364@5** near (-2240,2492), (-2252,2485) and (-2250,2470): about 205 m of step up to 4.8 m remain. The step lies between two surveyed edges inside one paving, which is another cause. Patch 1 improves 6 m2 there but leaves a new pit of 0.06 m2, 3.4 m deep, at (-2250.2,2487.6).
- **Two larger openings beside deck road/w27124955@0**, around (-2272,2602) and (-2253,2580): we have about 206 there, the photo mesh has about 210.5 to 211. They are unchanged by these patches and I did not trace them. They may be wrongly open.
- **58_65** at (-2687.2,3316.0): 0.8 m2 went from 192.66 to 189.40 and is further from the photo mesh, although the checker's fault there is gone.

## Other lanes
I found none of these three causes treated in the code of heights, p1d, cover-lidar, wall-place or source-trial. My edits also fit the p1d, heights and cover-lidar trees as they stood this evening. I did not solve them together.

## State at the end
- I wrote nothing in the worktree. It now shows four modified test files (test_terrain3_gate.py, _gate_floors.py, _gate_labels.py, _l0_check.py), changed at about 22:13 by someone else. My patches do not touch them.
- All junctions of my trees are unlinked and none of my processes is running. No city build, no deployment, no fresh-draw tiles.

## Files
In $S/seams/next/station-streets:
- patches/1-turns.diff, patches/2-slots.diff, patches/3-ways-out.diff, each with a proposed message beside it (`1-turns.commit.txt` and so on)
- pics/site1-wilsonova-before-after.png, pics/site2-pit-before-after.png, pics/site3-passage-before-after.png (H left, G right), pics/other-pits-2262-2590.png
- out/gate-H-G.txt, out/changed-H-G.txt, out/seams-H.txt, out/seams-G.txt, out/pits.json
- out/mutants-2.txt has the mutant run; a5 is in out/mutant-a5-again.txt, b1 to b5 on the final code in out/mutants-b.txt, b6 in out/mutant-b6-again.txt
- logs/suite.log

Final run: $BIG/station-streets/runs/G. Solved code: $BIG/station-streets/code/F.

## Proposed commit messages
Each ends with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`. The full texts are in the .commit.txt files.
1. Terrain V3: a street that turns back beside itself takes the level it goes on to
2. Terrain V3: no pit between a deck and the street its own route lands on
3. Terrain V3: a passage between two subways is not cut open to the sky
