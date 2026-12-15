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
- the checks walk fewer streets, decks, tunnels or line kilometres than the baseline did
  (more than 0.1 % fewer streets, 0.2 % fewer decks or kilometres, any tunnel), or no
  longer count one of them;
- a reported place gets worse by more than a quarter of a limit, even under it.

A baseline finding excuses only the same measure on the same kind of way at the same
level, on the same street within 120 m: a footbridge's join, or a deck's break over a
street, doesn't excuse a car street under it, and a twin carriageway's steep tunnel 26 m
away didn't excuse Průmyslová's other one going from 15 % to 95 %. Only a street the
baseline didn't walk (split or renumbered; the baseline keeps a hash of every street it
walked) is matched by place, by any finding within 40 m. A `walk:` edge is never a car street, whatever its highway tag. A baseline
written by an older gate, without those, is refused: write it again with
`--write-baseline` (the committed `deploy/road-baseline-praha.json` is one, from before
5 December, and needs writing again from the live map before the next deploy).

The road check lists every place over half a limit on a street, 40 m apart, not only its
worst (`peaks` in its report), and the gate takes each as a finding: mending a street's
worst place no longer shows up as the street getting worse where its next place was.

`deploy-cloudflare-beta.sh` and `upload-data.sh` run it before anything is uploaded.
`ROAD_GATE_ACCEPT="why"` lets one map through (logged in `deploy/road-gate-accepted.tsv`,
by `upload-data.sh` once the upload is checked, and by the beta script);
`scripts/road-gate-allow.json` lets a reviewed place through for good. After an upload
that passed, the baseline is written again from that map, with its version; after one let
through, the baseline stays as it was, so the next map is still held to the roads this one
was let off. `deploy-cloudflare.sh` refuses a map version that neither wrote the baseline
nor was let through. `--md` writes the report with a
review queue (the worst 50 of each kind), `node --test scripts/test-road-gate.mjs` checks
the gate on made-up reports.

`node scripts/check-tin-seams.mjs praha --tiles … --vs <other data dir>` samples every seam
between two tiles' ground meshes from both sides and lists where they differ by more than
10 cm, on car streets or not, and which of those are new against another build: over
10 cm where it was under, or grown by more than a centimetre.

## The road model

`uv run tin_tiles.py praha --road-model` solves the car streets' carriageways (and the
paved ground within 5 m of them) as one smooth surface fitted to the scans, instead of
the city pass held or let go patch by patch. The docstring of `pipeline/road_model.py`
has the steps; in short, on a 1 m grid per tile:

1. Walls (surveyed, or both scans rising a metre within a metre) cut the road into
   sheets solved apart. Only an edge's stretches on the ground count: one that rises onto
   a deck partway (its `levels`, 5. května over Kongresová) is a deck from there on.
2. A first surface from where the bare-earth LiDAR and IPR's surface model (DSM) agree.
3. Each cell measured by the LiDAR if it is near that surface, else by the DSM (a deck
   the map has as ground, a road over an underpass), else not at all.
4. A robust, lopsided thin-plate fit: things above the road (cars, hedges) count for
   little, planes cost nothing, pits and crests do. Bridge landings hold the city pass.
5. The change is whole within 5 m of a cell something measured and fades out over the
   next 15 m: a stretch the scans don't see (under trees, past the DSM's edge) is held
   only by the bending, and each tile's solve there depends on its margin, so two tiles
   disagreed at their seam. 20 m is the tiles' margin, so both see the same measurements.
6. The change, interpolated back onto the 0.5 m grid at exactly the solved cells, fades
   out over 4 m on the ground beside the road; none of it is carried in under a deck.

Guards: a sheet under 100 m² or with almost nothing seen keeps the rules' surface; the
road is never lowered by more than 2 m (the passage through Vyšehrad's walls would
otherwise become a 14 m trench). The ground under the map's decks isn't solved: under a
bridge's outline or a way on a deck (a street, path or track with `bridge` or a level, out
to a metre past its width), both scans can see the deck, and the first full build lifted
Kongresová under 5. května and the Barrandov bridge's slip roads up to it.

Last, on the finished ground of each tile and its margin (after the blends back to the
city pass near walls and outlines), `road_model.accept` keeps a patch of change only if no
car street gets worse anywhere on its line by more than a quarter of a limit in any of
the road check's measures (step, bump, lean, ridge, twist, the three waves) or in the
ride's bend over 3 m, taken as the road check takes them, on lines a metre apart from edge
to edge. A place that got worse is charged to the patches it reads whose taking back
would mend it (or to all of them, if none alone would), then the street is measured again
with those put back, until nothing is worse for a patch still kept. A patch is the change
over 15 cm and 2 m round it, put back whole, so it leaves no step. The smaller change
outside the patches (over 5 mm) is judged too: where taking it back mends a place, or no
patch is near the place, it is put back there (the measure's reach round the place,
fading in again over 3 m). A patch that moves the
ground at a car street's deck end by more than 25 cm is put back too: the deck's end was
pinned to the ground as it was, and stays there. (`--deck-joins`, a trial for terrain
built with `ipr_terrain.py --scan-deck-ends`: measured against the deck's height in
`.levels.bin` instead.) This is the gate's own rule, applied per
patch, so a fix in one place can't buy a break in another. Mozartova's
ramps are a case: their patch smooths the rides but leans the link more, and is put back.

With `--road-refused`, tiles agree at their seams: each writes the patches it put back
(`whole`), the small change it put back (`gone`) and the patches it kept (`kept`), over its
margin too, to `road-refused/r<round>/` in the work folder, and every tile that kept a
patch a neighbour put back is built again with the neighbour's put back as well, in rounds
until none is left (usually one or two more rounds, for a few tiles). A neighbour's
patches go back whole; its small change goes back only where it lies, and takes no patch
with it. Each round reads only the last round's folder, which nothing writes while it
runs, so a tile's result doesn't depend on which neighbour finished first. Tiles still at
odds after eight rounds fail the build (exit 3, once everything is written).

(Until 6 December the snapshot held what was put back with the fade round the small
change, `back > 0.5`. Read back as put back, it grew by a cell and a half every round and
into the neighbours' patches, so the rounds never settled: 33 tiles still at odds after
four in the full build of 5 December. Council topic 11.)

A run over some tiles (`--tiles`, `--stale`) keeps the other tiles' snapshots from the
last run as round 0: what they kept and put back is in their meshes, and the tiles built
now have to agree with it. A tile next to them that turns out at odds is built again too,
if the work folder's target has it. Such a run's work folder must hold the record of the
whole map (`tin_record`): a fresh work folder knows only the tiles built in it, and the
map's index then lists only those as meshed.

Each tile's report lists moves over 2 m in its own square, raised or lowered, before the
2 m limit on lowering (`road_big`: local x, y, change, cells), and the patches put back
(`road_refused`, `road_refused_cells`, `road_refused_seam` for those put back for a
neighbour, `road_rest_back` for the cells of small change put back, and the five largest in `road_refused_worst`: cells, how much worse in limits,
local x, y, the measure, its value before and after over its limit) to look at.

The ride scenario `reported-road-rides` drives the reported streets and two healthy
ones and checks `bend`, the sharpest change of grade over 3 m driven (healthy streets
about 0.01 /m, limit 0.03).

## Road ribbons

`uv run tin_tiles.py praha --road-model --road-ribbons` (a trial, `road_ribbons.py`) fits
each car street on the ground along its own line instead of patch by patch. A street is a
ribbon: at every metre along it, a height and a crossfall, read kerb to kerb (the
survey's kerbs) from the LiDAR, or from IPR's surface model where the LiDAR is off the
street, as over a footway underpass whose floor the bare-earth scan has. Readings above
the surface (parked cars) count for less. All the streets round a tile, 80 m past it,
are solved together in one fit, so a junction is one surface, two stretches meeting at a
node meet at one height, and neighbouring tiles fit their seam alike. A stretch's end at
a deck is pinned to the deck's level when that lies within 1.5 m of the fit.

The ribbons are applied last, after the ground rules and the road model's patches, so
they are the final word on the carriageways. What else they change:

- the ground 6 m beside a street moves with it (fully for the first metre), ramped back
  at 0.5 m a metre at most, but not where that takes it further from the LiDAR: the
  floor of a cutting beside the street stays down;
- a wall beside the street stops that change;
- an outline across the carriageway is levelled;
- over a tunnel beside the street (a footway's underpass reaching past the kerb), the
  ground is the street's height out to the tunnel's mouth, where IPR's surface model sees
  it there too (the LiDAR there is the underpass's floor). The ground beside that takes
  only the carriageway's own change.

Each metre of a street reads its own width: stepped out along it to the edge of the
carriageway as the tiles draw it (the technical map's surveyed surface kerb to kerb, the
lay-bys with it; the map's width where the survey has nothing), at most 4 m past the
map's kerb. In a junction a street keeps the map's width, since the surface runs on along
the crossing street there. Against one width per street it changed little (the edge
samples on the pavement were a kerb's height off at worst): the streets sit a few
millimetres closer to the LiDAR. `ribbons(..., survey=False)` keeps the map's widths.

Each tile applies the ribbons over its margin too (20 m round it) and keeps its own
cells: two tiles fitting a street the same way then also meet at their seam. Applied
within the tile alone, the ground at its edge came from before the ribbons in one tile
and after them in the next (seams over 0.1 m on car streets 600 → 115 in the December
city builds).

A cell inside the kerbs keeps its ground where both scans lie a metre or more off the
ribbon: there the survey's kerb reaches onto a terrace (Palackého, Mezi Vodami).

The surface model isn't read under the map's decks, nor under anything on a deck, out to
its surveyed kerbs and 1.5 m more. Under the Mozartova flyover it sees the deck, and
lifted the street 3.5 m. There, the LiDAR alone stands for the street.

Window builds of December 2026 (road check near each place, hard-limit findings without
and with ribbons) are in `docs/evidence/road-builds/ribbons.md` (local).

What it doesn't do yet: the Mozartova ramps' deck ends still hang over their streets
(`structures.py`: each ramp's bridge, levels 2 and 3, runs into the Mrázovka tunnel
through a piece of street 1.1–1.2 m long the map has on the ground, 8041773714→2197207
and 8041773715→7407667888, so its end is pinned to the ground 10–17 m away), the slabs and cliffs beside the road at Mozartova are outside the
road's 5 m, and seams between tiles aren't solved together (each tile solves its margin
too, so they mostly agree). Decks whose ends `structures.py` pinned to sunk ground (the
Barrandov bridge's ramp, 5. května's end over Kongresová, Jižní spojka) stay sunk: the road
model raises the road to what the scans and IPR's bridges agree on, and the patch is put
back for the join it opens at the deck's end. They need the deck's end raised with it, in
the terrain build. `ipr_terrain.py --scan-deck-ends` (a trial, off) pins such an end to
where the LiDAR and the DSM agree past it; on its own it made deck joins worse (Barrandov
10 m, Jižní spojka 4.9 m, 6 December), because the deck moved and the road onto it didn't:
deck and approach have to move together (council topic 10). A road the map has on the ground under another road it also has
on the ground (no deck tagged, no outline) can't be told apart from a deck the map has as
ground (Sekaninova) by the scans alone; `accept` keeps the lower road where lifting it
would break a street.

## The ground beside the street

The ribbons move a carriageway; the ground beside it follows only within its 6 m corridor
where that keeps it on the LiDAR (`AGREE` in `road_ribbons.py`). Where the road went up
onto a deck the map has as ground, its sides stay down: at Sekaninova over Na Slupi the
road is 5 m over the scan on IPR's bridge and the ground 3 m from its kerb drops to Na
Slupi. The AI council (topic 17, 11 December 2026) advised against a smoothing pass, which
would blur the real banks and walls the map lacks, and set the order: a check of the
ground beside the streets first, then decks from IPR's bridge layer, then sides that
follow their road where the scans allow.

`check-road-flatness.mjs --pavements` is that check (report only, not in the gate yet).
On 11 December 2026, beta map against production's (places over a hard limit, one per
40 m per measure): 9,756 against 9,380. The beta's new ones where the road is off the scan
or on an IPR bridge are 106 places 60 m apart: 32 on an IPR bridge the map has as ground
(production: 7 in all), 50 lifted, 55 sunk. Most places on either map have the road and
its side on the scan: banks and walls that are there.

Most of the sunk ones weren't. Of 141 places with the road's edge over 1 m under the scan
that production doesn't have (12 December, any size), 110 have the street's middle on the
LiDAR: a level road whose mapped width reaches 1–2 m onto the bank beside it (Jeřabinová's
carriageway is flat at 291.9 m to 1.5 m right of its line, the bank 4 m higher by 3 m,
OSM's kerb at 3.75 m). Production's edges rode up such banks with the 4 m lattice. The check
now reads the middle too and calls these "road on the scan, its mapped edge on a bank
beside it". Of the rest, ten are where the LiDAR is over IPR's surface model, an older
or wrong scan: at Huppnerova (50.0915, 14.2973), a new street, the LiDAR has a hump 8 m
over the surface model's 372 m, production follows it and the beta's ribbon is halfway
down. Chilská by the D1 drops 6 m: production over 5 m, a cliff, the beta over 20 m, under
a flat scan. Over the hard limit, sunk roads are 17 on the beta, 2 on production.


The decks: `structures.ipr_bridges` (`ipr_terrain.py --no-ipr-bridges` to compare) puts a
car street the map has on the ground onto a bridge of its own where IPR's bridge faces run
under it at least 2.5 m over the terrain model and its own ground just past both ends is
within 1 m of the deck (a street passing under the deck fails that: its approaches are
metres lower). The stretch ends where the bare-earth LiDAR comes up to the deck. Tram
tracks running along it, and the junction's other streets and paths on the deck at its
height, go up with it; each tile's copy of a street gets the deck (`OnLevels.over_cutting`),
and the deck is painted with the survey's carriageway and pavements (`deckSurface`).
Across the city it finds 36 stretches at about 22 places. On small builds on 12 December
2026 (Sekaninova, Chodovská, Vršovická, Strakonická against the same build without it),
the places with the road on an IPR bridge the map has as ground went from 3, 3, 5 and 3 to
0, and the steps from the road to the ground beside it at Sekaninova from 1.15 m to 0.04 m.
Kongresová (already a cut deck) and Mozartova (a cutting under a flyover) are unchanged.
A street's ribbon past such a deck's end is pinned to the deck whatever the fit says
(`PIN_OWN`): the LiDAR under the deck's end pulled Strakonická's fit 2 m down.

The deck's ends. The LiDAR falls away right at the edge of IPR's deck, while a bridge the
map draws ends on its abutment, so the deck's first metres need the ground under them at
the street's height:

- each end of the deck is at the street's height where it meets the deck, taken over the
  2 m from there (`ends_h`). The ground on past the end, which `solve` used, is the hollow
  under the deck at Strakonická, and the deck's right edge came down 1.4 m;
- the cut that drops the ground to the hollow stops `IPR_ABUTMENT` (5 m) short of each end
  (`dtm_heights.cut_shape`), and so does the outline inside which the survey's kerbs count
  as the deck's (`deck_shape`). `deck_ends` keeps the same strips from `under_decks`;
- the mesh holds the city pass under the same strips (`abutments` in `tin_tiles.held_patches`),
  and a street on IPR's deck isn't marked `overCutting`, so its landings are held as any
  bridge's (`OnLevels.over_ipr`);
- each end reaches out to where both the bare-earth LiDAR and the terrain model are back
  within `IPR_JOIN` of the deck. The terrain model is what the ground's mesh is made from:
  where only the LiDAR was back up, the mesh was still climbing out of the hollow in the
  metre past the deck, a 0.7 m dip at Poděbradská and the deck's end showing as a step
  across Počernická (December 2026).

At Strakonická the 0.7 m sag before the deck, the 21 % lean and the 0.68 m step went, and
the pits in the street before the deck's end with them. What's left is a thin line where
the deck's edge shows a few centimetres above the carriageway, which the game draws a
kerb's height under the terrain, and the gap between the two carriageways' decks, where
the ground under the bridge shows as it does in reality.

What the full build of 12 December 2026 (tfix22) showed at the new decks, and the rules
that came of it:

- no deck where one of the map's tunnels crosses under the stretch. The hollow under IPR's
  deck there is the map's own underpass, which the tunnel's levels already draw, and the
  street stays on the ground over it. A deck at Řeporyjská and Radlická covered the
  underpass's stairwells with paving, and Štěrboholská spojka stood on a slab 20 m wide over
  a footway's tunnel. The build prints each as `over the map's underpass, on the ground`;
- a path at the junction whose ends on the deck carry on down off it, by the paths it meets
  there (`_runs_down`), is under the deck and not on it. Počernická's underpass, which the
  map doesn't call a tunnel, went up onto the deck between its stairwells as a slab over
  the stairwell in the middle of the street;
- crash barriers along a street on such a deck stand on the deck (`barrier_levels`): the
  street is no bridge in the map and carries only its `levels`, and the barriers had stayed
  on the ground, dipping into the hollow. `check-bridge-decks.mjs` walks these streets too.

What a Street View picture of Poděbradská over the Rokytka showed against the game (December
2026), and the rules that came of it:

- tram tracks between twin carriageways go up too. Poděbradská's run 7–9 m from each
  carriageway's middle, outside the street's half width that the search looked in. Out to
  IPR's deck's half width plus 2 m, a track running along the stretch goes up where IPR's
  faces carry most of it (`IPR_ON_FACES`) at the deck's height (`_on_faces`);
- the deck has the street's grass and track bed as well as its carriageway and pavements:
  `deckSurface` gains `ballast` (the tram's bed) and `grass` (verges, lawns and the like,
  where nothing else is), and the game paints them before the pavements and the road. A
  side of the deck whose surfaces reach within 3 m of it gets railings, not a parapet;
- the ground under such a deck loses the street's surfaces (`ipr_clear_under`): its
  carriageways, pavements and track bed had lain draped down the hollow. Only where the deck
  stands at least `IPR_CLEAR_DROP` (1 m) over the ground; what passes under on the ground
  keeps its own strip. What is taken off is bare earth (`cover_dirt`), since a verge put
  grass blades through the road at the deck's ends. `layers.py` and `window.py` read the
  deck's height over the ground from the terrain's lattices. The turn arrows (`turnArrows`
  in `src/laneArrows.ts`) skip a street's stretch on a deck: they lay on the ground under it;
- a side of the deck across a street or a tram track on it is the deck's end, at any angle
  short of running along it (that deck crosses the Rokytka at 45° to the street). A low lip
  with railings had stood across the carriageways there, and the end's face, 0.6 m deep,
  showed through the ground's hole for the deck as a band. The face now reaches down only to
  the ground just outside (`END_OUT`, `END_TUCK`).

Where such a deck meets the ground, it now joins the street without a seam (December 2026).
A second look at Poděbradská showed a kerb-like band across the road at the deck's west end,
then a ragged grey line where the band had been. The causes and rules:

- what's on a deck floats 12 cm over its slab (`DECK_FLOAT`), because the two are
  triangulated differently. Within 3 m of an end that meets the ground (`DECK_TAPER`), the
  float fades out and the surface comes to the ground's height at the end line (`endHeight`,
  read 3 cm outside when the ground half a metre out is within `DECK_MATCH`, 0.3 m, of the
  deck), and `END_UNDER` (1.5 cm) under it. Read half a metre
  out, the deck's road stood 4 cm over the street's. Level with it, the ground's layers,
  each a centimetre or so off the terrain, still showed the tile's bottom paving in a pale
  line between the two roads; a little under it, every view across the end meets one road
  or the other;
- such a deck is draped by error down to `DECK_FINE` (0.5 m) where it bends, and the ground
  within `DECK_EDGE` (2 m) of its outline to `DECK_TOLERANCE` (5 mm) instead of 3 cm. Along
  Poděbradská's end the ground's height changes by 30 cm in 2 m, and with the deck's corners
  2 m apart its road stood a centimetre over the curtain between them. About 0.3 % more
  triangles in the ground there;
- an end that meets the ground also includes a side of a deck with its street's own
  surfaces where the ground just outside is level with it (`levelOut`), such as between
  the carriageways. Only ends that meet the ground taper: at an end high over a cutting, the
  slab had sunk towards the cutting's floor (Strakonická);
- the slab's top sinks `DECK_END_SINK` (0.45 m) under the surface at those ends, below the
  ground's depth, which lies 0.3 m under the ground (`GROUND_DEPTH_DROP` in
  `src/surface.ts`). The ground's coloured layers write no depth, so a slab top just under
  the road was drawn over it;
- along such an end stands a curtain drawn only into the depth (`depthOnly`, seen from
  outside only), from the deck's surface down past the slab, in half-metre pieces. Looking low along the street, the eye passed over the ground's road, under
  the deck's edge, and reached the slab, a grey band across the road. Over the grass,
  where the ground falls away from the deck, it had looked like a footway. A curtain
  straight across stood above the road at the kerb, and the sky showed through;
- the deck's own surfaces (`exact`) are drawn without the level's mask, whose half-metre
  cells stopped them short of the outline. The paving under them is drawn only on the pieces
  of the outline they leave bare (`DECK_COVERED`, maps built before they covered all of
  it), `DECK_BASE` (3 cm) lower: reaching a few centimetres past their road at the end, it
  showed as a pale line across the street. The pipeline now gives what's left of the outline
  to the surface it borders most (`ipr_deck_surfaces`): a strip along Poděbradská's north
  edge had none;
- the hollow under the deck is cleared along its outline simplified by `IPR_CLEAR_SMOOTH`
  (0.8 m), not cell by cell, which left a ragged edge at the end line.

Looking low along the street from the deck, the step of up to `END_UNDER` at its end can
show as a fleck a pixel high in places.

On Poděbradská the two tram tracks cross separate bridge outlines. The four-metre
samples in `deckRails` put one join a metre down the bank. `splitTrams` keeps the
assigned level and moves the shared rail endpoint to the surveyed ballast edge
within 2.1 m. `tramApproaches` eases the rendered ground onto the deck within
4 m of the join. The rail checker uses the same split and approach heights.
The ground bed gets no kerb across a continuing track. Where two long ballast
edges run beside separate tracks within 90 cm of each other, `ballastJoints`
carries the gravel across the gap, including staggered ends. These are rendering
changes only. The bridge outlines and simulation heights in the map stay as built.

At Poděbradská the footway along the north edge of the road bridge was also drawn
down the riverbank. `ipr_clear_under` removes the path ribbon along the elevated
part of a walk edge, keeps crossings below it and fills the exposed bank with a
verge. This change needs new tile JSON and meshes.

The cycle bridge **over** Poděbradská (OSM way 25925230) shares a level with the
road bridge in one tile. `src/map/rokytkaBridge.ts` identifies its outline separately
and uses the approach railings to estimate a 4.5 m deck. The landing heights follow
the map at each end. Both sides of the path cross the raised landing so its corners
stay clear of automatic parapets. The two tiles share a centre line for the deck,
its collision mask, the painted panels and the direction markings.

## Footbridge and cycle bridge entrances

Tile assembly keeps the path axes and terminal nodes from the terrain layer in
`pathBridges` (`pipeline/path_bridges.py`). A cycling route can be missing from
the pedestrian graph. Shared nodes on a single level and tile cuts do not create
new entrances. Reassemble a map with tagged terrain ways to pick up the fields.
Older maps without them keep their previous behaviour.

`src/map/pathBridges.ts` measures each opening across the deck. Near a shared
carriageway the nearer edge limits the width. The ground eases onto the deck
only where the approach returns to within 60 cm of its height. Stairs, deep
drops and existing bespoke approaches keep their own profiles. The same
landing guides the collision grid and the visible guard rails. A roof above
a connected footpath can leave the approach open, as at K Barrandovu.

Run the two checks on the same assembled map. The baseline ignores the new
landing fits. For a test build, `--overlay DIR` reads updated tile JSON from
`DIR/praha_now/tiles` and uses the original heights and meshes.

```sh
node scripts/check-path-bridges.mjs --baseline --save /tmp/path-before.json
node scripts/check-path-bridges.mjs --against /tmp/path-before.json --save /tmp/path-after.json
```

The check counts terminal ends of mapped ways. It flags transverse collision
edges near deck height, including the subset with visible parapets, height
changes over 50 cm at a join or in the first five metres, and approaches
without nearby mapped paving or a connecting walk edge. A flag calls for a
look in the game. Angled routes, steps and quays beneath the deck can all
trigger one. The report lists missing deck samples and tile-edge truncation
separately. It does not simulate player movement or test all scenery collisions.
