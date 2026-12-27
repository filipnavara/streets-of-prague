# Adversarial check of the parity repair, the rails cure and the fault classes

W = $S/seams/next/s1b-check. Base: HEAD d20026251 and today's kept solve (G), nine station tiles. My scripts are in W/tools, their output in W/out. The worktree was only read. No solve was run.

## Verdict

- **Parity: confirmed.** The three faults are mended. `exact()` still does not look at five things (section 1). One matters for step 2: a tile that gives both verdicts for one line is not told.
- **Rails: confirmed.** Cause and cure hold with my own reader. The patch can go in now, after the suite is run once more on the final version.
- **Classes: the counts are right and most verdicts hold.** I agree with 17 of 20 clusters in my own sample. Wrong or overstated: the tram tunnel's headroom is not a fault; one "false label" hides a floor that looks too low; refusing O1 costs more than stated; the Muzeum floor is proven only at one end.

## 1. Parity

**Confirmed**
- The patch has the stated checksum and applies. All 45 tests pass. The 13-edge table comes out identical, line for line.
- I planted differences on all 13 real edges, with each pair first made equal:

| Planted | Times | Not told |
|---|---|---|
| Piece of wall line lost, 0.1 to 6 m | 234 | 0 (told 0.04 m short each time) |
| Piece of wall line with the other verdict | 234 | 0 (same) |
| Places of a route lost, not routed, other support, level or status | 1,500 | 0 (metres exact) |
| Line moved by 1 cm | 234 | 202, as the lane says (its limit is 2 cm) |

**What `exact()` does not tell**
1. **Both verdicts on one line in one tile.** If one tile says "wall" and "no wall" for the same line and the other says only one of them, 0 m differs (234 of 234 plants). Today this is only 1.9 m over all edges, in pieces up to 0.1 m. A step 2 that judges doubled survey lines could make it matter. Step 2 should refuse or report such lines.
2. **Ceilings and walls of the mesh.** A ceiling, or a wall standing on the edge, in one tile only reads as exact.
3. **Nothing judged at all.** Two tiles without any wall or route read as exact, also with a band of 50 m. The go test should ask for a least length of judged line and route.
4. **Different record reach** (90 against 300 m). It is printed, not refused.
5. **Route heights and surface names.** A route 3 m higher in one tile is not told by transport; only the floors at the edge would show it.

None of these is a regression. Items 2 and 5 limit what "parity at 0 m" proves before steps 8 to 10.

## 2. Rails

**Confirmed**
- I applied the patch myself and wrote three tiles again with HEAD's code and with the patch. All six files equal the lane's byte for byte, and HEAD's equal the map shown.
- My own reader walks down each rail in 1 cm steps and asks whether a rail head is there:

| | Crossings | Median bare | Largest | Over 0.1 m |
|---|---|---|---|---|
| HEAD | 55 | 1.27 m | 2.79 m | 55 |
| Patch | 55 | 0.00 m | 0.00 m | 0 |

- The crossing the lane left out (a switch near the edge) is closed too.
- Rail heights differ by 0.03 mm (median) and 0.21 mm (largest).
- Only rail heads, webs, ballast and sleepers change, in the six tiles that have track. No part of a rail is drawn three times over.

**Not repeated:** the one-change-at-a-time variants, V1, the game pictures, the imagery and the test suite. The lane made one test stricter after its full suite run and then ran only that test file, so the whole suite is due once before commit.

## 3. Fault classes

**Counts confirmed.** The reports give 402 before and 236 after: footpath 304 to 148, street 82 to 74, track 14 to 12, platform edge 2 to 2. The 51 labels on undrawn ways and the 8 labels on solved floors are right.

**My sample.** 20 clusters, fixed seed, spread over the 16 classes the lane judged. I wrote my verdicts (W/out/blind.txt) before opening the lane's report, but its one-page summary was in my task, so I was not fully blind.

| # | Place | Class | My verdict | Lane |
|---|---|---|---|---|
| 1-3 | w431095326, w1303211322, w431095505 | Storey down | Checker; way absent | Same |
| 4 | w431095467 | No height | Label for an absent way | Same |
| 5 | w1335929231 | No height | **Real, probable:** floor 204.45, street outside 205.9 to 206.6 | "False label" |
| 6 | w431095424 | Underpass | Real: walkway at 204.45 cut by a street at 206.2 and land at 207.1 | Left as a fault |
| 7 | w141514476 | Underpass | Checker: 211.89, photo mesh 211.95 | Same |
| 8 | w1073996824 | Over a missing floor | Checker: 214.26, photo mesh 214.34 | Same |
| 9 | w202220819 | Survey against LiDAR | Checker: 206.54, photo mesh 206.46, asked 207.15 | Same |
| 10 | w348878562 (60_63) | Off its sights | Real: second floor 0.9 m under its own deck | Same |
| 11 | w199212244 | Not traced | Real, tiny: hole at a deck joint, one point | Same |
| 12 | w8102866 | Tangled group | Real, small: 0.3 to 0.5 m between bridge and floor | Same |
| 13 | w1202577514 | Shared covered way | Real, small: two floors 0.2 m apart | Same |
| 14 | w215116508 | Smoothing | Real: 0.4 to 0.7 m too low | Same |
| 15 | w906085590 | Another's floor | **Not needed:** staff crossing (`foot=no`) at a platform's end | "Real" |
| 16 | w159313997 | One level | Real, small: 0.23 m between road and track bed | Same |
| 17 | w348878562 (60_62) | Checker's level | Checker: 211.07, photo mesh 211.13 | Same |
| 18 | DI ...446 | Track slip | Checker: 209.35, photo mesh 209.45 | Same |
| 19 | w1202577514 | No room | Not needed: 1 cm short, second telling of 13 | Same |
| 20 | w22756845 | Headroom | **Not needed:** see below | "Real" |

Real 8, checker's fault 9 (with the four absent ways), not needed 3. The sample is spread over classes, so these are not shares of the 402.

**Wrong**
- **Tunnel headroom, 2 clusters, "real".** The way is a tram tunnel tagged `vehicle=no`, `access=private`, `foot=no`. The checker asks a lorry's 4.20 m. The tram's own 3.80 m is met (3.86 m at least). These are the checker's fault; a small rule settles them.
- **"98 more clusters" if O1 is refused.** There are 120 undrawn ways, or 131 when counted per tile, and 2.19 km of them, not 98 ways and 2.0 km. That gives about 10 footpath clusters per km, not 8 to 9 (est.).

**Overstated or incomplete**
- **Muzeum.** The built 204.19 m is wrong at the north-west end: six surveyed floor edges there read 205.93 to 205.98 m. A second reason supports it: the survey has metro edges below at about 202.0 m, only 2.2 m under the built floor. But all six edges lie within about 10 m. "The survey has the walkway floor at 205.95" is proven for that end and assumed for the rest. "About 3 m too low" in the east rests on step counts alone.
- **The floor fix is not enough by itself.** I set the 204.19 m floors to 205.95 m and judged again. The height faults go, but headroom faults replace them, because the ceiling in my plant stayed at 206.79 m. The cluster count does not fall (32, then 33). The solver must move floor and ceiling together.
- **Survey against LiDAR.** I read 8 with the game and 10 with the checker, not 9 and 9; w906205241 and others are close calls. LiDAR is within 0.15 m of the photo mesh in all 18, not 16. This strengthens O3.
- **8 "false labels".** The label is false, but in sample place 5 the height under it also looks wrong. After the lane's rules only a headroom fault is left there. Removing the label must come with a check of the floor at the passage's mouth.

**Do the checker rules hide real faults?** Mostly no. I moved floors in tiles and ways the lane had not used, and included rules T and L:

| Planted | HEAD tells | Lane's checker tells |
|---|---|---|
| 61_62 walkways 1.3 m up / 1.3 m down / 0.9 m up | 52 / 19 / 35 routes | 52 / 18 / 35 |
| 60_61 track 1.7 m down (to its false record) / 0.5 m up / 0.45 m down | 6 / 6 / 5 | 6 / 6 / 6 |
| 59_61 street 1 m down | 13 | 7 (the named street is told by both) |
| 60_62 walkways 1.3 m up / **0.9 m down** | 150 / **51** | 139 / **43** |

At 0.9 m down in 60_62 the new checker says nothing of two underpass ways that HEAD does report: w431095197 (0 points; HEAD goes from 59 to 127) and w1295991727 (0; HEAD 37). A third, w431095424, is reported with or without the plant. The lane says that errors under 1.2 m below cover stay invisible "as today"; here the new checker sees less than today's. I did not trace which rule does it. It needs a test before the rules go in.

## 4. General rules, by faults settled per effort

"Measured" is from the lane's runs, which I recounted. The rest is the lane's estimate, changed where I say so.

| Order | Rule | Where | Settles | Effort |
|---|---|---|---|---|
| 1 | A. An undrawn deep walk is told once, not ridden | Checker | 162 alone, 164 with B (measured). Needs O1, or they come back as about 131 | Small |
| 2 | F. No LiDAR under cover | Checker | 11 (measured) | Small |
| 3 | B. A covered walk rides the covered floor | Checker | 8 alone, 7 of them streets (measured) | Small |
| 4 | Ask the underpass solve before "no height", with a check at the mouth | Solver labels | 8, of which at least 1 probably stays as a height fault | Small |
| 5 | An absent way does not blame what crosses it | Checker | 5 (est.), adds the absent way | Small |
| 6 | C. Neighbouring tracks outvote an impossible record | Checker | 2, both track (measured) | Small |
| 7 | **New:** a tram way closed to vehicles is asked the tram's headroom | Checker | 2 streets (est., not built) | Very small |
| 8 | S and L in the solver, floor and ceiling together | Solver | 24 (est.) | Medium; moves underpasses city-wide |
| 9 | D. Photo mesh decides on open ground | Checker, then solver | about 13 (est.; 8 by my reading, not 9, in the main class). The other 10 there are the solver's | Medium; needs O3 |
| 10 | One surface at a level crossing | Solver | 6 (est.), all under 0.3 m | Medium |
| 11 | Streets and decks stay near their own sights | Solver | about 25 (est.) | Large |
| 12 | One owner for overlapping decks and covered ways | Solver | 16 (est.) | Large |

- **S and T in the checker are not on the list because they raise the count** (by 16, measured). They are still needed first: they show the Muzeum fault.
- **For the strict bar the order is different.** Track and streets need rules 3, 5, 6, 7 and 9 first, then 11, 12 and 10. Rules 11 and 12 carry most street faults and nobody has tried them. "About 8 streets left" is therefore a hope, not a forecast.

## 5. Imagery

| Place | Source | Result |
|---|---|---|
| 17, w348878562 at (-2303, 2587) | Google Street View and Maps from above | Checked. The street is on the upper deck. The solver is right |
| 10, same street at (-2237, 2728) | Street View and Maps from above | Checked. One continuous ramp at the upper level; no second road just under it |
| 16, w159313997 at (-1948, 2788) | Maps from above | Checked. A paved crossing runs across the tracks |
| 6, w431095424 at (-2248, 2572) | Maps from above | Partly. An open yard with parked cars lies about there. The walkway is not visible |
| 7, 8, 9, 12, 14, 18 | IPR photo mesh (cache) only | Heights compared; no picture |

**All other places are unverified.** That includes everything under cover: Muzeum, the station halls, the passage in 5 and the tram tunnel.

## 6. Not done

- No solver rule was built. My rule 7 was not built or run.
- I did not check the lane's estimates for the last two columns of its bar table, the north-east passage, or its counts of faults on stairs and over twice the limit.
- I judged 20 clusters by hand. For the survey, smoothing and similar classes I also read the photo mesh at every cluster, but gave no verdict on each.
- I used the lane's kept records and photo-mesh tops (its `ctx` files) as raw data and did not make them again.
- No process of mine is running, no junction was made, and the worktree is clean. Other lanes' Python processes were left alone.
