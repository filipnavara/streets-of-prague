BASELINE is done. Report: $S/seams/next/base/REPORT.md. Tile by tile json: $S/seams/next/base/out/baseline.json. Runs: $BIG/base/runs/H (with U's new reports beside it).

**Setup**
- Commit a43d0caa2 was archived, and all 163 units of the 161 tiles were solved with none refused.
- H and U were both judged with its checker, setting "either" (name b10032cf02d6-either).
- Every place is unverified: no Google Maps or Street View was opened.

**Gate U to H**
- **Names:** the gate asks for exactly the two expected names, OSM/w537653024 in 68_76 and OSM/w851815920 in 62_65. Nothing else is new.
- **Verdict as written:** FAIL, with 33 pass, 3 fail, 4 open.
- **With the 4 m2 allowance:** all six area items pass, including regions land at +0.1 m2.
- **Still failing, neither named nor covered by the allowance:** regions footpath is 3 m2 nearer the photo mesh and 5 m2 further. The weld alone had the same figures.
- **Open:** 84 of 87 census tiles cannot be judged by the photo mesh. Two census area items also stay open because there is nothing to judge.
- **Traced:** three footpath faults grew by 1 to 2 cm, and the gate asks no name for them (w30124114 in 55_59, w1443350620 in 36_68, w698001343 in 55_54). I solved the five tiles concerned again without the weld and got U's meshes exactly, so these three and the two names come from the weld alone.

**New baseline, each tile once (U to H)**

| | U | H |
|---|---|---|
| track clusters | 94 | 94 |
| street clusters | 272 | 269 |
| footpath clusters | 864 | 860 |
| platform edge clusters | 6 | 6 |
| disputed street at the survey's height / at LiDAR's / at neither (m) | 1,964.0 / 681.5 / 45.0 | the same |
| holes of 1 to 3 points (by unit) | 12 | 6 |

Per km, H has 1.06 track, 1.42 street and 3.45 footpath clusters. 34 tiles are clean, and 64 have no street or track cluster.

**What stands between H and the bar**

The bar is 0 unexplained street and track clusters and at most 1 footpath cluster per km. H has 363 street and track clusters. A rule sorted them from the reports, the kept meshes and the solver's own readings. I did not read them one by one or confirm any cause by a changed solve.

| # | Class | Cause | Clusters |
|---|---|---|---|
| 1 | street | The solver's height is off its own readings, which agree better with the checker. The photo mesh backs the checker in 37 of 52 region clusters and the floor in 5. | 96 |
| 2 | street | Solver and checker go by different heights. The photo mesh backs the floor in 22 and the checker in 16 of 42. | 78 |
| 3 | track | Solver and checker go by different heights. The photo mesh backs the floor in all 16 region clusters. | 43 |
| 4 | street | A wall, kerb or land stands in the way. | 25 |
| 5 | street | Another street, track or level lies just over the floor. | 15 |
| 6 | track | A wheel stands on land or on another floor. | 14 |
| 7 | street | Too little room under what is above. | 13 |
| 8 | track | Label "fallback". | 13 |
| 9 | street | A wheel stands on land or on another floor. | 12 |
| 10 | street | Two groups tie: label "fallback", and no reading of the solver's own within 5 m. | 8 each |

- The other 38 clusters are in groups of 5 or fewer.
- Groups 1 to 3 are 60 % of the total, and they are about height, not walls or land.
- 95 of the 174 clusters in groups 1 and 2 are at most 0.5 m off at their worst point. The street limit is 0.35 m.
- One place holds 22 of the 94 track clusters: the tram tracks in 87_73 near (4600, 5400). The survey gives those axes no height, and there is no photo mesh there.
- Footpaths need at least 611 of their 860 clusters gone. I did not sort them by cause.
- Decks are over 0.5 m off the photo mesh on 6.3 % of their area in R1 and 18.7 % in R2. The bar allows 5 % of the length.

**Not done**
- I did not run the test suite, make pictures, or solve the weld without the covers.

**State left**
- At most 10 workers ran at once, plus their parent process, and none of my processes is left.
- The worktree is unchanged. The junctions of base/code/H are unlinked, so link them again before using that tree.
