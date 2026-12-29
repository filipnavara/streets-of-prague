FINAL CHECK OF THE CAR PARK PATCH (p1d-check)

**Verdict: ready to commit, if the owner accepts the list below by name.** The gate still says FAIL. The car park is cured at both levels. The false wall across the walk and the slot by the bridge are gone. The lane's meshes and gate results reproduce exactly. I found two changes its report does not state properly (7 and 8 in the list). Both need a line in the commit message.

Folder D = $S/seams/next/p1d-check

**Sheet for the phone:** $S/seams/next/p1d-check/pics/car-park-before-after.png. It shows the upper level, the lower level with the walk, and a cut along the walk.

## Checks

| Check | Result |
|---|---|
| Patch on a fresh archive of a43d0caa2 | Applies. `verdict.py` keeps its bytes. |
| Whole suite | 976 tests pass, with the 2 expected failures. |
| Solve | I solved all 163 units, so no sample by seed was needed. None was refused. All 163 meshes equal the lane's K4. 12 units in 11 tiles differ from H. |
| Judge | The 12 changed units were judged again with a43d0caa2's checker. H's records were reused for the rest. |
| Gate, H to new | **FAIL: 33 pass, 4 fail, 3 open.** Line for line the lane's output. |
| 4 m2 allowance beside it | Passes for every class. It covers none of the 4 failures. |
| E1, open under decks | Same area in 60_62 and 60_63. 83_63 closes 0.4 m2. Covered or underground ways with a clear floor under another floor: 1588.0 to 1591.0 m in 60_62 and 289.0 to 337.5 m in 60_63. |
| Tile edges | Only 60_62/60_63 changes: over 1 m from 4.75 to 2.0 m of edge, over 0.3 m from 29.0 to 32.5 m. |

**The branch has moved to 0444232c5, and the patch applies there too.** The whole suite passes there (986 tests, 2 expected failures). 11 of the 12 changed units have the same mesh as on a43d0caa2. 60_62 differs by 0.2 m2. I did not judge or gate that combination, and I did not solve the other 151 units on it.

**Car park against the photo mesh, in the open, median / p95 in metres**

| Part | H | Now |
|---|---|---|
| Lower level near the wall | 1.08 / 2.23 | 0.03 / 0.28 |
| Lower level, all | 0.77 / 2.17 | 0.05 / 0.56 |
| Upper level | 0.14 / 3.40 | 0.12 / 0.26 |
| Slab along the wall | 2.92 / 3.82 | 0.26 / 0.37 |

**Walk w37712709:** it was bent from 206.8 up to 208.5 m, with no roof over most of it. Now it lies at 205.5 to 206.0 m, with 4.1 to 5.1 m clear under the roof and at least 3 m of clear width.

## What the gate does not ask for

I wrote two scans of my own: one for pits, slots, fins and lost floor, and one that follows every mapped way. As a control I ran them on the old patch, and they found both known faults there. On the new patch they show:

- **Faces across ways:** no way that the game draws is blocked on its line.
  - Four mapped ways in 60_63 now end at an 8.8 m face: w1303211321, w431095553, w517725540 and w431095236. The solver leaves them undrawn in both runs ("more than a storey down"). H had an open pit there. The photo mesh has the top at 211.4 m, as the patch does.
  - In 57_55 a new face stands 1 m beside footway w311079375 (50.067882, 14.425775).
- **Pits and slots:** one new false-looking pit, in 94_40 (item 8). Narrow slots about 8.8 m deep remain beside the station building, about 4 m2 in 60_63 and 2.7 m2 in 60_62. They are what is left of larger holes in H.
- **Lost floor:** the lane says 1 m2 is filled at 208.5 m. **It is about 25 m2 of lower floor, under a mound of about 32 m2** (item 7).

## The list to accept

Pictures are in D/pics. The first six items are the names the gate asks for.

| # | What | Place | Before → now | Real fault? | Picture |
|---|---|---|---|---|---|
| 1 | Street w1393474695, 60_63: bridge deck not drawn | 50.084107, 14.435044 | drop 3.05 → 3.40 m | Yes, old. The ground below is nearer its true height now. | 1 |
| 2 | Street w199212244, 60_62: hole in the deck beside it | 50.082820, 14.434251 | 3.92 → 3.94 m | Yes, old | 2 |
| 3 | Indoor way w717152303, 60_62: ends at an edge | 50.083237, 14.433597 | 7.86 → 8.75 m | Mostly not: an indoor way that is not drawn | 3 |
| 4 | Walk w37712709, 60_63 | 50.084106, 14.434524 | 2.72 → 5.29 m | No. The map joins it to a path on the roof above. | 4 |
| 5 | Steps w37712710, 60_63: lip at the foot | 50.084194, 14.434214 | new, 0.4 m | Yes, small | 5 |
| 6 | Footway w1471694688, 60_63: the same lip | 50.084201, 14.434220 | new, 0.4 m | Yes, small | 5 |
| 7 | **Not asked by the gate.** Mound in the deck hole beside footway w431095424, 60_62 | 50.082818, 14.434140 | top 206.0 → about 208.1 m; the photo mesh has 210.5 m | Yes. The hole is shallower, but lower floor is filled. The walk's own line stays free; the mound's face starts about 1 m to its side. | 2 |
| 8 | **Not asked by the gate.** Terrace in 94_40, a sunken patch with upright sides | 50.034067, 14.555157 | 21 m2 lower by over 0.5 m, 3.6 m2 by over 1 m | Unknown. It follows the survey's own heights (267.0 to 268.0 m); LiDAR has up to 269.0 m. No photo mesh there. | 8 |
| 9 | Land in 55_59: the census land failure and most of the regions one | 50.075445, 14.416483 and 50.075369, 14.416501 | 3.7 m2, 0.12 m lower | Yes, very small | 6 |
| 10 | Passage w1335929231, 60_62: a step at each end | 50.083002, 14.433536 and 50.083025, 14.433458 | about 3 → 1.5 m | Yes, old and smaller | 7 |

**Item 7 has the same cause as the false wall.** Two corners of that paving, filed on both levels, stand at 207.94 and 208.72 m among neighbours at about 210.5 m. The new rule lets them through because stairs could climb the difference over 7 m. Without the two points the roof there comes out at 209.7 m. The old patch had the same mound, and the last check missed it.

Items 9 and 10 do not need a name for the gate. They are here so that nothing is hidden.

**For the commit message:**
- Replace "1 m2 is filled at 208.5 m where the photo mesh has 210.5 m" with item 7's figures.
- Add 94_40.

## Mutants: 8 of my own, 7 caught

They ran on the raised, roofdeck and stages tests. The control has one error, only because my mutant folders lack a file that one stages test reads.

**The survivor, V2:** under a street, the lower floor reaches only as far as the street's own width. The whole suite passes with it. In the 12 changed units it alters one mesh, 60_63, and moves no top floor there by over 1 m. It is a small gap in the tests, not a reason to wait.

## Not done

- No Google Maps, no Street View and no picture in the game, so every place stays unverified. The photo mesh shows only top surfaces. It says nothing of the floors under a roof.
- No fresh-draw tile, no city build, no deployment.

The worktree was only read. My junctions are unlinked and none of my processes is running. Outputs are in D/out (`gate-H-F.txt`, `scan.txt`, `follow.txt`, `mound.txt`, `moundcause.txt`, `w94.txt`, `mutants.txt`, `park.txt`, `e1.txt`). The solves are in $BIG/p1d-check/runs (F is the check, M the newer branch, V2 the mutant).
