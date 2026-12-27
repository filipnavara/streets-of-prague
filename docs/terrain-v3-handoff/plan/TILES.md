# Tile sets for this round (27 December 2026)

The lists are in `S/next/tiles.json` (sha256 `17bfd7ed20abc46db879ef89f091aeeb8455604afeb301de4e2f6efaaa643b4d`). They follow section 5 "Tiles" of `S/next/PLAN.md`. Nothing was solved and no imagery was opened, so every place is **unverified**.

## Problem to settle before step 7

**Only 3 R1 blocks and 2 R2 blocks remain unused. The plan asks for a report below 6 and 3.** The probe read tiles in 13 of the 16 R1 blocks and 6 of the 8 R2 blocks, and the plan sends every such block to tuning whole. Seven of those blocks are there only because of ev-check's 40 tiles: R1-58_59, R1-62_65, R1-64_61, R1-64_65, R2-52_54, R2-52_56 and R2-52_60.

- The five unused blocks are 20 tiles. They are the only tiles outside tuning with the photo mesh over the whole tile. Three unused census tiles have it on 26, 25 and 7 % of their area (51_59, 66_62, 51_53).
- The false-alarm rates in the plan (footpath 0.3 %, land 0 %, streets 7.5 %) were measured for 8 + 4 blocks. They do not hold for 3 + 2, and I did not measure new ones.
- No cached photo mesh can replace them. The other development regions (R3 and on) have 211 tiles outside the 396, and the cache covers none of them over half.
- I did not move any block back. That would relax the plan's rule.

## Counts and rules

| Set | Count | Rule |
|---|---|---|
| Station | 9 tiles, 12 inner edges, 4 R1 blocks | i 59-61, j 61-63 |
| Tuning blocks | 19 blocks, 76 tiles: 13 R1, 6 R2 | The 4 station blocks, and every 2 x 2 block with a tile the probe read. That gives 9 other R1 and 6 R2 blocks, over the plan's 4 and 4, so I added none by choice |
| Tuning census | 87 tiles, 2 of them inside tuning blocks | The 60 of `ev-faces/tiles.json`, ev-check's 24 census tiles, 55_78 (the probe read it as a neighbour), and 52_61 and 55_59 (they lie in tuning blocks) |
| **Tuning, all** | **161 tiles**, 120 edges between them | The two rows above |
| Not used for thresholds | 231 tiles: 5 blocks (20 tiles) and 211 census tiles | All the rest of the 396. Census tiles 52_58 and 54_60 lie in unused blocks and are counted there |
| Fresh draw | 24 tiles | Seed 27122026, see below |
| Witnesses | 4 edges, all in tuning | 59_62/60_62, 60_62/61_62, 59_63/60_63 (part B), 61_62/62_62 (part A only) |
| Photo-judged tiles in tuning | 23 | The tiles of the probe's photo ruler, which step 2 (d) names. The photo mesh covers all 76 region tiles in tuning; they are listed apart |
| Probe tiles outside the 396 | 7 | Neighbours the probe read: 21_53, 27_66, 39_71, 51_76, 53_66, 78_65, 80_67. In neither set; kept out of the fresh draw |

Blocks are 2 x 2 tiles from the region's south-west corner, as in `build/gate/tools/run.py`; the name gives that corner.

- Unused: R1-60_59, R1-60_65, R1-64_59, R2-52_58, R2-54_60.
- "396" counts 300 census and 96 region entries. Four tiles are in both (52_58, 52_61, 54_60, 55_59), so there are 392 different tiles, and 161 + 231 = 392.

## The fresh draw

- **Pool.** The census's own rule for a solvable tile: LiDAR at all 25 x 25 test points and at least 20 survey lines. It gives 6,108 tiles. With the census's own seed it still returns exactly the census.
- **Left out.** 675 tiles: R1, R2, the census, gate G1's 100 fresh tiles, the reach spike's centres, and every tile with a kept file or log line in this session's scratchpad or the worktree's terrain cache. A tile solved earlier without a trace there would be missed.
- **Strata.** The plan does not say how to spread the 24. I used the census's strata and proportions. This is my choice.

| Stratum | Tiles |
|---|---|
| dense centre | 34_69, 38_49, 66_82, 93_86 |
| residential | 62_35, 74_30, 75_80, 83_84 |
| suburban | 76_92, 78_87, 79_78 |
| rail | 42_50, 72_69, 86_50 |
| tram on structures | 53_67, 79_66 |
| river and streams | 49_79, 52_76 |
| steep slopes and stairs | 32_64, 76_67 |
| forest and fields | 62_29, 74_25 |
| coverage edge | 31_39, 35_77 |

- **Inputs read for all 24, none solved.** The records and the survey verdict load out to tile + 150 m, LiDAR has no gap out to there, and each tile has survey lines and streets. This does not prove that the solver will accept each tile; it can still refuse one.
- None of the 24 has photo mesh.
- Eight touch a tile of the 396. Three touch a tile that is in tuning or was read by the probe: 52_76, 53_67 and 79_66. The records read for them overlap, so these three are less independent than the rest.

## Checks that passed

- Every block holding a probe tile is in tuning whole.
- Tuning and "not used for thresholds" do not overlap and together are the 392 tiles.
- The fresh draw is outside the 396 and outside the probe's tiles.
- 61_64, 60_61 and 60_62, which step 4 needs, are in tuning, as are all witness tiles.
