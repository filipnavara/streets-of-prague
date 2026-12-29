# Stairs: why 206 faults, and a net of heights for mapped flights

29 December 2026, on dbe93c04a, against baseline N. All 163 units solved and judged. Every place is **unverified**: no imagery was opened. The photo mesh only judged.

## In short

- **Footpath clusters 855 -> 739.** Streets 246 -> 245, tracks 93 -> 93.
- **On ways mapped as steps: 206 -> 127**, over 1 m off 106 -> 69.
- **The gate does not pass** (30 pass, 6 fail, 4 open; baseline rules). 33 clusters are to be fixed or accepted by name, listed below. So: the patch is complete and tested, but **not ready to land** until those are accepted.
- The 47 clusters on flights below ground (subway stairs, escalators, building passages) are **not touched**.
- The owner's example, OSM/w270463981 in 53_56 (50.068964, 14.411345), is now drawn: 188.6 m at the street to 192.3 m at the top (the owner said 192.4). It still counts as a fault, 1.54 m: the checker wants 190.8 m at the top, where LiDAR has 192.2.

## Causes: the 206 clusters

| Mechanism | Clusters | Over 1 m | Gone now |
|---|---|---|---|
| LiDAR and the checker agree, the floor is elsewhere: the flight is laid on land that reads no LiDAR beside a wall | 57 | 34 | 34 |
| Only a step at an end or on the way: not joined, or cut by a wall | 57 | 7 | 49 |
| Stairs of a subway (one storey down) | 34 | 24 | 0 |
| LiDAR, floor and checker all differ | 17 | 17 | 6 |
| The floor is on LiDAR, the checker elsewhere: checker or map | 17 | 16 | 2 |
| Escalators to a subway | 9 | 3 | 0 |
| Headroom or a gap only | 8 | 1 | 5 |
| Passages through a building | 4 | 4 | 0 |
| Not in the solve at all ("absent") | 3 | 0 | 0 |

Every cluster with its tile, way, lat/lon, size and what it is now is in `out/clusters.tsv`. "Gone" means no cluster of that way within reach of the old one.

**The largest cause.** The land's fit drops LiDAR near walls. A flight beside a wall is about 2 m wide, so all its LiDAR is dropped and it takes the height of the ground above or below. The old code made steps only by smoothing that wrong land.

**Below ground.** No faulted flight is mapped at -2 or lower, so none falls under the decision not to draw deep walks. Of the 47, 43 are stairs or escalators that are drawn, and 4 are building passages. I cannot say from the tags which belong to metro stations. They have several causes (headroom at the foot, the subway laid against the street, heights that disagree in 65_61), not one.

**Flights "wrong way up"**: none was found as a cause of its own.

## What the patch does

`patches/1-stairs.patch`: new `terrain3/stairs.py`, changes in `fill.py`, new `test_terrain3_stairs.py`.

All open flights, and the first 12 m of each path or street that joins one, are solved together as one net of heights:

- LiDAR on the flight's own line counts, less where it is spread by a wall. It is not read under roofs, covers, decks or on streets.
- A flight ends at the height of the street, platform, deck or subway there. A railway never holds one.
- step_count and incline are weak evidence. Nothing is steeper than 0.62 m a metre.
- If the height of an end stays unsure (over 0.45 m), the flight is not drawn.
- A joined path takes the survey before LiDAR on open ground.
- A flight tagged with a layer and ending on a bridge deck reads no LiDAR, which has the ground under it.
- The land gives way to the flight, out to a wall beside it.

## Choices to know about

1. **The survey rule costs 12 clusters.** Without "the survey beats LiDAR" for joined paths the count is 727 (run b3), with it 739 (d1). It is kept because it is the owner's rule. Two attempts were made at it; the second is what is in the patch.
2. **53_61, OSM/w250682926** (50.081260, 14.410037), a flight up to a footbridge, counts as *worse*: 1.97 -> about 6.6 m. The checker takes the ground under the stairs for the stairs. The photo mesh says the new one is better: median error 4.83 -> 1.38 m. It also causes the gate's "land over 1 m off LiDAR" failure (2941 -> 2947 m2).
3. **A rule that failed and was taken out:** not drawing a joined path that ends at a cliff. It cured about as many places as it broke.

## Checks

| Check | Result |
|---|---|
| Photo mesh, 233 open flights | within 0.3 m: 1698 -> 1983 half-metres of 4259; over 1 m: 2041 -> 1900; 40 flights better by 0.2 m, 15 worse |
| Ways followed at 0.25 m, 60 tiles that changed | 269 passages newly blocked, 353 newly open |
| Floors lost (no top now) | 10.9 m2 in 36 small places; 28.1 m2 in 48 regained |
| New pits or slots up to 2 m wide | 75.7 m2 in 104 places; 51.4 m2 in 60 cured |
| New fins or spikes up to 2 m wide | 79.7 m2 in 104 places; 33.0 m2 in 51 cured |
| Pits or slots up to 5 m wide | 458 m2 in 227 places new; 163 m2 in 116 cured |
| Tile borders apart by over 0.1 m | 4248 -> 4241 m over 120 borders |
| Mutants | 26 of 27 caught; the last (a wall across a flight) changes nothing |
| New tests on the old code | 3 fail by behaviour, the rest because the module is missing |

**More pits, slots and fins are made than cured.** Part of that is what stairs beside a wall look like to the scan, but I did not sort them, so take it as an open point. Largest lost floors: 57_55 (50.067811, 14.425688) 3.8 m2; 54_54 (50.065715, 14.415205) 3.7 m2; 54_58 (50.072698, 14.414998) 3.5 m2; 58_65 (50.089124, 14.428008) 3.1 m2.

New gaps at tile borders: 54_58/54_59 (50.074748, 14.413703) 7.39 m at one sample; 64_61/65_61 (50.081202, 14.450736) 1.31 m; 55_54/55_55 (50.065759, 14.416513) 1.24 m.

Flights the photo mesh finds worse (N -> now, median m): 55_58 w1428765654 (50.073290, 14.417245) 0.04 -> 1.76; 62_65 w258740484 (50.089507, 14.441860) 4.73 -> 5.93; 58_65 w344865870 (50.089150, 14.428000) 3.02 -> 4.08; 55_57 w842006280 (50.072232, 14.416892) 0.47 -> 1.31.

The final code differs from the one run d1 used only in how one value is passed; six tiles solved again are identical to the last triangle.

## New or grown faults the gate wants named

"Grown" in 62_65 is the viaduct that is not drawn: the ground beneath it is now lower, the count is the same (376 points).

| Tile | Way | lat, lon | | Size |
|---|---|---|---|---|
| 52_66 | OSM/w1177224811 | 50.092709,14.407720 | new | 2.54 m, 8 points: +2.54 m in 0.5 m |
| 52_66 | OSM/w163367302 | 50.092677,14.407739 | new | 1.80 m, 2 points: 0.40 m above the running line, 2.20 m needed |
| 52_66 | OSM/w308398998 | 50.091179,14.405508 | grown | 4.50 m, 7 points: -4.50 m in 0.5 m |
| 52_66 | OSM/w308399017 | 50.091434,14.405781 | new | 1.80 m, 2 points: 0.40 m above the running line, 2.20 m needed |
| 52_66 | OSM/w308399062 | 50.091206,14.405976 | new | 1.80 m, 2 points: 0.40 m above the running line, 2.20 m needed |
| 57_36 | OSM/w169334933 | 50.024966,14.425189 | grown | 1.80 m, 9 points: 0.40 m above the running line, 2.20 m needed |
| 57_36 | OSM/w37520083 | 50.025019,14.425178 | grown | 1.05 m, 5 points: +1.05 m from the surveyed height |
| 57_55 | OSM/w579560169 | 50.067820,14.425809 | new | 1.80 m, 15 points: 0.40 m above the running line, 2.20 m needed |
| 69_78 | OSM/w1123307101 | 50.117823,14.464888 | grown | 3.84 m, 7 points: -3.84 m in 0.5 m |
| 69_78 | OSM/w34149389 | 50.117872,14.464937 | grown | 4.00 m, 13 points: -4.00 m in 0.5 m |
| 77_65 | OSM/w836922389 | 50.089186,14.492796 | grown | 1.80 m, 4 points: 578.0 m of 583.3 m delivered |
| 52_60 | OSM/w182144229 | 50.078733,14.408280 | new | 1.80 m, 3 points: 0.40 m above the running line, 2.20 m needed |
| 53_61 | OSM/w250682926 | 50.081239,14.410039 | grown | 6.58 m, 60 points: +6.58 m from the height between its ends |
| 54_57 | OSM/w927675036 | 50.072425,14.414879 | grown | 1.80 m, 5 points: 160.2 m of 162.0 m delivered |
| 54_57 | OSM/w927675038 | 50.072434,14.414508 | new | 1.80 m, 6 points: 0.40 m above the running line, 2.20 m needed |
| 54_59 | OSM/w335571834 | 50.076082,14.413851 | grown | 2.73 m, 2 points: -2.73 m from the height between its ends |
| 55_54 | OSM/w255297806 | 50.065694,14.416330 | grown | no measure, 1 points: no floor at all |
| 55_54 | OSM/w291286772 | 50.065671,14.418743 | new | no measure, 2 points: no floor at all |
| 55_55 | OSM/w698001343 | 50.066052,14.416605 | new | 1.80 m, 3 points: 0.40 m above the running line, 2.20 m needed |
| 55_55 | OSM/w757691830 | 50.066402,14.416872 | new | 1.80 m, 3 points: 0.40 m above the running line, 2.20 m needed |
| 59_60 | OSM/w29117100 | 50.078922,14.432876 | grown | no measure, 93 points: -0.20 m from DI/1000144536679/0, which it should pass over |
| 59_60 | OSM/w29117100 | 50.078859,14.432745 | new | 1.80 m, 6 points: 0.40 m above the running line, 2.20 m needed |
| 59_60 | OSM/w383862797 | 50.078700,14.432854 | new | no measure, 1 points: no floor at all |
| 59_61 | OSM/w996338370 | 50.080168,14.432922 | new | 2.04 m, 4 points: +2.04 m from the surveyed height |
| 61_62 | OSM/w1170982750 | 50.082947,14.440122 | new | 1.05 m, 3 points: +1.05 m from the surveyed height |
| 61_62 | OSM/w1170982751 | 50.082947,14.440129 | new | 1.08 m, 4 points: +1.08 m from the surveyed height |
| 61_64 | OSM/w693877492 | 50.086841,14.437085 | grown | 2.08 m, 25 points: -2.08 m in 0.5 m |
| 62_65 | DI/1000144538072/0 | 50.089660,14.441916 | grown | 6.41 m, 376 points: the nearest floor is -6.66 m from the running line |
| 65_61 | OSM/w47430338 | 50.081228,14.450818 | new | 1.89 m, 67 points: -1.89 m from the surveyed height |
| 65_61 | OSM/w47430339 | 50.081215,14.450804 | new | 1.14 m, 4 points: -1.14 m in 0.5 m |
| 65_61 | OSM/w98550683 | 50.081228,14.450818 | new | 1.88 m, 57 points: -1.88 m from the surveyed height |
| 65_63 | OSM/w335885374 | 50.084255,14.452662 | grown | no measure, 6 points: no floor at all |
| 65_65 | OSM/w926207415 | 50.089261,14.452103 | grown | 1.80 m, 15 points: 0.40 m above the running line, 2.20 m needed |

"1.80 m" with "0.40 m above the running line" is something 0.4 m up within a walker's width, at a joint beside a wall. In 59_60 (50.078922, 14.432876) the ground is whole: the checker's walker is led onto the tunnel floor below by a step on the way.

## Not done

- The 47 clusters below ground.
- 23 of the 57 "laid on land" clusters are still there in some size, 13 of them over 1 m off and one a small hole in the floor. Largest: 62_65 w258740484 (50.089507, 14.441860) 6.52 m, under a viaduct's track; 55_58 w1428765653 (50.072557, 14.416643) 6.21 m.
- The 3 flights not in the solve: 58_65 w400953195 (50.088589, 14.428915), w400953200 (50.088593, 14.428725); 59_59 w28835393 (50.074978, 14.430204).
- The new pits, slots and fins, not sorted; the three new gaps at tile borders.
- Any look at imagery.

## Tests

All 29 terrain3 test files pass on the final code (28 new tests). An earlier version failed one stage test; that was fixed and everything run again.
