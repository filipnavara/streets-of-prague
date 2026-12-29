ADVERSARIAL CHECK of cover-lidar (A) and wall-place (B)

**VERDICT**
- **A, cover-lidar.patch: READY.** I could not refute it. It moves no floor.
- **B, wall-place.patch: NOT READY.** It passes every written limit of step 2 that I ran and is better on balance. It also adds a fault its report does not mention: two walls for one step, up from 301 m to 937 m. It should go back for repair.
- **The two patches do not apply together as delivered.** Both change `Lidar.__init__` in corridors.py. I made and tested a merged version (section 3).
- Every place below is UNVERIFIED. I opened no Google Maps, Street View or 3D imagery. The photo mesh was used only to judge.

## 1. Lane A, cover-lidar

| Attack | Result |
|---|---|
| Fresh archive of a43d0caa2, patch applied | Clean. verdict.py keeps its bytes (md5 e6d211d7...) |
| Test suite | 925 run, OK, 2 expected failures |
| Its 14 new tests on the old code | 5 fail and 2 error, as reported |
| My shuffle, 12 tiles (the 5 roof-street tiles and 7 others) | Same mesh to the byte in all 12, for each of three changes: 5 to 40 m of noise, all holes, all 1000 m |
| My own cover mask, from the raw records | Agrees with the solver's, cell for cell |
| My trace of height and spread reads | No reader's answer depends on LiDAR under cover, except a roof street on its own roof |
| Streets that lost a good height (6,210 routes, 163 units) | None. In 59_62 and 59_63, 174 readings shifted station along the same route, one for one. Two readings were gained |
| Largest move of any route's height | 6.5 mm |
| Three changed meshes (79_67, 59_62, 60_63) | 0 m2 over 1 mm; the largest move is about 0.01 mm |
| Gate, run again from the kept solves | Same text as the lane's: OPEN, 34 pass, 0 fail, 1 open, 11 told |
| My 4 mutants | All killed |
| On the newer commit aad4be932, the 5 roof-street tiles | 0 m2 over 1 mm; the shuffle is the same to the byte |
| Place-specific rules | None |

- The worktree moved to b758dd1aa while I worked. The patch applies there, but I solved and tested nothing on that commit.
- The two rewritten older tests are right: they now say that only the roof's own street reads the roof.

**Two limits of what A achieves**
- **Cells the checker calls covered but the solver does not are still read.** Changing them moved the mesh in 11 of my 12 tiles (all but 87_73). The lane told of this and left it.
- **The owner question on roofs is real.** I raised only the allowed roofs' LiDAR by 1 m:

| Tile | Floor moved over 1 cm | Of it, floors 2 m or more under another | Largest jump |
|---|---|---|---|
| 60_62 | 10,242 m2 | 313 m2 | 5.9 m |
| 60_63 | 4,549 m2 | 367 m2 | 7.4 m |
| 79_67 | 605 m2 | 0 | 1.1 m |

A 1 m change at the roof can therefore flip a decision by several metres.

## 2. Lane B, wall-place

**What holds**
- The suite passes: 965 run, OK, 2 expected failures. There are no place-specific rules.
- My own measure of step 2's limits, on all 161 tiles and both grids:

| | Limit | Map grid | Tile grid |
|---|---|---|---|
| (a) wall that differs, 100 against 150 m | 0 m | 0 | 0 |
| (b) wall that differs, 120 edges | 0 m | 0 | 0 |
| (c) bars +10 %, all / over 0.7 m | 8 / 3 % | 4.87 / 1.21 | 4.65 / 1.13 |
| (c) bars -10 %, all / over 0.7 m | 8 / 3 % | 5.58 / 0.14 | 5.29 / 0.17 |
| (c) stations shifted by half | 5 % | 4.88 | 4.83 |
| (d) photo mesh, missed / false | 36 / 134 m | 22 / 18 | 22 / 16 |
| (d) LiDAR ruler, missed / false | 250 / 800 m | 178 / 544 | 172 / 506 |
| (e) undecided | 2 % | 0.23 % | 0.19 % |

- For (d) I used the lane's kept ruler points. I made them again on 4 tiles and they were identical. I did not re-run (d)'s test for strips with no step.
- Closed gaps are mostly real. Of 1,141 m of new wall with no old wall across it, the photo mesh can judge 139 m, and 94 % of that has an abrupt step. Walls of under 1.5 m that both versions have score 90 %.

**What does not hold**

1. **Doubled walls, not reported.** Two parallel walls now stand inside one strip for the same step.
   - Old: 301 m at 195 places in 69 tiles. New: 937 m at 463 places in 107 tiles.
   - On 12 of the worst tiles, taking out the second round of `_place` cuts it from 298 to 33 m. Taking out `_bridge` leaves 167 m.
2. **LiDAR's rise is not where the wall is.** On strip walls in the open (2,217 m judged), the photo mesh has the step 0.56 m further down than LiDAR's rise, by median.
   - 18 % is over 1 m lower and 1 % is over 1 m higher. Where there is a parapet or rail, 23 % is over 1 m lower.
   - The new rule takes the line nearest LiDAR's rise, so behind parapets it can pick the inner line. The lane's 15.7 to 9.4 % "by LiDAR" is therefore partly the rule judged by its own ruler.
3. **A third of the moved walls got worse by the photo mesh.** Of 1,066 m that moved, 269 m can be judged: the new line is nearer on 150 m, the old one on 90 m. By over 1 m, 95 m is better (26 places) and 49 m is worse (24 places).
4. **Tests have holes.** I made 10 mutants and 5 live. Four change walls on 27 real tiles, by 8 to 97 m. The most important one treats cells under cover as LiDAR's own (97 m). That is the owner's rule, and no test guards it. The code itself obeys the rule: with all LiDAR under cover changed, walls on 12 tiles moved 0 m (tested in the merged tree).

**Blind looks**
- **Walls:** 24 places, 12 of them moved. Of the moved ones, 4 are clearly better, 2 even, 2 worse (59_61 and 60_62), 1 uncertain, and 3 I could not judge.
- **Gaps:** I drew 20 "closed gaps". 7 were really walls moved across a strip, so only 13 were closures. Of those 13 I saw a step at 3, was unsure at 1 and saw none at 9. My pictures could not show steps under about 1 m, so the 94 % above is the better evidence.

**Part 2 (buildings on two levels).** I did not re-run its counts or its prototype. They stand as the lane's own.

## 3. Putting the two together
- cover-lidar.patch fails on top of the wall patches, and s2/walls.diff fails on top of cover-lidar.patch.
- Merged patch, to apply after cover-lidar.patch and in place of walls.diff, strip-foot.patch and wall-place.patch: $S/seams/next/cover-wall-check/out/walls-after-cover.patch
- sha256 d543ddecbe33e6d2ef1224470a43b4ac14a796c2b07b64b0aa5c31335dca5aa3
- It still contains B with its faults. Its only new code is the `stand` line in `Lidar`.
- Suite on the merged tree: 979 run, OK, 2 expected failures. Walls on all 161 tiles (map grid) are the same as without A: 0 m differs.
- `git apply` run inside $MAIN without `GIT_CEILING_DIRECTORIES` can report success and change nothing. It did so to me. Earlier "applies cleanly" claims made that way should be checked again.

## 4. Faults to accept by name

**For A: no new fault.** One item stays open and one is told:
- census/79_67 has no photo mesh to judge by. 0 m2 moved there.
- OSM/w907495320, clearance 0.25 m where 4.20 m is needed, at 50.094575, 14.501547. It is an old fault with the same value.

**For B, only if the owner takes it as it is.** These are the largest, not a full list.

Walls that moved to a worse line, by the photo mesh:

| Tile | lat, lon | Length | Worse by |
|---|---|---|---|
| 60_63 | 50.084262, 14.434827 (both sides of a raised road, inside its parapets) | 12.0 m | 1.5 m |
| 62_65 | 50.088356, 14.442619 | 4.6 m | 3.9 m |
| 60_63 | 50.084365, 14.434607 | 4.5 m | 1.3 m |
| 54_59 | 50.075973, 14.413791 | 3.9 m | 6.9 m |
| 63_64 | 50.086923, 14.444481 (stations beside it got better by as much) | 3.8 m | 3.4 m |
| 59_60 | 50.078634, 14.432930 | 2.7 m | 6.2 m |
| 54_58 | 50.072907, 14.413823 | 2.4 m | 3.8 m |
| 61_64 | 50.086627, 14.437872 | 1.7 m | 4.5 m |

Doubled walls:

| Tile | lat, lon | Length | Apart |
|---|---|---|---|
| 54_58 | 50.074097, 14.413617 | 20.3 m | 8.1 m |
| 62_64 | 50.086057, 14.443157 | 15.2 m | 6.7 m |
| 54_57 | 50.072157, 14.413793 | 15.2 m | 0.9 m |
| 68_43 | 50.040119, 14.463979 | 14.7 m | 1.3 m |
| 57_55 | 50.067425, 14.425894 | 11.6 m | 5.4 m |
| 65_65 | 50.088770, 14.450998 | 9.4 m | 3.0 m |
| 65_65 | 50.090001, 14.451851 | 8.8 m | 8.5 m |
| 60_61 | 50.080506, 14.435576 | 8.6 m | 5.2 m |

Left by the lane itself: 61_64 at 50.086744, 14.439121 is not repaired. Step 4's sheet still fails L4 with 57 places, the largest new one at 50.065506, 14.416123 (55_54, 66 m2). I did not re-run that sheet.

## 5. What the owner must decide
1. **May a roof's LiDAR move a floor below it?** A street on a roof lawfully reads that roof. The solver ties floors together, so some lower streets, land and subway floors follow it, by up to several metres. Either accept this, or ask for a rule that stops it at the roof.
2. **May a street on a roof read LiDAR where the survey also has a deck there?** This is about 85 m in 60_62 and 60_63. The docs and the code disagree. The patch keeps what the code does today.
3. **Should LiDAR just beside decks, and on raised ways the survey lacks, be shut off too?** No rule forbids it now. It moves floors in many tiles.
4. **Walls: repair first, or take B now?** I recommend repairing first: no second wall in the same strip, a rule that holds behind parapets, and a test that LiDAR under cover is never used to place a wall. Nothing in the solver uses walls.py yet, so waiting costs no floor.
5. **Houses between two ground levels.** The lane's best rule cuts half way under the house, but its best-scoring form cuts far too much. The choice can wait until a limited version has been tried.

## 6. Not done
- No full gate on a commit after a43d0caa2.
- No city build, no deployment and no fresh-draw tiles.
- My shuffle covers 12 tiles, not 161. The lane's covers all 161.
- docs/terrain-v3-city.md still needs its sentence on roof streets (line 698).

**State.** None of my processes is running and my junctions are unlinked. I wrote nothing in the worktree or in other lanes' folders. Tools, logs and pictures (pics/worse.png, pics/double.png) are in $S/seams/next/cover-wall-check. Trees and runs are in $BIG/cover-wall-check.
