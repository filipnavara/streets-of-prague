# Check of lane "heights" (round 9)

29 December 2026, on dbe93c04a. Every place is unverified: no imagery was available. The photo mesh judged only.

## Result: not ready, neither patch

The lane's numbers are right and its main negative finding holds. But patch 1 has a fault in its fallback and does harm the report does not tell. Patch 2 takes thousands of good survey readings away from the streets without listing them, which breaks the owner's rule.

| Patch | Verdict | Why |
|---|---|---|
| 1, streets obey the verdict | **Not ready** | The idea is sound. The fallback brings back lines the old code had thrown out. It opens two holes, blocks a subway and makes 68_43 much worse |
| 2, first edge ends a street | **Don't take** | 7,950 readings in scope, on 2,395 lines, are read by no street any more and are not listed. LiDAR then wins at more places |

## Confirmed

- **Solves:** I solved and judged both versions again on all 163 units. All 163 mesh digests, all 163 reports and the photo mesh results equal the lane's, for both.
- **Counts, by my own script (161 tiles):** track 93 / 94 / 94, street 246 / 242 / 239, footpath 855 / 855 / 852, platform edge 6 / 6 / 6 (N / patch 1 / both).
- **Gate:** the same text as the lane's from my own runs. FAIL: 8 lines for patch 1, 7 for both. This shows it repeats; it is no second opinion.
- **The two groups:** 13 of 155 gone, as said (7 of 81 and 6 of 74).
- **Tests:** 1,037 and 1,043 pass, 2 expected failures each. 8 of the 11 new tests fail on the old code.
- **Rules:** no place, id or V2 height in the solver, the checker is untouched, and no LiDAR is read under cover by the new code.
- **"The records cannot tell the bad edges":** the lane tried signs one by one. I tried them all together (boosted trees, five folds by tile). To find 10 % of the bad lines, 300 lines go and 20 % of those are bad; to find 30 %, 1,812 lines go and 10 % are bad. The finding holds.
- **Roughness:** street metres with a sharp change of gradient go 122 / 119 / 123. No harm.

## Refuted or left out

1. **"The lines still count for the streets next to them" (patch 2) is not so.** `observe` gives each reading to the nearest street only. Patch 2 then deletes it there, and no other street gets it. It becomes a guess only where nothing else tells within 10 m.
   - Counted on 159 tiles (my script failed on 60_62 and 60_63): 8,159 readings go, 7,950 of them in scope, about 7 % of all.
   - The report says the list is missing, but not how much it is.
2. **Both patches move disputed street metres from the survey to LiDAR.** At the survey's height: 1,976 / 1,957 / 1,928.5 m. At LiDAR's: 671 / 689 / 719 m.
   - In 65_65, w905708558 goes over from survey to LiDAR for 36 m with patch 2. That is where two of its gone clusters are. The photo mesh sides with LiDAR there. So this gain is the owner's undecided question, answered by a side door.
3. **Patch 1's fallback can lift a street onto a line the verdict calls wrong.** The returned readings skip the old test against mistaken lines.
   - Made-up case: LiDAR unsteady for 100 m, one line 3 m up that lies on a wall. Old code: street at 0.00. Patch 1: +2.66 m. With a line 8 m up that the verdict calls a gross error: +7.84 m. The same line *in scope* is not read at all.
   - In the real tiles it is rare: 10 such guesses with patch 1, 4 of them thrown out before (55_55 w1531345769, about 1.5 m over LiDAR; the floor there moves under 0.1 m). With both: 14 and 8.
4. **A pit 3.5 m deep beside a street, and a blocked subway, from patch 1 on (59_61, 50.0810, 14.4327).** The lid over subway w52722881 is gone on 1.3 m2 (208.7 to 205.2 m). Beside it 7 m2 of the subway's floor is gone, 2.5 m of its axis. Its faults go from 21 to 34 points. The lane gives only "59_61 (1.3 m2)" and does not name the way, though the gate does.
5. **68_43 w24527394 with patch 1 alone:** 71 to 128 fault points, points with no floor 2 to 6, 0.44 m2 of floor lost. The lane says only that the gate names it. Patch 2 happens to undo it, so patch 1 alone is not the safer choice there.
6. **In the regions patch 1 raises street clusters from 153 to 155.** Its gain is all in the census tiles (101 to 95), where the photo mesh can hardly judge.
7. **More harm in 60_62 and 60_63:**
   - A lump of 2.2 m on 3.4 m2 beside the axis of w27125011 (photo mesh 207.2, now 209.5). The axis itself gets better there.
   - With both patches 8.7 m2 near bridge w348878558 rise by about 1.3 m, away from LiDAR.
   - A gap in w172856037's lower floor, 0.5 m of axis.
8. **19 places, 124 m2, moved by over 0.5 m where the photo mesh cannot judge.** Not told. The largest is 33.6 m2 in 55_58.
9. **The tests are thinner than "14 mutants, all caught".** Of my 14, 11 survive: a verdict applied to deck lines too, set-aside stretches 4 m wider, the fallback at 3 or 30 m in place of 10, the wrong street getting the guess, BY at 0.6 or 1.5 m, lines below ground standing between, trams left out of either rule, and only one of several edges counted.

Also made up: two set-aside edges near the axis with two good ones behind them. Patch 1 keeps the street on the good ones (+0.34 of +0.35 m). With patch 2 none is read and the street falls to LiDAR (0.00). A near line without any height does the same.

## The hole in 62_65

Confirmed: 0.81 m2, 5 points with no floor, 50.08840, 14.44297, from patch 1 on. I did not trace it further.

## Faults over the gate's limits

**Patches 1 and 2 (6 names):** 62_65 w479088381 (50.08840, 14.44297); 60_62 w27125011, 3.51 to 3.70 m; 60_62 w1559310804, 0.48 to 0.61; 55_55 w114190349, 0.81 to 0.83; 55_58 w26576830, 0.49 to 0.59; 60_63 w316285858, 0.41 to 0.52.

**Patch 1 alone (7 names):** 68_43 w24527394 (50.04056, 14.46425); 62_65 w479088381; 60_62 w27125011, 3.51 to 3.71 m, and w1559310804, 0.48 to 0.60; 55_58 w26576830, 0.49 to 0.59; 61_64 DI/1000144536299 and DI/1000144536300 (50.08717, 14.44013), 10.14 to 10.22 and 10.23 m.

**Left open by the gate:** street and track faults that grew by up to 0.05 m (4 and 8 with patch 1); footpaths 59_61 w52722881 and, with both, w1554878793.

**New and under 0.5 m:** 55_58 w1530757206, 51_41 w888717602, 55_78 w31172082, 63_61 w4629932, 65_62 w128493053, 65_63 w4629540, 62_60 w388709933, 60_62 w1559310804 (parted). Not told by the lane: 87_73 w1461343445 grows from 0.36 to 0.46 m, 1 to 4 points.

**Over 0.5 m worse by the photo mesh (both):** 59_61 0.03 to 3.54 m; 60_62 0.17 to 2.34; 60_63 0.48 to 1.22; 63_64 0.37 to 0.95; 55_58 0.03 to 0.93; 53_56 0.59 to 1.14.

## For the owner's question

Of 166 lines over 0.35 m off LiDAR where the photo mesh can be read, it is also over 0.3 m off the line at 149. This supports the lane's view that the question matters most. I did not check its estimates of what each answer would give.

## Not done

- The lane's single-street refits (causes of the 155, the owner-question table) were not repeated.
- "Nearly all from one verdict reason" was not checked.
- The scans for pits and lost floors ran on 14 tiles (both) and 9 (patch 1); the walk along every mapped way ran on all.
- No repair was tried.

## Files

`runs/C1`, `runs/C2`, `out/gate-N-C1.txt`, `out/gate-N-C2.txt`, `logs/scan*.log`, `logs/walk*.log`, `logs/lost.log`, `logs/spares*.log`, `tests/made_up.py`, `tools/mymut.py`. Both trees are unlinked, no process of mine runs.
