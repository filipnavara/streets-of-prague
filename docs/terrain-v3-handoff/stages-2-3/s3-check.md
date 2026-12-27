# Check of steps 3 (slivers, S) and 3b (tile-metre grid, T)

Runs: G is HEAD d20026251, S and T are the builder's patches, T2 is the noise run, W is my own run: the weld of patch S alone (`one=False`). All on the 161 tuning tiles (163 set-tiles). No other tile was solved. Every place is **unverified**: nothing was compared with Google Maps or Street View. The photo mesh was used where it exists.

## Verdicts

| Claim | Verdict |
|---|---|
| Both patches apply; verdict.py keeps its bytes; also on 7447c3955 | Confirmed |
| Switches off: meshes as HEAD | Confirmed, 163 of 163 |
| The runs are what the patches give | Confirmed: G, S, T, T2 all 163 of 163 the same mesh digest |
| Gate figures and number of names | Confirmed: G-S, S-T, G-T and T-T2 repeated with HEAD's gate, every item line the same |
| Neither patch passes the gate | Confirmed |
| Noise floor derived as planned, at most 4 m2 | Confirmed, all six figures |
| Holes 11 to 1 | Confirmed, but the report hides 20 new no-floor points (defect 2) |
| The weld closes no real gap | Confirmed for the weld; two small remarks |
| Grid nodes lie on tile edges in both tiles | Confirmed on 75 edges |
| The tests hold the new behaviour | **Only in part**: 5 of my changes move real tiles and no test fails (defect 3). The builder's own claim, that each of its 16 changes taken out makes a test fail, I did not repeat |
| S is one change | **No**: 18 of its 20 names do not appear with the weld alone (defect 1) |

## Blocking defects

**1. Patch S bundles a clean change with one that causes most of its names, and the report does not say so.** I ran the weld alone (W) on all tiles, through the same gate.

| G to ... | W, weld alone | S, as delivered |
|---|---|---|
| street and track over 0.5 m, to name | 2 | 3 |
| the same, grown by under 0.05 m | 0 | 6 |
| new footpath faults over 1 m | 0 | 4 |
| footpath faults grown | 1 | 7 |
| names in all | **3** | **20** |
| regions footpath nearer / further | 3 / 5 m2 | 96 / 87 m2 |
| regions footpath over 1 m off | -0.2 m2 | +1.6 m2 |
| regions land over 1 m off | +0.1 m2, within the floor | -1.5 m2 |
| holes of 1 to 3 points (G has 11) | 5 (55 % fewer) | 1 (91 % fewer) |

W's three names are 68_76 w537653024, 52_55 DI/1000144536645/0 and the footpath w851815920 in 62_65. The first two are also in S, so they come from the weld. S's third street name, 75_45 w589250207, comes from the new reading of the land. There a nearly flat land triangle (4 degrees) becomes 44 degrees steep. The builder had a regions-only trial of the weld alone, on the tiles then solved (`S/next/s3/out/gate-G-V-weld.txt`, no strict name). The report gives no result from it; it only lists the trial folders `V-*` as left behind.
W misses the aim of over 80 % fewer holes that the builder's report quotes from the plan. W does not pass the gate either: 2 strict names, and footpaths in the regions 3 m2 nearer against 5 m2 further.

**2. S opens new places with no floor, and the report does not say so.** It lists three of the routes (53_55, 61_64, 63_64) as "grown, no measure" and the other three not at all. The net figure 174 to 159 is 34 points gone and 20 new. The new ones: 54_59 w555781238 (8 points, listed by the gate as "moved"), 53_55 w31729918 (4), 61_64 w1352713607 (4), 63_64 w1112285901 (2), 61_63 w731841052 (1), 52_66 w1357611290 (1). In the two I traced (54_59, 63_64) a steep land triangle passes the checker's 60 degree limit: 60 to 61 and 60 to 66 degrees. They are not slivers.

**3. Five behaviours have no test.** Of my 24 mutants 16 were caught and 8 survived. Five of the 8 change the mesh of all 8 tiles I tried:
- a corner takes the highest node, not the mean;
- a corner never uses the nodes cornerwise from it;
- the nearest nodes are looked for off the grid (T);
- the weld bound is 1 cm, not 2 cm;
- the carry in `Land.meet` reaches 0.4 m, not 0.2 m.
The other three (joining a group in two parts, the 1e-6 snap in `Land.at`, the lower bound of the node range) changed none of the 8 tiles.

**4. T fails as reported.** The strict part, the weighed part in the regions and the floor are missed. The builder's report says the same. My conclusion is that it should not go in alone.

## Smaller findings

- **The carry ignores walls.** It goes by distance only. In a made-up case it moves the far side of a 10 cm wall by 7.5 cm. In S, 777 of the 1,829 corners it moves by over 3 cm lie across a wall line from the corner they follow (24 set-tiles without kept land are not counted). It can never move more than 0.175 m.
- **A corner without a height spreads.** If three pieces meet and one has no height, `meet` gives NaN (HEAD does too), and S carries it to corners within 0.2 m. Made-up case only; none in the kept runs.
- **Slivers side by side.** 251 groups that are together 2 cm wide or more were joined as one, the widest 4.7 cm (79_34). No single cell of 2 cm or more was removed.
- **Not told in the report:** T has more places with two levels in one patch: census 295 to 330 pairs, regions 197 to 224.

## Does the weld close real gaps

- 49,950 cells went, the widest under 2 cm. None under 2 cm is left. The area is unchanged.
- Vertical faces over 0.35 m: 142.4 km in G, 140.0 km in S. At the long ones I looked at, what went are false curtains 1 cm behind a deck's edge, down to the ground (63_75 w33757188, 54_59 w30169243, 53_61). That is a gain.
- Where the step between the floors really went: 258 m, against 113 m that came. 721 short faces could not be matched and are not in this. Round the lost steps in the regions S is nearer the photo mesh on 51 m, G on 31 m, even on 59 m.
- Tunnel mouths and decks: roof or deck cover changed at 6 places over 0.5 m2. One is a real loss: 59_61 at -2456.9, 2203.7, 2.8 m2 of roof over the stairs w757537555. The top floor there is about 209.5 m in S and 213 m in G; the photo mesh has about 213.1 m. It is not in the report.

## Holes mended or moved

10 of G's 11 are mended: nothing is told on the route within 5 m, and there is a floor. Two are mended with steep floors: 60_63 w8102866 (52 degrees) and 58_65 w1131688326 (37 degrees). The one left is w172856036 in 63_64, as reported.

## Blind sample against the photo mesh

Drawn by seed, faults over 0.5 m in the regions, runs not named in the pictures. I judged which run is nearer, then opened the key.

| | first run nearer | second run nearer | even | cannot tell |
|---|---|---|---|---|
| G to S, new (only 4 exist) | 1 | 0 | 2 | 1 |
| G to S, gone (10 of 13) | 1 | 5 | 1 | 3 |
| S to T, new (10 of 61) | 4 | 1 | 3 | 2 |
| S to T, gone (10 of 56) | 0 | 3 | 6 | 1 |

Of the 10 faults S removes, 5 are a gain by the photo mesh, 1 a loss, and 4 even or not to be told. T trades. The samples are small, and I judged them alone. Many places are covered or under trees, where the photo mesh says nothing.

## Named faults

- S's three street and track names are described correctly, and none is cured. 52_55 lies under the track, so the photo mesh cannot judge it.
- 60_63 w27124962 confirmed: 213.9 m in S, 215.0 m in T, 210.7 m by the photo mesh.
- I looked at the pictures of S's three names and of 4 of T's 47. I did not judge the other 43, nor the footpath names of T.

## Grid

On 75 tuning edges (45 had no kept land), 31,726 land nodes lie on the edge, at most 2e-13 m off. 15,854 places are shared by both tiles and 18 are in one only. In S no node lies on an edge. The two tiles' heights at shared nodes still differ by over 5 mm at 53 % of them (worst 8.8 m); that is for steps 4, 5 and 9.

## Suites

| tree | tests | result |
|---|---|---|
| d20026251 | 703 | passes |
| S | 719 | 1 error, then passes |
| T | 730 | passes |
| 7447c3955 | 705 | 1 error, and 1 other error when repeated |
| 7447c3955 + S | 721 | passes |
| 7447c3955 + S + T | 732 | passes twice |

All with the 2 expected failures. The three errors are in the gate's own tests, a different one each time: twice a temporary file was read with a wrong checksum ("Bad CRC-32"), once a floors file no longer matched its record. Two are in the tree without the patches. The gate's tests alone then passed 6 of 6 on that tree. I take it for a fault of this machine or its temporary folder, not of the patches, but I did not find the cause. All my repeated solves came out the same.

## Not done, and slips

- No imagery beyond the photo mesh. The weld-alone run was not judged blind. I did not repeat the builder's own 16 mutants, nor trace a cure for the weld's two strict names.
- Never more than 10 workers, but with parent processes and single reading scripts up to 11 or 12 processes ran for some minutes.
- My junctions are removed, nothing was written to the worktree, and no process of mine is running. Another lane's `run.py census 2 2H` is running; I left it.

## What to do next

1. Split patch S: the weld alone first, then the land reading and the carry behind a switch of their own, judged apart. Step 4 replaces the land fit, so the second part may not be needed.
2. Fix or name 68_76 w537653024 and 52_55 DI/1000144536645/0; both come from the weld.
3. Add tests for the five behaviours of defect 3. If the carry stays, stop it at walls.
4. Keep T out until step 4, and measure it again on the land sheet.

Files: `tools/`, `out/` (gate-*.txt, digest-*.json, blind-key-*.json, carry.json, walls-*.json, steps-*.json), `pics/blind-*.png`, `runs/W`.
