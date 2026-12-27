# Parity tool repaired: a lost route or an unjudged line no longer reads as exact

D = $S/seams/next/s1b-parity. Base: HEAD `d20026251`. The worktree was only read. No solve was run: the tables are read from the solves step 1 kept. No imagery was opened, so **every place here is unverified**, and no wall or height is called real or false.

## Result

- All three faults the check found are mended. Each has a test that failed first.
- `D/parity.patch` adds two files: `pipeline/terrain3_compare/parity.py` and `pipeline/test_terrain3_parity.py`. It applies on HEAD in a fresh clone with `core.autocrlf=true`, where all 45 tests pass (33 before). `git apply --check` also passes on the worktree. The repository's other tests were not run; the patch changes no existing file.
- No edge of today's solve is exact, before or after. Two edges have more wall difference than step 1 said: 60_61/61_61 (139.49 m, not 125.25) and 61_62/62_62 (92.26 m, not 76.75).

## What changed

1. **"In one tile only" counts.** It is part of `differ m` for walls and for transport, so `exact()` sees it. The parts stay readable: walls have `verdict m` and `in one tile only m` (and how much of that was a wall), transport has `decided otherwise m` and `in one tile only m`.
2. **Band width.** `compare(a, b, band=50)` or `--band 50` compares walls 50 m either side of the edge, which is the whole 100 m band of step 2. The default stays 5.5 m. If the tiles did not judge that far, the edge is not exact.
3. **Group metres twice.** `group m` marks every street of a changed group, as before. `group, least m` is the least length that would have to change group.
4. **Record reach.** A Side carries how far past its tile the records were read, and every line and table prints it.

Three more faults came up while mending, and are mended too:

- Walls were sampled every 0.25 m. Once "in one tile only" counts, that could report a false difference where the two tiles cut one line in different places, and it missed very short lines. Walls are now measured by length.
- Places on a way were paired by a number each tile gives its pieces. If one tile lacked a piece, the wrong places were compared. They are now paired by position. This changes no figure today.
- One way split between two groups in one tile, and in one group in the other, read as alike. It is now told. This changes no figure today.

## Corrected table, today's solve (G), 13 edges

Records are read 90 m past each tile. Walls are compared within 5.5 m of the edge and transport within 6 m. All figures are metres.

| Edge | Records past the tile | Walls: verdict | in one tile only | walls, both | Transport | in one tile only | Group: streets marked | least that must change | Over 5 mm / 1 cm / 5 cm | Most |
|---|---|---|---|---|---|---|---|---|---|---|
| 59_61/60_61 | 90 m | 100.31 | 0.00 | 100.31 | 98 | 0 | 98 | 24.5 | 114.75 / 99.5 / 73.25 | 3.806 m |
| 59_61/59_62 | 90 m | 24.95 | 0.00 | 24.95 | 61 | 0 | 61 | 29.5 | 121.25 / 102 / 44.5 | 0.545 m |
| 59_62/60_62 | 90 m | 35.19 | 0.00 | 35.19 | 0 | 0 | 0 | 0 | 23 / 13.5 / 7.25 | 1.191 m |
| 59_62/59_63 | 90 m | 34.99 | 0.00 | 34.99 | 0 | 0 | 0 | 0 | 154 / 134.5 / 81.25 | 0.526 m |
| 59_63/60_63 | 90 m | 81.46 | 0.00 | 81.46 | 17.5 | 0 | 0 | 0 | 142.75 / 124.75 / 85.5 | 1.347 m |
| 60_61/61_61 | 90 m | 124.99 | 14.50 | 139.49 | 44.5 | 0 | 44.5 | 17.5 | 144 / 124.5 / 69.25 | 10.235 m |
| 60_61/60_62 | 90 m | 44.49 | 0.00 | 44.49 | 288.5 | 0 | 248.5 | 148 | 47.25 / 33.25 / 11.75 | 0.194 m |
| 60_62/61_62 | 90 m | 0.00 | 0.00 | 0.00 | 0 | 0 | 0 | 0 | 43.75 / 37.5 / 12 | 0.075 m |
| 60_62/60_63 | 90 m | 49.55 | 0.00 | 49.55 | 113.5 | 0 | 113.5 | 41.5 | 127 / 112.25 / 66 | 8.988 m |
| 60_63/61_63 | 90 m | 55.71 | 0.00 | 55.71 | 230 | 0 | 149.5 | 93.5 | 82.75 / 74.75 / 45.25 | 6.245 m |
| 61_61/61_62 | 90 m | 130.66 | 0.00 | 130.66 | 55.5 | 0 | 55.5 | 16.5 | 113.75 / 76 / 41.25 | 1.667 m |
| 61_62/62_62 | 90 m | 76.99 | 15.28 | 92.26 | 32 | 0 | 32 | 12 | 124 / 94.5 / 49.25 | 0.344 m |
| 61_62/61_63 | 90 m | 19.37 | 0.00 | 19.37 | 211 | 0 | 211 | 133 | 68.25 / 51 / 42 | 3.725 m |
| Sum | | 778.66 | 29.78 | 808.43 | 1151.5 | 0 | 1013.5 | 516 | | |

- Floors (count, level, owner, surface) and heights equal step 1's on every edge. So do all of step 1's transport figures.
- The 14.50 m on 60_61/61_61 is one line, near (-2062, 2322), that tile 60_61 judged a wall and 61_61 did not judge. The 15.28 m on 61_62/62_62 is line that one tile judged "no wall".
- Verdict metres differ from step 1's by up to 0.4 m because they are now lengths, not samples.

**Witnesses by reach of the records**

| Edge | Reach | Walls: verdict | in one tile only | Most height | Over 5 cm |
|---|---|---|---|---|---|
| 59_62/60_62 | 90 m | 35.19 | 0 | 1.191 m | 7.25 |
| 59_62/60_62 | 300 m | 35.19 | 0 | 1.191 m | 7.25 |
| 60_62/61_62 | 90 m | 0 | 0 | 0.075 m | 12 |
| 60_62/61_62 | 300 m | 0 | 0 | 0.068 m | 8.5 |
| 61_62/62_62 | 90 m | 76.99 | 15.28 | 0.344 m | 49.25 |
| 61_62/62_62 | 300 m | 76.99 | 15.28 | 0.342 m | 49.5 |

The plan's go figures of 35.25, 0 and 76.75 m should now be read as 35.19, 0 and 76.99 m of verdict. The checker's separate code gave 35.31, 0 and 77.08.

**The 100 m band on today's solve** is not exact on the three witnesses: 2,359.58, 310.27 and 3,542.24 m are in one tile only. That is expected, because today's walls are judged only 6 m past a tile.

## How it was checked

- The least group metres equal the checker's own on all four edges it read: 93.5, 148, 41.5 and 24.5.
- On all 13 real edges I gave the second tile the first tile's walls and routes: 0 m differs. Then I took away one route (123 times) or one line (278 times), and every loss was told.
- I also took one route or line at a time from the real, differing pairs (246 and 549 times). The total never fell for a route. It fell 19 times for a line: three times because the line was wholly or partly one that only that tile had, so the difference really goes; the other 16 times by 0.02 to 0.11 m, where lines meet.

## Limits to know before step 2

- **Two lines within 2 cm count as one**, because each tile's net is cut on a 1 cm grid. At 5 mm, 124 m would read as "in one tile only" instead of 30 m. So a wall end that moves by under about 4 cm is not told, and up to 0.14 m of a lost line can go uncounted where lines meet.
- **A verdict is only "wall" or "no wall".** If step 2 has "undecided" or "cover edge" in one tile and "no wall" in the other, the tool reads them as alike. Step 2 must compare those itself, or a third verdict must be added.
- **`differ m` now means more than before.** Anything that read it as verdicts alone must use `verdict m`.
- **Side files kept by step 1 do not work with this version**, because they lack the group number. Remade ones are in `D/sides` (`G` and `m300`), made by `D/tools/sides.py`.
- The transport band is still fixed at 6 m. The last 0.5 m at each end of an edge is still left out for walls.

## Not done

- Only G (13 edges) and the 300 m witnesses (3 edges) were rerun. Step 1's no-walls, group-rule and no-verdict runs were not.
- The cause of the lines that only one tile judged was not traced.
- The step 1 map report was not present when I started, and I did not need it.

Files: `D/out` (tables and checks), `D/logs/tests-before.txt` (13 of 45 failing) and `tests-after.txt`, `D/code` (code copy), `D/tools`. No process of mine is left running.
