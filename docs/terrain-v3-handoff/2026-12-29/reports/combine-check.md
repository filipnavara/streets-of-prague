# Check of lane "combine"

**Verdict: not ready.** The lane's own verdict stands, and its numbers reproduce exactly. But one of its main claims is
wrong: the track repair still leaves solid fill where there was open ground, about 21 m2 at five places.
All places are unverified: no web imagery was used. IPR's photo mesh and LiDAR on open ground only judged.
"C2" is the lane's run with all eight patches.

## What holds

- The eight patches apply in order on a clean dbe93c04a (tree cabcc4f4c). The code equals the lane's; expect.py, oracle.py and the compare tools are unchanged.
- No ids, coordinates or V2 heights in the solver, and no read of the photo mesh. The survey's set-aside lists are the same as in N on all 161 tiles.
- 30 tiles solved and judged again: 30 meshes and 30 reports equal C2. Eight tiles with patches 1 to 7 only: equal C1.
- Own count: points give track 76 -> 55, street 231 -> 200, footpath 830 -> 829, platform edge 6. With the clusters that have no
  point, this is the reports' track 93 -> 70 (62 with patch 8), street 246 -> 213, footpath 855 -> 854. Fallback 922.5 -> 568.3 m.
- Gate run again on C2: the same text to the byte. FAIL: 31 pass, 6 fail, 3 open, 23 told.
- 30 terrain3 test modules, 1080 tests, all pass.
- Patch 8 changes 6 units, by at most 3.05 cm (69_78), 2 mm (52_54) and 0.1 mm or less elsewhere.

## What does not hold

1. **"Never fill" is wrong.** Open ground became solid ballast 6 to 10 m high, beside or on mapped railway bridges:

   | tile | at | lat, lon | m2 | ground before -> now |
   |---|---|---|---|---|
   | 62_66 | -1659.2, 3468.8 | 50.090833, 14.442414 | 6.1 | 186.9 -> 194.4 |
   | 74_71 | 1423.5, 4719.5 | 50.102079, 14.485497 | 4.7 | 201.4 -> 208.1 |
   | 74_71 | 1416.5, 4724.5 | 50.102124, 14.485400 | 4.1 | 201.2 -> 208.1 |
   | 62_65 | -1735.0, 3270.5 | 50.089051, 14.441356 | 4.1 | 188.4 -> 194.4 |
   | 61_64 | -1814.5, 3050.0 | 50.087068, 14.440246 | 1.6 | 200.3 -> 210.1 |

   Also 0.25 m2 of open ground, and 2.7 m2 of room under the deck, at 1351, 4756 in 74_71 (50.102407, 14.484490).
   The two larger 74_71 places are the ones the last check named; the lane only looked at the pavement w142920728, which is open again.
   One would see an abutment a metre or two longer. No mapped way is blocked. The top is right: at 62_66, 62_65 and 61_64 it is within 0.1 m of the photo mesh.
   **Cause:** only the strip of patch 2 is marked as open below. The corner fill of patch 1 (`lane`) is not: without it 62_66 and 62_65 are clean and
   74_71 falls to 3.5 m2. Nor is the joint closed between a deck and its approach, which goes into the deck but not into `wider`; that is my reading
   for the rest (61_64 goes without patch 2). No test sees either.
2. **The siding repair can break a track that was right.** Made-up case: a siding on the ground along a viaduct's foot, 2 to 3 m outside
   its outline for 130 m, with both ends drawn 0.3 to 1 m inside. dbe93c04a has it at 200.0 all along; now it is taken as on the deck and disappears.
   With ends 3 m inside it is put at 215 for its whole length (before: only the ends). It needs a window where the siding is never
   11 m clear of the viaduct; with 60 m of open approach it is right. The rule has no limit of length. It acts nowhere in the tuning tiles, so nothing real supports it.
3. **Moved floors the report leaves out or gives too small:**
   - 60_64, -2300, 3097.8 (50.087496, 14.433462): 444 m2 of floor inside a station building drop by 0.16 m (median), up to 0.57 m. From patch 2. Nothing can judge it. The gate tells it.
   - 60_63, -2133.5, 2809.5 (50.084905, 14.435790): the ground under the ramp w172856037 drops by about 1 m over about 100 m2. From patch 5 (planned tunnel). Not in its list of decks that changed.
   - 59_60 footway w1395746027: 21 m2 drop, 1.4 m in the middle and across the whole width (lane: 14 m2). It still slopes, without a new step on its line. From patch 2.
   - 65_61: 5.3 m2 drop by 0.75 m (lane: 3 m2, 0.5 m).
4. **Causes the lane left open.** Leaving out patch 1's two parts gives N's mesh to the byte in 17_51, 55_85, 65_61 and 75_78, and takes away the
   growth in 79_67 and 87_73 DI/1000118442693/0, and the 0.5 m drop of the land in 55_58. In 28_53 it brings back N's cluster of 264 points.
   The growth in 83_63 and of 87_73 DI/1000118442955/0 is patch 2's: without it both are as in N.

## To accept by name, if it is to go in as it is

Gate (9):

| tile, route | at | lat, lon | size | what one would see |
|---|---|---|---|---|
| 17_51 w481884373, street | -12951.8, -305.0 | 50.056767, 14.284737 | new, 14 points, 0.69 m | a bank of land in the last metre of a service road |
| 28_53 w30924411, street | -10152.8, 332.1 | 50.062549, 14.323807 | 44 points, 3.28 m, and 5 points, 3.40 m | the street's edge missing, a drop of 3.3 m beside the lane; before, 264 points |
| 75_78 w552919032, street | 1630.2, 6608.9 | 50.119064, 14.488394 | 5 -> 17 points, 1.79 -> 1.99 m | a 2 m face of land in the street's end |
| 75_78 w1561826162, street | 1538.2, 6493.6 | 50.118028, 14.487108 | 11 -> 18 points, 1.64 m | the same, 1.6 m |
| 83_63 w375720064, street | 3666.4, 2792.8 | 50.084747, 14.516829 | 375 -> 335 points, 7.06 -> 7.12 m | as before |
| 87_73 DI/1000118442693/0, track | 4641.3, 5405.4 | 50.108228, 14.530481 | 0.88 -> 0.96 m | tram track too high at one spot |
| 87_73 DI/1000118442955/0, track | 4563.2, 5394.2 | 50.108128, 14.529390 | 0.54 -> 0.55 m | nothing new |
| 59_65 w62102224, street | -2511.0, 3305.3 | 50.089361, 14.430512 | 0.67 -> 0.68 m | nothing new |
| 55_85 w152990903, footpath | -3559.0, 8323.0 | 50.134466, 14.415820 | new, 2 points | a kerb of 22.6 cm (the lane's figure, not measured again) |

Not asked for by the gate, but worse than N. The five fills above belong here too:

| tile, route | at | lat, lon | size |
|---|---|---|---|
| 79_67 w512658083, street | 2578.1, 3705.6 | 50.092959, 14.501629 | 4 -> 21 points, 3.41 m: a wall in the street's end |
| 65_61, beside w660471450 | -971.7, 2351.5 | 50.080790, 14.452024 | 5.3 m2, a pit of 0.75 m; photo mesh and LiDAR back the old floor |
| 59_60 w1395746027, footway | -2363.2, 2131.3 | 50.078806, 14.432584 | 21 m2, 1.4 m lower; 3.4 m2 of it over 0.5 m further from the photo mesh |
| 55_58 / 55_57 steps w1428765653 | -3497.4, 1430.8 | 50.072503, 14.416746 | at one side, 3 m long: a drop of 4 m, 0.7 m2 with no floor. In N the wall stood just before it. The steps are marked "no access" |
| 55_58, land | -3501.0, 1445.5 | 50.072636, 14.416695 | 68 m2, median 0.5 m lower, further from LiDAR (1.65 -> 2.08 m) |
| 73_58, inside a building | 1093.8, 1627.3 | 50.074279, 14.480879 | about 150 m2 over 0.5 m lower, 12 m2 with no floor; out of sight |
| 60_62 w906205234, street | -2270.7, 2477.0 | 50.081915, 14.433875 | 2.01 -> 2.42 m |
| 60_62 w316285858#1, street | -2257.5, 2610.9 | 50.083119, 14.434058 | 42 -> 57 points, 0.49 m |
| 60_62 w52722884, footpath | -2250.3, 2450.9 | 50.081681, 14.434160 | new step of 0.45 m |
| 64_61 w98550688, street | -1067.8, 2398.4 | 50.081212, 14.450681 | 2.45 -> 2.59 m |
| 53_56 w337435411, footpath | -3854.8, 970.9 | 50.068366, 14.411758 | new step of 0.59 m |
| 60_64 and 60_63 | see above | | floors 0.16 m and about 1 m lower |

**Photo mesh over 0.5 m worse** (floor within 0.5 m before): 7 places, 7.8 m2: 65_61 (3.4 m2, 0.03 -> 0.76 m), 59_60 (three, 3.4 m2),
and three of under 0.4 m2 in 55_58, 60_62 and 65_65.

**Ways:** besides 59_60 (still sloping) and the 55_58 steps, I found only breaks at one side of a way or on another level than its own, nearly all 0.25 to 0.5 m
long. The longest is 28_53, 3 m along the edge of the lane, where holes were before as well.

## Mutants

21 of mine: 16 caught, 5 alive. Alive: the joint marked open or not; the corner fill left out of decks; the strip a deck only where the
map has a bridge, not on every deck; LiDAR's smear ignored for sidings; a track of another mode as the one beside.
They ran against five modules (clearance, tracks, fallback, stages, roofdeck).

## By patch

| patch | verdict |
|---|---|
| 1-ends | not ready: solid corners on bridges, land that no longer joins at street ends. Most named faults are its own |
| 2-track-width | not ready with patch 1 as it is; also explain 60_64 and 59_60 |
| 3-level-crossings, 4-tunnel-floor | no fault found; not solved without 1 and 2 |
| 5-ways-not-there | no fault found, but it lowers the ground in 60_63 |
| 6-siding-under-a-viaduct | the part for lines that stray has a counter-example and no real case |
| 7-tests | fine |
| 8-fallback-labels | does what it says; the owner decides whether these stretches are no fallback |

**For the owner:** beside an added strip LiDAR is read right up to the strip, without the usual 1.5 m. That touches open question 2
of the handoff (may LiDAR just beside decks be read?).

## Not done

- Runs with a part left out covered 1 to 13 tiles each and were not gated. 59_65 was not traced.
- C1 was not gated again. No other combination of patches was tried.
- No held-back tile was touched, nothing committed, nothing repaired.

Files: tools/ (own.py, fill.py, harm.py, moved.py, made2.py to made4.py, mm.py, runab.py), out/, logs/, runs/K (30 tiles), runs/K7, runs/ab-*.
The clones tree, old and mut stay; their junctions are removed.
