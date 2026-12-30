# Stairs, round 10

Two patches on dbe93c04a, in order: `patches/1-stairs.patch`, `patches/2-subway-corner.patch`, messages beside them. **Not ready to go in without the owner:** the gate fails on 25 named faults (28 for the patch as it was given). No place was checked in imagery; all are unverified.

## Numbers (161 tuning tiles, each once; run `runs/f2`)

| | baseline N | patch as given | patch 1 | both |
|---|---|---|---|---|
| footpath | 855 | 729 | 725 | 721 |
| on mapped steps | 206 | 139 | 140 | 136 |
| of them "worst" over 1 m | 106 | 74 | 74 | 79 (see patch 2) |
| street / track / platform edge | 246 / 93 / 6 | 245 / 93 / 6 | 245 / 93 / 6 | 245 / 93 / 6 |
| new holes in the floor | - | 44, 11.6 m2 | 26, 4.6 m2 | 26, 4.6 m2 |
| holes closed | - | 51, 29.7 m2 | 53, 30.1 m2 | 53, 30.1 m2 |

With patch 1 alone steps are one worse than the 139 to be kept. Meshes changed in 81 tiles (71 by patch 1). Photo mesh: footpaths nearer over 419 m2, further over 89. Flights over 0.5 m of cliff along the line 30 -> 4, joined paths 51 -> 12, no new ones. Tests: 29 files, 1,097 run, all OK, and one more test added after that and run alone.

## What was changed

1. A flight that bends over 40 degrees is level round the bend and each arm is its own floor. Arms 1.4 to 3.0 m apart are whole in made-up towns.
2. A flight gives way to a path beside it, to half way, where the ground is that path's own; it keeps 1 m.
3. A way that joins a flight half way up belongs to its net; so does what goes on from a footway on a bridge.
4. Steps over a wall that go on from a flight end as flights do.
5. Patch 2: below ground the corner between stairs and a passage is floor.

## Tried and dropped

- Looser paths beside a wall, for the pit in 55_57: put stairs in 54_58 up to 9 m out. **The pit (50.072092, 14.418383) is not repaired**: stairs w83145744 end at 202.3, photo mesh 205.6, over 4.75 m of their length.
- Survey before LiDAR on joined paths: 1,281 half-metres lie over 0.3 m off a survey line that is within 2 m and 1 m in height. The rule brought that to 449, but by the photo mesh paths were a median 0.09 m off before and 0.36 m after (nearer before at 209 stations, after at 47). Of 282 passed-over stations the mesh sides with the survey at 4, and at none nearer than 1.5 m. That line is mostly another level's. No cure is offered.

## The checker is wrong

- 53_61 w250682926 (50.081225, 14.410040): stairs to a footbridge. Station 11 to 29 m: drawn 189.3 to 196.4, photo mesh 190.6 to 196.5, checker 188.7 to 190.4, which is the ground below. 52 steps are mapped, about 8 m.
- 54_58 w168680251 (50.074747, 14.413692): drawn 188.8 to 195.4, photo mesh 189.3 to 195.9 (up to 2.5 m over the drawn stairs in the middle), checker 187.3 to 188.5.
- Not proven: 61_64 w1317027996 (the mesh shows only a roof) and 69_78 w1375602529 (no mesh; 28 steps mapped, 2.9 m drawn, checker flat at 231.5).

## Faults the gate names, to fix or accept

| tile | way | lat, lon | size | what one sees; cause |
|---|---|---|---|---|
| 62_65 | track DI/1000144538072/0 | 50.089660, 14.441916 | 376 points | Nothing new: the same points and heights in N. Undrawn viaduct |
| 64_64 | w1258616822 | 50.088155, 14.447952 | 1 point | A steep edge a few cm wide at the foot |
| 80_74 | w26675265 | 50.108527, 14.503884 | 1 point | The same, at the head |
| 52_66 | w308399013, w308399053 | 50.091474, 14.405763 | 2 and 5 points | Edges of up to 0.5 m where stairs and path meet |
| 52_66 | w239794981 | 50.091617, 14.406836 | 0.63 m, 3 points | Step at a joint |
| 52_66 | w308399017 | 50.091432, 14.405787 | 0.54 m | Step beside the flight |
| 52_66 | w1177224811 | 50.092709, 14.407720 | 1.2 m, 4 points | Path 0.6 m wide leaves the stairs half way up; land beside is higher (2.65 m before the repair) |
| 52_66 | w308398985 | 50.091161, 14.405513 | 0.97 m, 13 points | Ledge beside the path |
| 53_61 | w250682926 | 50.081225, 14.410040 | 7.15 m | Checker wrong |
| 54_58 | w168680251 | 50.074747, 14.413692 | 6.88 m | Checker wrong |
| 61_64 | w1317027996 | 50.086897, 14.437097 | 1.93 m | Stairs up to a passage in a building; checker likely wrong |
| 69_78 | w1375602529 | 50.117845, 14.464861 | 2.41 m, 15 points | Stairs up from the subway; edge at the end |
| 61_62 | w1170982750, w1170982751 | 50.082947, 14.440123 | 1.06, 1.09 m | Stairs end 0.9 m over the ground at a colonnade: only the 12 mapped steps say how high |
| 59_60 | w29117100 | 50.078860, 14.432756 | 0.4 m, 4 points | Ledge at a joint |
| 59_60 | w1350786540 | 50.078748, 14.432556 | 1.08 m headroom | Side of the next flight |
| 54_54 | w927611491 | 50.064619, 14.415377 | 1.19 m headroom, 2 points | Ground beside the stairs |
| 61_64 | w30761380 | 50.086017, 14.439087 | 5 points | Edge beside a flight under a bridge |
| 65_64 | w919143234 (two places) | 50.087852, 14.453378; 50.087839, 14.453093 | 3 points; 1.02 m | Edge; path off the survey |
| 57_55 | w1485728564 | 50.067510, 14.425747 | 7 points | Edge by stairs that are not drawn (w462183787) |
| 57_36 | w169334933, w37520083 | 50.024966, 14.425188 | 0.4 m headroom; 1.05 m | Stairs on LiDAR, plaza on the survey |
| 77_65 | w836922389 | 50.089187, 14.492795 | 578.0 of 583.3 m | Same gap as in N, with a 1.2 m drop at the foot |

Causes with "edge" were read from height grids at 52_66, 64_64, 80_74 and 87_74 only; for the other edges they are my reading of the numbers.

## Harm the gate does not name

- 87_74 (50.108842, 14.528029): largest hole left, 0.75 m2, beside the end of a path. The other 25 are 0.25 m2 or less (`out/holes-f2.txt`).
- 55_58 (50.073290, 14.417245): stairwell 4.5 m deep; 31 steps are mapped, the photo mesh has flat ground.
- 55_57 w842006280 (50.072236, 14.416961): 1.2 m lower than the photo mesh over 9 m. 55_54 w255297759 (50.064452, 14.415915): 1.1 m higher over 5 m. 58_65 w344865870 (50.089122, 14.428006): foot 2.5 m lower than N.
- 65_65 w27437426 (50.089112, 14.453760): path up to 4.6 m further from the photo mesh over 6 m. Not explained.
- 55_54 w542547559 (50.064158, 14.418233): 2.0 m further over 6.5 m. Not explained.
- Border of 55_54 and 55_55 (50.065758, 14.416378): path w542561047 jumps 0.86 m. The land differs there in the two tiles; the patch as given has it too. 5 of 368 stations seen from two tiles differ by over 0.3 m, all here.
- Places a walker cannot pass on one of three lines: 392 new (112.75 m), 330 opened (128.5 m). Slits narrower than 2 m: 112 places, 88 m2, about as before (113, 90 m2), most of them beside flights that now lie lower than the ground.

## Below ground

42 clusters on such stairs before patch 2, 38 after. About a third were the shoulder against a corner at the foot: repaired or left with a ceiling 2 to 29 cm low. The rest are 1.7 to 5.7 m of height between a flight's two ends (55_59, 58_61, 59_59 to 59_61, 60_62, 65_61): the floors do not fit the mapped steps. I looked at no single cause there, and changed nothing.

## Not done

- 28 open flights still have no known height and are not drawn; 9 of them are in 52_66. No new rule for them.
- 4 of 13 deliberate breaks of the new rules go unnoticed by the tests: the path on from a bridge, the 1 m a flight keeps, whose ground a path beside is on, and the ends of steps that go on from a flight.
- Hidden LiDAR (random heights under decks and roofs) was tested in 6 tiles only: nothing moved by over 0.05 m.
- Imagery. Most worth a look: 55_57 pit, 55_58 stairwell, 53_61, 54_58, 65_65, 61_62.

## All new and grown clusters against N (47)

"was []" is new. For headroom the number is the height left.

```
  grown 77_65 w836922389 foot   50.089187,14.492795 578.0 4 step+missing+clearance+support 578.0 m of 583.3 m delivered | was (578.0, 1)
  new 64_64 w1258616822 foot S 50.088155,14.447952 None 1 support no floor at all | was []
  new 52_66 w308399013 foot   50.091474,14.405763 None 2 support no floor at all | was []
  new 80_74 w26675265 foot S 50.108527,14.503884 None 1 support no floor at all | was []
  grown 53_61 w250682926 foot S 50.081225,14.410041 7.15 38 evidence +7.15 m from the height between its ends | was (-1.97, 2)
  new 54_58 w168680251 foot S 50.074747,14.413692 6.88 34 evidence +6.88 m from the surveyed height | was []
  grown 61_64 w1331109746 foot   50.086842,14.437040 -3.9 25 step+evidence+support -3.90 m in 0.5 m | was (-3.62, 25)
  new 69_78 w1375602529 foot S 50.117845,14.464861 2.41 15 evidence+step+support +2.41 m from the height between its ends | was []
  grown 52_66 w308399038 foot   50.091269,14.406091 -2.38 18 step+clearance+support -2.38 m in 0.5 m | was (2.3, 14)
  grown 60_63 w458092958 foot S 50.083791,14.435556 2.18 4 clearance 2.18 m above the running line, 2.20 m needed | was (0.57, 37)
  grown 54_58 w1543104833 foot S 50.073339,14.414725 2.15 3 clearance 2.15 m above the running line, 2.20 m needed | was (0.48, 24)
  grown 58_62 w27960454 foot S 50.082415,14.426471 2.07 6 clearance 2.07 m above the running line, 2.20 m needed | was (0.47, 28)
  grown 54_56 w335569160 foot S 50.068952,14.414562 2.06 14 step+clearance 2.06 m above the running line, 2.20 m needed | was (1.91, 1)
  new 61_64 w1317027996 foot S 50.086897,14.437097 1.93 7 evidence +1.93 m from the surveyed height | was []
  grown 55_59 w159927915 foot S 50.075385,14.418816 1.92 9 clearance 1.92 m above the running line, 2.20 m needed | was (0.41, 40)
  grown 55_59 w1469614029 foot S 50.075386,14.418798 1.91 14 clearance 1.91 m above the running line, 2.20 m needed | was (0.41, 60)
  grown 52_66 w115742047 foot S 50.091791,14.406635 1.59 75 step+clearance 1.59 m above the running line, 2.20 m needed | was (3.83, 15)
  grown 54_56 w133330964 foot   50.069424,14.414460 1.28 21 step+clearance+support 1.28 m above the running line, 2.20 m needed | was (1.2, 17)
  new 52_66 w1177224811 foot   50.092709,14.407720 1.2 4 step+clearance+support +1.20 m in 0.5 m | was []
  new 54_54 w927611491 foot S 50.064619,14.415377 1.19 2 clearance 1.19 m above the running line, 2.20 m needed | was []
  grown 54_56 w335569156 foot S 50.070183,14.414323 1.17 8 clearance 1.17 m above the running line, 2.20 m needed | was (2.27, 3)
  new 61_62 w1170982751 foot   50.082947,14.440129 1.09 4 evidence+step+support +1.09 m from the surveyed height | was []
  new 59_60 w1350786540 foot S 50.078748,14.432556 1.08 6 clearance 1.08 m above the running line, 2.20 m needed | was []
  new 61_62 w1170982750 foot S 50.082947,14.440123 1.06 3 evidence +1.06 m from the surveyed height | was []
  grown 57_36 w37520083 foot S 50.025019,14.425178 1.05 4 evidence +1.05 m from the surveyed height | was (0.89, 3)
  grown 65_64 w919143234 foot   50.087839,14.453093 -1.02 1 evidence -1.02 m from the surveyed height | was (-0.76, 1)
  new 52_66 w308398985 foot   50.091161,14.405513 0.97 13 evidence+clearance +0.97 m from the surveyed height | was []
  grown 55_57 w83145744 foot S 50.072102,14.418363 0.88 29 clearance 0.88 m above the running line, 2.20 m needed | was (2.93, 7)
  grown 55_55 w1013258244 foot   50.065917,14.416209 -0.75 1 evidence -0.75 m from the surveyed height | was (-0.65, 1)
  grown 55_55 w1013257296 foot S 50.065917,14.416209 -0.75 1 evidence -0.75 m from the surveyed height | was (-0.65, 1)
  grown 65_64 w1257368463 foot   50.087850,14.453095 0.75 42 step+clearance 0.75 m above the running line, 2.20 m needed | was (0.47, 13)
  new 53_57 w778489892 foot S 50.071649,14.410747 -0.73 1 evidence -0.73 m from the surveyed height | was []
  new 54_58 w915944161 foot S 50.072671,14.415025 0.71 2 evidence +0.71 m from the surveyed height | was []
  new 65_61 w421606940 foot S 50.080838,14.452054 0.66 2 evidence+step +0.66 m from the surveyed height | was []
  new 53_57 w1435059484 foot S 50.070860,14.411066 0.65 1 evidence +0.65 m from the surveyed height | was []
  new 52_66 w239794981 foot   50.091621,14.406832 0.63 3 step+support +0.63 m in 0.5 m | was []
  new 63_64 w1482430551 foot   50.086711,14.444589 -0.57 1 step -0.57 m in 0.5 m | was []
  new 52_66 w308399017 foot   50.091432,14.405787 -0.54 2 step+clearance -0.54 m in 0.5 m | was []
  new 52_66 w308398983 foot   50.091404,14.405417 0.44 1 step +0.44 m in 0.5 m | was []
  new 52_66 w308399030 foot S 50.091243,14.406010 -0.41 1 step -0.41 m in 0.5 m | was []
  new 57_55 w159135179 foot S 50.067171,14.425884 0.41 1 step +0.41 m in 0.5 m | was []
  new 59_60 w29117100 foot   50.078860,14.432757 0.4 4 step+clearance 0.40 m above the running line, 2.20 m needed | was []
  new 52_66 w163367302 foot S 50.092717,14.407740 0.39 2 step +0.39 m in 0.5 m | was []
  new 55_54 w255297759 foot S 50.064463,14.416009 0.37 6 step +0.37 m in 0.5 m | was []
  new 52_66 w210028555 foot S 50.091317,14.405426 0.37 1 step +0.37 m in 0.5 m | was []
  new 52_66 w163367300 foot S 50.092653,14.406709 0.37 1 step +0.37 m in 0.5 m | was []
  new 57_55 w159135179 foot S 50.067124,14.425906 0.35 1 step +0.35 m in 0.5 m | was []
```
