# Check of the stairs lane

29 December 2026. `1-stairs.patch` on a clean dbe93c04a, against baseline N. No imagery was opened, so every place is **unverified**. The photo mesh only judged. Nothing was repaired.

## Verdict: not ready

The counts are true and the flights themselves are clearly better. But the first 12 m of the paths that join them, which the patch also redraws, get no nearer to the photo mesh, and there it breaks floors that were right. The worst should be fixed, not accepted.

## What holds

| Claim | My result |
|---|---|
| Patch applies, code as reported | Yes; the tree is the lane's to the byte. expect.py and oracle.py unchanged, no ids or coordinates in the solver |
| Solves | **All 163 units solved again: 163 the same as run d1, 0 different** |
| Clusters (own script) | footpath 855 -> 739, street 246 -> 245, track 93 -> 93; on steps 206 -> 127, over 1 m 106 -> 69 |
| Gate, run again | FAIL, 30 pass, 6 fail, 4 open: the same text line for line |
| Tests | 29 files, 1060 tests pass; on the old code 3 fail by behaviour, 23 because the module is missing |
| Survey rule costs 12 clusters | b3 has 727, d1 739 |
| Owner's staircase, 53_56 w270463981 | 188.6 to 192.3 m; within 0.15 m of the photo mesh all the way (N: up to 2.5 m off). The survey line beside it is 190.8 at the top, hence the fault left |
| Held-back tiles | None in any of the lane's runs |
| Heights at tile borders | 118 stations that two tiles both solve: none apart by over 0.1 m |

**Flights against the photo mesh** (each 0.25 m, middle line): median error 0.77 -> 0.42 m; within 0.3 m 3340 -> 3939 of 8352; moved nearer 3256, further 1169.

## What does not hold

1. **"The 60 changed tiles."** 74 tiles have other triangles. 14 were neither scanned nor followed, among them 60_62 and 60_63. I ran both checks there: little harm (one new blocked spot, 60_63 at 50.084165, 14.436072, a 2.8 m step 1 m beside w1409426451).
2. **The joined paths are no gain by the photo mesh.** Middle line, 15 m from each flight: nearer 1414, further 1448 samples; median 0.100 -> 0.098 m. The report gives figures for flights only.
3. **"26 of 27 mutants caught" says little about cover.** Of 29 mutants of mine the new tests catch 7. Not noticed: paths solved for 4 or 40 m instead of 12, flights drawn over streets and rails, LiDAR read on streets, platforms or subway floors not holding a flight, the lower of two decks taken, the width tag ignored. (Only the new test file was run on them; some may be caught by older tests.)
4. **"New pits not sorted."** Sorted now. Of 141 new pits up to 5 m wide that the photo mesh can judge, 76 (204 m2) are further from it than N and 16 (46 m2) nearer. LiDAR backs N as well in 38 of the 76 (66 m2).
5. **Places the report leaves out:** 58_59 (29 m2 of path), the notches in 54_58, the cliffs in 57_55. See below.

## Rules

- **Survey before LiDAR is broken in part.** The owner's rule: a line is never set aside for its offset from LiDAR. `stairs.LEVEL` does just that at 1.2 m, and any spread of LiDAR over 1 m does too. On joined paths: 170 half-metres in 18 pieces for the offset alone, 448 for the spread. Many are lines of another level, so the aim is sensible, but the test is the forbidden one. Flights never read the survey: 18 of 133 with a line near are 0.4 m or more from it.
- **LiDAR under decks still leaks in from beside them.** With the raw cells under decks and roofs at random, 13 ways move by over 0.02 m; drawn ones: 54_59 w335571834 1.06 m and w87249741 0.41, 61_64 w905923353 0.80 and w30761384 0.79, 65_65 w27437426 0.14. This is open decision 2 of the handoff, but here it moves drawn stairs.
- A flight up to a bridge without a `layer` tag reads the ground under it. In a made-up town it is on the ground after two thirds of its length. In the tuning tiles only one such flight exists (68_76 w867253790), and it reads nothing.
- No other breach found.

## Made-up staircases

| Case | Result |
|---|---|
| Step count 10, 60, 80; no tags; wrong incline | Right, no fault |
| 0.3 m from a wall, or on its top edge | Right height; wall in the walker's way (as before) |
| Across a street | Right |
| Off a bridge's side, `layer=1` | Straight from the deck to the ground, a 1 m step at the deck; drawn as a solid ramp |
| The same without `layer` | Too steep, reaches the ground early |
| 6 m up in 5 m | Foot 1.6 m too high, top 1.4 m too low, steps at both ends |
| No LiDAR on it, a wall at the top | A stub up to 2.1 m, then a drop to 0 before the wall. "Unsure flights are not drawn" does not catch it |
| **Turns back beside itself, 1.8 or 2.4 m apart** | **Holes in the floor up to 3 m long**; N had a floor. At 3 m apart it is right |
| Path with the survey 0.8 m over LiDAR | Follows the survey for 12 m, then a 0.7 m cliff in an open path |

## To be fixed, not accepted

In each, N was right or nearer.

| Tile | Where | What one would see |
|---|---|---|
| 65_61 | w47430338, w98550683, w47430339, w98550678; 50.081228, 14.450818 | A pit 1.8 m deep, 8 m2, across a flat pedestrian street at the top of the stairs. N, LiDAR and photo mesh: 257.7; now 255.9. The stairs still do not reach the street |
| 69_78 | w34149389, w1123307101; 50.117872, 14.464937 | A trench up to 4 m deep and 7 m long in a level path. LiDAR 236 m, now 232.3. The report calls it "ends at a cliff" |
| 54_59 | w335571834; 50.076082, 14.413851 | The last 2 m of the stairs turn down again: 193.1 m, photo mesh 194.9. LiDAR under a deck plays a part |
| 58_59 | w837851987, w394428025, w1381509799; 50.075391, 14.428130 | 19 m of path (29 m2) lies 0.7 m too high, with a 0.5 m notch in it. LiDAR, photo mesh and N agree; the survey has two edges, and the nearer, higher one was taken. The checker says +0.91 m |
| 59_61 | w996338370; 50.080168, 14.432922 | The path jumps 1.4 m up at its end; LiDAR and photo mesh have it level there |
| 54_58 | w168680253, w133330966, w168680252; 50.073709, 14.413754 and 50.074473, 14.413722 | Notches up to 8 m deep in the upper promenade beside the quay stairs (17 m2 at the first), and stairs standing out up to 8 m over the quay. The stairs themselves are far better than before |
| 57_55 | w242021686; 50.067427, 14.425794, and w313900315; 50.067520, 14.425737 | Cliffs of 3.5 and 3.8 m across a path and a short flight, where N had a slope. Hidden in the counts: one lies in an older cluster, the other has no fault |

## The faults the gate wants named

Besides those above (65_61 x3, 69_78 x2, 54_59, 59_61):

| Tile | Way | lat, lon | Size | What one would see |
|---|---|---|---|---|
| 52_66 | w1177224811 | 50.092709, 14.407720 | 2.54 m new | A 2.5 m step across a narrow path |
| 52_66 | w308398998 | 50.091179, 14.405508 | 4.50 m grown | Path level at 208 m, then a sheer drop; LiDAR has a steep bank |
| 52_66 | w163367302 | 50.092677, 14.407739 | 0.4 m ledge, 2 points | Ledge beside the stairs |
| 52_66 | w308399017 | 50.091434, 14.405781 | 0.4 to 0.6 m, 2 points | Low step where path meets stairs |
| 52_66 | w308399062 | 50.091206, 14.405976 | 0.4 m, 2 points | Ledge at a joint |
| 57_36 | w169334933 | 50.024966, 14.425189 | 0.4 to 0.7 m, 9 points | Ledge and low step at the top of the stairs |
| 57_36 | w37520083 | 50.025019, 14.425178 | 1.05 m, 5 points | Stairs on LiDAR, 1 m over a survey line beside them |
| 57_55 | w579560169 | 50.067820, 14.425809 | 0.4 m, 15 points | Ledge along the path at the foot of the stairs |
| 77_65 | w836922389 | 50.089186, 14.492796 | 4 points | A small step where the path meets the stairs |
| 52_60 | w182144229 | 50.078733, 14.408280 | 0.4 m, 3 points | Ledge beside the path |
| 53_61 | w250682926 | 50.081239, 14.410039 | 6.58 m, 60 points | A solid ramp instead of open stairs (up to 5.8 m of fill, 33 m2), and still a 2.1 m step up to the bridge. Nearer the photo mesh: 4.83 -> 1.38 m |
| 54_57 | w927675036 | 50.072425, 14.414879 | 5 points | Ledge at the end of the path |
| 54_57 | w927675038 | 50.072434, 14.414508 | 0.4 m, 6 points | Ledge beside the path |
| 55_54 | w255297806 | 50.065694, 14.416330 | hole, 1 point | A slit in the stairs; their end is 2.7 m lower than before |
| 55_54 | w291286772 | 50.065671, 14.418743 | hole, 2 points | A slit in the stairs |
| 55_55 | w698001343 | 50.066052, 14.416605 | 0.4 m, 3 points | Ledge at a joint |
| 55_55 | w757691830 | 50.066402, 14.416872 | 0.4 to 0.5 m, 3 points | Low step at a joint |
| 59_60 | w29117100 | 50.078922, 14.432876 | 93 points | Ground whole, a low step at a joint; the checker's walker drops to the tunnel |
| 59_60 | w29117100 | 50.078859, 14.432745 | 0.4 to 0.8 m, 6 points | Low step or ledge |
| 59_60 | w383862797 | 50.078700, 14.432854 | hole, 1 point | A slit at the foot of the stairs |
| 61_62 | w1170982750, w1170982751 | 50.082947, 14.440122 | 1.05 and 1.08 m, 3 and 4 points | Nothing wrong by the photo mesh: 229.8, mesh 229.9 |
| 61_64 | w693877492 | 50.086841, 14.437085 | 2.08 m, 25 points | A 2 m drop, about 3.5 m2, where path meets stairs |
| 62_65 | track DI/1000144538072/0 | 50.089660, 14.441916 | same 376 points and 6.66 m | Ground under an undrawn viaduct 1.5 m lower on 2 m2 |
| 65_63 | w335885374 | 50.084255, 14.452662 | hole, 6 points | Slits in the stairs |
| 65_65 | w926207415 | 50.089261, 14.452103 | 0.4 to 0.7 m, 15 points | Path 0.7 m lower than the survey, with a ledge |

By my own matching 164 footpath clusters are gone, 41 are new and 28 grown; the new ones under 1 m are in `out/newc.txt`. Following the middle lines, 36 ways are newly blocked and nowhere opened, 73 the other way round.

## Worse by the photo mesh, not faults

- 55_58 w1428765654 (50.073290, 14.417245): a cut 3.7 m deep and 7 m long in a terrace; the mesh has it level. 31 steps are mapped, so a narrow stairwell the mesh misses is possible. Needs imagery.
- 58_65 w344865870 (50.089150, 14.428000): foot 2.6 m lower than before, on LiDAR; mesh 4 m above.
- 55_57 w842006280 (50.072232, 14.416892): 10 m of stairs 1.2 m lower, on LiDAR.
- 62_65 w258740484 (50.089507, 14.441860): under the viaduct, 1.5 m lower.

## Not checked

- Imagery; the three new drawn gaps at tile borders; the 47 clusters below ground.
- How often a real flight turns back closely enough to tear. The floors along all flights have fewer gaps than before (165 -> 66 samples).

Files: `out/` (gate-k.txt, newc.txt, alongread.txt, netread2.txt, prof1.txt, prof2.txt, mut.txt, made-new.txt, made-N.txt), scripts in `tools/`, solves in `runs/k`. The data links of `tree` are removed.
