# Check of lane "both" (round 10)

Nine patches on a clean dbe93c04a, my run K1. No imagery was opened: **every place is unverified**. Nothing was repaired.

## Verdict: commit, with the named faults

Faults fall, no street or track gets clearly worse, and no serious new hole is left. **One condition is not met to the letter:** a few short footpaths are newly cut (table below). I count them as small faults
that are clearly outweighed: 32 ways and 40 joints of ways are open that were not. All cuts come from the stairs (patches 8 and 9). If "no way newly blocked" has no exceptions, leave
those two out; patches 1 to 7 cut no way, but then footpath faults stay at about 853.

## What holds

| Claim | My result |
|---|---|
| Patches | All nine apply in order and give the lane's code. `expect.py` and `oracle.py` untouched; no ids, coordinates, V2 heights or photo mesh in the solver |
| Solves | All 163 units solved again: 163 meshes and 163 reports the same as B1 |
| Counts N -> both | track 93 -> 74, street 246 -> 236, footpath 855 -> 719, platform edge 6. My own grouping: 76 -> 57, 231 -> 221, 830 -> 694 |
| New faults | No street or track cluster is new; one street grew, 83_63 (50.084732, 14.516957), 7.06 -> 7.11 m |
| Gate | The same text: FAIL, 32 pass, 3 fail, 5 open, 24 told, 25 to name |
| Tests | 31 modules, 1,151 tests pass; also with CI's encoding flags on a clean clone |
| The lane's 9 mutants | All caught (its own `out/muts.txt` still shows one alive: it is older than the last test) |
| Scans | fill, harm, holes, follow, seams, pits: the same as the lane's in all 100 changed tiles |

## Combining

On a 0.2 m grid in the 34 tiles that have both parts, every change of either part is kept (1,824 and 2,897 m2, none lost). Only two places are as in neither part:

- 62_64 (50.087079, 14.440281), 4.8 m2: the hole is closed at 210.1, with the ground at 200.2 below. The photo mesh has the deck at 210.1.
- 62_65 (50.089521, 14.441810), 3.6 m2: deck 194.4 over floor 188.4. Harmless.

No fault, way or joint is broken only by both together. With LiDAR at random under decks, roofs and covers, the leak in these 34 tiles is the stairs' own: 10 flights and 19 paths, at most 0.91 m (50.067407, 14.425814). So combining adds none.

## Places looked at again

- 62_64/61_64: hole and straight cut (50.087070, 14.440253) gone. The deck's outline does not change with random LiDAR under decks.
- 74_71 (50.102352, 14.484615): closed at 207.8. 62_66 (50.090937, 14.442333): open, 186.7 under 194.4, as in N.
- 53_56 w270463981 (50.068964, 14.411345): 188.6 to 192.1, within 0.3 m of the photo mesh.
- What the last two checks found repaired is unchanged: those tiles equal the stairs' run, or keep all its changes.

## What does not hold

1. **"Two short paths newly blocked, both in 52_66" is too few.** My tests (a strip 1.25 m to each side, steps up to 0.45 m) find one way and four joints cut:

| Place | lat, lon | What |
|---|---|---|
| 52_66 w1177224811 | 50.092709, 14.407713 | private boardwalk, 1.2 m step at its end |
| 52_66 w308399038 / w308399050 | 50.091276, 14.406086 | permissive covered path, about 2 m drop where they meet. **Not named by the lane**; the gate only tells of it |
| 61_62 w1170982750 / w1170982751 | 50.082947, 14.440122 | stairs end 0.9 m over the floor of a colonnade. Named as a fault, not as a cut |
| 61_64 w279818078 / w1352713607 | 50.086053, 14.439099 | cycle bridge, access=no, deck not drawn |
| 65_65 w27437426 / w27856020 | 50.089160, 14.453745 | cycle path to a tunnel drawn on top of the hill. N joined them over the hill, which was wrong too |

   w308399017 (50.091432, 14.405787) has its 0.54 m step on the line, but one can walk round it.
2. **The border fault 54_58/54_59 (50.074747, 14.413679) is 0.75 m long but 6.9 m high:** the side of the stairs is cut off at the tile's edge. The stairs themselves now reach the promenade.
3. **The slot rule acts in one more place:** 0.02 m2 in 54_55 (50.067114, 14.414674). Harmless, but patch 2's message says "no other".
4. **Patch 7's message says 8 slots; I find 7**, 0.57 m2 in all.
5. **Tests:** every patch that changes the solver has new tests that fail without it. Of 119 new tests 107 fail without their patch (79 of them with an error, mostly because what they call is missing) and 12 pass: 10 guard against side effects, and the 2 of patch 6 are for older code.
   Of 75 mutants of mine and the earlier checks 60 are caught. Alive: the crossing's lane a quarter as long, the tie at any difference, `hidden_` for a siding, platform slots for rails, a slot of any width
   beside a strip, and ten on stairs.

Before the commit: correct points 1, 3 and 4 in the messages of patches 9, 2 and 7.

## Not done

No imagery. No gate for patches 1 to 7 alone with the new slot rule. The full pipeline suite was not run. The causes of the one- and two-point faults were not traced.
The data links are removed; clones, `runs/K1`, `out/` and `tools/` stay.
