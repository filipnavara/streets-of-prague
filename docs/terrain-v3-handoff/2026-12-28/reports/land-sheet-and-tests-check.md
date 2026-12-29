CHECK OF THE TESTS LANE AND STEP 4

Folder: $S/seams/next/s4-check (called K). Everything ran on fresh archives of 58ce584e9.

## Verdict

- **Step 4, land as one sheet: STOP. I could not overturn it, and it holds more firmly than the lane says.** On six other tiles both variants miss the wall-end limit. Both also miss limits where G and AF agree, including `surveyed`, which passed those on the lane's 12 tiles.
- **I found a fault in the sheet that the lane did not report.** It takes LiDAR heights at places inside its own cover, although its text says "Never LiDAR under it". Today's land code does this too.
- **Tests lane: GO.** Both patches do what is claimed. Two of my ten mutants survive, so two tests are still thin.

**The branch moved while I worked.** HEAD is now a43d0caa2.
- `covers.diff` and the weld are already committed there. The covers tests and plan.py equal the tests lane's version. The differences I saw in corridors.py and evidence.py belong to the grid patch or the weld default.
- The weld went in switched on by default, which is not how 1-weld.patch had it.
- I did not test the new HEAD, only whether patches apply to it.

## 1. Tests lane

| Check | Result |
|---|---|
| All five patches apply to a fresh archive | yes; the code equals the lane's tested tree |
| Whole terrain3 suite, five patches | 928 tests pass, 2 expected failures |
| Same with `sheet.patch` | 949 tests pass, 2 expected failures |
| My 10 mutants | 8 caught, 2 live |
| New 4 m margin against the old one, tile metres and weld on | same mesh on 54_59, 55_54, 60_62 and 62_64 (the lane had not checked this) |

**The two mutants that live**
- **strip-foot: a line met only after a lone LiDAR point is not noted.** On 30 tuning tiles this adds 69 m of wall to 14,277 m (0.5 %). It needs one more test.
- **covers: slots between decks are widened and not narrowed again** (plan.py, `dark`). The whole suite passes with it; 4 tests were skipped in that run. I did not measure its effect on tiles.

I did not recompute the 35 changed LiDAR points or rerun the lane's 38 mutants.

## 2. Step 4: what I repeated

- **Same meshes.** I solved 60_62, 54_59, 55_54 and 62_64 again with T, `every` and `surveyed`. All 12 meshes equal the lane's.
- **Switch off.** On 60_63, 59_66 and 52_61 the meshes equal the base, both with and without weld and grid.
- **verdict.py** is unchanged.
- **Cost confirmed on the 12 tiles.** CPU is 943 s (`every`) and 922 s (`surveyed`) against 275 s for G, about 3.4 times. Peak memory is 1638 MB against 827 MB.
- **History confirmed.** The limits file is older than the first sheet solve. The lane's logs show five rounds of limit results, as it says; every round missed the wall-end limit.

## 3. Each limit, with my own code

Square metres over 1 m off the photo mesh, G -> sheet. My figures for the 12 tiles match the lane's to 0.1 m2.

| Limit | `surveyed`, 12 tiles | `surveyed`, 6 new tiles | `every`, 12 tiles | `every`, 6 new tiles |
|---|---|---|---|---|
| Median against T, under 2 cm | met | met | met | met |
| Land | met, 7542.9 -> 7338.6 | met, 381.4 -> 200.4 | met | met |
| Footpath | met, 283.9 -> 109.6 | met, 96.9 -> 48.1 | met | met |
| Land where G and AF agree | met | met, 189.8 -> 183.3 | met | met |
| Footpath where G and AF agree | met, 63.1 -> 48.7 | **missed**, 14.8 -> 32.4 | **missed**, 44.8 -> 51.2 | **missed**, 14.8 -> 24.4 |
| Within 3 m of deck or roof, land and footpath | met | met | met | met |
| Same where G and AF agree, land | met | **missed**, 1.8 -> 2.1 | met | **missed**, 1.8 -> 3.5 |
| Same where G and AF agree, footpath | met | **missed**, 2.7 -> 7.5 | met | **missed**, 2.7 -> 3.4 |
| New floor steeper than 1:1 at wall ends | **missed**, 64 places | **missed**, 22 places | **missed**, 66 places | **missed**, 20 places |

- **The six new tiles** were drawn by seed: 61_61, 60_63, 59_66, 52_61, 62_60 and 58_60.
- **Small amounts.** The misses near decks on the new tiles are 0.3 to 5 m2. Nearly all of the "agree" misses come from one tile, 60_63.
- **Wall ends.** I count 64 places where the lane counts 60, because I draw the 1 m ring differently.
  - Leaving out everything hidden or as steep as LiDAR does not save the limit. On the 12 tiles, 15 places (37 m2) remain where LiDAR is not so steep.
  - The other way round, G has 20 steep places (542 m2) at the same ends that the sheet lacks.
  - Steep floor near wall ends still grows overall, from 612 to 1104 m2.
  - T fails too, with 14 places on the 12 tiles and 3 on the new ones.
- **What the photo mesh limits cannot see.** Where both floors are over 0.8 m too low, the rule judges nothing. Up to 10,718 m2 of land and 378 m2 of footpath on the 12 tiles lie 0.8 to 2 m under the mesh in both runs. Part of that will be trees and cars. "Met" says nothing about it.
- **Street and track faults over 0.5 m:** told, not a pass or fail limit.
  - The gate on the 12 tiles lists the names the lane reported.
  - On the new tiles the gate against G fails. In 60_63 there are 3 new street faults (w27124962, 2.35 m; w906205241, 2.12 m; w1393474695, 1.65 m) and 2 grown ones (w348878558 with no floor at all; w1393474695, 3.37 m). One new track fault is counted without a name.
  - Against T only w1393474695 (1.65 m) is new, so most of these come from the base patches or the grid, not the sheet.

## 4. LiDAR under cover

**In the sheet**
- It leaves out places under `over` and in houses, but not under its whole cover (closed slots between decks, and roofs).
- On my ten tiles, 117 LiDAR points inside its cover are used as ground: 62_64 54, 60_63 29, 60_62 20, 54_59 9 and 52_61 5. The deepest lies 12.5 m inside.
- When I took them away, floors moved by over 0.5 m on 28 m2 (62_64), 66 m2 (60_62) and 7 m2 (60_63), by up to 5.4 m. In 54_59 nothing moved. I did not judge whether the result is better.
- Today's `Land` reads such points too on the three tiles I looked at (62_64, 60_62, 60_63).

**In the solver as it stands, not caused by any patch here**
- In 60_62 I shuffled the LiDAR over 2.5 m deep under cover and solved again.
- With plain 58ce584e9, shuffling it in buildings moves 7,618 m2 of floor by over 1 cm and 25 m2 by over 0.5 m. Shuffling it under decks and roofs away from buildings moves 74 m2 by over 1 cm and none by over 0.5 m.
- In 54_59 deep changes moved no floor.
- Several streets read LiDAR there. The code allows this for "a street on a roof" (rule O2). I did not prove that all of it falls under that rule.

**Tuned constants:** I found no tile, id or coordinate in sheet.py. Its distances (3 m to close a gap, 5 m, 2.5 m) are general, but nobody measured how the result changes with them.

## 5. Blind judging, 20 moved places

I wrote my verdicts before opening the key. They compare `surveyed` with G.

| | Sheet nearer | G nearer | Can't tell |
|---|---|---|---|
| Beside a deck or roof (10) | 5 | 3 | 2 |
| Elsewhere (10) | 5 | 3 | 2 |

- In one "sheet" and one "G" place both floors are far off.
- **The sheet's good cases are real.** It removes false pits beside decks: 54_59 (-3715,1757), 55 m2, and 60_63 (-2088,2838), 56 m2.
- **Its bad cases are real too.** It opens a hole of about 5 m in 60_62 (-2229,2551). In 62_64 (-1602,2939), 244 m2, it leaves the LiDAR ground.
- All places stay **unverified**. I used only our stored photo mesh, survey and LiDAR, not Google or IPR online.

## 6. Patch files

| File | State |
|---|---|
| N/s4-tests/patches/covers.diff | ready; already committed as a43d0caa2 |
| N/s4-tests/patches/strip-foot.patch, after N/s2/walls.diff | ready; both apply to the new HEAD. Add the lone-point test |
| N/s3-fix/patches/1-weld.patch | already committed in a changed form (b980154b5) |
| N/s3-fix/patches/2-grid.patch | applies to the new HEAD; not tested there, and not judged by me |
| N/s4/sheet.patch | **do not land**; keep it as reusable code |

The small fix in solid.py inside `sheet.patch` (a height falling towards 0 m at the end of a street's reach) also concerns today's code. It should be split off and gated by itself.

## 7. What the owner must decide

1. **Accept the stop and go to linked pieces?** I recommend yes. The sheet clearly helps beside decks, but it also makes new steep ground at wall ends and new errors where today's result was right.
2. **What should happen where a building stands between two ground levels and nothing was measured?** About half of the steep places are hidden like this. Without a rule, the fallback will probably miss the same limit.
3. **Keep the wall-end limit at "none at all"?** Even the base patches fail it. Either walls.py is repaired first (walls set 1 to 3 m early, gaps over 3 m), or the limit has to say what counts. I recommend repairing first and not loosening it now.
4. **May streets on the station roof keep reading LiDAR deep inside building outlines?** If rule O2 does not cover all of it, this is a separate fault in today's solver and should be traced before the next land design.

## Not done

- No gate on the four repeated tiles; I read the lane's gate output for the 12.
- No test of how the sheet's distances affect the result, and no check of whether neighbouring tiles meet.
- No tile outside the tuning set was read. The fresh draw was not touched.
- I used at most about 10 worker processes; other lanes ran at the same time, so times are noisy.
- My links are removed, no process of mine is running, and I changed nothing in the worktree. K keeps tools, logs, pictures, four runs and the tested sheet tree (1.4 GB).
