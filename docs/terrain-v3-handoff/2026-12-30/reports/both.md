# Round 10, lane "both": the smaller set and the staircases together

Base dbe93c04a. Nine patches in `patches/`, in order, each with its `<name>.commit.txt`. No imagery was opened: **every place is unverified**.

## Verdict: it improves. The gate still says FAIL, on 25 faults to accept by name

| 161 tuning tiles | track | street | footpath | on steps | platform edge |
|---|---|---|---|---|---|
| baseline N | 93 | 246 | 855 | 206 | 6 |
| set alone (G7) | 74 | 237 | 853 | | 6 |
| stairs alone (f2) | 93 | 245 | 721 | 136 | 6 |
| **both (run B1)** | **74** | **236** | **719** | **135** | **6** |

Footpaths go from 3.43 to 2.88 per km. The bar (0, 0, 1 per km) is not met.

- **Faults fall:** 193 clusters gone, 48 footpath clusters new or grown.
- **Streets and tracks:** no new fault. One street grew, 83_63 w375720064 (50.084732, 14.516957), 7.06 to 7.11 m.
- **Ways:** two short paths in 52_66 have a new step across their whole width (below). 30 other ways are open that were not.
- **Holes:** 30 new, 5.2 m2, the largest 0.75 m2; 59 closed, 117 m2.

Gate against N: 32 pass, 3 fail, 5 open. The fails are the new footpath faults in both tile sets, and census land over 1 m off the photo mesh, 155.2 -> 155.3 m2.
By the photo mesh footpaths are nearer over 425 m2 and further over 90, land 185 and 34, decks 104 and 0, tracks 270 and 5. No deck, street or track is over 0.5 m worse where it can judge.

## 1. The hole in the 62_64 viaduct: cured

The survey has a small rail deck of 15 m2 in the gap, but no track's axis runs in it, so no route owns it. Patch 2's strips narrow the gap to 1.4 m, and
the rule that closes such a slot gave up when the route had no *ground* in the window. The siding had been that ground by mistake; set-5
took it away. 61_64 has ground elsewhere, so there the gap was closed, and the deck ended straight at the border.

Now a slot along the strips is closed with or without such ground (a small change in `2-track-width`). It reads no LiDAR: with random heights under all decks the outline is the same.
The hole (50.087079, 14.440281) and the cut (50.087070, 14.440253) are gone. In all 163 units it changes that place only, so set-5 stays in.

## 2. Tests

- `9-subway-corner`: the old test had the passage on the side where the old rule worked too. The new one fails on the code before the patch; a second one catches floor put at an end no passage comes to.
- LiDAR under a track's added strip: a new test catches that mutant.
- The crossing's lane under a roof: that mutant reads no LiDAR today, because an earlier step (`settle`) has already taken it out. The new test switches that step off and asks that the lane and the tie still see nothing there. It catches both.
- Two tests for the slot rule. All 9 mutants of these additions are caught.
- All 31 terrain3 modules pass, 1,151 tests with the 2 expected failures the baseline has. They pass too with CI's encoding flags on a clean clone made from the patches (4 skipped there for want of data), and the modules nearest to the change pass after every single patch.

## 3. What comes only from combining: nothing bad

Of 163 units 63 are as in N, 17 as in the set, 49 as in the stairs, 34 have both. Cell by cell (over 0.1 m) those 34 are one part or the other, but for:
- 62_64, 4.8 m2: the cure above.
- 62_65 (50.089521, 14.441810), 3.7 m2: the set's deck at 194.4 over the stairs' lower floor at 188.3 (LiDAR 188.4). About 5 m of room.

No fault cluster is new or grown against both parts. Along tile borders only 54_58/54_59 is worse, 0.75 m (50.074747, 14.413679), by the stairs alone.

## To accept: asked by the gate

The street above, and 24 on footpaths, all from the stairs:

| tile | way | lat, lon | size |
|---|---|---|---|
| 53_61 | w250682926 | 50.081225, 14.410040 | 7.15 m, the checker is wrong |
| 54_58 | w168680251 | 50.074747, 14.413692 | 6.88 m, the checker is wrong |
| 69_78 | w1375602529 | 50.117845, 14.464861 | 2.41 m, stairs 1.4 m short of the path |
| 61_64 | w1317027996 | 50.086897, 14.437097 | 1.93 m, not settled |
| 61_62 | w1170982750, w1170982751 | 50.082947, 14.440123 | 1.06, 1.09 m, the photo mesh agrees with the stairs |
| 52_66 | w1177224811 | 50.092709, 14.407720 | 1.2 m step across a private wooden path 0.6 m wide |
| 52_66 | w308398985 | 50.091161, 14.405513 | 0.97 m ledge |
| 52_66 | w239794981 | 50.091617, 14.406836 | 0.63 m step |
| 52_66 | w308399017 | 50.091432, 14.405787 | 0.54 m step across a path 14 m long |
| 52_66 | w308399013, w308399053 | 50.091474, 14.405763 | 2 and 5 points |
| 57_36 | w37520083, w169334933 | 50.025019, 14.425178 | 1.05 m; 0.4 m of headroom |
| 65_64 | w919143234, twice | 50.087839, 14.453093; 50.087852, 14.453378 | 1.02 m; 3 points |
| 59_60 | w29117100, w1350786540 | 50.078860, 14.432756; 50.078748, 14.432556 | 0.4 m; 1.08 m of headroom |
| 54_54 | w927611491 | 50.064619, 14.415377 | 1.19 m of headroom |
| 61_64 | w30761380 | 50.086017, 14.439087 | 5 points |
| 57_55 | w1485728564 | 50.067510, 14.425747 | 7 points |
| 77_65 | w836922389 | 50.089187, 14.492795 | 1.2 m drop at the foot of stairs; the "way" is a plaza's outline |
| 64_64 | w1258616822 | 50.088155, 14.447952 | 1 point |
| 80_74 | w26675265 | 50.108527, 14.503884 | 1 point |

The track in 62_65 that the stairs' gate named (50.089660, 14.441916) is no longer there: the set cures it.

## To accept: not asked by the gate

The lists in `set-check/report.md` (without its first two rows, cured here) and `stairs-check/report.md` hold. The ones that matter most:

- 62_64 (50.087941, 14.442628): the floor under the bridges is 1.87 m higher over 87 m2; still open, 14.3 m of room.
- 62_65 (50.089577, 14.441901): 17 m2 open under the viaduct's edge, solid in N. Footway (50.088294, 14.443236): 8 m2 0.5 m lower.
- 61_63 (50.085780, 14.437170): tram tunnel floor 0.4 m lower over 42 m2.
- 58_65 (50.089122, 14.428006): stairs 2.7 m down into a hole where no way goes on.
- 55_57 (50.072236, 14.416961): stairs in a trough 1 m deep. (50.072092, 14.418383): stairs up to 3 m too low.
- 61_64 (50.086048, 14.439094): 5.3 m cliff at the end of a cycle bridge that isn't drawn. In N the same way breaks by 2.3 m, 3 m before it.
- 65_65 (50.089163, 14.453743): 4.7 m cliff across a mapped cycle tunnel drawn on top.
- 87_74 (50.108842, 14.528029): the largest hole, 0.75 m2.

Seen in my scans and in neither check's list: 38_67 (50.093552, 14.359595), a hollow of 2.4 m2, 0.45 m deep; 60_63 (50.083993, 14.435007), 1.8 m2, 0.7 m deep, beside a place the set's check names; 64_63 w865639360
(50.085755, 14.447370), 3 m2 now 1.9 m off the photo mesh, before 0.3.

**LiDAR under decks still moves some stairs** through the land's own solve, up to 0.91 m on a path (57_55, 50.067407, 14.425814). The land had this leak before.

Kept by the owner: the 74_71 deck is still closed (50.102352, 14.484615) and the 62_66 arches are still open; 53_56 w270463981 is as in the stairs' run.

## Not done

- No imagery. No counts for each patch alone: only for the set, the stairs and both.
- The hidden-LiDAR test of whole tiles was not repeated for the two together; the floors are those of the parts.
- The full pipeline suite was not run, only terrain3.
- `verdict.py` was solved with the CRLF copy the cache needs; it is in no patch.
