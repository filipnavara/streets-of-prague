CHECK OF THE HEIGHT LANE (base a43d0caa2, 161 tuning tiles, each tile counted once)

**RESULT**

The lane's numbers are right, but its report leaves out several things that got worse.

| Patch | Verdict |
|---|---|
| 1, two-stage judging of mistakes | Sound code, but **not ready without the owner's decision**: street area moves away from the photo mesh |
| 2, more bending | **Ready once its 17 names are accepted.** I solved it alone on all tiles, which the lane had not done, and it is the better trade |
| 3, no LiDAR under tram halls (checker) | **Not ready.** It loses faults that the old checker told, and one of its tests does not test what its name says |
| 4, held (checker) | **Not ready, keep it held.** It silences two whole railway axes, which the lane reported as "nothing new" |

**WHAT I CONFIRMED**
- **Solves:** I solved 8 changed tiles again (62_91, 68_43, 80_35, 92_31, 62_61, 62_62, 63_65, 64_61). All have exactly the lane's triangles. On aad4be932 with the three patches, the same 8 tiles also give the same mesh.
- **Counts:** I judged H and S again on all 163 units. No report differs from the lane's. Street goes from 269 to 218, track from 94 to 71, footpath from 860 to 851.
- **Gate:** I ran it again from the kept solves with my own measures, floors and photo results. The output is identical to the lane's: FAIL, 30 pass, 4 fail, 6 open, 25 told. This shows that it repeats; it is not a second opinion, because the gate code is the same.
- **Cures by group:** 41 of 96, 15 of 23 and 2 of 20 match. For "different heights" I count 13 of 78 as well, one of them in 87_73.
- **Survey rule:** disputed metres at the survey's height go from 1,964.0 to 2,021.5, as said.
- **Suite:** 928 tests, OK, with 2 expected failures.
- **Place-specific rules:** I found none in the four patches. verdict.py keeps its bytes.

**FORTY CLUSTERS JUDGED BLIND**

I drew them with my own seed and shuffled the two floors. A rule fixed beforehand decided which floor was nearer. The rule is automatic; I looked at no pictures. The rest were even or had no reading.

| | LiDAR: patched nearer / H nearer | Photo mesh | Survey (looser second reading) |
|---|---|---|---|
| 32 clusters H already had | 10 / 1 | 7 / 1 | 6 / 3 |
| 8 of the 11 new clusters | 0 / 3 | 1 / 2 | 1 / 0 |

- At the old faults, patches 1 and 2 mostly help. The loss against the photo mesh lies in street area outside those clusters.
- For the four sampled clusters in the 87_73 hall, no reference could be read, so nothing independent says which height is right there.

**WHAT GOT WORSE AND WAS NOT SAID (patches 1 and 2 together)**
1. **Street area over 1 m off the photo mesh, regions:** 150 to 169 m2. With patch 2 alone it goes from 145 to 141 m2. The starting figures differ because only tiles that moved are counted.
2. **Jiráskův most:** in 54_59 (50.07582, 14.41342) about 167 m2 of deck sinks by about 0.13 m.
   - It goes from 0.31 to 0.44 m under the photo mesh; the gate counts 81 m2 as further and none as nearer.
   - It moves towards the surveyed deck edge, so it keeps the owner's rule. The lane gave only "at most 0.15 m".
   - Patch 2 alone does most of this (67 m2).
3. **Wilsonova deck, 60_63 (50.08546, 14.43646):** about 155 m2 goes from 0.02 above to 0.14 m under the photo mesh. The new cluster w172903308 is there.
4. **Tram beside it, DI/1000428539595 (50.08563, 14.43647):** room faults in 60_63 go from 165 to 207 points, and two new steps appear.
5. **58_60 w183171442 (50.07839, 14.42946):** 15 new points where the floor lies too low for the wheels. This is beside the largest place that got worse by the photo mesh.
6. **Rail beds, 53_55 (50.06664, 14.41162):** most of the 59 m2 of track that got worse is here, about 0.1 m.
7. **Rougher streets:** metres where the gradient changes by over 0.04 within 4 m go from 17 to 242, of 161,740 m.
   - Patch 1 alone gives 60 and patch 2 alone 122. Trams and rail barely change.
   - The sharpest new bend is in 51_17, w906486685 (49.98208, 14.40436).
8. **Changes between survey and LiDAR along a street:** 10 to 15.
9. **R2 open streets:** p95 goes from 0.184 to 0.187 m. It still passes.
10. **Seven tiles have one more street cluster each:** 56_46, 63_75, 52_61, 54_55, 58_63, 58_65 and 64_63. 41 tiles have fewer.

**PATCH 2 ALONE (with patch 3's checker)**

| | H | Patch 2 | Patches 1 and 2 |
|---|---|---|---|
| Street clusters | 269 | 247 | 218 |
| Track clusters | 76 | 75 | 71 |
| Footpath clusters | 860 | 861 | 851 |
| Street and track clusters gone / new | | 28 / 10 | 63 / 11 |
| Streets nearer / further from the photo mesh, m2 | | **845 / 616** | 2,048 / 3,014 |
| Decks nearer / further, m2 | | 0 / 73 | 96 / 253 |
| Gate | | FAIL, 3 fail, 17 names | FAIL, 4 fail, 21 names |

- Its third gate failure is open land over 1 m off LiDAR in the census: 1,193 to 1,196 m2.
- The code comment gives 0.019 as the survey's RMS change of gradient. That holds only with every value capped at 0.1, which the comment does not say. I get 0.0187 capped and 0.040 uncapped over 843 places. The typical value is about 0.007.

**PLANTED FAULTS**

- **Patch 3:** 36 of the 60 were on tram axes where the new checker asks something else, and 24 elsewhere.
  - All 24 elsewhere are still told.
  - In or at the halls, **2 are lost completely**: 0.7 m at DI/1000118442348 and 0.4 m at DI/1000118442513. Another 4 lose the height finding and are told only by steps or room. 3 are newly told.
  - All six losses are in the 30_66 depot (about 50.0923, 14.3298). There about 800 m of track goes from the plain 0.3 m limit to one up to 1.2 m wider, and the patch cures nothing in that tile.
  - The patch changes the asked height or limit on 1,124 of 34,483 m of tram.
  - **A misleading test:** `test_its_own_surveyed_heights_in_a_hall_still_count` passes because its floor is also wrong in the open. When I put the error only deep in the hall, 0.6 to 1.0 m off the track's own surveyed heights was told before and is not told now.
- **Patch 4:** 4 of 60 are lost completely, all on two railway axes: DI/1000144537938 in 74_71 (50.10225, 14.48528) and DI/1000144536435 in 60_61 (about 50.0814, 14.4347).
  - It removes all their heights. Clusters of 81 and 65 points shrink to one point saying "nothing says how high it is", and nothing else on those axes is judged.
  - It also fails the existing test, as the lane said.

**MUTANTS (my own, six a patch)**

| Patch | Caught | What survived |
|---|---|---|
| 1 | 5 | A gentler start of the second stage |
| 2 | 4 | Knots every 10 m, and crossfall knots every 60 m (neither value is changed by the patch) |
| 3 | 2 | Buildings of any level as roofs; the exception for a street on a roof; tunnels as roofs; the exclusion of tunnels |
| 4 | 3 | 40 m reach; one neighbour height instead of four; the rail's height over the ground |

The lane's "all 34 caught" is true only of its own mutants.

**FAULTS TO ACCEPT BY NAME**

*Patch 2 alone, 17 names:*
- **New (3):** 63_75 w510193527 (50.11172, 14.44440); 62_62 w108160388 (50.08285, 14.44362); 58_65 w1181235644 (50.08924, 14.42850).
- **Grown, census (5):**
  - 51_17 w906486685 (49.98197, 14.40439) and w906486684 (49.98187, 14.40430)
  - 17_51 w1286366518 (50.05694, 14.28529)
  - 83_90 w1150941060 (50.14597, 14.51583)
  - 56_46 w77007790 (50.04614, 14.42055)
- **Grown, regions (9):**
  - 62_65 w479088381 (50.08844, 14.44318); 64_65 w514033040 (50.08968, 14.44809)
  - 53_55 w1483740016 (50.06694, 14.41028); 58_65 w65305509 (50.08950, 14.42822)
  - 55_57 w333572897 and w333572898 (both 50.07212, 14.41710)
  - 55_58 w1530757206 (50.07289, 14.41905); 60_63 w202220815 (50.08416, 14.43497)
  - 52_55 w1474001903 (50.06619, 14.40821)

*Patches 1 and 2 together, 21 names:* the same without 83_90 w1150941060 and 52_55 w1474001903, plus these six:
- 61_64 DI/1000144536299 and DI/1000144536300 (both 50.08717, 14.44012)
- 60_62 w1202577514 (50.08272, 14.43394); 59_60 w1457146154 (50.07781, 14.43066)
- 63_63 w21995077 (50.08562, 14.44656); 60_63 w8102866 (50.08513, 14.43636)

*New clusters under 0.5 m, not asked for by the gate (patches 1 and 2):*
- 56_46 w77007785 (50.04659, 14.41971); 52_61 w106518154 (50.08127, 14.40826)
- 58_63 w1211829635 (50.08482, 14.42709); 60_63 w172903308 (50.08544, 14.43647)
- 63_64 w910909241 (50.08788, 14.44562)
- 64_63 w1457112802 (50.08537, 14.44979) and w169569370 (50.08566, 14.44851)
- 58_65 w1181235643 (50.08924, 14.42850) is also new and also unasked, but it is a room fault: 1.62 m where 2.00 m is needed.

**WHAT THE OWNER MUST DECIDE**
1. **Patch 2 alone, or both solver patches?** Both cure 29 more street clusters. The price is more street area further from the photo mesh than nearer, and rougher streets. I recommend patch 2 now, and patch 1 only once it is known which surveyed edges are not the road's own height.
2. **May the checker stop reading LiDAR inside tram halls?** That follows the rule that LiDAR is never read under a roof, but a hall floor up to about 1.5 m wrong could then pass. If yes, the track's own surveyed heights in the hall should count, the misleading test should be corrected, and the loss in 30_66 accepted by name.
3. **May streets get slightly rougher,** as in point 7 above?

**NOT DONE**
- No Google Maps or Street View check, so every place is unverified. The photo mesh judged the regions and only two census tiles.
- I did not trace the grown faults one by one, and I did not gate patch 1 alone.
- On aad4be932 I solved only the 8 tiles and did not run the suite there.
- The patches' settings were chosen on these same 161 tiles. The fresh draw was not touched.
- The repository was not edited. My trees are unlinked and no process of mine is running.

**FILES**
- Gate, patches 1 and 2: $S/seams/next/heights-check/out/gate-HK-F.txt
- Gate, patch 2 alone: $S/seams/next/heights-check/out/gate-HK-P2.txt
- Names with lat lon, patch 2 alone, including those that grew by up to 0.05 m: $S/seams/next/heights-check/out/names-P2.txt
- The same for patches 1 and 2: $S/seams/next/heights-check/out/names-lane.txt
- Logs (blind.log, blind2.log, plant.log, plant4.log, evid.log, smooth.log, mut.log, suite.log): $S/seams/next/heights-check/logs
- In mut.log, ignore the patch 3 lines: 13 tests fail there even unmutated, because the bare copy lacks files. The patch 3 result above comes from $S/seams/next/heights-check/tools/mut3.py, which discounts those tests. It and mut4.py beside it (patch 4) print to the screen only.
- Patch 2 alone, solved and judged: $BIG/heights-check/runs/P2
