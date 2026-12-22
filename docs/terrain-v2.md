# Terrain V2

Terrain V2 fits a window, a connected area or the full Prague map. It writes
the result to a separate directory. The game keeps using its default map
unless the scene runner or preview server mounts the result.
The regression map was built on December 15, revision `9af754012d`.

## Try a new location

Use the same built map for fitting and playback. The fitter needs the IPR
2023 LiDAR import and the IPR photo mesh. The default mesh reader fetches
missing pieces. Start the worktree server with `npm run dev`, then use an
empty output folder. The three numbers after `--near` give latitude,
longitude and radius in metres.

```sh
out=$(mktemp -d)
uv run --project pipeline python pipeline/terrain_v2.py "$out" --near 50.08243 14.43964 135
```

Repeat `--near` for several windows or pass `--regions path.json`. The JSON
is an object whose values are triples in the same order. Keys are labels
for the reviewer. They never enter the fit. Use `--map "$out"` in the
scene runner. To repeat a batch, use `--cache <folder>` for local height
rasters. Start a new cache when the input survey or projection changes.
Use `--cached-only` for an offline experiment. Check the printed coverage
before interpreting results. Partial coverage can change a fit. A window
with no cached mesh pieces fails in offline mode.

## Preview a connected area

Pass west, south, east and north in WGS84 degrees. This example uses the
repository's `centrum` extent. Start with an empty overlay and keep the
raster cache outside it.

```sh
out=screenshots/v2-centrum
uv run --project pipeline python pipeline/terrain_v2.py "$out/overlay" \
  --bounds 14.390 50.068 14.450 50.095 --cache "$out/cache"
node scripts/check-kerb-seams.mjs "$out/overlay"
node scripts/check-terrain-access.mjs "$out/overlay"
node scripts/scene.mjs run terrain-v2-access terrain-v2-transitions --map "$out/overlay"
node scripts/terrain-preview.mjs "$out/overlay" 5219
```

Open [the local preview](http://127.0.0.1:5219/?place=staromak&go).
The preview serves generated tiles over the existing Prague map. Stop
and restart it after replacing an overlay. For automated scenes, pass
`--map "$out/overlay"` to the scene runner on the normal dev server.

The fitter uses a rectangle in map coordinates covering the geographic
bounds. It reads the IPR photo mesh in 500 m squares with 45 m margins
and solves one network across the rectangle. Only the outer perimeter
gets the usual transition to the base map. Where the IPR service returns
a JSON 404 for a child index, the parent supplies the origin for the
child's own geometry and refinement stops at that level.

## Build all of Prague

Use the full build for a city release candidate. Keep using windows for
experiments. Start with a built `public/data/praha_now`, its IPR LiDAR,
the technical map line packages (`ZPS_KR`) and an empty output directory.
Check `terrainOptions.ground_blocks` in the source index. If the map
predates the DMR 5G import, refresh its base terrain and meshes together
using [the map rebuild instructions](rebuilding-the-map.md). Keep a copy
of the old build for the comparison. A road surveyed against the new
elevations can be several metres above or below an old hillside.
The photo mesh cache and the ČÚZK DMR 5G blocks can take several hours
to populate on a first run. Add `--cached-only` for a repeat build with
the same inputs. Missing requested mesh pieces then stop the build.

```sh
out=screenshots/v2-praha
uv run --project pipeline python pipeline/terrain_v2.py "$out/overlay" \
  --city --cache "$out/cache"
node scripts/check-kerb-seams.mjs "$out/overlay" > "$out/kerb-seams.json"
node scripts/check-terrain-access.mjs "$out/overlay" > "$out/terrain-access.json"
node scripts/check-terrain-paths.mjs "$out/overlay" > "$out/city-paths.json"
node scripts/check-terrain-quays.mjs "$out/overlay" > "$out/city-quays.json"
node --max-old-space-size=6200 scripts/check-stair-mesh.mjs "$out/overlay" > "$out/stair-mesh.json"
node scripts/terrain-preview.mjs "$out/overlay" 5220
```

The city solve reads all tiles listed in the map index. Every tile gets a
new JSON file. The overlay supplies replacement meshes and level files
where needed and shares unchanged binaries with the source map. The
preview and the scene runner handle that lookup. For checks that expect
a complete directory, copy the base and apply the overlay to the copy.
On APFS use `cp -cR` for the first copy to share unchanged blocks.

```sh
mkdir -p "$out/merged"
cp -R public/data/praha_now "$out/merged/"
cp -R "$out/overlay/praha_now/." "$out/merged/praha_now/"
node scripts/check-road-flatness.mjs praha --data "$out/merged" --places off --scan off
node scripts/check-bridge-decks.mjs praha --data "$out/merged" --shoulders --junctions --ride-joins
node scripts/check-path-bridges.mjs --data "$out/merged"
node scripts/check-tin-seams.mjs praha --data "$out/merged" --fitted --vs public/data --save "$out/seams.json"
node scripts/check-river.mjs praha "$out/merged"
```

`terrain_survey.py` fills gaps in the city's bare-earth scan from DMR 5G
when the source terrain uses those blocks. On older builds the city
fitter falls back to the original height lattice outside IPR coverage.
It collects the possible photo-mesh queries before fitting, follows the IPR
index down to the intersecting pieces, then rasterises them on demand in
128 m blocks on one 25 cm grid. The uppermost sample can be a tree or
roof. Keep missing or obscured imagery marked unverified.

`terrain_network.py` keeps the first two and last two stations of each
road in the shared junction solve. A banded solve eliminates the interior
stations and recovers them after every robust weighting pass. This keeps
one grade across tile boundaries and preserves the original constraints
at forks and changes of level. The direct solve on small graphs supplies
a numerical reference.

### Test a compact copy after fitting

Keep the merged format-2 map for analysis, editing and future builds. Once
the overlays have been applied and the ordinary checks have passed, export
a separate, complete copy for testing in the game. The destination area
must be new. Use a recent Node version with TypeScript and `JSON.rawJSON`
support (tested with Node 26).

```sh
node scripts/pack-terrain.mjs "$out/merged/praha_now" "$out/packed/praha_now"
node scripts/check-map-rebuild.mjs "$out/packed" public/data --areas praha --sample 0
node scripts/terrain-preview.mjs "$out/packed" 5220
```

Format 3 stores consecutive road and rail profiles with shared attributes
and integer endpoint differences. Segments that would lose precision stay
in their original form. The height lattice uses differences across rows
and columns before gzip. The labels stay intact. The exporter decodes
every tile with the game reader and compares every field and height byte
with the input before publishing the new index. The size check compares
the resulting files with the previous published map and retains both its
upper and lower bounds.

This is an opt-in local format. The game reads formats 2 and 3. Older
clients reject 3. Release scripts still require the regular format 2.
Use the merged copy for analysis scripts that read raw tile files directly.
Run `node --test scripts/test-terrain-packing.mjs` and
`node scripts/check-tile-fetch.mjs` to test the codec, browser loader,
outer edge extrapolation and retry behaviour.

## What the generator decides

1. Read the drive graph in the windows and their surrounding tiles. Remove
   reverse copies of two-way roads and repeated tile records. Preserve
   distinct carriageways and the distance ranges of level changes. Follow
   aligned edges of compatible width and lane count to form paint paths.
2. Use mapped structure masks and road levels to separate crossings. Check
   coincident slabs for duplicate route geometry. Use the exposed photo
   surface on spans and their approaches, and bare-earth LiDAR on roads
   beneath them. Use the height lattice to disambiguate ordinary road
   returns. An overpass and a street crossing it in plan have separate
   unknowns unless they share a routing node.
3. Fit height and crossfall together on five tracks about every two metres.
   Share heights at connected nodes, continue grade between opposing arms,
   penalise abrupt changes and reweight outliers. Extend the sections to
   the shoulder. At a junction, estimate a common gradient from the
   incident grades and project it onto each arm. Ease back to the measured
   crossfall within four stations or half the edge. Fade back to the
   existing terrain outside the selection.
4. Extend matching sections across skew level changes. Build the road
   ribbons and lane paint before clipping at deck and tile boundaries.
   Subtract asphalt from the slab to form pavement. Share the kerb masks
   and profile support across neighbouring tiles. On link roads, a sustained
   measured drop can produce a retaining wall if it clears the road beds.
   Project the lip onto the fitted centreline and interpolate height and
   crossfall there so the lip follows bends without switching profiles.
   For local repairs, use each side’s measured kerb separately and protect
   the existing pavement. On two-way roads keep one travel lane clear
   through overlapping pavement, up to 2.9 m wide and inside both kerbs.
   Slip roads can fill unclassified ground out to the ramp width.
   Multi-lane one-way roads retain the wider merge treatment.
5. Look for pedestrian passages using stairs, connected paths, a crossing
   and sustained vertical separation between surveys. Fit the lower floor
   from the low returns. Follow pairs of scheduled tram routes across gaps
   in exposed rails. Reconstruct opposing open garage ramps only where both
   survey slopes fit beside a mapped service tunnel. At road portals, match
   the tunnel floor to the through approach and fit the roof separately.
6. Apply vertical reach to each local plane before averaging. A plane from
   a different level cannot cancel or lift another surface simply by
   sharing the same horizontal coordinates. Where two ground profiles
   overlap at a bridge, carry the upper landing to the deck boundary and
   preserve the lower road underneath. Tunnel roofs use their own profiles.
   Rendering and vehicle physics
   use the same height sampler.

### Quays and upper pavements

Check the pavement above a lower road separately from the wheel tracks.
When the two surveyed kerbs are asymmetric, extending the wider side's
crossfall across both shoulders can erase the upper pavement. Sample
both sides for a sustained change of level and end the shoulder blend
on the affected side. At bridge approaches distinguish a crossing
painted on the carriageway from a separate path under the deck.

`terrain_shores.py` checks dry, level ground near water for spikes and
hollows in the source TIN. It preserves water, tile seams and separate
heights at a breakline. `terrain_quays.py` uses surveyed wall and railing
lines with two distinct, supported heights. Check the game surface at
both ends before accepting a new edge. The upper terrace, wall face,
collision strip and lower foot share the same stations. A matching
inferred contour can continue beyond either end of the survey.

`quays.json` lists the accepted runs by owner tile. `underpasses.json`
lists lower walks restored where a mapped ground path crosses a bridge
and both of its dry approaches agree. Check the passage in both
directions. The deck can hide a lower path completely in the photo mesh.
Watch for a player switching levels or hitting a sign on the deck above.

For a sloping approach, `terrain_covered_walks.py` follows a continuous
ground path through unambiguous routing nodes and combines adjacent
pieces of the same elevated deck. The lower surface must be level beneath
the span. The open approaches need both laser and photo evidence. A
measured profile can continue into adjacent tiles and rise to a staircase
at either end. The fit also limits the projection of a surveyed road end
over the lower path. `covered-walks.json` records each affected tile.
One path can occur in several tiles.

The reverse case is an exposed landing between two pedestrian tunnels.
`terrain_pedestrian_tunnels.py` preserves the street above each bore,
cuts only a confirmed open landing and joins the floors to it. The
lower profile continues through the last collision cell at each mouth.
Test from inside both tunnels. Spawning on the street above a mouth can
produce a very different result. See `tunnel-landings.json`.

For shallow pedestrian tunnels, check the top of the carriageway and the
inside of the opening separately. The overhead depth pass follows the
fitted street locally. A short bore can extend under the last strip of
asphalt only while the measured clearance stays at least 2.1 m. Replay
the approach on foot and record the actual sequence of levels.

At a short bridge link into a road tunnel, bound the upward influence of
the road grade so it cannot pull the upper path into the lane. Keep the
landing through the first bore station. Where two lanes share an opening
and meet at one node, both floor grids use both sets of grades only if
their heights agree within 40 cm throughout. Drive each branch and walk
across the roof. Compare the change of grade and wheel lift separately.

For a roundabout supported by bridge approaches, the deck outlines can
lose a duplicate during reconciliation. Check the surviving connection
and sample the fitted lane around the island. A centre plane needs full
grade support at all 16 samples, residuals below 15 cm and a slope below
9%. Inspect the view across the island as well as the road underneath.

The path scan samples ground paths every half metre and lists new jumps
over 35 cm separately from shifts exceeding a metre. Follow up with
in-game walks. Check the height and level throughout the traversal. An
apparently smooth walk can have used the upper road for the entire
crossing. For quay comparisons pass the first run's `quays.json` as a
third argument after the overlay and base data directories to check the
same lines even if a later build no longer recognises a wall.

For a stopped walk, record both the first blocked probe and the final one.
Check whether the walker started inside an obstacle, hit one in motion,
reached the wrong floor or crossed an abrupt step. A blocked start can
hide a second problem farther along the route. Repeat in both directions
with scenery loaded and check nearby parallel lines before moving a wall.

The tile worker keeps the conservative collision grid for vehicles and
the reachability flood fill. On dry retaining edges it also indexes the
uphill footprint of the coping. At ground level the walker tests that
footprint and the unrounded collision circle of a tree that alone owns a
cell. A freed probe must still lie within 35 cm of the walking floor.
The same check applies when deciding whether to recover onto a bridge,
since a solid vehicle cell can contain a clear path below the deck.
Run `node --test scripts/test-road-level-tracking.mjs scripts/test-step-edges.mjs`
to check that the lower path stays open and the wall still stops vehicles.

The quay check follows each fitted wall at intervals of at most 25 cm.
It samples the lip 5 cm inland and the upper pavement 1 m inland, then
the foot and promenade 1 m and 2 m out from the wall. The two sides can
have different valid elevations at exactly the same coordinates. A
sample directly on the wall can therefore alternate between the two
heights. Inspect the wall ends from below as well as from the pavement.
The walking line can miss a notch at the outer edge.

### Outdoor stairs and ground railways

`terrain_stairs.py` recovers the footprint and direction of ascent from
the strips cut by `dtm_stairs.py`. The technical map surveys the outline
and its elevations. The number and spacing of individual treads are
estimates. The first strip gives the **top** of the first riser, so the
foot is one riser lower. A wide flight can have badly skewed first and
last strips. Use the directions of the long edges and the transverse
cuts to distinguish its width from its length.

Take cross sections along the outline. Keep both sides of a tapered run
and trim small corners that graze an obstacle. Check roads, water,
railways and buildings on both sides of tile boundaries. The shoulder
and approach must stay clear of traffic and water too. A mapped stair
path can span multiple edges or be absent. Check the actual rise against
three ground traces from LiDAR, with the IPR photo mesh as a second
source where the ground scan misses the stairs. Check each landing
before accepting a photo-only fit. Preserve sustained intermediate flats
and divide each climb into even, plausible risers.

Each tile draws its own `stairFits` once. Neighbours receive `stairHalo`
for the walking surface, clearance and duplicate suppression. The walker
uses the continuous grade beneath the stone. Between adjacent flights,
blend by distance to their respective edges. A nearby landing or an
approximate bridge path cannot move a tread. On high or low banks, the
same sections support the side walls. A verified flight seeds the
walkable grid and keeps trees and parked cars clear. The grid still
respects solid walls, water and buildings.

`overlay/stairs.json` records the owner, flight index, position, estimated
tread count and decision for each distinct record. The result gives
either the supporting sources or the first failed check. Count the
records outside the selected area separately. The tile margin includes
neighbouring streets that supply context for the fit. Ambiguous outlines,
single treads and conflicting levels retain the previous treatment.

Count the two other sources separately. `mapped-stairs.json` records
isolated mapped stairways with a plausible climb supported by both
surveys. A mapped way can coincide with an unconfirmed flight. Use the
`survey` field to avoid counting the same stairs twice. For an exposed
stairway to a deck, `terrain_bridge_stairs.py` checks the lower approach,
the deck height, horizontal clearance and the visible grade along each
arm. It fits an extra level with a flat join to the deck and preserves
the walk underneath. `bridge-stairs.json` lists these connections.

If a mapped stair line crosses a building, the fitter can reroute it
between the same endpoints inside the original width. Require a single
owner, clearance from obstacles and a crossing of every surveyed section
inside the tread margins. Keep the original line as a negative control
in the walking test. An unconfirmed flight can also have a visual gap
between the treads and the walking surface. Check foot contact separately
from arrival. The renderer can limit the gap on a continuous slope
without changing the collision surface or a confirmed stair profile.

Ground railways use the same local planes as the roads, in a separate
`railGradesV2` layer below the road fit. Join the clipped track lines,
exclude carried tracks and mapped vehicle envelopes, then sample the
centre and both sides of the sleeper bed every two metres. Where the bare-earth scan drops to the street,
require the photo mesh to corroborate a continuation of the adjacent
ballast grade. Filter isolated returns and fade over twelve metres at
unreliable grades and track ends. A switch shares its node. Adjacent beds
at the same elevation share a taper according to their shortest connected
distance, so a through line cannot lift just one rail of a turnout. Distribute each fitted plane to every tile touched by its
blend. Trams, decks and bores retain their own profiles. The ground under
a viaduct is a separate check from the running surface on its deck.

Train height sampling checks the position and tangent of the carrying
track at a crossing. For a delayed tile, restart the height probe if
the previous sample did not immediately precede the missing section.
Compare carriage heights at matching distances along the route in both
directions, including a replay that loads a tile late.

The access check runs the mesh sampler at three points on every stair
cross section, with a second read at tile cuts. It lists sharp changes
in the first metre beyond either end for review. A probe can extend
over a wall or out into water. It also compares the two rail heights
750 mm either side of every fitted track midpoint with and without the
rail layer. Check the transition figures separately. The sampler excludes
custom walkway overrides and scene furniture.

#### Compare walking routes

Freeze the manifest once on the earlier overlay. The selector follows
the surveyed strips, spaces the routes apart and balances different
widths, short flights, missing paths, tile edges and previous fits. It
does not follow the newly fitted profile. Use the matching version of
the game for each run. Give each run an empty output directory. Rerunning
with the same directory resumes after previously saved routes.

```sh
uv run --project pipeline python pipeline/terrain_stair_audit.py \
  "$previous/overlay" "$out/routes.json" --bounds 14.390 50.068 14.450 50.095 \
  --count 36 --seed 1
SCENE_URL=http://127.0.0.1:5218/ node scripts/terrain-stair-audit.mjs \
  "$out/routes.json" "$previous/overlay" "$out/before"
SCENE_URL=http://127.0.0.1:5219/ node scripts/terrain-stair-audit.mjs \
  "$out/routes.json" "$out/overlay" "$out/after"
```

Add `--exclude "$out/routes.json" --seed 41 --prefix H` and choose a new
manifest name for a separate sample. For a diagnostic run, save the
output of `check-terrain-access.mjs` and pass it to the selector with
`--outliers "$out/access.json" --prefix E`. This includes obstructed
approaches that the random selector would skip. Pass optional route IDs
after the output directory to replay a subset. Each route produces four
views, ground samples, the collision probes and both walker traces.
Compare the same routes to IPR relief, including the level at crossings.

#### Pedestrian passages

The tile loader fits short pedestrian passages after the road and bank
heights are available. When a rectangular tunnel mask ends inside a bank,
`walkLanding` searches along the mapped path for stable exposed ground.
The collision mask, floor and visible lining share the extended footprint.
Where a road crosses at an angle, the opening must clear the bank beside
the road while leaving the asphalt above intact.

Check for two descriptions of the same crossing. A mapped tunnel under
an independently modelled bridge can have an artificially deep floor.
`viaductWalk` checks the deck coverage, the shape of the floor fragments
and the height at both ends before reconnecting a straight footway. A
short surface path from a tunnel to a footbridge instead uses the two
connected floor heights. The road deck keeps its own profile.

Walk from inside each structure through the entire transition in both
directions. Record the sequence of levels as well as the largest step.
Compare the mouths from street height, then check every lane above.
Level numbers are local to the tile. When a rebuild renumbers them,
retain the original result and replay the same directed edges with the
current levels as a separate check.

### Deck landings and road portals

A raised ramp can continue beyond its mapped bridge end. Extend a slab
only over an unbranched link connected to one raised end. Require a
continuous gap above bare ground, agreement with the photo mesh on both
tracks and an existing layer under the strip. Fill empty height cells
on that layer and preserve the original cells and lower roads.

On a deck the fitted lanes take precedence over older surveyed profiles.
Where a surveyed ground endpoint and deck endpoint share all three
coordinates, preserve their common grade across the landing and blend
into the fit over 15 m beyond the shoulder. The sampler limits this
priority to the surveyed profile's footprint so that a neighbouring
carriageway keeps its fitted grade. This keeps both sides of a skew
structure boundary in agreement.

At each portal, follow the bore for 80 m. Resolve the owning tile and
the local layer index at every station. Restore the approach through
the dead-end fade and continue the tangent onto the tunnel floor.
Size the roof to the bore. For a tunnel ending on a bridge, open the
hillside above the tunnel floor and put the approach on the deck.
A front wheel entering a tunnel can take the closer bore floor while
the car centre is still outside, even when the headwall rises less than
the normal climbing limit. Distribute the opening across intersected
tiles on the bore level. The tile containing the entrance supplies
the backing walls and ceiling. Clip transverse end walls against the
opening even when the centreline is in the next tile.

Run the seven centre transition routes against the rectangle above with
`node scripts/scene.mjs run terrain-v2-transitions --fresh --map "$out/overlay"`.
The route tests sample the two connected levels explicitly. For example,
on a bore-to-bridge exit the fallback is the receiving deck. A scan that
falls back to ground would measure the road underneath. The drive uses
a one-time starting level hint, then normal simulation and collisions.

## Regression and unseen routes

Run `scripts/check-terrain-v2.sh` from the repository root with the dev
server active. It builds each group independently, runs the scenes and
retains separate logs, overlays and camera sheets. An optional first
argument chooses a new working directory. Failure in the regression scenes
does not skip the unseen routes. Compare a scene with the original map by
running it again without `--map` in another output directory.

```sh
(cd pipeline && uv run python -m unittest test_terrain_v2)
node --test scripts/test-terrain-banks.mjs scripts/test-ground-seams.mjs scripts/test-road-grade.mjs
node scripts/scene.mjs run terrain-v2-holdouts --fresh --out "$PWD/screenshots/holdout-control"
```

The seven regression regions are in `scenarios/terrain-v2-regions.json`.
Routes and assertions stay in the scenarios. They include both ends of
Nuselský most, the Mozartova fork, Radlická, both directions on Průmyslová,
Sekaninova and Hlavní nádraží. The two adjacent windows at Mozartova and
Radlická share a fit. The separate `terrain-v2-holdouts.json` group covers
Italská, Dobrovolského and 5. května above Na Veselí.

The half-metre scans limit changes in consecutive rises to 2.5 cm along and
across a road. Each physical sedan drive targets 40 km/h and must finish,
stay within 3.5 m of the route, keep lift and peak change in rise under
6 cm, and keep peak grade change below 0.01 per metre. The garage and
pedestrian passages also get walking tests. Compare the overhead view
and both pedestrian views. A successful drive can miss a bad outside lane.

## Limits

The generator relies on existing graph connectivity and surveyed masks.
Aerial imagery verifies the exposed road and the approaches. It cannot
verify covered interiors. Tunnel grades between observations are inferred.
A retaining wall crossing a tile boundary is skipped. The portal fit requires
an approach and enough valid tunnel lattice samples. A skipped portal keeps
the base tunnel geometry. Review warnings and inspect the scene before
extending coverage. City-wide surface checks cover more locations than
the paired in-game drives and walks. A continuous height function alone
cannot establish that a path is clear or that a rendered triangle follows it.

## Results on the December map

All seven regression scenes passed on the automatic fit. The seven windows
covered 325 surface edges and 49 tiles. The scenarios exercised 24 physical
sedan drives, 22 grid scans with 90,166 samples, both garage walks and
both directions through the pedestrian passage. The largest measured
chassis lift was 0.91 cm. One additional tunnel continuation in the
window lacked valid floor samples and kept its previous profile.

IPR photo mesh shows the exposed street above the pedestrian approaches
at Sokolská, the upper fork and ramps above the lower streets at Mozartova
and Radlická, and the pedestrian bridge above 5. května at Vyšehrad.
At Hlavní nádraží the upper road passes over station access and the
northern exit crosses the tram route. The two game probes put the road
7.34 and 7.59 m above the track floor. The Sekaninova road and tramway
span the channel. The Průmyslová approach continues above the lower path.
An angular pavement edge remains visible at Sekaninova.

The three independent windows covered 67 surface edges in 19 tiles.
The photo mesh shows 5. května above Na Veselí. The game places the
two travel surfaces 5.46 m apart. The Italská and Dobrovolského test
segments are at grade. No holdout route edge occurred in the regression
selection. The same generator and height sampler ran on both groups.

| Unseen route | Peak lift on original (cm) | Peak lift on V2 (cm) | Change in rise along V2 (cm) | Across V2 (cm) |
|---|---:|---:|---:|---:|
| Italská | 1.91 | 0.38 | 1.83 | 1.29 |
| Dobrovolského | 10.44 | 10.47 | 0.79 | 0.24 |
| 5. května | 38.19 | 0.16 | 0.94 | 0.26 |

These are first runs. All 8,925 grid samples passed on V2. The original
map failed all three grid checks. On Dobrovolského the first V2 car strayed
3.1 m and exceeded both the lift and change-in-rise limits. At peak lift
the recorded vehicle centre was approximately 8 cm from the asphalt edge,
2.91 m from the mapped axis. The scan extends 1 m either side of that axis.
The five-point driving route contains a bend followed by a segment over
100 m long. The driver steers towards the next waypoint beyond 9 m.

The holdout scene retains these checks and repeats each drive with a
maximum waypoint spacing of 4 m. Interpolation preserves each original
vertex and the target speed. The extra run tests sensitivity to steering
and does not replace a failed first drive.

With the additional waypoints, Italská and Dobrovolského passed with
0.39 cm and 0.76 cm peak lift. The bridge drive finished with 0.20 cm
peak lift but recorded 3.7 m deviation, above the 3.5 m limit. The holdout
suite therefore remains red. The contrast between runs warrants checking
steering and actual wheel paths before changing the terrain fit.

## Bridge approach sampling

A deck profile overlaps the ground approach at a skew joint. The projected
sections carry an abutment flag so they can be distinguished from tunnel
roof profiles. Where fitted surfaces on a bridge tile differ by more than
3 m, the shared terrain sampler uses the surveyed ground to separate them.
Outside the deck it carries the incoming grade across short recesses in
the bank. A tunnel profile keeps its own height gate. Path and tram joins
read the fitted deck. The ground mesh subdivides short edges near projected
abutments when midpoint height error exceeds 30 cm.

## Wider evaluation

The [30-site Prague audit](terrain-audit.md) records the first paired test
outside both earlier sets. It includes a reproducible selector, measurements
across the carriageway, and a way to review both camera heights alongside
the IPR mesh.

## Roadside rendering checkpoint

The roadside pass runs in the tile worker on the existing V2 overlays.
It needs no new map data. Fitted kerb coverage selects the detailed
ground treatment. Fitted road grades select the wall treatment.
The height sampler, kerb drop and collision lines remain unchanged.

- Probe carriageway edges at metre intervals with four coverage cells per
  metre. Keep the exposed runs, remove redundant collinear probes and
  drape the granite and gutter along the same runs. The back of each
  stone can follow up to 4 cm of paving crossfall across its 30 cm width.
- Finish the pavement against mapped grass with the footpath border
  material. Check short terrain chords for curvature near fitted roads
  so the pavement and bank meet more closely on slopes.
- Join mapped wall panels at shared offset corners. Sample the foundation
  on both sides at intervals of at most 75 cm and smooth the coping over
  a radius of up to 4 m. The existing terrace step faces and parapets
  remain separate. Landmark wall replacements still take precedence.

Run the geometry checks with
`node --test scripts/test-roadside-geometry.mjs scripts/test-path-border.mjs scripts/test-wall-materials.mjs`.
The original regression scenarios and holdouts are in
`scripts/check-terrain-v2.sh`. See [the audit notes](terrain-audit.md)
for the paired driving protocol.

### Visual review

Eight matched views from the 100-route sample used the same clear-weather
cameras at 11 am, overhead and at 1.6 m eye height. The IPR photo mesh
served as a reference. Screenshots, comparison pages and measurement
batches stay local under `screenshots/v2-visual/`.

The clearest improvement is the joined stone corner and smoother wall
top beside the lower road at P044, under the divided trunk road. The
grass at its foot and the far return remain angular. At P041, Jižní
spojka crosses over a wooded path whose precise alignment is partly
hidden and remains unverified. Kukulova still has apparently suspended
trees in both captures. At Moskevská the bank material transition remains
abrupt. Changes at Úvoz, Meziškolská, Ke Kozím hřbetům and K prádelně
are subtler, principally at the pavement joint and around corners.
No individual street or camera selects the new geometry.
