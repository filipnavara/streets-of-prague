STEP 4 LANE, land as one sheet: **STOP.**

After the one allowed repair, both variants still miss the wall-end limit (no new floor steeper than 1:1). The variant that cuts along every cover also misses the footpath limit where G and AF agree. No limit was loosened. By the plan, the sheet stops here and the fallback is linked pieces on atoms.

S4 = $S/seams/next/s4

**Deliverables**
- Patch: S4/sheet.patch, sha256 8291c21332a0f27fd60fcadf1e9c7777dc55a6e9939672805f03dd1b8a0f6910. It goes on 58ce584e9 plus the five base patches. It applies with `git -c core.autocrlf=true apply` on a CRLF copy, and all nine files then match mine. It is evidence and reusable code, not something to land.
- The switch is `solve_window(sheet=None | "every" | "surveyed")`. The new code is mainly terrain3/sheet.py. verdict.py is unchanged at 79008 bytes.
- Limits and tiles: S4/limits.json, sha256 0196467b258248463eedecf9dd72f3b3a69a9196c98a39f85cb06d18206a1734, frozen 28 Dec 16:29:50, before the first sheet solve.
- The 12 tiles, from N/tiles.json:
  - station: 59_62, 60_61, 60_62, 61_64
  - open land: 53_60, 57_73
  - steep: 54_78, 55_54, 64_64
  - decks: 54_55, 54_59, 62_64
- 57_73 and 54_78 have no photo mesh, so the mesh limits rest on 10 tiles.
- Pictures: S4/pics/better-1..5.png, worse-1..5.png and streets-60_62.png. I looked at all of these places.

**Final result, G -> sheet, m2 over 1 m off the photo mesh**

| Limit | every (cut along every cover) | surveyed (cut at surveyed outlines) |
|---|---|---|
| Median against T away from walls, under 2 cm | at most 0.001 m, pass | at most 0.001 m, pass |
| Land | 7542.9 -> 7340.3, pass | 7542.9 -> 7338.6, pass |
| Footpath | 254.0 -> 120.0, pass | 283.9 -> 109.6, pass |
| Land where G and AF agree | 7308.4 -> 7290.2, pass | 7308.4 -> 7290.1, pass |
| Footpath where G and AF agree | 44.7 -> 51.2, **FAIL** | 63.1 -> 48.7, pass |
| Within 3 m of deck or roof, land | 105.5 -> 52.8, pass | 105.5 -> 51.1, pass |
| Same, footpath | 59.1 -> 42.9, pass | 89.1 -> 32.5, pass |
| Same where G and AF agree, land / footpath | 54.0 -> 46.7 / 30.7 -> 11.4, pass | 54.0 -> 46.6 / 49.2 -> 8.9, pass |
| New floor steeper than 1:1 at 1246 wall ends | 62 places, **FAIL** | 60 places, **FAIL** |

- G's figures differ between columns because each variant is compared on the cells it shares with G.
- 6158 m2 of G's land total is one tile, 53_60 (6152 m2 with the sheet), so the total says little about the other nine.
- Open land over 1 m off LiDAR falls from 1045 m2 (G) and 1028 m2 (T) to 652 m2 in both variants.
- `surveyed` is the better variant.

**The wall-end failure (surveyed, 60 places)**
- By what LiDAR shows:
  - 31 places (451 m2) are out of sight under a building or deck.
  - 12 (218 m2) are where LiDAR is as steep but the floor is off it.
  - 3 (90 m2) are as steep as LiDAR and within 0.3 m of it.
  - 14 (34 m2) are where LiDAR is not so steep.
- T, measured the same way at the same ends, has 13 places (38 m2), so the base patches alone would not meet this limit either.
- Causes seen in the pictures:
  - Buildings stand between two ground levels with nothing measured under them. The largest are in 55_54: (-3332,637) 140 m2 and (-3315,630) 111 m2.
  - walls.py puts the wall on the low-side line, up to 1 to 3 m before the real step: 54_59 (-3690,1898), 55_54 (-3390,658), 61_64 (-1895,3014).
  - Some walls have gaps longer than 3 m.

**Runs before this one**
- There were three trial rounds, in which tests and pictures showed faults of my own code, before the run I count as the first judged one.
- In that run both variants failed where G and AF agree:
  - every: land 7299.3 -> 7328.4, footpath 62.8 -> 71.1.
  - surveyed: land 7299.3 -> 7318.9, footpath 63.2 -> 70.4.
  - `every` also failed land within 3 m of a cover where they agree, 54.0 -> 57.8.
  - Wall ends: 82 and 79 places.
- The one repair: a cut that ends within 3 m of another without meeting it let the ground leak through. The gap is now cut as a cover's edge, and no wall is claimed there.
- After the repair I found one more fault, in solid.py, which the base has too. A hair inside the end of a street's reach, its height fell towards 0 m, and in 60_62 the sheet drew ground down to 26 m. I fixed it with a test that failed first and ran both variants again. It is not a cover-edge change, and the limit results above are the same before and after it.

**Switch off and tests**
- With the switch off, the final code gives the same bytes as T on six tiles (53_60, 54_59, 59_62, 60_62, 61_64, 64_64).
- Without the weld and grid switches it also equals the base on those six. The base itself differs from plain HEAD on 54_59, 59_62, 60_62 and 61_64, through covers.diff.
- All 21 new tests pass. The first 14 errored on the base; the two for the repair and the one for the height fault failed before their fixes. Four were added without a recorded failing run.
- The whole terrain3 suite ran 935 tests: OK, with 2 expected failures.

**New street and track faults over 0.5 m (checker of 58ce584e9, same in both variants)**

Against G there are 3 new street faults. Against T there are 3 new street faults and no new track fault.
- **54_78 OSM/w315259727 (-3727.4,6482.1), 3.95 m, new.** T has it too, so it comes from the base patches.
- **60_62 around (-2250,2485):** w27125011 3.95 m, w1564019877 3.95 m and w27125013 3.90 m, all grown, and w26579885 2.25 m, new. The upper and lower streets here are one blended surface. The sheet moves the step between them onto or near the surveyed line, and the upper level then lies over the lower street's axis.
- **60_62 around (-2230,2551):** w275409435 5.53 m and w27125011 5.17 m grown, w27125011 0.71 m new. Small atoms inside a cover outline are cut loose and drop towards the street below. The picture shows the hole; the mechanism is my reading, not proven by a test.
- **60_62 w275410729 and five joined ways (-2270.9,2565.8):** the fallback stretch grew from 11.5 to 16.6 m. An atom of 0.3 m2 takes the upper level, which leaves 0.952 m too little room. Against T this also gives w1202577514 a new 0.87 m fault.
- **60_62 w199212244 (3.98 m) and w199212243 (1.14 m)** grew by up to 0.05 m. I did not trace these two.
- **Track:** the gate counts one new fault against G without asking for it by name. It appears to be DI/1000144536271 in 62_64 (-1626.4,3165.8), two points with no floor.
- **Footpath faults over 1 m against G:** regions 22 new and 32 gone (every), 17 new and 36 gone (surveyed); census 3 new and 2 gone in both.

**Time and memory over the 12 tiles**

| | G | T | every | surveyed |
|---|---|---|---|---|
| CPU seconds, run before the height fix | 275 | 282 | 797 | 774 |
| CPU seconds, final run | | | 943 | 922 |
| Triangles | 630,301 | 621,155 | 858,812 | 838,249 |

- That is 2.8 to 3.4 times G. The worst tile, 62_64, is 3.7 to 4.5 times G, which is over the plan's threshold of 3. Other lanes were running, so the times are noisy.
- Peak memory is at most 2.24 times G's: 1638 against 731 MB, in 60_62.

**Metres told, not hidden (solve windows summed, so neighbouring tiles overlap)**

| Metres | every | surveyed |
|---|---|---|
| Wall | 9277 | 9277 |
| Cover edge cut | 30,917 | 25,340 |
| Cover outline where land runs on unseen | 0 | 5439 |
| Lines with nothing seen beside them | 436 | 436 |
| Cuts led on by the repair | 2186 | 2055 |
| Face drawn at a cover | 2381 | 2242 |
| Cover edge with no height | 635 | 632 |

The highest face at a cover is 20.9 m.

**Deck definition (not changed)**

These figures come from N/s2b-covers, for all 161 tiles. No longer counting these as decks would remove their cover outlines and let LiDAR be read there:
- proposed railway: 599 m
- a museum tagged as railway: 211 m
- a proposed way over a covered way: 170 m

Among my tiles it would touch OSM/w36736053 in 62_64 and 61_64.

**What the fallback would take (design and estimate, nothing built)**
- Each atom keeps its own small fit, as today's patches do. Neighbouring atoms are joined by link rows across every line that walls.py does not call a wall. A link lets go when the two sides clearly disagree, so a gap in a wall can no longer smear a step across open ground.
- It needs per-atom grids with rim nodes, the link rows with that release rule, and one common solve over the tile plus 50 m.
- Atoms, walls, cover cuts, sight rules, rim rules, the repair and most tests can be reused from this patch.
- It would not by itself cure walls set 1 to 3 m early, which is a walls.py matter, or buildings standing between two levels, which need a rule for unseen ground. Those two causes should be settled first, or the wall-end limit will probably fail again. Tiny atoms also need a rule for which level they take.
- My estimate for my own time is about 2 to 3 hours with 10 workers, mostly solving and judging.

**Not done**
- No place was compared with Google or IPR imagery beyond our stored photo mesh, so all places stay unverified.
- I did not measure whether neighbouring tiles meet at their edges with the sheet on, and I made no mutation tests.
- The fresh draw was not touched, and nothing was built or deployed.

The worktree is clean at 58ce584e9, my junctions are unlinked, and no process of mine is running.
