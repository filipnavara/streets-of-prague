LANE A, cover-lidar: report

**RESULT**
- The only LiDAR the solver of a43d0caa2 reads under cover is in O2's roof strip, the 2 m each side of a street on a roof. That strip was left open to every reader, not only to the street on it.
- The repair closes it to everyone but that street. I changed 6,760,365 LiDAR cells under cover at random, everything except the O2 streets' own roofs. All 163 units (161 tuning tiles) then gave the same mesh to the byte.
- With the real LiDAR, the repair moves 0 m2 of floor by even 1 mm. The bad reads were an exposure, not a visible fault today.
- **One condition is not met in the strict sense.** If the allowed roofs' own LiDAR is changed, floors joined to those streets move too, including some lower floors. That is for the owner (item 1 under "For the owner").
- The gate says OPEN, not PASS: 34 pass, 0 fail, 1 open, 11 told. The open item is that census/79_67 has no photo mesh to judge by.

**PATCH**
- File: $S/seams/next/cover-lidar/cover-lidar.patch
- sha256: 791559fef282403e670245ba47969d5610bb4ab02e1746305b328ee1bfda5cb2
- It applies cleanly to a43d0caa2. `apply --check` also passes on the worktree, which has since moved to aad4be932. All my solves and tests are on a43d0caa2, none on the newer commits.
- It touches terrain3/corridors.py, plan.py and evidence.py, test_terrain3_build.py and test_terrain3_covers.py, and adds test_terrain3_roofs.py. verdict.py is unchanged (md5 e6d211d7d23c67284b30a27aa10cdde4).

## 1. What reads LiDAR under cover (instrumented, all 161 tiles)
Every instrumented solve gave the baseline's mesh. Cells under cover: 6,531,568 in surveyed buildings, 242,776 under decks, 104,453 under roofs. These overlap.

- **Decks, canopies and buildings away from the strip:** nothing read there reaches a mesh. Changing all of them at random left all 163 meshes the same to the byte, before the repair as well.
- **O2 strip:** 5,510 cells in five tiles: 60_62 (1,886), 60_63 (1,522), 79_67 (1,218), 59_62 (604), 59_63 (280).
- **Why the reads go deep:** a hidden cell takes the height of the nearest unhidden cell. The open strip therefore supplied roof heights to cells up to 58.6 m inside the building.

"Lawful" below means the roof street's own corridor reading its own strip. All these points are in surveyed buildings; most are also under a survey surface above ground, none under a canopy.

| Reader | Points under cover | Lawful under O2 | Deepest, m | Tiles |
|---|---|---|---|---|
| Faces, spread | 58,052 | 0 | 58.6 | 60_62, 60_63, 79_67 |
| cutting | 17,900 | 0 | 58.6 | 59_62, 60_62, 60_63 |
| ground.smeared, spread | 8,666 | 0 | 58.6 | 60_62, 60_63, 79_67 |
| ground._fit, spread | 8,666 | 0 | 58.6 | same three |
| ground._fit, heights | 7,733 | 0 | 58.6 | same three |
| classify | 3,460 | 1,400 | 58.1 | all five |
| observe, heights | 2,291 | 1,400 | 58.1 | all five |
| observe, spread | 1,674 | 1,674 | 58.6 | all five |
| trace, spread | 1,616 | 1,616 | 58.6 | all five |
| hidden, spread | 1,415 | 1,415 | 58.6 | all five |
| below_deck, spread | 1,312 | 0 | 58.6 | 60_62, 60_63 |
| level_in | 1,306 | 0 | 49.7 | 60_62, 60_63 |
| below_deck, heights | 1,256 | 0 | 53.7 | 60_62, 60_63 |
| smeared, other | 362 | 0 | 50.2 | 60_62, 60_63, 79_67 |
| trace, heights | 188 | 188 | 53.2 | 59_62, 60_62, 60_63 |
| lows and even, together | 144 | 0 | 5.1 | 60_62, 60_63 |
| open_floor | 6 | 0 | 43.4 | 60_62, 60_63 |

landings, misread, unsurveyed, unclear, comes_down and the Faces heights read 0 points under cover.

**Which reads move floors.** I changed the LiDAR for one reader at a time in the five tiles. Figures are m2 of floor moved over 1 cm.

| Tile | Lawful reads | All other reads | Which of the others |
|---|---|---|---|
| 60_62 | 7,472 | 803 | level_in 803; below_deck heights 286 |
| 60_63 | 5,124 | 655 | level_in 454; below_deck heights 315; hidden, spread 250 |
| 79_67 | 604 | 0 | |
| 59_62, 59_63 | 0 | 0 | |

- Every other reader moved nothing. Most of its points are thrown away later by a mask.
- So most of s4-check's 7,618 m2 in 60_62 is the lawful O2 read, plus about 800 m2 of unlawful reads.

**Tunnels.** I found no LiDAR read inside a tunnel or covered way that is still dark. 645 corridor stations within 2 m of such a way are read:
- 473 are at or past its mouth.
- 172 are on ways mapped below ground that `lows` shows to be open.

## 2. What rule O2 covers
- **Text:** the docstrings of `unread` and `Cover` in corridors.py, docs/terrain-v3-city.md lines 683, 684 and 698, and three tests. A street mapped at layer 1 or more, not a bridge and not under cover, reads its own LiDAR within 2 m of its way over a survey building.
- **Covered:** that street's own corridor, because LiDAR there sees the roof's top it runs on.
- **Not covered:** any other reader, such as land, another street or a floor below. `unread` nevertheless opened the strip to all of them.

**Is the roof height true?** I compared LiDAR, the solved street and the photo mesh along these streets (metres inside each tile).
- 60_62: 411 m of Wilsonova and its service ways. 60_63: 95 m. In 59_62 and 59_63 the strip lies outside the tile itself.
- LiDAR is within 0.05 m of the photo mesh by median on each way, mostly 0.02 m.
- LiDAR is within 0.02 m of the solved street on most ways. The worst is w27124956, 0.18 m over 16 m.
- 79_67: 81 m of w1024570900, w1024570901 and w1024570902, within 0.01 m of the solved street. There is no photo mesh there.

## 3. The repair
- `unread` hides the strip like any other roof.
- `Cover.read` gives a roof street its own roof, from that strip's cells alone, minus any canopy or mapped deck over it.
- `Lidar` no longer lets a hidden cell show whether data exists there, or fill holes with roof heights.
- `classify` and `observe` use `Cover.read`. `level_in` drops hidden points.
- There is no place-specific code and no changed limit.

## 4. Checks
- **Tests that fail first:** 14 new tests. On a43d0caa2, 5 fail and 2 error; the 2 errors are only because the new function `tops` does not exist there. On the repair all 14 pass.
- **Existing tests changed:** two asserted that the strip is open to everyone. I rewrote them to assert that only the roof street reads it. Please review that.
- **Mutants:** 18 made, all caught. The first run missed 2 (numbers 03 and 16); I added tests and both are now caught.
- **Suite:** all test_terrain3* files pass on the repair, with 2 expected failures.
- **Solves:** all 163 units. Three mesh digests changed (79_67, 59_62, 60_63); in each, 0.0 m2 moved over 1 mm.
- **Shuffle, all cover but the O2 roofs:** 163 of 163 the same to the byte, with 1 cell in 20 also made a hole. A second seed on the five O2 tiles gave the same.
- **Reader by reader on the repair:** reads outside O2 in the five tiles went to 0 points.

**Gate against the baseline**
- New, grown or gone faults: none. Items to name: 0.
- Clusters: track 94 to 94, street 269 to 269, footpath 860 to 860.
- Open land over 1 m off LiDAR: 4,060 to 4,060 m2. Fallback: 931.6 to 931.6 m.
- OPEN: census/79_67, no photo mesh. Its floors moved 0 m2.
- TOLD as "moved": census/79_67, OSM/w907495320, clearance at 2572.2,3885.3. Both reports show it at the same place with the same value (0.25 m where 4.20 m is needed).

## 5. For the owner (I decided none of these)
**1. Floors joined to an O2 street follow its roof LiDAR.** m2 moved over 1 cm on the repaired solver when only the roofs' own LiDAR is changed:

| Tile | Change | On the strip | Elsewhere over buildings | Off buildings | Lower floors |
|---|---|---|---|---|---|
| 60_62 | random, 3 to 9 m | 1,166 | 5,952 | 228 | 238 |
| 60_62 | +1.0 m | 1,560 | 6,748 | 1,861 | 333 |
| 60_63 | random | 307 | 1,798 | 2,987 | 567 |
| 60_63 | +1.0 m | 319 | 1,497 | 2,593 | 370 |
| 79_67 | random or +1.0 m | 278 | 327 | 0 | 0 |

- The lower floors include land/35, w275409436, w1393474697, w133626208 and 116 m2 of walk/subway.
- No lower floor reads the roof itself. They move because the solver ties floors together. I did not trace which tie (shared junctions or headroom) moves each one.
- Question: may a roof's LiDAR influence a floor under it through those ties?

**2. O2 over survey surfaces above ground.** Line 698 of the docs says no LiDAR is read on level > 0 surfaces except by O2 streets in buildings; the code exempts O2 streets from both. About 85 m of these streets lie where the survey surface stays a deck (40 m in 60_62, 45 m in 60_63). I kept today's behaviour.

**3. Reads just outside the cover that no rule forbids.** I left these as they are. I shuffled them only in 60_62, 61_63, 62_65, 62_64, 64_65, 55_55, 53_55 and 52_66.

| Where | Cells, all tiles | m2 moved over 1 cm |
|---|---|---|
| Within 1.5 m round a surveyed deck | 11,100 in 41 tiles | 60_62 3,621; 62_64 2,979; 62_65 1,481; 61_63 1,268; 53_55 690; 55_55 80 |
| Slots under 8 m wide between decks | 473 in 20 tiles | 60_62 620; 62_65 145; 61_63 129; 62_64 112 |
| Ways at layer 1 or more with no bridge tag and nothing surveyed under them | 4,139 in 12 tiles | 64_65 3,648 (w27855756); 55_55 2,000; 52_66 1,117; 60_62 936; 53_55 810 |

- By the records the first two are open to the sky, but LiDAR there may be on the deck's edge.
- In the third, LiDAR may be on a deck the survey lacks.

## 6. Not done
- No place was checked against Google Maps, Street View or 3D imagery. Every location above is unverified.
- N/s4/REPORT.md and N/s4-check/REPORT.md did not exist whenever I looked, so I used s4-check's logs and tools.
- I did not run the 4 m2 allowance, because no floor moved.
- I made no pictures, no city build and no deployment, and did not touch the fresh draw.
- docs/terrain-v3-city.md is not updated. Line 698 needs a sentence saying that only the roof's own street reads it.
- For a few minutes early on, overlapping runs may have reached 7 workers instead of 6.
- I wrote nothing in the worktree or in other lanes' folders. My junctions are unlinked and none of my processes is running.

Logs and results are in $S/seams/next/cover-lidar (out, logs, tools). Solves are in $BIG/cover-lidar/runs.
