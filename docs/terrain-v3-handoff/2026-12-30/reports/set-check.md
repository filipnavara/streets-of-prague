# Check of lane "set" (round 10)

**Verdict: ready only if the named faults are accepted.** The numbers hold. Several descriptions of what is left do not, and the list
of harms was incomplete. K = my run of all eight patches, N = the baseline. No web imagery was used: every place is unverified.

## What holds
- The patches apply in order on a clean dbe93c04a and give the lane's code. expect.py, oracle.py and the compare tools are untouched.
  No ids, coordinates or V2 heights in the solver.
- All 163 units solved again with the final code: 163 meshes and 163 reports equal G8. Gate: the same text, OPEN (38 pass, 0 fail, 2 open, 17 told).
- Track 93 -> 66, street 246 -> 237, footpath 855 -> 853, platform edge 6, fallback 922.5 -> 568.3 m. My own clusters (only those with
  points): track 76 -> 57, street 231 -> 222, footpath 830 -> 828; none new, one grown (83_63).
- All 30 terrain3 modules pass on all eight patches in one go (1,080 tests). The lane had not done that after its last edit.
- "Ways not there" is gone: round 9's solver with that patch reversed differs from this one only by the two cures in patch 4 and by patch 7.
- 62_66 and 61_63 rooms open as in N; 74_71 closed over open pavement; 53_56 has N's mesh. No joint is solid.
- With LiDAR at random under decks, covers, roofs and houses (8 tiles), the new rules' choices stay: crossings and platform slots the same,
  the tunnel's share within 0.01 m2, sidings within 0.05 m. (Whole meshes do change, in the baseline too: the known leak.)

## What does not hold
1. **62_64 (50.087079, 14.440281) is not "a slot beside a deck that is now whole".** It is a hole in the viaduct between two tracks, about 5 m2
   in the tile and 10 m deep. N has a larger one (about 11 m2). Patch 2 closes it, **patch 5 opens part of it again**: until then the siding wrongly
   counted as part of the deck, and that closed the gap. The neighbour 61_64 has it closed, so the deck ends in a straight cut along
   the tile's edge for 1.75 m (50.087070, 14.440253). N has no such cut.
2. **The siding's nearest LiDAR reading is 0.15 m from a deck, not 1.65 m.** 1.65 m is to the survey's rail deck only. By all decks the solver knows,
   3 readings of w1344539819 are under 1 m away and one uses a LiDAR cell under a deck (50.088036, 14.442451). None lies under a
   deck, they all read 195.0 to 195.1, and the baseline takes the same 89. So patch 5 adds no reading. The choice itself uses 11 m or more.
3. **Harms the report leaves out** are in the second table.
4. **Tests:** 34 mutants of mine, 28 caught, 6 alive: the crossing's lane a quarter as long; street and rails tied at any difference; the crossing's lane going by
   LiDAR under a roof; LiDAR read under a track's added strip; platform slots for railway ground too; and `hidden_`, which the lane names.
   The code is right in each, but two of them guard the owner's LiDAR rule.

Causes the lane left open, found by adding the patches one at a time: patch 2 for 62_65, 74_71, 60_64 and 83_63; patch 4 for the 61_63 slot; patch 3 for 43_68.

## To accept: asked by the gate
| place | lat, lon | size | what one would see |
|---|---|---|---|
| 83_63 street w375720064 | 50.084732, 14.516957 | 7.06 -> 7.11 m, 375 -> 395 points | nothing new. Patch 2 |
| 18 of 22 moved census tiles | | | nothing can judge them |

## To accept: not asked by the gate
Named by the lane, sizes confirmed:

| place | lat, lon | size | what one would see | patch |
|---|---|---|---|---|
| 62_64 room | 50.087941, 14.442628 | 87 m2, 1.87 m up | floor level with the ground round it, where N has a pit 2 m deep; 14.3 m of room | 5 |
| 62_64 beside it | 50.088062, 14.442653 | 17 m2, 1.8 m up | the same pit filled; LiDAR 195.1, floor 194.9 | 5 |
| 62_64 footway w1330622565 | 50.088137, 14.443219 | 28 m2 over 0.3 m up (lane: 7.5 m2) | a shallower dip under the bridges | 5 |
| 62_65 | 50.089577, 14.441901 | 17 m2, 6.5 m deep | open under the viaduct's edge, solid in N | 2 |
| 62_65 | 50.090031, 14.442079 | 6.6 m2 over 0.5 m, 20 m2 over 0.3 m | lower bank, still 2.7 m over LiDAR | 2 |
| 61_63 | 50.085757, 14.437191 | 1.3 m2, 0.6 m | slot by the tunnel mouth, 5.9 m deep | 4 |
| 74_71 | 50.102434, 14.484949 | 1.9 m2 | under 2 m of room below the deck's edge | 2 |
| 74_71 | 50.102319, 14.484694 | 0.3 m2 | solid under the deck | 2 |
| 43_68 path w44807910 | 50.096942, 14.376219 | 0.2 m2, 0.4 m | a step at the path's side | 3 |
| 60_64 platform w374078164 | 50.087583, 14.435602 | 0.25 m long, 0.49 m | a step | 2 |
| 60_64 w1295687392 | 50.087808, 14.433511 | 0.25 m long, 0.46 m | a step in a tunnel being built | 2 |

Told by the gate only, all grown: 61_63 w1228821295 (50.085816, 14.437224) 0.65 m; 60_64 w1409213172 (50.087570, 14.434060) 2.82 m;
61_63 w30761383 (50.085823, 14.438887) 0.86 m; 60_63 w963923798 (50.084261, 14.436380) 0.80 m.

Left out or misdescribed by the lane:

| place | lat, lon | size | what one would see | patch |
|---|---|---|---|---|
| 62_64 viaduct | 50.087079, 14.440281 | about 5 m2, 10 m deep | a hole between two tracks, smaller than N's | 5 undoes 2 |
| 61_64/62_64 edge | 50.087070, 14.440253 | 1.75 m long, 9.8 m high | the deck cut off straight at the tile's edge; new | 2 and 5 |
| 62_64 | 50.087120, 14.440501 | 0.4 m2, 10 m deep | a nick in the deck's edge, solid in N | 5 |
| 62_65 footway w1330622565 | 50.088294, 14.443236 | 8 m2, 0.5 m down (up to 0.9) | a deeper dip under the bridge, further from LiDAR (0.25 -> 0.65 m) | 2 |
| 62_65 | 50.089981, 14.442082 | 3.5 m2 | under 2 m of room between the bank and the new deck edge | 2 |
| 61_63 tram tunnel | 50.085780, 14.437170 | 42 m2, 0.4 m down (up to 0.74) | a lower tunnel floor (round 9: the surveyed height) | 4 |
| 60_63 tram tunnel | 50.085654, 14.436527 | 29 m2, 0.37 m up | a higher tunnel floor | 4 |
| 60_63 under a bridge | 50.084046, 14.434911 | 2.4 m2, 0.35 m up (up to 0.53) | a step of 0.49 m on the lower level, 0.5 m beside the line of w27124962 | 4 |
| 60_63 | 50.084017, 14.435022 | 1 m2, 0.4 m up (up to 0.6) | ground further from LiDAR (0.29 -> 0.73 m) | not isolated |
| 61_63 under a bridge | 50.085820, 14.438801 | 2 m2, 0.4 m down (up to 0.5) | ground up to 1.2 m under LiDAR; told by the gate | 2 |
| 63_65 beside a yard track | 50.088406, 14.444029 | 10 m2, 0.3 m down | further from LiDAR (0.03 -> 0.33 m) | 2 by round 9 |
| 74_71 under the deck | 50.102040, 14.485267 | 2.1 m2, 0.5 m up (up to 1.3) | a hump | 2 |
| 74_71 beside the deck | 50.102441, 14.484991 | 9 m2, 0.4 m up (up to 1.1) | higher land, nearer LiDAR | 2 |
| 74_71 deck edge | 50.102036, 14.485288 | 0.4 m2, 4.8 m down | open where N is solid | 2 |

The photo mesh finds no moved place over 0.5 m worse where it can judge. The four "no top" spots are not holes: in plan nothing is uncovered.

## Level crossings at skew angles
Made-up street over two tracks, 0 to 70 degrees off square, 6 and 8 m wide: up to 59 degrees the lane (2.4 m to each side) is the street's all the way,
without a step; the baseline has one of 0.2 to 0.32 m at every angle. Past 60 degrees nothing changes from the baseline. With the street 0.12 m over the rails some support faults stay
from 20 degrees on (2 to 48 points, the baseline 54 to 124).
In the tuning tiles 31 crossings lie near one level and 29 are taken. Not taken: 61_63 w158004461 (50.084292, 14.438458), 78 degrees, as in N; and
w906108933 (50.084504, 14.438357), 5 degrees, not traced.

## Other made-up towns
Platform ends (3 widths, 4 gaps, a higher platform, a tram across, a paved strip), tunnels (3 slopes, a street over it, two bores, a street beside), sidings: no fault the baseline hasn't.
A slot beside a street narrower than the tracks' room stays, as in the baseline.

## Not done
- No imagery. The six live mutants were not tried on real tiles. Patches 1-7 without the labels were not gated by me.
- Nothing was repaired or committed, no held-back tile touched. The junctions are removed; clones, `runs/`, `out/`, `tools/` stay.
