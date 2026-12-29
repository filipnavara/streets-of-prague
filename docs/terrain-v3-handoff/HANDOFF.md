# Terrain V3: handoff, 28 December 2026

Nothing is running and nothing is half written. Everything the owner agreed to is committed on
`terrain-v3-continue`. What is finished but waits for a decision, or isn't good enough, is in
`2026-12-28/` as patches and reports. **Those patches are not applied to the branch.**

This replaces the handoff of 27 December. The wrong file contents it reported are solved: the
cause was the computer's firmware, and since its update the same tests find none. Files written
before 28 December may still be bad, so solve again rather than trust an older kept solve.

## Where it stands against the bar

Counted on the 161 tuning tiles at a43d0caa2, a fault cluster being faults within 5 m of each other:

| | Now | Bar |
|---|---|---|
| Track | 94 clusters | 0 unexplained |
| Streets | 269 clusters | 0 unexplained |
| Footpaths | 860 clusters, 3.45 per km | 1 per km |
| Platform edges | 6 clusters | not set apart in the bar |
| Tiles with no fault | 34 of 161 | |

**The bar is not met.** The solver commits after a43d0caa2 were each judged on the tiles they change:
the last, b758dd1aa, takes two street faults away and adds none. Nobody has made a new baseline of
all 161 tiles on b758dd1aa, and that is the first thing to do.

The largest groups are heights: 96 street clusters where the solver is off its own readings, and
78 where solver and checker go by different sources. 22 of the 94 track clusters are in one place, a tram
hall in 87_73 whose axes the survey gives no height. `2026-12-28/reports/baseline.md` has the rest.

**No place has been compared with Google Maps or Street View**, except 12 disputed spots, and those
only in part. All others are unverified.

## What went in on 27 and 28 December

| What | Commit |
|---|---|
| The checker's corrections (13 patches) | up to 58ce584e9 |
| On disputed open streets either source passes | 8f54b3229 |
| Cells are welded across slivers, on by default | b980154b5 |
| Outlines of covers; street heights to the end of their reach and after a jump | a43d0caa2, 20764d684, 3e7f9d1f8 |
| The game: loading in 3 to 10 s, before 15 to 24 s; stop shelters and signs; passages lined | a696578ae, ae12b745e, ac8593cea, ff53c2710 |
| A small island in a street isn't dug down to the road below | aad4be932 |
| The strip on Wilsonova that lay 3.4 m too low (206.3, now 209.7 m) | b758dd1aa |

On b758dd1aa 2,222 pipeline tests pass with CI's own command.

## The patches in `2026-12-28/patches`

"Applies" was tried on b758dd1aa with `git apply`. None but the car park patch has been tested or
solved on that commit; most were built on a43d0caa2.

| Patch | Does | Verdict of its check | Applies |
|---|---|---|---|
| `station-2-slots` | Closes a 0.44 m² pit by Wilsonova (60_62) that stops cars | **Ready** | yes |
| `station-3-ways-out` | Roofs a passage between two subways (60_62) that was an open pit | **Ready**, a partial cure; one name to accept | yes |
| `cover-lidar` | No LiDAR is read under a cover, except by a street on its own roof. Moves no floor | **Ready** | yes |
| `car-park` | The car park of 60_63 is flat on both levels | **Ready if the owner accepts its list.** The gate says FAIL | yes; rebased |
| `heights-2-bending` | Streets may bend as much as surveyed ones do. Street clusters 269 to 247 | **Ready if 17 names are accepted.** The gate says FAIL | after `heights-1`; see below |
| `heights-1-two-stages` | Judges mistaken readings in two stages. With patch 2: streets 218, track 71 (76 before, both by patch 3's checker) | Needs a decision: 2,048 m² of street nearer the photo mesh, 3,014 m² further | yes |
| `heights-3-checker-tram-hall` | The checker reads no LiDAR in tram halls | **Not ready**: loses 2 planted faults in 30_66, and one test misleads | yes |
| `heights-4-checker-axis-held` | The checker drops axis heights no track can have | **Not ready**: silences two railway axes | after 3 |
| `walls-1`, `walls-2-strip-foot`, `walls-3-place` | Walls on the surveyed line. Not used by the solver yet | **Not ready**: meets all limits of step 2, but two walls stand for one step on 937 m, before 301 m | in this order |
| `walls-after-cover` | The three wall patches in one, to go on top of `cover-lidar` | as above | after `cover-lidar` |
| `trial-source-second-form` | LiDAR wins over some survey lines | **Don't take**: evidence of a trial | yes |
| `land-sheet-stopped` | Land as one sheet (step 4) | **Stopped**: reusable code only | no, it is for 58ce584e9 and five more patches |

- **Together:** these apply in this order: station 2, station 3, `cover-lidar`, `walls-after-cover`,
  heights 1 to 4. The car park patch goes with heights 1 to 3 and with walls 1 to 3, but conflicts
  with `station-2`, `station-3` and `cover-lidar`. Whichever goes in later has to be rebased and solved
  again. Combinations were not solved.
- **The car park patch** was rebased by hand: one line in `test_terrain3_stages.py`. Its own tests and
  four related modules pass (98 tests). The full suite and the solves were not repeated.
- **Heights patch 2 without patch 1:** the change in `plan.py` applies alone, but its tests use a helper
  that patch 1 adds.
- **Applying them:** run `git apply` at the top of a checkout. In a copy that lies inside another
  checkout and isn't one itself, it can say nothing and change nothing, so look at `git status` after.
- The `.commit.txt` files are the proposed commit messages.

## Decisions waiting for the owner

**These let finished work in**

1. **Station 2 and 3.** Accept by name footpath w1335929231 (60_62): its faults grow from 4 to 26
   points, up to 3.15 m. The open pit becomes a closed chamber nobody could reach before either. Two
   tiles, 51_17 and 69_78, can't be judged by the photo mesh. *Recommended: yes.*
2. **Car park.** Accept the ten places in `car-park-check.md`: six the gate names, and four it doesn't.
   The largest of those is a mound of about 32 m² in 60_62 that costs 25 m² of lower floor.
   *Recommended: yes, or repair the mound first, whose cause is known.*
3. **Heights: patch 2 alone, or 1 and 2?** Both cure 29 more street clusters, but move more street away
   from the photo mesh than towards it. *Recommended: patch 2 alone, with its 17 names.*
4. **May streets get slightly rougher?** Sharp changes of gradient go from 17 m of street to 122 m with
   patch 2 and 242 m with both, of 161,740 m.
5. **Cover-lidar.** It can go in as it is. Open beside it: may a roof's LiDAR move a floor below it
   (raising it 1 m moves lower floors by up to several metres); may a street on a roof read LiDAR
   where the survey has a deck too (about 85 m in 60_62 and 60_63); and may LiDAR just beside decks be read?

**These steer what comes next**

6. **Walls: repair before use?** No second wall for one step, a rule that holds behind parapets, a test
   that LiDAR under cover never places a wall. *Recommended: repair first; nothing uses them yet.*
7. **Buildings between two ground levels** (297 on 72 tiles): the best rule tried cuts half way under the
   building, but needs a limit on how far the cut runs on.
8. **Land:** accept that the one sheet stops, and go to "linked pieces", the plan's fallback, after the walls.
9. **Should a survey line last changed before 2023 still beat the 2023 LiDAR** on open ground? Of the
   survey edges that would give way in the trial, 84 % are that old. Nothing changes until this is answered.
10. **The checker's 10 m limit** when it pairs a street's two edges drops 10 of 58 clusters' pairs. Any
    change must come from the survey records alone.
11. **Tram halls:** may the checker stop reading LiDAR there, if the track's own surveyed heights count?
12. **The photo mesh as judge** between survey and LiDAR: kept as an option (`TERRAIN3_DISPUTED=photo`), off
    until the owner has judged specific spots.
13. **Checker rule C** (`checker/patches-being-repaired`, 14 there, 15 in the final set) is held.

## Going on

1. Take the decisions above that let work in. Apply in one order, solve the 161 tiles, judge once, and make
   that the new baseline.
2. Add the tests found missing: the 7 m limit where `lie` calls `reached`, and the parity test never
   reaching the `nearest` argument (both from b758dd1aa); the four gaps in the wall tests.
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

**Before a push** run the tests as `.github/workflows/ci.yml` does, on a clean `git archive`: CI turns a file
opened without an encoding into an error. Read CI's result after the push.

## What isn't here

In the reports, `$S` is the session's scratch folder, `$BIG` the folder for large runs
(`pipeline/.cache/terrain-v3-work` in the main checkout, `$MAIN`), and `$HOME` the user's folder. The solves,
logs, tools and pictures the reports name are only on the computer. Pictures made from IPR's photo mesh
are kept out on purpose, as this repository is public.

## Folders

- `2026-12-28`: the patches above and the day's reports. Where a `-check` report disagrees with the one it
  checks, the check holds.
- `plan`: the plan, its critique, the tile sets. **Still in force.**
- `gate-tools`: how the gate was run. `workflows`: the scripts of 27 December.
- **Older, kept as a record:** `stage-1`; `stages-2-3` (the weld is committed, the walls are replaced by the patches
  above, the tile-metre grid stays stopped); `underpass` and `checker` (committed, except rule C);
  `codex-fixes` (committed); `car-park` (replaced); `file-corruption` (solved).

`SHA256SUMS` covers every file here except itself, this one and `.gitattributes`:
`cd docs/terrain-v3-handoff && sha256sum -c SHA256SUMS`.
