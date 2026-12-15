---
read_when: Changing inferred benches, bins or courtyard planters, OSM's mapped street furniture, their tile-worker placement, collision or rendering.
---

# Park and courtyard furniture

The game adds sparse wooden benches and green bins beside mapped paths in parks
and gardens, and small stone planters in mapped courtyards. These are plausible
scenery inferred from land use, not a survey of actual furniture. Unmapped gaps,
forests, sports areas, parking and paved squares remain empty of these objects.

`src/map/furniture.ts` generates them once in the land tile worker, after trees.
Every candidate comes from a 14 m map-fixed lattice with its own seeded jitter.
Park/garden candidates have a 45% acceptance chance and need a nearby real
ground-level footway, path or pedestrian route; 22% are bins. Benches are moved to
1.9–2.2 m beyond the mapped path edge, facing the path; bins use a 1.7–2 m setback.
Projected points must stay in the middle 64% of their original lattice cell to
preserve spacing. Half-metre raster cells check the resulting footprint. Courtyards have
a 25% chance and receive only planters, including closed courtyards. All these
chances precede clearance rejection, so actual density is substantially lower.

The padded footprint must remain entirely on its supported surface. Road polygons
and mapped walk lines, all building footprints and landmarks, water, bridge/tunnel
structure outlines, fences, walls, passages, tree crowns and surveyed lamps exclude
placement. Building margins also keep scenery away from unrecorded doors. No point
sampled under the footprint may differ from its centre height by more than 16 cm.
Missing terrain or an unavailable lamp survey disables furniture. The survey fetch
has a three-second deadline and an abort signal; its cached outcome stays unchanged
for every tile in the world, even if a response arrives late. It cannot hold up map
loading indefinitely. Older maps without courtyard/park/path evidence receive no
invented substitutes.

Every square surface, including `square` for paving slabs, excludes furniture even
when it overlaps a park. Grass inside a named square depends on corrected surface
data: the pipeline must trim the general place outline around explicit green and
water, as in surface commit `5efe19e`. The furniture reader cannot distinguish those
outlines from explicit slab paving in the shared `square` field.

Candidates stay 12 m inside their tile, avoiding duplicate placements and overlaps
with tree crowns across seams without consulting neighbouring tiles. This leaves a
visible strip without inferred furniture at tile edges; it is a conservative tradeoff
until the pipeline supplies a stable halo of blockers. Placement is deterministic for
the same tile geometry, tree instances and map projection, regardless of load order.
It is not expected to stay identical across map rebuilds or a different area's origin.

The overhead benches, bins and planters use 108, 36 and 84 triangles. At pedestrian
height the bench has a scooped seat on tapered castings. The bin has nineteen
timber staves and a recessed liner. Individual sprays of leaves rise from the planter. Each kind uses one
draw per populated tile. The survey's standing hydrants and phone boxes are left out: the
standing model looked American, and Prague's hydrants are mostly underground (their
covers are drawn with the street's ironwork); nearly all its phone boxes were removed in
the early 2020s. The kinds have names (`KIND` in `src/map/furniture.ts`). Switching cameras reuses the instance placements. The models are built on first use and shared across tiles. Timber, stone and foliage share a surface atlas, and printed signs and book spines share a second atlas.
The atlas is 1024 px. Its timber is a photo of a planed, oiled slat and its stone is a photo of exposed-aggregate concrete,
both made grey so the slats' and castings' own colours tint them. A normal map from the same photos
(`public/furniture-normal.webp`) gives the stone its pits and the wood a faint grain.
The flat-painted parts carry a photographed surface too, projected onto the model without
texture coordinates (`src/triplanar.ts`): cabinets, machines, bollards and castings worn
powder coat with chips and the ghosts of torn-off stickers (`public/painted-steel.webp`), the
recycling bells and containers scuffed, scratched plastic (`public/plastic-scuffs.webp`).
It moves with a knocked piece. The containers' colours are a little sun-faded.

For another engine, run `node assets/furniture/export.mjs /tmp/park-furniture`
with ImageMagick 7. The bench, bin and tree grate each have a standalone GLB with
the surface atlas embedded and the pavement at Y = 0. The game places the same
geometry 4 cm below the pavement using the tile’s instance transform.

The worker stamps the solid footprints into the existing collision grid before
parking. `&nofurniture` disables generation and collision for baseline comparisons;
hiding meshes only measures rendering cost.

Bins, the 1100 l containers, benches, poster cases, glass bells, bike stands, parking
machines and street cabinets can be knocked loose (`KNOCKABLE`, plan 040). For those the worker also notes which grid cells only they
made solid (`looseCells`, cell → what it was and which pieces). On the main thread
`src/looseFurniture.ts` keeps each standing one as a rotated box. A car closing on one
faster than its kind's `tough` frees its cells and throws it, and from then on it's a
rigid box: it tumbles on its eight corners against the ground, bounces off walls, and
sleeps once it's still. It's drawn by rewriting its own instance matrix in the tile's
mesh, so both cameras show it, and it's back in place when its tile loads again. Each
kind has its mass, how hard it's fixed down, its crash sound by material, whether it
rolls on castors and what it spills (`MAKES`); the spill is thrown by `Debris.spill`.
Once loose, a moving piece is tested against the cars near it (`LooseWorld.cars`; a
traffic car counts as immovable) and once a frame against the other pieces. main.ts
puts every loose piece in the obstacle hash as kind `piece` (`looseFurniture.each`):
traffic passes it like a parked car, walkers and officers step round it, and trams
ignore it and shove it aside (`sweep`). Traffic cars shove what they touch (`brush`).
Someone on foot shoves loose pieces and knocks over the kinds with a `kick` speed
(`kick`). The rest of the furniture is static. `scenarios/furniture-knock.ts` and
`scenarios/furniture-aftermath.ts` check it.

Sign posts go over like the lamp posts (`src/signFalls.ts`). The worker writes a traffic
sign's or direction plate's post into the grid under its own owner number in `looseCells`
(`POST_OWNER` and its index in the tile's `signPosts`), and gives each part of the merged
sign mesh its range of vertices (`mergedArrays`: `ranges`, `postParts`). Each post is a
`Post` in `src/posts.ts` with a `reach` of 0.5 m, where the grid stops a car. Knocked
over, it frees its cells (`looseFurniture.release`) and its part of the mesh becomes a
loose body (`looseFurniture.launch`: a box round its vertices, thrown by the blow), whose
pose moves those vertices in the mesh each frame it moves. A gantry's posts stay fixed. A
stop's sign (`src/stopSign.ts`) is a post while it's shown, and knocked over, a body
that moves the whole sign (its matrix). A lamp post (`src/lamps.ts`) is a body the
height of its pole, and the lamp is drawn where it has moved it (`Post.moved`); a tram
wire's pole (`src/wires.ts`) is the same, a 400 kg body whose own mesh follows it, its
span wire gone (`Post.loose` names its body, dropped with the tile). A café's
chalkboard is drawn in its wall's close-up mesh (`map/streetFacade.ts`, `boards`: its
foot and its runs of vertices), and is a light post only while that mesh is shown.
`scenarios/sign-knock.ts` checks all three.

Young and small trees snap the same way (`src/treeFalls.ts`). The worker's `stampTrunks`
picks them (`SNAPS`, `YOUNG`, `SMALL_CONIFER`), notes their trunk cells in `looseCells` as
`TREE_OWNER` and the tree's index, and lists them in `breakableTrees` with the ground,
how hard they are to snap and the reach of their cells. Snapped, a tree's cells are
freed and its instance matrix in the tile's trees is turned about its foot as it falls;
`TreePool.refresh` copies the tile's trees into their pages again (from above, or sorted
again into street trees and far crowns close up). Shrubs are flattened rather than felled
(the last number in `breakableTrees`). `scenarios/tree-snap.ts` checks it.

A stop shelter's glass (`src/shelterGlass.ts`) is the shelter's outline in the grid. The
main thread finds each tile's shelters as the roofs job does (`shelterOf`), and a car
closing on one faster than 3 m/s frees the outline's cells, except round the posts and
the light box, and throws its crumbs (`Debris.spill('glass')`).
`scenarios/shelter-glass.ts` checks it.

## Mapped street furniture

Along the streets the furniture is OpenStreetMap's, where it stands on the map:
litter bins, benches, bike stands, pay-and-display machines, bollards, post boxes,
recycling containers, street cabinets, advertising columns, poster cases, drinking
fountains and Stolpersteine, roadside billboards, dog-bag dispensers and book exchanges in old phone booths (`pipeline/build_street_furniture.py` → `street-furniture.json`,
about 65,000 items in `praha`; `src/mappedFurniture.ts`). Inferred park benches and bins
within 12 m of a mapped one of the same kind are left out. Stolpersteine lie flat and
stop nobody (`FLAT_FURNITURE`). A bike stand of `capacity` n becomes a row of
n/2 inverted Us; a collection point one container per kind it takes, in Prague's
colours (green and white glass bells, blue paper, yellow plastic, orange cartons, grey
metal); a mapped row of bollards one every 1.6 m. The pipeline turns each item square to
the nearest mapped way, its local +z towards it. The world requests the file once at startup for both furniture and wall plaques,
with a ten-second deadline. It hands each tile the items whose points are in
it; the land worker leaves out those inside a building or on the game's carriageway
(`mappedSpots`, `src/map/furniture.ts`). A post box mapped within 1.2 m of a building
hangs on its wall instead of standing on a post. They share the furniture kinds'
instancing, collision and overhead blocks; the models are in `src/furnitureModels.ts`.
From the street the plainer ones carry their print as flat coloured shapes on the model
(`card`, `printLines`, `letterP`, as the containers' labels are): a parking machine has
its blue head, display, card reader, keys, coin slot, instructions and tariff, under a P
sign that reads from both sides; a post box its blue plate with a post horn and the card
of collection times; a street cabinet the yellow warning triangle, its owner's plate and
the remains of a taped notice. The lines of small print are bars, not words.
Without the file a map has only the inferred furniture.

### Playgrounds

The game places equipment where OpenStreetMap records individual swings, spring
riders, slides and sandpits. The timber swing has a rubber seat, the slide has a
stainless chute, and the spring riders include a blue boat at Vrchlického sady where
the map specifies a ship. The other horses share their geometry and vary in paint.

The furniture builder accepts points, line axes and equipment outlines. Duplicate
area and way records collapse to one item. A sandpit fitted to an outline carries
its width and depth into the tile; its timber rim follows gentle slopes. You can
walk across the sand and through the gaps between a swing’s seat and supports.
Roads, buildings, water and steep ground can exclude a mapped item. A playground
area without equipment records keeps its surface.

### Parcel lockers and textile collection bins

Zásilkovna Z-BOXes and AlzaBoxes use their own cabinet shapes, door patterns, controls
and Czech lettering. Their positions come from street-level OSM parcel-locker nodes
identified by brand. Next to a building, the long side follows the wall and the doors
face out. Placement checks the width of the bank and the approach to its doors.
The two models share a printed texture in the street view.

A clothes collection point (`recycling_type=container`, `recycling:clothes=yes`) gets
a graphite steel bin with a pivoting hopper and an *Oděvy a obuv* label. Its
operator-neutral body follows the district practice described by [Praha 7](https://www.praha7.cz/temata/odpad/kontejnery-na-textil/). At mixed collection
points it stands at the end of the row. The positions of the other bins stay the same.
Rebuild the street-furniture file to add locker and textile-bin records to an older map.

### Public seating, shop displays and markets

Black folding chairs and round tables stand in small groups on Mariánské náměstí,
in the Klementinum courtyard and beside Galerie Rudolfinum. These locations come
from the city's public seating programme. The arrangements and readers are authored
for the game and checked against the mapped paths and obstacles. [Prague Tables & Chairs](https://iprpraha.cz/domains/iprpraha.cz/project/118/prague-tables-chairs)

In daylight between 08:00 and 18:00 a mapped florist can put three zinc buckets of
cut flowers beside its entrance. Greengrocers put out slatted crates of apples and
pears with handwritten price cards. The detailed shopfront checks the door approach,
terrain and an additional 1.5 m of paved sidewalk. Stock and trading hours are
illustrative. To distinguish greengrocers in an existing shop file, run
`uv run build_shops.py praha --refresh-displays` from `pipeline/`.

On Saturdays in season, stalls sell bread, produce and flowers on the lower Náplavka
quay and on the plaza at Kulaťák. Their layouts are authored around the available
aisles. A counter and its rear tent feet occupy ground cells only while the pitch
is in use. Visiting after 14:00 or on a different weekday leaves the promenade clear.
The seasonal windows and weekly hours follow the organisers' programmes.
[Náplavka](https://www.farmarsketrziste.cz/trh/naplavka) · [Kulaťák](https://www.trhynakulataku.cz/seznam-farmaru-kulatak/)

### Trafiky

The freestanding newsstand has a raised metal hatch, a counter with a till and folded
dailies, an outdoor magazine rack and a service door at the back. The Czech newspapers
and magazine covers are fictional. Their artwork is packed into one 512 × 512 texture
by `assets/furniture/newsstand.py`, using the original street-poster illustrations.
Close-up models share the geometry and texture.
At normal overhead zoom only the shell, roof, hatch and sill are drawn.

The furniture builder records newsagents and kiosks identified as news or tobacco
retailers. When a tile loads, the game checks each candidate against its buildings,
carriageways, tracks, paths and other street furniture. An open site uses the standard
booth. Where a small rectangular shop would otherwise get a generic extruded building,
the kiosk follows its footprint and faces the pavement. Shops in larger buildings keep
their existing façades. A map built before this addition can pick up the candidates by
rerunning `pipeline/build_street_furniture.py` for its area.

### Public clocks and ticket machines

Outdoor analogue clocks mapped on poles carry two, three or four dials. The pale-blue
three-sided head is modeled after Prague’s *pulkrabky*. Where a pole clock’s face count
is missing, it gets three. All sides show the game’s time, including after a time jump.
Each head shares its geometry across the city. Once per game minute only the vertices
of the hour and minute hands need updating. At night the dial uses the same emissive
atlas as the citylights. [Prague public clocks (THMP)](https://thmp.cz/aktuality/praha-zavadi-chytre-verejne-hodiny-aktualne-jich-v-ulicich-metropole-testuje-nekolik-desitek/)

Street-level machines selling public transport tickets have a yellow push-button case or
an ochre touchscreen case. A mapped card-payment option selects the touchscreen as a
visual approximation. The builder filters indoor, underground and off-level points.
Only a machine that passes placement checks can sell a ticket. Stand in front of it and
use the usual PID fare controls. The game uses its existing ticket prices and validity.
[PID ticket machine types](https://pid.cz/en/tickets-and-fare/how-to-buy-ticket/)

### Posters and roadside signs

The six fictional Czech campaigns have separate portrait and landscape artwork. A
pavement citylight carries a different print on each face. The cast-iron columns have
two courses of pasted sheets, and the lightboxes built into tram and bus shelters have
backlit posters on both sides. The cases use an emissive texture, so their faces stay
readable after dark without adding lights to the scene. The printed sheets share one
atlas. All the shelters in one tile draw their prints together.

The illustrations in `public/street-prints.webp` were generated with ImageGen as a
six-panel sheet of film noir portraiture, a jazz trumpet, market pears, a bakery roll,
cut glass and a T3 tram on a Prague bridge. The Czech type was set separately.
Prague’s municipal advertising guidelines give a typical citylight print as 118.5 × 175 cm.
[City guidelines (PDF)](https://praha.eu/documents/d/praha/Zasady_zabezpecovani_propagace_na_reklamnich_plochach_mestskeho_mobiliare_2014472#page=1)

Freestanding OSM billboards get a five-metre board on a steel mast. Its face follows
the mapped bearing or way, or angles towards approaching traffic when neither is
available. A board tagged with two faces has a second print. On single-faced boards
the steel ribs show at the back. Boards mapped as lit have projecting floodlamps. At dusk
two pools of light appear on each printed face. The land worker checks the span against roads and
buildings and stamps the concrete foot into the collision grid. Existing map files
get the new artwork on their cases, columns and shelters. Rebuild the street-furniture
file to pick up billboard locations, `vending=excrement_bags`, and
`amenity=public_bookcase` with `public_bookcase:type=phone_box`.

A surveyed tree standing in paving (no mapped green under it, and a road within 7 m or a
paved square round it) gets a cast-iron grate round its foot (`treeGrates`), tilted
to the pavement’s slope. The close model fits two slotted iron castings and a recessed
soil patch inside the original square.

The traffic signs, including the one-way streets', are `docs/traffic-signs.md`.

Run `node scripts/check-furniture.mjs` for deterministic placement, seams, clearance,
slopes and density. With Vite running, `node scripts/check-furniture-browser.mjs
http://localhost:5203/` exercises real raster exclusions, land-worker transfer,
collision, shared models and instance disposal in Chrome. The usual typecheck/build
remain applicable. The camera and map
provenance of the initial visual check are in the local working records (`docs/evidence/`).
