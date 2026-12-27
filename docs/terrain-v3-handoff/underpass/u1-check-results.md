# Check of U1, `N/u1/underpass.patch` (27 December, HEAD 7447c3955)

**Verdict: do not land it as it is. There is one blocking defect.** Behind a cover, the rule solves ground that nothing shows to be covered as a tunnel. In 55_59 this puts about 170 m2 of false roof, 4.9 m high, over ground that the photo mesh sees open. HEAD has no roof there, the checker is silent about it, and the builder's report does not mention it. This is the fault of case (b), moved to another tile. The builder's own figures nearly all reproduce, and 60_63 and 60_73 are cured as claimed.

N is `$S/seams/next`, and O is `N/u1-check-results`. Scripts are in `O/tools`, runs in `O/runs`.

## 1. Blocking: a false roof over open ground behind a cover

**Real case: tile 55_59, way OSM/w1297337246 (56 m, layer -1).**
- `lows` gives: over 2.5-34.5 m (survey buildings), unsaid 34.5-56 m, covered 0.5-56 m. The way ends dead, so everything behind the building becomes tunnel.
- Reproduce: `bash O/tools/py.sh patch O/tools/prof.py 55_59 OSM/w1297337246`, and `lids.py 55_59`.

| Along the way | LiDAR | Photo mesh | HEAD, sheets | Patch, sheets |
|---|---|---|---|---|
| 36.5 m | 204.25 | 204.23 | 203.7 | 204.4, **208.7, 209.2** |
| 44.5 m | 204.27 | 204.28 | 203.5 | 204.4, **208.7, 209.2** |
| 54.5 m | 204.29 | 204.32 | 203.4 | 204.4, **208.7, 209.2** |

- From 22.5 m to its end the photo mesh sees the ground at 204.2-204.3 m, with nothing over it. (From 22.5 to 34.5 m a survey building outline is there all the same.)
- The top surface moves over 307 m2, 120 m2 of it outside every survey building. Of that, 166 to 176 m2 (two thresholds) is lid over ground the photo mesh sees; its median height over the photo mesh is 4.95 m.
- The running line did improve (median -0.76 to 0.08 m against the photo mesh). That is the only figure the builder gives. It compares the road, not what is drawn over it.
- The checker calls the route "clean" with the lid over it. So "11 -> 10" counts a cured evidence fault and hides a new visible one.
- The ramp lane's trial rule has the same lid here (166 m2). The patch keeps it.

**By hand (`O/tools/syn.py`, cases A, A3, C, D2). Flat ground at 200 m, LiDAR 200 m in the open. HEAD draws every one flat at 200 m with no roof.**

| Case | Patch |
|---|---|
| A: 14 m of building, then a paved level 0 yard, dead end | roof at 204.3-204.8 m over all 36 m of yard |
| A3: 10 m of building, then a yard surveyed as pavement | the same, 40 m |
| C: two 14 m passages with a paved yard between | the same, 29 m |
| D2: 6 m under the corner of a house, unsurveyed ground behind it | the same, 44 m |
| B: as A, but the far end meets an open street | right: open |

- A and B are the same yard. Only the street at the far end differs. A tile whose window cuts that street off would therefore roof a yard its neighbour leaves open (inferred, not solved as two tiles).
- In A and C the carriageway and the LiDAR both speak for open ground, and the rule still roofs it.
- The checker reports no more faults with the patch than on HEAD in any of these cases.

**Why.** In `lows`, `shut` runs from the cover to the end of the way (or to the next cover) wherever no open street is on that side, with no limit on length and no look at LiDAR. This goes against the task: treat as covered only what has something over it, and where neither can be shown stay as cautious as today.

**How common.** From the map alone (OSM outlines; an estimate, no survey or LiDAR): six dead-end ways have such ground behind more than 12 m of building, about 350 m in all: 32737072, 47431597, 78863658 (241 m), 1297337243, 1297337246, 1297337250. I can't say how many are open.

**What tells the two cases apart (a suggestion, not built or tested).** In 60_63 LiDAR on the unsaid end is 210.2 m, about 4 m over the underpass's floor: something is over it. In 55_59 it is 204.2 m, level with the street at the way's mouth. Unsaid ground whose LiDAR is on the street's own level should not get the gap. LiDAR would be used there only to refuse a roof, not as the road's height.

## 2. Other findings, not blocking alone

1. **A new lump in 60_63, not reported.** About 16 m2 round (-2144, 2801) goes from 203.0 to 210.4 m. LiDAR has 203.0. The photo mesh has 202.9 on part of it and 209-213 on the rest. It is at the edge of the ramp surface road/w349580754, far from the underpass. That surface has 9 member routes instead of 15, so this bit of lower carriageway probably went to the ramp (inferred). The mesh equals the trial's, so the trial has it too.
2. **60_63, the gap between the two decks (13.4-22.4 m along 1393474699).** LiDAR reads the floor there (205.9 m at 14.5-16.5 m) and the patch puts land at 209.7 m over it. The photo mesh has 207-208 m, so it is unclear. It is the same cause as section 1.
3. **Footpaths are left out of the builder's account.**
   - 60_63, OSM/w1388498701 (covered footway) gains a cluster, 3 -> 4: one point, +0.67 m from the surveyed height. Its largest cluster changes: 105 clearance points become 21, and 4 evidence points become 30, now down to -4.37 m. For about 3 m the deck over it is gone and the only floor is the lower one. The total stays 59 because OSM/w431095219 goes 2 -> 1.
   - 55_59, OSM/w1239621172 gets 18 clearance points and a step inside its old cluster. They are at the side of the new lid.
4. **Wrong or incomplete figures.** The deck over 202220815 is 3.65 to 4.19 m up, not 3.96 to 4.19. The fallback the table gives for 110_38 lies wholly outside that tile.
5. **The known garage limit** (a paved car park over a garage, its ramp missing from LiDAR) is stated honestly. I did not find a real case in the tuning tiles.

## 3. What I reproduced

- The patch applies on a fresh archive with autocrlf=true. verdict.py, expect.py and trace.py are byte for byte the same.
- **Suite:** 713 run, OK, 2 expected failures.
- **All nine tiles the builder lists:** cluster counts as reported, and mesh shas equal to the builder's for both HEAD and patch. 60_63 equals the trial's mesh.

| Tile | Street | Track | Footpath |
|---|---|---|---|
| 60_63 | 31 -> 21 | 5 -> 5 | 59 -> 59 |
| 60_73 | 5 -> 4 | 0 | 2 -> 2 |
| 55_59 | 11 -> 10 | 1 -> 1 | 41 -> 41 |
| 58_64 | 1 -> 1 | 0 | 4 -> 4 |
| 60_62 | 24 -> 24 | 1 -> 1 | 105 -> 105 |
| 39_70 | 5 -> 5 | 0 | 5 -> 5 |
| 17_51 | 2 -> 2 | 0 | 0 |
| 110_38 | 1 -> 1 | 0 | 0 |
| 65_66 | 0 | 0 | 5 -> 5 |

- **15 tuning tiles the builder did not use**, drawn at random (39_75, 43_86, 54_54, 55_56, 57_36, 57_55, 58_66, 59_64, 62_66, 63_65, 68_43, 76_71, 86_43, 87_73, 87_74): mesh, payload and report are the same on all 15.
- `lows` run on all 161 tuning windows: the same nine tiles hold such a way.
- **Photo mesh, 60_63 (solved minus mesh, median):** 27124962 2.62 -> 0.33, 906205240 1.48 -> -0.04, 906205241 0.55 -> 0.33. The other routes that moved there are nearer the photo mesh or within 0.15 m of it, except where a deck hides them (202220815 and part of the 1393474695 chain).
- **60_73:** the photo mesh does not reach it. The aisle now lies within 0.02 m of LiDAR (HEAD up to 0.29 m under it), with one sheet and no roof. One 6 m2 bit of land beside it drops 1.0 m, to 0.28 m under LiDAR (0.75 m over it before).
- 60_62, 58_64, 39_70, 17_51, 110_38: no top surface moved by over 0.3 m on 4 m2 or more. No tile has a hole.
- On HEAD the underpass test case climbs to 205 m, the aisle falls back and the partly built-over way has no covered part, as reported.
- With S.patch and walls.diff in one tree (one order tried), the three lanes' own test files pass (62).

## 4. Not done
- No imagery: no place was looked at in Google Maps or Street View. 55_59 and 60_63 were checked against IPR's photo mesh only. 60_73, 39_70, 17_51, 110_38 and 65_66 stay unverified by me.
- Not repeated: the builder's eight deliberate breaks of the rule, and his 30 unchanged tiles. For his city table I reran his own script (the same output), so its method is not checked independently.
- No gate, no city build, no look in the game, and no solve with the three lanes' patches together. No held-back tile was solved or looked at; the counts in section 1 use map geometry only.

The cache links are removed, no process of mine is running, and the worktree is clean.
