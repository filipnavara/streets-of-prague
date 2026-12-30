# Check of the stairs lane, round 10

30 December 2026. `1-stairs.patch` and `2-subway-corner.patch` on a clean dbe93c04a, solved as run `k`, against baseline N and the previous run h1. No imagery was opened: every place is **unverified**. Nothing was repaired.

## Verdict: ready if the named faults are accepted

The numbers are true and I found no new break. The gate still says FAIL, and the owner has to accept its 25 faults and the places below. Three things to know first:

- **Patch 2 has no working test.** Its new test also passes with `afoot.py` as it was before the patch.
- **LiDAR under decks still moves some stairs,** through the land they lie on. The lane reports "nothing moved by over 0.05 m" from 6 tiles. In all 81 changed tiles 10 flights and 20 paths move by over 0.02 m, up to 0.91 m. The branch has the same leak in the land's code, but it breaks the owner's rule.
- **69_78 is a real fault in part,** not only a mistake of the checker (below).

## What holds

| Claim | My result |
|---|---|
| Solves | All 163 units solved again, all the same as f2. 81 tiles changed against N, 81 against h1, 16 by patch 2 |
| Counts, N -> h1 -> patch 1 -> both | footpath 855 -> 729 -> 725 -> 721; on steps 206 -> 139 -> 140 -> 136; over 1 m 106 -> 74 -> 74 -> 79; street 246 -> 245; track 93; platform edge 6 |
| Own grouping of the fault points | Other totals (footpath 830 -> 696), the same drop of 134 |
| Gate | FAIL, 32 pass, 4 fail, 4 open: the same text line for line |
| Tests | 29 files, 1,098 tests, all pass |
| Owner's rules | Four files touched; `expect.py` and `oracle.py` unchanged; no real ids or coordinates in the code |
| Holes, lane's tool | 26 new (4.6 m2), 53 closed (30.1 m2): the same |
| Holes, my scan (0.2 m grid) | 22 new (4.4 m2), 46 closed (29.4 m2). Against h1: 1 new (0.16 m2), 15 closed (5.7 m2) |
| Scan and follow | The same as the lane's in all 81 tiles; 392 new places without a passage |
| Patch 2 | 4 clusters gone, 5 left with 1.91 to 2.18 m of headroom, where a wall stood. No new hole, pit or ledge |
| Kept by the owner | 74_71 and 62_66: every column within 3 m is as in N. 53_56 w270463981 runs 188.6 to 192.1 m, within 0.3 m of the photo mesh |
| Last check's repairs | 65_61, 69_78 path, 54_59, 58_59, 59_61, 54_58 (two), 57_55 (two): hold. Holes at 62_65, 52_66, 64_63 and 77_65 are closed, and so is the ledge at 54_59 |

## Against the photo mesh, on the middle line

| | N -> now, median | nearer / further than N | nearer / further than h1 |
|---|---|---|---|
| Flights | 0.770 -> 0.405 m | 3,034 / 1,166 | 246 / 344 |
| Joined paths, 15 m | 0.100 -> 0.093 m | 629 / 267 | 58 / 60 |

So the gain is that of the patch as it was given. This round closed holes; it did not bring stairs nearer the photo mesh. Cliffs along the line: flights 36 -> 10, paths 51 -> 12, none new.

## Where the lane is wrong or says too little

1. **Two "unexplained" harms are none.** The photo mesh shows treetops there, and the path now lies on LiDAR:
   - 55_54 w542547559 (50.064158, 14.418233): 226.6, LiDAR 226.5; N had 228.4, the photo mesh 232 to 241.
   - 65_65 w27437426 (50.089112, 14.453760): 253.7, LiDAR 253.6; N had 255.6 to 258.5, the photo mesh 260 to 264.
2. **The 55_58 stairwell (50.073290, 14.417245) has support.** The path at its foot is at 200.9 in N, LiDAR and the photo mesh (201.0), and the street at its head is at 206.1. N had a 5.2 m cliff in that path. The photo mesh is flat only over the stairs.
3. **The 55_57 pit (50.072092, 14.418383) is not closed.** The stairs end on path w83145742, which is at 202.2 to 201.6 in the photo mesh too. What is wrong, if anything, is the last 4.75 m of the stairs, up to 3 m under the photo mesh.
4. **69_78 w1375602529 (50.117845, 14.464861).** The survey's railings run from 237.0 by 234.7 to 232.4, so the stairs do go up and the checker is wrong to keep them flat. But 28 steps are about 4.5 m, and the path at the top is at 236.0. The stairs stop at 234.6, and the path dips 1.4 m to meet them. The lower 8 m are drawn flat.
5. **61_62 (50.082947, 14.440123).** The photo mesh climbs with the stairs to 229.8 (drawn 229.6, LiDAR 228.8). So more than the 12 mapped steps speaks for them.
6. **"All new and grown clusters (47)" leaves out ten the gate tells of.** They grew by 1 to 5 cm, or by a few points, so little hangs on it: 57_55 w462183786 (50.067512, 14.425762), 63_64 w1482430550 (50.086796, 14.444738), 65_65 w27856020 (50.089220, 14.453717) and w926207415 (50.089260, 14.452096), 52_66 w308399019 (50.091561, 14.405975), 68_76 w1181266939 and w1472921991 (50.115177, 14.463690) and w679753959 (50.115029, 14.463685), 64_63 w33639763 (50.084150, 14.450229), 65_64 w34174203 (50.087853, 14.453383).

## To accept: the gate's 25

| Tile | Way | Where | Size | What one would see |
|---|---|---|---|---|
| 62_65 | track DI/1000144538072/0 | 50.089660, 14.441916 | 376 points | Nothing new |
| 53_61 | w250682926 | 50.081225, 14.410040 | 7.15 m | Right stairs to a footbridge; checker wrong, the photo mesh agrees with the stairs |
| 54_58 | w168680251 | 50.074747, 14.413692 | 6.88 m | Stairs from quay to promenade, up to 2.5 m under the photo mesh half way; checker wrong |
| 69_78 | w1375602529 | 50.117845, 14.464861 | 2.41 m | Stairs 1.4 m short of the path, which dips to them |
| 61_64 | w1317027996 | 50.086897, 14.437097 | 1.93 m | Stairs up to 196.5 in a passage; the survey has 199.2 beside their head. Not settled |
| 61_62 | w1170982750, w1170982751 | 50.082947, 14.440123 | 1.06, 1.09 m | Stairs end 0.9 m over the ground; the photo mesh agrees with them |
| 52_66 | w1177224811 | 50.092709, 14.407720 | 1.2 m | Narrow path with a step where it leaves the stairs |
| 52_66 | w308398985 | 50.091161, 14.405513 | 0.97 m | Ledge beside the path |
| 52_66 | w239794981 | 50.091617, 14.406836 | 0.63 m | Step at a joint |
| 52_66 | w308399017 | 50.091432, 14.405787 | 0.54 m | Step beside the flight |
| 52_66 | w308399013, w308399053 | 50.091474, 14.405763 | 2 and 5 points | Edges up to 0.5 m |
| 57_36 | w37520083, w169334933 | 50.025019, 14.425178 | 1.05 and 0.4 m | Ledge between stairs and plaza |
| 65_64 | w919143234, twice | 50.087839, 14.453093; 50.087852, 14.453378 | 1.02 m; 3 points | Path under the survey's height; an edge |
| 59_60 | w29117100 | 50.078860, 14.432756 | 0.4 m | Ledge at a joint |
| 59_60 | w1350786540 | 50.078748, 14.432556 | 1.08 m left | The next flight's side at chest height |
| 54_54 | w927611491 | 50.064619, 14.415377 | 1.19 m left | Ground beside the stairs |
| 61_64 | w30761380 | 50.086017, 14.439087 | 5 points | Edge beside a flight under a bridge |
| 57_55 | w1485728564 | 50.067510, 14.425747 | 7 points | A 10 m wall with stairs that are not drawn |
| 77_65 | w836922389 | 50.089187, 14.492795 | 1.2 m | Drop at the foot of the stairs |
| 64_64 | w1258616822 | 50.088155, 14.447952 | 1 point | Edge a few cm wide |
| 80_74 | w26675265 | 50.108527, 14.503884 | 1 point | The same |

The fourth FAIL line is census land over 1 m off the photo mesh, 155.2 -> 155.3 m2.

## To accept: what the gate does not name

"Pit" here is ground a walker can only leave over a step up, by my own scan: 18 new places (62.3 m2), 9 deeper (29.5 m2), 7 gone (16.8 m2). Against h1 only 1 new (2.0 m2), at 54_59 (50.076022, 14.413845), 0.7 m deep. Most are stairs or paths that now lie on LiDAR below the ground beside them.

| Tile | Way | Where | Size | What one would see |
|---|---|---|---|---|
| 87_74 | w1372757066 | 50.108842, 14.528029 | 0.75 to 1.0 m2 | Largest hole left, at the end of a path |
| 58_65 | w344865870 | 50.089122, 14.428006 | 12 m2, 2.7 m deep | Stairs down into a hole where no mapped way goes on; LiDAR has them |
| 55_57 | w842006280 | 50.072236, 14.416961 | 21 m2, 1.0 m deep | Stairs in a trough, 1.2 m or more under the photo mesh over 9 m; LiDAR agrees with them |
| 55_57 | w83145744 | 50.072092, 14.418383 | up to 3 m | See point 3 |
| 55_54 | w542547559 | 50.064158, 14.418233 | 18 m2, 2.1 m deep | Sunken path, as LiDAR has it |
| 55_54 | w255297759 | 50.064452, 14.415915 | 5 m long | Stairs up to 1.5 m over the photo mesh and 3.3 m over LiDAR |
| 59_60 | w29117100 | 50.078818, 14.432664 | 16 m2, to 2.6 m | Existing hollows about 0.5 to 0.9 m deeper |
| 55_58 | w1428765654 | 50.073290, 14.417245 | 4.4 m deep | See point 2 |
| 65_65 | w27856020 | 50.089163, 14.453743 | 4.7 m | Cliff where the lowered path meets this one, which is mapped below ground but drawn on top |
| 61_64 | w279818078 | 50.086048, 14.439094 | 5.3 m | Cliff beside a bridge whose deck is not drawn |
| 55_54 / 55_55 | w542561047 | 50.065758, 14.416378 | 0.86 m | Jump at the tile border |

Ledges over 0.4 m along mapped ways, three lines each: 110 places new, 127 gone; on the middle line 15 new, 69 gone.

LiDAR leak, worst places: 57_55 path w242021686 (50.067407, 14.425814) 0.91 m; 57_55 drawn flight w1485728565 (50.067449, 14.425710) 0.22 m; 54_55 path w974052774 (50.067401, 14.414846) 0.35 m; 61_64 path w173031095 (50.086005, 14.439124) 0.27 m.

## Made-up towns

72 in all, and N beside them.

- **Arms 1.4 to 3.2 m apart**, in steps of 0.2, as two arms, two without a wall, three, unequal, 2 m wide, and 9 m long: no break. At most 0.05 m2 without floor, median error 0.02 to 0.12 m, worst 0.51 m. Some have a headroom fault where the arms stand close. N is up to 9 m off.
- **Right:** walls at both ends, a flat street at the top, a deck over the middle whatever LiDAR has there, no survey at all, an L-turn.
- **As in N, not better:** survey 0.8 m over or under LiDAR (the path stays on LiDAR, 0.75 m off the survey); a deck over the head (1.4 m low at the top); a stairwell LiDAR does not see (stays flat).

## My mutants

19 of 32 caught by the stairs tests. Not noticed: all three changes to patch 2's rule (as before the patch, always, only at one end); the two rules on what a flight gives way to; the path on from a bridge; the ends of steps that go on from a flight; bends of 40 to 75 degrees; the survey reaching 6 m; land from 30 m or past a wall; a bridge reaching 12 m; a ladder kept in the net. Only the stairs test file was run on them.

## Not checked

Imagery. Most worth a look: 69_78, 61_64 w1317027996, the 55_57 stairs, 58_65, 55_54 w255297759. The causes of the one- and two-point faults. Faults below ground beyond patch 2's.

Files: `out/`, `tools/`, solves in `runs/k`. The data links of `tree` are removed.
