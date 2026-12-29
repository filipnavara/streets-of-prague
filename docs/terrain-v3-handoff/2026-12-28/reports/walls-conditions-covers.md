# Covers: conditions 5 and 4 of the walls review

Folder: `$S/seams/next/s2b-covers` (this text is its `REPORT.md`). The base is HEAD 26a5f83ee. The worktree was not changed.

## In short

- **Condition 5 is solved, by a patch that has not been through the gate.** With `covers.diff`, the cover's outline is the same whether records are read 100, 150 or 300 m past the tile. That holds on all 161 tuning tiles, and from both neighbours along all 120 shared edges. The patch changes the solved mesh of 28 of the 161 tiles, so it needs a gate run before it lands.
- **Condition 4 has an answer for most of the length, but not a proof.** 93 % of the outline with no surveyed line is the outline of surveyed buildings. The plan's net leaves that kind out. Step 4 should cut there. Nearly everywhere else land should run on.
- **Most of condition 4 is undecided.** Of the 193.4 km of proposed building cuts, 73.0 km is judged right, 7.5 km wrong and 112.9 km undecided (82.0 km of that has no photo mesh). Of the 6.2 km where land would run on, 5.0 to 5.1 km is undecided, because nothing sees the ground under a roof or a deck.
- **My first rule for raised surfaces was wrong and is replaced.** The replacement was made after seeing the results and has no independent proof.
- No place was compared with Google Maps 3D or Street View. **Every place in this report is unverified** in the sense of AGENTS.md.

## Condition 5: why the outline depended on the reach

The records are the same at every reach. The code made something different of them, in these places (line numbers of HEAD):

| Cause | Line | Record or tile where it was traced | Size |
|---|---|---|---|
| Surfaces are joined with `union_all(parts, grid_size=0.01)`. GEOS rounds after each partial join, so the result depends on everything that was read. | `corridors.py`, `Areas.__init__`, about 494 | 55_59, 71_65, 52_66, 61_61, 65_65, 60_63 and others. This is the main cause. | up to 0.10 m |
| A bridge's outline is opened by 0.5 m along its whole length as soon as any building touches it anywhere. | `corridors.py`, `finish`, about 680 | ZPS/1000430666889/0, a bridge 675 m long (61_64, 60_64). The building that touches it lies beyond the 150 m read. | up to 0.23 m |
| Whether a way is a deck or an area is decided on the piece left after the way is cut at the read box. | `build.restrict`, then `corridors.decked` | OSM/w36736053 (`railway=museum`, `layer=1`; 62_64, 62_65, 61_64) | 1.5 m |
| A buffer simplifies a ring from where the ring begins, and that depends on the reach. | `evidence.py` 138, `plan.py` 431 | many | millimetres to 1 cm |

Of the three tiles named in the task, only 60_63 was traced by itself. Its "different area outline" is a road surface with the same shape (0.0 m2 of difference) whose ring starts at another point. 59_62 and 59_63 were not traced one by one.

### The patch

`covers.diff` (sha256 622181bea156b97c894153a0b755dbd2ff1829dd2f05a5e515051af7612686d1) touches `build.py`, `corridors.py`, `evidence.py` and `plan.py`, and adds `pipeline/test_terrain3_covers.py`. It adds 191 lines and removes 14.

1. A way that is cut keeps its whole course, and decisions about the whole way use that.
2. Surfaces are joined exactly first and rounded once afterwards.
3. Each side of a surface is widened by itself, so where the ring starts does not matter.
4. A bridge's outline is opened only within 1 m of the roof that touches it.

It contains no ids, tiles or coordinates.

### Proof

| Cover outline that differs by more than 1 mm | HEAD | Patched |
|---|---|---|
| Inside the tile, 100 against 150 m | 6 tiles | 0 |
| Inside the tile, 150 against 300 m | 9 tiles | 0 |
| Tile and 72 m around it, 100 against 150 m | 12 tiles, 192 m | 0 |
| Tile and 72 m around it, 150 against 300 m | 17 tiles, 1,368 m | 0 |
| Between neighbours, 120 shared edges | 6 edges, 42.3 m, up to 1.5 m apart | 0 (farthest 1.6e-10 m) |

- The largest difference left inside a tile and its surroundings is 0.004 mm (63_75).
- One thing is left outside the cover itself. The area where LiDAR is not read has a slit of 3e-12 m2 at 60_63 and its edge with 60_62, with and without the patch.
- **Tests.** Of the 10 new tests, 7 fail on HEAD: four give a wrong result and three stop because the function or key does not exist yet. All 10 pass with the patch. The Terrain V3 tests (`test_terrain3*.py`) on the patched copy ran 741 tests, all passed, with 2 expected failures. The pipeline's other tests were not run.
- **Solves.** All 161 tiles solve. 133 have the digest of the kept run U and 28 do not. No route changed its status on any tile. How the ground moved on the 28 tiles was not measured. They are 38_19 51_17 52_61 54_55 54_58 54_59 59_60 59_61 59_62 60_61 60_62 60_63 60_73 61_63 61_64 62_63 62_64 62_66 62_91 63_75 64_80 65_65 69_78 74_71 77_37 83_63 85_54 99_61.
- **Other patches.** It applies on HEAD. It also applies together with `s2/walls.diff` and with `s3-fix` patches 1, 2 and 3, in the orders tried. Only the applying was tried; the combinations were not run.
- **Cost.** Up to about 2 s on the heaviest tile (60_62).

One dependence remains in principle: a way that passes over a covered way is only seen if both are read. Reading the whole extract instead of 100 m changed no deck and no roof on the 161 tiles.

## Condition 4: where land is cut with no surveyed line within 1 m

### What the metres are

The review's figure was reproduced: 120.1 of 202.5 km on its 107 tiles. On all 161 tuning tiles it is 207.8 of 374.6 km, and in the nine station tiles 12.3 of 21.5 km.

| What the cover is | Where its outline comes from | No line within 1 m | Of that, land outside |
|---|---|---|---|
| Building | surveyed polygon | 193.3 km | nearly all |
| Roof over a covered way | map line, widened by 2 m | 4,966 m | 1,144 m |
| Bridge deck | surveyed surface, plus a 1.5 m margin | 4,551 m | 3,018 m |
| Rail bridge | map line, assumed width | 1,416 m | 422 m |
| Passage through a building | map line, widened by 2 m | 645 m | 526 m |
| Railway "bridge" that is only proposed | map line, assumed width | 599 m | 410 m |
| Footbridge | map line, assumed width | 373 m | 344 m |
| Raised paving over a street or track | surveyed surface, plus margin | 290 m | 174 m |
| Disused rail bridge | map line, assumed width | 279 m | 3 m |
| Covered platform | map | 237 m | 15 m |
| Slot between decks | closed up by the code | 220 m | 130 m |
| Street bridge | map line, assumed width | 216 m | 75 m |
| Museum tagged as a railway | map | 211 m | 143 m |
| Proposed way over a covered way | map | 170 m | 17 m |
| Indoor way | map line, widened by 2 m | 149 m | 109 m |
| Terrace, raised paving, stairs | surveyed surface, plus margin | 86 m | 86 m |
| Track on a deck; abandoned way | survey; map | 30 m; 9 m | 0 |
| Tunnel | not in the cover | 0 m | 0 |

An underpass is not a kind of its own here. It is a bridge deck, or raised paving over a street, seen from below. Tunnels are never in the cover: land goes on over them.

Another 27.0 km of the outline has a surveyed line between 5 cm and 1 m away. Cutting along both would leave a thin strip of land, so step 4 must take the surveyed line there and drop the cover's.

### Proposed rules

| Kind | Rule |
|---|---|
| Building | Cut along the joined outline of the surveyed buildings. Do not cut at the mouth of a mapped passage. |
| Surveyed raised surface with something known to be under it | Land runs on. |
| Surveyed raised surface with nothing known under it | Cut at the surface's own outline, without the margin, only where its surveyed edge stands 0.7 m or more over the open ground outside. Otherwise land runs on. |
| Deck known only from the map | Never cut. Its width is an assumption. |
| Roof over a way, passage, indoor way, covered platform | Never cut. The 2 m band is the code's own. |
| Margins and slots between decks | Never cut. |
| Way that is proposed, disused, abandoned or a museum | Never cut, and it should not be a deck at all (see the owner's decisions). |

A surveyed line under a cover still makes its own cut.

### Metres right, wrong and undecided

These are metres of the records' own outlines, with land beside them and no surveyed line within 1 m, on all 161 tiles. They are therefore not the same metres as in the table above. "On a line" means there is a step, but a surveyed line within 3.5 m is there to cut it.

- **Buildings** are judged by the photo mesh: right is an edge within 1 m.
- **Land that runs on** is judged by surveyed heights under the cover against open LiDAR outside. The two figures are with and without leaving out surveyed lines less than 1.2 m under the deck's edge.

| Kind | Rule | Metres | Right | Wrong | On a line | Undecided |
|---|---|---|---|---|---|---|
| Building | cut | 193,412 | 73,018 | 7,516 | - | 112,878 |
| Mouth of a passage in a building | run on | 235 | 16 | 0 | 0 | 219 |
| Bridge deck, something under it | run on | 1,755 | 414 / 420 | 0 / 6 | 2 / 40 | 1,339 / 1,289 |
| Raised paving over a street, something under it | run on | 8 | 1 / 7 | 0 | 0 / 1 | 7 / 0 |
| Rail bridge, map only | run on | 541 | 38 / 50 | 0 | 4 / 5 | 499 / 486 |
| Footbridge, map only | run on | 397 | 42 / 60 | 0 | 29 / 14 | 326 / 323 |
| Street bridge, map only | run on | 102 | 41 / 45 | 0 | 3 / 9 | 58 / 48 |
| Proposed bridge | run on | 662 | 91 / 104 | 0 | 22 | 549 / 536 |
| Proposed over a covered way | run on | 39 | 0 | 0 | 0 | 39 |
| Museum | run on | 154 | 0 | 0 | 0 | 154 |
| Disused | run on | 4 | 1 | 0 | 0 | 3 |
| Covered way | run on | 1,281 | 169 / 171 | 0 | 76 / 81 | 1,036 / 1,029 |
| Passage through a building | run on | 804 | 67 / 74 | 0 | 1 | 737 / 729 |
| Indoor way | run on | 167 | 5 | 0 | 0 | 162 |
| Covered platform | run on | 22 | 0 | 0 | 0 | 22 |

| Where | Building cuts: right / wrong / undecided | Run on: right / wrong / on a line / undecided |
|---|---|---|
| Station | 5,334 / 447 / 2,401 | 115 / 0 / 2 / 325 (without leaving lines out: 125 / 6 / 17 / 294) |
| Outside | 67,684 / 7,069 / 110,477 | 770 / 0 / 135 / 4,824 (829 / 0 / 156 / 4,744) |

**Raised surfaces with nothing known under them (580 m) have no trustworthy verdict.** My first rule cut at all of them. Judged by height it was right on 47 m, wrong on 241 m and undecided on 292 m. The height rule above replaces it:

- It cuts 66 m: 55 m at bridges and 11 m at terraces. The mesh shows an edge on 18 m of that and one in the wrong place on 1 m. The rest has no mesh or can't be told.
- It lets land run on along 228 m where the heights are level. **There the mesh disagrees: it shows an edge along 167 m, 161 m of it at bridges.** At the three such bridge places I looked at (30, 32 and 33, all in 54_55), the mesh sees a truss bridge about 10 m up while the surveyed outline lies at ground height. I read that as ground going on under the bridge. I did not look at the rest.
- On 286 m the height is unknown. Land runs on there by default, and the mesh shows an edge along 127 m of it.

**The plan taken at its word**, cutting along the whole cover, does much worse away from buildings (right / wrong / undecided, in metres): bridge decks 49 / 485 / 2,531, covered ways 80 / 160 / 911, passages 0 / 71 / 461, proposed bridges 23 / 90 / 297, slots 5 / 64 / 65, street bridges 0 / 40 / 36.

### Places looked at

67 places were drawn by seed 2812 from tiles with photo mesh, stratified by kind: 22 in the station and 45 outside. Each has a view from above and a section, in `pics/places-1.png` to `places-9.png`; the list is `out/places.json`. I looked at all 67 pictures; some labels in them were recomputed afterwards with the corrected judge, and the verdicts below are the corrected ones.

| Computed verdict | Places |
|---|---|
| Right (19) | 1, 2, 3, 5, 8, 9, 11, 12, 13, 15, 16, 19, 20, 22 (buildings); 50, 51 (mapped decks); 55, 57, 59 (covered ways) |
| Wrong (6) | 17, 18 (buildings); 33, 35, 38, 39 (raised surfaces, under the first rule) |
| On a surveyed line (2) | 47, 49 |
| Undecided (40) | the other 40 |

What the pictures show:

- **Buildings.** In the 14 right ones a wall stands within about 1 m of the line. At 17 the building really ends 2 m further out, where there is a surveyed line. At 18 one roof covers both sides, so the survey is older than the building or divides it differently.
- **A wall is not a step in the ground.** At place 3 the ground is almost level on both sides of a shed. "Right" for a building means that the edge is real, not that the ground steps there.
- **Raised surfaces.** At 33, 35, 38 and 39 the surveyed edge is level, or nearly so, with the ground outside. The height rule no longer cuts there.
- **Mapped rail bridges.** At 41, 42 and 44 the assumed outline runs along the middle of a wider deck. This is why such an outline should never cut.

### How far these figures can be trusted

- The judge was changed three times after I had seen results. The edge test for buildings was relaxed once. Metro and tunnel lines had wrongly counted as ground. Raised surfaces with nothing known under them, and mapped decks over solid ground, moved from the mesh to heights, because the mesh sees the bridge and not the ground.
- Before the last two changes, 83 to 85 m of the land that runs on was judged wrong. Now it is 0 to 6 m. **Take that as "no fault found where it could be seen", not as proof.**
- The limits (0.7 m, 0.35 m, 1 m, 1.2 m) are mine.
- Of the 7.5 km of wrong building cuts, about 2.5 km has no edge in the mesh and about 5.0 km has one 1 to 3 m away.
- The mesh covers 76 of the 161 tuning tiles.
- The prototype only draws lines. No ground was solved with these cuts, so their effect on the bad ground the probe found is unknown.

## What step 4 should build

1. Take `covers.diff` first, so that neighbouring tiles cut along the same line.
2. Give the net the outline of the joined surveyed buildings, except at the mouths of passages.
3. Where a surveyed line lies within 1 m of a cover's outline, cut only at the surveyed line.
4. For raised surfaces, use the surveyed outline without the margin, and the height rule. Mark the 286 m of unknown height in the report of each run, so they are not hidden.
5. Do not cut at mapped decks, roofs, margins or slots.
6. Then solve the tuning tiles and count the bad ground within 3 m of covers again. That count is the real test of these rules.

## What the owner has to decide

1. **Should `covers.diff` go to the gate now?** It has no switch and changes 28 tiles. I recommend yes, before the walls, so that the two effects are not mixed.
2. **Should ways that are not built, or are not ways, stop counting as decks?** Today a proposed railway or a museum tagged as a railway hides LiDAR and draws a cover for a bridge that is not there. Disused and abandoned ways need their own answer, because such a bridge may still stand. I recommend leaving out proposed ways and museums. This narrows the owner's earlier wording (E1 and E3) and is not in the patch.
3. **Is it acceptable that land runs on where nothing can be seen?** This concerns about 5 km under roofs and decks and the 286 m of raised surfaces. I recommend yes, because a cut there would rest on an assumed outline.
4. **Is it acceptable to cut at all surveyed buildings, with 7.5 km known to be off or without an edge?** I recommend yes. The outline is surveyed, and most of the known errors are 1 to 3 m.

## Not done

- No gate run, and no measure of how the ground moved on the 28 changed tiles.
- No comparison with Google Maps 3D or Street View.
- The rules were not wired into the solver.
- Held-back tiles and the fresh draw were not read, solved or looked at.
- 59_62 and 59_63 were not traced one by one.

The caches are unlinked, the large read files are deleted, and no process of mine is running. The tools are in `tools/`, the logs in `logs/`.
