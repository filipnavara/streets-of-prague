# Solver gates: PIT and COVERS

Everything is in N/g2. The base is 26a5f83ee.

HEAD moved to 58ce584e9 while I worked. Those commits touch only the checker, the gate, their tests and a doc. Both patches also apply on 58ce584e9 (checked with `git -c core.autocrlf=true apply --check`).

## Verdicts

| Patch | Gate, rule "floors", against U | Ready? |
|---|---|---|
| PIT as given (`3-pit-in-street.patch`) | OPEN: 32 pass, 0 fail, 1 open | **Not ready.** It lowers the top of a real wall, and the gate does not show that. |
| **PIT repaired: `N/g2/pit.diff`** (sha256 a0a004ab…) | OPEN: 32 pass, 0 fail, 1 open | **Ready to commit**, once the open item is accepted |
| COVERS: `N/s2b-covers/covers.diff`, unchanged (sha256 622181be…) | OPEN: 37 pass, 0 fail, 1 open | **Ready to commit**, once the open item is accepted |
| Both together (repaired PIT) | OPEN: 36 pass, 0 fail, 2 open (the same two) | Ready together |

- No run passed outright. "Open" means nobody can judge the item, not that a fault was found.
- In all four runs there are 0 clusters and 0 labels to fix or accept by name. Tracks stay at 125, streets at 379 and footpaths at 1125. Fallback stays at 931.6 m wherever I read it.
- The 4 m2 allowance (floor.py) passes in all four runs, with 0.0 m2 of growth. Open land over 1 m off LiDAR goes from 2956 to 2955 m2 with PIT and does not change with COVERS.

## What the gate leaves open

1. **PIT: "land, nearer the photo mesh over more area than further".** Less than 1 m2 of land moved, and the mesh can judge none of it.
   - The place is tile 64_65, piece land/11, 0.39 m2 beside track 1000144538037, at 50.08972, 14.44957.
   - The change is real. The strip lay at 194.39 m against 196.34 m at the track, and now lies at 196.34 m. LiDAR has 196.06 m.
   - The mesh has something standing there. The strip goes from 3.59 to 1.64 m off it (median).
2. **COVERS: 8 census tiles moved and have no photo mesh:** 60_73, 62_91, 63_75, 64_80, 69_78, 74_71, 83_63 and 99_61.
   - I measured them against U instead. These are not faults. The cause is the cover's outline shifting by millimetres to centimetres.
   - The largest move of the top floor is 6.3 cm over 0.125 m2, in 69_78 at 50.117584, 14.467603. The next are 2.4 cm (64_80) and 2.0 cm (63_75).
   - In 60_73 the lowest surface moves up to 5.5 cm over 0.06 m2, at 50.106468, 14.436609.

## PIT

**The defect I found.** The patch gave an island the street's height whenever its lines were over 1.5 m off, above or below.
- In 60_63, land/52 (2.1 m2, 50.085975, 14.436655) is the strip on top of a wall, with ground at 199.3 m on one side.
- The patch lowered it from 201.99 to 199.56 m. That took it from 1.68 to 4.11 m off the photo mesh (median over 0.75 m2).
- The gate counted this as "cannot be judged".

**The repair.** Lines are overruled only when they lie over 1.5 m under *all* of the street round the island. I wrote two tests first, the top of a wall and the foot of a step. Both fail on the original patch and pass now.

**What changes now.** Only 2 tiles:
- 60_62: the pit in Wilsonova (0.23 m2, 50.082646, 14.43428) goes from 205.62 to 210.48 m. It goes from 4.45 to 0.39 m off the photo mesh.
- 64_65: the strip above.
- 60_63 and 61_63 have U's digest again.

**The 6 kerb triangles in 61_63** (50.08597, 14.4371; piece land/57, 0.09 m2).
- The survey line there is at 203.76 m, 5.8 m above the street.
- Before the patch, the rule that cuts land beside an open track back to its bed put each corner exactly on the sloping street, so no kerb was needed.
- The patch gave the island one flat height, 197.936 m. The street there runs from 197.924 to 197.950 m, and the kerbs close gaps of up to 14 mm.
- They were harmless. With the repair they are gone.

**Pits and spikes in streets.** I counted places over 1 m and 0.02 to 5 m2, on the top floors at 0.1 m, whose surroundings are at least 60 % asphalt. This is my own definition. Streets under a deck and strips beside tracks are not seen, so 64_65 is not counted.

| 161 tuning tiles | Before | After PIT | After COVERS |
|---|---|---|---|
| Pits | 80 | 79 | 80 |
| of them surrounded by street | 6 | 5 | 6 |
| Spikes | 72 | 72 | 72 |
| of them surrounded by street | 2 | 2 | 2 |

- Most of those not surrounded lie at the edges of decks and walls, and many are real steps. Of the 80 pits, the photo mesh shows the street's height at 20 (faults), the pit at 2, cannot tell at 32, and is missing at 26.
- **One more real pit of the same kind stays in 60_62:** 0.44 m2, 4.56 m deep, at 50.082889, 14.434023. The mesh has the street there. It belongs to land/35, a large piece and not an island, so this patch cannot reach it. I did not trace its cause. It could stop a car as the first one did; I did not test that.
- The other surrounded places are three pits in 63_60 (about 2 m2 each, 1.1 to 1.3 m, near 50.07767, 14.4444; trees or roofs hide them), one pit in 87_73, and spikes in 60_73 and 91_95 (no mesh).

## COVERS

- **Code.** I found nothing to repair. A piece of a cut way now stands for the whole way in the deck list, which is what the patch intends.
- **Changed tiles.** The same 28 tiles change as in its report.
- **How far the top floor moved on the 28 tiles.** Over 1 mm on 542 m2, over 1 cm on 9.1 m2, over 5 cm on 0.4 m2; at most 8.9 cm (60_63, 50.085964, 14.436666). On 14 of the 28 tiles nothing moved over 1 mm.
- **Better or worse by the photo mesh: practically neither, by a hair worse.** Of 216 m2 that can be compared, 71 m2 is nearer and 146 m2 further. The mean distance goes from 0.311 to 0.312 m. More than half of the "further" is 61_63 (78 m2, about 3 mm). The gate counts none of this, because its threshold is 10 cm.
- One cell of the lowest surface in 60_63 jumps by 7.1 m. That is the measuring grid catching a different surface at a deck's edge; the surfaces there are the same.

## How it was run

- **HEAD's solver against U:** 60_62, 63_75 and 64_80 have U's digests.
- **PIT as given and COVERS:** all 161 tiles (163 solves) were solved and judged in full. Nothing was filled in and none was refused.
- **Repaired PIT:** only the 4 tiles that the original patch changes were solved again. The repair can only overrule fewer islands, never others.
- **Both together:** the 29 tiles that either patch changes were solved. 64_65 has PIT's digest, 60_62 has its own, and the other 27 have COVERS' digests.
- **Filling in:** for the last two runs, reports, measures and floors of all other tiles are hard links to U's files. The photo mesh reports were made anew for every run.
- **Tools:** the worker assertion did not need raising.
- **Suites, all `test_*.py`:** 1,999 tests with PIT as given and 2,004 with COVERS. The same 3 modules fail in both, and they fail on plain HEAD too:
  - `test_raster_cache` and `test_young_woods` need `skimage`, which this Python lacks.
  - `test_build_cache` trips over Windows line endings in the copy.
- **Terrain V3 suites after the repair:** 738 tests with repaired PIT and 748 with both. All pass, with the 2 expected failures.
- **Extra, with the new checker of 58ce584e9 and both patches:** the 29 changed tiles, judged for U and for both patches, have the same number of problems on every tile and the same clusters (street 117, footpath 290, track 36, platform edge 6). The checker, gate, parity, islands and covers tests pass there (167).

## Not done

- No comparison with Google Maps 3D or Street View, so **every place here is unverified** in the sense of AGENTS.md.
- No full gate with the new checker. The new gate refuses to compare runs judged by different checkers, so U must be judged again before the next gate.
- After the repair, the tests outside Terrain V3 were not repeated.
- The drive in the game was not repeated with the repaired patch.

The worktree was not touched and nothing was committed. All junctions are removed and none of my processes is running. The runs are kept in N/g2/runs (9.7 GB), the gate texts in N/g2/out/gate-U-*.txt, and the COVERS movement figures in N/g2/out/move-COV.json.
