# Check of the stairs lane, second round

29 December 2026. `1-stairs.patch` on a clean dbe93c04a, against baseline N. No imagery was opened: every place is **unverified**. Nothing was repaired.

## Verdict: ready if the named faults are accepted

The counts are true, the breaks named in the last check are gone where I looked, and the joined paths are now a gain. The gate still says FAIL. The owner has to accept the lane's 28 faults and the further places below. Three of the lane's claims are too strong.

## What holds

| Claim | My result |
|---|---|
| Solves | All 163 units solved again: 163 the same as h1 |
| Counts (own script) | footpath 855 -> 729, street 246 -> 245, track 93, platform edge 6; on steps 206 -> 139, over 1 m 106 -> 74 |
| Gate | FAIL, 32 pass, 4 fail, 4 open: the same text line for line |
| Tests | 29 files, 1089 tests pass; expect.py and oracle.py unchanged; no ids or coordinates in the solver |
| Checker's mutants | 26 of 29 caught |
| Flights against the photo mesh | median 0.770 -> 0.419 m; 3057 samples nearer, 1182 further |
| Joined paths, 15 m | 672 nearer, 300 further; median 0.100 -> 0.092 m |
| Cliffs along the lines | flights 36 -> 10, paths 51 -> 14 |
| Scan and follow | the same as the lane's on all 71 changed tiles |
| Repairs looked at | 65_61, 69_78 path, 54_59 top, 58_59, 59_61, 54_58 promenade, 57_55: hold |
| 53_56 w270463981 | drawn, 188.6 to 192.2 m, within about 0.2 m of the photo mesh |
| Borders | 4248 -> 4237.5 m over 0.1 m |

## What does not hold

1. **"LiDAR under decks at random moved nothing."** True only if the land is already solved. Put at random before the whole solve (71 tiles, 3.1 million cells), 10 flights and 19 path pieces move by over 0.02 m, always through the land they lie on. Worst: path 57_55 w242021686 (50.067407, 14.425814) 0.91 m; drawn flight 57_55 w1485728565 (50.067449, 14.425710) 0.22 m. The leak is in the land's own code, which the patch does not change (open decision 2).
2. **"No survey line is set aside for its offset from LiDAR."** Not in so many words, but in effect. A path stays where the land agrees with LiDAR *or* the survey. On 781 of 8,726 half-metres with a survey line and even LiDAR the path stays on LiDAR, over 0.3 m off the survey; some of those lines are of another level. In a made-up town with the survey 0.8 m over LiDAR the path stays on LiDAR. N does the same there, so it is not a step back, but the commit message should not claim it.
3. **"The 12 extra faults on steps are partly headroom."** Mostly not. Against the first round 26 are new and 14 gone. 15 of the 26 were in N already. 14 of the 26 involve a step, 5 headroom.
4. **"Flights that turn back are parted" has a gap.** In made-up towns arms 1.4, 1.8, 2.0 and 3.0 m apart have a whole floor, but at 2.4 and 2.6 m there are holes (4 and 6 points). N has a floor there, at the wrong height.
5. **"Stairs through the wall beside them: now 20."** With the lane's own tool over the 71 tiles I get 164 of 3,346 places. The lane's 916 places may be another selection.

## Further places to accept, not in the lane's list of 28

| Tile | Way | Where | Size | What one would see |
|---|---|---|---|---|
| 62_65 | w1359818244 | 50.088824, 14.443578 | 1.1 m2 | A hole in the landing of a turning flight. The path above is far better than in N |
| 52_66 | w1357611289 | 50.091773, 14.406066 | 0.9 m2 | A hole in the path at a cliff's edge |
| 64_63 | w865639360 | 50.085750, 14.447467 | 0.7 m2 | A hole, beside the dip the lane names |
| 77_65 | w836922389 | 50.089488, 14.493842 | 0.5 m2 | A slit at the edge of the square |
| 54_59 | w1393111539 | 50.076043, 14.413867 | 0.9 m | A ledge from the head of the stairs down to the path; the photo mesh has the stairs' height |
| 55_54 | w255297759 | 50.064452, 14.415915 | 5 m long | Stairs up to 1.1 m over the photo mesh and up to 3.3 m over LiDAR at the top |
| 55_57 | w842006280 | 50.072236, 14.416961 | 9 m long | Stairs 1.2 m lower than the photo mesh, on LiDAR |
| 55_57 | w83145744 | 50.072092, 14.418383 | 2.6 m2 | A pit up to 3 m deep at the end of the stairs, lower than LiDAR too |
| 58_65 | w344865870 | 50.089122, 14.428006 | 4 m long | Foot 2.5 m lower than N, on LiDAR; photo mesh 4 m above |
| 61_64 | w30761384, w279818078 | 50.086049, 14.439095 | 5 m | Stairs up to a bridge whose deck is not drawn there: they end in the air. The photo mesh has the deck at their height |
| 55_58 | w1428765654 | 50.073290, 14.417245 | 4.4 m deep | The stairwell the lane explains. Needs imagery |

All new holes together: 44 places, 11.6 m2. Holes of N now closed: 51 places, 29.7 m2.

The gate also tells of 22 footpath faults over 0.5 m, new or grown, that it does not ask for by name; the lane's report leaves them out. The largest: 57_55 w462183786 10.25 m, 63_64 w1482430550 5.47 m, 55_57 w842006281 4.88 m, 65_65 w27856020 4.79 m, 61_64 w1331109746 3.90 m, 52_66 w308399019 3.27 m and w308399038 2.38 m. All are in `out/gate-k.txt`.

Middle lines: 21 ways newly blocked and nowhere opened, 87 the other way round.

## Made-up towns

Right, with no fault on the stairs: L-turn, walls at both ends, a flat street at the top (with and without a survey), a deck over the middle whatever LiDAR has there, no survey at all. A deck over the head: the same height as N, 1.4 m low at the top, as nothing is read there. A stairwell LiDAR does not see stays flat.

## My mutants

15 of 23 caught by the new test file. Not noticed: the survey reaching 6 m instead of 2, land out of the window from 30 m or from past a wall, a bridge deck reaching 12 m, both changes to how a flight runs out into the ground, `BACKED` at 0.1, a ladder kept in the net. Only the new test file was run on them.

## Not checked

Imagery; the causes of most one- and two-sample faults; 47 faults below ground.
The owner's end goal, no footpath fault on a stair, is not met: 139 are left.

Files: `out/`, `tools/`, solves in `runs/k`. The data links of `tree` are removed.
