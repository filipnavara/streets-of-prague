# Repair of steps 3 and 3b: the weld (W), the tile-metre grid (T), the land's rim (L)

This folder replaces `s3/patches`. `s3` itself is unchanged. All runs are on the 161 tuning tiles (163 set-tiles). No other tile was solved or looked at. **Every place is unverified**: nothing was compared with Google Maps or Street View. The photo mesh was used where it exists.

Runs: **G** is HEAD d20026251. **W** is G with `weld`. **T** is W on the tile-metre grid, **T2** the same grid moved by 1.25 m (the noise run). **L** is W with `one`, the new reading of the land. **TL** is all three.

## Result

- **Patch S is split.** The weld and the land reading now have a switch each (`weld`, `one`).
- **The weld is nearly clean but does not pass the gate.** It has 1 street name and 1 footpath name. In the regions footpaths are 3 m2 nearer the photo mesh and 5 m2 further. Holes of 1 to 3 points fall from 11 to 5 (55 %), so it **misses** the 80 % progress figure.
- **The land reading causes the rest of the old S**: 18 names against W, all 20 new points with no floor, and the lost roof in 59_61. It should stay off.
- **T still fails**, now measured on the weld alone: 47 street and track names and 1 fallback. It should wait for step 4.
- With all switches off the mesh is HEAD's on 163 of 163 set-tiles.

## What was changed for each defect

1. **Bundled patch.** Split into `1-weld.patch`, `2-grid.patch` and `3-rim.patch`, in that order. Each can stay off.
2. **The two names of the weld.**
   - *52_55 DI/1000144536645/0 is cured by a general rule.* A cell that took in a sliver got new corners, so its middle moved. By that middle the solver chooses which street's height a cell has, and the street under the track dropped 1.1 m. A welded cell is now decided where it was before. The hump of 194.7 m that G has there stays; whether it is right is not known.
   - *68_76 w537653024 is named, not cured.* The street's floor is the same in both runs. The mapped line ends 0.14 mm past the edge of that floor, on a wall. G had a sliver of land there, 0.36 m too high; W has the land at the wall's foot, 0.97 m too low. The checker takes that one point as the street's floor. The cure belongs in the checker (a tolerance of a few millimetres at a floor's edge). I did not change the checker.
3. **New points with no floor** are now told (below). The weld makes none. I did not cure those of the land reading.
4. **Tests.** The five changes that no test caught are now caught, and so are two of the check's three harmless ones. The third (the grid's lower bound taken from the wrong axis) cannot change a result: it only adds nodes outside the piece, which are dropped again.
5. **The carry at walls (in `one`).** A corner no longer goes along with one across a wall or across ground that is not the piece's. It goes with the nearest it can reach. This changed little: 1,820 corners move by over 3 cm, before 1,829. The check counted 777 of those as "across a wall"; 771 still count so by its measure, because one of the two corners stands on the wall's own line, within 1 cm.
6. **A piece without a height** no longer spreads that to others (in `one`).

## Gate

Judged with HEAD's gate, unchanged. The noise floor is applied beside it.

| item | G to W | W to L | W to T | G to T |
|---|---|---|---|---|
| street and track over 0.5 m, to name | **missed**, 1 | **missed**, 1 | **missed**, 47 and 1 fallback | **missed**, 47 and 1 fallback |
| the same, grown by under 0.05 m | 0 | open, 6 | open, 28 | open, 28 |
| new footpath faults over 1 m | 0 | **missed**, 4 | **missed**, 47 | **missed**, 47 |
| footpath faults grown | open, 1 | open, 7 | open, 74 | open, 74 |
| names in all | **2** | **18** | **197** | **197** |
| regions footpath nearer / further (m2) | **missed**, 3 / 5 | met, 91 / 81 | **missed**, 1,003 / 1,057 | **missed**, 1,001 / 1,064 |
| regions land nearer / further (m2) | met, 3 / 1 | met, 96 / 71 | **missed**, 1,885 / 2,014 | **missed**, 1,888 / 2,016 |
| census footpath nearer / further (m2) | open, 0 / 0 | **missed**, 0 / 2 | met, 57 / 31 | met, 57 / 31 |
| census land nearer / further (m2) | open, 0 / 0 | met, 8 / 4 | met, 85 / 55 | met, 85 / 55 |
| regions footpath over 1 m off (m2) | -0.2 | +1.8, within the floor | **missed**, +13.2 | **missed**, +12.9 |
| regions land over 1 m off (m2) | +0.1, within the floor | -1.6 | **missed**, +6.4 | **missed**, +6.4 |
| census footpath over 1 m off (m2) | 0 | 0 | **missed**, +6.9 | **missed**, +6.9 |
| census land over 1 m off (m2) | 0 | 0 | -23.8 | -23.8 |
| open land over 1 m off LiDAR, census / regions (m2) | 0 / 0 | -7 / -4 | **missed**, +39 / +60 | **missed**, +39 / +60 |
| places of decks, streets, tracks worse by the photo mesh | 0 | 0 | open, 37 | open, 37 |
| open streets meet the bar, R1 and R2 | met | met | met | met |

- W moved 74 m2 of footpath and land in the regions. The photo mesh could judge 22 % of it. The 3 against 5 m2 is too little to say which run is better, but the item is missed as written.
- G to L has 19 names (the old S had 20). Turning the land reading on over T gives 30 names (T to TL) and does not cure T: G to TL has 192.
- The grid's place alone (T to T2) gives 167 names. T's faults are mostly of that kind.

## Noise floor

Frozen again for the new base, before any run was judged against T: `out/noise-floor.json`, sha256 e3a0c27b3ce8323596585341eb5aa5caa64518cec29a5b27ec339851d6cf48dc. The earlier one in `s3/out` is kept there.

| area over 1 m off | T (m2) | T2 (m2) | moves by | floor |
|---|---|---|---|---|
| census footpath, photo mesh | 29.4 | 11.6 | 17.8 | 4 |
| census land, photo mesh | 172.5 | 157.9 | 14.6 | 4 |
| regions footpath, photo mesh | 897.9 | 917.6 | 19.7 | 4 |
| regions land, photo mesh | 12,827.7 | 12,872.2 | 44.5 | 4 |
| census open land, LiDAR | 1,232 | 1,278 | 46 | 4 |
| regions open land, LiDAR | 3,031 | 2,965 | 66 | 4 |

The noise is above the owner's cap everywhere, so the cap of 4 m2 is the floor. I did not raise it.

## Holes and points with no floor

| run | holes of 1 to 3 points | all points with no floor |
|---|---|---|
| G | 11 | 174 |
| W | 5 | 160 |
| L | 1 | 159 |
| T | 9 | 159 |
| T2 | 8 | 201 |
| TL | 7 | 173 |

- W has **no** no-floor point that G lacks within 0.5 m on the same route.
- L has 20, all on footpaths: 54_59 w555781238 (8), 53_55 w31729918 (4), 61_64 w1352713607 (4), 63_64 w1112285901 (2), 61_63 w731841052 (1), 52_66 w1357611290 (1).
- T has new ones against W on 37 route-tile pairs, 94 points (`out/newbare-W-T.txt`).
- W lost or gained no roof or deck of over 0.5 m2. L loses 2.8 m2 of roof over the stairs w757537555 in 59_61, where the photo mesh agrees with G (the check's reading). T loses roof at 30 places (93 m2) and gains it at 30 (75 m2); for decks it is 21 (55 m2) and 21 (113 m2).

## Tests and patches

- The three patches apply in order on d20026251 and on 7447c3955 with core.autocrlf=true, and on a copy of the worktree's own files. No patch touches `verdict.py`; its bytes are the same.
- After the runs I added two tests to `1-weld.patch`. The solver code is the code that was run.

| tree | tests | result |
|---|---|---|
| d20026251 + 1 | 718 | passes |
| d20026251 + 1 + 2 | 731 | passes |
| d20026251 + 1 + 2 + 3 | 747 | passes |
| 7447c3955 + all | 749 | passes |

- All have the 2 expected failures. The three errors the check saw in the gate's tests did not come back in these four runs. Their cause is not known.
- 50 changes were made to the new code one at a time: 49 make a test fail, and the one left is the harmless one of point 4.

## Not done, and slips

- No imagery beyond the photo mesh. No blind sample. No acceptance of any name by the owner.
- 68_76 (a checker matter) and 62_65 w851815920 are not cured. In 62_65 two corners 1 cm apart have heights 0.17 m apart; the weld keeps the higher one. `one` cures it, at the cost above.
- The street w27124962 in 60_63 is still wrong in every run (213.9 m in G, 215.0 m in T, 210.7 m by the photo mesh). I found no rule for it.
- Causes in the tables come from a rule (`tools/trace.py`), not from my reading; for 68_76 w537653024 the rule is wrong and point 2 above holds. I looked only at the picture of that name.
- Slivers side by side that are together over 2 cm wide are still joined as one, as the check found (up to 4.7 cm). T still has more places with two levels in one patch, by the check's count; I did not count again.
- My first start of run W was cut off when its shell ended, after 28 tiles. The same code finished it.
- At most 10 workers ran at once in the solves. Single reading scripts and parent processes ran beside them, so up to about 13 processes for some minutes (estimate).

## What to do next

1. If the owner accepts the two names of W and the open footpath item, `1-weld.patch` can go in, switched on or off.
2. Keep `2-grid.patch` off until step 4, then measure it again.
3. Keep `3-rim.patch` out unless step 4 keeps today's land fit.
4. Give the checker a tolerance at a floor's edge, in the checker's own lane.

## All names

Pictures are under `S/next/s3-fix`. "None here" means that the photo mesh has nothing at the place. G to T asks for the same number of names as W to T.

### G to W

Track and streets:

| tile | route | place (map m) | state | the gate says | worst within 5 m, before / after (m) | floor moved up to (m) | top floor before / after, photo mesh (m) | cause | noise run has it | picture |
|---|---|---|---|---|---|---|---|---|---|---|
| cen 68_76 | OSM/w537653024 | -137.4, 6165.3 | grown | street, 3.95 m, 49 points: 0.25 m above the running line, 4.20 m needed | 0.49 / 0.97 | 1.36 | 230.75 / 230.75, none here | the route's own or a crossing floor moved | - | pics/G-W/01-68_76-w537653024.png |

Footpaths:

- footpath new 0, in noise run 0: 
- footpath grown 1, in noise run 0: 62_65 w851815920 -1804,3328 1.80 m

### W to L

Track and streets:

| tile | route | place (map m) | state | the gate says | worst within 5 m, before / after (m) | floor moved up to (m) | top floor before / after, photo mesh (m) | cause | noise run has it | picture |
|---|---|---|---|---|---|---|---|---|---|---|
| cen 75_45 | OSM/w589250207 | 1500.1, -1815.9 | grown | street, 0.74 m, 1 points: the nearest floor is -0.74 m from the running line | 0.33 / 0.74 | 0.41 | 266.78 / 266.78, none here | land read at other nodes | - | pics/W-L/01-75_45-w589250207.png |
| cen 68_76 | OSM/w149719681 | -95.8, 6148.2 | grown (under 0.05 m) | street, 4.64 m, 21 points: the nearest floor is -4.64 m from the running line | 4.62 / 4.64 | 0.11 | 226.9 / 227.07, none here | old fault | - | none |
| reg 62_64 | DI/1000144536271/0 | -1637.8, 3160.2 | grown (under 0.05 m) | track, 17.38 m, 240 points: no floor at all | 17.19 / 17.19 | 1.54 | 208.51 / 208.51, 210.13 | old fault | - | none |
| reg 62_65 | DI/1000144538101/0 | -1594.0, 3334.6 | grown (under 0.05 m) | track, 7.19 m, 4 points: the nearest floor is -7.19 m from the running line | 7.18 / 7.19 | 0.01 | 188.3 / 188.3, 195.3 | old fault | - | none |
| reg 62_65 | DI/1000144538072/0 | -1671.7, 3425.4 | grown (under 0.05 m) | track, 7.14 m, 162 points: the nearest floor is -7.52 m from the running line | 7.53 / 7.52 | 0.01 | 194.42 / 194.42, 194.5 | old fault | - | none |
| reg 62_65 | DI/1000144538072/0 | -1701.3, 3322.4 | grown (under 0.05 m) | track, 6.26 m, 379 points: +0.20 m from OSM/w258740484, which it should pass over | 5.82 / 5.82 | 0.05 | 194.43 / 194.43, 194.51 | old fault | - | none |
| reg 59_61 | OSM/w1424070555 | -2550.0, 2236.0 | grown (under 0.05 m) | street, 2.21 m, 3 points: the nearest floor is -2.21 m from the running line | 2.19 / 2.21 | 0.02 | 210.03 / 210.04, 211.08 | old fault | - | none |

Footpaths:

- footpath new 4, in noise run 0: 43_68 w4568585 -6374,4121 1.80 m; 52_66 w308398983 -4307,3534 1.80 m; 63_64 w910909242 -1479,3044 1.80 m; 65_65 w394140877 -983,3372 1.80 m
- footpath grown 7, in noise run 0: 77_65 w836922389 1976,3302 1.80 m; 53_55 w31729918 -3839,792 no measure; 61_64 w1352713607 -1894,2942 no measure; 63_64 w1112285901 -1473,3045 no measure; 54_58 w996102488 -3708,1498 4.04 m; 59_61 w996338372 -2337,2280 3.76 m; 59_60 w29117100 -2353,2136 1.80 m

### W to T

Track and streets:

| tile | route | place (map m) | state | the gate says | worst within 5 m, before / after (m) | floor moved up to (m) | top floor before / after, photo mesh (m) | cause | noise run has it | picture |
|---|---|---|---|---|---|---|---|---|---|---|
| cen 68_76 | OSM/w149719681 | -95.8, 6148.2 | grown | street, 4.74 m, 23 points: the nearest floor is -4.74 m from the running line | 4.62 / 4.74 | 0.36 | 226.9 / 226.48, none here | land read at other nodes | yes | pics/W-T/01-68_76-w149719681.png |
| cen 68_76 | OSM/w447633293 | -88.2, 6151.1 | grown | street, 4.04 m, 24 points: the nearest floor is -4.04 m from the running line | 3.66 / 4.04 | 0.65 | 223.77 / 223.38, none here | land read at other nodes | yes | pics/W-T/02-68_76-w447633293.png |
| cen 60_73 | OSM/w1546727820#1 | -2120.0, 5420.9 | new | street, 3.95 m, 5 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.27 | 0.03 | 187.68 / 187.62, none here | threshold | no | pics/W-T/03-60_73-w1546727820.png |
| cen 73_58 | OSM/w922585555 | 1093.4, 1539.8 | new | street, 3.95 m, 27 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.62 | 0.39 | 221.34 / 221.32, none here | the route's own or a crossing floor moved | yes | pics/W-T/04-73_58-w922585555.png |
| cen 75_78 | OSM/w1561826171 | 1588.6, 6440.6 | new | street, 3.95 m, 15 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.35 | 0.4 | 288.36 / 288.38, none here | land read at other nodes | no | pics/W-T/05-75_78-w1561826171.png |
| cen 54_78 | OSM/w315259727 | -3727.5, 6482.1 | new | street, 3.95 m, 4 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.25 | 0.06 | 224.03 / 224.06, none here | threshold | no | pics/W-T/06-54_78-w315259727.png |
| cen 60_73 | OSM/w1215292337 | -2237.3, 5346.1 | new | street, 3.95 m, 4 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.28 | 0.05 | 187.03 / 187.11, none here | threshold | yes | pics/W-T/07-60_73-w1215292337.png |
| cen 79_67 | OSM/w907495321 | 2507.5, 3843.6 | new | street, 3.95 m, 1 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.25 | 0.0 | 235.46 / 235.46, none here | threshold | yes | pics/W-T/08-79_67-w907495321.png |
| cen 55_59 | OSM/w1433348999 | -3479.5, 1916.0 | grown | street, 3.95 m, 25 points: 0.25 m above the running line, 4.20 m needed | 0.8 / 1.43 | 0.23 | 201.67 / 201.32, 210.78 | land read at other nodes | yes | pics/W-T/09-55_59-w1433348999.png |
| cen 75_78 | OSM/w552919032 | 1629.4, 6608.2 | grown | street, 3.95 m, 51 points: 0.25 m above the running line, 4.20 m needed | 1.88 / 1.88 | 1.07 | 297.8 / 297.79, none here | old fault | yes | pics/W-T/10-75_78-w552919032.png |
| cen 87_73 | DI/1000118442199/0 | 4676.0, 5423.9 | new | track, 3.60 m, 1 points: 0.20 m above the running line, 3.80 m needed | 0 / 0.2 | 0.1 | 213.33 / 213.23, none here | threshold | no | pics/W-T/11-87_73-1000118442199.png |
| cen 87_73 | DI/1000118441741/0 | 4564.9, 5399.1 | grown | track, 3.60 m, 28 points: 0.20 m above the running line, 3.80 m needed | 1.04 / 1.2 | 1.2 | 212.38 / 212.38, none here | the route's own or a crossing floor moved | yes | pics/W-T/12-87_73-1000118441741.png |
| cen 87_73 | DI/1000118441864/0 | 4602.3, 5402.0 | grown | track, 3.60 m, 27 points: 0.20 m above the running line, 3.80 m needed | 0.6 / 1.23 | 1.24 | 212.83 / 212.82, none here | land read at other nodes | yes | pics/W-T/13-87_73-1000118441864.png |
| cen 87_73 | DI/1000118442126/0 | 4621.1, 5403.6 | grown | track, 3.60 m, 36 points: 0.20 m above the running line, 3.80 m needed | 0.58 / 0.88 | 0.89 | 212.75 / 212.73, none here | the route's own or a crossing floor moved | yes | pics/W-T/14-87_73-1000118442126.png |
| cen 87_73 | DI/1000118442955/0 | 4561.4, 5398.8 | grown | track, 3.60 m, 31 points: 0.20 m above the running line, 3.80 m needed | 0.54 / 0.84 | 0.88 | 211.35 / 211.46, none here | the route's own or a crossing floor moved | yes | pics/W-T/15-87_73-1000118442955.png |
| cen 79_67 | OSM/w512658083 | 2576.8, 3705.6 | grown | street, 3.40 m, 4 points: +3.40 m in 0.5 m | 3.3 / 3.4 | 0.1 | 242.36 / 242.52, none here | land read at other nodes | yes | pics/W-T/16-79_67-w512658083.png |
| cen 17_51 | OSM/w1286366518 | -12912.5, -286.4 | grown | street, 1.65 m, 5 points: 0.25 m above the running line, 1.90 m needed | 1.67 / 0.63 | 0.0 | 390.2 / 390.2, none here | the route's own or a crossing floor moved | yes | pics/W-T/17-17_51-w1286366518.png |
| cen 68_43 | OSM/w24527394 | -96.6, -2123.8 | grown | street, 0.88 m, 96 points: no floor at all | 0.72 / 1.17 | 0.61 | 254.92 / 254.42, none here | the route's own or a crossing floor moved | yes | pics/W-T/18-68_43-w24527394.png |
| cen 26_66 | OSM/w1093560840#1 | -10564.2, 3565.2 | grown | street, 0.58 m, 9 points: the nearest floor is -0.58 m from the running line | 0.33 / 0.58 | 0.36 | 337.25 / 337.08, none here | land read at other nodes | yes | pics/W-T/19-26_66-w1093560840.png |
| cen 52_61 | OSM/w106518154 | -4063.9, 2408.1 | grown (under 0.05 m) | street, 1.77 m, 14 points: +1.77 m from the height between its ends | 1.76 / 1.77 | 0.0 | 195.36 / 195.36, 195.42 | old fault | yes | none |
| cen 87_74 | OSM/w1216899296 | 4591.0, 5558.2 | grown (under 0.05 m) | street, 1.69 m, 16 points: -1.69 m from the surveyed height | 1.67 / 1.69 | 0.02 | 217.17 / 217.15, none here | old fault | yes | none |
| cen 75_78 | OSM/w1561826162 | 1536.7, 6493.8 | grown (under 0.05 m) | street, 1.66 m, 14 points: +1.66 m from the surveyed height | 1.65 / 1.66 | 0.0 | 290.85 / 290.86, none here | old fault | yes | none |
| cen 87_73 | DI/1000118442299/0 | 4629.3, 5404.4 | grown (under 0.05 m) | track, 1.60 m, 10 points: +1.60 m from the surveyed height | 1.58 / 1.6 | 0.02 | 212.76 / 212.78, none here | old fault | yes | none |
| cen 87_73 | DI/1000118442658/0 | 4632.7, 5404.2 | grown (under 0.05 m) | track, 1.37 m, 8 points: +1.37 m from the surveyed height | 1.36 / 1.37 | 0.01 | 212.76 / 212.76, none here | old fault | yes | none |
| cen 55_51 | OSM/w1211818498 | -3365.8, -118.8 | grown (under 0.05 m) | street, 1.24 m, 42 points: +1.24 m from the surveyed height | 1.23 / 1.24 | 0.02 | 191.14 / 191.15, none here | old fault | yes | none |
| cen 87_73 | DI/1000118442921/0 | 4588.7, 5397.4 | grown (under 0.05 m) | track, 1.21 m, 10 points: +1.21 m from the surveyed height | 1.2 / 1.21 | 0.0 | 212.74 / 212.74, none here | old fault | yes | none |
| cen 76_71 | OSM/w98827582 | 1740.0, 4832.8 | grown (under 0.05 m) | street, 0.63 m, 23 points: +0.63 m from the surveyed height | 0.61 / 0.63 | 0.04 | 206.84 / 206.86, none here | old fault | yes | none |
| cen 43_68 | OSM/w4568584 | -6408.5, 4146.6 | grown (under 0.05 m) | street, 0.62 m, 7 points: -0.62 m from the surveyed height | 0.61 / 0.62 | 0.0 | 265.33 / 265.32, none here | old fault | yes | none |
| cen 94_40 | OSM/w1371669613 | 6273.6, -2830.2 | grown (under 0.05 m) | street, 0.59 m, 19 points: +0.59 m from the surveyed height | 0.58 / 0.59 | 0.01 | 250.86 / 250.87, none here | old fault | yes | none |
| cen 55_59 | OSM/w1433348996 | -3480.9, 1905.6 | grown (under 0.05 m) | street, 0.55 m, 8 points: +0.55 m from the surveyed height | 0.53 / 0.55 | 0.02 | 203.22 / 203.25, 215.57 | old fault | yes | none |
| cen 55_59 | OSM/w27753996 | -3470.2, 1883.5 | grown (under 0.05 m) | street, 0.51 m, 10 points: +0.51 m from the surveyed height | 0.5 / 0.51 | 0.01 | 204.88 / 204.89, 204.37 | old fault | yes | none |
| cen 56_46 | OSM/w1303800063 | -3169.1, -1507.5 | grown (under 0.05 m) | street, 0.51 m, 8 points: +0.51 m from the surveyed height | 0.47 / 0.51 | 0.05 | 217.33 / 217.38, none here | old fault | yes | none |
| cen 68_76 | OSM/w267620192 | -103.9, 6122.1 | grown (under 0.05 m) | street, 0.51 m, 3 points: +0.51 m from the surveyed height | 0.5 / 0.51 | 0.01 | 219.11 / 219.12, none here | old fault | yes | none |
| reg 61_63 | OSM/w1417161393 | -2051.5, 2916.1 | grown | street, 10.43 m, 170 points: +10.43 m in 0.5 m | 4.23 / 10.43 | 0.0 | 208.31 / 208.31, 208.38 | the route's own or a crossing floor moved | yes | pics/W-T/20-61_63-w1417161393.png |
| reg 62_65 | DI/1000144538102/0 | -1584.1, 3320.5 | new | track, 6.50 m, 54 points: -6.50 m in 0.5 m | 0 / 6.5 | 6.57 | 188.91 / 188.91, 197.07 | the route's own or a crossing floor moved | yes | pics/W-T/21-62_65-1000144538102.png |
| reg 62_65 | DI/1000144538072/0 | -1701.3, 3322.4 | grown | track, 6.35 m, 363 points: +0.20 m from OSM/w258740484, which it should pass over | 5.82 / 5.72 | 0.38 | 194.43 / 194.43, 194.51 | land read at other nodes | yes | pics/W-T/22-62_65-1000144538072.png |
| reg 60_63 | OSM/w27124962 | -2194.2, 2720.2 | grown | street, 4.76 m, 128 points: +4.76 m from the height between its ends | 3.75 / 4.76 | 1.17 | 213.91 / 214.97, 210.68 | the route's own or a crossing floor moved | yes | pics/W-T/23-60_63-w27124962.png |
| reg 61_63 | DI/1000428539172/0 | -2038.7, 2904.5 | grown | track, 4.72 m, 25 points: the nearest floor is +4.72 m from the running line | 3.75 / 4.72 | 0.43 | 203.93 / 203.93, 203.93 | the route's own or a crossing floor moved | yes | pics/W-T/24-61_63-1000428539172.png |
| reg 52_55 | DI/1000144536645/0 | -4091.7, 723.7 | grown | track, 4.54 m, 6 points: the nearest floor is -4.54 m from the running line | 3.51 / 4.54 | 1.06 | 194.7 / 193.64, 198.05 | the route's own or a crossing floor moved | yes | pics/W-T/25-52_55-1000144536645.png |
| reg 60_63 | OSM/w1393474695 | -2173.9, 2750.3 | grown | street, 4.53 m, 28 points: the nearest floor is -4.53 m from the running line | 1.2 / 4.53 | 4.52 | 210.6 / 206.1, 206.76 | the route's own or a crossing floor moved | yes | pics/W-T/26-60_63-w1393474695.png |
| reg 59_60 | OSM/w1457146154 | -2500.9, 2020.8 | grown | street, 3.97 m, 2 points: the nearest floor is -3.97 m from the running line | 3.76 / 3.97 | 0.21 | 225.19 / 225.19, 225.24 | land read at other nodes | yes | pics/W-T/27-59_60-w1457146154.png |
| reg 62_62 | OSM/w108160388 | -1573.5, 2581.2 | new | street, 3.95 m, 4 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.25 | 0.0 | 236.02 / 236.02, 236.06 | threshold | no | pics/W-T/28-62_62-w108160388.png |
| reg 52_54 | OSM/w1109138677 | -4206.4, 621.4 | new | street, 3.95 m, 2 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.27 | 0.0 | 196.85 / 196.85, 196.68 | threshold | yes | pics/W-T/29-52_54-w1109138677.png |
| reg 53_55 | OSM/w1103799548 | -3907.7, 842.3 | new | street, 3.95 m, 2 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.25 | 0.05 | 190.45 / 190.38, 190.27 | threshold | yes | pics/W-T/30-53_55-w1103799548.png |
| reg 59_60 | OSM/w503162097 | -2334.4, 2121.4 | new | street, 3.95 m, 2 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.25 | 0.02 | 222.15 / 222.15, 222.39 | threshold | no | pics/W-T/31-59_60-w503162097.png |
| reg 65_61 | OSM/w660471450 | -971.6, 2350.9 | new | street, 3.95 m, 18 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.56 | 0.65 | 257.02 / 257.0, 256.95 | the route's own or a crossing floor moved | yes | pics/W-T/32-65_61-w660471450.png |
| reg 65_65 | OSM/w479088386 | -1029.1, 3275.5 | new | street, 3.95 m, 9 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.32 | 0.14 | 256.55 / 256.55, 268.43 | threshold | yes | pics/W-T/33-65_65-w479088386.png |
| reg 59_60 | OSM/w1350786537 | -2363.5, 2099.8 | grown | street, 3.95 m, 23 points: 0.25 m above the running line, 4.20 m needed | 0.54 / 0.5 | 0.33 | 225.86 / 225.94, 225.45 | old fault | yes | pics/W-T/34-59_60-w1350786537.png |
| reg 61_63 | OSM/w22756845 | -2037.1, 2903.9 | grown | street, 3.95 m, 493 points: 0.25 m above the running line, 4.20 m needed | 4.16 / 4.19 | 0.49 | 203.89 / 203.89, 203.96 | old fault | yes | pics/W-T/35-61_63-w22756845.png |
| reg 58_65 | OSM/w1181235645 | -2625.6, 3291.5 | new | street, 3.18 m, 20 points: +3.18 m from the height between its ends | 0 / 3.18 | 3.17 | 192.63 / 192.62, 211.96 | land read at other nodes | yes | pics/W-T/36-58_65-w1181235645.png |
| reg 60_63 | OSM/w1393474699 | -2188.8, 2712.4 | grown | street, 3.16 m, 182 points: +3.16 m from the surveyed height | 2.97 / 3.16 | 2.17 | 207.91 / 208.23, 210.68 | the route's own or a crossing floor moved | yes | pics/W-T/37-60_63-w1393474699.png |
| reg 60_63 | OSM/w1393474695 | -2190.7, 2713.2 | grown | street, 3.10 m, 178 points: +0.00 m from OSM/w1393474699, which it should pass over | 2.72 / 2.53 | 0.46 | 207.45 / 207.78, 210.66 | the route's own or a crossing floor moved | yes | pics/W-T/38-60_63-w1393474695.png |
| reg 53_61 | OSM/w106518154 | -3991.3, 2411.0 | grown | street, 3.00 m, 452 points: +3.00 m from the height between its ends | 2.88 / 3.0 | 0.14 | 196.39 / 196.52, 196.4 | the route's own or a crossing floor moved | yes | pics/W-T/39-53_61-w106518154.png |
| reg 60_63 | OSM/w906205240 | -2198.4, 2711.3 | grown | street, 2.98 m, 35 points: +2.98 m from the height between its ends | 2.71 / 2.98 | 0.11 | 213.43 / 213.72, 210.79 | the route's own or a crossing floor moved | yes | pics/W-T/40-60_63-w906205240.png |
| reg 53_61 | DI/1000420073052/0 | -3984.0, 2409.8 | grown | track, 2.85 m, 452 points: +2.85 m from the height between its ends | 2.79 / 2.85 | 0.09 | 196.41 / 196.49, 196.44 | old fault | yes | pics/W-T/41-53_61-1000420073052.png |
| reg 58_63 | OSM/w290298837 | -2627.9, 2883.0 | new | street, 2.65 m, 3 points: 0.25 m above the running line, 2.90 m needed | 0 / 0.25 | 0.01 | 194.94 / 194.91, 216.47 | threshold | no | pics/W-T/42-58_63-w290298837.png |
| reg 53_57 | OSM/w270463979 | -3911.8, 1245.9 | new | street, 1.81 m, 40 points: 2.39 m above the running line, 4.20 m needed | 0 / 3.23 | 3.21 | 188.53 / 188.53, 192.27 | cells cut elsewhere, another floor is nearest | no | pics/W-T/43-53_57-w270463979.png |
| reg 58_65 | OSM/w1181235643 | -2655.6, 3290.2 | new | street, 1.75 m, 3 points: 0.25 m above the running line, 2.00 m needed | 0 / 0.25 | 3.39 | 192.89 / 192.89, 192.91 | land read at other nodes | no | pics/W-T/44-58_65-w1181235643.png |
| reg 60_63 | OSM/w1393474696 | -2200.5, 2698.8 | grown | street, 0.94 m, 17 points: +0.94 m from the surveyed height | 0.71 / 0.94 | 0.23 | 211.38 / 211.62, 210.72 | the route's own or a crossing floor moved | yes | pics/W-T/45-60_63-w1393474696.png |
| reg 60_63 | OSM/w169522093 | -2193.9, 2722.8 | new | street, 0.62 m, 5 points: +0.62 m from the surveyed height | 0 / 0.62 | 0.32 | 213.55 / 214.68, 210.61 | the route's own or a crossing floor moved | no | pics/W-T/46-60_63-w169522093.png |
| reg 60_63 | OSM/w202220819 | -2209.4, 2721.7 | grown | street, 0.62 m, 51 points: -0.62 m from the surveyed height | 0.74 / 0.62 | 0.15 | 205.87 / 205.94, 205.82 | the route's own or a crossing floor moved | yes | pics/W-T/47-60_63-w202220819.png |
| reg 62_64 | DI/1000144536271/0 | -1636.5, 3160.8 | grown (under 0.05 m) | track, 17.38 m, 232 points: no floor at all | 17.19 / 17.18 | 10.58 | 210.09 / 209.33, 210.12 | old fault | yes | none |
| reg 62_66 | DI/1000144538072/0 | -1669.5, 3473.3 | grown (under 0.05 m) | track, 7.83 m, 72 points: the nearest floor is -7.83 m from the running line | 7.81 / 7.83 | 0.02 | 194.4 / 194.4, 194.47 | old fault | yes | none |
| reg 62_65 | DI/1000144538072/0 | -1671.7, 3425.4 | grown (under 0.05 m) | track, 7.54 m, 162 points: the nearest floor is -7.54 m from the running line | 7.53 / 7.54 | 0.02 | 194.42 / 194.42, 194.5 | old fault | yes | none |
| reg 60_62 | OSM/w199212244 | -2244.0, 2577.8 | grown (under 0.05 m) | street, 3.96 m, 1 points: the nearest floor is -3.96 m from the running line | 3.92 / 3.96 | 3.95 | 210.37 / 210.37, 210.24 | old fault | yes | none |
| reg 64_65 | OSM/w514033040 | -1253.2, 3340.6 | grown (under 0.05 m) | street, 3.48 m, 55 points: -3.48 m from the surveyed height | 3.46 / 3.48 | 0.05 | 193.35 / 193.33, 197.2 | old fault | yes | none |
| reg 53_61 | DI/1000420073067/0 | -3951.1, 2414.2 | grown (under 0.05 m) | track, 2.75 m, 453 points: +2.85 m from the height between its ends | 2.85 / 2.85 | 0.02 | 196.42 / 196.43, 196.45 | old fault | yes | none |
| reg 54_58 | OSM/w483064038 | -3691.1, 1527.6 | grown (under 0.05 m) | street, 1.10 m, 30 points: +1.10 m from the surveyed height | 1.09 / 1.1 | 0.01 | 197.46 / 197.47, 197.49 | old fault | yes | none |
| reg 58_60 | OSM/w183171442 | -2594.6, 2060.7 | grown (under 0.05 m) | street, 0.92 m, 69 points: -0.92 m from the surveyed height | 0.91 / 0.92 | 0.01 | 220.03 / 220.03, 220.95 | old fault | yes | none |
| reg 61_62 | OSM/w215116508 | -1828.3, 2457.4 | grown (under 0.05 m) | street, 0.81 m, 10 points: -0.81 m from the surveyed height | 0.79 / 0.81 | 0.01 | 236.92 / 236.91, 237.7 | old fault | yes | none |
| reg 63_62 | OSM/w1159996749 | -1332.3, 2655.4 | grown (under 0.05 m) | street, 0.67 m, 12 points: +0.67 m from the surveyed height | 0.66 / 0.67 | 0.0 | 242.67 / 242.68, 242.77 | old fault | yes | none |
| reg 55_56 | OSM/w1531345769 | -3521.9, 951.9 | grown (under 0.05 m) | street, 0.65 m, 3 points: -0.65 m from the surveyed height | 0.64 / 0.65 | 0.0 | 191.57 / 191.57, 199.68 | old fault | yes | none |
| reg 63_64 | OSM/w910909241 | -1430.1, 3140.6 | grown (under 0.05 m) | street, 0.64 m, 5 points: +0.64 m from the surveyed height | 0.63 / 0.64 | 0.04 | 219.71 / 219.72, 219.67 | old fault | yes | none |
| reg 60_63 | OSM/w133626208 | -2190.0, 2741.8 | grown (under 0.05 m) | street, 0.61 m, 7 points: +0.61 m from the surveyed height | 0.6 / 0.61 | 0.01 | 206.52 / 206.52, 205.94 | old fault | yes | none |
| reg 60_63 | OSM/w202220815 | -2205.1, 2748.2 | grown (under 0.05 m) | street, 0.57 m, 1 points: +0.57 m from the surveyed height | 0.56 / 0.57 | 0.01 | 207.42 / 207.42, 207.47 | old fault | yes | none |
| reg 60_63 | OSM/w906205241 | -2196.8, 2738.2 | new | street, no measure, 1 points: OSM/w27124962 is 1.5 m over OSM/w906205241: neither one level nor two, so no room limit under it | 1.6 / 2.41 | 1.14 | 210.73 / 209.14, 209.51 | the route's own or a crossing floor moved | yes | pics/W-T/48-60_63-w906205241.png |

Footpaths:

- footpath new 47, in noise run 20: 52_66 w239794981 -4196,3544 no measure; 36_68 w54915532 -8139,4042 no measure; 52_61 w250682929 -4115,2399 1.80 m; 77_65 w836922389 1971,3307 1.80 m; 28_53 w675212479 -10185,216 1.80 m; 36_68 w646405502 -8290,3977 1.80 m; 52_66 w485764457 -4086,3623 1.80 m; 52_66 w308399019 -4267,3551 1.80 m; 54_78 w314703068 -3645,6624 1.80 m; 60_73 w312045796 -2122,5261 1.80 m; 81_86 w25660095 3003,8625 1.80 m; 69_78 w1375602529 -50,6478 1.59 m; 54_78 w315259726 -3644,6624 1.20 m; 60_63 w1409426451 -2111,2727 no measure; 63_64 w172856036 -1473,3045 no measure; 53_57 w270466303 -3911,1248 no measure; 55_54 w26454844 -3350,604 no measure; 59_60 w724274092 -2354,2054 no measure; 60_62 w203160849 -2281,2486 no measure; 61_61 w543775755 -2018,2338 no measure; 65_61 w98550680 -979,2324 no measure; 60_62 w169696934 -2204,2571 5.60 m; 54_55 w974052774 -3633,863 3.54 m; 54_54 w170663945 -3608,674 3.39 m; 54_54 w929146047 -3608,674 3.39 m; 61_62 w1031507399 -1999,2474 2.19 m; 65_61 w421606936 -1045,2353 2.14 m; 52_60 w182144228 -4104,2119 2.07 m; 65_65 w326277392 -978,3379 2.03 m; 52_60 w323033092 -4096,1963 1.94 m; 64_61 w1030384279 -1263,2414 1.81 m; 64_65 w326267168 -1259,3238 1.80 m; 64_65 w1355201962 -1258,3238 1.80 m; 64_65 w27856001 -1261,3205 1.80 m; 54_56 w133330967 -3670,1166 1.80 m; 54_59 w1379152223 -3712,1782 1.80 m; 55_54 w542561038 -3506,649 1.80 m; 55_54 w542561058 -3504,641 1.80 m; 55_54 w494921200 -3323,616 1.80 m; 55_55 w542561044 -3517,782 1.80 m; 59_61 w249842498 -2438,2238 1.80 m; 59_61 w757537760 -2438,2238 1.80 m; 60_63 w717152302 -2257,2698 1.80 m; 62_64 w1330622565 -1601,3164 1.80 m; 63_62 w1253321339 -1562,2494 1.14 m; 53_57 w1435059484 -3904,1251 1.02 m; 61_64 w173031095 -1897,2933 1.01 m
- footpath grown 74, in noise run 66: 39_70 w203133780 -7536,4671 no measure; 52_66 w115742039 -4216,3580 no measure; 52_66 w308399038 -4260,3518 no measure; 52_66 w1357611291 -4289,3560 no measure; 52_66 w1537173586 -4225,3584 no measure; 74_71 w133027778 1319,4766 no measure; 77_65 w30094693 2016,3318 3.40 m; 77_65 w836922389 2016,3318 3.40 m; 77_65 w30094694 2017,3318 2.68 m; 79_67 w810238347 2653,3733 2.55 m; 52_66 w483078979 -4233,3556 1.95 m; 52_66 w24984375 -4072,3623 1.80 m; 52_66 w308398983 -4298,3539 1.80 m; 52_66 w308399013 -4293,3533 1.80 m; 56_46 w220908281 -3065,-1519 1.80 m; 68_43 w24527396 -108,-2099 1.80 m; 73_58 w922585545 996,1612 1.80 m; 87_74 w1372757067 4463,5475 1.80 m; 55_59 w1239621172 -3356,1919 1.57 m; 64_80 w669396585 -1304,7125 1.42 m; 52_61 w182144229 -4098,2241 1.16 m; 54_54 w927611483 -3595,555 no measure; 54_56 w27764051 -3654,1035 no measure; 54_56 w335569157 -3651,949 no measure; 54_56 w335569160 -3654,1035 no measure; 55_58 w1428765653 -3505,1437 no measure; 59_59 w169685533 -2531,1746 no measure; 59_60 w1350786535 -2356,2118 no measure; 60_61 w1246114630 -2291,2419 no measure; 60_63 w1273333803 -2227,2696 no measure; 60_63 w431095366 -2227,2696 no measure; 60_64 w1409213172 -2257,3106 no measure; 61_64 w1352713607 -1894,2942 no measure; 62_65 w1359818245 -1576,3251 no measure; 63_64 w1112285901 -1473,3045 no measure; 65_61 w1324108221 -1062,2402 no measure; 54_58 w996102488 -3708,1498 9.23 m; 60_62 w717152303 -2290,2624 8.85 m; 60_62 w1303211337 -2293,2618 8.78 m; 60_62 w431095582 -2295,2615 8.75 m; 60_63 w431095195 -2184,2699 7.22 m; 60_62 w1303211326 -2293,2614 6.84 m; 54_59 w335571834 -3704,1829 5.87 m; 54_59 w87249741 -3704,1829 5.59 m; 59_59 w600222779 -2531,1769 5.44 m; 54_59 w1414327921 -3718,1769 4.83 m; 61_63 w1228821295 -2031,2911 4.73 m; 61_63 w731841052 -1850,2780 3.99 m; 65_61 w233803329 -1030,2333 3.95 m; 54_55 w170663946 -3626,799 3.65 m; 54_54 w170663948 -3609,674 3.61 m; 59_61 w996338372 -2336,2280 3.59 m; 54_55 w974052773 -3633,863 3.52 m; 62_65 w905100049 -1784,3261 3.46 m; 62_65 w161388416 -1779,3260 3.27 m; 63_64 w172856036 -1501,3032 3.19 m; 63_64 w910804965 -1502,3032 3.07 m; 60_63 w37712709 -2203,2711 2.81 m; 61_62 w1031507399 -2013,2459 2.80 m; 54_58 w133330965 -3708,1499 2.61 m; 52_60 w182144227 -4104,2119 2.07 m; 61_64 w30761380 -1947,2963 2.06 m; 65_65 w151553300 -849,3285 2.00 m; 55_54 w698001343 -3512,662 1.97 m; 55_54 w698001344 -3511,661 1.91 m; 53_57 w1435059483 -3904,1245 1.80 m; 54_56 w200172062 -3669,1175 1.80 m; 59_60 w1350786538 -2344,2128 1.80 m; 59_61 w1261420623 -2340,2218 1.27 m; 59_61 w52722874 -2340,2218 1.25 m; 55_55 w255297775 -3490,748 1.16 m; 65_64 w1004460570 -1056,3102 1.14 m; 62_63 w1467344664 -1716,2737 1.08 m; 52_56 w817107322 -4161,1135 1.03 m

### G to T

Track and streets:

| tile | route | place (map m) | state | the gate says | worst within 5 m, before / after (m) | floor moved up to (m) | top floor before / after, photo mesh (m) | cause | noise run has it | picture |
|---|---|---|---|---|---|---|---|---|---|---|
| cen 68_76 | OSM/w149719681 | -95.8, 6148.2 | grown | street, 4.74 m, 23 points: the nearest floor is -4.74 m from the running line | 4.62 / 4.74 | 0.36 | 226.9 / 226.48, none here | land read at other nodes | yes | pics/W-T/01-68_76-w149719681.png |
| cen 68_76 | OSM/w447633293 | -88.2, 6151.1 | grown | street, 4.04 m, 24 points: the nearest floor is -4.04 m from the running line | 3.66 / 4.04 | 0.65 | 223.77 / 223.38, none here | land read at other nodes | yes | pics/W-T/02-68_76-w447633293.png |
| cen 60_73 | OSM/w1546727820#1 | -2120.0, 5420.9 | new | street, 3.95 m, 5 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.27 | 0.03 | 187.68 / 187.62, none here | threshold | no | pics/W-T/03-60_73-w1546727820.png |
| cen 73_58 | OSM/w922585555 | 1093.4, 1539.8 | new | street, 3.95 m, 27 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.62 | 0.39 | 221.34 / 221.32, none here | the route's own or a crossing floor moved | yes | pics/W-T/04-73_58-w922585555.png |
| cen 75_78 | OSM/w1561826171 | 1588.6, 6440.6 | new | street, 3.95 m, 15 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.35 | 0.4 | 288.36 / 288.38, none here | land read at other nodes | no | pics/W-T/05-75_78-w1561826171.png |
| cen 54_78 | OSM/w315259727 | -3727.5, 6482.1 | new | street, 3.95 m, 4 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.25 | 0.06 | 224.03 / 224.06, none here | threshold | no | pics/W-T/06-54_78-w315259727.png |
| cen 60_73 | OSM/w1215292337 | -2237.3, 5346.1 | new | street, 3.95 m, 4 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.28 | 0.05 | 187.03 / 187.11, none here | threshold | yes | pics/W-T/07-60_73-w1215292337.png |
| cen 79_67 | OSM/w907495321 | 2507.5, 3843.6 | new | street, 3.95 m, 1 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.25 | 0.0 | 235.46 / 235.46, none here | threshold | yes | pics/W-T/08-79_67-w907495321.png |
| cen 55_59 | OSM/w1433348999 | -3479.5, 1916.0 | grown | street, 3.95 m, 25 points: 0.25 m above the running line, 4.20 m needed | 0.8 / 1.43 | 0.23 | 201.67 / 201.32, 210.78 | land read at other nodes | yes | pics/W-T/09-55_59-w1433348999.png |
| cen 75_78 | OSM/w552919032 | 1629.4, 6608.2 | grown | street, 3.95 m, 51 points: 0.25 m above the running line, 4.20 m needed | 1.88 / 1.88 | 1.07 | 297.8 / 297.79, none here | old fault | yes | pics/W-T/10-75_78-w552919032.png |
| cen 87_73 | DI/1000118442199/0 | 4676.0, 5423.9 | new | track, 3.60 m, 1 points: 0.20 m above the running line, 3.80 m needed | 0 / 0.2 | 0.1 | 213.33 / 213.23, none here | threshold | no | pics/W-T/11-87_73-1000118442199.png |
| cen 87_73 | DI/1000118441741/0 | 4564.9, 5399.1 | grown | track, 3.60 m, 28 points: 0.20 m above the running line, 3.80 m needed | 1.04 / 1.2 | 1.2 | 212.38 / 212.38, none here | the route's own or a crossing floor moved | yes | pics/W-T/12-87_73-1000118441741.png |
| cen 87_73 | DI/1000118441864/0 | 4602.3, 5402.0 | grown | track, 3.60 m, 27 points: 0.20 m above the running line, 3.80 m needed | 0.6 / 1.23 | 1.24 | 212.83 / 212.82, none here | land read at other nodes | yes | pics/W-T/13-87_73-1000118441864.png |
| cen 87_73 | DI/1000118442126/0 | 4621.1, 5403.6 | grown | track, 3.60 m, 36 points: 0.20 m above the running line, 3.80 m needed | 0.58 / 0.88 | 0.89 | 212.75 / 212.73, none here | the route's own or a crossing floor moved | yes | pics/W-T/14-87_73-1000118442126.png |
| cen 87_73 | DI/1000118442955/0 | 4561.4, 5398.8 | grown | track, 3.60 m, 31 points: 0.20 m above the running line, 3.80 m needed | 0.54 / 0.84 | 0.88 | 211.35 / 211.46, none here | the route's own or a crossing floor moved | yes | pics/W-T/15-87_73-1000118442955.png |
| cen 79_67 | OSM/w512658083 | 2576.8, 3705.6 | grown | street, 3.40 m, 4 points: +3.40 m in 0.5 m | 3.3 / 3.4 | 0.1 | 242.36 / 242.52, none here | land read at other nodes | yes | pics/W-T/16-79_67-w512658083.png |
| cen 17_51 | OSM/w1286366518 | -12912.5, -286.4 | grown | street, 1.65 m, 5 points: 0.25 m above the running line, 1.90 m needed | 1.67 / 0.63 | 0.0 | 390.2 / 390.2, none here | the route's own or a crossing floor moved | yes | pics/W-T/17-17_51-w1286366518.png |
| cen 68_43 | OSM/w24527394 | -96.6, -2123.8 | grown | street, 0.88 m, 96 points: no floor at all | 0.72 / 1.17 | 0.61 | 254.92 / 254.42, none here | the route's own or a crossing floor moved | yes | pics/W-T/18-68_43-w24527394.png |
| cen 26_66 | OSM/w1093560840#1 | -10564.2, 3565.2 | grown | street, 0.58 m, 9 points: the nearest floor is -0.58 m from the running line | 0.33 / 0.58 | 0.36 | 337.25 / 337.08, none here | land read at other nodes | yes | pics/W-T/19-26_66-w1093560840.png |
| cen 52_61 | OSM/w106518154 | -4063.9, 2408.1 | grown (under 0.05 m) | street, 1.77 m, 14 points: +1.77 m from the height between its ends | 1.76 / 1.77 | 0.0 | 195.36 / 195.36, 195.42 | old fault | yes | none |
| cen 87_74 | OSM/w1216899296 | 4591.0, 5558.2 | grown (under 0.05 m) | street, 1.69 m, 16 points: -1.69 m from the surveyed height | 1.67 / 1.69 | 0.02 | 217.17 / 217.15, none here | old fault | yes | none |
| cen 75_78 | OSM/w1561826162 | 1536.7, 6493.8 | grown (under 0.05 m) | street, 1.66 m, 14 points: +1.66 m from the surveyed height | 1.65 / 1.66 | 0.0 | 290.85 / 290.86, none here | old fault | yes | none |
| cen 87_73 | DI/1000118442299/0 | 4629.3, 5404.4 | grown (under 0.05 m) | track, 1.60 m, 10 points: +1.60 m from the surveyed height | 1.58 / 1.6 | 0.02 | 212.76 / 212.78, none here | old fault | yes | none |
| cen 87_73 | DI/1000118442658/0 | 4632.7, 5404.2 | grown (under 0.05 m) | track, 1.37 m, 8 points: +1.37 m from the surveyed height | 1.36 / 1.37 | 0.01 | 212.76 / 212.76, none here | old fault | yes | none |
| cen 55_51 | OSM/w1211818498 | -3365.8, -118.8 | grown (under 0.05 m) | street, 1.24 m, 42 points: +1.24 m from the surveyed height | 1.23 / 1.24 | 0.02 | 191.14 / 191.15, none here | old fault | yes | none |
| cen 87_73 | DI/1000118442921/0 | 4588.7, 5397.4 | grown (under 0.05 m) | track, 1.21 m, 10 points: +1.21 m from the surveyed height | 1.2 / 1.21 | 0.0 | 212.74 / 212.74, none here | old fault | yes | none |
| cen 76_71 | OSM/w98827582 | 1740.0, 4832.8 | grown (under 0.05 m) | street, 0.63 m, 23 points: +0.63 m from the surveyed height | 0.61 / 0.63 | 0.04 | 206.84 / 206.86, none here | old fault | yes | none |
| cen 43_68 | OSM/w4568584 | -6408.5, 4146.6 | grown (under 0.05 m) | street, 0.62 m, 7 points: -0.62 m from the surveyed height | 0.61 / 0.62 | 0.0 | 265.33 / 265.32, none here | old fault | yes | none |
| cen 94_40 | OSM/w1371669613 | 6273.6, -2830.2 | grown (under 0.05 m) | street, 0.59 m, 19 points: +0.59 m from the surveyed height | 0.58 / 0.59 | 0.01 | 250.86 / 250.87, none here | old fault | yes | none |
| cen 55_59 | OSM/w1433348996 | -3480.9, 1905.6 | grown (under 0.05 m) | street, 0.55 m, 8 points: +0.55 m from the surveyed height | 0.53 / 0.55 | 0.02 | 203.22 / 203.25, 215.57 | old fault | yes | none |
| cen 55_59 | OSM/w27753996 | -3470.2, 1883.5 | grown (under 0.05 m) | street, 0.51 m, 10 points: +0.51 m from the surveyed height | 0.5 / 0.51 | 0.01 | 204.88 / 204.89, 204.37 | old fault | yes | none |
| cen 56_46 | OSM/w1303800063 | -3169.1, -1507.5 | grown (under 0.05 m) | street, 0.51 m, 8 points: +0.51 m from the surveyed height | 0.47 / 0.51 | 0.05 | 217.33 / 217.38, none here | old fault | yes | none |
| cen 68_76 | OSM/w267620192 | -103.9, 6122.1 | grown (under 0.05 m) | street, 0.51 m, 3 points: +0.51 m from the surveyed height | 0.5 / 0.51 | 0.01 | 219.11 / 219.12, none here | old fault | yes | none |
| reg 61_63 | OSM/w1417161393 | -2051.5, 2916.1 | grown | street, 10.43 m, 170 points: +10.43 m in 0.5 m | 4.23 / 10.43 | 0.0 | 208.31 / 208.31, 208.38 | the route's own or a crossing floor moved | yes | pics/W-T/20-61_63-w1417161393.png |
| reg 62_65 | DI/1000144538102/0 | -1584.1, 3320.5 | new | track, 6.50 m, 54 points: -6.50 m in 0.5 m | 0 / 6.5 | 6.57 | 188.91 / 188.91, 197.07 | the route's own or a crossing floor moved | yes | pics/W-T/21-62_65-1000144538102.png |
| reg 62_65 | DI/1000144538072/0 | -1701.3, 3322.4 | grown | track, 6.35 m, 363 points: +0.20 m from OSM/w258740484, which it should pass over | 5.82 / 5.72 | 0.38 | 194.43 / 194.43, 194.51 | land read at other nodes | yes | pics/W-T/22-62_65-1000144538072.png |
| reg 60_63 | OSM/w27124962 | -2194.2, 2720.2 | grown | street, 4.76 m, 128 points: +4.76 m from the height between its ends | 3.75 / 4.76 | 1.17 | 213.91 / 214.97, 210.68 | the route's own or a crossing floor moved | yes | pics/W-T/23-60_63-w27124962.png |
| reg 61_63 | DI/1000428539172/0 | -2038.7, 2904.5 | grown | track, 4.72 m, 25 points: the nearest floor is +4.72 m from the running line | 3.75 / 4.72 | 0.43 | 203.93 / 203.93, 203.93 | the route's own or a crossing floor moved | yes | pics/W-T/24-61_63-1000428539172.png |
| reg 52_55 | DI/1000144536645/0 | -4091.7, 723.7 | grown | track, 4.54 m, 6 points: the nearest floor is -4.54 m from the running line | 3.51 / 4.54 | 1.06 | 194.7 / 193.64, 198.05 | the route's own or a crossing floor moved | yes | pics/W-T/25-52_55-1000144536645.png |
| reg 60_63 | OSM/w1393474695 | -2173.9, 2750.3 | grown | street, 4.53 m, 28 points: the nearest floor is -4.53 m from the running line | 1.2 / 4.53 | 4.52 | 210.6 / 206.1, 206.76 | the route's own or a crossing floor moved | yes | pics/W-T/26-60_63-w1393474695.png |
| reg 59_60 | OSM/w1457146154 | -2500.9, 2020.8 | grown | street, 3.97 m, 2 points: the nearest floor is -3.97 m from the running line | 3.76 / 3.97 | 0.21 | 225.19 / 225.19, 225.24 | land read at other nodes | yes | pics/W-T/27-59_60-w1457146154.png |
| reg 62_62 | OSM/w108160388 | -1573.5, 2581.2 | new | street, 3.95 m, 4 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.25 | 0.0 | 236.02 / 236.02, 236.06 | threshold | no | pics/W-T/28-62_62-w108160388.png |
| reg 52_54 | OSM/w1109138677 | -4206.4, 621.4 | new | street, 3.95 m, 2 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.27 | 0.0 | 196.85 / 196.85, 196.68 | threshold | yes | pics/W-T/29-52_54-w1109138677.png |
| reg 53_55 | OSM/w1103799548 | -3907.7, 842.3 | new | street, 3.95 m, 2 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.25 | 0.05 | 190.45 / 190.38, 190.27 | threshold | yes | pics/W-T/30-53_55-w1103799548.png |
| reg 59_60 | OSM/w503162097 | -2334.4, 2121.4 | new | street, 3.95 m, 2 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.25 | 0.02 | 222.15 / 222.15, 222.39 | threshold | no | pics/W-T/31-59_60-w503162097.png |
| reg 65_61 | OSM/w660471450 | -971.6, 2350.9 | new | street, 3.95 m, 18 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.56 | 0.65 | 257.02 / 257.0, 256.95 | the route's own or a crossing floor moved | yes | pics/W-T/32-65_61-w660471450.png |
| reg 65_65 | OSM/w479088386 | -1029.1, 3275.5 | new | street, 3.95 m, 9 points: 0.25 m above the running line, 4.20 m needed | 0 / 0.32 | 0.14 | 256.55 / 256.55, 268.43 | threshold | yes | pics/W-T/33-65_65-w479088386.png |
| reg 59_60 | OSM/w1350786537 | -2363.5, 2099.8 | grown | street, 3.95 m, 23 points: 0.25 m above the running line, 4.20 m needed | 0.54 / 0.5 | 0.33 | 225.86 / 225.94, 225.45 | old fault | yes | pics/W-T/34-59_60-w1350786537.png |
| reg 61_63 | OSM/w22756845 | -2037.1, 2903.9 | grown | street, 3.95 m, 493 points: 0.25 m above the running line, 4.20 m needed | 4.16 / 4.19 | 0.49 | 203.89 / 203.89, 203.96 | old fault | yes | pics/W-T/35-61_63-w22756845.png |
| reg 58_65 | OSM/w1181235645 | -2625.6, 3291.5 | new | street, 3.18 m, 20 points: +3.18 m from the height between its ends | 0 / 3.18 | 3.17 | 192.63 / 192.62, 211.96 | land read at other nodes | yes | pics/W-T/36-58_65-w1181235645.png |
| reg 60_63 | OSM/w1393474699 | -2188.8, 2712.4 | grown | street, 3.16 m, 182 points: +3.16 m from the surveyed height | 2.97 / 3.16 | 2.17 | 207.91 / 208.23, 210.68 | the route's own or a crossing floor moved | yes | pics/W-T/37-60_63-w1393474699.png |
| reg 60_63 | OSM/w1393474695 | -2190.7, 2713.2 | grown | street, 3.10 m, 178 points: +0.00 m from OSM/w1393474699, which it should pass over | 2.72 / 2.53 | 0.46 | 207.45 / 207.78, 210.66 | the route's own or a crossing floor moved | yes | pics/W-T/38-60_63-w1393474695.png |
| reg 53_61 | OSM/w106518154 | -3991.3, 2411.0 | grown | street, 3.00 m, 452 points: +3.00 m from the height between its ends | 2.88 / 3.0 | 0.14 | 196.39 / 196.52, 196.4 | the route's own or a crossing floor moved | yes | pics/W-T/39-53_61-w106518154.png |
| reg 60_63 | OSM/w906205240 | -2198.4, 2711.3 | grown | street, 2.98 m, 35 points: +2.98 m from the height between its ends | 2.71 / 2.98 | 0.11 | 213.43 / 213.72, 210.79 | the route's own or a crossing floor moved | yes | pics/W-T/40-60_63-w906205240.png |
| reg 53_61 | DI/1000420073052/0 | -3984.0, 2409.8 | grown | track, 2.85 m, 452 points: +2.85 m from the height between its ends | 2.79 / 2.85 | 0.09 | 196.41 / 196.49, 196.44 | old fault | yes | pics/W-T/41-53_61-1000420073052.png |
| reg 58_63 | OSM/w290298837 | -2627.9, 2883.0 | new | street, 2.65 m, 3 points: 0.25 m above the running line, 2.90 m needed | 0 / 0.25 | 0.01 | 194.94 / 194.91, 216.47 | threshold | no | pics/W-T/42-58_63-w290298837.png |
| reg 53_57 | OSM/w270463979 | -3911.8, 1245.9 | new | street, 1.81 m, 40 points: 2.39 m above the running line, 4.20 m needed | 0 / 3.23 | 3.21 | 188.53 / 188.53, 192.27 | cells cut elsewhere, another floor is nearest | no | pics/W-T/43-53_57-w270463979.png |
| reg 58_65 | OSM/w1181235643 | -2655.6, 3290.2 | new | street, 1.75 m, 3 points: 0.25 m above the running line, 2.00 m needed | 0 / 0.25 | 3.39 | 192.89 / 192.89, 192.91 | land read at other nodes | no | pics/W-T/44-58_65-w1181235643.png |
| reg 60_63 | OSM/w1393474696 | -2200.5, 2698.8 | grown | street, 0.94 m, 17 points: +0.94 m from the surveyed height | 0.71 / 0.94 | 0.23 | 211.38 / 211.62, 210.72 | the route's own or a crossing floor moved | yes | pics/W-T/45-60_63-w1393474696.png |
| reg 60_63 | OSM/w169522093 | -2193.9, 2722.8 | new | street, 0.62 m, 5 points: +0.62 m from the surveyed height | 0 / 0.62 | 0.32 | 213.55 / 214.68, 210.61 | the route's own or a crossing floor moved | no | pics/W-T/46-60_63-w169522093.png |
| reg 60_63 | OSM/w202220819 | -2209.4, 2721.7 | grown | street, 0.62 m, 51 points: -0.62 m from the surveyed height | 0.74 / 0.62 | 0.15 | 205.87 / 205.94, 205.82 | the route's own or a crossing floor moved | yes | pics/W-T/47-60_63-w202220819.png |
| reg 62_64 | DI/1000144536271/0 | -1636.5, 3160.8 | grown (under 0.05 m) | track, 17.38 m, 232 points: no floor at all | 17.19 / 17.18 | 10.58 | 210.09 / 209.33, 210.12 | old fault | yes | none |
| reg 62_66 | DI/1000144538072/0 | -1669.5, 3473.3 | grown (under 0.05 m) | track, 7.83 m, 72 points: the nearest floor is -7.83 m from the running line | 7.81 / 7.83 | 0.02 | 194.4 / 194.4, 194.47 | old fault | yes | none |
| reg 62_65 | DI/1000144538072/0 | -1671.7, 3425.4 | grown (under 0.05 m) | track, 7.54 m, 162 points: the nearest floor is -7.54 m from the running line | 7.53 / 7.54 | 0.02 | 194.42 / 194.42, 194.5 | old fault | yes | none |
| reg 60_62 | OSM/w199212244 | -2244.0, 2577.8 | grown (under 0.05 m) | street, 3.96 m, 1 points: the nearest floor is -3.96 m from the running line | 3.92 / 3.96 | 3.95 | 210.37 / 210.37, 210.24 | old fault | yes | none |
| reg 64_65 | OSM/w514033040 | -1253.2, 3340.6 | grown (under 0.05 m) | street, 3.48 m, 55 points: -3.48 m from the surveyed height | 3.46 / 3.48 | 0.05 | 193.35 / 193.33, 197.2 | old fault | yes | none |
| reg 53_61 | DI/1000420073067/0 | -3951.1, 2414.2 | grown (under 0.05 m) | track, 2.75 m, 453 points: +2.85 m from the height between its ends | 2.85 / 2.85 | 0.02 | 196.42 / 196.43, 196.45 | old fault | yes | none |
| reg 54_58 | OSM/w483064038 | -3691.1, 1527.6 | grown (under 0.05 m) | street, 1.10 m, 30 points: +1.10 m from the surveyed height | 1.09 / 1.1 | 0.01 | 197.46 / 197.47, 197.49 | old fault | yes | none |
| reg 58_60 | OSM/w183171442 | -2594.6, 2060.7 | grown (under 0.05 m) | street, 0.92 m, 69 points: -0.92 m from the surveyed height | 0.91 / 0.92 | 0.01 | 220.03 / 220.03, 220.95 | old fault | yes | none |
| reg 61_62 | OSM/w215116508 | -1828.3, 2457.4 | grown (under 0.05 m) | street, 0.81 m, 10 points: -0.81 m from the surveyed height | 0.79 / 0.81 | 0.01 | 236.92 / 236.91, 237.7 | old fault | yes | none |
| reg 63_62 | OSM/w1159996749 | -1332.3, 2655.4 | grown (under 0.05 m) | street, 0.67 m, 12 points: +0.67 m from the surveyed height | 0.66 / 0.67 | 0.0 | 242.67 / 242.68, 242.77 | old fault | yes | none |
| reg 55_56 | OSM/w1531345769 | -3521.9, 951.9 | grown (under 0.05 m) | street, 0.65 m, 3 points: -0.65 m from the surveyed height | 0.64 / 0.65 | 0.0 | 191.57 / 191.57, 199.68 | old fault | yes | none |
| reg 63_64 | OSM/w910909241 | -1430.1, 3140.6 | grown (under 0.05 m) | street, 0.64 m, 5 points: +0.64 m from the surveyed height | 0.63 / 0.64 | 0.04 | 219.71 / 219.72, 219.67 | old fault | yes | none |
| reg 60_63 | OSM/w133626208 | -2190.0, 2741.8 | grown (under 0.05 m) | street, 0.61 m, 7 points: +0.61 m from the surveyed height | 0.6 / 0.61 | 0.01 | 206.52 / 206.52, 205.94 | old fault | yes | none |
| reg 60_63 | OSM/w202220815 | -2205.1, 2748.2 | grown (under 0.05 m) | street, 0.57 m, 1 points: +0.57 m from the surveyed height | 0.56 / 0.57 | 0.01 | 207.42 / 207.42, 207.47 | old fault | yes | none |
| reg 60_63 | OSM/w906205241 | -2196.8, 2738.2 | new | street, no measure, 1 points: OSM/w27124962 is 1.5 m over OSM/w906205241: neither one level nor two, so no room limit under it | 1.6 / 2.41 | 1.14 | 210.73 / 209.14, 209.51 | the route's own or a crossing floor moved | yes | pics/W-T/48-60_63-w906205241.png |

Footpaths:

- footpath new 47, in noise run 20: 52_66 w239794981 -4196,3544 no measure; 36_68 w54915532 -8139,4042 no measure; 52_61 w250682929 -4115,2399 1.80 m; 77_65 w836922389 1971,3307 1.80 m; 28_53 w675212479 -10185,216 1.80 m; 36_68 w646405502 -8290,3977 1.80 m; 52_66 w485764457 -4086,3623 1.80 m; 52_66 w308399019 -4267,3551 1.80 m; 54_78 w314703068 -3645,6624 1.80 m; 60_73 w312045796 -2122,5261 1.80 m; 81_86 w25660095 3003,8625 1.80 m; 69_78 w1375602529 -50,6478 1.59 m; 54_78 w315259726 -3644,6624 1.20 m; 60_63 w1409426451 -2111,2727 no measure; 63_64 w172856036 -1473,3045 no measure; 53_57 w270466303 -3911,1248 no measure; 55_54 w26454844 -3350,604 no measure; 59_60 w724274092 -2354,2054 no measure; 60_62 w203160849 -2281,2486 no measure; 61_61 w543775755 -2018,2338 no measure; 65_61 w98550680 -979,2324 no measure; 60_62 w169696934 -2204,2571 5.60 m; 54_55 w974052774 -3633,863 3.54 m; 54_54 w170663945 -3608,674 3.39 m; 54_54 w929146047 -3608,674 3.39 m; 61_62 w1031507399 -1999,2474 2.19 m; 65_61 w421606936 -1045,2353 2.14 m; 52_60 w182144228 -4104,2119 2.07 m; 65_65 w326277392 -978,3379 2.03 m; 52_60 w323033092 -4096,1963 1.94 m; 64_61 w1030384279 -1263,2414 1.81 m; 64_65 w326267168 -1259,3238 1.80 m; 64_65 w1355201962 -1258,3238 1.80 m; 64_65 w27856001 -1261,3205 1.80 m; 54_56 w133330967 -3670,1166 1.80 m; 54_59 w1379152223 -3712,1782 1.80 m; 55_54 w542561038 -3506,649 1.80 m; 55_54 w542561058 -3504,641 1.80 m; 55_54 w494921200 -3323,616 1.80 m; 55_55 w542561044 -3517,782 1.80 m; 59_61 w249842498 -2438,2238 1.80 m; 59_61 w757537760 -2438,2238 1.80 m; 60_63 w717152302 -2257,2698 1.80 m; 62_64 w1330622565 -1601,3164 1.80 m; 63_62 w1253321339 -1562,2494 1.14 m; 53_57 w1435059484 -3904,1251 1.02 m; 61_64 w173031095 -1897,2933 1.01 m
- footpath grown 74, in noise run 66: 39_70 w203133780 -7536,4671 no measure; 52_66 w115742039 -4216,3580 no measure; 52_66 w308399038 -4260,3518 no measure; 52_66 w1357611291 -4289,3560 no measure; 52_66 w1537173586 -4225,3584 no measure; 74_71 w133027778 1319,4766 no measure; 77_65 w30094693 2016,3318 3.40 m; 77_65 w836922389 2016,3318 3.40 m; 77_65 w30094694 2017,3318 2.68 m; 79_67 w810238347 2653,3733 2.55 m; 52_66 w483078979 -4233,3556 1.95 m; 52_66 w24984375 -4072,3623 1.80 m; 52_66 w308398983 -4298,3539 1.80 m; 52_66 w308399013 -4293,3533 1.80 m; 56_46 w220908281 -3065,-1519 1.80 m; 68_43 w24527396 -108,-2099 1.80 m; 73_58 w922585545 996,1612 1.80 m; 87_74 w1372757067 4463,5475 1.80 m; 55_59 w1239621172 -3356,1919 1.57 m; 64_80 w669396585 -1304,7125 1.42 m; 52_61 w182144229 -4098,2241 1.16 m; 54_54 w927611483 -3595,555 no measure; 54_56 w27764051 -3654,1035 no measure; 54_56 w335569157 -3651,949 no measure; 54_56 w335569160 -3654,1035 no measure; 55_58 w1428765653 -3505,1437 no measure; 59_59 w169685533 -2531,1746 no measure; 59_60 w1350786535 -2356,2118 no measure; 60_61 w1246114630 -2291,2419 no measure; 60_63 w1273333803 -2227,2696 no measure; 60_63 w431095366 -2227,2696 no measure; 60_64 w1409213172 -2257,3106 no measure; 61_64 w1352713607 -1894,2942 no measure; 62_65 w1359818245 -1576,3251 no measure; 63_64 w1112285901 -1473,3045 no measure; 65_61 w1324108221 -1062,2402 no measure; 54_58 w996102488 -3708,1498 9.23 m; 60_62 w717152303 -2290,2624 8.85 m; 60_62 w1303211337 -2293,2618 8.78 m; 60_62 w431095582 -2295,2615 8.75 m; 60_63 w431095195 -2184,2699 7.22 m; 60_62 w1303211326 -2293,2614 6.84 m; 54_59 w335571834 -3704,1829 5.87 m; 54_59 w87249741 -3704,1829 5.59 m; 59_59 w600222779 -2531,1769 5.44 m; 54_59 w1414327921 -3718,1769 4.83 m; 61_63 w1228821295 -2031,2911 4.73 m; 61_63 w731841052 -1850,2780 3.99 m; 65_61 w233803329 -1030,2333 3.95 m; 54_55 w170663946 -3626,799 3.65 m; 54_54 w170663948 -3609,674 3.61 m; 59_61 w996338372 -2336,2280 3.59 m; 54_55 w974052773 -3633,863 3.52 m; 62_65 w905100049 -1784,3261 3.46 m; 62_65 w161388416 -1779,3260 3.27 m; 63_64 w172856036 -1501,3032 3.19 m; 63_64 w910804965 -1502,3032 3.07 m; 60_63 w37712709 -2203,2711 2.81 m; 61_62 w1031507399 -2013,2459 2.80 m; 54_58 w133330965 -3708,1499 2.61 m; 52_60 w182144227 -4104,2119 2.07 m; 61_64 w30761380 -1947,2963 2.06 m; 65_65 w151553300 -849,3285 2.00 m; 55_54 w698001343 -3512,662 1.97 m; 55_54 w698001344 -3511,661 1.91 m; 53_57 w1435059483 -3904,1245 1.80 m; 54_56 w200172062 -3669,1175 1.80 m; 59_60 w1350786538 -2344,2128 1.80 m; 59_61 w1261420623 -2340,2218 1.27 m; 59_61 w52722874 -2340,2218 1.25 m; 55_55 w255297775 -3490,748 1.16 m; 65_64 w1004460570 -1056,3102 1.14 m; 62_63 w1467344664 -1716,2737 1.08 m; 52_56 w817107322 -4161,1135 1.03 m
