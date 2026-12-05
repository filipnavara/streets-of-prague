# The road model and the road gate

read_when: changing how street surfaces are built (`pipeline/tin_tiles.py`,
`pipeline/road_model.py`), deploying map data, or chasing a dip, pit or crease in a street.

Written 5 December 2026, after the owner found three broken places on 4 December
(Sekaninova over Na Slupi, Sokolská and Legerova over the underpass, the Mozartova ramps
at the Mrázovka tunnel) and the AI council (topics 5 and 6) advised: a gate first, then a
solver.

## The road gate

`node scripts/road-gate.mjs praha` runs the road check (`check-road-flatness.mjs`, with
the reported places in `scripts/road-places.json`) and `check-bridge-decks.mjs`, and
compares what they find with `deploy/road-baseline-praha.json`, the live map's own
findings. Places within 40 m are one place. It blocks (exit 1) when:

- a car street has a new place over a hard limit, or a known one is worse by more than a
  quarter of the limit;
- a deck end hangs off its street, or a tunnel is too steep or off its line, on a car
  street (on a footway it is only listed);
- the checks walk fewer streets than the baseline did;
- a reported place gets worse by more than a quarter of a limit, even under it.

`deploy-cloudflare-beta.sh` and `upload-data.sh` run it before anything is uploaded.
`ROAD_GATE_ACCEPT="why"` lets one map through (logged in `deploy/road-gate-accepted.tsv`);
`scripts/road-gate-allow.json` lets a reviewed place through for good. After an upload
the baseline is written again from the map that went out. `--md` writes the report with a
review queue (the worst 50 of each kind), `node --test scripts/test-road-gate.mjs` checks
the gate on made-up reports.

## The road model

`uv run tin_tiles.py praha --road-model` solves the car streets' carriageways (and the
paved ground within 5 m of them) as one smooth surface fitted to the scans, instead of
the city pass held or let go patch by patch. The docstring of `pipeline/road_model.py`
has the steps; in short, on a 1 m grid per tile:

1. Walls (surveyed, or both scans rising a metre within a metre) cut the road into
   sheets solved apart.
2. A first surface from where the bare-earth LiDAR and IPR's surface model (DSM) agree.
3. Each cell measured by the LiDAR if it is near that surface, else by the DSM (a deck
   the map has as ground, a road over an underpass), else not at all.
4. A robust, lopsided thin-plate fit: things above the road (cars, hedges) count for
   little, planes cost nothing, pits and crests do. Bridge landings hold the city pass.
5. The change fades out over 4 m on the ground beside the road.

Guards: a sheet under 100 m² or with almost nothing seen keeps the rules' surface; the
road is never lowered by more than 2 m (the passage through Vyšehrad's walls would
otherwise become a 14 m trench). The ground under the map's decks isn't solved: under a
bridge's outline or a way on a deck (a street, path or track with `bridge` or a level, out
to a metre past its width), both scans can see the deck, and the first full build lifted
Kongresová under 5. května and the Barrandov bridge's slip roads up to it.

Last, on the finished ground of each tile (after the blends back to the city pass near
walls and outlines), `road_model.accept` keeps a patch of change only if no car street
through it, or within 8 m of it, gets worse anywhere on its line by more than a quarter of
a limit: the change of grade over 3 m, the dip over 12 m and the lean edge to edge, taken
as the road check takes them. Otherwise the ground without the road model is put back
there. This is the gate's own rule, applied per patch, so a fix in one place can't buy a
break in another. Mozartova's ramps are a case: their patch smooths the rides but leans
the link more, and is put back.

Each tile's report lists moves over 2 m (`road_big`: local x, y, change, cells) and the
patches put back (`road_refused`, `road_refused_cells`, and the five largest in
`road_refused_worst`: cells, how much worse in limits, local x, y, the measure, its value
before and after over its limit, the patch's worst before and after) to look at.

The ride scenario `reported-road-rides` drives the reported streets and two healthy
ones and checks `bend`, the sharpest change of grade over 3 m driven (healthy streets
about 0.01 /m, limit 0.03).

What it doesn't do yet: the Mozartova ramps' deck ends still hang over their streets
(`structures.py`), the slabs and cliffs beside the road at Mozartova are outside the
road's 5 m, and seams between tiles aren't solved together (each tile solves its margin
too, so they mostly agree). Each tile also judges its patches alone: a patch that runs
into a neighbour can be put back on one side and kept on the other (the Barrandov slip
road, 50.0387, 14.4054). A road the map has on the ground under another road it also has
on the ground (no deck tagged, no outline) can't be told apart from a deck the map has as
ground (Sekaninova) by the scans alone; `accept` keeps the lower road where lifting it
would break a street.
