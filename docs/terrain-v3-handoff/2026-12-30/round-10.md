# Round 10: 30 December 2026

Built on dbe93c04a from what round 9 left. **Nine commits went in, 092a3d347 to 9fb2d0270**, and with them the 161 tuning
tiles were solved again, twice, with the same result. That is the new baseline, run **B1**. The owner had said to commit the round if it
improves.

| Fault clusters, 161 tiles | Before (N) | Now (B1) | Bar |
|---|---|---|---|
| Track | 93 | 74 | 0 unexplained |
| Streets | 246 | 236 | 0 unexplained |
| Footpaths | 855, 3.43 per km | 719, 2.88 per km | 1 per km |
| of those on mapped steps | 206 | 135 | 0 |
| Platform edges | 6 | 6 | |
| Tiles with no fault | 36 | 36 | |
| Tiles with no street or track fault | 68 | 69 | |

Most track clusters: 87_73 (25). Most street clusters: 60_62 (20) and 60_63 (17).
Nearer / further by the photo mesh: footpaths 425 / 90 m², land 185 / 34, decks 104 / 0, tracks 270 / 5. Holes in the floor: 59 closed (117 m²), 30 new (5.2 m²).

## What went in

The smaller set without round 9's `set-5-ways-not-there` (rims of decks, tracks as wide as their vehicles, level crossings, one floor into a tunnel,
a siding under a viaduct, no slot at a platform, tests), then the staircases and the corners below ground. Each commit message says what it leaves.

- The arches in 62_66 (50.090937, 14.442333) are open as before.
- The hole in the viaduct of 62_64 (50.087079, 14.440281) is closed. It lay between two pieces of the survey's deck.

## Accepted under "commit if it improves"

The gate says FAIL (32 pass, 3 fail, 5 open) and names 25 faults: one street, 83_63 w375720064 (50.084732, 14.516957), 7.06 to 7.11 m, and 24 on footpaths and
stairs. `reports/both.md` has them all. In 53_61 and 54_58 the checker is wrong: it takes the ground below the stairs.

**Five short walking links are newly cut**, where 32 ways and 40 joints are newly open:

| Tile | Where | What |
|---|---|---|
| 52_66 | 50.092709, 14.407713 | A step of 1.2 m at the end of a private boardwalk |
| 52_66 | 50.091276, 14.406086 | A drop of about 2 m where two paths meet |
| 61_62 | 50.082947, 14.440122 | Stairs end 0.9 m over a colonnade's floor; the photo mesh agrees with the stairs |
| 61_64 | 50.086053, 14.439099 | The end of a cycle bridge that isn't drawn; the way broke there before too |
| 65_65 | 50.089160, 14.453745 | A cycle tunnel drawn on top of the hill |

## What stayed out, in `patches/`

- **`leak-1`, `leak-2`: LiDAR under and beside decks reaches heights through the land's own code. Not ready, and the leak is still on the branch**, against the
  owner's rule. Worst known: 0.91 m on a path in 57_55 (50.067407, 14.425814). Most of it comes from the 1.5 m strip beside surveyed decks. The patches close much of it, but:
  - whether a deck made by the plan is drawn at all is still decided by LiDAR under it: in 50_36 (50.023333, 14.401805) a whole street deck can vanish;
  - slots between decks and the edges of disused railway bridges, taken as 3 m wide, are still read;
  - `leak-2` makes a hole of 1.1 m² in a street in 59_61 (50.081045, 14.432705) and fails the gate; `leak-1` paves over part of an underpass's opening in 60_61 (50.081412, 14.433648).
  - They are for dbe93c04a and don't apply on top of this round.
- **`labels`** says where a height is missing and not the whole route. It moves nothing, but track would count 66 for 74: the owner's word is needed. Applies. *Taken later the same day, as cd11dae3a: run L1, meshes equal to B1's, track 66.*

## Seen in Street View

- 55_57 w842006280 (50.072236, 14.416961), October 2023: sunken stairs behind a railing along the church. The new trough is right.
- 62_64 viaduct (50.087079, 14.440281), May 2024, from below: mostly whole concrete, with one narrow slit. Not settled whether a gap is left there.
- Not settled by what was found: 61_64 (50.086897, 14.437097), 58_65 (50.089122, 14.428006), 69_78 (50.117845, 14.464861), 55_54 (50.064452, 14.415915).

All other places are unverified.

## Next, once the owner says so

1. The LiDAR leak: decide which decks the plan draws without the LiDAR under them, then the strips and slots beside decks.
2. Street heights: 236 clusters, the largest group being those where survey and LiDAR disagree. The survey stays first, so these need another cause or the owner's acceptance.
3. Track: 87_73's tram hall has 25 of the 74.
4. Stairs: the five cuts above, 28 flights with no known height (9 in 52_66), and about 38 faults below ground, for which no common cause was found.
