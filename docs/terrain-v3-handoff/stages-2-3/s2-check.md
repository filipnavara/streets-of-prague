# Adversarial check of step 2 (walls.py), 27 December 2026

**Verdict: every limit of step 2 is confirmed at 1 m spacing. I found no defect that blocks step 2.** I found one real dependence on the read window inside what `walls.py` promises (section 3, D1). It cannot occur on the 161 tuning tiles, because their LiDAR has no holes. It should be fixed before the city, and the tests need work (section 4).

Only tuning tiles were read. Nothing was solved. No Google Maps, Street View or other imagery was opened except IPR's photo mesh as a ruler, so every place is **unverified**.

## 1. Limits

| Limit | Claimed | My measure | Verdict |
|---|---|---|---|
| (a) records 100 against 150 m, 0 m of wall | 0 | 0 of 47,201 m, 31 tiles, own reads, unsnapped lines compared to 1 mm | confirmed (31 of 161 tiles) |
| (b) 0 m on edges, 100 m band | 0 | 0 of 6,032 m, 17 edges with all four witnesses, each tile read in its own process | confirmed (17 of 120 edges) |
| (c) bars 10 %, wall over 0.7 m, under 3 % | 1.12 / 0.01 % | 1.11 / 0.00 % (161: 0.83 / 0.00) | confirmed |
| (c) bars 10 %, all wall, under 8 % | 4.93 / 5.53 % | 4.84 / 5.43 % (161: 3.86 / 4.56) | confirmed |
| (c) stations half a spacing, under 5 % | 4.13 % | 3.92 % (161: 3.60); a shift of 0.4 gives 3.98 % | confirmed at 1 m only |
| (d) photo mesh, missed at most 36 m | 22 | 22 on the plan's points; 4 by my judge | confirmed, see section 2 |
| (d) photo mesh, false at most 134 m | 18 | 18 on the plan's points; 14 by my judge | confirmed |
| (d) strips with no step, at most 5 % | 0.8 % | 1.0 % (8 of 731 m); 3.2 % if LiDAR need not agree | confirmed |
| (d) LiDAR check, missed 250 / false 800 m | 190 / 532 | 190 / 532 on the plan's points | confirmed |
| (e) undecided, nothing within 12 m, under 2 % | 1.17 % | 1.17 % (161: 1.00) | confirmed |

My own LiDAR judge gives 168 m missed and 1,114 m false on the same 67 tiles. It is another ruler with more points (112,342 m level against 87,108), and it also raises AF from 1,782 to 2,474 m. The limit of 800 m belongs to the plan's ruler, so this does not refute it.

The first run (2 m) missed the shift limit. I read that in its log and did not run it again. The retune makes the test itself milder, as the report says. Between the two runs the plane fit was also rewritten for speed; the report says so only in its file list. The unit test shows both fits agree.

## 2. The photo mesh, on more tiles

The report judged 23 tiles, but 76 tuning tiles have photo mesh. I judged all 76 with my own ruler (its own points, profiles 1 to 4.5 m out).

| Where LiDAR agrees within 0.5 m | step | false | missed |
|---|---|---|---|
| 23 tiles, walls.py | 342 | 14 | 4 |
| 23 tiles, today / AF | 342 | 802 / 132 | 28 / 20 |
| 53 other tiles, walls.py | 688 | 30 | 24 |

**What "missed" leaves out.** Both rulers drop places where the photo mesh and LiDAR differ. With the photo mesh alone, 828 m of step appear on the 23 tiles and walls.py has no wall at 430 m of them (today 406, AF 416). I did not look at what they are. They may be cars, hedges or trees, or real steps LiDAR lacks. So the missed limit is not proof against LiDAR being wrong.

## 3. Looking for dependence

- **Record order, line direction, where an outline begins:** 0 m of wall and not one bit of a step differs on 31 tiles, and 40 synthetic shuffles agree bit for bit.
- **Window:** with the walls' box moved by 21 and 28 m and another read, 0 of 33,714 m differs.
- **Process:** every tile and variant ran in a fresh process.
- **The museum building (62_64, 62_65, 61_64):** confirmed. Steps differ by at most 2.2 cm on 9.8 m of line; no wall changes.

**D1. A hole in LiDAR beside a cover lets the window in (not blocking).** `Lidar` fills holes with the median of the whole window, and cells under a cover take the nearest cell outside it, which can be that fill. A readable node beside such a cell is then kept or dropped by the window's median. `walls.py` guards only nodes that touch a hole themselves.
- Case (`tools/plant3.py`, 9b): line at x = 0, ground 0.9 m higher to the east, hole at x = -5, covers at x = -4 and -2 to -1. Read 42 m past the box, or 150 m, 60 of 60 m of wall differs, and `lack` is 0 in both.
- None of the 161 tuning tiles has a LiDAR hole within 100 m, and the metadata of the fresh draw shows none either. The rest of the city was not checked.
- Fix: give covered cells the nearest cell that has a height, or drop nodes beside a cell filled from a hole.

**D2. Even ground steeper than 0.7 m a metre makes a wall on any surveyed line (not blocking, not new).** At 0.69 the step reads 0; at 0.72 it reads 5.0 m. `faces.plane` falls back to a median there, and today's code uses the same function. I estimate 193 m of 78,856 m of wall on the 161 tiles.

**Other planted cases behaved as designed:** a long wall seen partly, 60 random windows on a wavy wall, fading walls (end within 0.1 m of the bar), wall ends 0 to 0.5 m past a tile's rim, circles of 40 to 3,000 vertices, duplicated and reversed lines, one course surveyed twice with other vertices, strips over even slopes (wall only over 0.6), and lines at or under a deck. Two things to know:
- Two lines at most 3 cm apart both become wall; from 6 cm on only the low one does.
- A run does not pass a gap of 1 cm between two lines' ends.

## 4. Mutants

I wrote 33 mutants. The module's own tests caught 14 and **missed 19**. The report's "25 of 25" is true of its own list only. The project's rule is that each new behaviour has a test that fails without it, and these have none:
- LiDAR smear not asked for; nodes on a line read
- area outlines not cut at all; level or kind of a line or area not asked for
- records read only to `past` + 12 m
- box 2 m instead of 4 m along; one node enough instead of three
- strip not ended 1 m before the first node; two strips together wider than 12 m
- the "more than half" of the cover rule, both ways; buildings of another level
- a run past an unknown station going the whole way instead of half
- `SPACING` back at 2 m; vertices joined to the nearest metre; ends rounded to 10 cm; stations past the window kept

These are gaps in the tests, not faults found in the code. The first three groups should be closed before `walls.py` is wired in.

## 5. Patch and suite

`walls.diff` (sha256 5488949b...) applies with `core.autocrlf=true` on `d20026251` and on `7447c3955`. The suite passes on both: 725 and 727 tests, 2 expected failures each. Nothing imports `walls.py`.

**Speed:** median 3.1 s a tile, slowest 8.0 s (52_66), with ten workers. The report has 2.7 and 6.7 s with three.

## 6. Not done

- (a) and (b) were not repeated on the other 130 tiles and 103 edges.
- I did not check the report's figures for breaks in walls, cover outlines or gentle strips, nor its pictures.
- The first run at 2 m was not repeated.

At most 10 workers ran. I made no junction, the worktree is clean, and no process of mine is left. Tools are in `tools/`, logs in `logs/`, the judge's data in `out/judge.pkl`. I deleted my tile reads and mutant copies.
