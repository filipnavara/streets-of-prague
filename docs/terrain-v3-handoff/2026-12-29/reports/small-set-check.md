# Check of lane "small-set"

**Verdict: ready if the named faults are accepted, and if the owner says yes to patch 5's rule.** The lane's numbers reproduce exactly.
What does not hold is its reason for the filled room under three rail bridges: that is not owner's rule E1 but a narrowing of it.
All places are unverified: no web imagery was used. "K" is my run of all eight patches, N the baseline.

## What holds

- The eight patches apply in order on a clean dbe93c04a. The code equals the lane's. The checker (expect.py, oracle.py) and the compare tools are unchanged.
- No ids, coordinates or V2 heights in the solver, and no read of the photo mesh.
- All 163 units solved and judged again: 163 meshes and 163 reports equal S7. S5 and S7 have the same meshes, so the labels move no height.
- Counts, read from the reports: track 93 -> 72 (64 with patch 8), street 246 -> 236, footpath 855 -> 854, platform edge 6, fallback 922.5 -> 568.3 m.
  My own clusters, only those with points: track 76 -> 57, street 231 -> 223, footpath 830 -> 829, platform edge 6.
- Gate run on K: 37 pass, 1 fail, 2 open, 18 told; the same text as the lane's but for the run's name.
- 30 terrain3 modules, 1079 tests, all pass.
- Fill and harm scans over all 51 tiles that moved: the same result as the lane's. No joint is solid. The four 74_71 and 61_64/62_65/62_66 fills of the last check are gone:
  there is a deck now with the old ground open below it.
- With LiDAR at random under the added strips and joints, 74_71 and 62_64 keep their mesh. (With LiDAR at random on all drawn decks the mesh changes, in N as well.
  No route reads it there, in either; I did not trace what does.)
- The siding: 89 readings, 19 within 11 m of the rail deck, nearest 1.65 m, none under a deck; the decision uses 11.1 m or more. As the lane says.

## What does not hold

1. **"171 m2 follow owner's rule E1" is wrong.** E1, as fill.py has it, keeps a deck solid *unless* the survey or the map puts something below it, and a mapped way
   below the ground counts. Patch 5 takes planned ways out of that. The reports of 28 December (walls-conditions-covers and its check) list exactly this as a question for the owner,
   "this narrows E1 and E3", and I found no answer. In 62_64 the survey also draws green ground at level 0 under the very outline of the rail deck (3,756 m2), so the space is most likely open in reality.
   Without patch 5 (51 moved tiles and two more solved, not gated): the three rooms stay open; track +2 (62_64, 62_65) and street +2 (51_17, labels "kept solid").
2. **"On the ground a track takes no more than what the survey leaves open" holds only for pavements and buildings.** In made-up cases the strip takes 0.85 to 1 m of a cycleway, median, green, water or a road with no street on it.
   Heights stay the same, only the surface changes. In the real tiles it is small: 5.4 m2 of asphalt, 5.9 of grass and 1.9 of paving became ballast.
3. **"Within 0.26 m of N" at ramp w172856037 is a little too good.** 5 m2 beside it (50.084873, 14.435713) are up to 0.40 m lower, nearer to LiDAR. No harm.
4. **Moved floors the report leaves out** (none is a fault of the gate):

   | tile | lat, lon | what | cause |
   |---|---|---|---|
   | 62_64 | 50.088166, 14.443229 | 31 m2 of footway w1330622565 under the bridges, 0.64 m higher (up to 1.47). A dip under the bridge gets shallower: better | patch 6 |
   | 61_63 | 50.085777, 14.437190 | 45 m2 of tram tunnel floor 0.4 m lower (up to 0.74), now at the tram's surveyed height: better | patch 4 |
   | 60_63 | 50.085656, 14.436513 | 34 m2 of tram tunnel floor 0.35 to 0.4 m higher | patch 4 |
   | 63_65 | 50.088406, 14.444029 | 10 m2 beside a yard track 0.31 m lower, further from LiDAR (0.04 -> 0.34 m) | patch 2 |
   | 74_71 | 50.102443, 14.484991 | 12 m2 of land beside the deck 0.5 m higher (up to 1.1), nearer to LiDAR | patch 2 |

5. **The path in 43_68 is traceable:** without patch 3 it is as in N.

## To accept by name

Asked by the gate:

| place | lat, lon | size | what one would see |
|---|---|---|---|
| 60_61 street w159313982 (fail) | 50.081178, 14.435425 | new, 17 points, 0.28 m | nothing new. The floor there moved by 1 cm. Goes away without patch 2 or without patch 3 |
| 83_63 street w375720064 (open) | 50.084736, 14.516963 | 375 -> 395 points, 7.06 -> 7.11 m | nothing new; land under the bridge up to 8 cm lower. Patch 2 |
| 19 of 23 moved census tiles (open) | | | the photo mesh cannot judge them |

Not asked by the gate:

| place | lat, lon | size | what one would see |
|---|---|---|---|
| 62_64, under rail bridges w308188913 and others | 50.087941, 14.442628 | 86 m2, 17 m high | a solid wall where N has a way through under the bridge. Patch 5 |
| 62_66, under viaduct w597189783 | 50.090937, 14.442333 | 52 m2 and 1.5 m2, 7.7 m high | the same. Patch 5 |
| 61_63, under bridge w1352713595 | 50.085829, 14.438759 | 29 m2, 6.3 m high | the same. Patch 5 |
| 60_62 steps w52722884 | 50.081681, 14.434160 | one point, a step of 0.45 m; 0.9 m2 over 0.25 m lower | a high step at the head of the stairs. Patch 4 |
| 60_62, over the tunnel mouth | 50.082079, 14.434353 | 1.9 m2 | the edge of the upper floor is gone. LiDAR and paving have only the lower one; the photo mesh has something up there. Patch 4 |
| 43_68 path w44807910 | 50.096942, 14.376219 | 0.2 m2, 0.4 m lower; LiDAR is 0.6 to 0.8 m higher | a small hole beside the level crossing. Patch 3 |
| 60_61 platform w906338237 | 50.081317, 14.435208 | 0.5 m long, 0.56 m down | a notch at the platform's edge; the lower height is the one LiDAR and photo mesh have. Not traced |
| 53_55 open ground | 50.066371, 14.409736 | 1.1 m2, 6.9 m up | a sliver of fill beside a rail bridge, next to the planned way w823769749 |
| 60_62 footpath w1264408594 | 50.081953, 14.434510 | 80 -> 88 points, still 0.65 m | nothing new. Patch 2 |

Smaller growth, 1 to 8 points or 1 to 4 cm: 62_65 w851815920, 53_55 w57403678, 55_54 DI/1000429512442/0, 36_68 w1095653563, 58_65 w480943992, 60_64 w1409213172, 60_63 w963923798, 61_63 w30761383.

By the photo mesh no deck, street or track is over 0.5 m worse. It cannot judge 15 moved places (55 m2), most of them decks in 62_64.

## Made-up cases

- Joint: a tram on a deck with a pavement beside it, a pavement 9 m under the joint, two tracks 0.5 to 2 m apart, a street square under the bridge: all right, open below where it should be, no new fault.
- Crossing: streets 0 to 55 degrees off square get their lane; past about 60 degrees nothing changes from N. The lane is 2.5 m to each side, so a wider street keeps a ledge of 0.38 m beside it in the rail bed. N has that across the whole street.
- Siding: 20 or so cases, none worse than dbe93c04a. The last check's counter-example is right again.

## Mutants

31: 25 caught, 6 alive. Two of the six change nothing by my reading (joint only for decks; a siding's bridge way). Really alive: the smear check, any mode beside, LiDAR hidden by a deck or cover when
the siding's open height is read (all patch 6), and the length of the crossing's lane (patch 3).

## By patch

| patch | verdict |
|---|---|
| 1-deck-rim, 7-tests | fine |
| 2-track-width | works; two names above |
| 3-level-crossings, 4-tunnel-floor | work; small harms above |
| 5-ways-not-there | needs the owner's yes: it narrows E1 |
| 6-siding | works; the owner decides on LiDAR near the deck; three checks have no test |
| 8-labels | labels only; needs the owner's word |

## Not done

- The set without patch 5 was not gated, and only solved on 53 tiles. The tests were not run patch by patch.
- No held-back tile was touched, nothing repaired or committed. `runs/`, `out/`, `tools/` and the three clones stay; their junctions are removed.
