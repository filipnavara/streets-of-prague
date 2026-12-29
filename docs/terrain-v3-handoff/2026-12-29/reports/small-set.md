# Terrain V3, the small set (without combine patch 1), 29 December

Base: dbe93c04a. Baseline: run N. All 163 units solved and judged. Not committed anywhere; `W` was not touched.
No web imagery was used: every place below is unverified against Google or Street View. The photo mesh only judged.

**Verdict: not ready by the gate** (1 fail, 2 open; 37 pass). One new street fault and one grown one need a name.
By my reading both are small; one of them was tipped by a change of millimetres.

## Counts (faults of the checker)

| | track | street | footpath | platform edge | fallback |
|---|---|---|---|---|---|
| N | 93 | 246 | 855 | 6 | 922.5 m |
| patches 1 to 7 (run S5) | 72 | 236 | 854 | 6 | 922.5 m |
| with patch 8, labels (run S7) | 64 | 236 | 854 | 6 | 568.3 m |

Patch 8 moves no height: the meshes of all 163 units are equal in S5 and S7. The 8 track faults and 354 m are labels only.
It needs the owner's word.

By the photo mesh (regions): track nearer 270 m2, further 5; decks 102 and 0; land 140 and 15; streets 15 and 2.
Decks over 1 m off fell from 201 to 106 m2, track from 140 to 1 m2. Four of the 23 changed census tiles could be judged.

## Patches, in order

1. `1-deck-rim` (new, not asked for; needed). When an outline cut by the window also touches its edge, shapely gives a shape
   with no boundary. The rim of that deck was then never cut and followed the 2.5 m grid. N has this too (53_55), without effect
   on its counts. With the wider tracks it took and gave 3 m2 of a deck in 62_65. Alone it changes no count in the three tiles where N has it.
2. `2-track-width`, repaired.
   - The joint a widened track makes is a deck, open below. A joint the survey's own outlines make is as it was in N.
   - A track on the ground takes nothing from a pavement's or building's outline. The 444 m2 floor in the station (60_64)
     no longer moves as a whole (the largest patch left there is 26 m2, median 6 cm lower), nor does the pavement in 59_60.
   - A tram on the ground is not widened: it lies in the street's paving. This gives up one track cure (55_54) and one street cure (58_66).
   - A tunnel's roof is kept at a portal askew to the track. Without that, 63_65 had slots 9 m deep, about 4 m2.
3. `3-level-crossings`, 4. `4-tunnel-floor`: as in combine, without its patch 1.
5. `5-ways-not-there`, changed. See ramp w172856037 below.
6. `6-siding-under-a-viaduct`, without the rule for lines that stray.
7. `7-tests-level-and-nearest`: tests only.
8. `8-fallback-labels`: last and separate. Combine's version also changed what was read; this one does not.

## To accept by name

- **60_61, street w159313982**, 50.081178, 14.435425. 17 points, 0.28 m. New. A private drive passes a platform kerb 0.28 m high.
  The kerb is there in N too. The level crossing beside it ties the drive a few mm differently and the checker's 0.25 m
  limit is passed. One would see no difference. Comes with patch 3 on top of 2.
- **83_63, street w375720064** (under the bridge Niederleho most), 50.084736, 14.516963. 375 to 395 points, 7.06 to 7.11 m. Grown.
  The street was already wrong. The wider rail surface lowers the land under the bridge by about 6 cm. Patch 2.

Smaller, not asked for by the gate:

- **60_62, steps w52722884**, 50.081680, 14.434160. One point, a 0.45 m step at the head of the stairs. New, patch 4. The stairs' last half
  metre is about 0.3 m lower than in N, and further from LiDAR (209.52, was 209.80, LiDAR 209.88). The new tunnel floor is 30 m
  away. It changes where the 1 m sampling of the street's rim starts, and that moves the samples round a corner where the
  height jumps 0.9 m. A weakness of the sampling, not of the tunnel rule. Not cured.

The second open point of the gate: 19 changed census tiles have no photo mesh or no drawn floors, so nothing can judge them.

## Ramp w172856037 in 60_63: the 1 m fall was wrong

50.084882, 14.435780. The height under it came from the line of a planned tunnel (w1370356197). Combine dropped that way
altogether, and the ground was then carried on from the north, at 201.9 to 202.1. The surveyed road edges beside it say
202.6 to 203.1. So combine was 0.5 to 1.1 m too low. Now a planned way opens no deck, but its line still tells the
ground where the deck is open anyway. The ground under the ramp is within 0.26 m of N, median 0.

## Siding under a viaduct: what it reads

To decide whether the siding (w1344539819, 62_64 and 62_65) is under the deck, LiDAR is read only 11 m or more from it.
But the siding's own height is read from LiDAR in the open closer than that, as for every unsurveyed track: 19 of 89 readings are within
11 m of the rail deck, the nearest 1.65 m; none is under a deck. **So it does read LiDAR beside the deck.** I kept the rule. The word is the owner's.
Beside an added strip the land's LiDAR is also read up to the strip, without the usual 1.5 m.

## Scans against N (run S5)

- Joints: none is solid. In 74_71 (50.102352, 14.484615) no gap is left within 8 m (N: 4.9 m2) and pavement w142920728 is open at all 149 points under it.
- Room under a deck filled: 172 m2 in 7 places. 171 m2 follow owner's rule E1: only a way that is not built had opened them.
  62_64 86 m2 (50.087941, 14.442628) and 2.6 and 0.6 m2 beside it; 62_66 52 m2 (50.090937, 14.442333) and 1.5 m2;
  61_63 29 m2 (50.085829, 14.438759). One sees a solid wall under a mapped rail bridge where N had a hollow. Unverified, worth a look.
  The last, 0.3 m2 in 74_71 (50.102319, 14.484694), is at the edge of the solid end of the deck.
- Open ground filled: 17 m2 in 62_64 (50.088062, 14.442653), where the ground rises 1.9 m to within 0.3 m of LiDAR; 1 m2 in 53_55.
- Lost floor: 1.9 m2 in 60_62 (50.082079, 14.434353), an upper floor over the tunnel mouth. The survey's paving and LiDAR have only the lower one; the photo mesh has something up there.
- Pits and slots: most new ones are narrow gaps left beside decks that are now whole, each under 3 m2. The largest: 2.8 m2 in 62_64 (50.087079, 14.440281).
  In 62_65 (50.089577, 14.441901) 17 m2 of a solid deck are open now over a floor that agrees with LiDAR.
- No place of a deck, street or track is over 0.5 m worse by the photo mesh.
- Blocked ways: 9 breaks, 0.25 to 0.5 m long. Three are on a planned tunnel. Worth knowing: path w44807910 at the crossing in 43_68
  (50.096942, 14.376219), a step of 0.34 m is now 0.71 m at its side; platform w906338237 in 60_61 (50.081317, 14.435208),
  0.56 m down at its edge, 0.5 m long. I did not trace these two to a cause.

## Tests

- All 30 terrain3 modules pass with the whole set: 1079 tests. At each patch the clearance, tracks and stages (main class) tests pass.
- The first full test run found a fault in my label patch: blind trams lost their label. Fixed, and the labelled set solved again (S7).
- 22 mutants: 19 caught in the run, one more by a test added after it. Alive: the smear check for sidings, and "any mode" for the track beside a siding (patch 6).
- S5 and S7 were solved before that last test was added; the solver code is the same.

## Not done

- The step at the stairs in 60_62, and the two blocked spots above.
- No check against imagery. No held-back tile was solved or looked at.
- `verdict.py` is in no patch. The checker is unchanged.
