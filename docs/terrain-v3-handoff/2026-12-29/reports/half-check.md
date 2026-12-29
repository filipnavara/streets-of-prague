# Check of trial "half": old survey lines count half against LiDAR

29 December 2026, own clone of dbe93c04a with the trial's patch. No imagery was opened: **every place is unverified**. Nothing was repaired.

(This file was meant for `r9/half-check/report.md` on B:. A session guard refused the write there, so it is here. All other files are in `$BIG/r9/half-check`.)

## Result

**The numbers hold. The case for the rule does not.** I agree with the trial that the patch should not go in, and I would go further: the date of a line is not a good reason to trust it less.

- All 163 units solved again with the switch on: the same mesh, faults and disputed metres as the trial's, on every one.
- All 163 solved again with the switch off: the same as baseline N on every one. The trial had shown this on 8 tiles.
- The trial says "the date does carry something". My control runs say it carries almost nothing (next section).

## The date does not tell bad lines from good ones

I solved all 163 units twice more, with only the dates changed:

| Which lines count half | Readings on them | Street clusters | Photo mesh, street m2 nearer / further | Ratio |
|---|---|---|---|---|
| none (N) | | 246 | | |
| last changed before 2023 (the trial) | 86,622 | 226 | 4,201 / 562 | 7.5 |
| last changed in 2023 or later (control) | 20,114 | 241 | 1,413 / 154 | 9.2 |
| all of them (control) | 106,736 | 218 | 5,445 / 627 | 8.7 |

(Readings: all level-0 survey readings of that age on streets, inside the tiles. Not all of them lie on open, steady ground.)

- **Newer lines gain as much per reading as old ones**: 5 clusters for 20,000 readings, against 20 for 87,000. What helps is trusting the survey less, not trusting old lines less.
- **On the lines themselves** (region tiles, open ground, 107 km sampled): 5.1 % of the old metres and 3.8 % of those from 2023 on are over 0.35 m off LiDAR. The bulk import of 9 March 2008 is no worse than the rest (4.8 %).
- **The height class tells more than the date:** 6.7 % for class 5, 2.0 % for class 3. That is still far too weak for a rule.
- **The photo mesh cannot settle it.** Where a line is over 0.35 m off LiDAR and the mesh can be read, it sides with LiDAR on 2,298 of 2,300 m of old lines, and on 380 of 380 m of lines from 2023 on. It never backs a newer line, even though some of those places may have been rebuilt since. So "the photo mesh backs the change" says little more than that two surveys of 2023 agree. It does show that these lines did not match the street of 2023.

## Confirmed

| Claim | My finding |
|---|---|
| Clusters | Same, from the reports: track 93 / 93, street 246 / 226, footpath 855 / 854, platform edge 6 / 6. My own count leaves out labels without points: street 231 / 211 |
| 32 gone, 12 new | 32 gone. I get 11 new, plus one that only parted. 16 of the 32 had 1 to 3 points |
| Judged by the survey alone, 319 to 329 | Same. The fault points fall, though, from 6,600 to 6,491, which the trial does not say |
| 6 cures only by the either-height rule, 6 more lean on it | Same: 6 and 6; 20 are clean by the survey too |
| Photo mesh areas | The gate's figures repeat exactly. My own script, which also counts floors still over 0.3 m off: 4,201 nearer, 562 further, 2,208 cannot be judged |
| Gate | FAIL, 31 / 3 / 6, same text |
| Date field | `DatumZmeny` read again from all 57 packages: 1,242,563 ids, none without a date, no difference from the trial's table |
| No leak onto decks, covers or other routes | Checked against the raw records. Of 83,590 readings none lies on or under a survey deck or on a mapped bridge, tunnel or covered way of its own street. One lies under another street's mapped bridge (60_61, the street moves 0.009 m); 6 line points touch a building's edge. No track, tram or path axis moves by over 0.1 m, and no street on a survey deck does |
| Tests | 1,052 pass, 2 expected failures |

## Refuted or left out

1. **"The date does carry something."** See above. The trial had no control, so it could not know.
2. **"None of those crosses 2023" is wrong.** 861 rows were entered in 2023 or later and carry an earlier date of change. 18 of the halved lines are such (133 readings, mostly 55_58, 52_56 and 55_57). By their entry date they would keep full weight. The effect is small.
3. **64_65 w514033040 does not tip away from LiDAR.** Over most of its length it moves towards it: mean distance 1.85 to 1.63 m, and 1.89 to 1.64 m from the checker's height. Only about the lowest 10 m get worse. The street stays up to 4 m too low either way. For 55_78 w31172082 the trial is right (0.46 to 0.52 m from LiDAR).
4. **"Roughness improves" is true of the axes only** (I did not repeat that figure). On the street surface, steps between neighbouring cells in the regions go from 2,545 to 2,616 m (over 0.1 m) and from 356 to 343 m (over 0.5 m). In the census tiles they fall slightly.
5. **A second step in 58_60**, at (-2593, 2051): at the street's edge the floor now drops 1.05 m within a metre (220.81 to 219.76), where N had 0.12 m. The trial lists the spot only as 8.4 m2 further from the photo mesh.
6. **A longer step in 62_59**, at (-1646, 1895): 14 m of new step beside w27854232. The street's outer strip is lifted 0.7 m over ground that already lay too high, and is now up to 3 m over LiDAR.
7. **59_61 gets worse overall:** 172 m2 of street nearer the photo mesh, 196 m2 further. No other region tile is clearly negative. Not told.
8. **More hollows than told:** the trial's own scan finds 81 m2 in 31 places up to 5 m wide. The report gives the 10.5 m2 up to 2 m wide and one hollow of 20 m2. The next largest is 13.6 m2 in 55_78 (-3361, 6636).
9. **261 m2 of moved street lie over 0.3 m off the photo mesh both before and after.** They are in the gate's file but not in the report.

The gain is also uneven: 63_63 alone gives a fifth of the area that comes nearer, and 5 of the 20 clusters.

## Newer lines given up on the way

The rule should leave lines of 2023 and later alone, and nearly does: 13 of their 20,114 readings were obeyed in N and are now over 0.3 m off. Places: 94_70 (6 readings, line of May 2023, now 0.49 m off), 55_58 (3, August 2023, 0.66 m), 63_63 (3, June 2023, 0.40 m), 64_63 (1, September 2024, 0.31 m). In 55_58 this is the street that falls by 0.5 m, so there a newer record loses to LiDAR.

## Made-up cases

All on flat ground, LiDAR at 0.

- Two old edges 0.38 m up: the street goes from 0.38 to 0.36. The rule hardly acts where old lines agree.
- One old edge alone, 0.1 to 0.38 m up: the axis lies on LiDAR with and without the rule.
- Rebuilt street, a 2024 edge 0.38 m up and an old edge still at 0: 0.18 to 0.17.
- A deck 0.38 m up between old edges: the deck does not move.
- Old edges on one half, 2024 edges on the other, or a passage under a house: no new kink.

So the large moves in the real tiles most likely come from fits that were already balanced between two heights, where a small change tips them. That makes the result hard to predict.

## Mutants

18 of my own, 7 caught. The 11 that pass include: the rule on traced stretches, on stretches without a height, and on lines of any level; the entry date in place of the date of change; LiDAR steady to 0.4 m in place of 0.8; the halving done without the test that drops wall tops; the line's place 1 m off; a wrong place in the list. Some may change nothing in practice, as other checks cover for them, but the choice of date field has no test at all.

## Is it worth giving up "the survey wins" for these lines?

**No, not on this evidence.**

- **For it:** streets do come nearer the surface of 2023, there is no leak, and the old lines that gave way did not match the street of 2023.
- **Against it:** the gain is 20 of 246 clusters, 16 of the 32 cures are 1 to 3 points, and by the survey alone the count gets worse (319 to 329). With the photo mesh as the checker's judge it is 316 to 314: 10 fewer in the regions, 8 more in the census tiles, where there is almost no mesh and the survey's height stays. New steps of about 1 m appear on streets.
- **The reason given does not hold.** The rule was meant to catch lines that are out of date. Newer lines behave the same, so it catches "survey and LiDAR disagree", which is the question the owner already decided.

If the owner wants to look at this again, the honest question is whether LiDAR should count for more against all survey lines on open ground. The control gives 218 clusters for that, with the same weakness: only sources of 2023 speak for it. I judged that run by counts and areas only, without a gate or scans. Looking at a few places on newer imagery would say more than another run.

## Not done

- No place compared with Google Maps or Street View. No held-back tile solved or looked at.
- The walk along mapped ways, the comparison with the estimate and the Jiraskuv most figures were not repeated.
- The lump in 60_62 is confirmed (207.3 to 209.6 m) but not traced; the hole in 68_43 was not looked at.
- For a while about 16 of my worker processes ran at once, over the limit of 12, while counts ran beside a solve.

## Files

In the lane folder on B:: `runs/HALF`, `runs/OFF`, `runs/PNEW` (newer lines halved), `runs/PALL` (all halved), `runs/survey-*`, `runs/photo-*`; `out/` (dates, date2, leak, leak2, mym, gate); `tools/`; `tests/made_up.py`; `logs/`. The tree is unlinked.
