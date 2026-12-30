# Lane "leak": LiDAR under and on decks, roofs and covers

Baseline: dbe93c04a, run N. All numbers are over the 161 tuning tiles (163 solves). No place below was checked in imagery: all are unverified.

## Result
Two patches, in order. Patch 1 stands alone; patch 2 needs patch 1.

| | track | street | footpath | platform edge | fallback | on steps | over 1 m | gate against N |
|---|---|---|---|---|---|---|---|---|
| N | 93 | 246 | 855 | 6 | 922.5 m | 206 | 106 | |
| patch 1 | 93 | 246 | 855 | 6 | 922.5 m | 206 | 106 | OPEN: 32 pass, 0 fail, 3 open |
| patches 1+2 | 93 | 246 | 854 | 6 | 922.5 m | 206 | 106 | FAIL: 35 pass, 2 fail, 3 open |

The two failures of 1+2: open land over 1 m off LiDAR 2941 -> 2943 m2 (65_65); footpath area over 1 m off the photo mesh 677.0 -> 677.1 m2.

## What leaked (random heights in the zone before the whole solve)
The zone leaves out a street's own roof. "White" is each square at random within 9 m, "smooth" is waves that look like ground.

| zone | baseline | with both patches |
|---|---|---|
| A: what the solver says it never reads (6.6 million squares) | nothing moves | nothing moves |
| B: A and every deck as drawn (437 more squares, in 18 tiles) | white: mesh in 17 tiles, 356 m2 of land over 10 cm; smooth: 12 tiles, 139 m2 | white: 1 tile, 11 m2; smooth: none |
| R: B and 1.5 m round surveyed decks | not run by itself (part of C) | as B |
| C: R and the slots between decks | white: 57 tiles, 14,114 m2 of land and 757 m2 of street over 10 cm; smooth: 56 tiles, 5,838 and 839 m2 | smooth: 23 tiles, 341 and 39 m2 (white not run) |

- So the leak of round 9 (57_55) was not from under decks but from the strip beside them.
- Seeds: one white and one smooth over all tiles; on the baseline a third kind ("down 4 m") on 86 of the 161 tiles. The unit test uses four seeds.
- Routes in the baseline: at most 0.03 m in B. In C 18 stretches moved over 10 cm (white), the most 5.57 m, and two were lost (white).
- Who read it (C): the patches (`Faces`, spread and height), the land's fit (`ground._fit`, `smeared`), `corridors.read` for telling what a route is on, `misread`, `fill.below_deck`, `afoot.cutting`, landings.
- These are movements under invented noise. The real change of the mesh is much smaller (below).

## What fills the gap
The nearest open ground, surveyed edges, and for walls the survey's own wall line where the ground just past the deck is at two heights.

## What is still open
1. **First pass (61_64, 50.086023, 14.438004).** Whether a deck only the plan makes is drawn at all is decided before it can be hidden. White noise still moves 10.5 m2 of land there (up to 5.76 m); smooth noise does not. The stage records differ in 7 tiles, without any change of the mesh except here.
2. **Slots between decks** and the strip beside decks that only the map or only the plan has are still read as open ground. Largest: 74_71 land 136 m2 (50.102465, 14.484784, up to 0.53 m). Open owner decision 2.
3. **A street's own roof** (5,510 squares in 5 tiles) was tested on the baseline only: it moves its street, as allowed, but also land, 890 m2 over 10 cm, up to 4.11 m (60_62, 60_63, 79_67; for example 50.084377, 14.435280). Not changed.
4. The limits in patch 2 were chosen by trying them on tuning tiles: 0.25 m for "right beside" (0.5 and 1.0 m flipped walls in 52_66), and a wall line of at least 2 m (shorter raised 130 m2 by 2 m in 55_54). Such wall decisions can hang on two LiDAR points.

## Tried and dropped
Keeping an opening under a drawn deck as the first pass saw it. It repaired 60_61, but made a street fault in 60_63 and brought the first pass's LiDAR back in.

## To accept
From patch 1:
- 50_36, 50.023335, 14.401808: street w766560340 one point 0.53 m under the surveyed height, grown by under 0.05 m.
- 60_61, 50.081412, 14.433648 and 50.081434, 14.433613: 4.6 m2 of the opening of underpass w1246114630 beside the bridge is closed by street paving, and its fault is now 2.12 m of headroom, 2.20 m needed. LiDAR happened to be right here.

From patch 2:
- 59_61, 50.081045, 14.432708: a hole of 1 m2, 3.5 m deep, in the street over underpass w52722881. Cause not traced.
- 65_65, 50.089131, 14.453737: 6 m2 of land 0.3 to 1.0 m higher beside cycleway w27437426 (the gate's 2 m2).
- 51_17, 49.981854, 14.404351: 60 m2 of ground beside a deck 0.3 to 1.4 m lower, with a new edge of about 0.9 m across it. As far from LiDAR as before.
- 61_64, 50.086895, 14.440019: 270 m2 of ground under and between railway bridges 0.3 to 1.2 m higher, with a dip of 9 m2.
- 62_65, 50.089010, 14.440539: 37 m2 by covered footway w905100049, mostly 0.6 m lower, up to 1.8 m. Nearer LiDAR.
- 63_65, 50.088348, 14.445933: 22 m2 over a railway tunnel 0.3 to 1.5 m lower, nearer LiDAR and further from the photo mesh.
- Places under 0.5 m2 or half a metre long where a way is newly broken: 57_55 steps w159135179 (50.067336, 14.425819), 65_65 footway w151553300 (50.089071, 14.453215), 60_63 (50.085355, 14.436378), 61_63 (50.085871, 14.437247), 85_54 (50.065583, 14.521534); 60_73 (50.107945, 14.435860) a hole of 0.4 m2.

Most worth looking at: 60_61, 59_61, 61_64, 51_17.

## Kept places
74_71 (closed deck), 53_56 (staircase) and 62_66 (viaduct arches): no floor in these tiles moved by 5 cm or more.

## Checks
- All 29 terrain3 test modules pass with both patches (two failures in test_terrain3_build are marked as expected). With patch 1 alone 16 of them were run, and pass.
- The new test module fails on the baseline, for patch 1's rule and for patch 2's.
- 63 tiles differ from N; each was scanned for fills, pits, lost floors, holes and blocked ways.
- `test_terrain3_slots` was adjusted in one line, because the stages can now run twice.
- Patches apply on a clean clone of dbe93c04a and give the code that was solved. verdict.py is not in them.

Runs: `runs/p1` (patch 1), `runs/p2h` (both). Leak tests: `out/leakN.txt`, `out/leakP.txt`. Gate: `out/gate-p1.txt`, `out/gate-p2h.txt`.
