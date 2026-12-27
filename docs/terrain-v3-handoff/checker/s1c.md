# Step 1c: the checker's rules, measured

Nothing is committed or deployed and no city was built. The patches in `patches/` were made on d20026251.
The worktree has since moved to 7447c3955, whose code change is `01-rails.patch` exactly. Patches 02 to 14 apply
there in order, with core.autocrlf=true, and verdict.py keeps its bytes. The suite was not run on 7447c3955 itself.

## Result

- **Series 01 to 13:** the whole suite passes (794 tests, 2 expected failures).
- **Planted faults:** 1,309 in 16 tiles. HEAD tells 1,306, the new checker 1,308. None that HEAD tells is lost.
- **Rule C is held apart** (`14-C-track-record-HELD.patch`): it reverses a decision that a test in the repo writes
  down. With it the suite passes too (797 tests), but only because the patch changes that test. See "To decide".
- The new checker still gives some false alarms, listed below.

## Clusters on G's kept solves (no solving)

The nine tiles are also among the 96 regions, so the columns must not be added up.

| | Nine, all | of these undrawn walks | street | track | Regions, all | undrawn | street | track | Census, all | undrawn | street | track |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HEAD | 402 | 0 | 82 | 14 | 1,522 | 0 | 320 | 101 | 1,712 | 0 | 600 | 177 |
| + M hidden floors | 403 | 0 | 82 | 14 | 1,559 | 0 | 320 | 101 | 1,722 | 0 | 600 | 177 |
| + A undrawn walk told once | 334 | 133 | 77 | 14 | 1,402 | 239 | 295 | 89 | 1,703 | 20 | 596 | 177 |
| + B covered walk | 333 | 133 | 74 | 14 | 1,394 | 239 | 290 | 88 | 1,705 | 20 | 595 | 176 |
| + C track record (held) | 331 | 133 | 74 | 12 | 1,392 | 239 | 290 | 86 | 1,700 | 20 | 595 | 171 |
| + F no LiDAR under cover | 326 | 133 | 74 | 12 | 1,387 | 239 | 290 | 86 | 1,700 | 20 | 595 | 171 |
| + S+T steps | 333 | 133 | 74 | 12 | 1,380 | 239 | 290 | 86 | 1,685 | 18 | 595 | 171 |
| + L surveyed floor edges | 333 | 133 | 74 | 12 | 1,381 | 239 | 290 | 86 | 1,685 | 18 | 595 | 171 |
| + X who is blamed | 331 | 133 | 72 | 12 | 1,360 | 239 | 285 | 70 | 1,667 | 18 | 589 | 162 |
| + U underpass solve asked | 323 | 133 | 72 | 12 | 1,351 | 239 | 285 | 70 | 1,659 | 18 | 589 | 162 |
| + H tram headroom | 322 | 133 | 71 | 12 | 1,350 | 239 | 284 | 70 | 1,659 | 18 | 589 | 162 |
| **Series 01 to 13 (without C)** | **324** | 133 | 71 | 14 | **1,352** | 239 | 284 | 72 | **1,664** | 18 | 589 | 167 |

The rest are footpaths, and 2, 6 and 2 platform edges, which don't change. The per-rule rows were measured with C
in the place shown; the last row was measured on its own.

## Why nothing was said when the 60_62 walkways were 0.9 m too low

HEAD caught it by accident: its expected height there was falsely high. With that mended, 0.9 m lay inside the
1.8 m allowed to a hidden floor, and no counted flight joined those two ways. Rule M mends it:

- the allowance grows with the distance from a known height, and is nothing at a mouth;
- a way is told where its floor and the floor or step it joins are over the step limit apart;
- a connected floor is told on every way of it when most of its flights end over or under it.

w431095197 and w1295991727 are now told at 0.6, 0.9 and 1.6 m up and down, and when removed.

## Planted faults

187 stretches of up to 24 m, each with 7 changes: removed, and 0.6, 0.9 and 1.6 m up and down.
Tiles: 60_62, 59_61, 61_62, 61_63, 60_61, 58_64, 59_59, 61_65, 65_65, 55_59, 61_66, 76_39, 45_65, 60_76, 51_53, 72_54.

| Kind | Planted | HEAD | New |
|---|---|---|---|
| Street, open / covered | 385 / 98 | 385 / 98 | 385 / 98 |
| Track, open / covered | 140 / 28 | 140 / 28 | 140 / 28 |
| Tram, open / covered | 63 / 14 | 63 / 14 | 63 / 14 |
| Walk, open / covered | 315 / 98 | 314 / 98 | 314 / 98 |
| Flight | 98 | 98 | 98 |
| Underpass | 70 | 68 | 70 |

The total is the same with and without C. Three plants are told at the place but on a neighbouring way: 58_64 w337597316 at
+1.6 m, and 61_65 w1234050504 at +0.6 and +0.9 m, where the neighbour is told as undrawn.

## What vanished

275 clusters vanish (each place once, with C). All were sorted by script and the doubtful ones looked at.

- **139 "order" faults.** 90: the lower way is now told as undrawn. 47: the lower way is told itself. 2 (59_60): the
  lower way has its own floor there, so there was no fault.
- **136 others.** 59: undrawn walks, now told once. 24: the way is still told elsewhere. 53: the way is quiet now. In 7 of
  those the label said "kept solid" though a floor is there and is right; 7 are rule C's tracks.

**The seeded sample of 30** (seed 20261227, `out/sample.txt`): 26 were not real faults of the way blamed, or are
told elsewhere (19 order, 4 undrawn, 2 "kept solid", 1 false height). 4 are not settled: 55_59 w173026609 and
w483200326, 59_60 w29116933, 61_62 w1112285892. None is known to be real and hidden. The photo mesh shows only
tops, so everything under cover is **unverified**.

**One real fault had been hidden by rule A, and I mended it.** In 59_61 the 59 m tunnel w1554878793 has no floor and
lies on the street. HEAD told its branches only through a false height. Rule B now tells any tunnel walk that lies on
an open street for over 2 m (15 clusters: 4 in the nine, 2 more in the regions, 9 in the census).

## New clusters on track and streets

- **Track: none**, in all three sets.
- **Street: one**, census 76_39 w230462264 (garage lane, 192 points). Probably a false alarm of rule A: the lane is drawn
  steadily at 295 to 296 m under its roof, and it lost the height that undrawn deep walks lent it. Unverified.

New footpath clusters that aren't "undrawn": 12 in the nine, 37 in the regions (the nine's among them), 16 in the census.

- Real by the survey or the steps: the walkway at Muzeum in 59_61 (six ways, about 1.8 m low), 76_39 (walks of
  "level -0.5" drawn 10 m down), 60_62 w431095424 (0.72 m step).
- **Probably false alarms:** 64_60 (three ways: 29 steps are counted, but the map doesn't say which way they climb), 61_65 (about five of seven), 52_66 (three ways,
  a guess from steps without a count).
- The rest are unverified. The list is in `out/new-*.txt`.

## The gate

A report now carries the checker's name: a hash of expect.py, oracle.py, verdict.py and area.py. The gate refuses two runs with
different names, a run with several, and reports without one. Tried on the 300 census reports: same name passes,
different and missing names are refused.

To judge the reference again, without solving:
`python -m terrain3_compare.measures SOLVES OUT --reports FOLDER`. On three census tiles this gave the same features as
the runs above. Every kept reference has to be judged again once, since old reports carry no name.

## Parity

`02-parity.patch` is unchanged. `03-parity2.patch` reports a line with two verdicts in one tile, and an edge is not "exact"
if a line is torn or under 1 m was judged. On G's 12 inner edges none is exact; two have a torn line (0.1 m at 59_62/60_62,
0.07 m at 60_63/61_63).

## To decide

1. **Rule C.** `test_a_height_its_neighbours_and_the_ground_deny_is_replaced_and_told` says a surveyed track height that
   agrees with itself stays evidence, and a floor that leaves it is told. Rule C lets the neighbouring tracks outvote it
   when it makes a step no rail can climb. It removes 7 track clusters (60_61 twice, 67_41, 67_42, 73_49 twice, 74_71);
   in the six I looked at (not the second in 73_49) the floor is within 0.1 m of LiDAR. It drops them without a line in the report.
2. **Undrawn deep walks.** The task says this isn't decided, so they are told once with their metres and counted.
   But commit 27d1922b8 (after d20026251) writes that deep walks and the metro stay undrawn, listed and not faults.
   If that stands, leaving the label "absent" out of the count is a small change in area.py.

## Not done

- No imagery beyond the cached photo mesh was looked at (no Street View or Google 3D).
- A tunnel walk that lies on open ground that isn't a street is not told for that alone (59_61 w249842504, 8 m).
- The false alarms above were not mended.
- The rules were not tried on solves other than G.

## Proposed commit messages

Each ends with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

1. (01, already in as 7447c3955)
2. Terrain V3 parity: a tile edge is compared line by line
3. Terrain V3 parity: a line with two verdicts in one tile is told, and an edge needs a judged length
4. Terrain V3 checker: a hidden floor is held to what it joins
5. Terrain V3 checker: a deep walk nobody draws is told once, with its metres, and counted
6. Terrain V3 checker: a covered walk is on the covered floor, and a tunnel on a street has none
7. Terrain V3 checker: LiDAR is not read for what is below ground
8. Terrain V3 checker: a count of steps is believed only where a tread can be that deep
9. Terrain V3 checker: a surveyed floor edge gives a walk below its height
10. Terrain V3 checker: of two crossing ways, the one off its height is told
11. Terrain V3 checker: the underpass solve is asked before "nothing gives its height"
12. Terrain V3 checker: a tram's way closed to vehicles needs the tram's headroom
13. Terrain V3 gate: runs judged by different checkers are not compared
14. (held) Terrain V3 checker: neighbouring tracks outvote a record no rail could follow
