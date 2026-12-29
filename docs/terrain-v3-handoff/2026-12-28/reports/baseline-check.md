BASE-CHECK is done. **H is a sound baseline and the reach-end fix is ready to commit. The explanation of H's biggest street group does not hold, and that changes what to work on next.**

I could not break the counts, the gate or the fix. Every place is unverified: I opened no Google Maps or Street View. The photo mesh covers the region tiles only.

## 1. H solved again: holds
- I solved 10 tiles from my own archive of a43d0caa2: 68_76, 62_65, 60_63, and by my seed 59_63, 59_59, 57_55, 62_62, 50_76, 65_64, 54_56.
- All 10 have the same triangles, owners, street profiles and full report as the kept H.
- In the kept trial without the weld (run C), all six solves have U's mesh. So the two names and the three small footpath growths do come from the weld alone.

## 2. Gate U to H from the kept solves: holds
- I judged, measured, drew and gated all 163 units of both runs again. The gate text is identical: FAIL, with 33 pass, 3 fail, 4 open.
- Every report, measure and photo mesh result equals the kept one, for both runs.
- The totals recount to 94 track, 269 street, 860 footpath and 6 platform edge clusters, with 3.45 footpath clusters per km.
- The two names are the only ones asked for:
  - **68_76 w537653024:** goes from 2 points, 0.49 m off, to 49 points, 0.97 m off.
  - **62_65 w851815920:** goes from 32 to 34 points, and its worst point is unchanged.
- The 4 m2 allowance clears only the land item (+0.1 m2). The footpath item (3 m2 nearer, 5 m2 further) still fails, and nobody has accepted it.
- BASELINE says the owner accepted both names. I found neither name in PLAN.md or the docs/terrain-v3-c*.md files, and I looked no further.

## 3. Causes of 40 street faults by hand: partly refuted
I drew 40 of the 269 street clusters by my own seed. I read the reports, the solver's readings and the meshes, and drew plans of 10. The rule's group holds for 26 and fails for 14.

| Rule's group | In my 40 | Holds | What I found otherwise |
|---|---|---|---|
| Solver's height is off its own readings | 14 | 3 | 10: the solver follows the survey, and LiDAR agrees with the checker. 1 (63_64): the solver follows both, and the photo mesh backs the floor |
| Solver and checker go by different heights | 9 | 9 | 3 of the 9 are the same survey against LiDAR case |
| No reading near by | 1 | 1 | |
| Labels | 6 | 6 | |
| Clearance, support | 10 | 7 | 28_53: land 3 m lower cuts into the street. 79_67: a 3.6 m wall of land at its end. 53_57: a 0.8 m drop at its end |

**Why the rule fails:** it takes one median over survey and LiDAR readings together. Where the two disagree, the number of readings of each decides the group.

I then split all 174 clusters of groups 1 and 2 by source, comparing each reading with the solver at the reading's own place:

| What the solver does | Clusters | Photo mesh backs checker / floor / undecided (regions) |
|---|---|---|
| Follows the survey; LiDAR agrees with the checker | **58** | **29 / 1 / 1** |
| Is off all its readings, which agree with the checker | 33 | 12 / 1 / 3 |
| Follows all its readings; the checker is elsewhere | 33 | **0 / 15 / 5** |
| Follows LiDAR; the survey agrees with the checker | 9 | 0 / 4 / 2 |
| In between | 41 | 12 / 7 / 3 |

- **"Looks like the solver's own error" fits about 33 clusters, not 96.** The largest single cause is which source the solver trusts: 58 clusters in 42 tiles.
- With tighter or looser limits the 58 becomes 54 or 69. It stays the largest named class, though at the tighter limits "in between" is larger (62).
- In 39 of the 58, none of the survey lines the solver read is set aside by the survey verdict. Following the verdict would therefore not cure most of them. I did not trace why the checker does not use those lines.
- In the 33 where the solver follows all its readings, the checker is the first suspect.
- For track, 34 of the 43 "different heights" clusters are of that same kind. The photo mesh backs the floor in all 12 it can judge, which supports BASELINE.
- This is still a rule plus my reading. No cause was confirmed by a changed solve.

## 4. The fix: holds
- **Patch:** the sha matches. It applies to a fresh archive and, by a check only, to the worktree. It changes solid.py, terrain3_reference.py and test_terrain3_exact.py. verdict.py is untouched.
- **Suite:** 914 tests pass with the 2 expected failures.
- **Fails first:** all three new tests fail on the committed code.
- **Tiles:** 28_53 and my 10 tiles, solved with the fix, equal H in mesh and report. The kept fixed run has H's triangles in all 163 units. There are no changed tiles to repeat.
- **My 4 mutants:** three are caught. The fourth, a limit of 1e-36 instead of 1e-300, passes the three new tests; I did not run it on the rest of the suite. This is a small gap in the tests, not a fault in the patch.
- As its report says, the fix improves no cluster on the tuning tiles.

## Verdict
- **Is H a sound baseline?** Yes, for meshes, counts and gate. Do not plan from its cause groups 1 and 2; use the split by source above.
- **Is the fix ready to commit?** Yes, as it stands.

**The owner must decide:**
1. Whether to accept the two names in writing, with size and picture. 68_76 grows from 2 points to 49.
2. Whether to accept the 3 against 5 m2 of footpath. Without that, U to H stays FAIL.
3. Which source wins on open streets where the survey and LiDAR disagree. The photo mesh backs LiDAR in 29 of 31 such region clusters. I suggest a trial solve of this first, before any work on joined streets.
4. Whether to have the checker examined where the solver follows all its readings: 33 street and 34 track clusters.

## Not done
- No imagery beyond the photo mesh, no trial solve of any cause, and no sorting of footpath faults.
- No tile outside the 161. I did not run the other test files in pipeline/.

## State left
- The worktree is unchanged at a43d0caa2, and nothing was committed. My junctions are unlinked and none of my processes is left.
- For a few minutes 11 processes worked at once, not 10: 9 gate workers, the suite and the mutants. Parent processes came on top.
- I wrote no report file; this message is the report.
- Evidence is in $S/seams/next/base-check/out (`cmp.txt`, `gate-U-H.txt`, `dossier.txt`, `sources.txt`, `sources.json`, `aside.txt`, `mutants.txt`). The plans are $S/seams/next/base-check/pics/a.png and $S/seams/next/base-check/pics/b.png.
- In `sample.json` the field "n" is the cluster's point count, not its number in the sample; the order of entries is the numbering.
- Runs are in $BIG/base-check/runs.
