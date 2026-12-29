TESTS LANE: done, except one thing you asked me to prove turned out to be false (section 3).

Folder: $S/seams/next/s4-tests (called Q here). Base: 58ce584e9.

## Result

- **All 16 surviving mutants are now caught, and none of them turned out to be harmless.** All 31 mutants of N/s2b-check plus 7 new ones fail at least one test: 38 of 38 (Q/logs/mut.log).
- **The 4 m deck margin no longer depends on how far records are read.** Its test fails with the old line and passes with the new one.
- **"No whole-metre LiDAR point changes side" is true between two reads, but false between the old margin and the new one.** 35 points on 14 tiles change side. No solve changed on the 20 tiles checked, and these include all 14.
- **The whole terrain3 suite passes:** 928 tests, 2 expected failures (Q/logs/suite.log). That is the 914 from before plus 14 new ones. It ran with walls.diff, both new patches, 1-weld and 2-grid.

## The two patches

| New file | Replaces | sha256 | Applies on |
|---|---|---|---|
| Q/patches/strip-foot.patch | N/s2b-measure/patches/strip-foot.patch | b3ebb9da... | HEAD with N/s2/walls.diff |
| Q/patches/covers.diff | N/s2b-covers/covers.diff | a3872955... | HEAD |

- In strip-foot.patch the walls.py part is the same as before; only tests were added.
- In covers.diff the code differs from the old patch in one line of evidence.py: `by_deck = C.grown(over, 4)` for `by_deck = over.buffer(4)`. The rest is tests.
- I applied covers.diff alone, walls.diff with strip-foot, and all five patches in two orders. Both orders of the five give the tested code.

## 1. strip-foot: 3 new tests

- **Wrong station:** stations that see nothing come first in the list, so an index error moves the crossed line to another station.
- **Skip after a lone point:** two lone points 2 m and 3 m out, with ground at 7 m. It also catches a skip of 1.5 m.
- **20 m look:** ground that begins just inside and just outside the 12 m look. It also catches 12.5 m and 11.5 m.

## 2. covers.diff: 11 new tests, and one rewritten

**Five mutants that put the old buffer back** (`grown`, `shrunk`, evidence, plan, observe).
- The old ring test used a shape on which GEOS's buffer gives no difference. The new shape is a round outline surveyed twice, 1 cm apart.
- On it the old buffer moves by over 1 mm with where the ring begins. Between two reads it moves by 2.8 mm at a 1.5 m margin and by about 0.3 mm at 4 m and at the closing of slots.
- The tests also assert that the old buffer still differs. If a later GEOS stops doing so, a test will fail and say that another shape is needed.

**Four mutants that judge the cut piece of a way.**
- For `decked`, the way and the passage cross outside the short read. This one can change a whole deck.
- For `floored`, `unread` and `grounded`, on my shapes the difference lies only within about 5 m of the read's edge. My estimate is that they would rarely matter in a solve that reads 90 m past the tile. I did not measure that, so I don't call them harmless.

**Four others.**
- No rounding at all: two surfaces 4 mm apart must become one, on whole centimetres.
- The margin of 1.0 m for 1.5 m, and raised track not carried: one test of what is carried and how far round it.
- The outline opened 10 m round a roof: a spur 0.4 m wide, 6 m from the roof, must stay.

## 3. The 4 m margin

**Two reads of each tile (100 and 150 m), all 161 tuning tiles, in the tile and 72 m round it:**

| | Old | New |
|---|---|---|
| Tiles whose outline differs by over 1 mm | 24 | 0 |
| Farthest difference | 4.8 mm | 0.0000004 mm |
| Whole-metre LiDAR points that change side (of 25.0 million) | 0 | 0 |

**Old margin against new, same read (100 m), all 161 tiles:**
- The outlines differ on all 84 tiles that have decks, by up to 5.6 cm (62_66). On 24 tiles it is over 1 cm. The likely cause is GEOS's simplifying, which may move an outline by about 1 % of the margin (4 cm).
- **35 of 32.9 million whole-metre points change side.** Neighbouring tiles' reads overlap, so some points are counted twice. By tile: 39_70 1, 52_61 1, 53_57 5, 53_61 2, 54_57 5, 54_58 7, 54_59 4, 59_66 1, 61_62 1, 61_63 1, 62_65 1, 62_66 2, 63_75 3, 64_80 1.
- The solver does not ask at whole metres. It asks a metre apart from each piece's own corner. Of 8.17 million such questions, 5 change their answer: 54_55 (1), 60_62 (1), 62_66 (2) and 63_75 (1).

**Does it change a result? Not on the 20 tiles checked.** They are the 16 tiles named above and 4 more with decks, drawn by seed (54_56, 62_63, 64_65, 68_76).
- The outlines (`over`, aloft, roofs, unseen, hide, dark, houses), the walls, and the plan's ground and decks are byte for byte equal. Walls are 13,136.1 m in both. Only `by_deck` itself differs.
- Full solves with the old and the new patches give equal mesh digests and equal route statuses in all 21 set-tiles (map metres, `weld` off).
- On the other 141 tiles no question changed its answer, and `by_deck` is used nowhere else in the solver. Their solves should therefore be equal too, but I did not run them.

## Proposed commit messages

**covers.diff**
```
Terrain V3: a cover's outline no longer depends on how far records are read

Surfaces are joined exactly and rounded once, each side of an outline is
widened on its own, a way the read cuts is judged by its whole course, and
a bridge's outline is opened only within 1 m of the roof that touches it.
The 4 m margin round decks is made the same way. Against the old margin it
moves by up to 5.6 cm; on 20 tiles no solve changed by it.
The other changes move the mesh of 28 of the 161 tuning tiles, floors by
at most 8.9 cm.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

**strip-foot.patch**
```
Terrain V3 walls: a tall wall with no line at its foot stands on its own line

A strip's high side gives way to the low side only where a surveyed line is
crossed on the way down, and a LiDAR node or two by themselves no longer end
the look across. Adds 1,156 m of wall on the 161 tuning tiles. walls.py is
not wired into the solver yet.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```
The 28 tiles, 8.9 cm and 1,156 m come from the earlier reports. I did not measure them again.

## Not done

- No gate run with the new covers.diff. The earlier gate result (0 fails, 1 open) was for the old patch.
- The 4 m margin was not checked on tile metres (grids T and T2), nor solved with `weld` on.
- The pipeline's other tests were not run.
- No place was compared with imagery, so all stay unverified. No tile outside the tuning set was read or solved.

I used at most 3 worker processes at a time. The caches are unlinked, no process of mine is running, and the worktree is unchanged. The solves, mutant copies and the old tree are deleted. Q/trees/new (the tested code), Q/tools, Q/logs and Q/out are kept.
