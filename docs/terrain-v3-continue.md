# Continuing Terrain V3

Notes for whoever picks this up on another machine, written on 22 December 2026. What was built, measured and found wrong is in [the review](terrain-v3-review.md); this is what you need besides it.

## Where it stands

Four sites are solved: the railway cutting with Sokolovská, the Seifertova rail bridge, Wilsonova's tunnels and ramps, and platforms 2 to 7 of Praha hlavní nádraží with their subways. It is an experiment beside V2. No published map lists a solved tile, so the game's default is unchanged. There is no pull request.

The branch is `claude/terrain-v3-review-impl-0aa832`, on the `filipnavara/streets-of-prague` fork. It starts from `35b7d536`. `terrain-v3-plan` has one later commit, which only links the evidence archive, and isn't merged here.

## Rules that hold

- **LiDAR is a very bad witness for tunnels and bridges**, and for subways and platforms under roofs. The owner said so, and the results agree. Use surveyed edges and known ends first.
- No fix for a single place. Coordinates and case ids belong only in [terrain3_sites.json](../pipeline/fixtures/terrain3_sites.json).
- The solver never reads V2's heights. The photo mesh judges results and is no input.
- A refusal is an answer: report the conflict and its witnesses. Never count a left-out route or a fallback as a pass.
- The checker (`oracle.py`, `expect.py`) imports nothing from the solver. When the two disagree, find out which is wrong from a third source. Both have been wrong.
- No city build, deployment or migration yet.
- Look at every place in the photo mesh, Google Maps 3D or Street View, as [AGENTS.md](../AGENTS.md) asks, and name what stays unverified.

## The code

| File in `pipeline/terrain3` | Does |
| --- | --- |
| `sources.py` | Raw records of a site, and their manifest |
| `corridors.py`, `trace.py` | Routes, what carries them, which passes over which |
| `fit.py` | The height solve, and the conflict when there is no answer |
| `afoot.py` | Platforms, subways, stairs |
| `ground.py`, `faces.py` | Land and walls round what is solved |
| `solid.py`, `build.py` | The mesh, and putting a box together |
| `payload.py` | The file the game reads: floors, drawn steps, railings |
| `expect.py`, `oracle.py`, `verify.py` | The independent check |

`terrain3_compare` has the runs over an area, against the photo mesh and in the game. In the game, [solvedTerrain.ts](../src/solvedTerrain.ts) reads the tiles and `tiles.ts` uses them. Add `?nosolved` to the address to see the same map without them.

## What isn't in git

| What | Size | Needed for |
| --- | --- | --- |
| `pipeline/.cache/terrain3/station.json.gz` and `prague.json.gz` | 5.4 MB | Everything below except the made-up tests. **Copy these first**: with them you can solve, verify and test without the survey files. |
| `public/data/praha_now`, the packed V2 map | 1.4 GB | Seeing a result in the game, `build --data` |
| `pipeline/.cache/dtm`, `ipr_lidar`, `osm/praha.osm.pbf` | 4.3 GB | Reading a new site, or a larger box (also the `osmium` tool) |
| `pipeline/.cache/mesh`, the photo mesh | 29 GB | Comparing with the photo mesh. Only cached nodes are read. |
| `docs/evidence/terrain-v3` | 4 MB | Comparison pictures. Local by the project's rule. |

The map is the one built from `codex/terrain-v2` at `e381af01`. A different V2 build works for solving, but then the V2 columns of the review can't be reproduced.

On Windows it runs, from the records alone (22 December). The interpreter is `.venv/Scripts/python`. Make the environment with `uv sync` in `pipeline/`, with `UV_PYTHON=3.13` and, in the desktop app's shells, `UV_PYTHON_INSTALL_DIR` and `UV_CACHE_DIR` outside `%APPDATA%`. Run a script of your own with `PYTHONPATH=.`, and `PYTHONIOENCODING=utf-8` to print street names. The map on that machine was built on 2 December from `007be940`, before V2.

## Check the setup first

From `pipeline/`:

    .venv/bin/python test_terrain3_oracle.py
    .venv/bin/python test_terrain3_fit.py
    .venv/bin/python test_terrain3_build.py        # 55 tests; a class name after it runs that class alone
    .venv/bin/python -m terrain3.build --site platforms
    .venv/bin/python -m terrain3.verify --site platforms     # must say: problems: none
    .venv/bin/python -m terrain3_compare.area --site station  # the 56 squares and the faults by kind

Without the records the `Real` tests are skipped, so look at the count: a pass with skips says nothing of the real sites. The area run should give 18 clean squares, 27 with none on streets or tracks, none refused, 52 faults on tracks, 1,302 on streets, 5,992 on footpaths and 56 on platform edges. (Before the vertex rule of [Streets at the station](terrain-v3-review.md#streets-at-the-station): 19, 28, 1,539 and 5,993; on Windows 5,994, because a few footpath faults lie exactly on a limit.) If it doesn't, find out why before changing the solver.

To see a site in the game, see [Reproducing](terrain-v3-review.md#reproducing).

## Next

1. **Streets at the station.** 29 of 56 squares still have a fault on a street or track, 1,302 street faults in all. The largest shared cause, kerbs surveyed only at their ends, is fixed. What is left is listed under [Streets at the station](terrain-v3-review.md#streets-at-the-station): kerb vertices above LiDAR, which needs the photo mesh to settle, Wilsonova's court, and a low roof over a service tunnel.
2. **The edges of a solved box.** White wedges in the track bed, cut rails and sleepers, and the 56 clearance hits at the first site are all where solved ground meets V2.
3. **What is drawn:** parapets, the pale strip on platform edges, the small gaps at the top of stairs, and trees and furniture standing at V2's heights.
4. **Known disagreements:** the paths listed under [Still wrong or missing](terrain-v3-review.md#still-wrong-or-missing), and the floor of the subway under Wilsonova.
5. **Výstavní**, then a decision by the owner on going wider.

## Traps

- A scene server keeps the map and code it started with. Stop it after a rebuild or a change in `src/`, or you will look at the old result.
- A tile that fails to draw only warns in the console, and leaves a white area. Check that every tile you expect has `drawn` set. A paint layer marked `deck` crashes a tile that has no bridge.
- An arrival proves little. V2 "arrives" on every subway walk, 6 m above the subway. Look at `offHeight` and `levels`.
- Drives in reverse through Wilsonova vary from run to run. Repeat before calling a change a regression.
- Judge an old and a new solver with the same checker, or the numbers mean nothing.
- `scene.mjs --map` served nothing from the map folder on Windows until 22 December (backslashes). If a solved site looks like the plain map, check that `index.json` from the folder lists it as `solved`.
- `photomesh.py` downloads textures it doesn't have. Pictures for this review fetched 27 of them (about 1 MB) that way without that being intended.
