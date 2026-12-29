# Check of lane "clearance"

**Verdict: not ready as a set.** The numbers are honest and reproduce, but the slope part of patch 1 opens a hole in a real walkway and
raises a street by 1.7 m, and patch 2 buries a pavement under a railway bridge. The gate fails, as the lane says. All places are unverified:
no imagery was available. The kept photo mesh and LiDAR on open ground were used as a judge only.

## What holds

- The four patches apply in order on a clean dbe93c04a and give the lane's code exactly. Only plan.py and a new test file change; checker untouched.
- No coordinates, ids or V2 heights in the code, and no read of the photo mesh. LiDAR reaches it only through `Cover.rough`, which hides it under covers.
- 22 tiles solved and judged again (3 that should not change, 19 that should): all mesh digests and reports equal the lane's.
- Own count from the finding points: street 231 -> 191, track 76 -> 57, footpath 830 -> 832, platform edge 6. Adding the 15 / 17 / 25 clusters
  that have no points (fallback stretches; the same in both runs) gives the lane's 246 -> 206, 93 -> 74, 855 -> 857.
- Of the 91 lane clusters I find 54 gone and 37 left (lane: 50 and 41; I looked for findings within 12 m).
- Tests: 1059 run, all pass, 2 expected failures.
- Heights hardly move: no route by over 8 cm, no track by over 4 cm, no new sharp change of gradient on 170 km of street profile.
- A street 14 cm above surveyed rails: the tie bends the street, the rails stay.

## What does not

1. **Patch 1, the lean (paving up to 0.6 m further where a street falls to its end).** Leaving out only the lean undoes these:
   - 60_62 at -2283, 2484: the walkway w203160849 (209.8 m, photo mesh 209.9) loses its floor over the street's end; what is left is the street at 206.1. A 3.7 m hole; 155 points.
   - 53_56 at -3882.7, 1038.5: street w27889955 is raised from 188.61 to 190.3 m; photo mesh and LiDAR say 188.6. No checker finding there. The lane gave this as "1.05 m, 9 m2".
   - 65_61 at -972, 2351: a new pit 0.8 to 1.2 m deep, 4.5 m2, beside the end of w660471450; photo mesh and LiDAR both 257.0, now 256.2. **Not in the lane's report** (the gate only tells it).
   - 54_58 w996102488 (2.44 -> 4.05 m) and 80_81 w1360993218 (no floor at 1 point).
   Without the lean, all 163 units: street 215, track 74, footpath 855. So the lean is worth 9 street clusters, which the lane itself calls partly mere contact at the end face.
2. **Patch 2 in 74_71.** At 1367, 4759 the widened track is laid as solid ballast at 207.8 m, not as a deck. The pavement w142920728 (200.6 m, LiDAR 200.5, mapped as
   covered, under a mapped railway bridge) is buried; it is a blocked way, not a clearance trifle. The same happens at 1423, 4719 and 1416, 4724 (201.3 -> 208.1 m, 9 m2). Elsewhere the patch is good:
   62_65, 62_66, 62_64 and 61_64 come within 0.1 m of the photo mesh over some 270 m2.
3. **Tests are thinner than claimed.** Of 15 mutants of mine 8 are caught, 7 live: no margin beside a track, no `STEEPER`, slope read over 99 m instead of 10, track widened
   over a neighbour on its level, no lengthening of covered stretches, tunnel floor in one order only, and **the slope read from raw heights, LiDAR under cover included**.
   The last means no test guards the owner's rule in the new code.
4. The attribution of faults to patches is right for those tried, but 55_85, 62_66 and part of 80_81 come from the corner fill or from both parts, not simply "past the end".

## Faults over the gate's limits

Street and track: 28_53 w30924411 (3.13 m, 44 points; and 3.40 m, 5 points), 83_63 w375720064 (7.12), 87_73 DI/1000118442693/0 (0.96) and DI/1000118442955/0 (0.55), 59_65 w62102224 (0.68).
Footpath: 60_62 w203160849 (3.76, new), 74_71 w142920728 (7.33, new), 74_71 w142920737 (269 points), 80_81 w1360993218 (no floor), 55_85 w152990903 (1.80, new), 62_66 w515681018 (no floor), 54_58 w996102488 (4.05).
Photo mesh, over 0.5 m worse: 53_56 street (0.03 -> 1.05, 9 m2), 60_62 footpath (0.14 -> 3.68, 1.2 m2), 65_61 footpath (0.04 -> 0.76, 2.8 m2), 62_65 land at -1684, 3377 (3.93 -> 5.32, 3.6 m2; 1.6 m2 beside it has no floor now). The lane names only the first.
Grown without the gate asking: 60_62 street w316285858#1, 42 -> 57 points (corner fill).

Told, not counted: 73_58, about 100 m2 of land under a building 2.5 m lower and 12 m2 with no floor; hidden by the building.

## By patch

| patch | verdict |
|---|---|
| 1-ends | not ready: take out or repair the lean. The 5 cm and the corner fill alone do not cause the three large faults |
| 2-track-width | ready only if 74_71 is accepted by name; better: a deck, not fill, where a way runs below |
| 3-level-crossings | ready: none of the named faults comes from it (trial without it, 13 tiles) |
| 4-tunnel-floor | ready: likewise |

Patches 3 and 4 were made on top of 1 and 2. I did not solve them without those, so that needs a run and a gate of its own.

## Not done

The gate was read from the lane's output, not run again. No other combination than "without the lean" was solved on all tiles, and that one was counted only, not gated.
Nothing was compared with imagery. No held-back tile was touched, nothing committed.

Files: tools/ (recount.py, runab.py, absum.py, atab.py, scan.py, rough.py, made.py, mymut.py), out/, runs/C (sample), runs/ab-* (trials).
