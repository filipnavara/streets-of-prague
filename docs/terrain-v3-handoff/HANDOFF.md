# Terrain V3: handoff, 30 December 2026

**Paused on 30 December, after round 10. Start with [the round's notes](2026-12-30/round-10.md):** nine commits went in, the
161 tuning tiles were solved again with them, and that is the new baseline. The notes say what was accepted with
them, what stayed out and what comes next. [Round 9's notes](2026-12-29/round-9.md) have the background.

**Later on 30 December** the owner took the `labels` patch (item 11 below, first half). It moves no height: all 161 meshes
are byte for byte those of B1, judged by the same checker. Track counts 66 clusters for 74, and the fallback 568.3 m for 922.5;
the four tiles that change are 52_54, 52_55, 54_58 and 69_78. That run, **L1**, is the baseline now.

Nothing on the branch is half written. The folders of 28, 29 and 30 December hold patches too. **Don't apply those files as they
are**: what was good of them is in the commits, and the rest isn't ready or waits for a decision.

Kept solves and other files written before 28 December may hold wrong contents (`file-corruption`, solved
since), so solve again rather than trust an older one.

## Where it stands against the bar

Counted on the 161 tuning tiles with the solver of 9fb2d0270 and the labels commit after it, a fault cluster being faults within 5 m of each other:

| | Before (dab490ef6) | Now | Bar |
|---|---|---|---|
| Track | 93 clusters | 66 (74 before the labels) | 0 unexplained |
| Streets | 246 clusters | 236 | 0 unexplained |
| Footpaths | 855 clusters, 3.43 per km | 719, 2.88 per km | 1 per km |
| Platform edges | 6 clusters | 6 | not set apart in the bar |
| Tiles with no fault | 36 of 161 | 36 | |

**The bar is not met.** The causes below were counted before round 10. Two groups of heights make up most of the street clusters: 81 where solver and checker go by
different sources, and 74 where the solver is off its own readings (96 before). 25 of the 66 track clusters are in one
tile, 87_73, most of them in a tram hall whose axes the survey gives no height. Open streets meet the bar against the photo
mesh in both regions (p95 0.30 and 0.19 m). Decks don't: 6.3 and 18.9 % of their area is over 0.5 m off.
`2026-12-29/baseline.md` has the rest.

**Few places have been compared with Google Maps or Street View**: 12 disputed spots, those
only in part, and the ones listed in the notes of rounds 9 and 10. All others are unverified.

## What went in from 27 to 30 December

| What | Commit |
|---|---|
| The checker's corrections (13 patches) | up to 58ce584e9 |
| On disputed open streets either source passes | 8f54b3229 |
| Cells are welded across slivers, on by default | b980154b5 |
| Outlines of covers; street heights to the end of their reach and after a jump | a43d0caa2, 20764d684, 3e7f9d1f8 |
| The game: loading in 3 to 10 s, before 15 to 24 s; stop shelters and signs; passages lined | a696578ae, ae12b745e, ac8593cea, ff53c2710 |
| A small island in a street isn't dug down to the road below | aad4be932 |
| The strip on Wilsonova that lay 3.4 m too low (206.3, now 209.7 m) | b758dd1aa |
| A 0.44 m² pit by Wilsonova that stopped cars (`station-2-slots`) | 7985c24ab |
| A passage between two subways is roofed, not an open pit (`station-3-ways-out`) | b3feede4f |
| No LiDAR is read under a cover, except by a street on its own roof (`cover-lidar`) | 65a33ceee |
| Streets may bend as much as surveyed ones do (`heights-2-bending`, without patch 1) | ea47d8442 |
| The car park of 60_63 is flat on both levels (`car-park`) | dab490ef6 |
| Two tests of the caches no longer fail now and then | dbe93c04a |
| Round 10: decks' rims, tracks' width, level crossings, tunnel floors, a siding, platform slots | 092a3d347 to 5a57429ed |
| Round 10: mapped staircases have a height of their own, and corners below ground are floor | 08e4d1248, 9fb2d0270 |
| A fallback is told where the height is missing, not over the whole route (`labels`) | cd11dae3a |

On 9fb2d0270 all 2,438 pipeline tests pass with CI's own command (17 skipped, 1 expected failure).

## The patches in `2026-12-28/patches`

Five of them are in now: `station-2-slots`, `station-3-ways-out`, `cover-lidar`, `heights-2-bending` and `car-park`. They
were merged by hand, so the commits hold and not the files. "Applies" was tried on dbe93c04a with `git apply`.
None of the rest has been tested or solved on that commit; their figures are from a43d0caa2.

| Patch | Does | Verdict of its check | Applies |
|---|---|---|---|
| `heights-1-two-stages` | Judges mistaken readings in two stages. With patch 2: streets 218, track 71 (76 before, both by patch 3's checker) | Needs a decision: 2,048 m² of street nearer the photo mesh, 3,014 m² further | its change to `fit.py` does, its tests don't |
| `heights-3-checker-tram-hall` | The checker reads no LiDAR in tram halls | **Not ready**: loses 2 planted faults in 30_66, and one test misleads | yes |
| `heights-4-checker-axis-held` | The checker drops axis heights no track can have | **Not ready**: silences two railway axes | after 3 |
| `walls-1`, `walls-2-strip-foot`, `walls-3-place` | Walls on the surveyed line. Not used by the solver yet | **Not ready**: meets all limits of step 2, but two walls stand for one step on 937 m, before 301 m | no; take `walls-after-cover` |
| `walls-after-cover` | The three wall patches in one, to go on top of `cover-lidar` | as above | yes |
| `trial-source-second-form` | LiDAR wins over some survey lines | **Don't take**: evidence of a trial | no |
| `land-sheet-stopped` | Land as one sheet (step 4) | **Stopped**: reusable code only | no, it is for 58ce584e9 and five more patches |

- **Together:** `walls-after-cover`, then heights 3 and 4, apply one after the other. Combinations were not solved.
- **Applying them:** run `git apply` at the top of a checkout. In a copy that lies inside another
  checkout and isn't one itself, it can say nothing and change nothing, so look at `git status` after.
- The `.commit.txt` files are the proposed commit messages.

## Decisions waiting for the owner

Accepted on 29 December: the four recommended patches (the two station ones counted as one), with the faults named in
`heights-check.md` and `car-park-check.md`, and footpath w1335929231 in 60_62. Told afterwards and not on those lists: a
few small growths, in `2026-12-29/baseline.md`. The heights patch also takes sharp changes of gradient
from 17 to 122 m of street, of 161,740 m.

1. **Heights patch 1 too?** Without the four patches, 1 and 2 together left 218 street clusters where 2 alone left 247. But they
   move more street away from the photo mesh than towards it, and sharp changes of gradient go to 242 m.
   *Recommended: not as it is.*
2. **Beside `cover-lidar`:** may a roof's LiDAR move a floor below it (raising it 1 m moves lower floors by up to several
   metres); may a street on a roof read LiDAR where the survey has a deck too (about 85 m in 60_62 and
   60_63); and may LiDAR just beside decks be read?

**These steer what comes next**

3. **Walls: repair before use?** No second wall for one step, a rule that holds behind parapets, a test
   that LiDAR under cover never places a wall. *Recommended: repair first; nothing uses them yet.*
4. **Buildings between two ground levels** (297 on 72 tiles): the best rule tried cuts half way under the
   building, but needs a limit on how far the cut runs on.
5. **Land:** accept that the one sheet stops, and go to "linked pieces", the plan's fallback, after the walls.
6. **Answered on 29 December: the survey stays first**, also where a line is older than the 2023 LiDAR. Two
   trials at half weight were dropped.
7. **The checker's 10 m limit** when it pairs a street's two edges drops 10 of 58 clusters' pairs. Any
   change must come from the survey records alone.
8. **Tram halls:** may the checker stop reading LiDAR there, if the track's own surveyed heights count?
9. **The photo mesh as judge** between survey and LiDAR: kept as an option (`TERRAIN3_DISPUTED=photo`), off
   until the owner has judged specific spots.
10. **Checker rule C** (`checker/patches-being-repaired`, 14 there, 15 in the final set) is held.
11. **From round 10:** the new fallback labels: *taken on 30 December*, see the top. Still open: may a siding's own height be read from LiDAR close beside a deck, as it is today?

## Going on

1. Go on in the order of round 10's notes, **the LiDAR leak beside decks first**. Compare every change with its baseline, run B1.
2. Add the tests found missing: the 7 m limit where `lie` calls `reached`, and the parity test never
   reaching the `nearest` argument (both from b758dd1aa); the four gaps in the wall tests. In `afoot.subways`, a
   passage between two subways that is mapped as two or more ways can still be partly cut open, depending on their order.
   No real place is known. Judging joined passages as one fixes it in a trial.
3. Repair the walls, then the land as linked pieces: steps 4 and 5 of `plan/PLAN.md`. Its steps 6 to 11
   come after, and exact seams between tiles are only in part B.
4. Known and open near the main station: subway w431095424 is drawn for 36 of its 94 m; the ramp
   w121243364 has a step of up to 4.8 m along 205 m; two openings beside deck w27124955; bridge deck
   w1393474695 (60_63) isn't drawn. Elsewhere: the false roof in 55_59 and the Muzeum walkway.
5. In the game: 79 of 246 shelters may stay solid once broken; way/923139371, way/31777522 and
   relation/12301750 can be walked through; about 0.5 % of random spots are pockets one can't leave.
6. From the list of 22 December, not looked at again since: white wedges and cut rails where solved ground meets
   the old map; parapets, the pale strip on platform edges, small gaps at the top of stairs; trees and furniture
   standing at V2's heights; the paths under "Still wrong or missing" in `../terrain-v3-review.md`; Výstavní.

**The rules stay:** no fixes for single places, no V2 heights in the solver, no city build or deployment,
no LiDAR under decks, roofs or in tunnels. The held-back tiles in `plan/tiles.json` must not be solved or
looked at. The gate refuses to compare runs judged by different checkers.

**The caches' weak spot:** `build_cache.identity` knows a file by size and times. Two writes of one size at the same moment
can look alike, so a change can be missed. Not fixed: the code is part of the caches' keys, and changing it makes them all out of date.

**Before a push** run the tests as `.github/workflows/ci.yml` does, on a clean `git archive`: CI turns a file
opened without an encoding into an error. On Windows add `-c core.autocrlf=false` to `git archive`, or a cache test fails on line
ends. Read CI's result after the push.

## What isn't here

In the reports, `$S` is the session's scratch folder, `$BIG` the folder for large runs
(`pipeline/.cache/terrain-v3-work` in the main checkout, `$MAIN`), and `$HOME` the user's folder. The solves,
logs, tools and pictures the reports name are only on the computer. Pictures made from IPR's photo mesh
are kept out on purpose, as this repository is public.

## Folders

- `2026-12-30`: round 10, the baseline now, with its reports and the patches that stayed out.
- `2026-12-29`: the baseline before, and round 9. Its `set-` and `stairs` patches are replaced by round 10's commits.
- `2026-12-28`: the patches above and the day's reports. Where a `-check` report disagrees with the one it
  checks, the check holds.
- `plan`: the plan, its critique, the tile sets. **Still in force.**
- `gate-tools`: how the gate was run. `workflows`: the scripts of 27 December.
- **Older, kept as a record:** `stage-1`; `stages-2-3` (the weld is committed, the walls are replaced by the patches
  above, the tile-metre grid stays stopped); `underpass` and `checker` (committed, except rule C);
  `codex-fixes` (committed); `car-park` (replaced); `file-corruption` (solved).

`SHA256SUMS` covers every file here except itself, this one and `.gitattributes`:
`cd docs/terrain-v3-handoff && sha256sum -c SHA256SUMS`.
