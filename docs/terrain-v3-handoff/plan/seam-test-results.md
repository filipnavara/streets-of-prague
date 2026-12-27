# Seam test on real tile edges, 27 December 2026 (HEAD f1d9c829a)

Each tile solved alone, 300 m margin, output = the tile; floors read 1 mm either side of the edge every 0.25 m (1,000 stations).
Records read once per pair for both sides; no survey verdict input; places not checked against imagery. Checkout unchanged.

| Edge | Variant | over 5 mm | over 5 cm | max | Faces wall/join differs within 5.5 m |
| --- | --- | --- | --- | --- | --- |
| 59_62 / 60_62 | today | 83 | 29 | 1.191 m | 35.25 m |
| | one Faces shared by both | 45 | 0 | 0.022 m | - |
| | line 114 without the share condition | 45 | 0 | 0.027 m | 21.5 m |
| 60_62 / 61_62 | today | 162 | 34 | 0.068 m (subway) | 0 |
| | shared Faces | 162 | 34 | 0.068 m | - |
| 61_62 / 62_62 | today | 493 | 198 | 0.342 m | 76.75 m |
| | shared Faces | 417 | 156 | 0.342 m | - |
| | line 114 without the share condition | 527 | 193 | 0.250 m | 114 m |

Floor count, level and owner kind: 0 differences on all three edges. Route heights agree to under 0.001 mm.

Cause of the 1.19 m step (map metres -2310, 2605): one surveyed edge, judged by faces.py line 114.
59_62 sees 109.5 m: 4 of 55 stations over 0.7 m = 7.3 %, under the 10 % needed, so joined.
60_62 sees 16.8 m: 3 of 8 = 37.5 %, so a wall. Faces gets the tile + 6 m whatever the solve margin (build.py, `window = near.buffer(-MARGIN + 6)`).

Dropping the share is a diagnosis, not a fix: both sides then draw the wall there, and it made 61_62 / 62_62's Faces mismatch larger.
On 61_62 / 62_62 the differing walls are mostly from the merge order (65.9 m) and unseen atoms (11.1 m); its 0.34 m land step (y 2567-2602) survives a shared Faces, so it has another cause, not found.
Scripts and raw results: $HOME/AppData/Local/Temp/claude/s/126374590775/scratchpad/seamtest (solve.py, seam.py, cause.py, out/)

## Cause of the 0.34 m step on 61_62 / 62_62 (found later the same day)

The step (x -1813.84, y 2567-2602) lies under one surveyed building, 146 x 72 m (bounds -1831..-1685, 2533..2605).
Land reads no LiDAR in a survey building, and the 12 m overlap there has no surveyed line, pin or transport edge: no evidence at all.
Land regions are cut 6 m past the tile (same `window` as Faces). The building goes on 17 m west of the edge, so 62_62 never reaches the open ground
on that side and carries its own side's height across: at y 2584.6, 229.39 m from 61_62, 229.73 m from 62_62.

Refit of that patch alone, `Land` and the inputs unchanged, each tile seeing H m past the edge (H = 6 reproduces the solve: 0.343 m):

| H, m | 6 | 12 | 20 | 30 | 50 | 80 | 120 | 200 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| largest step, m | 0.343 | 0.437 | 0.055 | 0.073 | 0.084 | 0.022 | 0.003 | 0.000 |

So a fixed halo of 20 or 50 m does not close it by itself; the distance needed follows the unread area's size, not the tile's.
One owner for the edge heights (already planned) removes the step, but a tile that sees one side only should not be that owner.
Not checked: whether the ground under this building is ever visible in the game; imagery. The two 5 cm spans at y 2510 and 2546 were not looked into.
Script: seamtest/halo.py

## Is the 0.34 m step visible in the game?

No, in ordinary play. OSM way/30323556 (university, 14.6 m, starts at the ground, no courtyard) covers the edge from y 2548.85 to 2601.65: 148 of the step's 150 stations. The other two, at its north wall, step 3-5 cm. It has no mapped passage, so the passage cutaway doesn't open there. The metro and tunnel cutaway was not tested.

A different step on the same edge is in the open: x -1813.84, y 2609-2619 (50.08315, 14.44026), up to 0.139 m, 0.125 m clear of buildings. At eye height it shows as a crack with a white gap; not noticeable from 100 m. Cause not looked into (one Faces for both did bring this span under 5 cm).
Seen with both tiles solved separately (today's code) over the V1 map, scene.mjs --map. Not compared with imagery. Pictures: seamtest/shots/building.jpg, north.jpg
