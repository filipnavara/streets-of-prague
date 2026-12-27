# P1, check of the rule: the car park is cured, but the patches should not go in as they are

`N` = `$S/seams/next`. This is the content of `N/p1-check-rule/REPORT.md`. HEAD is 442c021e2; "patched" is HEAD with both patches of `N/p1`.

## Verdict

**The cure is real.** My own solve of 60_63 gives the builder's "after" numbers for all four zones (for example lower paving 0.07 / 0.38 m, upper 0.12 / 0.28 m). I found no place-specific id, tile, coordinate or tuned constant, and no change to the checker, the verdict or the gate. No LiDAR is read under cover: `raised` uses only the survey and the map.

**Five defects block it.** B1 to B4 are cases where HEAD is right and the patched code is wrong. B5 is the tests. None of B2 to B4 was seen in the 161 tuning tiles; B1 happens in a mild form.

## Blocking defects

All cases are in `N/p1-check-rule/tools/cases.py` and `cases2.py`. Run one with `bash N/p1-check-rule/tools/py.sh P <that file> <case>` after linking the caches again. Low ground is 200 m, the roof 206 m.

**B1. A passage at ground level is filled up to the roof** (`passage_surveyed_unmapped`, `passage_footway_untagged`, `cycleway_passage`).
- The place: a 6 m wide passage right through the hall under the square. The survey has it as pavement or cycleway at level 0, with its edges at 200 m. The map has no way there, or a footway or cycleway without a cover tag.
- HEAD has the floor at 200.0 all the way. Patched, it is 206.0 from the front wall inwards, so the passage is closed and the mapped way meets a 6 m wall (new "step" and "support" faults).
- Cause: `grounded` treats level-0 pavement and cycleway as something underneath (`UNDER_DECK`). `raised` counts only road, tram and rail.
- The exception is deliberate, because the car park's slab lies wholly over such pavement (125 m2). So adding the two kinds would undo that part of the cure. The rule needs a way to keep both floors.
- In the real tiles: under two level-2 streets in 60_62 (121 and 100 m2 of surveyed level-0 pavement), the share with a floor more than 2 m below the street falls from 90 % to 13 % and from 98 % to 12 %. Whether that lower floor is really open there is unverified. The builder's "no place lost its floor" is true only of places with no floor at all.

**B2. A subway comes out on top of the roof if its way out has a point before the wall** (`arcade_depths`, `arcade_near_vertex`).
- The new code in `afoot.subways` looks for the wall only as far as the next point of the way. The records have a point at least every 5 m (`build.dense`).
- Patched, the subway's floor is 200.0 at 2 and 4 m behind the front, and **206.0** at 5, 6 and 8 m. At 2 m deep with a map point 1 m from the start it is also 206.0. HEAD gives 200.0 to 200.1 in every case.
- The builder's test misses it because its way out is one 12 m segment that never went through `restrict`.
- In the seven changed tiles no subway rose this way.

**B3. Rule 2 closes a real underpass under a bridge** (`viaduct_shop`).
- The place: a mapped bridge (`bridge=yes`, layer 1) over a valley, a small survey building under part of it, and a foot tunnel (`tunnel=yes`, layer -1) through that building at the valley's level.
- Without the building, both trees open the space (floor at 200.0 under the deck). With it, HEAD still does. Patched, everything is solid at 206.0.
- `below_deck` had found the height, 200.0 m, and the rule throws it away. The report then says "nothing in the survey or the map to give its height", which is untrue. The message must say what happened.
- The two metros that caused the pits are at layer -3. The rule as written also catches everything one storey down.
- This narrows owner's rule E1, so it needs the owner's yes in any case.

**B4. Where the surface goes on past the building, the ground below is still bent up** (`square_past_building`).
- The place: a level-1 square with its outer 20 m on columns and the rest on a hall.
- HEAD keeps the ground below at 200.0 to 200.2 throughout. Patched, it climbs from 200.1 to 206.0 over the 20 m under the columns, because there is no surveyed line at the hall's wall and so no wall.
- This is the owner's original fault, moved to another place.

**B5. The tests do not hold the rule.** Of 17 mutants, 13 survive all 11 new tests; the unchanged control passes.
- Caught: no heights in `Faces`; no soft heights on the land; no step past the wall in `subways`; covered ways not left out.
- Survived:

| Mutant | What it removes |
|---|---|
| M2 | The rule that a top line does not hold the ground at its foot |
| M5, M6 | A surface's own level before other levels; the fallback to other levels |
| M8, M9, M10 | Leaving out mapped streets; leaving out surveyed road, tram and rail; the exception for sunk ways |
| M11 | Only over a building |
| M12, M13 | Levels above 1; walls and building edges as edges |
| M14 | The exception for steps in `subways` |
| M15, M16 | Rule 2 only for sunk ways; keeping the part outside the building open |
| M17, M18 | The 4 m2 limit (400 passes); the 1 m reach of the brinks |

- M2 matters in reality: without it, 60_63's lower paving has a slope p95 of 0.88 instead of 0.15 and reaches 207.2 instead of 206.3 m. The builder's rule is right there, but nothing tests it.
- M5, M6 and M18 change the car park by 0.02 m or less, so those parts have neither a test nor a shown need there.

## Serious, but HEAD is wrong there too

- **One bad edge tilts a whole surface.** Heights run straight from edge to edge with no check.
  - A taller building's edge at 218 m on the far side lifts a 206 m square to 215 m (`building_edge_on_rim`).
  - Two roofs at 206 and 210 m that share a line: the lower rises to 209.6 m if only the top is filed, and no wall is made between them (`two_roofs_side_by_side`).
  - A foot line filed at level 1 pulls a 210 m square down to 200.4 m (`foot_filed_level1`).
  - Two surfaces in the real tiles have edges that disagree by over 1 m at one spot: ZPS/1000418334275 in 60_62 (205.8 to 210.6 m) and the car park's slab, ZPS/1000332685032.
- **Two storeys on one building depend on the order of the list** (`two_storeys`). The upper terrace is at 210 m if it is listed first and at 206 m if last. No overlapping pair exists in the tuning tiles.

## Minor

- A straight single edge gives no height, silently: the surface stays at 200.2 m as on HEAD, and nothing is reported (`one_edge`).
- A parapet line at 207.1 m lifts the square by up to 0.2 m (`parapet`).
- At a step of 0.8 m or less no wall is made; at 1.2 m one is. That is the existing `STEP`, not new.

## What held

These cases came out right or better than HEAD: stairs up to a terrace, stairs along the wall, a sunken yard, a loading ramp into the hall, ground that slopes past a flat roof, a wall with a coping line, missing LiDAR, a platform, a street tunnel under the square, and a roof garden (its flat part).

`wrong_edge`, a short side 4 m too low, bends only the last 15 m or so.

## The same place from two windows

I solved three places from the records of both 60_62 and 60_63 and compared the top floors.

| Place | Over 0.1 m, HEAD | patched | Over 0.5 m, HEAD | patched |
|---|---|---|---|---|
| Tile border, 3,000 m2 | 164 m2 | 127 m2 | 0 | 0 |
| Car park, 2,200 m2 | 111 m2 | 71 m2 | 17 m2 | 5 m2 |
| Streets by the arcade, 3,000 m2 | 332 m2 | 24 m2 | 22 m2 | 3 m2 |

- The patches make the windows agree better. They do not agree fully: up to 4.6 m at (-2191,2721) in both trees, and 4.4 m at (-2296,2598) patched.
- `raised` itself differs between the windows by up to 0.20 m (18 m2 over 0.1 m), and on 156 m2 only one window has a height. `restrict` drops the edges outside the box, and the surface is read from what is left. In the two tiles this is far from the shared border.
- On the border of the two solved tiles, the length over 0.5 m apart grows from 16.5 to 23 m. The growth is at x -2147 to -2123, a seam HEAD already has; it widens by about 0.1 m.

## Corrections to the builder's report

- **57_55 can be judged.** It has no photo mesh, but open LiDAR is readable beside the surfaces. On 162 m2 of open ground that moved over 0.3 m, the median error falls from 0.99 to 0.32 m. The p95 rises from 2.88 to 4.06 m, so some of it got worse; I did not trace which.
- **60_62, below the street near (-2254,2577):** on the 18 m2 where the photo mesh shows the low floor, the 90th percentile of the error rises from 0.89 to 1.66 m. Leaving the three surfaces over pavement and ZPS/1000418334275 out of the rule brings it back to 0.89 m. The three alone give 1.29 m, the fourth alone 1.89 m.
- **60_62 near (-2291,2595)** got better, not worse, over the 53 m2 as a whole: median 0.29 to -0.03 m, over 0.5 m 29 to 12 m2. The builder lists 5 m2 there as worse; both can be true.
- **The suite:** my run had 736 tests with 3 errors, all in the gate's tests (`gate_floors`, `gate_labels`), while other solves were running. Those two modules pass on both trees when run alone (52 tests). They look like a clash over temporary files, not a fault of the patches, but I did not find the cause.

## What would clear it

1. B1: keep the lower floor where the survey has level-0 pavement or a cycleway right through a building, and still give the arcade's slab its height.
2. B2: follow the way out to the wall, over all its points, and test it with records that went through `restrict`.
3. B3: keep the hollow where the way's own height is known and it is one storey down; correct the message; ask the owner about E1.
4. B4: put a wall where the surface leaves the building, or carry its height on over the part past it without touching the ground below.
5. B5: a test for each surviving mutant, M2 first.
6. The two new footpath faults over 1 m still fail the gate and need the owner's acceptance or a fix. For w37712708 I see that its accidental lower floor (207.5 to 209.7 m) is gone and the path now lies on the slab. The steps (level -2;0) have no floor of their own in either run at the points I sampled.

## Not done

- I did not check the version for `N/s3-fix/patches`, nor run the gate again.
- I opened no Google Maps, Street View or picture; every place other than the car park stays unverified.
- I did not re-solve the 161 tiles. For the other changed tiles I read the builder's kept solves (`N/p1/runs/F`) against run U.
- No held-back tile was solved or looked at. The worktree was only read, nothing was committed, my cache links are removed, the links of `N/u1-gate/code/P` are in place, and no process of mine is running.
