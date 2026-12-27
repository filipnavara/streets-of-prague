# U1 check: the rule in `corridors.lows` (27 December, HEAD 7447c3955 + N/u1/underpass.patch)

**Verdict: do not land it as it is.** The cure for 60_63 is real. But the choice to solve unsaid stretches next to a cover as covered draws false roofs over open ground. It already does so on a tuning tile, 55_59, where the builder reports an improvement. The checker does not report that roof. There are three blocking defects.

I checked no place in Google Maps or Street View. Every place here is unverified except by the photo mesh, where I say so.

## Blocking

### B1. A false roof over an open yard on tile 55_59, which the checker does not see
OSM way 1297337246 is a 56 m dead end. The survey has buildings over it from 2.5 to 34.5 m, and the last 21.5 m are "unsaid". `lows` covers 0.5 to 56 m.

- **Drawn by the patch:** land at 209.2 m, its underside at 208.7 m, and the street at 204.4 m below it. HEAD has only the street there, at 203.4 to 203.8 m.
- **Photo mesh:** its top is 204.2 to 204.3 m from about 24 m along the way to its end, so that stretch is open to the sky. LiDAR is also flat at 204.2 to 204.3 m there (range 0.01 to 0.06 m).
- **Size:** within 20 m of the way, 181 m2 stand more than 2 m above both HEAD and the photo mesh. 114 m2 of it are outside every survey building (land/19 and land/10).
- **Checker:** no problem names the way in the patched run, and its one HEAD cluster is gone. The tile's "11 -> 10" therefore counts a better street height (a real gain) and is silent about a new slab about 5 m up.
- The trial rule has the same slab. It is the fault of 60_73 (b) again, on another tile.
- The builder compared only the street's own height with the photo mesh, not what lies over the street.

Reproduce: `slab.py`, `roof.py` (they read the builder's own runs, base, trial and p4).

**Cause:** in the `shut[...]` line, an end with no open street (`back` or `on_` is None) covers everything to that end, however long it is. The 12 m limit applies only towards an open street.

Synthetic cases, solved with both trees. HEAD draws no roof in any of them:

| Case (`cases.py`, `more.py`) | Patch |
|---|---|
| B1: a gateway house 7 m deep, then 63 m of open unsurveyed yard to a dead end | tunnel to the end, land 4.3 m over the street |
| B3: a gateway 14 m deep, then a yard that is surveyed level 0 carriageway with flat LiDAR | the same, 56 m of it, against the open evidence |
| A4: an open cut 70 m long, not surveyed as carriageway, with one footbridge 10 m from each end | 69 m of tunnel |
| A5: one footbridge crossing at a slant, 10 m from the start of a dead end | 69.5 m of tunnel |
| C2: an 11 m open ramp between walls down to a house | 10 m of the ramp roofed |

A4 and A5 also break the builder's statement that a footbridge does not make a street a tunnel. MOUTH is compared with the distance from the first cover to the last, not with the length that is covered. In B1, B3, A4, A5 and C2 the checker's fault counts are the same with and without the roof.

**What the fix must keep:** 60_63 needs its 28 unsaid metres not to take the upper deck's edges. That can be had without a roof: refuse those edges on an unsaid stretch, or keep the stretch's own height but not lift the land over it. I did not try either.

### B2. The same street is judged differently from two windows
A way cut by the window's edge looks like a dead end, so B1's rule covers it to the cut.

- **Case W (`more.py`):** a house over 10 m, then 66 m in the open, then an open street. Whole, `lows` covers 4.5 to 15.5 m. The same records cut by `restrict` at x = 92 give 5.5 to 72.4 m, and land 4.3 m over the street. Two neighbouring tiles would not meet.
- **City, map only (`win.py`):** 32 of the 141 ways cross more than one tile. With OSM outlines for buildings and the paving taken to speak everywhere, one is judged differently over more than 3 m: 78863658 (294 m, tiles 20_42, 21_41, 21_42), over 113 m. With the paving silent, none is. This is an estimate, as the survey was not read.
- A cut end should count as unknown, not as a dead end.

### B3. LiDAR is read under a neighbour's real cover on a partly open way
`Cover.of` puts a street under another street's covered way at its layer (within FOOTPRINT) only if the street is not in `self.ways`. A partly open way stays in `self.ways`, so that test is skipped for its open part.

- **Case P (`more.py`):** a tunnel=yes at layer -1 runs 3.5 m beside the way, from x = 35 to 70.
- **Way wholly open:** LiDAR is refused at x = 40 to 68. That is right.
- **The same way with a 2 m house at its far end:** LiDAR is read at every one of those points.
- **HEAD:** refused in both.
- I found no real place for this. The fix looks small: include ways that are in `shown` in `mine`.

## Should be fixed, not blocking alone
1. **A mapped square is over a street only at its outline.** `lows` reads a closed way tagged area=yes as a line, and leaves out a driven area altogether. A garage under a highway=pedestrian area that the survey files as carriageway comes out open for 65 of 70 m (D1). Under a highway=service area at layer 1 it is open for all 70 m (D2). `shape(w)` already gives the polygon. In the city I found one such way, 476287883 (5.3 m, under area 140304144). Areas mapped as relations were not looked at.
2. **Missing LiDAR counts as level LiDAR.** `Lidar` fills holes with the window's median. With a hole over the way, `lows` says 70 m "in the open" (I1). The windows I read have no holes. For an open street HEAD does the same, but here the filled value is taken as evidence.
3. **The tests are thin.** I tried 20 mutants and the new tests caught 6. Not caught, among others:
   - no steepness limit, and no spread limit (each alone)
   - a cover of any length passed over
   - LiDAR not hidden under roofs
   - the joining street not checked for being in the open
   - a cover far from any open street solved as covered
   - the tail always covered, whatever the distance
   - canopies, mapped decks or tramways not counted as over
   - `level` ignored in `rank`

   Some may be masked by another condition, and `grounded` not keeping `lows` may only cost time. The builder's "seven of eight" does not show this.

## Attacks it withstood
- **Tags:** level "-1;0" is read as open where the evidence is. Layer "-1;0" is not below ground to `layer`, as on HEAD. Layer -1 with bridge=yes is left to `decked`, as on HEAD; the city has none.
- **Over and under:** two stacked ways, a bridge 1 m aside that never crosses, trams and rail in tunnels under it, and a higher way that shares one node and crosses again without one are all right. A surveyed railway over it that the map lacks gives "unsaid".
- **Edges:** a way ending at a building's wall is right. A way exactly along a wall for 40 m is unresolved, on HEAD too, for another stated reason. An axis 0.2 m inside an outline for 20 m becomes a 21 m tunnel; it is in the building by the records, so I do not count it.
- **C1:** a long walled ramp to a deep house stays as on HEAD, so the house's part is not covered there.
- **Constants:** I found no id, tile or coordinate in the rule. The checker and the gate are untouched.
- **Other uses of `below`** (`grounded`, `misread`, `grounds`, `unclear`, two in fill.py) still take an open way as below ground. By reading, they only make those places more cautious. I found no case that breaks.

## The 141 mapped ways
This uses the map only (`city2.py`): the rule's own code, OSM outlines for the survey's buildings, and flat LiDAR. It gives bounds, not results.

- **Covered more than 5 m beyond what is over it:** 17 ways if the paving never speaks (748 m over all ways), 9 ways if it speaks everywhere (404 m).
- **At risk even with paving everywhere (metres covered beyond what is over the way):**
  - 78863658: 240 m of a 294 m road, because 13 m of building stand over it and one end is dead. This is the largest exposure in the city. It does not arise if the paving is silent.
  - 1297337246 (35.5 m, shown wrong above), 47431597 (31 m), 1297337243 (15 m), 1487324639 (14 m), 1297337250 (13 m), 1245919556 (12 m), 32737072 (8 m).
  - 1393474699 (28 m) is also in this group, and there the cover is right.
- **At risk only where the carriageway is not surveyed or LiDAR has a step:**
  - 31799104: 250 m with eight footbridges over it. Only 34 m have something over them, yet 249 m would be a tunnel.
  - 98617959 (149 m), 895158805 (77 m), 378254095 (67 m).
- **Can be read open from end to end:** 33 ways, 2.0 km, with nothing over them on the map. If any is a garage under a paved lot whose ramp LiDAR lacks, it is read as open (the builder's stated limit; my case M1 confirms it). The map alone cannot say which.

Apart from 1297337246, I cannot say that any one of these is wrong: that needs the survey or imagery, and most lie outside the tuning tiles.

## What I did and did not do
- 24 synthetic cases and four more (W, A4, A5, A6) were solved on HEAD and on the patch. P went through `Cover` only.
- The patch applies on HEAD with autocrlf=true, and its 8 tests pass.
- I read `lows` on the 9 tuning windows that hold such a way. 60_62 and 60_63 agree on their shared way.
- **Not done:** the full suite, a new solve of any real tile (I used the builder's runs), the gate, the game, imagery. No held-back tile was solved or looked at.
- The cache links are removed, no process of mine is running, and the worktree is clean.
