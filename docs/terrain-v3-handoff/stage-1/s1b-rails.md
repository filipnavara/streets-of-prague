# Rails at tile edges: cause, cure and what it means for step 10

K = $S/seams/next/s1b-rails. Base: HEAD d20026251. Nothing was committed, no tile was solved again and no city was built. The worktree is untouched.

## Answer

**The gap is made in V3's payload writer (`pipeline/terrain3/payload.py`), not in the solver or the game's drawing.** The laying of one-tile solves adds a second, smaller loss on skew edges. Today's V1 map does not have the gap. A patch of one function plus a few lines in `write` closes it: the longest stretch without rail falls from 1.0 m (median, up to 1.8 m) to 0 at every crossing. Heights already agree there to 0.2 mm, so the cure does not wait for step 8 or 9.

## Two causes

1. **Whole metres.** `tracks` puts a cross-section at every whole metre from the start of a track's axis and draws only between sections inside the tile. Each tile therefore stops 0 to 1 m short of the edge. The two losses add up to 1 m on average and 2 m at most. The axis starts at a different point in each tile, so nothing makes the ends meet.
2. **Triangles given away by their middle.** `write` gives each triangle to the tile its middle lies in. Where a track crosses an edge askew, part of one rail lies over the edge and goes into the neighbour's file. A map laid from one-tile solves keeps only each tile's own file, so that part is lost.

The first cause also cuts track ends inside a tile: 47 axes in the nine tiles lack 0.37 m of rail at their far end (median; at most 0.97 m; 20.6 m in all).

## Proof, one change at a time

The nine station tiles' files were written again from the kept G solves. With HEAD's code they are byte for byte the files s1-map showed. I read 55 crossings of inner edges (every rail axis; the check of step 1 read 52 surveyed ones). Figures are the longest stretch without rail within 3 m of the edge, for the worse of the two rails. One axis starts 0.39 m from the edge, at a switch on another track that runs on. It is left out of the "largest" column and the counts.

| What was changed | Median, m | Largest, m | Crossings over 0.1 m |
|---|---|---|---|
| Nothing (HEAD, as shown in the game) | 1.26 | 2.79 | 54 of 54 |
| Laying only: neighbours' pieces kept too | 1.00 | 1.80 | 54 of 54 |
| Section spacing only: 0.1 m, not 1 m | 0.46 | 1.68 | 54 of 54 |
| Patch without its second part (whose tile) | 0.48 | 1.86 | 44 of 54 |
| **Patch** | **0.00** | **0.00** | **0 of 54** |

- With the laying loss removed, the gap has the median (1.00 m) and range (0.16 to 1.80 m) that the whole-metre rule predicts from the axes alone.
- **Solver cleared.** In both tiles all 55 axes cross the edge at the same point and in the same direction. Rail heights there differ by 0.0 mm (median) and 0.2 mm (largest).
- **Game's drawing cleared.** The gap is in the file's bytes, and the same game code draws the patched files without it.
- **V1 cleared.** All 104 rail ends on these edges in today's map meet the neighbour's end exactly, and the pictures show unbroken track.
- The step 1 check said that laying changes nothing. That holds when both rails are read together, as it did. Read rail by rail, it matters.

## The patch

`K/patch/rails.patch` (applies to HEAD by `git apply --check`):

- An axis is cut exactly where it crosses a tile's edge, and its rails run to the cut and to the axis' own ends.
- The rails' direction at a cut is taken from both sides, so that both tiles get the same corner points.
- Sleepers start half a space from each cut, so their spacing carries on across the edge. The bare gap between two is 0.34 to 0.35 m at the edges, and 0.34 m is normal.
- A track belongs wholly to its axis' tile.

Only four kinds of triangle change in the nine tiles: rail heads, webs, track ballast and sleepers. Floors, walls, steps and railings keep the same bytes. 60_62 grows by 0.2 %. There is no rule for any place.

**Tests.** Two are new: one for two tiles that read a curved axis from different starts, one for the written files. The second fails on HEAD's code. Three deliberate breaks of the patch are caught. A fourth, sleepers starting on the cut itself, is not caught, because their spacing stays even. The whole Terrain V3 suite passed with the patch (705 tests, 2 expected failures). I then made the second new test stricter and ran `test_terrain3_build` again (334 tests, passed).

## In the game

Same fixed cameras as s1-map, plus three at normal zoom (100 m). Columns: before, after, V1.

- `K/sheets/rails-top.jpg`, `K/sheets/rails-eye.jpg`, `K/sheets/rails-zoom.jpg`
- After the patch no break in rails or sleepers is visible at any of the three places, from above or at eye height.
- Place 1 before and after cannot be compared at normal zoom: the hall roof was hidden in one picture and drawn in the other. Use the 25 m picture.
- **Still visible after the patch:** at place 1 the gravel beside the second track has a small notch at the edge. It was there before; it is the surface under the track, not the track. V1 shows thin light lines across the gravel at edges.

**Imagery** (Google Maps from above, through the built-in browser):

| Place | Result |
|---|---|
| 2 (-1937, 2681) | Checked. A track runs through without a break. V3 has it; **today's V1 map has no track there at all** |
| 3 (-2064, 2618) | Partly checked. Tracks run through beside the hall, in deep shadow. I could not tell which one is ours |
| 1 (-2084, 2681) | **Unverified.** The hall roof hides it |

The cached IPR photo mesh was not used: it holds shapes without pictures. The other crossings were not compared with imagery.

## What it means for step 10

1. **Take the rails out of step 10 and do them now**, with this patch. They need neither the decision record nor owned values. The plan's permission to drop them ("exact floors" only) is no longer needed for rails.
2. **Step 10 keeps** stairs, riser edges, shading (normals) and painted surfaces across edges. I did not study those.
3. **Check (f) in `seams.py` is still unwritten** (it raises NotImplementedError). `K/tools/rails.py` can serve as its rail part: no stretch over 1 cm without rail, web or ballast, no bare gap between sleepers over 0.4 m.
4. **The heights must stay equal.** 0.2 mm is measured on G with 90 m of records. Steps 2 to 9 change the solve, so the rail height difference at edges should be read again after step 6. The patch closes gaps, not height steps.
5. **When N is compared with G in the game, write both with the same payload code.** Otherwise the rails will look like a gain of the new solve.
6. The gate's payload checksums will change on every tile with track; its mesh checksums will not.

## Not done

- The patch is not applied to the worktree. The other 38 tiles of the clone keep the old files, so rails still break on the station map's outer edges.
- Trams were not measured. V3 writes no tram rails; the game lays its own.
- Only the station's nine tiles were read. That the cure holds elsewhere follows from the rule, not from a measurement.
- No gate was run. No floor changes, so I expect no change in faults (est.).

## To repeat

Link the code's data with `perf/batch1/repair2/land/tools/link.ps1 -Copy K/code` and the game's with `K/tools/link-game.ps1`. Then `py.sh probe.py`, `py.sh variants.py TILES`, `py.sh rails.py old new`; `serve.sh` (port 5941) and `shoot.sh OUT MAP track` (port 5942). `K/tools/unlink.ps1` removes the junctions. They are removed now, and no process of this lane is running.
