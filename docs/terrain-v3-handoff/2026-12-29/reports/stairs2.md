# Stairs, second round

29 December 2026, on dbe93c04a, against baseline N. Final run `runs/h1`: all 163 units, none refused. Every place is **unverified**: no imagery was opened. The photo mesh only judged.

## In short

| | N | first round (d1) | now (h1) |
|---|---|---|---|
| Footpath faults | 855 | 739 | **729** |
| on mapped steps / over 1 m | 206 / 106 | 127 / 69 | **139 / 74** |
| Street / track / platform edge | 246 / 93 / 6 | 246 / 93 / 6 | 245 / 93 / 6 |
| Joined paths, 15 m: samples nearer / further from the photo mesh than N | | 1414 / 1448 | **672 / 300** |
| Flights: nearer / further | | 3256 / 1169 | 3057 / 1182 |
| Flights, median off the photo mesh | 0.770 | 0.419 | 0.419 m |
| Cliffs along the lines (flights / paths) | 36 / 51 | 20 / 25 | 10 / 14 |
| Samples with no floor (flights / paths) | 165 / 138 | 66 / 81 | 27 / 56 |

- The paths are a gain now and the named breaks are cured (below). On the steps themselves the checker counts **12 more faults than the first round**, 5 of them over 1 m. I did not trace each. Part of it is headroom beside walls: the stairs now stop at the wall.
- **The gate says FAIL** (32 pass, 4 fail, 4 open). 28 faults are to be fixed or accepted by name. **Not ready to land** until the owner accepts them.

## Why the joined paths broke

Beside a wall LiDAR is spread 2 to 6 m, so a path had almost no evidence of its own in the net and its far end was held only loosely. The flight's unsure end then dragged it off land that was right: the land had been solved from survey, streets and LiDAR over a far larger area. At 54_59 it was the reverse: land under a deck held the path 3 m too low.

Designs on the 22 named tiles (N 368, first round 319 footpath faults):

| Design | Faults | Paths nearer / further |
|---|---|---|
| Path never moves | 353 | 98 / 86 |
| Path stays where the evidence bears the land out | 316 | 345 / 166 |
| **The same, runs parted at walls in the land (chosen)** | **313** | 329 / 165 |

## Rules added since the first round

1. A path stays where the land is within 0.3 m of LiDAR or survey, or between the two, and holds the flight.
2. A flight that ends on a bridge is up at the deck's edge. A path beside the carriageway deck is as high as the deck.
3. A flight coming back within its own width is two floors. Overlaps go to the nearer line.
4. A flight stops at a wall beside it. The first version missed walls by a rounding: at 291 of 916 places looked at the stairs went through the wall, now 20.
5. The old "steps over a wall" start from the flight's end, not from the land under it.
6. Flights across a tile border are solved from the same ways on both sides; land outside the window is taken from even LiDAR within 6 m.
7. A flight steeper than 1.3 m a metre between sure ends is no evidence and is not drawn.
8. In a street's lane the land stays if it is within 0.3 m of the flight.

## The named places

| Place | Now |
|---|---|
| 53_56 w270463981 (50.068964, 14.411345) | Drawn, 188.6 to about 192 m |
| 65_61 pit (50.081228, 14.450818) | Cured: 257.7, as N and photo mesh |
| 69_78 trench (50.117872, 14.464937) | Cured: 236.7. The flight at its end is a named fault |
| 54_59 top (50.076082, 14.413851) | Cured: 194.8, photo mesh 194.9 |
| 58_59 path (50.075391, 14.428130) | Cured: 227.8, photo mesh 227.7 |
| 59_61 jump (50.080168, 14.432922) | Cured: 212.1 to 215.8 evenly |
| 54_58 notches (50.073709, 14.413754), (50.074473, 14.413722) | Cured in the promenade. On the quay side the stairs stick out past the wall in strips of 0.3 to 2.4 m2 |
| 57_55 cliffs (50.067427, 14.425794), (50.067520, 14.425737) | Cured. w462183787, 1.6 m long across a 10 m wall, is not drawn |
| Borders 54_58/54_59, 64_61/65_61, 55_54/55_55 | Closed, at most 0.1 m left. All 120 borders, over 0.1 m: 4248 -> 4238 m |
| 55_58 cut (50.073290, 14.417245) | **Kept, to be looked at.** w1428765654 has 31 steps mapped and its foot joins a path held at 201 m by the street, so a stairwell is cut, 201.7 to 206.1. LiDAR and the checker lean that way; the photo mesh shows flat ground at 206.1 |
| Flights that turn back | 4 real ones, all parted: 52_66 (50.091843, 14.406713), 62_64 (50.087259, 14.442773), 65_61 (50.080811, 14.452075), 69_78 (50.117892, 14.464907) |
| Stub at an unsure end | Gone: the made-up case is the same as without the patch |

## Rules checked

- LiDAR under or on decks, roofs and covers put at random (3.36 million cells, 161 tiles): **no flight or path moved**. The same in the open moved all 74 tiles that have any.
- No line of code compares the survey with LiDAR to set it aside.
- Checker unchanged. No ids or coordinates in the solver. No held-back tile solved.
- 29 terrain3 test files, 1089 tests, pass. The stairs file has 57. Of the checker's 29 mutants 26 are caught (7 before). Alive: "paths drawn whole" and "streets read by LiDAR", which change next to nothing because those points are held anyway, and "nearest point of the line only", the smoothing round a bend, which is untested.

## Scan and follow, all 71 changed tiles

| New, against N | nearer photo mesh | even | further, not from LiDAR | further from both | cannot tell |
|---|---|---|---|---|---|
| Pits up to 5 m wide, m2 | 73 | 71 | 120 | 33 | 133 |
| Pits up to 2 m wide | 11 | 24 | 21 | 12 | 23 |
| Fins up to 2 m wide | 38 | 8 | 6 | 10 | 26 |
| Top moved over 1 m | 470 | 1 | 95 | 27 | 199 |

Following the middle lines: 24 places newly blocked, 107 newly open.
Largest pits further from both: 54_56 (50.068933, 14.414576) 4.7 m2 and (50.070162, 14.414334) 3.1 m2, feet of stairs from the promenade to the quay; 55_57 (50.072092, 14.418383) 2.6 m2; 64_63 (50.085759, 14.447467) 2.3 m2. "Deeper" at 54_54 (50.065694, 14.415205) 18 m2 is a stairwell; on the stairs' lines the photo mesh agrees within 0.3 m.

## Faults to accept, or to fix

"Headroom" means the checker's 0.9 m wide walker touches the wall or the higher ground beside the way.

| Tile | Way | Where | Size | What one would see, and why |
|---|---|---|---|---|
| 52_66 | w308399013 | 50.091474, 14.405763 | new, no measure, 2 points | A sliver without floor where the path meets a curling flight |
| 80_74 | w26675265 | 50.108527, 14.503885 | new, no measure, 1 points | A sliver at the head of the stairs, one sample |
| 52_66 | w1177224811 | 50.092709, 14.407720 | new, 2.65 m, 10 points | A 2.6 m drop beside the path: stairs w163367302 pass under its edge |
| 69_78 | w1375602529 | 50.117844, 14.464862 | new, 2.41 m, 10 points | Stairs from the subway up to the path, 231.5 to 234.7; the checker wants them lower. 28 steps would climb about 4 m |
| 52_66 | w308399017 | 50.091434, 14.405780 | new, 1.80 m, 3 points | A 0.7 m ledge between two flights |
| 57_55 | w579560169 | 50.067820, 14.425809 | new, 1.80 m, 15 points | Headroom beside a flight 1 m away |
| 52_66 | w308398985 | 50.091164, 14.405509 | new, 1.80 m, 12 points | Headroom beside a flight, and 1 m off the survey |
| 52_66 | w163367302 | 50.092677, 14.407738 | new, 1.80 m, 2 points | Headroom at the head of the stairs, under the path above |
| 55_78 | w1377299169 | 50.117565, 14.416188 | new, 1.80 m, 3 points | Headroom beside the stairs w966789145 |
| 52_66 | w308399053 | 50.091474, 14.405763 | grown, no measure, 5 points | The same sliver as w308399013 |
| 57_55 | w1485728564 | 50.067510, 14.425747 | grown, no measure, 7 points | A 10 m wall with a mapped way across it; there before |
| 57_36 | w169334933 | 50.024966, 14.425188 | grown, 1.80 m, 6 points | Headroom beside the stairs, a 0.7 m ledge |
| 77_65 | w836922389 | 50.089186, 14.492796 | grown, 1.80 m, 4 points | A hole of one sample and a 1.2 m ledge where stairs w30094700 meet the square |
| 57_36 | w37520083 | 50.025019, 14.425178 | grown, 1.05 m, 4 points | Stairs 1 m over a survey line that lies at their foot; LiDAR agrees with the stairs |
| 62_65 | DI/1000144538072/0 | 50.089660, 14.441916 | grown, 6.40 m, 376 points | Ground under an undrawn viaduct lower on a few m2; same 376 points as in the first round |
| 55_54 | w291286772 | 50.065671, 14.418743 | new, no measure, 2 points | A steep sliver between two arms of a curling flight |
| 64_64 | w1258616822 | 50.088155, 14.447952 | new, no measure, 1 points | One sample without floor |
| 54_58 | w168680251 | 50.074748, 14.413692 | new, 6.88 m, 34 points | Stairs from quay to promenade, now drawn; the checker takes the quay height at the top, the photo mesh has the promenade |
| 61_64 | w1317027996 | 50.086897, 14.437096 | new, 1.93 m, 7 points | Stairs up to a building passage, now drawn; the checker wants the ground below |
| 52_60 | w182144229 | 50.078733, 14.408277 | new, 1.80 m, 9 points | Headroom beside the stairs w182144228 |
| 59_60 | w29117100 | 50.078860, 14.432755 | new, 1.80 m, 8 points | Path under a building, up to 1.1 m lower than N; headroom at the wall |
| 59_60 | w1350786540 | 50.078748, 14.432557 | new, 1.12 m, 6 points | 5 steps mapped but 2.3 m to climb; its foot is about 1 m lower than N. Uncertain |
| 61_62 | w1170982751 | 50.082947, 14.440129 | new, 1.09 m, 4 points | A 0.9 m ledge where the colonnade meets the top of 12 mapped steps |
| 61_62 | w1170982750 | 50.082947, 14.440122 | new, 1.06 m, 3 points | The top of the same steps: 229.8 by the count, 228.9 by the checker |
| 54_54 | w927611491 | 50.064619, 14.415378 | new, 1.01 m, 2 points | Headroom under the next flight, 2 samples |
| 53_61 | w250682926 | 50.081225, 14.410040 | grown, 7.15 m, 39 points | Stairs to a footbridge, drawn as a solid ramp; they meet the deck now (a 1.9 m step before). The checker takes the ground under them |
| 65_65 | w926207415 | 50.089263, 14.452136 | grown, 1.80 m, 5 points | Headroom at the foot of a flight; path 0.7 m off a survey line |
| 65_64 | w919143234 | 50.087839, 14.453094 | grown, 1.03 m, 2 points | A 1 m dip of 2 samples in a pedestrian street. Worse than N |

The causes above are read from the net's inputs and the mesh for the larger ones; for the one- and two-sample ones they are my reading of the checker's words.

Not asked for by the gate, but seen: 55_54 w542547559 (50.064158, 14.418233), a path 2 m lower on 6.5 m, as LiDAR has it; 65_65 w27437426 (50.089112, 14.453760), a path down to a tunnel at 253.9 where N had 258.5, as LiDAR and the survey have it, with an upright face where the tunnel's way begins; 64_63 w865639360 (50.085757, 14.447466), a dip of 0.85 m.

## Not done

- Of the 57 faults "laid on the land" **29 are still there by my count** (within 12 m on the same way). The first round counted 23 by another measure. 16 flights in the open are not drawn because an end is unknown or a wall is in them (`out/untold.txt`, made just before the last two rules); 6 of those are in 52_66. The largest: 55_57 w1428765653 (50.072497, 14.416807), LiDAR spread by walls all the way.
- 47 faults on subway stairs, escalators and passages through buildings, not touched.
- 52_66 has the most new small faults and no photo mesh to judge them.
- No imagery. First to look at: 55_58, 59_60 w1350786540, 65_64 w919143234.

## Files

`patches/1-stairs.patch` (on dbe93c04a) and `patches/1-stairs.txt` (message). Numbers: `out/*-h1*`. The data links of `tree` are removed; `mut` and `plain` are clones without links. Nothing outside this folder was changed.
