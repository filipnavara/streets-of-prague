LANE B, wall-place. Part 1 is repaired, tested and measured, with a patch. Part 2 is counted, and three rules are prototyped on the 12 tiles.

All places are UNVERIFIED against Google Maps or Street View. The photo mesh was used only to judge.

PATCH
- $S/seams/next/wall-place/wall-place.patch
- sha256 21052c969cee81202ff1933e88b3f90cd378d915dc667ef25212ed6759ac53e3
- It touches only pipeline/terrain3/walls.py and pipeline/test_terrain3_walls.py.
- It applies after s2/walls.diff and s4-tests/patches/strip-foot.patch on an export of a43d0caa2, and I checked that. verdict.py keeps its bytes.
- I did not check it on aad4be932, where the worktree's branch stands now.

PART 1. WALLS ON THE WRONG LINE, AND GAPS

Causes
1. LiDAR smears a sheer wall over 2 to 3 m. Several surveyed lines then lie in one unread strip, and the lowest one was always taken.
2. The other lines of the strip were dismissed even when the chosen line told of no wall. That left holes.
3. A run stopped wherever the strip happened to be wide enough for the same step to count as "no steeper than stairs".

The rule now
- The wall stands on the strip's line nearest to where LiDAR goes up, read on five profiles over 4 m each way. Of lines within CLEAR (1 m) of the nearest, the lowest wins.
- If the rise is under cover, it is the lowest line that the visible low ground does not leave behind.
- A line that tells of no wall is passed over. Of two lines that each name the other, the lower has the wall.
- A run goes on through a "gentle" strip between two walls if the step stays over GO on the same side, within RUN of a start both ways.
- There is no new constant. PAST goes from 72 to 77 m, because the lines beside a run now matter; reach is 96.9 m, under the 100 m of records.
- HIGH is renamed ASIDE.
- Time is about the same: 8.5 and 9.2 s a tile before, 8.8 and 8.3 s after, in two runs.

How common, 161 tiles, map metres ("off its place" = over 1 m from the step, with another surveyed line over 0.5 m nearer)

| | before | after |
|---|---|---|
| strip wall off its place, by LiDAR | 2,251 of 14,335 m (15.7 %), 113 tiles | 1,405 of 14,965 m (9.4 %), 113 tiles |
| strip wall off its place, by photo mesh | 202 of 2,625 m (7.7 %), 20 tiles | 71 of 2,620 m (2.7 %), 17 tiles |
| step over 0.7 m told, no wall between its sides | 1,356 m | 392 m |
| breaks of 3 to 12 m where the ground still steps | 267 (1,509 m), 86 tiles | 219 (1,253 m), 77 tiles |
| breaks up to 3 m still stepping | 996 (1,099 m) | 1,241 (1,147 m) |

- The last row is worse: the wall now changes line more often, in short sideways moves.
- Taking the nearest line strictly gave 1.6 % off by LiDAR, but made far more short breaks (2,189 still stepping). A 0.5 m tolerance gave 3.3 to 3.9 % off by LiDAR, but broke the limit on shifted stations (5.35 % against 5 %). The 1 m tolerance is the one that passes.
- I chose it after seeing that failure on the tuning tiles. It reuses CLEAR, but it is a choice made on these tiles.
- What is left of the longer breaks is mostly a step under 0.35 m at the line (59), no surveyed line (48) and gentle strips (46).

The three named places (pics/three.png)
- 54_59 (-3690,1898): the wall now stands at the photo mesh's step in the section. There is still one sideways change of line in the 30 m view.
- 55_54 (-3390,658): moved about 1.5 m up to the next line, and the gap there is closed.
- 61_64 (-1895,3014): NOT repaired. The real step is about 1.5 m further on, under the deck's margin where LiDAR may not be read, so the low line stays by rule.

Limits of plan step 2, all met on both grids

| | limit | map | tile |
|---|---|---|---|
| (a) wall that differs, records 100 against 150 m | 0 m | 0 | 0 |
| (b) wall that differs on the 120 edges | 0 m | 0 | 0 |
| (c) bars +10 %, all wall / over 0.7 m | 8 / 3 % | 4.87 / 1.21 | 4.65 / 1.13 |
| (c) bars -10 %, all wall / over 0.7 m | 8 / 3 % | 5.58 / 0.14 | 5.29 / 0.17 |
| (c) stations shifted by half, 107 tiles | 5 % | 4.90 (was 3.95) | 4.85 (was 3.83) |
| (d) photo mesh, missed / false | 36 / 134 m | 22 / 18 | 22 / 16 |
| (d) strips with no step | 5 % | 0.78 % | 0.23 % |
| (d) LiDAR ruler, missed / false | 250 / 800 m | 176 / 542 | 172 / 506 |
| (e) undecided, nothing within 12 m | 2 % | 0.23 % | 0.19 % |

- The shifted-station limit is met with almost no margin, and it is the price of this repair. Of wall over 0.7 m, 3.28 % moves (was 2.03 %).
- On tile metres in (b), a station's kind differs on 0.88 m and its step on 7.47 m, on two edges. The wall itself does not differ. The old code gives the same figures there.

In step 4's sheet (my copy of its code with this walls.py, its 12 tiles, "surveyed"), against d-surveyed
- L4 goes from 60 places, 792 m2, to 57 places, 724 m2. It still FAILS.
- Wall ends rise from 1,246 to 1,447.
- L1, L2 and L3 pass. Ten L4 places are gone and six are new. The largest new one is 55_54 (-3542.5,652.5), 66 m2; I did not look into it.

Tests
- 11 new tests, among them the missing one for a line met only after a lone LiDAR point. It passes with strip-foot too.
- On the old walls.py, 8 of the suite's tests fail: 7 new ones and the updated PAST test.
- 17 mutants, all killed in the last run. Three earlier survivors led to new or sharper tests. I removed two others because they change nothing, and replaced one that was badly made.
- Whole suite: 965 run, OK, with 2 expected failures.
- Step 4's sheet tests pass with the new walls.py. Two older wall tests in that tree fail there until they get this patch (HIGH, and PAST 72).

PART 2. BUILDINGS BETWEEN TWO GROUND LEVELS

Count on the 161 tiles
- There are 7,765 buildings on 152 tiles.
- 297 of them, on 72 tiles, have ground on opposite sides that differs by over 0.7 m and more steeply than stairs, for 3 m of rim or more.
- At 1,382 of them, on 138 tiles, the ground beside the outline jumps by over 0.7 m, as where a wall runs into it. Either case: 1,416 buildings on 138 tiles.
- Another 3,360 have over 0.7 m between opposite sides, but gently.

The 297 (median, and 90th percentile)
- Area 94 and 568 m2; 112 are under 50 m2 and 15 are over 1,000 m2.
- Step 3.4 and 6.8 m. Width across 3.7 and 8.1 m. Narrow wings and corners count too, so some are not whole houses on two levels.

What is known at their rims
- LiDAR within 3 m on 17,552 of 18,785 m of open rim (93 %), nearly all of it within 1.5 m.
- A survey height within 1 m on 1,570 m (8 %), median 0.4 m off LiDAR. Some are far off (up to 42 m), so not every such height is the ground's.
- walls.py has a wall on 18 % of the low side's outline and 26 % of the high side's.
- 55 have a street within 12 m of the low side, 56 of the high side, 41 of both.
- OSM maps an entrance at only 9 of the 297, 10 entrances in all, none on the steep rims. Entrances are practically unknown.
- 11 have a mapped way through them.

Three rules. The ground stays hidden by the building in all three.
1. Step at the low side's outline, high ground inside. A player sees nothing if the house model reaches down to the low ground. Otherwise a ground face shows at the facade. Doors and passages from the low side meet a wall.
2. Step at the high side's outline, low ground inside. A player sees nothing if the house is closed; if the model has no floor, a gap may show behind the high side's openings. Doors and passages from the high side drop.
3. Cut half way: each spot takes the level of the nearest outline, with a wall inside where the two differ. Both facades and both sets of doors meet their own ground. Only someone inside, or in a passage, sees the wall. A passage through is cut in the middle, so it needs its own sloped floor.
I did not check the house models' depth.

Prototype on the kept meshes of d-surveyed (the floor under buildings laid anew, no land solve)

| | L4, all | mostly under a building | cuts |
|---|---|---|---|
| as kept | 60, 792 m2 | 25, 422 m2 | |
| control: new floor, no cut | 70, 702 m2 | 29, 300 m2 | 0 m |
| rule 1, low side | 79, 708 m2 | 32, 306 m2 | 461 m |
| rule 2, high side | 78, 630 m2 | 33, 235 m2 | 448 m |
| rule 3, half way | 66, 425 m2 | 17, 36 m2 | 607 m |
| rule 3, cuts run out to 0.35 m | 47, 380 m2 | 0 | 5,266 m |

- These counts include the ends of the new cuts as wall ends. At the old ends alone, plain rule 3 leaves 50 places, 8 of them under a building.
- The best is rule 3. Plain, it takes away over 90 % of the hidden steep AREA, but the total NUMBER of places rises, because each cut's tip is a small new one.
- Run out to 0.35 m, it removes all 25 hidden places, and 60 falls to 47.
- As prototyped the run-out cuts far too much: it makes stripes where the ground slopes along a facade (pics/houses.png), and it crosses 36 mapped ways against 5. It needs a limit such as RUN, and an exemption for passages, before anyone builds it. I tried neither.
- With d-every, plain rule 3 gives nearly the same: 25 to 17 under buildings.
- With part 1's walls and the run-out, 57 falls to 45, and 23 under buildings to 0.
- The 6 places under decks are untouched. No rule here clears L4.
- 55_54 (-3332,637), 140 m2 in the kept mesh, is cleared by rule 3; small tips remain elsewhere in the same building.

NOT DONE
- No land solve, no city build, no fresh-draw tiles, no commit.
- N/s4/REPORT.md and N/s4-check/REPORT.md did not exist at any check, so I worked from those lanes' outputs and tools.
- The placement and gap figures are on map metres only. The limits are on both grids.

STATE
- None of my processes is running, and my junctions are unlinked.
- I wrote nothing in the worktree. It now shows four modified files that are not mine: pipeline/test_terrain3_gate.py, test_terrain3_gate_floors.py, test_terrain3_gate_labels.py and test_terrain3_l0_check.py.
- Logs, tools and pictures: $S/seams/next/wall-place (logs/mut.txt, logs/suite.log, logs/ab-C3-*.log, logs/v-C3-*.log, logs/sheet-C3.txt, out/proto-*.json, pics/three.png, pics/houses.png). pics/frag.png shows an earlier variant.
- Trees, inputs and runs: $BIG/wall-place (runs/s-C3 is the sheet with the final walls.py).
