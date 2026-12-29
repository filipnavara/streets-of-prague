STATION STREETS, ADVERSARIAL CHECK: all three patches are ready to land. I found no regression that should block them. One footpath fault must be accepted by name, two small gate failures must be waived, and some rules have no test yet.

I worked from a fresh archive of 20764d684 plus pit.diff plus the three patches, in order. "Before" below means 20764d684 plus pit.diff. HEAD moved to 0444232c5 while I worked; I did not test on that.

## Verdict per patch

| Patch | Verdict | In the game |
|---|---|---|
| 1-turns | Ready; correct the commit message | Wilsonova's strip was a hole 3.4 m deep that stopped cars. It is now level at 209.7 and cars drive over it. The shelf in the lower loop is gone. |
| 2-slots | Ready | The 0.44 m2 pit is closed and cars cross it. |
| 3-ways-out | Ready as a partial cure | The open pit is gone and one can walk over the ground there. The passage itself still does not work. |

## What I reproduced
- **Solve:** I solved all 163 units, not only the changed tiles plus 8. All 163 mesh digests equal the author's G. The same 12 units (11 tiles) differ from H.
- **Gate H to mine:** same result, FAIL with 35 pass, 2 fail, 3 open. All the figures I compared are the same.
- **Tests:** the terrain3 suite passes (950 tests, 2 expected failures). Each new test module fails on the base. Patch 1 alone and patches 1+2 pass their own and neighbouring tests. Patches 2 and 3 also apply alone and pass their own module. I did not rerun the rest of the pipeline suite.
- **verdict.py:** same bytes as in the base.

## What the gate does not ask (before to after, the 11 changed tiles)
- **Steps across mapped ways:** none new on any street. 60_62 goes from 170 to 165. The only new entry is on the stairs OSM/w431095416, which we do not draw: one step of 4.64 m where there were 6.85 and 2.07 m.
- **Lost floor:** none. No way point is without a floor, and the floor plan is unchanged in all 11 tiles.
- **Pits and spikes:** three gone, one new, all in 60_62. The new one is the 0.06 m2 pit, 3.4 m deep, at (-2250.2,2487.6) that the author reported. It lies at the edge of the paving, against an older step. Cars I drove along the ramp about 2 m from it were not stopped.

## In the game
I used a small map of 41 solved tiles, 36 of them from my own solve. The other 5 are older solves, and 6 tiles of the earlier test map had no kept solve left. I ran the same map without the three patches beside it.

- **drive-through, with the original sample point 14.43372686:** passes completely with the patches. Without them it fails on "the full width of both carriageways": 26.2 m there instead of 29.7 m.
- **Strip:** cars from 6 of 8 directions now pass the spot. Another ends 0.3 m past it at a wall, and one starts on the road below. Before, none of the 8 got across.
- **Pit 2:** cars that start on the upper level now cross it. The larger opening beside it, around (-2255,2582), is still there, as the author says.
- **Passage, above:** one can walk across and along it. Before, the walker stopped at the edge of the pit.
- **Passage, below:** see the correction below.

## Corrections to the report
1. **Its account of cause 1 leaves out the main effect.** The largest change is 25.8 m2 of the upper carriageway, raised from about 206.5 to 209.7 at (-2282.7,2483.0). That is the reported fault. The report and the commit message describe only the shelf that was too high (8.3 m2 at (-2278,2566) and 5.6 m2 at (-2286,2569)). The message should say that the strip was too low.
2. **The passage is worse off than "2.6 m not drawn".** The subway OSM/w431095424 leading to it is drawn for only about 36 of its 94 m, both before and after. What remains at the passage is a closed chamber of 13.4 m2 that nobody can reach from either side. This is older than the patch; the patch only takes away the hole above it.
3. **"All 19 mutants killed" does not mean the rules are covered.** See below.

## Mutants
I made 19 of my own (7, 6 and 6). Seven were killed and 12 survived.

- **One changes nothing by construction:** a1.
- **One matters on a real tile:** a2, which drops the 7 m limit where `lie` calls `reached`. No test notices, but the mesh of 60_62 changes. This needs a test.
- **One is a hole in the parity check:** a6. If terrain3_reference.py ignores the new `nearest` argument, test_terrain3_exact still passes, so parity never reaches the new rule.
- **Nine change none of the five tiles I solved with them** (60_61, 60_62, 60_63, 61_63, 58_65):
  - Patch 1: another street's paving counted (a4), and a gap at the cell's own end forgiven (a7).
  - Patch 2: b1, b2, b3, b4 and b6. From reading the code, b4 and b6 probably cover for each other.
  - Patch 3: a passage that meets the middle of another way (c4), and one that meets an underground street (c5).

I would add tests for a2 and a6 soon. Neither has to hold up the landing.

## To accept by name
1. **regions/60_62 OSM/w1335929231**, footpath, grown from 4 to 26 points, worst +3.15 m. I recommend accepting it: an open pit became a closed chamber that was already unreachable. Keep the subway as an open item.
2. **census/51_17 and census/69_78**, which the photo mesh cannot judge. In 51_17, 0.4 m2 of road/w906486684 moved by up to 0.08 m. In 69_78 the author found no top floor moved over 5 cm, and I found no new step, pit or lost floor.
3. **Land in regions**, open because only 8 % of the 1 m2 that moved could be judged.
4. **The two FAIL lines:** footpaths nearer over 1 m2 and further over 2 m2, all by up to 0.25 m; and land over 1 m off, 68.9 to 69.0 m2. Both are too small to see. Some of the footpath change is in 60_64, where the passage OSM/w314902578 now lies on the land, up to about 0.2 m higher.

## Not done
- I did not check Google Maps or Street View. The photo mesh was used only through the gate, so all places stay **unverified**.
- I did not trace the subway's depth, the ramp road/w121243364@5, the two openings beside road/w27124955@0, or the 0.8 m2 in 58_65.
- I did not rerun the count of streets standing on two heights (50 to 47).
- I did not solve these patches together with the other lanes' work.
- For a few minutes one short comparison ran beside six workers, so seven processes in all.

I wrote nothing in the worktree. My junctions are unlinked, and my servers and workers are stopped.

## Files
In $S/seams/next/station-streets-check:
- out/gate-H-Z.txt, out/moved-P-Z.txt, out/steps-P-Z.txt, out/pits-P-Z.txt
- out/mutants.txt, out/mutants-real.txt
- out/drive-through-Z.txt (with the patches), out/drive-through-P.txt (without), out/drive-Z.txt, out/drive-P.txt
- pics/strip-before-over-after.jpg, pics/pit2-before-over-after.jpg, pics/loop-before-over-after.jpg, pics/passage-before-over-after.jpg (some "top" views show only fog or a cut-away)
- logs/suite.log

My run is $BIG/station-streets-check/runs/Z. The maps are map-Z and map-P in $BIG/station-streets-check.
