# Rebuilding the map

<!-- read_when: rebuilding praha, centrum or ujezd after pipeline changes; swapping a new map in; going back to the previous map -->

For rebuilding a map that is already in use: keeping the previous one, what the
build runs, timings and checks. The build itself is one command per area,
`uv run pipeline/build_map.py <area>`, for a first build and a rebuild alike; see "Your
first build" in the handbook (`docs/handbook.md`), which also has the background.

Written in the night of 5–6 October 2026 and kept up to date since; the timings are
dated where they were measured.

A `build_tiles.py --chunks "ci,cj ..."` trial keeps the chunks it does not name. It
requires an existing build with the same area, projection, tile size and chunk grid;
build every layer without `--chunks` first when changing that grid. Malformed or
out-of-grid chunk coordinates stop before downloads, cache writes or metadata changes.
The shared IPR building parser cache follows its parser helpers and constants too,
so changing how source rings are read reparses the sheets on the next build.
Downloaded terrain sheets become cached sources only after their full GML file has
been written; an interrupted write is downloaded again on the next run.
IPR feature downloads retry service errors, malformed responses and empty pages
that still promise more results. If retries fail, they stop without caching an empty
or partial layer. The tree and lamp caches are also published only after a full write.
Sampled image and surface-model arrays are kept per area and carry records of their
source, tile box, resolution and sampling code. Photographs keep their existing
filenames with checks for their source and request. Older entries without these
records are misses on their next use.
Young-wood and tree-size layers also track the shared image and sampling helpers they
use, so changing those helpers makes strict assembly ask for those layers again.
Street simplification keeps OSM way endpoints, so adjacent cuts that contain different
neighboring ways retain the same shared edge ids and each way's own lane count and
width. Intermediate nodes within one way still simplify. This fixes the reproduced
cross-way joining defect at Slatiny between Praha tiles `101_55` and `101_56`; the
current map, built on 15 October, retains that gap until regenerated. Other causes of
disconnected streets still need the checks below.
In the two cached cuts checked in memory, drive edges increased from 488 to 609 and
401 to 496; walk edges from 1,101 to 1,270 and 924 to 1,058. These are local graph
counts, not runtime measurements. A regenerated map still needs route, loading and
frame-time checks before release. Rebuild outputs keyed by street IDs, including
`signals.json`, with the new streets as part of the full sequence below.

## Before starting

- Run from the main checkout, after the branches are merged, with no other pipeline
  job running (`pgrep -fl "build_tiles|ipr_|layers.py|ground_cover|young_woods"`).
  The caches recognise their sources by path and file times, so a copy elsewhere
  (a worktree with APFS clones) finds none of them and works everything out again.
- Don't edit anything in `pipeline/` while a step runs: each step checks its own code
  at the end and refuses its output if a file changed.
- Keep the previous map first (APFS clones, instant, no disk used):

      P=pipeline/.cache/previous-map-$(date +%F); mkdir -p $P/layers
      for a in praha centrum ujezd; do
        cp -cpR public/data/${a}_now $P/; cp -cp public/data/${a}_parking.json $P/
        cp -cpR pipeline/.cache/layers/$a $P/layers/
      done

  `pipeline/.cache/previous-map-2026-10-05` is such a copy, of `praha` only: the map
  built on 4 October (`praha_now`, `praha_parking.json`) with its layers
  (`layers/praha`), taken before the rebuild of 5 October.
  Never keep copies inside `public/data`: `scripts/upload-data.sh` and the beta deploy
  send everything in that folder.

## The build

    uv run pipeline/build_map.py praha              # then centrum and ujezd
    uv run pipeline/build_map.py praha --no-fetch   # with the sources already downloaded

It takes the terrain and mesh options from the area's current map (`index.json`'s
`terrainOptions` and `tin`) and prints them at the start, so a rebuild comes out made
the same way. A map built with options it can't repeat (a trial's raster, say) stops it
with a message: build that terrain by hand. To change an option for good, build once by
hand with the new one; the next `build_map.py` run takes it from the map.

On 17 December 2026, on a quiet machine, `praha`'s tiles took 16 min, the terrain 23–25 min
and the meshes with the road model about 3 h 10 min, all of them made again (the earlier
ones were made without it); the road fit took 7–9 min. With most meshes still fitting
their ground, `--stale` takes minutes.

What it runs, for `praha` (for `centrum` and `ujezd` without the young woods, the tree
sizes, the first assembly, the meshes and the road fit, as their maps have no meshes):

    cd pipeline
    uv run fetch_sources.py          # this month's technical map and parking counts
    uv run build_parking.py praha
    uv run build_tiles.py praha --resume --no-assemble
    uv run ipr_buildings.py praha --resume --no-assemble
    uv run ipr_terrain.py praha --survey-scan --tin --step-lines --scan-deck-ends --resume --no-assemble   # praha's options (index.json terrainOptions)
    uv run --group cover ground_cover.py build praha --no-assemble   # every area has this layer
    uv run ipr_greenery.py build praha --no-assemble
    uv run ipr_utility.py build praha --no-assemble
    uv run --group cover tram_beds.py build praha --no-assemble      # every area has these three too
    uv run --group cover young_woods.py build praha --no-assemble    # praha only
    uv run layers.py praha                                           # praha: not --strict yet (below)
    uv run --group cover tree_sizes.py build praha --no-assemble     # praha only
    uv run layers.py praha --strict
    uv run tin_tiles.py praha --stale --road-model --road-refused --road-ribbons   # praha: the meshes whose ground changed; road options as index.json's tin.road
    uv run python road_grades.py praha   # praha: fits the roads across tile edges; after every assembly, or the road gate blocks
    uv run build_signals.py praha    # and the area's other files (lines, metro, shops…)
    uv run build_power.py praha      # optional, from the cached OSM extract and built terrain
    uv run landmarks.py praha        # not with --quick

`tin_tiles.py` ending with exit code 3 (a few tiles' road model still at odds with a
neighbour's) is accepted: the road fit and the road gate judge the result. The road fit
leaves out a group of tiles where fitting them would make a nearby road worse; on 17
December 2026 that left three spots on Statenická over the gate's limits that the
15 December map had fitted.

`--resume` reuses completed OSM chunk layers and whole IPR stages when their
grid, inputs, processing code, runtime versions and output hashes match. The IPR
stages also check their build options, so a run with flags such as `--no-survey`
or `--mesh-colours off` can only be reused with the same settings. Missing,
damaged or interrupted output is rebuilt. The previous completion records miss
once after upgrading. Omit `--resume` to rebuild the requested layers.

For the OSM chunk layers (buildings, ground, streets, parking), the code is compared
without its comments, docstrings and line layout, so tidying the notes in
`osm_area.py` or `build_tiles.py` doesn't rebuild every chunk. Any change to the code
itself still does: a whole file such as `osm_area.py` counts as one piece. The IPR,
terrain and cover layers still count every byte of their code.

`build_map.py` keeps the options the same; by hand, they must be the map's own. A map whose `index.json` has `"road": true`
under `tin` was meshed with the road model and ribbons, and every mesh made without them
counts as changed, so `--stale` remakes all of them (about two and a half hours) and the
roads come out far rougher (17 December 2026: 621 places over a hard limit on car streets
against 15, and the beta's road gate blocked).

The terrain options must be the map's own: without `--survey-scan` the terrain loses
the 2023 LiDAR and `road-fit.json`, without `--tin` and `--step-lines` the walls the
ground mesh is made from. `index.json`'s `terrainOptions` says which the map has.

The ground mesh (`tiles/*.tin.bin.gz`, `pipeline/tin_tiles.py`) is made after
assembly, from the assembled tiles. Each mesh's inputs are recorded in
`pipeline/.cache/tin/<area>/inputs.json` (`pipeline/tin_record.py`): the tile's and its
neighbours' heights, terraces, step lines, water, paved ground, bridges, tunnels and
where the streets run. Assembly lists under `tin` in `index.json` only the meshes whose
inputs are still the same, and says how many no longer are; the game draws the lattice
on those tiles. `tin_tiles.py <area> --stale` makes just those again (some minutes for a
few hundred tiles), plain `tin_tiles.py <area>` all of them (needed after changing the
mesh's own code, which the record doesn't follow).

Then `centrum` and `ujezd` the same way (without the young woods and tree size steps
they don't have, and with `layers.py --strict` straight away). `tree_sizes.py` measures
the trees of the tiles as assembled, so it runs after an assemble; a later assemble
keeps its layer (by each tree's place). That first assemble can't be `--strict` when
anything the tree sizes depend on has changed since they were made (`ground_cover.py`'s
sampling, say): the check refuses the old layer, and only a later step makes the new
one. Seen on 18 October; the strict assemble after the tree sizes is the check.

| Step | Reads | Writes |
|---|---|---|
| `build_tiles.py` | `.cache/osm/` (country extract, the area's and chunks' cuts and `.parsed.pkl`), `.cache/dtm/`, `.cache/trees/`, `public/data/<area>_parking.json` | `.cache/layers/<area>/{buildings,ground,streets,parking}/`, `completed/`, `meta.json`, and the OSM cuts |
| `ipr_buildings.py` | buildings, ground and streets layers, `.cache/ipr/` (sheets, `parsed/`, `source/`), building ages and optional mesh colours | `tiles/*.ipr.bin.gz` in `public/data/<area>_now`, `.cache/layers/<area>/ipr.json` |
| `ipr_terrain.py` | buildings, ground and streets layers, `.cache/ipr/` (terrain sheets, bridges), `.cache/dtm/` (survey heights), `terrain_keep.json`, `terrain_walls.json`, `terrain_floors.json`, optional IPR LiDAR or DMR 5G raster | `tiles/*.height.bin.gz`, `*.levels.bin.gz`, `.cache/layers/<area>/terrain.json` |
| `ground_cover.py build` | the layers, the terrain layer, `.cache/cover/` (photos, surface model, model, results); asks IPR's server for photos of tiles it has none of | `.cache/layers/<area>/cover.json` |
| `young_woods.py build` | ground layer, terrain layer, `.cache/cover/dsm_ipr` | `.cache/layers/<area>/young.json` |
| `tree_sizes.py build` | the assembled `tiles/*.json`, the terrain layer, `.cache/cover/` (IPR's surface model, ČÚZK's DMP 1G, the summer photo at 1 m and 0.25 m and the colour-infrared one at 1 m: fetched for tiles that have none) | `.cache/layers/<area>/treesize.json` (each tree's height, crown, outline and colour; what grows where, on a 2 m grid); final assembly writes the tiles |
| `layers.py --strict` | every layer, and checks the binary files against the layers' records | `tiles/*.json`, `index.json`, `names.json`, `leaving.json` (the streets that run on past the map's edge, for the countryside made in the browser); removes files of tiles that are gone |
| `tin_tiles.py --stale` | the assembled `tiles/*.json` and `*.height.bin.gz`, `.cache/ipr_lidar/`, `.cache/tin/<area>/inputs.json` | `tiles/*.tin.bin.gz` of the stale tiles, the record, `tin` in `index.json` |
| `build_signals.py` | streets layer, `.cache/osm/` | `signals.json` |

`--strict` stops before writing anything if a chunk is incomplete, a layer was made
from other inputs, or the cover or young woods are out of date; it says which step to
run again. The other files of an area (`lines.json`, `metro.json`, `buses.json`,
`footfall.png`, `lamps.bin.gz`, `bikes.json`, `districts.json`, `landmarks/`) don't
depend on these steps: rebuild one only if its own script changed
(`git diff --stat <commit in index.json's "pipeline">..main -- pipeline/`).

**In parallel:** the three areas keep separate layers and outputs, but share
`.cache/osm`, `.cache/ipr/parsed` and `.cache/dtm`, and each step already uses the
cores (`--jobs`), so run the areas one after another. Within an area the order above
is required; only `build_signals.py` may run beside the steps after `build_tiles.py`.

OSM chunk builds and IPR sheet processing submit at most two futures per worker
(`2 * --jobs`), including completed results waiting for the caller. OSM chunks
are reported as they finish; IPR sheets retain input order. Both refill the queue
as results are consumed, cancel queued work on failure or early close, and wait
for running workers to finish before closing the pool. This limits retained
futures, not total memory: a single chunk or sheet can still be large.

## Trying IPR's LiDAR terrain

Use a worktree with its own map output and about 8 GB free for the download and
import. From `pipeline/`:

    temp=$(mktemp -d)
    curl --fail --location --output "$temp/DTM.zip.part" \
      https://www.arcgis.com/sharing/rest/content/items/97d2c9c11aa9478cb21b469b8a4f820e/data && \
      mv "$temp/DTM.zip.part" "$temp/DTM.zip"
    uv run --with 'tifffile==2026.10.15' --with 'imagecodecs==2026.10.10' ipr_lidar.py "$temp/DTM.zip"
    uv run ipr_terrain.py ujezd --ipr-lidar .cache/ipr_lidar/2023

The importer checks the archive's SHA-256 and its GeoTIFF against the supplied
world file before publishing a memory-mapped cache. Its two files and the build
option are tracked by `--resume` and strict assembly. The terrain build reads
the cache without the TIFF packages. Use `--output` on the importer to create
another cache directory.

This switch samples IPR's 1 m bare-earth elevations in Bpv onto the existing
terrain lattice before the street survey, water and bridges are applied. CityGML
supplies the samples where the raster has no coverage. Builds without the switch
use the existing CityGML terrain source, and `--dmr5g` is a separate experiment.
`--ipr-lidar` also checks the survey against the scan (`--no-survey-scan` not to);
`--survey-scan` does only that, keeping the existing ground. Neither is on unless the
command asks: a cache in `pipeline/.cache/ipr_lidar/2023` changes no build by itself,
and a build that asks for a missing or broken one stops.
The map index records the raster's source and archive checksum when it is used.
Credit IPR Praha under CC BY for maps built with the raster.
[IPR catalogue and licence](https://www.arcgis.com/sharing/rest/content/items/97d2c9c11aa9478cb21b469b8a4f820e/info/metadata/metadata.xml?format=default&output=html).

## How long

Quiet machine, from the README and the terrain skill (not measured again tonight):
`praha` with buildings and terrain about 11 minutes with warm caches before the
survey heights came, `ipr_terrain.py praha` alone about 16 minutes now; `centrum`
under half a minute, `ujezd` seconds. These timings predate the per-layer
processing fingerprints and IPR stage resume.

Tonight, in a worktree on APFS clones (so every cache missed) with the machine at a
load of 150–200 from fifteen other sessions: `build_tiles.py ujezd --jobs 2
--no-assemble` took 1,632 s, 751 s of it cutting the area out of the country extract.
That says how badly a busy machine and cold caches hurt, not what the rebuild costs.
`scripts/check-map-rebuild.mjs` on `praha` took 1 min 50 s under the same load.

Measured on 15 October 2026 in the main checkout, machine at a load of about 8, warm
caches, every chunk worked out again after code changes: `build_tiles.py praha` 49 min
(2,930 s in the workers), then `ipr_buildings.py` 84 s, `ipr_terrain.py` 151 s,
`ground_cover.py build` 60 s (278 of 7,330 tiles worked out), `young_woods.py build`
93 s, `layers.py --strict` 52 s, `tree_sizes.py build` 471 s, `layers.py --strict` again
51 s, `build_signals.py` 7 s: about 1 h 10 min for `praha`. `centrum` took 2.5 min
(`build_tiles.py` 107 s of it), `ujezd` 35 s; `check-map-rebuild.mjs` 10 s for all three.

Measured on 18–19 October 2026, main checkout, the machine at a load of 10–50 from
other work, every chunk worked out again: `build_tiles.py praha` 60 min,
`ipr_buildings.py` 8 min, `ipr_terrain.py` 6 min, `ground_cover.py build` 62 min (the
sampling's cache keys had changed), `young_woods.py build` 8 min, `layers.py` 1 min,
`tree_sizes.py build` 41 min, `layers.py --strict` 1 min: about 3 h 10 min for `praha`.

Measured on 5 November 2026, main checkout, the machine at a load of about 3, every
chunk worked out again (a pipeline change and the survey reach recomputed):
`build_tiles.py praha` 64 min, `ipr_buildings.py` 4 min, `ipr_terrain.py` 4 min,
`ground_cover.py build` 17 min (5,234 of 7,323 tiles worked out), `young_woods.py build`
2 min, `layers.py` 1 min, `tree_sizes.py build` 9 min, `layers.py --strict` 1 min: about
1 h 45 min for `praha`; `centrum` 6 min, `ujezd` 2 min, the lamps 1.5 min, so 1 h 53 min
for everything.

The long steps (`build_tiles.py`, `ground_cover.py`, `young_woods.py`, `tree_sizes.py`)
end their progress lines with the time left and when they should be done. Since 7 December
2026 `build_tiles.py` builds the heaviest chunks first, by the size of each chunk's OSM
data from the last build, so the run ends on quick chunks rather than on the centre's
with the other workers idle, and it works out the time left from the share of that data
done. (Before, the chunks went column by column, from the light edge to the dense
middle, and the time left ran low for the first half: on 5 November it said 11:42 at the
start and 12:42 halfway, and the step finished at 12:21.) A first build has no sizes yet
and goes column by column, with the time left counted in chunks.

On 6 December 2026, on a quiet machine, `build_tiles.py`'s chunk 10,4 (Jižní Město, the
heaviest housing estate) took 61 s. Until then about 10 minutes more went to checking its
857 surveyed streets for gaps in the survey's surface, each against the whole chunk's
surface; `osm_area._Cells` now cuts that surface into 100 m squares once, which takes 3 s.
When IPR's server doesn't answer a request for the list of the technical map's packages
within 30 s, the build goes on with the packages it has (it used to wait 5 minutes).

On 7 December 2026 two more of a chunk's steps stopped working on all of the chunk at
once: the openings cut into the survey's walls and fences widen the streets only where
those lines run (`dtm_walls._widened_near`), and the gardens join the mapped barriers
block by block and cut the mapped land to the houses' surroundings before joining it.
Chunks 7,6, 9,6 and 10,8, each built with the old and the new code in turn on a busy
machine (a load of 6–7), took 367 s together instead of 474 s; on 7,6 the gardens took
5–10 s instead of 15–18 s and the ground layer 8–15 s instead of 20–23 s. The walls
and fences move by up to 1.4 cm in a few tiles a chunk, and a few gardens by up to the
15 cm their outlines are straightened by. The rest of a heavy chunk's time is spread
over many steps of a few seconds each (`osm_area.extract`'s timings in the progress
lines name them).

## Checking the result

    node scripts/check-data-format.mjs public/data
    node scripts/check-map-rebuild.mjs public/data pipeline/.cache/previous-map-<date>

The second compares each area with the copy kept above (format, grid, tile count,
sizes by kind of file, every tile readable, other files present, streets joined
across tile edges on a sample) and exits 1 with the list of what is wrong. Its
tolerances are options (`--size-tolerance`, `--count-tolerance`, `--shrunk`,
`--new-breaks`); a change that really makes tiles a third bigger needs the tolerance
raised on purpose.

## Waiting for the next rebuild

Code that guesses what an older map doesn't say, to be removed once every map the game
accepts says it.

**Stop shelters** (added 13 November 2026). The pipeline marks a building that OSM
tags `amenity=shelter` (`shelter_type` `public_transport` or none) with `"shelter": 1`
(`pipeline/osm_area.py`), and the game draws it as a glass-roofed shelter
(`src/map/stopShelters.ts`). Maps built before that have no mark, so the game guesses:
a small, narrow building under 4 m with its long side along a tram track within 9 m.
That guess is right everywhere by the tracks (32 of 32 against OSM's tags), but it
leaves bus-stop shelters as little houses. It also falls back to the guess in any tile
of a new map that happens to have no shelter, which does no harm but isn't clean.

1. Rebuild the map with the pipeline change in it, then check that shelters came
   through: tiles with buildings carrying `shelter`, and on the beta the bus stops with
   shelters (not only the tram stops) showing them.
2. Upload it for production (`scripts/upload-data.sh`), as in the deploy skill.
3. In one commit: set `deploy/data-oldest` to that map, and in
   `src/map/stopShelters.ts` remove the guess (`KINDS`, `HEIGHT`, `DEPTH`, `LENGTH`,
   `NARROW`, the tracks-only filter, the `marked` parameter and the `marked` check in
   `roofs` in `src/tileWorker.ts`) and the comment about older maps. What stays:
   a building with `shelter` is a shelter, and the tracks and streets only tell which
   side is its back. Check that `node scripts/check-data-versions.mjs` passes, and
   update the handbook's "Stop shelters" note.
4. Release it.

If the code has to change in between, while older maps are still accepted, add a flag
to the map's index saying it marks shelters and decide by that instead of by the tile.

## So a running game never sees a half-built map

The pipeline writes into `public/data` of its own checkout (`OUT` in
`pipeline/osm_area.py`); there is no option for another folder yet. With
`--no-assemble` the tile JSON and the index change only in the last step, but the
`.bin.gz` files change as the IPR steps run, so for a while new heights sit under old
tiles. Two ways round it:

1. Stop the dev servers (or don't play) from `ipr_buildings.py` to the check, and
   reload afterwards. Simple, and what tonight's rebuild should do.
2. Not built yet: an environment variable for `OUT`, so the steps write into a clone
   (`pipeline/.cache/next-map/`) while using the main caches, and two renames swap it
   in after the check. It is one line in `osm_area.py`; note that the parking layer's
   key includes the path of `<area>_parking.json`, so that layer is redone once.

## Going back

    for a in praha centrum ujezd; do
      mv public/data/${a}_now pipeline/.cache/broken-map-${a}
      cp -cpR pipeline/.cache/previous-map-<date>/${a}_now public/data/
      trash pipeline/.cache/layers/$a && cp -cpR pipeline/.cache/previous-map-<date>/layers/$a pipeline/.cache/layers/
    done
    node scripts/check-data-format.mjs public/data

Restore the layers together with the map: the layers' records name the binary files'
hashes, and a map with other layers fails `--strict` on the next build. The copied
layers count as made from other inputs where a record holds a file's times, so the
next rebuild works those out again. For `previous-map-2026-10-05` this brings back
`praha` only. Production is not touched by any of this (it reads the uploaded
version in `deploy/data-version`; see the deploy skill).
