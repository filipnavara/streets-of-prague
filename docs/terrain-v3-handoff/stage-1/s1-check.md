# Adversarial check of step 1 (parity tool, ledger, "before" map)

K = $S/seams/next/s1-check. My scripts are in K/tools and their output in K/out. Nothing outside K was written, no solve was run, and nothing of steps 2 onward was built. I opened no imagery, so **every place named here is unverified**. I call no wall, height or fault real or false.

## Verdict

**The go condition of step 1 holds, and the measured numbers are right.** Four things must be corrected before the later steps rely on them:

1. `parity.py` can call an edge "exact" when one tile lacks a route or a surveyed line altogether. Steps 2, 6 and 8 use it as their go test.
2. Step 8 is credited with 21 repairs that nothing supports.
3. "Shown by a run" is too strong for the 32 clusters given to steps 2 and 4.
4. The group rule did not cure w172903308. The fault moved about 20 m along the street and grew.

## 1. Parity tool

**Confirmed**
- I read the edges with separate code. It cuts the gate's own kept meshes with a plane and measures walls by line length instead of sample points. I did all 13 edges, not three.
  - Largest steps agree to the millimetre, metres over 1 cm and 5 cm to 0.25 m, and metres over 5 mm to 0.5 m.
  - Wall metres agree to 0.5 m. The witnesses read 35.31, 0 and 77.08 m, against 35.25, 0 and 76.75.
  - Floor count and level agree everywhere. My reading compares only the kind of owner, so it confirms the owner metres on three edges (28.5, 3.5 and 42 m) but cannot test the 1.75 m on 60_61/60_62.
- With 300 m of records I also get 1.191, 0.068 and 0.342 m. The 0.068 m lies at y 2514.8 and the 0.075 m at y 2635.05, so these are two different spots on the subway.
- Street groups, read by my own code on four edges, give the same metres: 149.5, 248.5, 113.5 and 98.
- The no-walls run reproduces on all 12 edges.
- The lane's 33 tests pass.
- I planted differences in real sides of 60_61/60_62: height, level, owner, surface, a hole, a floor above, a floor below, a wall verdict, and five route decisions. Each was told by the right measure. A planted "cut" could not show, because that route already differs there.

**Wrong or missing**
- **A route solved by one tile and absent from the other reads as exact.** `side_of` writes no points for a way without a corridor, so the loss goes to "in one tile only". Neither "differ" nor `exact()` counts that. In a made-up pair with 12 m of such route, `exact` is True. On a real edge, dropping a 14.5 m route *lowered* the transport figure from 288.5 to 274 m.
- **A wall on a line the other tile does not judge also reads as exact.** Taking away one tile's 9.5 m wall line lowered the wall figure from 44.5 to 35 m.
- Today this hides no route: "in one tile only" is 0 for routes on all 13 edges. It does hide surveyed line: 14.5 m on 60_61/61_61 and 15 m on 61_62/62_62. The lane's report does not mention either.
- **The group metres overstate the disagreement.** One street in another group marks every street of both groups. The least length of street that would have to change group is 93.5 m (not 149.5), 148 (not 248.5), 41.5 (not 113.5) and 24.5 (not 98). Zero still means zero, so the go test is unaffected; the size is not a measure of work.
- The wall band is fixed at 5.5 m. Step 2 (b) asks for the whole 100 m band, so the tool needs a width setting.

## 2. Ledger

**Confirmed from the raw reports**
- There are 402 clusters in the lane's reports, the gate's told reports and the gate's own reports, with 9,652 problem points in each. Kinds, labels and tiles agree, and every ledger row matches one cluster.
- The table by cause and the table by plan step both add up to 402. The 30 largest footpath faults split as stated.

**Causes I traced (17 routes, 15 causes)**

| Cause | Route | Result |
|---|---|---|
| More than a storey down | w1409995295 | Confirmed. No floor below; the checker rides the street up to 11.9 m above |
| Underpass, height between ends | w29116930 | Confirmed. Floor at 207.16 all along; the checker expects 209.1 to 211.1 |
| Same cause | w276923576 (254 points, the largest) | **Wrong in words.** For most of it the solved floor (204.4) is within about 0.2 m of the checker's own height. The checker rides the platform about 5.8 m above instead |
| Wall | w731841052 | Confirmed that a wall is involved: two pieces of land about 2.4 m apart at the route |
| Land strip loses its LiDAR | w1031507399 | **Only partly supported.** Floor about 1 m low, wall line 1.7 m away. Without walls 4 of 5 clusters stay and the largest falls only from 55 to 42 points. AF cures all five |
| Group | w172903308 | **Not cured.** See below |
| Tunnel roof | w22756845 in 61_63 | Confirmed. 0.01 to 0.34 m short, median 0.27; the stated 0.23 to 0.34 is not the whole range |
| Survey and LiDAR disagree | w1500866889 | Confirmed. Survey 210.2 to 210.6, LiDAR about 211.5 |
| Checker's evidence on another level | w348878562 | Confirmed. The solver's sights fit 211.0; the checker expects 206.1 |
| Track and street cross | w31463969 | Confirmed. 209.57 and 209.84 |
| Another surface's floor | w141134633 | Confirmed. The path crosses stair openings about 2 m lower |
| Land in the way | w1417161392, w1264408594 | Plausible. The first is a stairway that got no flight of its own |
| Built flight with something in it | w458092958 | Confirmed. The subway's ceiling cuts into the stairs' headroom |
| Off its own sights | w1393474699 | Confirmed. 0.5 m low in one place, 1.5 m low in another |
| Wrong surveyed track heights | DI ...446, ...435 | Confirmed as implausible: 209.52 to 207.86 within 0.4 m, and 201.25 to 205.40 within 2 m |
| Two surfaces in one covered way | w22756845 in 60_63 | Confirmed. 0.25 m apart |
| Fit off its sights | w215116508 | Confirmed. About 0.3 m under the median of its LiDAR |

**Wrong or too strong**
- **Group rule.** The ledger says w172903308 is "gone". In the lane's own run the 34 points at (-2107, 2828) go and 75 new ones appear at (-2097, 2847) on the same street. Over all nine tiles the rule changes 9,719 points to 9,681. It should not be described as a repair.
- **Step 8, 21 clusters.** Step 8 makes two tiles read the same decision. It does not change a wrong decision inside one tile. Of these 21 clusters, 20 lie wholly more than 14 m from any inner edge, and the six crossings lie 50 to 108 m away. Nothing shows that step 8 would repair them. They belong under "no step repairs it" unless a rule is added.
- **Steps 2 and 4, 32 clusters "shown by a run".** Taking away *all* walls is not step 2, which keeps walls that the ground supports. Of the 27 wall clusters, 20 go and 7 shrink. In AF, a real wall rule, only 14 of the 27 go. The other 5 (land) rest on AF alone. 32 is an upper limit.
- **Left out by the lane:** the no-walls run brings 22 new footpath clusters and 1 street cluster, and the points rise from 9,719 to 11,252. One footpath, w1031507399 in 60_61, has 1,146 of them. Walls are needed there, and losing them is a real risk for step 2.
- Three underpass footpaths, w276923576 among them, are cases where a floor exists at the checker's own height but another is ridden. That is a fault in how the checker picks a floor, not in its height rule.

With step 8's 21 moved, **at most 59 of 402 clusters have a step that might repair them** (32 upper limit, 27 expected only). For track and streets it is **at most 7 of 96**, not 21.

## 3. The "before" map

**Confirmed**
- The files the game loads for all nine tiles hold G's floors. I read the bytes: every floor triangle of the gate's meshes is there to 0.2 mm. The only extra triangles repeat floors already present. Mesh and payload checksums equal the gate's.
- The shooting logs report no V1 tile in any picture they list.
- I looked at all 12 edge sheets, the overview and the track sheet, but not the general sheet. Titles, places and gap figures match gaps.json. The written descriptions match the pictures.
- The junctions are gone, ports 5931 and 5932 are free, no Python runs, and the worktree is clean at d20026251.

**To correct or keep in mind**
- **The title's number is not what the player sees on two sheets.** At 59_61/60_61 (3.36 m) the picture shows a hairline slit in a wall. At 60_62/60_63 (0.77 m) it shows an unbroken platform wall. The lane says so in its text, but the sheets do not. A later round could "improve" these numbers with no visible change.
- Trees or roofs hide the gap from above on several sheets, so those top views cannot show progress. Judge them at eye height.
- **Every track is broken, not only some.** I measured the rails on all 52 surveyed axes that cross an inner edge and have rails: all 52 have a stretch without rail, median 1.0 m, up to 1.8 m; 43 are over 0.5 m. Laying the neighbours' track ends as well changes none of them. This confirms the lane's claim that the laying is not the cause. I did not trace the cause.

## 4. What changes in the plan

1. **Before step 2:** make `parity.py` count "in one tile only" (routes and lines) as a difference and in `exact()`, add a test for each, and give it a band width. Otherwise the go tests of steps 2, 6 and 8 can pass on a lost route or an unjudged line.
2. **Step 2:** add a check for lost walls on the nine station tiles, with 60_61 w1031507399 as a watch point. This is a test place, not a special rule.
3. **Expectation for part A:** I confirm that walls cause the highest steps but not most of the length. Without any wall the 12 edges still have 520 m over 5 cm, against 579 m. Steps 4 and 5 carry the seams.
4. **Step 8:** do not promise fault repairs from it. If the crossings and shared covered ways are to be repaired, a rule for them must be added and costed.
5. **Step 10:** use the rail measurement as its baseline (52 of 52 broken). Rails are the only seam clearly seen at normal zoom, and the plan leaves them to the end with permission to drop them. The owner should know that before approving.
6. **Step 11, "ledger closed":** about 340 of 402 clusters will have to be listed or named, not repaired. The owner should hear this now.
7. **Name the reach of the records** (90 or 300 m) beside each witness, as the lane asks.

## 5. Not done

- No imagery was opened, and no solve or game view was repeated.
- I traced 17 routes, not all 402 clusters. Causes of the others rest on the lane's rules and judgement.
- Chain, cut and status metres were tested by planting, not read again independently. I read support again on four edges: 0, 0, 6 and 29.5 m, against 0, 0, 5 and 28.
- Which source is right where survey and LiDAR disagree is not decided.
