SOURCE TRIAL: should LiDAR win over a contradicting survey line on open streets?

**Recommendation: none of the three variants.** All three fail the gate against H. The best one cuts street clusters from 269 to 256, but makes 31 new street clusters and 20 new footpath ones. It also moves about 800 m of street by more than 0.35 m, against the 22 December decision that the survey wins. The clusters are told mainly because the checker cannot tie the survey line to the street, so I would look at that first (end of part 1).

Nothing was changed in the worktree, and nothing was committed or deployed.

## 1. Why the 58 clusters are still told

**Which lines the solver reads there**, by the majority of each cluster's fault points:

| Lines read | Clusters |
|---|---|
| Only lines the survey verdict keeps in scope, in the open | 46 |
| In scope, but inside the structure mask (60_62 w275236831) | 1 |
| Both in-scope and set-aside lines (62_91 w133261400, 63_62 w4629602) | 2 |
| Only set-aside lines, "its carriageway's two edges disagree" (62_60 w388709933, 63_64 w169569369) | 2 |
| Covered lines (69_78 w366863589, 76_71 w142956209) | 2 |
| Mostly no survey line within 5 m (68_76, 75_78 twice, 54_55, 61_63) | 5 |

**Why "either height passes" does not help.** That rule only works where the checker has tied a survey edge to the street point. In 49 of the 58 it has not, so it judges by LiDAR alone. The main reasons:
- 20 clusters: the edge is over 2 m to the side and has no partner across the street.
- 17 clusters: no edge lies abreast of the point (the line ends more than 1.5 m short).
- 11 clusters: the point is in no surveyed road area.

**Who is right by the written rules** (docs/terrain-v3-city.md, line 26: the survey wins on open, steady ground whatever the offset):
- The solver is right to read the in-scope lines, in about 47 to 49 clusters.
- The checker is right to leave out the set-aside lines, in 2 to 4 clusters. The solver reads them because it ignores the verdict's set-aside states.
- The covered lines are outside this question.
- The solver also already breaks the rule the other way: in the open it drops edges more than about 0.4 m from LiDAR, with an allowance for distance from the axis.

**Suggestion, not built or tested:** let the checker treat a street as disputed when an in-scope survey edge the solver reads is there, even if the checker cannot tie it to the point.

## 2. The variants

(a) LiDAR wins where it is steady and over 0.35 m from the survey. (b) It also needs more of the survey's other records beside it to side with LiDAR. (c) As (b), or the contradicted record is a lone one.

I tried two forms:
- **Form 1** drops the losing edge from the street's fit only.
- **Form 2** compares LiDAR at the edge's own place, puts LiDAR's height there, and also stops the land beside the street from reading the edge. I made it after seeing form 1's results.

**Switch off:** all 163 units solve to the same mesh digest as H. I re-ran this on the final code.

| | H | a, form 1 | b, form 1 | c, form 1 | a, form 2 | b, form 2 | c, form 2 |
|---|---|---|---|---|---|---|---|
| Street clusters | 269 | 256 | 267 | 259 | 275 | 276 | 267 |
| Footpath clusters | 860 | 877 | 867 | 867 | 879 | 867 | 868 |
| Street cured / made | | 44 / 31 | 10 / 8 | 25 / 15 | 38 / 44 | 8 / 15 | 25 / 23 |
| Footpath cured / made | | 3 / 20 | 0 / 7 | 1 / 8 | 3 / 22 | 1 / 8 | 2 / 10 |
| Of the 58, cured at the worst point | | 31 | 5 | 17 | 30 | 5 | 18 |
| Street moved over 0.1 m (m) | | 3,808 | 1,002 | 2,035 | 4,899 | 1,136 | 2,501 |
| Street moved over 0.35 m (m) | | 774 | 203 | 366 | 891 | 219 | 463 |
| Region streets nearer / further by photo mesh (m2) | | 10,093 / 670 | 1,572 / 364 | 5,534 / 398 | 13,523 / 592 | 2,052 / 187 | 6,932 / 576 |
| Gate against H | | fail | fail | fail | fail | fail | fail |
| Clusters to fix or accept by name | | 20 | 10 | 17 | 23 | 11 | 19 |
| Places over 0.5 m worse by photo mesh | | 12 | 0 | 7 | 16 | 1 | 11 |

Track (94) and platform edge (6) clusters are the same everywhere, and no tile was refused.

**The photo mesh is not an independent judge here.** It dates from 2023, as LiDAR does. It never sided with the survey at an edge that gave way, so neither can show later rebuilding. In variant (a), 93 of the 731 edges that give way were changed in 2024 or later.

**Many made clusters are small.** In (a) form 2, 41 of the 43 made street clusters that fail on height are 0.40 m or less off. At the worst point the photo mesh is nearer the new floor in 18, nearer the old in 1, even in 3 and silent in 21. So many may be the checker's fault rather than the floor's, but I did not prove that case by case.

**New steps:**
- Along the streets, my profile test finds none in any variant. That test does not look across the street.
- There is a real defect across it at 58_60 (-2590, 2065), in (a) and (c). The service road rises to LiDAR and leaves saw-tooth wedges along its boundary with the primary road: 42 m2, 0.10 m off before and 1.12 m off after in (a) form 2 (picture 3).

**The 12 spots:**

| Spot | Result |
|---|---|
| 1, 2, 3, 10 | Already at LiDAR's height in H; no real change |
| 4 | Moves to LiDAR in every variant (271.36 to about 271.84) |
| **5** | **Survey kept in every variant (226.91)** |
| 6 | Survey kept in every variant (196.39) |
| 7 | Already near LiDAR; moves about 0.1 m closer |
| 8 | Survey kept, except (a) form 2, which goes from 217.09 to 216.85 |
| **9** | **Survey kept in every variant (191.42)** |
| 11 | (a) goes to LiDAR; (b) and (c) go part of the way |
| 12 | (a) goes to LiDAR; (b) and (c) stay at the survey |

**Jiráskův most does not move.** In tile 54_59 the largest change on its bridge ways and approaches is 0.0 m in (a) and (c), in both forms. In (b) nothing gives way in that tile, so it was not solved again and stays as in H.

## If the owner still wants a variant

Form 1 of (a) gives the most for streets. It would first need the wedge defect fixed, its 20 named clusters settled, and a new decision replacing the one of 22 December.

## Not done
- No place was checked in Google Maps, Street View or 3D, so every location is unverified.
- The test suite was not run on the trial code, and the fresh draw was not touched.
- N/s1e/REPORT.md does not exist; I used the spot and date files in N/s1e/out instead.
- The complete patch covers form 2. For form 1 only its main file, `yields-first.py`, was kept.

All junctions in my code copy are unlinked, and none of my solver or judging processes is running.

## Files
All under $S/seams/next/source-trial:
- $S/seams/next/source-trial/patches/source-trial-second-form.patch
- $S/seams/next/source-trial/patches/yields-first.py
- $S/seams/next/source-trial/out (form 2 and told.txt for part 1; form 1 is in the subfolder `first`)
- Runs: $BIG/source-trial/runs (form 1) and $BIG/source-trial/runs2 (form 2)

Six before/after pictures, all of (a) form 2:
- $S/seams/next/source-trial/pics/1-cured-62_59.png (a street that rises to LiDAR)
- $S/seams/next/source-trial/pics/2-worse-60_63.png (a made cluster, 0.66 m under the surveyed height, though on the photo mesh)
- $S/seams/next/source-trial/pics/3-worst-58_60.png (the wedges)
- $S/seams/next/source-trial/pics/4-spot-4-57_36.png
- $S/seams/next/source-trial/pics/5-spot-9-58_65.png
- $S/seams/next/source-trial/pics/6-jiraskuv-most-54_59.png
