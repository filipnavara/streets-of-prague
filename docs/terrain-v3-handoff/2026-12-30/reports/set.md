# Round 10, lane "set": the smaller set without "ways not there"

Base dbe93c04a. Patches in `patches/`, in order, messages beside them. Not looked at in Google Maps or
Street View: every place below is unverified by imagery. The photo mesh was used only to judge.

## Result
The set gates OPEN, not PASS: 38 pass, 0 fail, 2 open, 17 told, the same with and without the labels patch.
The two open points need the owner: one street to accept by name, and 18 of the 22 moved census tiles that nothing can judge.

| 163 units | track | street | footpath | platform edge | fallback m |
|---|---|---|---|---|---|
| N | 93 | 246 | 855 | 6 | 922.5 |
| patches 1-7 (run G7) | 74 | 237 | 853 | 6 | 922.5 |
| patches 1-8 (run G8) | 66 | 237 | 853 | 6 | 568.3 |

Patch 8 moves no height: the mesh hashes of G7 and G8 are equal in all 163 units. Its 8 fewer tracks and
354 m less fallback are labels only. No track or street fault over 0.5 m is new; one grew (83_63).
Against round 9's set, leaving out "ways not there" costs 1 track in 62_64, 1 in 62_65 and 2 streets in 51_17.

## Patches (numbers are new: round 9's set-6 is now set-5)
1. deck-rim, 2. track-width: as in round 9.
3. level-crossings: as in round 9, one test added.
4. tunnel-floor: round 9's, with two cures and four tests (below).
5. siding: round 9's set-6 merged by hand, two tests added.
6. tests.
7. platform-slot: new.
8. labels: round 9's set-8 merged by hand.

Nothing else of "ways not there" stays: the solver with it and without it differs by exactly that patch reversed,
and `corridors.built`, its calls and `lines_` are gone. The checker files are not touched. The patches apply in order on a
clean dbe93c04a and give the tested trees.

The runs were made just before a last edit of patch 4: a docstring in plan.py and one list in a test. No code
changed, so the runs were not repeated.

## The three rooms
- 62_66 (50.090937, 14.442333): as in N, 93 m2 open, floor the same.
- 61_63 (50.085829, 14.438759): open as in N, 167 m2. 2.9 m2 of floor within 12 m moved over 0.05 m, none over 0.5 m.
- 62_64 (50.087941, 14.442628): open as in N, 87 m2, but NOT the same floor. It is 1.87 m higher (193.01 to 194.88),
  so the room is 14.3 m high, not 16.2 m. Patch 5 does it: without it the floor is as in N, and the tile has
  4 track faults instead of 2. LiDAR on the open ground beside it reads 195.1, so the new floor fits better.

The deck in 74_71 (50.102352, 14.484615) is still closed with open pavement below. 53_56 with staircase w270463981 has the same mesh as N.

## The named small faults
- 60_61 w159313982 (50.081178, 14.435425): cured by patch 7. A slot 0.2 m wide of track bed lay between the street's end and the
  platform, 0.27 m lower. The rule finds 8 such slots in all tuning tiles, all in 60_61 and 61_63; only those two meshes changed.
- 60_62 steps w52722884 (50.081681, 14.434160): cured in patch 4. Taking 0.7 m2 of paving 30 m away moved the points the land is fitted to.
- 60_62 tunnel mouth (50.082079, 14.434353): cured in patch 4. 1.9 m2 of the upper street was given to the tunnel.
- 43_68 w44807910 (50.096942, 14.376219): left. Not a hole: 0.2 m2 beside the path falls to the rail bed, 0.4 m lower.
- 60_61 notch (50.081317, 14.435208): left. The platform's outline is as in N to 0.004 m2; the measure walks exactly on its edge.
- 53_55 fill (50.066371, 14.409736): left, it is better. 1.1 m2 at 198.19 where N has a pit at 191.25; photo mesh 198.7.

## Left to accept
| Place | Size | What one would see | Cause |
|---|---|---|---|
| 83_63 w375720064 (50.084732, 14.516957) | 7.11 m, was 7.06; 395 points, was 375 | a street at odds with the track over it, as in N | land under the bridge up to 8 cm lower, patch 2 (round 9's finding, not traced again); needs a name for the gate |
| 62_64 (50.087941, 14.442628) | 87 m2, 1.87 m | a higher floor under the rail bridges | patch 5 |
| 62_64 (50.088062, 14.442653) | 17 m2, 1.8 m | open ground filled to 0.3 m below LiDAR | patch 5 |
| 62_64 w1330622565 (50.088137, 14.443219) | 7.5 m2, 1.0 m | a shallower dip in the footway under the bridges | patch 5 |
| 62_65 (50.089577, 14.441901) | 17 m2, 6.5 m deep | N's solid deck is open below, over a floor that agrees with LiDAR | track and deck redrawn; not isolated |
| 62_65 (50.090031, 14.442079) | 6.6 m2, 0.7 m | lower ground beside the viaduct, nearer LiDAR | as above |
| 62_64 (50.087079, 14.440281) | 2.8 m2 | a narrow deep slot beside the deck | a deck that is now whole |
| 61_63 (50.085757, 14.437191) | 1.3 m2, 0.6 m | a slot by the tunnel mouth, 5.9 m deep, was 5.4 | the tram tunnel's floor is lower, patch 4 by round 9's finding; not isolated |
| 74_71 (50.102434, 14.484949) | 1.9 m2 | headroom lost under the deck's widened edge | patch 2 by place; not isolated |
| 74_71 (50.102319, 14.484694) | 0.3 m2 | ground under the deck filled | not isolated |
| 43_68 w44807910 (50.096942, 14.376219) | 0.2 m2, 0.4 m | a small step at the path's side | the path's wedge ends one sample earlier |
| 60_64 w374078164 (50.087583, 14.435602) | 0.25 m long, 0.49 m | a step in a covered platform, was 0.29 | not traced |
| 60_64 w1295687392 (50.087808, 14.433511) | 0.25 m long, 0.46 m | a step in a tunnel being built, was 0.40 | not traced |

Footpath faults the gate only tells of, all grown: 61_63 w1228821295 (50.085816, 14.437224) 0.65 m; 60_64 w1409213172
(50.087570, 14.434060) 2.82 m; 61_63 w30761383 (50.085823, 14.438887) 0.86 m; 60_63 w963923798 (50.084261, 14.436380) 0.80 m.

By the photo mesh: land nearer on 139 m2, further on 15; footpaths nearer on 3, further on 0. No deck, street or track is over
0.5 m worse. It cannot judge 14 moved places (53 m2), most of them decks in 62_64.
Four spots of 0.1-0.2 m2 that the scan calls "no top" are not holes: the faces are there, too steep for its sampler.

Most worth looking at: 62_64 under the rail bridges, 62_65 (50.089577, 14.441901), 83_63.

## How it was checked
- The scan for fills, pits, lost floors and holes ran on all 50 changed tiles of F7 (the same code without patch 7) and again
  on G7 for the two tiles patch 7 changed. The fill, harm and blocked-way scans ran on G7.
- Tests: all 30 terrain3 modules pass on patches 1-7. With patch 8, 29 passed; the stages module failed because patch 4's new
  `w.shared` was missing from its list. That is fixed and stages passes; the other 29 were not repeated after that edit.
- Mutants: those tried in patches 3, 4, 5 and 7 are caught, except one in patch 5 (`hidden_` dropped) that changes nothing.
  All five of patch 7 are caught.
