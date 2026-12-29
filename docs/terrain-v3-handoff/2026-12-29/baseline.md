# Baseline of 29 December 2026

The 161 tuning tiles (163 units) solved twice and judged by one checker (`b10032cf02d6-either`), none refused:

- **B**, the branch at 9390fbc7c, whose solver is that of b758dd1aa.
- **N**, the same with the five solver commits 7985c24ab to dab490ef6. **N is the new baseline**; the tests changed after it (dbe93c04a), the solver didn't.

**H** is the baseline before, a43d0caa2. Every place is unverified: no Google Maps or Street View was opened.

## Counts, each tile once

| | H | B | N | N per km |
|---|---|---|---|---|
| Track clusters | 94 | 94 | 93 | 1.05 |
| Street clusters | 269 | 267 | 246 | 1.30 |
| Footpath clusters | 860 | 860 | 855 | 3.43 |
| Platform edge clusters | 6 | 6 | 6 | |
| Tiles with no fault | 34 | 34 | 36 | |
| Tiles with no street or track cluster | 64 | 64 | 68 | |

Most street clusters: 60_62 (20) and 60_63 (19). Most track clusters: 87_73 (25).

## What is left on streets and tracks: 339 clusters

Sorted by a rule from the reports, the kept meshes and the solver's readings, not read one by one.
"Photo mesh" says which of the two heights it backs, in the region tiles where it can tell.

| Kind | Cause | H | N | Photo mesh, N |
|---|---|---|---|---|
| street | Solver and checker go by different heights | 78 | 81 | floor 23, checker 18 |
| street | The solver is off its own readings, which agree better with the checker | 96 | 74 | checker 31, floor 5 |
| track | Solver and checker go by different heights | 43 | 43 | floor 16, checker 0 |
| street | A wall, kerb or land stands in the way | 25 | 28 | |
| track | A wheel stands on land or on another floor | 14 | 14 | |
| track | Label "fallback" | 13 | 13 | |
| street | A wheel stands on land or on another floor | 12 | 12 | |
| street | Another street, track or level just over the floor | 15 | 12 | |
| street | Too little room under what is above | 13 | 10 | |
| | The other groups, 8 or fewer each | 54 | 52 | |

## The photo mesh (B to N)

| | R1 | R2 | Bar |
|---|---|---|---|
| Open streets, bias | -0.010 m | -0.018 to -0.017 m | 0.10 m |
| Open streets, median | 0.041 m | 0.038 to 0.037 m | 0.15 m |
| Open streets, p95 | 0.297 m | 0.184 to 0.186 m | 0.5 m |
| Decks over 0.5 m off, share of area | 6.3 % | 18.7 to 18.9 % | 5 % of the length |

Area that moved, nearer / further: streets 850 / 620 m², footpaths 221 / 32 m², land 178 / 79 m², decks 68 / 123 m².
The car park of 60_63: the lower level's median error goes from 0.77 to 0.04 m, the upper level's p95 from 3.40 to 0.26 m.

## The gate, B to N: FAIL (31 pass, 4 fail, 5 open)

Everything it asks for by name was known from the patches' own gates:

- **Accepted by the owner on 29 December:** the 18 street faults over its limits (17 of them the heights patch's) and
  the car park's footpath faults. The lists are in `../2026-12-28/reports/heights-check.md` and `car-park-check.md`.
- **Told to the owner afterwards, not on those lists:** 21 street faults that grew by at most 0.05 m, two footpath
  faults that grew (w429857216 in 58_65, w1530757207 in 55_58), and two places on one street in 55_58
  that are further from the photo mesh (8.1 m², 0.18 to 0.90 m off; 4.5 m², 0.49 to 1.21 m). All come from the heights patch.
- **The fourth failure:** land in the census tiles, 1 m² nearer and 4 m² further, from the car park patch.

## Do the patches disturb each other?

No sign of it. At every extra place the scans for pits, slots and lost floors found, the floor is the same as with the heights
patch alone. No mapped way is blocked that the car park patch alone did not block. With all LiDAR under covers changed
at random, six tiles keep their mesh to the byte. Three reviewers read the merge and found no fault of it.

## Not done

- The gradient figures (17 to 122 m of sharp change) are those of the heights patch alone; they were not measured on N.
- The scans ran on 14 tiles, where the car park and station patches change something.
