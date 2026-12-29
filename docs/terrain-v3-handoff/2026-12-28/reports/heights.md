HEIGHT LANE REPORT (base a43d0caa2, 161 tuning tiles, each tile counted once)

**RESULT**
- Three patches are ready: two for the solver and one for the checker.
- Street clusters go from 269 to 218, track from 94 to 71, footpath from 860 to 851, platform edge stays at 6. Street and track together go from 363 to 289.
- The gate against H still says FAIL (30 pass, 4 fail, 6 open, 25 told), with 21 street and track faults to name. They are listed below.
- By the photo mesh, the street area that moved got worse more often than better. That needs the owner's decision (decision 1).
- A fourth patch, for the checker, is held back because it contradicts an existing test.
- Nothing was committed, and the worktree was not edited.

**CAUSES**

I traced all 219 clusters of the four groups, not only a sample. Each tile was fitted again with one thing left out at a time, and the plain refit reproduced H's heights exactly. The table sorts each cluster by the first change that cures it.

| Mechanism | Street, off its own readings (96) | Street, different heights (78) |
|---|---|---|
| Fit too stiff, or good readings thrown out as mistakes | 56 | 21 |
| Surveyed readings pull the street off LiDAR | 15 | 18 |
| Gradient, crossfall or room limits | 3 | 2 |
| LiDAR readings | 3 | 0 |
| Tie to a neighbouring route | 1 | 0 |
| No single thing cures it | 18 | 37 |

- **87_73 tram (23 clusters):** a checker fault. At all 23 the checker takes its height from LiDAR. At most of them that is inside the depot hall, where LiDAR shows pits.
- **Other tracks with different heights (20 clusters):**
  - Leaving one thing out of the fit cures at most 3.
  - Many are the axis's own surveyed heights ramping 1 to 4 m over a few metres, which LiDAR and the neighbouring axes deny.
  - At least 10 are of other kinds: bumps of 0.1 to 0.4 m, the 52_61 deck and the 87_74 hall.

**PATCHES**

Apply in order with `git -c core.autocrlf=true apply`. All three apply on a43d0caa2 and on aad4be932, the worktree's HEAD when I finished. They were solved and tested only on a43d0caa2. verdict.py is unchanged.

| Patch | What it does | Effect |
|---|---|---|
| 1, solver (fit.py) | Mistakes are found at 2 sigmas as before, then judged again from that fit at 4 sigmas | street 269 to 236, track 94 to 92, footpath 860 to 854 |
| 2, solver (plan.py) | Road bending goes from 0.012 to 0.02; surveyed carriageway edges change gradient by 0.019 RMS over 8 m | on top of patch 1: street to 218, track to 89, footpath to 851 |
| 3, checker (expect.py) | LiDAR is not read for tram axes under a surveyed building or covered way; slack there grows with 9 % climb and is capped at 1.2 m | on H: 18 track clusters gone (17 in 87_73, 1 in 87_74), nothing new |

- **By group, all three patches:**
  - 41 of the 96 "off its own readings" clusters are gone.
  - 13 of the 78 "different heights" clusters are gone.
  - 15 of the 23 in 87_73 are gone.
  - 2 of the 20 other track clusters are gone.
- **Patch 2 alone was not solved.** A proxy that compares only the fitted heights with the checker's gives 25 street and track clusters gone and 9 new.
- **Tests:**
  - Each patch has tests that fail on the old code.
  - Patch 3's tests include planted faults that are still told: a floor dropping into the pit, a floor off at the hall's mouth, a floor off in the open before it, and a floor beyond the slack deep inside.
  - Mutants: 8 each for patches 1 and 2, 9 each for patches 3 and 4; all 34 were caught. Several survived the first round, so I tightened the tests and ran them again.
  - The whole Terrain V3 suite on the final set ran 928 tests: OK, with the 2 expected failures.
- **Patch 3 touches an open question.** docs/terrain-v3-city.md lists the checker's LiDAR under roofs as an open owner decision. I followed the rule "not read under cover". I left streets out, because with them included three street clusters vanished, two of them on covered driveways whose LiDAR drops about 2 m.

**WHAT GETS WORSE**

1. **Photo mesh, regions, m2 of moved area** (told by the gate, not a pass or fail line):

| Class | Nearer | Further |
|---|---|---|
| Streets | 2,048 | 3,014 |
| Decks | 96 | 253 |
| Tracks | 0 | 59 |
| Footpaths | 230 | 75 |
| Land | 306 | 124 |

   - Patch 1 carries most of the street loss: 1,431 nearer and 2,088 further on its own. Patch 2 on top of it gives 209 and 248.
   - Almost all the street area that got worse moved away from LiDAR, towards the surveyed readings, mostly by under 0.25 m. LiDAR itself lies within a few centimetres of the photo mesh at nearly all of the largest such places.
   - The open-street bar still passes. In R1 the p95 goes from 0.297 to 0.290 m, and the share over 0.5 m from 2.50 to 2.43 %.
   - Seven places are over 0.5 m worse: three in 58_60 (around -2587,2073; the largest is 33 m2, from 0.11 to 0.87 m off), three in 60_62 (around -2251,2475) and one in 55_58 (-3329,1469).
2. **Open land over 1 m off LiDAR:** census 1,193 to 1,200 m2, regions 2,956 to 2,959 m2. These are two of the four gate failures.
3. **Eleven clusters stand where H had none on that way:**
   - Street, height (0.35 to 0.44 m off): 56_46 w77007785, 52_61 w106518154, 58_63 w1211829635, 60_63 w172903308, 63_64 w910909241, 64_63 w1457112802 and w169569370.
   - Street, clearance: 63_75 w510193527, 62_62 w108160388, 58_65 w1181235643 and w1181235644.
   - One new footpath cluster: 52_56 w1425264136, 0.63 m.
4. **Gate, over 0.5 m and new or grown (21, the other two failures):**
   - Census (5): 51_17 w906486685 and w906486684, 63_75 w510193527, 17_51 w1286366518, 56_46 w77007790.
   - Regions (16):
     - 53_55 w1483740016; 55_57 w333572897, w333572898; 55_58 w1530757206
     - 58_65 w65305509, w1181235644; 59_60 w1457146154
     - 60_62 w1202577514; 60_63 w8102866, w202220815
     - 61_64 DI/1000144536299 and DI/1000144536300
     - 62_62 w108160388; 62_65 w479088381; 63_63 w21995077; 64_65 w514033040
   - By the gate's labels, 18 of the 21 are faults H already had that grew. The new ones are 63_75 w510193527, 62_62 w108160388 and 58_65 w1181235644. I did not trace them one by one.
   - Another 13 grew by up to 0.05 m. They are named in the gate file.

**OWNER'S RULES**
- **The survey does not lose.** Disputed metres at the survey's height go from 1,964.0 to 2,021.5, at LiDAR's from 681.5 to 623.5, and at neither from 45.0 to 45.5.
- **Jiráskův most:** in tile 54_59, the ways carrying its name (approach streets included) move by at most 0.15 m. The middle of the bridge is in tile 53_59, which is not a tuning tile, so it was not checked.

**DECISIONS FOR THE OWNER**

1. **Take patch 1 as it is, or let LiDAR count for more?** If only LiDAR gets the wider second stage, the proxy shows more cures and a much better photo result, but it breaks "the survey wins over LiDAR". I did not build it. Proxy figures, street and track:

| | Patches 1 and 2 | LiDAR-only widening with patch 2 | Patch 2 alone |
|---|---|---|---|
| Clusters gone / new | 61 / 9 | 67 / 7 | 25 / 9 |
| Photo mesh nearer / further, m of way | 415 / 477 | 1,243 / 17 | 201 / 116 |
| Disputed metres at the survey's height (now 1,862) | 1,918 | 1,587 | 1,874 |

   Widening LiDAR only where no survey reading is near keeps the rule, but cures little beyond patch 2 (34 to 36 gone).

2. **Take the held checker patch 4?**
   - It sets aside a track axis's own heights beside a climb steeper than 15 %, where the neighbouring axes or LiDAR deny them and neither agrees with them.
   - On H it cures 8 more track clusters (58_65, 59_64, 59_65, 60_61), with nothing new.
   - It fails `test_a_height_its_neighbours_and_the_ground_deny_is_replaced_and_told`, which deliberately keeps such heights as evidence "until step 5 part 3". I did not change that test.

**WHAT COMES NEXT**
- **Surveyed readings pulling streets off LiDAR and the photo mesh** is the largest mechanism left. In the patched solver, leaving the survey out raises the cured clusters from 49 to 64 of 96, and from 13 to 37 of 78. The next step is to learn which surveyed edges are not the carriageway's own height. Matching edges to the street's own area would cure little, because most of the bad readings already lie on its outline.
- **87_73:** 8 track clusters remain. Five are steps of 0.65 to 1.14 m, not height disagreements. Three are 0.32 m off at one point.

**NOT DONE**
- No Google Maps or Street View check was made, so every named place stays unverified. In the regions the photo mesh judged. In the census only 2 of 86 tiles could be judged by it.
- Bending 0.02 and the 4 sigmas were chosen on these same 161 tiles, and the fresh draw was not touched.
- No solve was made on the newer commits.

**MISTAKE TO REPORT**
- Early on I copied a linked tree with `cp -r`, which followed the junctions and wrote a real 9.9 GB copy of the shared data into my own folder. That broke the junction rule.
- The originals were only read. I deleted only my copy, after checking that it held no junctions.
- All my trees are now unlinked, the shared folders still list their entries, and no process of mine is running.

**FILES**
- $S/seams/next/heights/patches/1-fit-judges-mistakes-in-two-stages.patch
- $S/seams/next/heights/patches/2-streets-bend-as-surveyed-ones-do.patch
- $S/seams/next/heights/patches/3-checker-no-lidar-under-a-tram-hall.patch
- $S/seams/next/heights/patches/held/4-checker-axis-heights-no-track-can-have.patch
- Gate with every name: $S/seams/next/heights/out/gate-HK-F.txt
- Street and track clusters gone and new: $S/seams/next/heights/out/gone-H-F.txt
- Suite log: $S/seams/next/heights/logs/suite.log
- Mutant log: $S/seams/next/heights/logs/mutants.log
- Runs, in $BIG/heights/runs:
  - S: solves with patches 1 and 2, judged by the old checker
  - S1: patch 1 only
  - F: S judged by the new checker
  - HK: H judged by the new checker
  - F4: holds the measures, floors and photo results that F uses, so keep it
