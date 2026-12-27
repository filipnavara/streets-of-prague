# The fault classes no plan step repairs: what is wrong in each

K = $S/seams/next/s1b-classes. Base: HEAD d20026251, today's solve (G) as step 1 kept it, nine station tiles, 402 fault clusters. Nothing was solved or rebuilt and the worktree was only read. I judged the kept meshes again with changed copies of the checker (K/code). The unchanged copy gives step 1's counts exactly.

## Result

- **Most of the 402 are the checker's doing.** With seven checker rules the count falls from 402 to 236: footpaths 304 to 148, streets 82 to 74, track 14 to 12, platform edges 2 to 2. Measured, not estimated.
- **Of the 236, 51 are labels on metro and lower-hall ways the build never draws** (44 footpath, 4 street, 3 track). Whether those are accepted is your decision (O1, O2). Without them: 104 footpath, 70 street, 9 track.
- **The better checker also finds a real fault that today's hides.** At Muzeum the walkway under the road is built at 204.19 m. The survey has its floor at 205.95 m. The solver believed two impossible step counts. One cause, 20 clusters.
- **"Nothing in the survey" is not true below ground.** The survey has the Muzeum walkway floor (205.95 m) and the metro platforms under the main station (197.0 to 197.3 m). The solver does not use them.
- **The bar is not met even with all my rules in.** Streets would keep about 8 clusters and footpaths about 59 (2.5 per km), nearly all in walls and land, which plan steps 2 to 6 own (est.).

## What each class is

"Real" means the drawn floor is wrong or missing where the game should have one.

| Class | Clusters | Real | What is wrong |
|---|---|---|---|
| More than a storey down | 119 (98 ways) | 0 wrong floors; the ways are absent | Checker. The way is not built, so the checker walks it on the road above, up to 12 m off |
| No height in survey or map | 66 | 3 | 51 are labels for the same undrawn ways. 3 are the lower hall (w717152303). 8 labels are false: that walk has a solved floor. 1 (w483396967) is a checker gap. Real: w30761383 twice, w893395135 |
| Underpass judged between its ends | 52 | about 20, from about 6 causes | 29 go with the checker rules. 11 are the Muzeum walkway, 4 the north-east passage, 8 single places |
| Crossing over an underpass with no floor | 21 | 0 | Checker. The street or track above is right. 3 of them hang on one passage closed to the public (w893395135) |
| Survey against LiDAR (streets) | 18 | 9 | The photo mesh sides with the game in 9 and with the checker in 9 |
| Route off its own sights | 11 | 10 | Solver. Ramps north of the station: decks up to 2.7 m too high or about 1 m too low against the photo mesh. w1564019877 is mostly the checker |
| Tangled group | 8 | 8, small | Solver. Overlapping decks; another road's surface lies 0.2 to 0.6 m off |
| Shared covered way | 8 | 8, small | Solver. Two surfaces 0.05 to 0.4 m apart in one tram tunnel or service ramp |
| Crossing on one level | 6 | 6, small | Solver. Track and street 0.02 to 0.28 m apart; both within 0.2 m of the photo mesh |
| Smoothing in the fit | 7 | 6 | Solver, 0.3 to 0.7 m by the photo mesh. w215116509 is probably right |
| Another surface's floor | 7 | 7 | Solver, 0.4 to 2.3 m |
| Checker on another level | 5 | 2 | 3 floors are right (two by the photo mesh, w27125011 by LiDAR). w27124955 is about 0.85 m too high. w1417161393 is covered and unverified |
| Surveyed track slip | 2 | 0 | Checker. The track is right within 0.15 m by photo mesh and LiDAR |
| Tunnel headroom | 2 | 2 | 3.86 to 3.90 m where 4.20 is asked |
| No room under the deck | 2 | 1 | One fault told twice |
| Not traced before | 9 | 4 or 5 | 3 are the checker (photo mesh). 2 are platform edges |

Walls, land and built flights (59 clusters) belong to steps 2 to 6 and were not studied.

**The two "wrong storey" causes**

- **Muzeum (59_61).** One flight is tagged with 56 steps in 9.3 m and another with 28 in 5.8 m. That is a tread of 0.17 and 0.21 m, which no stair has; they are probably two flights counted as one. Three sources disagree with the built floor: the survey's floor edges, its stair edges (206.0 up to 209.9 m) and the other stairs. The east part of the walkway is about 3 m too low (est.).
- **North-east passage (61_62).** The floor rises from 204.4 to 206.6 m because a flight 13.8 m long is tagged with 15 steps. It should be about 2 m lower (est.). Covered, unverified.

**The lower hall at the main station opens at park level.** LiDAR, the photo mesh and the built yard all have the forecourt at 202.5 to 202.6 m. The map's "level -2" counts from the road on the roof. So the rule "more than a storey down" leaves out a hall you can walk into from the park.

## Rules that would settle them

Checker rules, tried in K/code/expect_all.py:

| Rule | Effect (measured) | Effort and risk |
|---|---|---|
| A. A walk two storeys down is told once with its metres. It is not ridden, does not blame what crosses it, and does not lend its height | 402 to 238 together with B | Small. Risk: it must stay in the count until you accept the class |
| B. A walk the map puts under cover rides the floor that has something over it, if there is one | Clears 7 street clusters alone | Small |
| C. Where a track's own record makes a step no rail can climb, the tracks beside it vote whatever their height | Clears both slips | Small. Tried on nine tiles only |
| S, T. A step count is believed only for treads of 0.24 to 0.60 m; an uncounted stair is a soft guess | Shows the Muzeum fault; adds clusters | Small. The solver needs the same rule |
| F. Under cover by its own tags, and where a flight joins such a way, LiDAR is not read | Clears the north underpass, about 10 clusters | Small. Carries out your LiDAR rule |
| L. A surveyed floor edge below ground is the height of a walk mapped on that level beside it | Confirms Muzeum at -1.82 m | Small |

Planted faults: in 60_62 I removed the underpass floors, then moved them 1.6 m up and down. The checker with A, B, C, S and F reported all three, on the two main underpasses too. T and L came later and were not put through this test. An error under 1.2 m below cover stays invisible, as today.

Not tried:

| Rule | Where | Would settle (est.) | Effort and risk |
|---|---|---|---|
| D. Where survey and LiDAR differ over 0.35 m in the open, the photo mesh decides | Checker, then solver | 9 street "survey against LiDAR", 2 street "another level", 3 footpath | Medium. Needs O3. Cars and trees can mislead it |
| An absent way never blames what crosses it; it is told once | Checker | 2 track, 2 street, 1 footpath; adds the absent way | Small |
| Ask the underpass solve before "nothing gives its height" | Solver labels | 8 false labels | Small |
| Step counts as in S; surveyed floors below ground as in L | Solver | 24 (Muzeum 20, north-east 4) | Medium. Moves every underpass in the city, so it needs its own comparison |
| One surface at a level crossing, at the rail's height | Solver | 6 | Medium |
| One owner for overlapping decks and for one covered way | Solver | 16 | Large; plan step 8 only records it |
| A street stays near its own sights; a deck takes its own survey | Solver | about 25 | Large; the ramps north of the station are the hardest |

## What remains against the bar

| | Today | Checker rules (measured) | Also O1 and O2 accepted | All rules above work (est.) | And steps 2 to 6 work fully (est.) |
|---|---|---|---|---|---|
| Track | 14 | 12 | 9 | 0 | 0 |
| Streets | 82 | 74 | 70 | about 8 | about 1 (w27125011) |
| Footpaths | 304 (13.1 per km) | 148 (6.4) | 101 (4.4) | about 59 (2.5) | about 15 (0.65) |

- The last two columns assume every rule works everywhere, which it will not. I would expect 5 to 15 street clusters to stay, mostly on the ramps in 60_63 (est.).
- The bar is 1 cluster per km for footpaths. At 15 clusters, 61_63 (2.3 per km), 59_61 (1.5) and 60_62 (1.2) are still over it.
- The other footpath limits also fail. With the checker rules, and without the undrawn ways, 70 clusters are over twice their limit or have no floor, and 20 are on stairs. I did not count crossings, deck ends or entrances.
- The footpath column with O1 is 101, not 104: the 3 clusters of w717152303 go with the hall.
- If you do not accept O1, each undrawn way is a missing floor: about 98 more clusters, or 8 to 9 per km (est.).

The 15: w52722881, w483396967, w910540443, w1057251253, w249842506 (59_61); w1107066102 (59_63); w431095424, w458092956, w717152301, w1156900074, w1335929231 (60_62); w717152302 (60_63); w30761383 twice, w893395135 (61_63).

## Questions for you

**O1. Walks two storeys down or more** (about 2.0 km here: 1.48 km on level -2, 0.51 km on level -3). Picture 1.
- (a) Not drawn, listed with metres, like depot halls and covered yards. The game already leaves metro corridors out of its walking network.
- (b) As (a), but a floor that opens at street or park level is drawn. That is the main station's lower hall.
- (c) Draw them all.
- I recommend (a) for this round and (b) later. (b) needs a new rule that finds such openings.

**O2. Metro tracks and platforms** (3 track and 4 street labels). This is the open question U15, whose proposal is "out of scope". I recommend accepting it. The platforms are counted as streets today, which is wrong in either case.

**O3. May the photo mesh decide where survey and LiDAR disagree on an open street?** Picture 3. Today the survey wins. In 9 of these 18 clusters the checker expects the wrong height, mostly from a survey edge. In 16 of the 18, LiDAR lies within 0.15 m of the photo mesh. I recommend yes, for open ground only.

No decision is needed for the Muzeum floor (picture 2) or the track slip (picture 4): the floor is simply wrong and the track is simply right.

## Pictures

- K/pics/1-main-station-hall.png
- K/pics/2-muzeum-walkway.png
- K/pics/3-streets-survey-against-photo.png
- K/pics/4-track-record.png

## Imagery

- **Compared with IPR's photo mesh** (cache, complete for all nine tiles): the open streets, decks and tracks in the table, the station forecourt and the street over Muzeum.
- **Unverified:** everything under cover, because the photo mesh shows only the top. That covers the Muzeum walkway, the station halls and underpasses, the north-east passage, the tram tunnel and its headroom, and w1417161393. For Muzeum the evidence is the survey, not a picture.
- I did not open Google Maps or Street View.

## Not done

- No solver rule was built or tried, and rule D was only counted by hand from the measured heights.
- The checker rules ran on nine tiles only, not on the 300, the fresh set or the squares. They have no unit tests.
- Clusters were matched to step 1's classes by route and nearest place, so a few may sit in a neighbouring class.
- Footpath km are the report's own; I did not check whether they include the undrawn ways.
- s1-map and s1-parity had no REPORT.md when I looked. I used step 1's ledger and s1-check.
- No process of mine is running. Other lanes' Python processes were left alone.

To repeat: source K/tools/env.sh, then `P $K/tools/variant.py $W/terrain3/expect.py`, `P $K/tools/rejudge.py all 2`, `P $K/tools/bar.py`.
