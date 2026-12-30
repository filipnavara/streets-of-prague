# Continuing Terrain V3

Notes for whoever picks this up on another machine, written on 22 December 2026, with the state of 30 December. What was built, measured and found wrong at the first four sites is in [the review](terrain-v3-review.md). The plan for the whole map and the owner's decisions are in [the city plan](terrain-v3-city.md). **What is unfinished, and what to do next, is in [the handoff](terrain-v3-handoff/HANDOFF.md): read that first.**

## Where it stands

The solver works tile by tile and is judged on 161 tuning tiles all over the city. Every one of them solves. 36 have no fault. The rest have 66 fault clusters on tracks, 236 on streets and 719 on footpaths (30 December, 9fb2d0270 and the labels commit after it), so the owner's bar of none on tracks and streets isn't met. Work is paused after [round 10](terrain-v3-handoff/2026-12-30/round-10.md). Neighbouring tiles don't yet meet exactly.

It is still an experiment beside V2. No published map lists a solved tile, so the game's default is unchanged. There has been no city build and no deployment, and there is no pull request.

The branch is `terrain-v3-continue` on `filipnavara/streets-of-prague`. It includes the earlier `claude/terrain-v3-review-impl-0aa832`.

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
| `afoot.py`, `stairs.py` | Platforms and subways; open staircases and the paths that join them |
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
    .venv/bin/python test_terrain3_build.py        # a class name after it runs that class alone
    .venv/bin/python -m terrain3.build --site platforms
    .venv/bin/python -m terrain3.verify --site platforms     # must say: problems: none
    .venv/bin/python -m terrain3_compare.area --site station  # the 56 squares and the faults by kind

Without the records the `Real` tests are skipped, so look at the count: a pass with skips says nothing of the real sites. On 22 December the area run gave 18 clean squares, 27 with none on streets or tracks, none refused, 52 faults on tracks, 1,302 on streets, 5,992 on footpaths and 56 on platform edges. (Before the vertex rule of [Streets at the station](terrain-v3-review.md#streets-at-the-station): 19, 28, 1,539 and 5,993; on Windows 5,994, because a few footpath faults lie exactly on a limit.) The solver and the checker have both changed since, so today's numbers differ; compare with a run of the same commit. All pipeline tests take 11 to 18 minutes; run them as `.github/workflows/ci.yml` does before a push.

To see a site in the game, see [Reproducing](terrain-v3-review.md#reproducing).

## Next

See "Decisions waiting for the owner" and "Going on" in [the handoff](terrain-v3-handoff/HANDOFF.md).

## Traps

- A scene server keeps the map and code it started with. Stop it after a rebuild or a change in `src/`, or you will look at the old result.
- A tile that fails to draw only warns in the console, and leaves a white area. Check that every tile you expect has `drawn` set. A paint layer marked `deck` crashes a tile that has no bridge.
- An arrival proves little. V2 "arrives" on every subway walk, 6 m above the subway. Look at `offHeight` and `levels`.
- Drives in reverse through Wilsonova vary from run to run. Repeat before calling a change a regression.
- Judge an old and a new solver with the same checker, or the numbers mean nothing. `gate.py` refuses to compare runs whose checkers differ.
- Name the encoding whenever a file is opened: CI treats a missing one as an error, a plain local run doesn't.
- A patch file saved on Windows may have CRLF line ends and then not apply. Strip them first.
- `scene.mjs --map` served nothing from the map folder on Windows until 22 December (backslashes). If a solved site looks like the plain map, check that `index.json` from the folder lists it as `solved`.
- `photomesh.py` downloads textures it doesn't have. Pictures for this review fetched 27 of them (about 1 MB) that way without that being intended.
