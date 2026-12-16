# Implementation plans

| Plan | Scope | Status |
| --- | --- | --- |
| [001: Transition to TypeScript](001-transition-to-typescript.md) | Browser `src/`, entry page, compiler gate, documentation | DONE (local) |
| [002: Money](002-money.md) | 10 000 Kč wallet, paid taxis, PID tickets, an inspector who chases you, shared bikes, HUD | DONE |
| [003: Cloudflare deploy](003-cloudflare-deploy.md) | App as a Worker with static assets, map data in R2, mbxp kept alongside | DONE (streetsofprague.com main; beta on mbxp) |
| [004: Missions and factions](004-missions-and-factions.md) | Mission engine and odd jobs, factions with reputation and turf, story missions; several questions still open | PHASE 1 AND THE BOOKS OF PHASE 2 IN MAIN (3 November, with four more jobs and a pistol that never hits people); the other assumed answers still to confirm |
| [005: Roofs and colours from the photo mesh](005-roofs-and-colours-from-the-photo-mesh.md) | Real wall and roof colours and roof materials measured from IPR's photo mesh, mansards with windows, detected roof windows, dormers and chimneys | MOSTLY DONE (in main: `mesh_colours.py`, `roof_details.py`; measured for the whole city on 1 October; wall coverage about 42 %, neighbour-borrowed wall colours, bay-aligned mansards and chimneys, styles by building age and roof clutter merged on 6 October; roof windows re-detected on 7 October with about a third of finds still false; shaded walls stay borrowed) |
| [006: Firefighters](006-firefighters.md) | Fire engines called to burning cars, crews putting out wrecks, blue lights and sirens, traffic giving way, the player's water cannon, a firefighter job | PHASES 1–3 DONE (the job is built on branch `night-missions`, unmerged) |
| [013: Fill the beige ground](013-fill-the-beige-ground.md) | Squares' surfaces from OSM, an asphalt-grey pavement palette, and DTM courtyards and green | PHASES 0–3 DONE (main and shared local tiles; photo classification is plan 014) |
| [014: Identify courtyard surfaces](014-classify-courtyard-surfaces.md) | Deferred photo classification within DTM courtyard outlines | DONE in main (courtyards classified with the plain ground; the material model is open) |
| [018: Simplify paths and pavements](018-simplify-paths-and-pavements.md) | Remove duplicate walking ribbons while preserving real paths and contrasting surfaces; shape tidying and surveyed pavements later | MERGED: phases 0–4 (phases 0–2 live; 3–4 merged on 7 October) |
| [019: Move the crowd into a worker](019-move-the-crowd-into-a-worker.md) | Pedestrians walk in a worker of their own; the main thread keeps the roster, collisions and drawing, and scenarios run the same code inline | SHELVED (built on `worktree-crowd-worker`; no gain on the M5 or the Pixel 5) |
| [020: iOS and Android apps](020-ios-and-android-apps.md) | The website's build wrapped with Capacitor for iPhone, folding iPhone, iPad and Android: sound that survives the silent switch, the map streamed with an optional download for offline play, the game and map updating without a store release, frame rate above 60 where allowed | PHASES 1–3 AND ANDROID (6) BUILT on branch `ios-app` (21 commits, unmerged; the result is recorded in the plan on that branch); real-device checks, phases 4, 5, 7 and 8 open |
| [021: Countryside generated in the browser](021-countryside-generated-in-the-browser.md) | Past the edge of the built map, tiles the browser makes itself from OpenStreetMap vector tiles: roads, land, buildings, later hills; joined to the built map without a step in the road | IN PROGRESS: step 1, the prototype (`?countryside`), is in main; steps 2–4 (the join, behaviour past the edge, hills) are in main too, all behind the flag; step 5 (bridges and tunnels) and the credits in the game open |
| [024: The game on play.streetsofprague.com](024-game-on-play-subdomain.md) | The game and its `/api` move to `play.streetsofprague.com`, the homepage in `site/` takes the root as a second Worker, saved games and settings follow the player, old links to the game keep working | DONE (live since 8 October 2026, v0.5.5: the root redirects to `play.`, no handover of saves, homepage offline) |
| [023: Seasons](023-seasons.md) | A fixed game date; seasonal trees, ground, fields, hedges, light, weather and birds; season choices on the start screen | STEPS 1–4 IN MAIN AND LIVE IN v0.5.2 (ground cost unresolved) |
| [037: Cars that mirror the street](037-cars-that-mirror-the-street.md) | Car paint and glass reflect a scene: a reflection shader for every tier, a band of surroundings from Codex-made street panoramas by kind of area, and a reflection probe of the real street on Ultra | DONE (27 October 2026) |
| [038: Bus timetables](038-bus-timetables.md) | Scheduled departures by platform, then a scheduled spawning pilot on line 227 | DEPARTURE BOARD BUILT LOCALLY |
| [039: Street detail in first person](039-street-detail-in-first-person.md) | Small objects at eye level from comparing first-person frames with street panoramas: kerbside furniture, wall attachments, paving, street life; phone boxes removed; tiers for each | PROPOSED |
| [040: Knockable furniture, own physics](040-knockable-furniture-own-physics.md) | Bins, containers, benches, poster cases, glass bells, bike stands, parking machines and cabinets come loose when hit and tumble as rigid boxes in a small simulation of our own; sounds by material, bins and bells spill; pieces hit cars and each other, traffic and people go round them, kicked on foot | BUILT, merged (also signs, chalkboards, small trees, shrubs, bollards, post boxes, planters, shelter glass; lamps and signs fall as loose bodies; swinging lids open) |
| [041: Knockable furniture with Rapier](041-knockable-furniture-rapier.md) | The same with the Rapier physics engine: a patch of static world built round moving pieces, cars as kinematic proxies, pieces that stack and hit each other | NOT NEEDED FOR NOW (040 was built instead) |
| [042: Praha je malá](042-praha-je-mala.md) | Story campaign, faction arcs, encounters and repeatable work | PLAYABLE LOCALLY · 28 chapters, three branches, encounters and repeatable jobs |
| [043: Mission gameplay](043-mission-gameplay.md) | Distinct driving challenges, beginning with Accidental Extra | IN PROGRESS |
| [044: Prague as a playground](044-city-play.md) | City interactions, standalone towing and story ideas | IN PROGRESS |

### Overnight status, 3 October 2026

Plan 018's surface implementation and review fixes (`5efe19e`, `6711199`) passed
focused regressions and matched views. The combined private `centrum` validation
(`187f410`) passed strict assembly for 234 tiles, preserved route and parking inputs,
and checked player movement and furniture placement. This does not activate shared
tiles or complete the deferred shape tidying and DTM pavement phases.

Seasons step 3 (`243aa86`) has full-year CPU checks and 48 matched WebGL/WebGPU
images; its ground-cost comparison remains inconclusive. Step 4 (`6d05bc0`) passed
Prague-date, midnight, URL, save and English/Czech checks, plus desktop and 390 px
menu checks. Bird gains (`2ac779d`) passed full-year, offline and muted runtime
checks. The tree-pool check owed from step 2 and physical-phone validation remain
open; later seasonal features remain deferred in the plan.

These reports describe accepted local work, including the isolated integration
checkout. The accepted source is merged into main and released as v0.5.2 (3 October 2026). Source-map pilots held
for further review remain outside these completion claims. The seasons plan is 023;
the play. subdomain plan was renumbered 024 to avoid the clash.

Plans 001–006 were indexed from `c6b5350`. Check the working tree and each plan's
starting revision before implementation; preserve unrelated changes.

## Further performance work, 25 October 2026

Plans 032–036 cover the five source-review findings at
`546620e027330e2d2f08ebcbaf1f0e3c6c68e8be`. All five were implemented on main on
25–26 October 2026, in this order, each measured against the commit before it (see
each plan's Result and `docs/performance-log.md`). Each removes the work it targeted;
none produced a whole-frame difference this machine could tell from noise.

| Order | Plan | Priority | Effort including checks | Status |
| --- | --- | --- | --- | --- |
| 1 | [032: Reuse parked-car ground samples and transforms](032-cache-parked-car-transforms.md) | P1 | One to two days | DONE (36b50fc): CarPool.render 0.82 → 0.47 ms a frame on the drive; whole frames inconclusive |
| 2 | [033: Update traffic-light buffers when their display changes](033-update-signals-on-change.md) | P2 | Several hours to one day | DONE (53a50d8): Signals.update halved, 3–4 fewer uploads a frame with lights in view; whole frames in the noise |
| 3 | [034: Prepare traffic lane geometry on demand](034-prepare-traffic-lanes-on-demand.md) | P2 | One day | DONE (9fee5cf): Traffic.update 1.32 → 1.14 ms a frame on the drive; traces identical; whole frames in the noise |
| 4 | [035: Reuse tile selections without delaying streaming](035-reuse-tile-selection.md) | P2 | One to two days | DONE (819c3d6): TileWorld.update 0.070 → 0.022 ms standing, 0.100 → 0.088 ms driving; whole frames in the noise |
| 5 | [036: Skip physics steps while game time is paused](036-skip-paused-physics.md) | P2 | Several hours to one day | DONE (aa6e2be): no simulation behind a modal (≈1 ms a frame saved while paused) |

There are no technical dependencies between these plans. The order tests parked-car
CPU savings and the smaller demonstrated signal-buffer waste first. Implement and
measure each against its immediately preceding baseline; do not add independent
speedups together. Plans 032/035 share `tiles.ts`, and 032/036 share `main.ts`, so
reconcile those edits. The plans do not authorize subagents, branch changes, pushes,
deployment, map rebuilding or visual-quality reductions.

Each plan specifies current-code excerpts, scope, steps, existing and proposed
checks, done criteria and stop conditions. An inconclusive timing comparison must
be reported as such even when operation counts improve. Plan 036 targets paused
CPU work, not normal-play FPS. Run focused checks for each implementation; a full
scenario suite or build is not claimed by this planning pass.

Considered but excluded from this new set:

- Signal/graph retirement already exists (`Signals.forget` is called from
  `world.onForget`); there is no confirmed signal-retention leak to fix here.
- Plan 017 already covers simpler tree shadows/crowns on phones; retain that plan
  rather than duplicating it. Plan 032 develops the previously deferred parked-car
  transform idea and does not replace completed per-instance paint work (015).
- The crowd-worker experiment (019) showed no gain; incremental resting-car
  collisions (012 B) still need convincing timing evidence. Neither is enabled or
  relaunched by these plans.
- Persistent car slots, broad pooling, movement-quantized tile caching, on-demand
  rendering and offline map-generation/server performance remain outside scope.

## Fewer objects and draw calls

Planned on 1 October 2026 at `1b5756cdf775c7fbde3e5522fb57de5658664bcf` from reading
the code, after plans 007–012 showed no general frame-rate gain. Buildings and ground
have few triangles; the aim here is fewer objects and draw calls, since the main
thread limits the frame on WebGPU. Each plan starts with a counting step and a stop
condition to establish how much of the frame the proposed change affects.

| Plan | Scope | Priority | Estimated effort | Status |
| --- | --- | --- | --- | --- |
| [015: Paint cars per instance](015-paint-cars-per-instance.md) | One retained mesh per car type, with the paint as a per-instance colour | P1 | One to two days | DONE (local; draw reduction verified, timing benefit provisional) |
| [016: Draw only nearby tiles](016-draw-only-nearby-tiles.md) | Keep collisions, graphs and parking out to 300 m; make a tile's meshes only near the view | P1 | Three to five days | DONE, merged into main on 5 October 2026 (not deployed; steady-state gain 1–3 %, the gain is in tile arrival work; re-fitted to main's furniture, guard rails, countryside tiles and parking, not measured again) |
| [017: Cheaper trees on phones](017-cheaper-trees-on-phones.md) | Measure whether a Pixel 5 is limited by tree vertices; then a simpler shadow crown, a simpler crown on low tiers, or smaller pages | P3 | Half a day to measure, two to three days after | SHADOW OPTION A ADOPTED: simpler shadows default at every tier, including Ultra, after user visual approval; `?treeShadows=full` overrides. Route/desktop timing follow-ups remain open. |

The three are independent. 015 is the smallest and most contained. If 016 goes
ahead, repeat 017's measurement after it.

## Driving stutter

These six steps were planned through source inspection at
`5162c1fcf11e51df8ceda46049cac217fc7a12cd` on 30 September 2026. No implementation,
asset conversion, runtime check or new measurement was performed while writing them.
Each file is a self-contained handoff with current-code excerpts, scope, ordered
implementation steps, regression cases, future verification commands and stop conditions.

| Step | Plan | Priority | Estimated effort | Status |
| --- | --- | --- | --- | --- |
| 1 | [007: Share building and lighting shader graphs](007-share-building-shader-graphs.md) | P1 | About a day | DONE (main; timing benefit inconclusive) |
| 2 | [008: Prepare and retain car meshes](008-prepare-car-meshes.md) | P1 | One to two days | DONE (main; timing benefit inconclusive) |
| 3 | [009: Reuse spatial tree batches](009-reuse-tree-batches.md) | P1 | Several days | DONE (main; timing inconclusive) |
| 4 | [010: Bake landmark colour adjustments into assets](010-prebake-landmark-colours.md) | P2 | One to two days plus asset checks | DONE (main code; warmed landmarks switched on and checked in `night-landmarks`'s cloned data; shared data and upload pending) |
| 5 | [011: Reuse spawn weights and pavement-traffic lookups](011-reuse-spawn-sampling.md) | P2 | About a day | DONE (main; timing benefit inconclusive) |
| 6 | [012: Schedule streaming and update parked-car collisions](012-schedule-streaming-and-update-collisions.md) | P2 | Several days | Part A in main; Part B in main behind `?resting=incremental`, off (retest on a busy machine inconclusive) |

### Order and dependencies

Execute in the order shown. These are not strict functional dependencies: each
optimization can be understood and implemented independently. The order puts
smaller shader-related changes before tree ownership changes, then addresses
location-specific loads and remaining simulation/streaming work. Compare each step
with the state immediately before it, so improvements from earlier steps do not
hide a later regression.

Several plans edit `src/main.ts` or `src/tiles.ts`; do not apply their excerpts as
whole-file replacements. In particular, retain the current tram-driving and fare
work. Plan 007's shared lamp-light wrapper affects later rendering checks. Plan 010
must reconcile any implementation of plan 005's colour work, and it has a separate
asset-migration outcome: code completion does not mean shared or deployed map data
has been converted. Plan 012 has two separately verified parts, streaming then the
resting-car index.

The plans do not authorize delegation. If work is explicitly assigned to separate
people or agents, give each the corresponding plan and coordinate shared-file edits.
No new dependencies, renderer downgrade, visual-quality reduction or deployment is
part of this sequence.

### Verification and status

Runtime commands in the plans are for later authorized implementation. They were
checked against the repository's scripts by reading them, not executed. Commands
for new regression scripts are explicitly labelled as proposed implementation
work. The package currently has `typecheck` and `build`, but no general npm test,
lint or docs-list script.

Use the existing performance skill for stable snapshots, alternating comparisons,
Chrome/WebGPU checks and generated-data handling. Inspect images and console errors
before trusting a faster frame: a missing object is not an optimization. Report
shader-build/operation counts separately from observed timing changes, and do not
claim a timing benefit when the comparison is inconclusive.

Executors should update their row to IN PROGRESS, DONE, or BLOCKED with a short
reason. Record the implementation revision, exact verification commands, relevant
device/settings, results, visual checks and residual limitations in the plan's
Result section. For plan 010 also state whether assets are only staged, active in
shared local data, or deployed. Commit/branch/push/deploy actions still require the
operator's separate authorization.

### Considered and deferred

- **Auto graphics material disposal:** it refreshes stale shadow-texture bindings.
  Removing it is not a safe optimization without a verified replacement; these
  plans retain it and use fixed graphics tiers for comparisons.
- **Police route searches:** conditional on pursuits, with existing retry limits;
  investigate if residual pauses correlate with chases rather than general driving.
- **Street graph pruning:** relevant to long sessions, but must preserve active
  routes and is outside this six-step effort.
- **Moving parking into workers:** previous repository results found relatively
  little main-thread cost; it is not a leading target for these hitches.
- **Lower tree density or simpler surface/roof shaders:** changes the look and is
  not required to remove repeated setup work.
- **Per-instance car paint, parked-car render-transform caching, broad object
  pooling and offline sky baking:** possible follow-ups, not part of this scope.
- **Staggering the life tick:** reconsider only if the narrower step-5 changes leave
  a measured burst; scheduling changes must not alter population or accounting.

Merge findings for plans 007–012 are recorded in
[the summary](../docs/optimisation-findings-007-012.md). Implementation completion
does not imply that every experiment is recommended for main.

## Closer to the aerial photos

Planned on 4 October 2026 at `364e7f3cac31a9aedb4a64f8c0b1ac9563258990` from ten random
250 m squares of the local `praha` map, each looked at from straight above and set
beside IPR's 2024 aerial photo of the same square (ČÚZK's for the two squares past the
city limits). Streets, footprints and roof shapes inside the city matched well; what
differed was what lies between the buildings, and everything past IPR's data. All
procedural, nothing authored per place. Each plan starts with a counting step;
nothing was built or measured while planning.

| Plan | Scope | Priority | Estimated effort | Status |
| --- | --- | --- | --- | --- |
| [025: Gardens divided into plots](025-gardens-divided-into-plots.md) | Garden blocks split into a plot per house; hedges, fences and gates; trees where the surface model has them; a paved strip, sheds, pools | P1 | One to two weeks | IN PROGRESS: plots, hedges and fences along their edges and bigger garden crowns are in main; paved strips, sheds, beds, pools and the `plots` tile field too (merged 6 October, seen on one rebuilt chunk; shared data not rebuilt); corner gaps, crown positions and the phone check left |
| [026: Woods with a closed canopy](026-woods-with-a-closed-canopy.md) | A dark woodland floor, holes in the canopy filled, uneven heights, conifers in stands, a ragged edge | P2 | Three to five days | MERGED: steps 0–4 and the edge blend (phone check left; clearings on branch `night-maplook`) |
| [027: Summer grass that differs by place, and worn paths](027-summer-dry-grass-and-worn-paths.md) | Meadows and estate lawns dry out in summer while gardens and pitches stay green; trodden lines across estate grass | P2 | Four to eight days | MERGED (the dry July is the default; verges and real entrances left) |
| [028: Roofs on buildings without IPR data](028-roofs-on-buildings-without-ipr-data.md) | Flat or pitched by kind and size, a wider roof palette past the city limits; parapets, lift houses, vents and solar panels on flat roofs; the roofed-over school atria | P2 (flat-roof details P3) | About a week | MERGED: atria, shape and colour rules, parapets, flat-roof details; frame time of the details not yet benched, IPR re-run left |
| [029: Parking where the map has no car park](029-parking-on-unmapped-ground.md) | Bays on paved yards and unmapped estate car parks, a car on the drive of family houses | P2 | About a week | PARTLY MERGED: inferred car parks and drive cars; estate strips (B) not built after a check on fourteen estates found no reliable signal; drive cars stand on grass until plan 025 paves the drive |
| [030: Sports grounds in their own colours](030-sports-grounds-in-their-own-colours.md) | Tartan, clay, artificial grass and hard courts from OSM's `sport` and `surface`, with each sport's lines | P3 | One to two days | MERGED |
| [031: Narrower lanes outside the city](031-narrower-lanes-outside-the-city.md) | Street widths past the technical map from the room between the plots and from the setting, verges; the grey hectare at Nad Vinicemi | P2 | Two to four days | MERGED: setting-based widths, single lane, gardens on unmapped land, gravel shoulder; the pavement-or-verge pass left |

None of 025–031 is deployed: the live map is 2026-10-03. The local `praha` map was
rebuilt on 5 October 2026 with the young woods, worn paths, inferred car parks, drive
cars, pitch looks and shoulders in it; the city's IPR buildings were not all re-run
(plan 028's atria).

025 comes first: it changes the most, and 029's driveway cars need its plots. 030 is
the smallest and stands alone. 028 and 031 share their rules with plan 021's
countryside tiles.
