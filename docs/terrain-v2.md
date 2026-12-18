# Terrain V2

Terrain V2 builds a sparse overlay on a clone of the Prague map. The game
keeps using its default map until the scene runner mounts that overlay.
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
extending coverage. This is a windowed experiment. It does not rebuild or
validate all of Prague.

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
