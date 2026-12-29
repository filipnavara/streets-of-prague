CAR PARK LANE (p1d). The false wall and the slot are both cured by general rules, and the 60_63 car park stays cured. The gate H -> K4 still says FAIL: 33 pass, 4 fail, 3 open. It asks for six names, all in 60_62 and 60_63. The lip at the steps has another cause and is left.

FILES (N/p1d = $S/seams/next/p1d)
- N/p1d/1-roof-edges.patch is the whole change on a43d0caa2. It replaces the p1c patch and does not go on top of it. It was checked to apply with git -c core.autocrlf=true apply; sha256 starts 7e2bc39e4b41.
- N/p1d/COMMIT.txt is the commit message, which names what is left.
- N/p1d/REPORT.md is the report, and N/p1d/pics/1-sections.png has sections before and after.
- N/p1d/out has gate-H-K4.txt, mutants.txt and K4-places.txt.
- The final solve is $BIG/p1d/runs/K4.

CAUSES (by ablation)
1. **Wall across w37712709.** Where two floors end in one line, the survey files each point on both levels with one height. A corner of the paving over the walk was filed at 206.94 m, 4.3 m under its neighbours. The slab dipped to it, too little room was left, and the cell was filled solid. Now the slab is at 211.29 m over a floor at 205.84 m.
2. **Slot at 50.084797, 14.435654.** p1c took a deck's joint away because of LiDAR at a brink (206.2 m), although the survey's ground lines there say 209.83 to 210.78 m and the deck is at 210.43 m. Now it is closed, at 210.43 m.
3. **The lost 4.75 m2 of w1335929231.** It has the first cause, and covered ways under surveyed paving also got no roof. It is cured: 211.33 m over 205.97 m, photo mesh 211.29 m.
4. **Lip at w37712710.** This is not the same cause. The treads are counted down from the walk, which is lower now. It is listed, not cured.

RULES
- A point filed on both levels says nothing of the roof where it is lower than another edge point by more than stairs climb, or lower by over 0.35 m where a mapped covered way goes through. It also does not lift the floor below or the ground before it.
- A covered way under surveyed paving gets a roof. If nothing tells its floor's height, the open ground at its way in does. No tuning tile uses that second part; it cures only a place made by hand.
- A joint that LiDAR speaks against stays if all the survey's ground lines at it agree with the deck.
- A floor with low ground all round is one piece with that ground. The whole suite showed the need: without it Real.test_all_routes_pass failed with a 0.69 m step at OSM/w175150012.

No limit was loosened and no place is named in the code. The solver reads neither the photo mesh nor V2 heights, E1 is not narrowed, and verdict.py has the same bytes.

TESTS
- The whole suite passes: 976 tests, with the 2 expected failures.
- The general test (class CoveredWays) walks along covered ways and fails on any upright face across them.
- On p1c, 17 of the 62 tests in test_terrain3_raised.py fail. 7 of those are errors, because function arguments changed.
- 20 mutants, Q7 and Q10 among them, are all caught, and the control passes. They were run on the raised and roofdeck test files only, not solved on tiles.

TILES AND GATE
- All 163 units were solved with the final code. 12 units in 11 tiles differ from H: 51_17, 55_59 (both sets), 57_55, 83_63, 85_54, 94_40, 99_61, 54_57, 54_59, 60_62, 60_63. These were judged again with H's checker; H's records were reused for the rest.
- Along every mapped way in those tiles, no walked way is newly blocked. The one new hit is a point of the deep metro line w655413086, whose plan position crosses a floor far above it.
- Car park against the photo mesh, in the open, median / p95 in metres:

| Part | Now | H |
|---|---|---|
| Lower level near the wall | 0.03 / 0.28 | 1.08 / 2.23 |
| Upper level | 0.12 / 0.26 | 0.14 / 3.40 |
| Slab along the wall | 0.26 / 0.37 | 2.92 / 3.82 |

- Regions footpath over 1 m off the photo mesh went from 243.6 to 206.8 m2. The noise-floor allowance passes for every class.

LEFT
- The six names, worst figure in H and now:
  - w1393474695: 3.05 to 3.40 m.
  - w199212244: 3.92 to 3.94 m.
  - w717152303: 7.86 to 8.75 m at one place; its other cluster went from 81 fault points to 2.
  - w37712709: 2.72 to 5.29 m, where the map joins the walk to a path on the roof over it.
  - w37712710 and w1471694688: the same lip, 0.4 m, new.
- The other two gate failures are land against the photo mesh: 1 m2 nearer and 4 further in the census, 2 and 4 in the regions.
- The passage w1335929231 has a step of 1.5 m at each end (3 m in H).
- 60_62 lost 7 m2 of lower floor. 6 m2 are stacked floors that became one; 1 m2 is filled at 208.5 m where the photo mesh has 210.5 m.
- Two small footpath places are further from the photo mesh: 1.6 m2 in 54_57 and 1.1 m2 in 60_62.

NOT DONE
- Google Maps, Street View and the game were not looked at, so every place here stays unverified.
- There was no city build, no deployment and no fresh-draw tile.

The worktree was only read. My junctions are unlinked and none of my processes is running.
