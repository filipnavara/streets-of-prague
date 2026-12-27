# Adversarial check of step 1c (the checker's rules)

X = $S/seams/next/s1c-check. My scripts are in X/tools, output in X/out and X/logs. I used my own code and seeds.
HEAD means d20026251. "New" means patches 01 to 13. I committed nothing, solved nothing and only read the worktree.

## Verdict

**Don't commit patch 05 (rule A) as it is. One small defect blocks it.** Everything else I tried held.
No planted fault was lost, and the patches, the suites and the builder's cluster lists all check out.

## Blocking defect: some undrawn deep walks are called clean and drop out of the count

**Case: census tile 76_39.**

| Way | Length | HEAD | New | What the build says |
|---|---|---|---|---|
| w170323681 (`tunnel=yes`, `level=-2`, note "podchod metra") | 18.0 m | fault, +4.02 m, 20 points | **clean** | UNRESOLVED: more than a storey down |
| w316093315 (`tunnel=yes`, `level=-2`) | 3.9 m | fault, +4.65 m, 9 points | **clean** | the same |

- Nothing is drawn for either way. The only surface there is open ground at 300.5 to 300.7 m, with nothing over it.
- The tunnel w328907225, which joins both, is correctly told as "absent". So one passage gets two answers.
- The new checker mentions these two ways nowhere: not as absent, not as a fault, not in the metres.
- This breaks "an undrawn walk is told once, with its metres, and stays in the count". It also breaks the listing in commit 27d1922b8, so it matters whichever way that question goes.
- The builder's own list (`s1c/out/rest.txt`, line 74) has w170323681 as "way now quiet". The report still says no vanished cluster is known to be real and hidden.

**Cause.** `reached()` lets a path in the open lead onto a deep walk. The walk then takes its expected height from that path, so the ground fits, and `judge` puts it in `lying` and calls it clean. `bare()` catches this only where the surface is a street.

**The same cause, without a loss against HEAD**
- w1409995295 is "absent" in 59_61 and "clean" for its last 3.9 m in 59_60.
- In 61_65, seven walks mapped at level -4 (about 85 m) are "clean". The build draws none of them. Six also carry a "solid under a deck" label, so only w324755522 (18.3 m) is told nowhere. The ground there may really be their floor: unverified.

**A mend I tried on six tiles** (X/tools/trial.py): a deep tunnel walk that lies on the top surface for over 2 m is absent.
- 59_60, 61_65 and 76_39 each gain one footpath cluster. The two ways above are told as absent.
- 59_61, 60_62 and 55_59 don't change.
- It needs a unit test and a run over all tiles, which I did not do.

## What I confirmed

**Patches and suites**
- All 14 patches apply in order on a fresh archive of d20026251 with core.autocrlf=true. Patches 02 to 13 apply on 7447c3955. verdict.py keeps its bytes.
- Whole suite: 794 tests pass on 01 to 13, 797 with rule C, and **794 on 7447c3955 with 02 to 13**, which the builder had not run. Each has 2 expected failures.

**The builder's reports.** I judged all 396 tiles again with both checkers. The features equal the builder's in every tile. `measures --reports` gave the same features on two tiles.

**Coverage.** Apart from the walks now told as absent, no route that HEAD judges lost its expected height. The allowed error grew on 9 walks (96 m) and shrank on 600 (7.4 km). No street or track got a larger allowance.

## Planted faults: 500, none lost

They lie in 120 tiles the builder did not plant (seed 20260991). Most move a whole object, not a 24 m piece. That is harder to notice, because the only steps are at the object's ends. Changes: removed, or 0.45 to 1.7 m up or down.

| Kind | Planted | HEAD tells | New tells |
|---|---|---|---|
| Whole street | 203 | 199 | 199 |
| Whole track | 30 | 27 | 27 |
| Whole tram way | 23 | 22 | 22 |
| Whole flight | 35 | 34 | 34 |
| Whole passage, floor only | 56 | 55 | 56 |
| Whole passage with its ceiling | 56 | 55 | 56 |
| 12 m of a covered way | 84 | 81 | 81 |
| Lowered tunnel ceiling | 13 | 13 | 13 |
| **All** | **500** | **486** | **488** |

- The passage rows are the same 56 places planted twice, so there are 444 separate places.
- "Told" means a new or worse point anywhere in the tile. Within 6 m of the plant the numbers are the same.
- In some plants a route that HEAD blames is not blamed by the new checker. In those I read, it was the way crossing above, and the blame had moved to the way that was planted. That is what rule X intends.

## Vanished clusters

**The sample.** 25 outside the station tiles, seed 4711: 8 "order" faults and 17 others. I wrote my own evidence for each and had not read the builder's verdicts, except the first entry of its sample. I knew the rules, so this is only partly blind.

| My verdict | Number | Sample numbers |
|---|---|---|
| Not a fault of the way blamed; the lower way is told | 7 | 1-5, 7, 8 |
| Way not drawn, now told as absent | 7 | 9, 11, 12, 16, 18, 20, 22 |
| Way still told elsewhere | 5 | 10, 14, 15, 17, 23 |
| Floor is there and agrees with the new height | 4 | 6, 19, 24, 25 |
| Not settled | 2 | 13, 21 |
| Real and hidden | 0 | |

- The two unsettled ones are one passage in 55_59. Its floor is at 198.96 m and the new checker expects about 197.45 m. That is within its allowance and HEAD's. Several step counts there are impossible.
- **All vanished "order" faults** (132 places): the lower way is told as absent in 86, told at the place in 43 and elsewhere in 1. In 2 (59_60) it has its own floor. This agrees with the builder.
- **The blocking case is not from the sample.** I found it by listing every deep walk that the new checker calls clean.

## Mutants: 18 written, 14 caught, 4 survive

I ran the checker, gate, parity and build tests on each. The four survivors were run again one at a time.

| Survivor | What no test notices |
|---|---|
| M2 | Rule M tells a step between two hidden floors only from 0.70 m, not 0.35 m |
| M3 | A whole hidden floor is told only if all its flights disagree, not most |
| B2 | A floor counts as covered with 0.3 m over it, not 1.8 m |
| X1 | Blame moves to the lower way even when the upper way is itself wrong |

X1 matters most: with that slip a wrong street could be told as a footpath fault, which the gate weighs less strictly. The code is right today; add a test for each.

The gate tests gave false failures when I ran nine copies at once. They pass alone. I did not trace why.

## Place-specific rules

None. The code has no tile, way number, coordinate or place name except tile names in a usage line.
Rule H applies to six streets in the 396 tiles, all closed to vehicles and with a tram track along them.

## Smaller points

- The gate's checker name leaves out `sources.py`, from which expect.py takes `NO_EDGE`. A change there would not be noticed.
- Rule C contradicts a written test. Holding it back is right.
- **Undrawn deep walks:** my task says this is undecided. Commit 27d1922b8 records an owner's answer of 27 December: listed with metres, not faults. The owner should confirm which holds.

## Not done

- No Google Maps, Street View or other imagery beyond the cached photo mesh. The census tiles 76_39, 74_71 and 52_66 have no photo mesh in the cache. **Every place here is unverified.**
- I did not check the builder's per-rule table or judge its new false alarms (64_60, 61_65, 52_66, 76_39).
- Rule C got only the suite, no plants. No solve other than G was tried.
- My data junctions are removed, so the tools need the data linked again. No process of mine is running.
- At the end the worktree showed changes that aren't mine (`docs/terrain-v3-city.md`, `corridors.py`, `trace.py`, `test_terrain3_lows.py`). It was clean when I started. I left them alone.
