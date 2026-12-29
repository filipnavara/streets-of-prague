# Trial "half": old survey lines count half against LiDAR

29 December 2026, on dbe93c04a, against baseline N. All 163 units solved and judged with the switch on; none refused. No imagery was opened: **every place is unverified**. The photo mesh only judged, and it is from 2023 as LiDAR is, so it cannot speak for the survey as an independent witness.

## In short

- **Street clusters 246 -> 226.** Tracks stay at 93, footpaths 855 -> 854, platform edges 6. The bar is still far off.
- **The gain depends on the checker accepting LiDAR's height.** Judged by the survey alone, the same meshes go from 319 to 329 street clusters.
- **Streets come nearer the photo mesh:** 4,077 m2 nearer, 427 m2 further. Open-street p95 goes from 0.297 to 0.251 m (R1) and from 0.186 to 0.170 m (R2).
- **The survey rule is given up on 172.5 m** of the 1,976 disputed metres the checker finds at the survey's height (9 %).
- **The gate fails** (31 pass, 3 fail, 6 open), with 25 clusters to fix or accept by name. There is a new step of about 1.2 m across a street in 58_60.
- **The estimate was too hopeful:** it had 33 clusters gone and 8 new; the solves give 32 gone and 12 new.

## The rule

- **Date field:** `DatumZmeny`, the record's last change. `DatumVkladu` is its entry. The change is on or after the entry in all but 4,566 of 1,248,419 edge rows, and none of those crosses 2023.
- **No date:** no edge lacks one, so this case does not arise. The code gives such a line full weight, and a test holds it to that.
- **What the date does not say:** it is the record's date, not the measurement's. 5,757 of the 12,609 lines that counted half carry one day, 9 March 2008, which looks like a bulk import. A line changed in 2026 may still have old heights; it keeps full weight.
- **"Half" is twice the sigma:** 0.05 -> 0.10 m, the same as a LiDAR reading. In the squares of the fit that is a quarter of the weight, not half. The estimate did the same (`weaker(old, 2)`).
- **Compared with the estimate on 6 tiles:** same sigma at every reading both touch, and mine touches none that the estimate leaves alone. The estimate also halved readings under covers and at decks; mine does not. On 5 tiles street heights agree to 0.015 m. In 60_62 (main station) 219 m differ by over 0.05 m. The estimate also had patches 1 and 2 of lane "heights" under it; this trial has not.
- **Where it applies:** streets only, level-0 lines, where the axis and the line's own place are both in the open and LiDAR is steady (under 0.8 m within a metre). Counted afterwards: no halved reading lies on or under a deck, roof or cover.
- **Switch:** `solve_window(old_half=True)`, off by default. Off, 8 of 8 tiles give N's mesh digest: 60_62, 54_59, 55_58, 62_59, 52_60, 110_38, 57_36, 87_73.

**How it acts.** Two old edges that agree still win: 0.30 m over LiDAR becomes 0.27 m, not 0. The large moves come where the fit was balanced between two sources and tips.

## What counted half

- 12,609 lines on 1,260 streets, 83,590 readings. Full list: `out/half-lines.csv` (tile, line, date, street, readings, metres, place).
- 89.7 km of street, of 110.9 km that have a surveyed edge.
- Only 1,768 m move by over 0.1 m and 300 m by over 0.35 m. Of the 1,768 m, 1,614 go towards LiDAR and 137 away from it.

## Clusters

| | N | half |
|---|---|---|
| Track | 93 | 93 |
| Street | 246 | 226 |
| - regions R1 / R2 | 120 / 33 | 105 / 34 |
| - census tiles (87, two also in the regions) | 101 | 95 |
| Footpath | 855 | 854 |
| Platform edge | 6 | 6 |
| Tiles with no fault | 36 | 40 |
| Street, judged by the survey alone | 319 | 329 |

**The two height groups**

| | gone | smaller | same | bigger |
|---|---|---|---|---|
| 81, solver and checker go by different heights | 12 | 9 | 57 | 3 |
| 74, solver off its own readings | 18 | 7 | 46 | 3 |

Two more street clusters went that are not of height (63_75 w510193527, 63_65 w36640619).

**What the 32 cures are worth**

- **6 are cured only because either height passes:** 125_59 w1469513813, 55_78 w36287253, 62_59 w27854232, 62_64 w30657995, 63_63 w21995077 (-1363, 2893), 64_63 w4625997 (-1173, 2817).
- **6 more lean on it:** their own points are judged by LiDAR, but the street beside them (within 5 m) leaves the survey and only that rule spares it: 83_90 w1150941060 (3591, 9602), 59_60 w1350786537, 61_61 w1210131578, 63_63 w203447149, w21995077 (-1363, 2870) and w30619144 (-1363, 2895).
- **13 are judged there by LiDAR alone**, so going to LiDAR cures them by itself.
- **5 are judged by the survey.** Each is 1 to 3 points that moved a few centimetres to 0.2 m.
- 2 are the ones not of height.
- 16 of the 32 were 1 to 3 points. The photo mesh is nearer the new street at 16, further at none, silent or even at 16.

**Gone (32):** 125_59 w1469513813; 55_78 w36287253; 56_46 w77007785; 63_75 w510193527; 64_80 w119610480; 83_90 w1150941060 (two); 87_73 w1461343445; 95_83 w16613598; 98_42 w186114996; 58_60 w183171442 (two); 59_60 w1350786537; 61_61 w1210131578; 61_62 w4641622; 62_59 w27854232; 62_62 w1215010939, w4643489; 62_64 w30657995; 63_62 w4629602; 63_63 w203447149, w21995077 (two), w30619144 (two), w30761208; 63_64 w169569369; 63_65 w36640619; 64_63 w1457112802, w4625997 (two); 65_62 w128493053.

**New, or parted from one that was there (12):** 54_78 w1060244539 (0.37 m, 12 points); 55_78 w31172082 (0.40); 55_58 w1530757206 (0.36); 58_60 w183171442 (floor 0.38 m under its line); 60_63 w1417161393 (0.36); 62_60 w388709933 (0.38); 63_61 w4629932 (0.35); 63_62 w4629602 and w118012895 (0.35 each); 68_76 w114607661 (0.36); 75_78 w1561826162 (0.36); 63_63 w30761208 (clearance, 2 points).

Footpaths: 6 gone, 4 new (77_37 w624787849; 62_62 w808093107; 63_62 w1031501434 and w1031501435, both 0.71 m). Fault points on footpaths rise from 20,938 to 21,148; on streets they fall from 5,258 to 4,785.

## How far the survey rule is given up

| Disputed street metres | N | half |
|---|---|---|
| at the survey's height | 1,976.0 | 1,803.5 |
| at LiDAR's height | 671.0 | 853.0 |
| at neither | 43.5 | 34.0 |

62 ways change. Most: 62_64 w30657995 (25.5 m), 63_63 w21995077 (25 m), 55_78 w36287253 (18.5 m), 63_63 w203447149 (15.5 m). This counts only street where the checker ties a survey edge to the point; the 1,768 m above is the fuller figure.

## Photo mesh, regions

| Class | nearer m2 | further m2 | cannot be judged m2 |
|---|---|---|---|
| Street | 4,077 | 427 | 2,208 |
| Footpath | 314 | 22 | 259 |
| Land | 146 | 35 | 404 |
| Track, deck | 0 | 0 | 2, 0 |

- Street over 1 m off **grows** from 136 to 154 m2; decks from 105 to 109 m2.
- Open streets over 0.5 m off: R1 2.49 -> 2.35 %, R2 2.23 -> 2.25 %. In R2 the streets on in-scope survey lines get slightly worse (p95 0.434 -> 0.438 m).
- In the census tiles almost nothing can be judged: 81 of the 83 that moved have no photo mesh.

## Harm

**Named by the gate, over 0.5 m (8):** 17_51 w1286366518 (clearance 1.65 m); 55_78 w31172082 (1.27 m); 63_63 w30761208 (new clearance fault); 52_55 w1474001903 (0.83); 64_65 w514033040 (0.74); 59_65 w62102224 (0.73); 54_55 w974052772 (0.72); 55_58 w26576830 (0.54). The third failing line is open land over 1 m off LiDAR in the census, 1,137 -> 1,139 m2. Another 17 faults grew by a little and are left open: `out/gate-N-HALF.txt`.

**Places over 0.5 m worse by the photo mesh:** 8 on streets, 31 m2 (58_60, 62_59 twice, 62_64, 60_62 twice, 55_58, 60_61), and one on land (55_58).
Another 175 m2 in 18 places moved by over 0.5 m where it cannot judge.

**Found by the scans of all 161 tiles:**

- **58_60 (50.0783, 14.4295): a new step of about 1.2 m across the street**, with a ridge of 6.3 m2 beside it. The street drops to LiDAR and what lies next to it does not. The earlier trial had wedges here too.
- **60_62 (50.0821, 14.4342):** a lump of 2.3 m on 3.4 m2 beside w27125011, though its axis moves only 4 cm. Patch 1 of lane "heights" made a like one at this street. Next to it 1.2 m2 of a lower floor is gone.
- **55_58 (50.0728, 14.4191):** a hollow of about 1 m over 20 m2 in w1530757206.
- **56_46 (50.0461, 14.4205):** 7.3 m2 by w77007790 fall by 1.1 m, to about 0.15 m from LiDAR.
- Small spots with no floor now, 1.1 m2 in 5 places; the largest is 0.38 m2 in 68_43 w24527394.
- Pits or slots up to 2 m wide: 10.5 m2 in 17 places. Ridges: 15.4 m2 in 12 places. These are new ones only; I did not count what went away.
- No mapped way is blocked. The one the walk names, metro w488223148 in 58_60, is far below; what moved there is the surface step above.

**Knock-on under cover:** 18.5 m of covered street move by over 0.1 m, up to 0.70 m, all in 55_58 (w1530757206 and its neighbours). LiDAR is not read there; the fit carries the change. No deck moves by over 0.1 m. (54 street pieces could not be matched between the two solves and are not in this count, probably because the solver cuts them later.)

**Roughness gets better:** sharp changes of gradient 122 -> 97 m of 161,740 m; over 0.06: 19 -> 18 m; over 0.08: 1 -> 2 m.

## Jiraskuv most

It stays on the survey. The streets on the bridge move by at most 0.008 m, its trams by 0.002 m, the streets at its ends by at most 0.034 m. No reading on its deck counts half; 19 readings on the streets within 15 m of it do.

## The ten places that move most

Ranked by metres times shift. "Photo" is the median distance from the photo mesh, before -> after.

| Place | Street | Moves | Records | Photo |
|---|---|---|---|---|
| 63_63 (-1363, 2879) | w21995077, w203447149, w30619144; 111 m | -0.36 | lines of 2008 and 2009 0.6 m over LiDAR; lines of 2020 beside them agree with LiDAR | 0.39 -> 0.04 |
| 58_60 (-2595, 2058) | w183171442; 47 m | +0.59 | 2008, 0.35 m under | 0.77 -> 0.06, but the new step is here |
| 64_65 (-1247, 3347) | w514033040; 54 m | +0.37 | 2008, agree with LiDAR | silent |
| 55_58 (-3332, 1472) | w1530757206; 41 m | -0.50 | mostly lines of 2023, 0.3 to 0.5 m over, which keep their weight; one of 2008 | almost silent; one spot 0.02 -> 0.76 |
| 62_64 (-1684, 2954) | w30657995; 66 m | -0.29 | 2008, 0.7 m over; 2017, 0.1 to 0.2 m over | 0.32 -> 0.03 |
| 62_59 (-1641, 1895) | w27854232; 38 m | +0.51 | 2010, 0.5 m under | 0.40 -> 0.08 on 11.5 m; 10 m2 beside it 0.6 m worse |
| 55_78 (-3440, 6433) | w36287253; 56 m | +0.32 | 2010, 0.4 to 0.5 m under | silent |
| 83_90 (3590, 9604) | w1150941060; 32 m | -0.41 | 2009 and 2017, 0.3 to 0.7 m over | silent |
| 55_78 (-3359, 6630) | w31172082; 102 m | +0.12, away from LiDAR | mixed, 2008 to 2026 | silent |
| 63_64 (-1451, 2964) | w169569369; 30 m | -0.33 | 2020, 0.3 to 0.4 m over | 0.36 -> 0.03 |

In 64_65 and 55_78 (w31172082) the street climbs at the steepest gradient allowed, so a small tip at one end lifts the whole stretch, away from LiDAR. That is a side effect and not what the rule is for.

## Tests

- `test_terrain3_old_half.py`, 20 tests: building, canopy, deck above, a deck's own edges, own roof, a line under a roof beside an open street, unsteady LiDAR, a line of 2023, an undated line, trams.
- With only the rule taken out, the tests for the halving fail. On the old code 17 of 20 stop with an error, as the switch does not exist there.
- 21 mutants, 16 caught. The 5 that pass each drop one check of cover, own roof or support; the others still cover for it. With all the cover checks gone a test fails.
- All terrain3 tests: 1,052 pass, 2 expected failures. The patch applies to a clean dbe93c04a and its tests pass there with CI's encoding flags. The rest of the pipeline's tests were not run.

## For the owner

The date does carry something: where old lines gave way and the photo mesh can judge, it nearly always sides with the change. But this buys 20 clusters of 246, needs the checker's either-height rule to count as a gain, and adds the faults above. **I would not take the patch as it is.** Before any second try: the step in 58_60 (the land beside a street still reads the old line at full weight), and the two streets that tip at their steepest gradient.

## Not done

- No place compared with Google Maps or Street View.
- The land and footpaths still read old lines at full weight; only street heights were in the exception.
- The causes in 60_62 (lump) and 68_43 (hole) are not traced.
- Patches 1 and 2 of lane "heights" were not combined with this.
- Nobody has checked this report. No held-back tile was solved or looked at.

## Files

`patches/old-lines-count-half.patch`; `runs/HALF`, `runs/OFF`, `runs/survey-N`, `runs/survey-HALF`; `out/` (gate, cnt, groups, strict, cured, disp, ten, lines, knock, jir, scansum); `logs/`; `tools/`.
