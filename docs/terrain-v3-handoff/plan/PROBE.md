# Probe of the plan's design premises (27 December 2026)

These are throwaway sketches, not the solver change. Numbers are measured unless marked "(est.)". Paths are under `$S/seams/next/probe/`. No place was compared with Google Maps or Street View. IPR's photo mesh was used where stated. Every other place named is **unverified**.

## 1. Answer

| # | Premise | Result |
|---|---|---|
| P1 | Walls decided at stations from fixed-distance data are the same from two tiles | **Confirmed**, once walls are decided out to tile + 72 m. The plan does not say this |
| P2 | They find the walls that LiDAR and the photo mesh show | **Confirmed where both sides can be read**, and better than today and AF. Weaker for walls across unseen strips. Not testable where nothing is seen |
| P3 | Evidence-free areas are mostly small (M about 60 m) and need their own job | **Size refuted.** Areas over 60 m hold 82 % of the evidence-free ground. **The need for a job was not shown**: with one sheet of land and a 50 m halo no tested edge differed by over 1.4 mm without jobs |
| P4 | Land as one sheet with a 50 m halo agrees at the edge to under 1 cm | **Confirmed** on all 18 edges tested that have land, if route heights are shared |
| P5 | One sheet cut only at found walls is as good as today's land | **Mixed.** Clearly nearer the photo mesh where G and AF differ. Where they agree it adds land over 1 m off, half of it beside decks and roofs, where the sketch has no deck rule |

The route survives its kill test. Four things in the plan should change (section 7).

## 2. P1: the same walls from two tiles

The sketch (`tools/walls.py`) follows section 3.1: stations on each straight piece, 5 m by 4 m boxes, bars of 0.7 and 0.35 m, a run of 20 m, strips up to 12 m. Each tile had its own records and its own evidence stage.

- **Straight pieces are whole.** Stations had the same keys from both reads. This answers the plan's open point. (Three stations on a window's rim were in one list only.)
- **Records of 90, 140 and 240 m, 8 tiles, tile + 50 m:** 0 m of wall differs, 0 m of undecided line differs, and no step differs by over 1 mm.
- **25 edges between neighbours, within 5.5 m of the edge:** 0 m differs. This includes the three witnesses, which differ today by 35.25, 0 and 76.75 m.
- **The whole 100 m band round those edges:** if walls are decided only out to tile + 50 m, 9 of 25 edges differ, by 1.8 to 29.5 m. A run is cut where the window ends. Decided out to tile + 72 m, 0 of 7,551 m differs.
- **Reach.** 72 + 12 + 5 + 3 is 92 m, just over the 90 m of records. No difference was measured at 90 m, but a guarantee needs about 95 to 100 m.

This only shows that the rule is local. It says nothing of route chains, street groups or subways, which I did not test.

## 3. P2: are they the right walls?

Metres of surveyed line, on 107 tiles (67 of ev-faces, 40 of ev-check). The LiDAR ruler is ev-faces' own; its counts for today and AF reproduce that report exactly on the 67.

| Ruler | | level but wall (false) | step over 0.7 m with no wall |
|---|---|---|---|
| LiDAR, 67 tiles (87,108 m level, 5,446 m step) | today | 11,790 | 890 |
| | AF | 1,782 | 668 |
| | **stations** | **586** | **188** |
| LiDAR, 40 other tiles (56,524 / 3,570) | today / AF / **stations** | 4,080 / 720 / **182** | 428 / 340 / **80** |
| Photo mesh, 23 tiles (14,266 / 386) | today / AF / **stations** | 700 / 134 / **16** | 64 / 36 / **22** |

- The LiDAR ruler checks consistency only, because LiDAR also decides these walls. The photo mesh is the independent one, but it judges only 386 m of step. I also dropped places where it lies over 0.5 m from LiDAR (cars, hedges), so it cannot show LiDAR to be wrong.
- No photo-mesh step found by today or AF was more than 1 m from a station wall.
- **Walls across unseen strips** are 40 % of all station wall (20.8 of 52.3 km), and neither ruler sees them. A separate photo test of 4,597 m of them could judge 956 m: 843 m are abrupt, 12 m are slopes or in between, 88 m have a step of 0.35 to 0.7 m, and 14 m have none. On another 243 m the photo mesh is smooth but over 0.6 m from LiDAR's heights; 11 m of that is level. The other 3,398 m cannot be judged.
- Strips wider than 3 m carry only 192 m of wall in those tiles. The 12 m reach matters little.
- **Total wall:** today 113.8 km, AF 57.7, stations 52.3.

**Two of the plan's own limits fail as written.**
- (c) "Under 5 % of wall length moves": bars up 10 % move 5.2 %, bars down 10 % 5.7 %, and stations shifted by up to half a metre 7.5 % (share of both runs' wall). The lattice moved 22 %. The bars move mostly walls of 0.35 to 0.7 m.
- (e) "Undecided under 5 % of open line": 6.8 % (32.4 of 477.7 km). 25.8 km of it has a building within 12 m, where one side is the building. Only 6.1 km (1.3 %) has neither a building nor a deck near.

In 60_62 4,170 of 6,957 m of line is undecided, nearly all under roofs and decks. The rule decides nothing there, so covered ways at the station rest wholly on step 6c.

## 4. P3: evidence-free areas

Counted on 107 tiles, seen 190 m past each. A node is evidence-free when it is over 6 m from readable LiDAR, a surveyed edge or wall line with a height, or a street, pavement or track area. Pins and mapped footpaths were ignored, so sizes are slightly high (est.).

| Size | Areas | m2 inside tiles | Cross a tile edge |
|---|---|---|---|
| under 20 m | 575 | 2,403 | 12 |
| 20-40 m | 318 | 19,111 | 46 |
| 40-60 m | 114 | 21,283 | 34 |
| 60-80 m | 77 | 27,714 | 37 |
| 80-120 m | 65 | 33,551 | 44 |
| 120-200 m | 63 | 76,521 | 53 |
| over 200 m | 24 | 53,764 | 24 |

- **M = 60 m fails the plan's own test.** 229 areas are larger; they are 158 of the 250 that cross an edge. In 33 of 107 tiles more than two would go to the wide job (limit: two). The witness itself is about 144 m. 59_62 has areas of 278, 218, 194, 149 and 127 m.
- At M = 200 m, 24 areas are left over. The largest two are 424 m (76_71) and 407 m (21_51).
- 95 % or more of each size class lies under buildings, so most of this ground is never seen in play (est.).
- **The job itself works.** Fitted once from a 20 m ring and fixed in both tiles, the step is 0.0 mm at the edge. A ring of 60 m changes the result by at most 5 mm.
- **But it was not needed at 50 m** (section 5).

**Why the seam test found that 50 m does not help.** It fitted one patch of today's `Faces` alone. With the same patch as the only land, my fit gives 0.263 m at 6 m and still 5.2 mm at 50 m. With no patch border it gives 3.2 mm at 20 m and 1.2 mm at 50 m. So part of the long reach comes from the patches the plan removes. The seam test had 0.084 m at 50 m, so today's `Land` adds more, which I did not trace.

## 5. P4: land from two tiles

Each tile had its own records and walls and its own fit. Heights were compared on the grid columns beside the edge. "Land" takes streets, pavements and track out and gives their rim one height that both tiles share, which stands in for the plan's single transport plan.

| 11 edges with land, 4,262 nodes, no jobs | over 5 mm | over 5 cm | largest |
|---|---|---|---|
| halo 6 m | 1,230 | 519 | 0.914 m |
| halo 20 m | 252 | 53 | 0.175 m |
| halo 30 m | 62 | 19 | 0.063 m |
| **halo 50 m** | **0** | **0** | **0.0008 m** |

- Eight more edges picked for large evidence-free areas (one repeats an edge above; 2,947 nodes): largest difference 0.8 mm at 50 m.
- The 61_62 / 62_62 place: 1.4 mm at most in the full sheet, against 0.34 m today.
- With jobs, a 30 m halo is enough for this land (largest 1.1 mm; 15.6 mm for the full sheet). Jobs would therefore buy a smaller halo, not exactness.
- **The FLUSH gate** (use a rim height only within 0.7 m) is harmless at 50 m, on one condition. A small piece of land with no evidence but its rim must take the rim's height. Without that rule 25 nodes on 7 of 11 edges differed by up to 6.7 m, because they fell back to a height that depends on the window.
- Not tested: rim heights that differ between tiles. Any difference there passes straight into the land.

A fit over tile + 50 m takes about 8 s, and walls 1.6 s.

## 6. P5: is the one sheet good enough?

16 region tiles against the photo mesh, on fx-truth's kept cells. The tiles include known gains and losses, so they are not a random sample. The sheet has no route heights, no deck rule and no pins.

| m2 | sheet nearer | G nearer | over 1 m off, G / sheet |
|---|---|---|---|
| land, where G and AF differ | 1,372 | 377 | 437 / 191 |
| footpath, where they differ | 2,059 | 319 | 761 / 145 |
| land, where they agree (sampled) | 5,497 | 2,851 | 673 / **1,181** |
| footpath, where they agree (sampled) | 1,076 | 1,184 | 90 / **297** |

- Against AF where G and AF differ, the sheet is also nearer: land 524 to 280, footpath 617 to 302.
- **New bad ground.** On land, footpaths and streets about 1,100 m2 are over 1 m off where G is within 0.3 m. 557 m2 lie within 3 m of a deck or roof, 501 of them too low. 114 m2 are by undecided line. Most is in 61_64, 60_61 and 60_62.
- "An undecided station cuts nothing" is therefore not safe beside a deck. Whether the plan's under-deck rule cures it is untested.

## 7. What to change in the plan

1. **3.1 and 3.5:** decide walls out to the land halo plus 22 m (tile + 72 m) and read 100 m of records. Write this as a test.
2. **3.3 and step 5:** drop M = 60 m and the split into bounded and wide jobs. First run step 4 with a 50 m halo and no jobs. Add jobs only if an edge exceeds 5 mm. If they are needed, each area is its own job with its own read, whatever its size.
3. **3.2:** state two rules for the fit: every rim height comes from the shared transport plan, and a piece with no other evidence takes its rim's height.
4. **3.1 rule 5 and step 4:** add what holds ground up beside a deck where nothing was seen, before the land is judged. Add a stop measure: land over 1 m off within 3 m of a deck or roof must not exceed G's.
5. **Step 2 limits:** (c) count only walls whose step is over 0.7 m, or allow 8 %; (e) leave out line with a building on one side. Choose before the run. Tighten (d): the sketch reached 188 m missed and 586 m false, far under AF's 668 and 1,782.
6. **Step 2 (d):** add the strip test (`tools/strip.py`), since 40 % of the walls are invisible to the ruler.
7. **Step 0 and D1:** the worktree's HEAD is now `d20026251`, six commits past `f1d9c829a`, and their titles match the six patches. The plan should be told whether D1 is settled.
8. **Held-out tiles:** I looked at tiles the plan wants to hold out (at least the census tiles among ev-check's 40). I tuned nothing, but draw the held-out set again without them.

## 8. Not tested

- Route chains, street groups, fallback status, subways, platforms and flights at edges, including the 0.068 m subway step.
- The 1.19 m step and the 0.14 m crack as finished floors. Only the walls and land beside them were compared.
- Slivers, the covered-way check, meshes, the judge's fault clusters, unit tests and the game.
- The second witness (surveyed top and foot heights).

**Slip.** One run was cut off by a time limit; I checked that none of its processes was left and ran it again. At most 4 workers ran at once. The worktree was only read, no junction was made, and `git status` was clean when last checked.

## 9. Files

`tools/`: `inp.py` (inputs), `walls.py`, `sheet.py` and `sheet2.py` (land), `parity.py` and `reach.py` (section 2), `old.py`, `ruler2.py`, `ruler_sum.py`, `strip.py`, `miss.py` (section 3), `blind.py`, `halo2.py` (section 4), `seam.py`, `seam2.py`, `seam3.py`, `seam4.py` (section 5), `truth.py`, `leak.py` (section 6). Run with `bash tools/py.sh tools/NAME.py 4`. Results are in `out/`.
