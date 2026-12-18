# How Streets of Prague works

The developer's handbook: how to run and test the game, what each part of it does, how
the map is built from open data and how the game is deployed. For what the game is and
how to start, see the [README](../README.md); the credits and licences are there too.

The game started as the driving prototype inside `prague-game` (a Prague 1945
experiment) and was split out with its history at `prague-game@c271397`.

```bash
npm install
npm run dev          # http://localhost:5191
npm run typecheck    # check browser source with strict TypeScript
npm run build        # typecheck, then make a production build
node scripts/bench.mjs   # frame times in Chrome at a few places (options in the script)
node scripts/scene.mjs run all   # test scenarios in headless Chrome (see Testing below)
```

For an in-page performance comparison, `bench.mjs --ab-order abba` balances gradual
drift across four timing windows; `baab` reverses that order. Use a duration containing
complete four-window blocks. The JSON includes each window's FPS, draw calls and triangles.
`abba-baab` alternates both orders in one page and requires complete eight-window blocks.

On Windows, the same development command works in Command Prompt or PowerShell.
Use `npm.cmd` if PowerShell blocks `npm.ps1`. The default port is 5191; set the
`PORT` environment variable or pass `npm run dev -- --port 5192` to change it. A git
worktree's dev server has a port of its own (see "Scenes in a busy checkout" below).
Vite watches browser source, leaving `pipeline/`, `trailer/`, `public/data/` and
other checkouts under `.claude/worktrees/` unwatched. Rebuild map data as usual;
reload the page to see it: the dev server reads files under `public/data/` from disk
on every request, so a tile file a rebuild adds is served without a restart. Dependency discovery starts from the game's `index.html`.

### Testing

Startup coordination checks run with `npm run test:startup`, locally and in CI.
`window.__startupLog` records menu readiness, location preparation, the Start click
and the first rendered playable frame, independently of the estimated loading bar.
See `docs/telemetry.md` for the anonymous startup report fields.


`scenarios/*.ts` are scripted situations with checks, e.g. "a car at 50 km/h knocks a
lamp post over". They drive the real game through the test API in `src/testkit.ts`
(`window.__test`, `t` in a scenario): go to a place (named test places, or
latitude/longitude), set the time, weather, money, stars and health, get into a new
car, aim it at the nearest post, push it to a speed, run the world for a few seconds
with given controls, read back the numbers (`t.probe()`), look from anywhere with
`t.camera()`, and take screenshots. `t.look(car)` takes a car, a person, a post or a spot
from above, in third person, close up and from several sides at eye height in one
labelled sheet (`src/lookSheet.ts`), with `rows` for before and after side by side.
Eye-height views move closer if the camera lands in a hedge or tall fence.
The label records the adjustment. They keep the roof intact under a bridge. Elevated views use the
same cutaway as overhead play. Walk into a passage as well, since moving
onto the tunnel level can change which surfaces are visible.

`t.go(...)` pauses simulation while the new tiles load, then restores the previous
pause setting. Actors cannot choose routes while the walking graph is being replaced.
The road kink returned by `t.follow(...)` keeps full precision for threshold checks.

`node scripts/scene.mjs run <name…|all>`, `eval "<js with t>"` (or `eval --stdin`) and
`shot` go through a scene server, headless Chrome with the game loaded: the first
command starts one in the background (one per Claude Code session, on a port from its
session id; 5199 otherwise), and the next take a second or two each, following the dev
server's reloads. A server stops itself after 10 minutes without a command (`--idle`),
when the Claude Code session that started it ends, or when its dev server stops
answering; `servers` lists the running ones, `stop` stops this session's and `stop --all`
every one. `--once` loads the game just for the command.
To spare the machine when several sessions test at once, the game in a scene server
isn't drawn: the world runs, the tiles load and the checks read them, but a frame is
drawn only for a picture (`shot`, `t.shot`, `t.look`, `t.film`), after the tiles in view
have loaded. A scenario whose checks need the game drawn says `draws: true` (photo mode,
the river's reflections, the bins spilling); `--draw` draws every frame, as tests did
before 7 December 2026. Between commands the game stands still. Measured that day, all
173 scenarios took 1,100 s and 2,990 CPU seconds instead of 1,315 s and 4,130, the GPU
was 30 % busy during a test instead of 44 %, and a waiting scene server went from 1.5
cores and 43 % of the GPU to almost nothing. Keep the default High for tests: Lowest has a quarter
of the crowd, half the traffic and less street detail, and scenarios about those fail.
Scenario runs restore the previous player damage setting when they finish, including after a failed check.
Screenshots go to `$TMPDIR/scene`. The same scenarios run in the developer panel
("Run and watch" plays one in real time), and "Copy this situation" there copies where
you are, the time, weather, money, stars, car and camera as the start of a new scenario.
Its first line links to the same situation in the game (`?go&spot=…`, on the page it was
copied from; see the URL options under [Playing](#playing)), and its last says what the
picture was drawn with: the graphics level (Auto's level at the time, or Custom's settings
where they differ from Ultra's, as kept in `localStorage.graphicsCustom`), the
reflections, the renderer and the window.

#### Scenes in a busy checkout

When several sessions edit the same checkout, every saved file reloads each game open
from a watched dev server, and a scene command starts over with a 30–70 s load. So give
each session a git worktree of its own under `.claude/worktrees/` (a new session in a
worktree in the desktop app, or `git worktree add .claude/worktrees/<name> -b <branch>`),
which the main checkout's dev server doesn't watch. `node scripts/worktree-setup.mjs`
makes a worktree runnable, and the hook in `.claude/settings.json` runs it (`--hook`) as
each Claude Code session starts:

- `public/data` becomes a link to the main checkout's map data (a junction on Windows),
  so nothing is copied. `git worktree remove`, `rm -rf`, `rmdir /s` and PowerShell's
  `Remove-Item -Recurse` delete the link and leave the data (tried on 28 November 2026);
  `git worktree remove` leaves the folder with the links in it, for `rm -rf`.
- The packages are the main checkout's: Node and Vite find its `node_modules` by
  looking up the folders, and Vite keeps a cache of its own in the worktree
  (`node_modules/.vite`). A worktree elsewhere, or one whose `package-lock.json`
  installs other packages, gets `npm ci`.
- The dev server gets a port of its own, 5200–5289, kept in the worktree's
  `.claude/launch.json`, the desktop app's dev server settings. `npm run dev` there
  listens on that port and no other, and `scripts/scene.mjs` plays the game from it
  without `--url`. Before the setup has run, both say so rather than use 5191, the main
  checkout's.
- The repository's symlink `.claude/skills` (to `.agents/skills`) becomes a junction,
  which git is told to skip (`git update-index --skip-worktree`).

Then run `npm run dev` there in the background and scene commands as usual. On
28 November an edit in a worktree reloaded only the pages of its own dev server, and the
main checkout's saves only the main server's. A worktree of a commit from before the
setup has neither the hook nor the script: run the main checkout's copy in it
(`node ../../../scripts/worktree-setup.mjs`), which says what to pass instead
(`npm run dev -- --port <its port> --strictPort`, and `--url` to scene.mjs).

Windows can't create symlinks without Developer Mode, and the repository's config said
`core.symlinks = true`. So on 27 November the desktop app's new worktrees stopped at checkout
("unable to create symlink CLAUDE.md: Permission denied"), and the desktop app removed
it again and didn't start the session ("Background full checkout failed:
permission-denied" in its log). Now `.git/config` gives worktrees `core.symlinks = false`:
git checks a symlink out as a small text file holding its target, and the setup turns
that into a junction. The main checkout keeps `true`, and its symlinks, through an
`includeIf` for its own `.git` folder (`.git/config.main-checkout`); a setting in its
`config.worktree` wouldn't do, as `git worktree add` copies that file into each new
worktree. That config isn't in git: the setup writes it on a machine that can't make
symlinks. `CLAUDE.md` is a one-line file importing `AGENTS.md` (`@AGENTS.md`) rather than
a symlink to it.

Staying in the shared checkout, run your own dev server without live reloading and a
scene server on it; a game it opens stays as it loaded, and files changed since come in
on its next load (a restart of the server):

    SOP_STILL=1 PORT=5291 npx vite --host 127.0.0.1 --strictPort
    node scripts/scene.mjs serve --url http://127.0.0.1:5291/ --port 5207 --extra "&fps"
    node scripts/scene.mjs eval "…" --port 5207

That server shares `node_modules/.vite` with the main one: when it starts on a newer
commit or another day, it optimises the dependencies again under the main server's
pages, which can then reload (`.agents/skills/performance/SKILL.md`).

The scripts draw the game on the GPU with the platform's own backend
(`scripts/gpu-flags.mjs`). Until 27 November 2026 they asked for Metal everywhere, and on
Windows Chrome drew in software: about a second a frame, 50 s to teleport, and pages
that crashed under the city. On Windows the benchmark check (`scripts/game-lock.mjs`) no
longer lists processes with `ps`, which isn't the Unix one there and held up the dev
server for half a second on each page's poll. A page script can import the game's own
modules from the dev server (`await import('/src/houseNumbers.ts')`) and gets the same
instances the game uses.

For a varied street survey, run `node scripts/sample-streets.mjs praha 17`.
It picks separated examples from six street types on the built map and returns
Street View links with coordinates and headings for `t.go`. Use the same seed
to repeat a survey on the same map, or change the seed for another set.

Development pages pause while another session benchmarks. Status requests time out
after four seconds; older replies cannot restore a pause after a newer reply cleared
it. If the local status endpoint is unavailable, the page carries on.
`node scripts/check-bench-pause.mjs` checks polling and startup recovery offline.

WebGPU is the default renderer; `?renderer=webgl` selects the legacy renderer, and so does
`?vr` or the VR camera view (three.js draws for a headset only through WebGL).
`?gl2` (a trial) runs the WebGPU renderer through WebGL 2 instead, with all its materials;
with `?vr` that gives the headset the street trees and life-size people, but on the
Pixel 5 at about two thirds of the legacy renderer's frame rate (6 against 9–11 fps in
Kampa).
WebGPU reuses the same building, landmark, cutaway and lamp-light shader graphs
across equivalent meshes. Each mesh keeps its own material, textures and sky-view
attribute, so unloading one tile does not change another tile's appearance.
If the browser's GPU adapter request takes more than 5 seconds, or loading the
`three/webgpu` base library or device initialization takes more than 15 seconds each,
startup continues with WebGL. A GPU device that arrives after that timeout is released;
cleanup failures are reported without stopping the fallback renderer. The game's
material ports (`src/webgpu.ts`) load only after the device is ready. If that import
fails or takes more than 15 seconds, or configuration fails, startup stops with an
error and starts renderer cleanup; reload the page to try again. That later stage
cannot safely switch to WebGL because it installs shared material factories.
`node scripts/check-renderer.mjs --offline` checks startup and late cleanup without a GPU.
Benchmark runs can require WebGPU
with `--require-webgpu`, and `--load-progress` reports the loading stage every 5 seconds.
For Chrome/Metal loading hangs, `--fresh-browser --loading-frames` keeps runs separate
and the frame scheduler active during loading; the heartbeat stops before timing.
An in-page A/B toggle (`window.__ab`) may return a promise: the benchmark waits for
it before warming or timing that state. Android test tabs are brought to the front;
failed loading and A/B runs close their test page and release its GPU device.

The map data is built locally (see [Building the map](#building-the-map)); nothing
generated is committed. The whole city (`?area=praha`) is the default, `?area=centrum`
the historic centre and `?area=ujezd` a small test area. The game's clock starts at the time in Prague
now, and the sun and the light follow it; `?time=HH:MM` and `?day=mon…sun` start it elsewhere, and `?night` at half past one
(with night-time parking). The start screen offers spring, summer, autumn and winter,
with Prague's current season selected. Its button uses today's Prague date; the other
seasons use 20 April, 15 July, 20 October and 15 January. The date stays fixed and is
kept in the save (`src/season.ts`): the sun, leaves, blossom and likely weather follow
it. `?date=MM-DD` keeps an exact date and `?season=spring|summer|autumn|winter` uses a
season's representative date. These links keep their date until a season button is picked.
The weather changes by itself every half hour or so of the game's clock;
`?weather=clear|cloudy|rain|storm|mist|snow` fixes it, and `?go` skips the start screen
(the Start button first, then place, season, time, weather, view, character and graphics, each
one line with its name and what is picked, which opens to its choices when pressed, one row
at a time; sound and the language are quiet toggles in the line of links at the bottom). The
map loads behind it: a thin bar under the Start button shows how far loading has got, with
the seconds left (`src/loadProgress.ts`). Start can be pressed before the map has loaded:
the choices then give way to a card of the game about to begin and the bar, large, and the
game begins as soon as it's ready (on a page opened for VR the button waits for the map,
since the headset needs the press itself). The same card and bar show while the game moves
to the start spot after a press. The estimate uses typical times for each stage (the map's index,
starting the graphics, the models, the streets, setting up, preparing the view), replaced
by this device's own times from its last load (`loadTimes` in local storage), at the pace
of the stages so far; the start report sends the stages' times so the typical ones can be
set from what players see ([telemetry](telemetry.md)). Scripts read each moment's estimate
from `window.__loadLog`. The Graphics row is the same setting as in Settings and applies
at once, while the map loads; its Auto button says the level Auto starts at. With a saved
game, the map first loads round where it was left. Choosing New game or picking a
location starts preparing that area while the menu stays open. Scene preparation runs
one location at a time and skips superseded queued choices. Start reuses the prepared
tiles, waiting for any remaining preparation before placing the player. The facade
atlas downloads alongside the core models, and is installed before shader warm-up. The start screen picks Clear; the real
weather in Prague, from Open-Meteo (`src/liveweather.ts`), is offered right after it as
"Live: …", only for today's game date (another season goes back to Clear). The weather
only starts changing by itself once the game is under way. A game begun with it follows the real
weather as it changes, until you pick one yourself ([docs/live-weather.md](live-weather.md),
which also covers ČHMÚ's open data as a source through the Worker). <kbd>P</kbd> steps through the weather.
`?osm` shows OSM footprints instead of IPR's 3D buildings, `?dev` opens the
developer panel, `?fps` starts in first person (the panel's First person box), `?tps` in third person (the Third person box: on foot, from a few metres behind you; driving, the same chase camera as first person, a little higher behind buses and lorries; riding or driving a tram or bus, the same chase camera, over a tram's roof from high above its middle section, while first person stays in your seat, or in the driver's seat of the front cab when you drive a tram (`cabEye` in `src/trams.ts`), `src/followCamera.ts`), `?headingup` (or the panel's Heading-up camera box) is an experiment: a GPS-style camera that keeps your car in the middle with its nose to the top of the screen and turns the map under it (`src/headingup.ts`, the camera in `src/main.ts`; cars only, the minimap stays north-up), `?dialog` plays a sample conversation, `?menu` shows only the start screen without loading the map (quick to reload while working on the screen, the beta note or the signup form; the note then shows on every press of Start), `?touch` shows the touch controls on a desktop, a new game starts at one of ten places around the city picked at random (`STARTS` in `src/main.ts`), or at a spot picked on the start screen's map (Place → Pick on the map, `src/startmap.ts`: anywhere inside Prague's city limits, from `src/prague.json`, which `pipeline/build_prague_outline.py` writes; the map is OpenFreeMap's vector tiles drawn with MapLibre in the poster's colours, `src/postermap.ts`, the same as the developer panel's map, loaded only when it's opened), and `?start=lon,lat` preselects Place → Location from link on the start screen, and `?money=N` sets how much money you start with (10,000 Kč otherwise). A situation's link (the first line of the developer panel's "Copy this situation") also takes `?spot=lat,lon,heading` (the map loads there, as for `?start`, and you stand exactly on it facing that way), `?stars=N`, `?health=N`, `?car=type` or `?car=type,km/h` (into a new car of that type, moving at that speed), `?look=yaw,pitch` (the street view turned from the way you face, in degrees), `?zoom=Z` (from above, at that zoom) and `?camera=lat,lon,height,tilt,heading` (the free camera); they are read once the game has begun (`fromLink` in `src/testkit.ts`), and `?spot` only when it begins where the link said. The game is in English and Czech: the start screen has the choice (a button naming the other language, in the line of links under Start; remembered for next time; the browser's language decides the first time), and `?lang=cs|en` sets it. All text is written in English in the code and looked up by that text in `src/cs.ts`, through `t()` in `src/i18n.ts`; a line with no Czech entry shows in English. The Czech is kept gender-neutral towards the player for now (see the note at the top of `src/cs.ts`). Elements in `index.html` marked `data-t` work the same way.
HTML hints use `tHtml()` to keep key formatting while escaping names inserted from
map and transit data; text content uses `t()`. `node scripts/check-display-text.mjs`
checks transit hints, developer search results and scenario reports in both languages.

`?roadprofiles` enables the experimental, map-versioned road surface on a reviewed
50 m section of Italská when its generated `road-profile.json` is present. It is
off by default; see [the road profile pilot](road-profile-pilot.md) for generation,
measurements and limits.

`?roadsurfaces` loads the wider screened road surfaces when `road-surfaces.json`
matches the assembled map. The [generation and screening instructions](road-profile-pilot.md)
explain how to prepare the file for another build.

Add `&roadjunctions` to load the wider junction trial from the matching
`road-junctions.json`. [Junction trial results and generation](road-profile-pilot.md#extended-junction-trial).

The game leaves out what the buildings hide in the street views (first
person, third person and VR): from the camera (in VR, both eyes), a sweep over the drawn tiles'
buildings (in a worker, from where the eye will be) works out how high something must
stand to be seen, and tile meshes,
instanced batches and other meshes below that leave the main pass but keep casting
shadows (`src/occlusion.ts`, `docs/occlusion-culling.md`). On by default since 23 November 2026; `?cull=0` draws everything, for comparison.

High WebGPU street views also draw opaque buildings and landmarks into
depth before shading the scene, so ground hidden behind them can be rejected early
(`src/buildingDepth.ts`, `src/webgpu/buildingDepth.ts`). This uses the original
geometry and follows its visibility. It runs only for the main view, outside VR,
and switches off when a passage, bridge or tunnel needs a cutaway. Overhead views
keep their existing rendering. `?buildingDepth=off` disables it for comparison.
Read this paragraph when changing tile lifetime, building shaders or render passes:
depth helpers borrow tile geometry, release their own shaders, and never enter
mirror, probe or shadow draws.

`?farground=250` is an experiment for the street views (first person, third person and
VR): the ground of tiles more than that many metres from the camera is left out, as the
buildings hide it almost everywhere at street level (`FAR_GROUND` in `src/tiles.ts`). It
is off by default; across the river and other wide open views a strip of the far bank
goes missing (performance log, 22 November).

Add `&roadcorridor` to preview the fitted Dobrovolského corridor when the matching
`road-corridor.json` is present. [Corridor trial results](road-profile-pilot.md#dobrovolského-corridor-trial).

Add `&roadcorridors` to load the screened Prague batch from the matching
`road-corridors.json`. [Batch selection and checks](road-profile-pilot.md#automatic-prague-corridor-trial).

Add `&roadshelves` to load the screened LiDAR terrain corrections beside
lower roads from the matching `road-shelves.json`.
[Source comparison and screening](road-surface-findings.md#lower-ground-beside-elevated-roads).

Add `&roadfit` to load the road fit over the inner city (Vinohrady, Nusle, Zlíchov,
Smíchov, the centre and Žižkov) from
`road-fit.json`: one smooth surface over the streets, fitted to IPR's LiDAR. Every
step that puts the map together (`layers.assemble`) fits it again, so it always
matches the map. Only a map whose terrain was built with the LiDAR
(`ipr_terrain.py --survey-scan` or `--ipr-lidar`) has one, and then the build stops
if IPR's LiDAR or surface model is missing from `pipeline/.cache`.
[How it is made and what it changes](road-surface-findings.md#road-fit-pilot-vinohradynusle).

A prototype puts the LiDAR into the map itself instead: `uv run ipr_terrain.py <area>
--ipr-lidar .cache/ipr_lidar/2023 --lidar-ground --step 2` makes the ground a 2 m
lattice of the 2023 LiDAR's heights in centimetres (`unit` in index.json's
`terrain`), and the survey only says where the streets, walls and water are. Tried on
`centrum`, not on `praha`.
[What it changes](road-surface-findings.md#one-surface-a-trial-on-the-centre-map).
With either ground, `--step-lines` (`pipeline/step_lines.py`) also writes each step's
outline as a line with the ground's height on either side (`stepLines` in the tile),
and the game reads the ground near a step from it: smoother wall tops, walls closer to
the LiDAR's; on `praha` it takes two-thirds of the sawtooth off the wall tops. On today's
ground a line gives way where it's far from the lattice and has a step the lattice
doesn't: it's reading another place's ground. `?lines=off` leaves the lines out to compare, and so does `--lines off`
for `check-road-flatness.mjs`, `check-bridge-decks.mjs` and `check-step-edges.mjs`, so
one build gives both sides of the comparison.
[Walls as lines](road-surface-findings.md#walls-as-lines),
[on praha](road-surface-findings.md#walls-as-lines-on-praha).

`scripts/check-ground-cracks.mjs` looks for holes in the ground's mesh: where two sides of
a step meet with no wall between them, or a step has no outline to draw its wall on. With
`--against` an earlier run's `--save`, it fails when a build has more of them.

On maps with ground meshes, the game also fits the sides of cuttings as
each tile loads (`src/terrain-banks.ts`). It looks for a sustained steep
face between two gentler slopes beside a road. It cuts the ground and its
paving at that face, draws a retaining wall and adds a parapet and collision
edge. It leaves space for streets, paths, tracks and bridge landings.
Short notches in surveyed walls can be closed when the ground on both
sides matches across the gap. Where the wall borders unlabelled ground,
a repair needs a tall wall tapering to zero over a continuous street floor.
At a jump in a guardrail, the worker checks either side of the surveyed
line for the adjoining road height. A short gap to the corner of a mapped
terrace can close where its face continues in the same direction and
the shoulders agree. A tunnel entrance needs a road meeting a
high wall across it. Where the survey rolls up both traffic lanes, two
parallel mapped walls can establish the width of the cutting. A shallow
bridge ramp can blend into its approach when both sides agree on the step.

Where the hill runs through the asphalt, `src/road-grade.ts` samples the
inner lanes every metre. It takes the median across the road and averages
along it, preserving a steady climb. The fitted crossfall is limited to 4%.
The correction tapers towards junctions and tile edges and blends into
the verge. A spike confined to a kerb needs a sound centre line and good
sections on either side. When two parallel carriageways both dive into
a valley at a bridge end and recover the same height on the far side,
`src/deck-approach.ts` lifts the approach and the decoded deck together.
The ground beneath the span stays on its own level.

Near a junction, a hillside can keep tilting the road long after the lanes
separate. On long approaches with at least twenty metres of severe crossfall
in the same direction, keep the junction fixed and start easing the road
towards level three metres from the node. Check for nearby tracks, terraces,
unrelated roads and other levels before shortening the transition. The new
bank starts close to the kerb, then blends into the open verge. Check
U Rybníků I and Kralupská looking both towards and away from the junction.

The renderer checks for bends around fitted shoulders as well as steep
survey triangles. A flat input triangle can become a steep verge when the
road is levelled. The extra splits follow the same height sampler the
player uses.

A straight street can carry the hillside across a tile edge. When the street
crosses almost at right angles, both tiles can measure the same section at
the join. If the elevation grid, mesh and inner lane agree on a sideways
slope between 24% and 45%, both tiles rotate the road towards level around
its centre and blend back into the verge. Nearby tracks, competing roads
and changes of level rule this out. Check Oblouková and Nad Vinicemi from
both directions. The normal climb along the street should remain visible.

A second pass checks the fitted road at the centre and near both kerbs.
It fits a line through nearby centre heights where one lane still has a
ridge or the road rolls from side to side. Inside a fork, each branch
has more influence between its own kerbs. The shared elevation grid
can confirm a hollow at a tile edge or a lower street under a flyover.
The grid, road samples and bridge outline must agree before the fit
lowers an underpass. These corrections are part of the tile height
sampler used by the game and by the road checks.

For short bridges with a large step at one bank, the two approach roads
can supply the slope of a single replacement deck. Lowering a flat deck
also requires the ground under it to follow that slope. A crossing road,
nearby track or measured ramp rules out this repair. The asphalt and
kerbs run through the joint and the stream bed can stay below the deck.
Check Javorová and Riegrova from the lower approach.

Bridge streets use the same asphalt and default pavement as their approaches.
Where a mapped bridge extends beyond the slab, carry the asphalt across a
short gap only at a connected, paved landing near deck height. Omit the
concrete end face where the bank continues across the joint. Keep it where
the bank drops away. Compare both ends of Štychova at eye height.

At newly lowered underpasses, crossing guardrails without a mapped level
stay on the upper road. Rails following the lower road descend with it.
The overhead camera cuts away the upper rails with the deck.

If a separate footway starts partway along the same span, its ground
links taper into the pavement at deck height. Check both pavements at
Štychova. A deep dip between two connected spans can instead be a shared
node at the height of the street below. Both shoulders must agree before
the deck is lifted across that node (Bubenská). Where a divided road
leaves the mapped bridge inside the physical slab, both tiles use the
intact direction at their shared edge to carry the road and asphalt through
the join (Spojovací). Inspect the crossing street below as well.

At a motorway merge, an extra slab following both incoming ramps can
intersect the assigned driving surface. Only a slab without its own
mapped users can take the supporting profile. At a motorway underpass,
a straight span with too little clearance can be raised from evidence
shared by both tiles. A tight tunnel turn can also need a wider entrance
when the floor continues through a notch in the mapped outline.

At an elevated mini-roundabout a short connector can drop to the road
below even though a second bridge slab already covers it. When a closed
one-way ring, two spans and the split approach agree on the upper level,
the three arms define the junction slope. The overlapping slab carries
the asphalt once. A retaining wall separates the junction from the lower
carriageway. Check both levels at Cíglerova and Za černým mostem (94_73),
including the exit over the railway and both directions under the deck.

Check the shape of the defect before fitting the road. At a sharp bend
the outside kerb needs extra samples between metre marks. A dip across
every lane needs intact sections before and after the dip. At a steep
fork the two centre lines can be sound even when the kerbs overlap.
A retaining wall can start in the gap as the streets diverge.

At a single bridge end, compare the deck further back with the continuing
street. Raise a collapsed landing only when the two agree. Keep the
shoulder away from lower tram tracks. At a bridge leading into a tunnel,
the deck, short apron and tunnel floor must meet. A pair of incoming
decks can share a fitted floor where their tunnels merge. The lining
opens on both sides only at a connected road merge at the same height.
For a short straight road mapped both as a tunnel and under a separate
deck, check whether the surveyed banks climb into the lane. Where the
centre stays near the floor and the deck spans the passage, fit retaining
walls along the road and carry the underside of the deck out to them.
Keep the fitted terrain visible when the player enters the tunnel level.
Blend into an approach only where its continuation and height agree.

Run the `bridge-portals` scene for both approaches and the street below.
It also checks the actual car body's height above the road in chase view.

Where a divided highway meets a short bridge at a tile edge, both tiles
can read the opposite carriageway. Use it to recover the lost approach
when the end heights agree. Stop the bank at the abutment so it leaves
room for a street below. Under a bridge, an intact parallel tram track
can supply the grade of a buried rail. Keep wire supports clear of the deck.

The player, tile workers and offline street checks share the fitted heights.
The fitted road stores its width to 12 cm beyond the wheel samples,
which sit 75 cm inside the kerb. Continue the fitted crossfall across
the remaining 63 cm before blending into the bank. Keep the existing
protection for adjacent roads and the taper at junctions.
At steep, curved road edges the ground layers can subdivide down to half a
metre to keep the underlying bank from showing through asphalt.
The map files stay unchanged. Use `--banks off` in the road, deck,
rail or step-edge check to measure the original mesh.

Where a narrow uphill branch splits from a wider fitted street, an
existing steep bank can supply the line of a retaining wall. Trace the
fork from its shared junction, even across a tile edge, and keep the
wall inside the tile with room for both carriageways. Fit the wall
after the road profile so the lower street cannot flatten its upper edge.
Aim for no more than 50 cm of exposed asphalt rise at the foot of the
wall. Where the roads meet, spread the remaining rise over the shoulder
so the last metre can join the two surfaces without a step.
At the ends, taper the upper surface more gradually than the lower one
and refine both ground layers within 3.5 m to keep the asphalt continuous.

After the last full mesh assembly, run
`uv run --project pipeline python pipeline/road_grades.py praha` on the
candidate map. With `--data DIR`, DIR contains the area’s `praha_now`
folder. The first pass samples the road through neighbouring tiles, fits
the median carriageway height and eases the grade through sharp bends.
The second pass checks how the proposed surfaces affect nearby streets.
Tiles that share a profile are accepted or skipped together. The game,
tile workers and offline checks read the resulting `roadGrades` from the
tile JSON. Rerunning the fit ignores previous profiles. A fresh assembly
replaces them, so repeat this step before running the release checks.
The final road gate still checks the saved tiles against the live map.

Regenerate both road reports with the same version of
`scripts/check-road-flatness.mjs` before comparing them. It keeps the
strongest sample first, then skips neighbours within 40 m for that
measure on that way. Older reports could merge several peaks along a
long slope. Use the `terrain-grades` scene to check the ride as well.

To check the geometry the game draws, run
`node scripts/check-ground-drape.mjs praha --tiles 56_69,84_78,111_70 --compare`.
It builds just those tiles' ground layers in memory and probes the height
at each triangle's centre. It reports the projected area more than 30 cm
and 1 m above or below the walking surface, including a subtotal for paving.
An overlapping layer counts again. Decks, tunnels, paint, shadows and
kerb offsets are excluded. The comparison uses the same tile data with
fitting and extra refinement switched off. Add `--coarse` for Low and Lowest,
`--save report.json` for coordinates of the worst ground and paving samples
in each tile or `--strict` to fail on an increase in any of the four area
totals. The comparison also lists individual tiles where a measure got
worse. Check the views too, since a
street that follows a bad height survey exactly can still look wrong.

Before map data goes out, `scripts/road-gate.mjs` compares the road and deck checks with
the live map's and stops a map with new breaks on car streets; `tin_tiles.py
--road-model` (a trial) solves the carriageways as one smooth surface over the scans, and
`--road-ribbons` (a trial too) fits each car street along its own line on top of that.
`--rail-ribbons` (a trial, `rail_ribbons.py`) does the same for the railway's tracks on the
ground, all the tracks round a tile in one solve: see
[the railway's findings](track-and-structure-findings.md#rail-ribbons-10-december).
[The road model and the road gate](road-model.md).

For a full map on a machine with limited disk space, add `--compact` to
`tin_tiles.py`. It keeps the target grids compressed and removes each temporary
surface once its mesh has been fitted. Leave the flag off when you need to
inspect intermediate surfaces. Both modes keep the rail heights, report and
mesh input records for subsequent assembly.

Where neither survey sees any part of a street segment, the road fit uses the terrain
height along the centreline. It favours a level cross-section at forks and skips water,
terraces and points beneath decks. For a local check, rebuild the tiles on both sides
of each crossing and check the outer seams against the untouched map.

At a short railway tunnel the ground model can follow the trench through a road.
The build checks both approaches to the crossing before treating the track as open.
After changing a tunnel, refresh the neighbouring track heights and tunnel levels
together. The terrain window also updates the levels of single-level tunnel streets
and paths. Disconnected tunnels with more than half a metre between floors use
separate height grids so a footway cannot pull a lane up or down. At a skew bridge
landing the game can fill a notch in the road edge when the approach centreline
agrees with the deck height.

The game fits short, opposite one-way motorway spans to their outer lanes
before building the deck masks. On straight spans the asphalt is clipped
to the slab outline. Where a wide divided highway crosses a tile edge
nearly squarely and the bank tilts it by over 10%, both tiles calculate
the road height from the same centre and cross-section samples.
At a tile edge a clipped corner needs both
a matching approach and a drop beneath the outside lane. Check both directions
and the road below. On surveyed tram decks a low end can be eased up when the
street beyond and the inner deck agree. Road bridges use open steel rails
where a solid stone parapet isn't specified.

At a steep level crossing, parallel tracks share a bed and the street bends
onto it. Residential kerbs follow the lane's crossfall before the bank starts.
A rail that continues beyond a mapped bridge way stays on the slab until
its edge. Run `node scripts/check-rails.mjs praha --data public/data --near LAT,LON,130`
to check the joins. The report covers whole intersecting tiles.

Check each location against IPR's photo mesh (see `pipeline/mesh_colours.py`),
Google Maps 3D or Street View. Compare the upper and lower routes separately.
A smooth road profile can still hide an omitted track or a hole in the outer lane.
On divided bridges, drive both directions across the tile join. The deck and
approaches share a marking layout from the median, and both tiles use the
same sampled height at a clipped node. Poles beneath the road have to clear it.

Open metro depot sidings use the mapped railway alignment. Re-extract the
affected OSM chunks when testing a change to that filter. A single exposed
track through a measured cutting under a short road bridge guides the walls
and floor. At tilted double-track crossings, the rails share a smoothed
formation with crossing panels. Rail heads are 72 mm wide, with 1,435 mm
between their inner edges. Sleepers repeat every 600 mm. Run
`node --test scripts/test-bridge-rail.mjs` for the geometry checks.

The gate's saved JSON includes `blockingQueue`, which groups nearby
measurements within 40 m and ranks groups by the largest multiple of a
limit. `blockingItems` retains every failure, including separate coverage
and reported-place checks. For an in-game inspection, use the group's
`gameAt` coordinates and the level of its worst finding. The original
`at` is a local approximation retained for baseline comparisons. Older
road reports without map bounds need a fresh scan for projected links.

Add `&bridgesurfaces` to preview the surveyed railway and ramp repairs from
the matching `bridge-surfaces.json`.
[Husitská and U Bulhara](road-surface-findings.md#the-railway-at-husitská-and-the-ramps-at-u-bulhara).

Train platforms appear by default in Prague. Add `&stationtracks` to preview the
alternative track coverage at Praha hlavní nádraží and its approaches. This loads the bridge
preview to keep the tracks on the right level. After building
`bridge-surfaces.json` for the current map, generate the station file with
`python pipeline/station_tracks.py public/data/praha_now pipeline/.cache/osm/praha.osm.pbf`
in the pipeline environment. OpenStreetMap supplies the track and platform
outlines. Bridge-tagged rails fill gaps in the surveyed track coverage where
they intersect a single deck.

For matched terrain comparisons, `?camera=lat,lon,altitude,height,tilt,heading`
opens the free camera at a fixed pose. Altitude is the target elevation in metres
above sea level. Height is the camera's rise above that target, in metres.
Tilt and heading are in degrees. Without the altitude (five numbers, as a situation's link
gives them) the camera looks at the ground there.

On WebGPU, `?roadraster` previews rasterized asphalt on shared terrain triangles.
See [the shared asphalt trial](tiny-prague-road-rendering.md#shared-asphalt-trial-6-november-2026)
for the comparison and measurements.

Graphics (<kbd>G</kbd> cycles it, remembered in the browser):

| Setting | Ultra | High | Medium | Low | Lowest |
|---|---|---|---|---|---|
| Pixel ratio, up to the screen's own | 2 | 2 | 1.5 | 1 | 0.75 |
| MSAA on WebGPU | 4 samples | 4 samples | Off | Off | Off |
| Sun shadow map | 4096², softer edges | 2048² | 2048² | 1024² | 512² |
| Dirt, grime, small leaves and tone curve | On | On | On | On | Off |
| Roof tiles and weathering | On | On | On | On | Off |
| Drifting mist, mist over the river, raindrops' rings in puddles | On | On | On | On | Off |
| Shadows in lamplight | Cars, people, trams, posts | Cars | Soft, cars | Soft, cars | Off |
| Lamps' light map | 2048² | 2048² | 1024² | 1024² | 1024² |
| Lamps' sharp map round you, first and third person (40 m) | 1024² | 512² | Off | Off | Off |
| Shadows from the three lamps lighting you most, as the sun's, first and third person (WebGPU) | 2048² each | Off | Off | Off | Off |
| Cones of light in the air, glints on cars and wet ground (WebGPU) | On | On | Off | Off | Off |
| Bloom round lights and glints, darker corners (WebGPU) | On | On | Off | Off | Off |
| Motion blur when driving, from the street (WebGPU) | On | On | Off | Off | Off |
| Waves and glitter on the river, until you choose | On | On | On | On | Off |
| Sprays of leaves and needles on trees and shrubs seen from above | On | On | Off | Off | Off |
| Shadows that soften with distance from what casts them | On | Off | Off | Off | Off |
| A soft shade under every car | On | On | On | On | Off |
| A person's shadow from the sun | Their own shape | Their own shape | Their own shape | A plain shape | A plain shape |
| People beyond the first 150 (1200 total at most, round the Old Town Square) | As usual | As usual | Three quarters | Half | A quarter |
| Cars driving about | As usual | As usual | As usual | Three quarters | Half |
| Close detailed people, up to | 32 | 24 | 12 | 6 | 2 |
| Detailed people within | 45 m | 36 m | 22 m | 14 m | 8 m |
| Close car bodies within | 40 m | 30 m | 20 m | 16 m | 12 m |
| Façade walls with window depth, nearest | 36 within 56 m | 24 within 42 m | 12 within 27 m | 8 within 20 m | None |
| Manhole lids and drain grates in relief within | 32 m | 24 m | 15 m | 9 m | None |
| Relief and sheen up close on kerbs, stone steps, tram rails and rendered walls | On | On | Off | Off | Off |
| Trams, boats, the funicular, helicopters and metro lanterns in detail | 1.6× as far | 1.25× as far | Base distance | Base distance | Base distance |
| Street-tree branches | Full | Full | Fewer sides | Fewer sides | Fewer sides |
| Ordinary terrain mesh spacing | 2 m | 2 m | 2 m | 4 m | 4 m |
| VR resolution at session entry | 75% | 75% | 65% | 55% | 45% |

The sun shadow map covers just what is on screen, as the sun sees it, so shadows stay
sharp when you drive and when the sun is low. Medium and Low give up MSAA for speed;
High and Ultra retain smooth edges and their existing detail. Lowest reduces the scene
resolution further and uses coarser shadows. Menus and on-screen controls stay sharp.
Street patterns and facade pictures stay on at every tier. Quieter streets have
fewer people; changing tiers lets surplus people leave out of sight.
At street level, people and cars beyond the close-detail ranges use their usual
instanced models. Your own avatar and the car you drive keep their close models
(the car within at least 24 m on every tier). The ranges are in `src/streetQuality.ts`.
Once something has switched to its close model, it keeps it until it is 15% further
away (`KEEP`), so something standing near the line doesn't flicker between the two.
The few large things switch at a base distance on Medium and below: trams at 57 m,
boats, ferries and funicular cars at 50 m, helicopters at 60 m and metro lanterns at 55 m.
On 23 November 2026 Ultra and High moved these further out, after players noticed the
detailed models appearing close to the camera.
Simpler tree branches keep the same leaf cards and crown outline. Grass placement
runs in short slices while you move, so checking the ground under a new patch does
not have to finish in one frame.
Low and Lowest use fewer triangles on ordinary surveyed terrain. On every tier the
ground's triangles are up to 8 m long where it is flat, and are split down to the
tier's spacing only where the terrain or the kerbs bend more than 3 cm off a straight
line (`groundFlat` in `src/streetQuality.ts`, `bender` in `src/ground.ts`).
At steep banks a short edge whose midpoint misses the ground by more than
12 cm can split again, down to 1 m spacing (2 m on Low and Lowest). Tile edges,
steps, road edges, bridge decks and tunnel floors keep their finer spacing; collision
heights do not change. Terrain spacing applies to newly built tiles, so an already
loaded tile keeps its mesh until it is rebuilt or the page reloads.
Auto, the default, starts where telemetry says the graphics chip usually ends up
(`AUTO_START` in `src/graphics.ts`: Lowest on Intel gen-9 and gen-12 integrated graphics
and Adreno 6xx phones, Low on Mali and older Adrenos, High on iPhones, iPads and newer
Adrenos), or else High (Medium on touch devices), and moves between tiers by how steady
the frames are, ignoring loading and tile builds; under half the frame rate it aims for,
it drops two tiers at once. On a computer without a touch screen, using WebGPU, it goes on
from High to Ultra when High's frames are steady and their work (the main thread's or the
GPU's, whichever is longer) takes under 10 ms; it tries that once a visit, as the change
rebuilds every lit shader (a short freeze each way). Touch devices, WebGL and VR stop at
High, and choosing Ultra still turns it on anywhere. On WebGPU it doesn't step down
when frames are slow only because they wait: when the browser or the screen holds the
game at 30 frames a second (Chrome's Energy Saver does), a frame whose work fits in
half the time stays at its tier.
When the game stays slow on Lowest (Auto has gone all the way down, or the player chose
Lowest), a card says so once per device, with tips for a phone or tablet (close other
apps, battery saver off, let it cool down) or for a computer. On a level the player chose
above Lowest, five windows in a row under 25 frames a second bring a card with a button
that switches to Auto (`SlowWatch` in `src/graphics.ts`, `slowHint` in `src/graphicswarning.ts`).
The start screen warns when the game will be slow before it begins: without the graphics
card, on the WebGL fallback (naming the reason where it is known: Chrome keeps WebGPU off
on Samsung's Xclipse phones, Firefox on some systems, Safari and iOS before 26), or on a
chip whose players mostly end up on Lowest (`AUTO_START`).
In VR, Auto aims for the headset's refresh rate (60 FPS when the browser does not
report one). It reduces street detail while you play. Headset resolution changes
on the next VR entry; changing the page's pixel ratio cannot resize an active XR
framebuffer.
Custom shows every switch the tiers set (sharpness, MSAA, sun and lamp shadows, light
effects, roof and street detail, how far the close-up models reach, the crowd) as its own
setting under the Graphics row. It starts from the level you were on, and some options go
past Ultra: the screen's full pixel ratio up to 3×, an 8192 sun shadow map (where the GPU
allows it) and close-up models reaching half as far again. Custom is kept in
`graphicsCustom`; code that asks for the tier sees Ultra. Custom's "People in the streets"
and "Moving cars" go from a quarter to double the usual numbers, or any factor up to 10×
typed in under Other. The crowd's buffers are made at the start, for double or the saved
factor if that's more; more people than that take a reload, and the settings say so (cars
change at once). The crowd scales only
the people beyond the first 150 round you, so a quiet street keeps its few and the busy
places thin out or fill up (where the cost is); cars count only those driving about (not buses, parked
cars or the police). Their cost is mostly simulation, from above as much as from the
street: each car about 45 µs a frame, each person about 3.5 µs, on an RTX 5060 Ti machine.
Every tier draws the sun's shadow map once 24 ms have passed since the last time and
keeps it between (`src/main.ts`): every other frame at 60 fps, every third at 120 Hz,
every frame at 40 fps and below, so a moving shadow trails its caster by at most one frame
where that doesn't show and never steps at low frame rates. It saved 7–9% of the main
thread in the street view. Custom's "Sun shadow updates" can draw it every frame instead;
a jump of the camera (a teleport, a new view) always draws it at once.
The tiers also set how far you see from the street (250 m on Lowest, 300 on Low, 400 on
Medium and High, 500 on Ultra; Custom up to 1000), anisotropic filtering (off on Lowest,
half on Low, as each texture was made on Medium and High, double on Ultra; Custom up to
16×; `src/textureQuality.ts` scales every texture's own amount, and Auto keeps the amount
it started with, as a change uploads the textures again), texture resolution (half on
Lowest, from the next start: the image files are the largest there are) and the ground
mesh in newly built tiles (4 m triangles on Low and Lowest, 2 m above; Custom down to 1 m).
Custom's "Street models from above" draws the street-level models (life-size people, close
car bodies, façade walls, ironwork, boats, lamps) in the overhead view as well while it is
zoomed in (camera up to 180 m), reaching from the ground in the middle of the view across
the screen (up to 140 m); the sky, haze, trees to stand under, grass and motion blur stay
at eye level only.
`?graphics=auto|ultra|high|medium|low|lowest|custom` overrides it for one visit; `?dpr=1` fixes
only the pixel ratio. The Water setting turns on waves, sun glitter and lamp reflections on
the river (`src/webgpu/water.ts`; WebGPU only, not on Lowest; on by default from Low
through Ultra; `?water=on|off` for one visit). Small ponds and park basins with a
complete outline inside a tile get gentler ripples and keep their rain rings.

From street level, the Vltava carries short wind ripples across a longer swell.
Along the central river, neighbouring water-level panoramas supply the actual
banks. Each photograph has a depth view so the reflection shifts with the
camera. Moving boats and bridge piers meet their reflections at the waterline
on Medium and above. Only these objects and the bridge slabs go into a small
cached reflection, refreshed while river water is on screen. The overhead view
and headset keep the original water. Rebuild the atlas and station positions
from the Prague map with `uv run river_reflections.py` in `pipeline/`.

Every pixel ends with the same tone curve at every tier but Lowest (`src/grade.ts`): a
filmic curve per channel (Krzysztof Narkowicz's fit to the ACES curve, with a softer toe)
and a little less saturation, more of it taken from bright colours. Sunlit stone sits on
the straight middle of the curve, so a roof's sunny and shaded slopes stay apart and shade
is properly dark. The numbers are in one place for the WebGPU tone-mapping node
(`src/webgpu/grade.ts`), the old renderer's GLSL and the curve undone for colours meant for
the screen (fog, rain, smoke). `?grade=old` brings back the curve before it (an extended
Reinhard, under which everything sunlit sat on the shoulder and read as flat).

Over the curve lies a look that changes with the hour and the weather (`lookAt` in
`src/grade.ts`; WebGPU only, at every tier with the curve): the dark end of the picture
is tinted one way and the light end another, colours are made a little stronger or weaker
and the middle steepened. Broad daylight is close to neutral; a low sun has warmer
lights over cooler shade; dusk and dawn are bluer; night is blue in the dark with warm
lamplight; under cloud, in rain, snow or mist the colours are weaker and flatter. All
within a few per cent. `?look=off` leaves it out. The developer panel's Picture tab has
sliders for trying other amounts (`GRADE_TUNE` in `src/grade.ts`): Brightness (the
exposure), Mood of the hour (how strongly the look is laid on), Colour and Contrast. All
but Brightness work through the look, so they need WebGPU.

On High and Ultra the frame goes through one more pass (`src/webgpu/post.ts`, three.js's
`RenderPipeline`): the scene is drawn to a target of its own, what is brighter than a
threshold spills light round itself (bloom: by day only glints and the brightest plaster,
at night the lamps' pools, lit windows and headlights), then the tone curve runs and the
corners are darkened (the Picture tab's Dark corners slider defaults to 4× the original
16% shading and ranges from 0 to 12; `VIGNETTE_TUNE` in `src/post.ts`). Above 6.25×,
the darkest corners reach black and the shading spreads inward. The Picture tab also
offers Top grad · hard edge and Top grad · soft edge (`GRAD_TUNE`): neutral darkening
from the top, with a short transition near the middle or a broad fade downwards.
Both default to 0 (off), can be combined, and use the same High/Ultra output pass.
Picture adjustments are saved in this browser; Reset restores these defaults.
The bloom's first copy is a quarter of the picture's width.
`?post=on|off` overrides the tier for one visit.

Driving faster than about 20 km/h in first or third person, that pass also blurs the picture
along the way the street moves across it (full strength from about 60 km/h, as if the
shutter were open for 16 ms; the longest smear is 4.5 % of the picture's height): from the
picture's depth and the vehicle's speed it works out where each point was a moment
before and reads the picture eight times along that line. Your own vehicle and the road
far ahead stay sharp, and turning the camera blurs nothing. Other traffic is smeared as
if it stood still, so a car keeping pace beside you is blurred too. It can be turned off
in Settings (Motion blur when driving); `?motionblur=off` does so for one visit and
`=full` gives its full strength at any speed. The developer panel's Picture tab has a
Motion blur slider (0× to 4×, `BLUR_TUNE` in `src/post.ts`) for trying other
amounts. Not on foot, from above, on Medium and
below, or with the WebGL renderer.

Photo mode (<kbd>C</kbd>, `src/photo.ts`) stops the game, clears the screen of everything
but the picture and frees the camera: drag to move, scroll to zoom, right-drag or the
sliders to tilt and turn, and a slider for the hour. "Save picture" downloads the canvas at
its full size as a PNG. The button waits for the phone to finish encoding the picture.
<kbd>H</kbd> hides the bar. <kbd>C</kbd> or <kbd>Esc</kbd> goes
back, and the clock returns to what it was. It is the developer panel's free camera
(`t.cam`) with the game paused. WebGL keeps MSAA on at every tier because it cannot change
that without a new renderer.

## Art direction

<!-- read_when: designing or reviewing vehicles, buildings, vegetation, street furniture or lighting for either camera -->

**Top-down.** Judge the street at normal driving zoom, in motion. Coming up to a junction,
you should be able to follow the kerb, spot a pedestrian and tell which way a van is facing.
Give each object a distinctive outline and a few broad areas of colour. On the dustcart,
the orange cab and the black hose curled over the pale steel cover identify it from above.
A roofline and its cast shadow can do much of the work of describing a building. Keep
paving distinct from asphalt, and soften fine patterns if they shimmer as the camera moves.

**First person.** Aim for a street that looks real from the pavement. Work from photographs
of the Prague place or vehicle, starting with proportions and how the parts fit together.
At a building entrance, model the depth of the doorway and the step where it meets the
pavement. On a vehicle, spend detail where the player can see through, around
or into something. The ambulance windscreen reveals the seats and steering wheel. Its
headlamps have reflectors behind clear covers, with the beam starting at the lamp. Rubber,
glass and painted metal should respond differently to the same light. Use local service
colours and markings for recognition. Leave manufacturer badges off or invent one.

Car body panels render from both sides, and a closed dark underside fills the floor
and engine bay in both close and distant models, so rolled cars do not reveal the street
through their bodywork. Windows retain their separate glass treatment.

**Choosing the model.** Use one model when it looks right in both views. If a close-up needs
a cab interior or recessed lights, put that geometry on a separate street model so the
overhead view stays light. Both versions of a vehicle should agree on its footprint,
livery, lamp positions and damage. Check the same subject from above and on foot in
`?fps`, walking around it to catch details that look convincing from only one angle.
Check emergency lights in full daylight as well as after dark. At the peak of a flash,
the LED face looks nearly white and the colour shows around its edges. On the
ambulance, the red and blue flashes are visible on both the roof and the grille.

Near a junction of named streets, look up for Prague’s red enamel street plates.
The name follows the street parallel to the wall. The smaller line gives the
cadastral area and the Prague 1–10 borough from RÚIAN. The game infers a mounting
point on clear plaster near the corner. When a wide opening fills the end of the
wall, the plate can sit on the plaster between the first two bays. The curved face, proportions and enamel
border follow the examples in [IPR’s Pražský uličník](https://prazskyulicnik.az.iprpraha.cz/clanky/vyvoj-oznaceni-ulic-v-terenu).
The map supplies the names, while individual sign positions are approximate.

Beside a house door, at head height, hang the house's two numbers: the red conscription
number (číslo popisné) above the blue street number (číslo orientační). They are the
address's own, from RÚIAN through OpenStreetMap (`pipeline/build_addresses.py` →
`addresses.json` and `addresses/`, 174,066 in `praha`, split into 500 m cells loaded as
walls come close; `src/houseNumbers.ts`). As with shops, a ray from the address's street
to its point finds the wall, and the plates go by its nearest house door. A door no
address reaches has no plates rather than made-up numbers; a map without the files has
none. The other side of the door has the flats' bell panel: steel, a speaker and a
column of name strips and buttons (inferred, `cellShape` in `src/map/streetFacade.ts`).
Under the numbers, where the wall has room, is the steel door of the house's gas main
(yellow) or its electricity meters (grey), above the plinth (`utilityDoor`). Where
OpenStreetMap maps a memorial plaque, a stone or bronze tablet hangs on the nearest clear
plaster at about head height (`plaqueMounts`, `src/plaques.ts`); its engraving is only
lines, not the real inscription. The brass Stolpersteine lie in the pavement where they
are mapped (street furniture, `docs/furniture.md`).
The traffic signs stand on grey posts by the kerb, or hang from a house front where there is
no pavement, inferred from OSM's rules: one-way streets, give way, crossings (lit boxes
where IPR's survey has a powered sign), zones, speed and vehicle limits and turn bans; the
lanes before a junction have their painted arrows. On the main roads, arrow plates at the
junctions, and boards or gantries over the lanes before them, show where each way leads
(`docs/traffic-signs.md`).
A tram stop island (a long, narrow surveyed pavement with the tracks along one side and
the cars' lane along the other) has a red-and-white keep-right board (Z 4a) on the nose
the cars come up to, and, where the carriageway in front (asphalt or setts) is clear of crossings, a tapered
hatched wedge (V 13a) from the line along the tracks out to the island's kerb
(`src/tramIslands.ts`; `?noislandboards` leaves the boards out).
At a tram stop without an island, where the passengers step off into the cars' lane
between the track and the kerb, that lane is painted for the length of a tram behind the
stop: a solid line along the track, a white zigzag out to just short of the kerb, and TRAM
across the lane at each end (`src/tramStopPaint.ts`; Vítězná at Újezd). The lane may be
as narrow as 1.5 m, where the cars go partly on the rails. While a tram stands at such a
stop, the cars stop behind it (no-entry spots in the lane, kind `stop`, in `src/main.ts`)
and the people waiting walk across to its doors (scenario `tram-stop-lane`). A tile worker
finds the islands and the lanes (`tramPaint` job). `node scripts/survey-tram-stops.mjs`
lists all of them across the map, with a link to each for checking against the aerial photo.
On a two-way street with tram tracks in its carriageway, the cars' lane keeps a car clear
of a tram wherever there's 2.4 m or more between the tram's side and the carriageway's
edge (less its parking), in the middle of that room (`src/tramLanes.ts`, from the
surveyed carriageway; `?nobesidetrams` turns it off). On Vítězná the cars now drive past
the trams between them and the kerb rather than on the rail; where the street is
narrower they keep to the rails and wait behind a tram as before.
Higher up, once in a while a satellite dish hangs beside a window, more on functionalist
and panel fronts (`satelliteDish`). Wall air conditioners are modelled (`airConditioner`)
but hidden for now, being rarely seen in Prague (`SHOW_AIR_CONDITIONERS`).
On about a fifth of the first-floor windows of older houses stands a box of red and white
geraniums (`windowBox`); while the trees are bare it holds only earth.

Look up a house front to its roofline. Windows stop where a whole one no longer fits:
under a gable (a štít), a sloping parapet or a step in the roof the wall is bare plaster,
and nothing lights up there at night. The game measures the top of every wall bay by
bay; which bays have windows at all is still inferred, as before
(`windowRows` and `splitWindowRows` in `src/facades.ts`).

From Advent to Epiphany (day 330 of the year to 6 January) garlands of warm bulbs hang
across the old town's shopping streets every 14 m, from house front to house front where
the street is 5–30 m wide: Na Příkopě, Celetná, Karlova, Pařížská, Národní and the rest of
`FESTIVE` (`src/christmasLights.ts`; `Season.festive`, shared as `SEASON.w`). They glow
after dark. Václavské náměstí is too wide for them.

For the same weeks a 22 m spruce stands on the Old Town Square, east of the Marian column,
a 15 m one in the lower half of Václavské náměstí, a 14 m one before St Ludmila's on
náměstí Míru and a 12 m one before the church on náměstí Jiřího z Poděbrad
(`src/christmasTree.ts`): strings of warm lights from the top down, red and gold baubles, a
star, and a board fence round its foot. People and cars can't pass through the fence. After
dark the lights glow and warm the paving round the tree. The exact spots and heights
are estimates, since the city moves the trees a little every year; more trees go in the `TREES`
list at the top of that file.

On Václavské náměstí the street trees within 70 m of the tree carry lights in their bare
crowns as well (`lit` in `TREES`; bulbs scattered where the twigs are, lit with the tree's and
drawn only after dark).

Each tree has its Christmas market: two rows of three to six wooden stalls beside it
(`src/christmasMarket.ts`, the `stalls` of a tree in `TREES`), set clear of the square's
footpaths so that passers-by and tour groups keep their ways; on the Old Town Square and
Václavské náměstí a path runs between the two rows. A stall is a framed plank hut 3 m wide with
its gable to the customers: corner posts and a sill, an open counter on brackets, a
shingled roof on rafters with barge boards, fir along its front edges and over the
counter, bulbs and a star, and a lettered sign in the gable. The timber, shingles, the
goods on its back wall and the signs are textures (`assets/market/`, generated with
Codex and packed by `build.py` into `public/market-*.webp`); the tree's fence uses the
same timber. A stall sells gingerbread, hot drinks (its stove pipe steams above the roof,
as the chimneys do), glass tree ornaments or wooden toys and candles, shows those and one
other trade's goods on its back wall, and hangs or sets out some of them in the round,
under a lamp on its flex.
They are solid, after dark they are lit from inside and by the
street lamps, and snow lies on their roofs and on the tree's boughs. From ten in the
morning till ten at night a seller stands behind each counter, and passers-by stop there
for half a minute or so and walk on (`src/marketCustomers.ts`), more of them at the busier
squares. The markets are
held there every Advent; the number of stalls and where each stands are made up.

All year, about a third of the main roads' arm lamp posts fly a banner (`src/lampBanners.ts`):
a 0.75 × 2.2 m cloth on two rods, standing out from the pole towards the road so that it
faces whoever comes along the street, in one made-up design a 120 m stretch (the city's
colours, an exhibition, a music festival, a museum), drawn with the poles near you. The
festival's cloth follows the calendar (`bannerSeason`): a summer festival from May to
September, a concert season for the rest of the year, and from Advent to Epiphany the
Christmas markets; the exhibition's dates change with it.

Stand under a street tree on a windy day. The boughs and sprays lean with the wind and
swing back, in gusts that pass from tree to tree, about three times as hard in a storm.
Towards sunset or dawn, look along the river at the sun: the horizon there is orange
and the clouds on that side are lit warm, with only a blush on the opposite side.

At street level on WebGPU and WebGL, look for bookshelves, bread baskets, flowers,
ceramics, espresso counters, wine racks, clothing rails and pharmacy shelves, and the
plainer rooms most streets are full of: a phone shop, an office, a hair salon, a corner
grocery, a nail studio, an appliance shop, an empty unit being done up (only where no
mapped shop is), an optician, shoes, a butcher, a jeweller and a sports shop
(`STOCK_SIGNS` in `src/facadeFinishes.ts`; the trades' pictures in `src/mappedFrontages.ts`).
The stock keeps its size across different window widths, including in covered passages.
Look through the glass from the side to see the walls
and floor behind the window frame. Adjacent bays share a display and some
stay lit after dark. Where OpenStreetMap has a shop, café, restaurant or pub on the
ground floor, the bay in front of it becomes a shopfront with a Czech word for its
trade on the fascia (KAVÁRNA, LÉKÁRNA, POTRAVINY …) and matching stock when artwork
exists for that trade (`pipeline/build_shops.py` → `shops.json`,
`src/mappedFrontages.ts`; 11,374 in `praha`). Other bays are inferred as before. A
map without the file has only inferred shops. On WebGPU a mapped shop's fascia and
projecting sign carry its own name from OpenStreetMap (`name`, else `brand`; 10,499 of
them in `praha`), drawn once on a canvas as a painted board, a plastic lightbox, a neon,
lit channel letters or an exchange office's yellow box (`src/shopSigns.ts`), chosen by
the trade and the name, and copied into a slot of a 2048 × 2048 atlas with its mip
levels. A slot is shared by every shop of that name and trade, held while a wall uses it
and reused oldest first; when the 63 slots are taken, and on WebGL, the sign keeps its
trade's word. After dark such a sign lights what its template says (the box, the letters,
the tube) until the hour the shop closes, from `opening_hours` (`closes_at` in
`build_shops.py`; a guess by trade where OSM has none, `closingHour`). The stock and
joinery are imagined for the game. On WebGPU many windows also carry film or paper
(`windowFilm` in `src/webgpu/buildings.ts`): a frosted band with the shop's own sign printed
in it, a frosted lower half, one or two sale or opening banners (`BANNERS` in
`src/shopSigns.ts`), a big poster of the shop's sign over a field of its colour, the trade's
word in white vinyl across the top of the glass (shops the map doesn't know), card and
opening-hours stickers by the door, and in empty windows brown paper with a banner to let.
About one window in eight is left clear. A mapped shop's display stays lit and its shutter up after dark only until
it closes. Pharmacies, pubs, restaurants,
cafés, banks and exchange offices, and about half the other mapped shops with a word,
also hang a sign out from the wall at the edge of their bay, lettered with the same word
on both faces (`projectingSign` in `src/map/streetFacade.ts`). After dark the shops
that have closed for the night mostly have their roller shutters down: ribbed grey
steel over the window (`shutter` in `src/streetFacadeGL.ts`, `shopShutter` in
`src/webgpu/buildings.ts`). About half the mapped cafés, bakeries, restaurants and pubs put a
chalkboard with their word out on the pavement (`chalkboard`), and a third of the shops
have a red alarm box high on the wall (`alarmBox`).
Low on the house fronts there is graffiti (WebGPU, with street dirt on; `wallTags` in
`src/webgpu/buildings.ts`): tags at writing height in black, silver, white, red, blue,
green or magenta, some fresh and some faded, here and there a two-metre throw-up with a
pale fill and a dark outline, and the paler rectangle where an older one was rolled over
with paint. A shop's roller shutter, once it is down, collects more of them than the
wall beside it. The hands come from `public/street-tags.webp` (32 tags and five throw-ups,
made-up words). Which walls get them is inferred, since no map says: a broad noise over
the town leaves whole streets clean and covers others, and each wall has its own luck.
In daylight from 08:00 to 18:00, look outside mapped florists for buckets of cut flowers
and outside greengrocers for crates of fruit. They stand beside the entrance where
there is still room to walk past. On Saturdays there are also seasonal farmers' markets
on Náplavka and at Kulaťák from 08:00 until 14:00. See [Street furniture](furniture.md)
for the markets, public bistro chairs, parcel lockers and clothing-collection bins.

Under window sills the wall carries the dirt that rain washes off the sill's two ends: a
dark run under each end, a metre or so long, wider and fainter on the way down, and a
faint wash between them (WebGPU, with street dirt on; `sillRuns` in
`src/webgpu/buildings.ts`). Where the runs go is baked from each window picture's
measured opening into the blue channel of `street-facade-masks.webp`
(`assets/facades/openings.py`, `runs`); the shader gives them to about two columns of
windows in three, more in the same grimy parts of town that have more graffiti.

Arched timber portals sit further back, with a meeting stile, a stone landing
and enough steps to reach the threshold from the pavement.

Mapped foot passages continue through the ground floors of buildings. At U Nováků
on Vodičkova you can walk off the pavement, past the display cases, and back
out again. The openings follow the same route and width as the walking grid.
Listen at the threshold. Rain on the pavement gets quieter inside, the city's
high frequencies soften and your footsteps pick up two short wall reflections.
Nearby walkers put away their umbrellas under cover. On foot in first person,
people step aside as you approach or wait in a narrow doorway until you clear it.
Where passages meet, the corridor walls stop at the junction. The ceiling and floor
follow the terrain and end at the building's wall. The fixtures, finishes and
display cases are inferred scenery. Nearby interiors are built by an optional
tile-worker job and released on returning overhead.

Streets mapped through a building (`tunnel=building_passage`, a průjezd) get an
arched opening and a vault over plastered walls on a stone plinth, with a stone
surround at each end and a lantern under the crown. A pavement mapped beside the road under the
same arch widens that arch, but the vault stays inside the houses the road runs
through, so it doesn't spill onto a neighbour's pavement where OSM's outlines overlap
the street. Two roads either side of a pillar stay two arches.
The standard vault and finishes are inferred from the mapped pedestrian or road passage.

At Křižovnické náměstí, the two road and tram arches over Smetanovo nábřeží
have a shared masonry pier. Alongside them, a separate pedestrian route runs
from Novotného lávka through the Karlovy lázně block to the square. Between its
shop windows are recessed doors, display cases and souvenir racks beneath a
shallow tiled ceiling. Both Prague maps fit the pavement inside the passage to
the same grade and retain their own road and tram routes. Rebuild the model from
IPR sheet `BD3_Prah_7-1.gml` with
`uv run --project pipeline python assets/smetanovo/build.py`.
[Passage credits](../assets/SOURCES.md#smetanovo-nábřeží-and-křižovnické-náměstí)

On the approach to Letenská from Malostranské náměstí, the three passages through
Oettingenský palác have their own model. On the right, pedestrians go through an
arched doorway, cross a small open courtyard and pass under the east wing. The
middle carriageway has a square-headed entrance on Josefská and a vaulted ceiling
inside. On the left, the tram follows the rails beside St Thomas, under a narrow
arch, through an open stretch and under the connecting gallery. The two maps
share the palace exterior, interior walls and collision outlines. To rebuild them
from cached IPR sheet `BD3_Prah_7-1.gml`, run
`uv run --project pipeline python assets/letenska/build.py`.
[Landmark sources](../assets/SOURCES.md#letenská-passages)

A mapped passage often stops short of the façade, and a tile's copy of it stops at
the tile's edge. Its loose ends are carried on until they leave the building (up to
8 m, or 25 m from a tile's edge), so both ends open. Cutting the opening also
records where IPR's walls cross the passage, and the lining ends there rather than
at OSM's outline, which can be metres out where upper floors overhang the street
(`src/map/passageOpenings.ts`, `src/map/passageLining.ts`). See
`scenarios/covered-passage.ts`, `scenarios/josefska-gateway.ts` and
`scripts/check-passage-openings.mjs`.

Look down on Seminářská to see the cast lids and storm drains at their survey
positions. Nearby manholes have worn raised patterns and lifting slots, drain
grates have a recessed bed between the bars, and small hydrant covers carry an
H. The casting design is inferred. The close models follow the slope and
reuse four instance batches. Overhead and on Lowest, the ground marks remain.

The fire engine shows its roof ladder and hose rack from above. Within the close-car range on foot (the graphics table),
you can see through the crew cab, read the rear pump gauges and follow a firefighter’s
hose to the coupling beside the lockers. Two marked police cars share patrol and pursuit
duties. The silver response estate has yellow wing markings and roof rails. The white
municipal saloon carries a navy stripe with “Městská policie” on the front doors.

A tram or bus stop keeps its blue pictogram visible from above. On foot the same spot
has an upright red frame. You can read the stop name, line numbers and printed route
diagrams from either approach along the pavement. At metro entrances a four-sided
lantern gives the line letters, with the station name and neighbouring stops below it.
At a pedestrian crossing, the red standing figure and the green walking figure share
the same signal phase as the overhead light.

### Vehicle models at street level

Within the close-car range of the camera (the graphics table), the bus and minibus have separate panes in their doors
and windows. You can see the aisle, red seats, yellow rails and driver's controls.
The day cab, sleeper and low-entry dustcart have glazed cabins, seats,
instruments and mirrors. The dustcart’s two bin lifts and ribbed crew steps
line up with the collection round. Its curved trough and hanging rubber flaps
are fixed parts of the mesh. The fire engine’s cab has a bowed windscreen
and two pairs of steps. Its side outlet meets the working hose at the same
point on the body. Bicycles and motorbikes gain rims,
spokes and chain drives. Shared bikes keep their operator's paint and couriers
keep their delivery boxes.

From the bank you can see into the cruise boat's saloon and the ferry's wheelhouse.
The sightseeing boats have flared bows, rounded sterns and a Czech ensign. Close to
the boat, the timber deck, mooring fittings and raked windscreen come into view.
The skipper and four seated passengers share one mesh inside the cabin. From the
far bank, the illuminated saloon windows remain separated by their sash posts.
The Žofín swan has a low-sided white hull, a black rubbing strip and a recurved
neck with a yellow-orange bill. At the bank you can see the moulded bench, pedals
and steering lever. [Slovanka rental photo](https://www.slovanka.net/images/foto/7.jpg)

Petřín's two numbered cars have a continuous white shell around panoramic side
windows and roof glass. Four stepped landings follow the hill inside. In street
view, within 50 m (further on High and Ultra), the glass reveals the handrails, timber perches and door sills.
The NH hotel line has its own small red cabin. [DPP photographs of the 2026 cars](https://www.dpp.cz/en/company/news/detail/342_3462-petrin-funicular-returns-prague-public-transit-company-launches-fourth-generation-cars)

Both helicopter liveries use the same four-seat cockpit, visible within 60 m (further on High and Ultra).
The metro ride uses its overhead cutaway camera.

## Playing

- On foot, the yellow ring stays visible from above when you walk under trees.
  When driving, a yellow outline shows where foliage covers your car.
- If you get stuck against a tree, hold the accelerator or reverse. After about a
  second of barely moving, your car can pass that trunk until it clears it.
- Tank controls on foot and in the car: W/S forwards and back, A/D turn, Shift
  runs, Space is the handbrake. E gets into the nearest car, including one driving
  past (its driver runs off). R puts the car back on the road. Scroll zooms; the
  top-down camera starts close on foot, pulls back slightly when you get in, and
  rises with speed up to a limit. The handbrake in a turn locks the back wheels and
  swings the tail out: the nose comes round while the car slides on the way it was
  going, and the slide eases off a moment after you let go (longer with the gas held
  in a rear-wheel-drive car). On a wet road a brisk turn drifts a little wide, and on
  snow not yet cleared from the streets clearly more. Braking hard, the handbrake and sliding round a
  corner leave dark tyre marks that fade after a minute (`src/skids.ts`); so do the
  police and cars sent skidding by a crash.
- **Car handling.** Each camera view has its own handling (`carHandling` in `src/streetView.ts`):
  overhead, cars drive with **Arcade** by default, and in first and third person and in VR with
  **Physical** (below). Settings → Car handling offers **Arcade** and **Physical**
  for the view you're in. Each view's choice is remembered between
  games (`carHandling.<view>` in the browser's storage; an older single `carHandling` pick still
  stands for the three street views) and takes effect on the next driving step. It applies to
  the car, van or pickup you drive, including taxis and patrol cars. Heavy vehicles
  and AI drivers use the simpler steering model. Two-wheelers have their own handling (below).
  With Physical selected, feed in the steering as you approach a bend. Braking or
  accelerating hard leaves the tyres less grip for turning. A short handbrake pull
  lets the tail step out. Release it and unwind the steering to catch the slide.
  Holding the opposite pedal brakes first, then selects the other direction after a
  brief stop. Under power the nose rises, under braking it dips, and the body
  leans outwards in a turn while the wheels follow the road. Vans and SUVs lean
  more than saloons. The chase camera follows some of the car's momentum in a slide.
  Saved Advanced choices migrate to Physical. The `street-handling` scene checks
  selecting Arcade and Physical independently for each camera.
- **Physical handling** (Settings → Car handling → **Physical**, `src/physicalHandling.ts`).
  Cars, vans and pickups drive as a rigid body with all six degrees
  of freedom on four sprung wheels, stepped 240 times a second. Gravity, a spring and
  damper at each corner, an anti-roll bar per axle and each tyre's grip where it touches
  the road do everything; nothing about a slide, a lean or a rollover is scripted.
  - *Tyres.* Grip rises with slip to a peak and falls away as the tyre slides (to 0.76
    of the peak at the front, 0.95 at the back, so cars understeer at the limit and a
    slide at the back builds gradually). Driving and braking spend grip a tyre needs for
    turning. The brakes have ABS; the handbrake locks the rear wheels. An open
    differential splits the drive evenly, so a lifted inside wheel spins. A front-drive
    car pushes wide under power, a rear-drive one can be steered on the throttle, and
    lifting off in a fast bend lets the tail come round a little.
  - *Catching a slide.* Countersteering opens up more steering travel and responds
    faster while the car is sliding forwards, so a moderate handbrake slide can be
    caught without losing most of its speed. Normal turns keep their speed-limited
    steering. Release the handbrake and steer into the slide; a long pull can still
    spin the car.
  - *Rain and snow.* Physical handling reduces grip by 15% on fully wet roads and
    up to 27% in fresh snow, before each car's weather sensitivity. Cleared streets
    regain some of that grip. Traction control gradually limits engine force as
    grip falls, leaving the tyres room to steer under full throttle. Slippery roads
    still mean slower acceleration, longer stops and less grip in hard turns;
    the handbrake can still start a slide.
  - *Weight transfer.* The forces act at the road and the mass sits higher, so load
    moves to the outside tyres in a bend, the rear under power and the front under
    braking. The body leans 4–5° per g in a saloon and more in a van. In a hard
    enough swerve the inside wheels lift: a van thrown from lock to lock at 50 km/h goes
    up on two wheels and comes down, at 75 it goes over. Saloons, SUVs and pickups
    stay on their wheels on flat dry tarmac.
  - *Kerbs and the body.* A tyre sliding sideways into a kerb is stopped at the
    kerb's height, below the centre of mass. On a 14 cm kerb a saloon stays upright at
    15 km/h across, lands on its side at 40 and rolls right over at 60; a van goes over
    from about 25. Twenty points on the sills, bumpers, shoulders and roof land on the
    road and scrape along it, so ramps and crests throw it into the air and a
    tumble ends wherever it ends. Each hard landing of the body is heard, dents and
    damages it and knocks you about.
  - *The flat game.* Walls, posts and other cars still push the car on the map
    (`Car.move`, `collideBodies`); the physics takes their push as an impulse at bumper
    height, so a van hitting a wall dives onto its nose. Once a car lies still on its
    side or roof it is handed to `Rollover` as an ordinary overturned car (`Rollover.lying`).
    A car you jump out of keeps its physics until it is back on its wheels.
  - *Bridge parapets.* A bridge's parapet is a metre of stone the body meets in all
    three dimensions (`TileWorld.rimAt`): any wheel or point of the body (its outline
    every 35 cm at the sills, bumpers, shoulders and roof) below its top is stopped
    against it, and one above goes on over it, resting on the top if it gets no further.
    Driven into, even head on at 60 km/h, a car bounces off; one tumbling or thrown
    high enough goes over the edge and falls. It keeps to the deck's level until it has
    fallen below the deck, and the chase camera follows the body down. Onto dry ground a
    long drop damages the car and, from 8 m, hurts you (35 m is fatal). Into the river
    it's back on the deck where it last stood on its wheels, as on foot. Arcade
    handling still bounces off the parapet as off any wall. The `bridge-overboard`
    scene checks it on most Legií.
  - *Drawing.* The body takes its pose straight from the physics. On the street model
    each wheel moves in its arch with its own suspension travel (`WHEEL_LEVEL`,
    `WHEEL_SHIFT` and the diagonal twist); the shadow stays on the ground.
  `node scripts/check-physical-handling.mjs` (`-v` for the numbers) covers launches, stops, understeer, the
  handbrake, roll, frame rates, hills, kerb trips, swerves, a jump, a wall and the
  handoffs; the `physical-handling` scene checks it in-game.
- **Rollovers** (`src/rollover.ts`). With Arcade handling, the vehicle you're driving
  stays upright in crashes and when sliding across kerbs. For AI vehicles, a car, van, bus or lorry rolls over when its
  wheels are stopped while it slides sideways: up a kerb at about 32 km/h across (a van
  at about 25; in practice in a fast handbrake slide, since the tyres soon scrub off any
  other sideways slide), into a wall or post at about 55 km/h across, or hit hard in
  the side by something much heavier (a bus at 60 km/h tips a saloon; another saloon
  would need about 100). The thresholds are multiples of the bare trip speed
  (`tripSpeed`, about 21 km/h for a saloon) in `Car.update` and `Car.jolted`.
  The car's cross-section then turns about whichever corner is on the road, and it comes
  to rest on its wheels again, on its side or on its roof, a little further across.
  Each landing on a new corner is heard, shakes the view and hurts you a little.
  Nobody drives or gets into an overturned car; you climb out with E, without the door.
  Drivers stay seated when a collision knocks their car out of traffic; taking the
  damaged car still makes its driver get out, and fire makes them flee.
  Any car, van or bus can roll except one still in the traffic, which leaves the traffic
  when it's hit hard. A police car, fire engine or ambulance that rolls is out of action
  for good: it drops out of the chase or the call, its lights go out, and its crew stays
  belted in rather than climbing out (at street level the windows read as dark, so you
  can't see them). Two-wheelers fall over as before. The `rollover` and
  `police-rollover` scenes check it. With Physical handling these thresholds don't apply
  to your car: the physics trips it over or doesn't (above).
- In the car, holding Shift is lane assist (`src/assist.ts`): it steers along your
  lane, and A/D then pick the turn at the next junction instead of steering. It also
  keeps you to the street's speed limit (OSM `maxspeed`, else 50 km/h in town, 70 on
  trunk roads, 80 on motorways): the gas fades out at the limit, and faster than that
  the car eases down to it. To drive faster, let go of Shift. With directions on (below),
  it takes their turns at junctions unless you press A or D.
- **Directions** (`src/satnav.ts`): press N (or the map button in the top right corner,
  or tap the directions card) to open the map of Prague, tap a street and "Drive here".
  While you drive, the quickest way by car (by time, along one-way streets) is painted
  on the road ahead in blue, with moving arrows, and the HUD shows the next turn, the
  street it leads into and how far there is to go; a blue pillar marks the spot. With
  no spot picked, the way leads to where the job wants you, in the job's green. The
  game waits while the map is open. The streets are only known as far as they have
  loaded (a few hundred metres round a parked car, about a kilometre once you drive
  and the view widens), so the way to somewhere further off runs to
  the loaded street that looks quickest from there and is worked out again as more of
  the city arrives, and whenever you leave it for a second or so. Reaching the spot
  ("You have arrived") ends the directions; "Stop navigating" on the map ends them
  sooner, the job's too until its next stop. On foot the card only says where you're
  headed. `node scripts/check-satnav.mjs` checks the routing offline on the real map;
  in the test API, `t.nav()` reads the way shown and `t.navTo(lat, lon)` picks a spot.
- **Walking directions.** In first person, open the map with N, choose a spot and
  select **Walk here**. The minimap traces a route along the pedestrian network,
  including paths, passages and stairs. The directions card shows the next turn.
  A pin behind a wall leads to the nearest footpath. For a distant destination
  the route extends as the streets ahead load. Getting
  into a car switches the same pin to driving directions. Getting out resumes the walk.

- **Indicators** (`src/blinkers.ts`): disabled by default. Enable **Show navigation
  indicator glows** in the developer panel's Driving → Vehicle section to try them
  until the page reloads. With directions on, your car's indicators flash
  amber on their own from about 4 s (at least 35 m) before each turn until you're
  through it, to the left for turning round. Glows over the car's corners, as its own
  lamps are drawn in its shader. These glows appear only in the overhead view;
  first- and third-person views leave them hidden until the models have proper indicators.
- **Minimap** (`src/minimap.ts`): a round map under the corner buttons, north up, about
  560 m round you: the streets you can drive (as far as they've loaded), the way the
  directions give, where it leads, the job's spot and the police. A click opens the big
  map; Settings, Minimap, turns it off.
- **Metro**: the M signs are the real entrances. Press E at one to go down, pick a
  station on any line (W/S, A/D for the line, E to go, or tap), and the ride plays out
  on the line's map: the wait for a train, the stations going by, a change of line
  where you need one, with the clock moving on by the real times (`src/metro.ts`).
  Meanwhile the view follows your train along the real track, deep under the streets
  and seen through a hole in the ground as in a road tunnel (`src/underground.ts`):
  the line's two tunnels, a platform at each station with the line's colour on its
  walls, the train pulling in and stopping, the station's name as it stands there.
  It slows down while the map ahead loads; E skips to the end. You come up at an entrance of that station, and the police have
  lost you: completing the ride clears all wanted stars, including when skipped. After midnight the metro is shut until about five.
- **Trains on the inner ring**: the railway stations round the centre (Smíchov, hlavní
  nádraží, Masarykovo, Vršovice, Eden, Libeň, Vysočany, Holešovice, Bubny, Výstaviště,
  Dejvice, Podbaba, Krč, Kačerov, Zlíchov) have signs with a train on them, and the
  metro's screen has a Trains tab listing them. A trip can mix the S- and R-trains and the
  metro, changing between lines where they meet or walking between a railway station and
  the metro beside it (hlavní nádraží, Smíchov, Holešovice, Vysočany, Bubny, Masarykovo,
  Dejvice, Kačerov), by the timetable's waits and travel times. The view follows your
  train along the real rails, over bridges and viaducts on their decks, and through the
  Vinohrady and Vítkov tunnels as the metro is shown, through a hole in the ground. The
  trains run in the open, so a ride with a train in it doesn't lose the police: your
  wanted stars stay. Tickets and inspectors work as on the metro. Trains are seen only on
  your own ride, from above, for now (`src/metro.ts`, `src/railTrain.ts`).
- **Funiculars**: the Petřín funicular's two cars run on one cable from Újezd up to
  Petřín, one going up as the other comes down, and pass each other at Nebozízek,
  where both stop; from 7:00 to 22:00 a car leaves each end every four minutes or so.
  The NH hotel's little one on Mrázovka has a single cabin, free to ride in its opening
  hours (10:30–11:30, 15:00–18:00, 22:00–24:00). Where the cars are follows from the
  game's clock (`src/funicular.ts`). Press E beside a car standing at a station to get
  in; hold Shift to speed the ride up, and E gets you out at any station. Nobody walks
  or drives through a car: people are pushed aside (knocked over by one coming at
  them), and cars bounce off.
- **Parts of town**: the street you're in shows top left; come into another part of
  town (Smíchov, Malá Strana, Vinohrady…) and its name comes up as a large title for a
  few seconds, as does the one you start in (`src/districts.ts`). You have to be 30 m
  into it, and a name doesn't come up again within a minute and a half, so a street
  along the boundary doesn't keep showing titles.
- **Tram stops**: stand at one and the HUD lists the next trams due, counting down
  (`src/board.ts`). The stop covers the whole platform, the 30 m a tram fills behind
  where its front stops. Hold Space (on touch, "Hold to wait") to fast-forward until one
  is within about eight game seconds of your platform, at up to 12× speed. Trams at
  the stop's other platforms (across the street, or a hundred metres on, as at Újezd)
  are on the board but don't call off the wait. Where the stop's platforms have letters
  (Anděl's A to D, from OSM's `local_ref`), the board's title names yours and every
  row the platform the tram leaves from; trams from the other platforms are greyed. A
  tram held up on its way for a minute or more shows how late it is. While you wait,
  a tram held up out of sight is freed within seconds: a car in its way is pushed off
  after 2 seconds, a tram ahead driven through after 30 rather than 90.
  Walking pauses it and standing still
  picks it up again. Bus stops work the same way, counting only the buses that stop at
  your sign. On touch screens
  the board shows the nearest departure; tap “Timetable” to expand the full list. Stops have blue-and-white plates with a black tram in side view
  and the stop name on the pole.
- **Trams**: press E next to a tram waiting at a stop to get on (`src/ride.ts`). The
  panel lists the stops ahead. Pick one with W/S (or tap it) and the ride runs at 6×,
  stops on the way included, until about 250 m before your stop; then you watch the
  tram pull in and you get off. Hold Shift (on touch, "Hold to speed up") to speed up
  at any time. E while it's moving gets you off at the next stop; if something on the
  track holds the tram up between stops for 10 seconds, E gets you off where it
  stands (on touch, "Get off here"). Sped up, the whole
  world runs faster, in short steps so the physics holds; it slows down again while
  the streets ahead are still loading. The police can't arrest you on a tram, and
  your stars fade twice as fast.
- **Pedal boats**: a few wait tied up at the bank round Slovanský ostrov and the islands;
  stand next to one (or any passing pedal boat or swan) and press E to get in
  (`src/boats.ts`). W/S pedal, A/D turn;
  E gets you out again where the bank is close.
- **Money** (`src/money.ts`): you start with 10,000 Kč, shown top right, and can only spend
  it (kept in the saved game, never below 0). **PID ticket**: 46 Kč for 90 game minutes on
  trams, the metro and the Petřín funicular (the NH hotel's funicular is free). Nothing is
  bought for you: on a tram or the funicular you have 10 seconds to buy one (B, or "Buy a
  ticket" on touch) and then ride without; the metro asks "Going in without a ticket?" at the
  entrance. Riding without one risks an inspection (5% at each tram or funicular stop, 15% per
  metro ride): pay the 1,200 Kč fine (B) within 5 seconds or get off and run, and the inspector
  chases you on foot (`src/inspector.ts`). After 10 seconds, or at once if you get into a
  vehicle, they phone the police: one star, and if you're then arrested the fine is 1,500 Kč.
  Tickets stay valid across Sunday night; once expired, they cannot become valid
  again when the weekly clock repeats. At interchanges, the ticket choices remain
  available while any metro line is running.
  Taxis need money for the fare, and let you out when it reaches your balance. Shared bikes are
  paid as you ride (below).
  You can also buy a PID ticket before boarding. Walk up to the controls of a street
  ticket machine. Keys 1–4 select the four durations shown in the hint. B (keyboard
  or gamepad) or **Buy a ticket** on touch buys the 90-minute fare. The ticket is
  valid immediately and the machine offers another sale once it expires.
- **Jobs** (`src/missions.ts`, `src/jobs.ts`): work that pays. Press J to ask for a
  job (on touch, tap the job card), J again to take the one on offer, K to turn it down and get
  another straight away (on touch, tap "another one" on the card), and J twice to give one up. With a keyboard or a
  gamepad an offer comes up as a card of its own at the bottom of the screen (`offerCard`): who it's from, the job,
  the pay, the two answers as buttons that can also be clicked, and a bar running down with the 20 seconds it
  stays. The one thing to do where you stand on foot ("E get in", "E pick up the bag", "E take the metro
  from …") is asked just under it (`#act`), near where you're looking, while the corner panel keeps how things
  stand; a line with several keys, and every line in a vehicle, stays in the panel. With no job on, the card under the speed says "J look for work" ("Tap
  here: look for work" on touch). On a gamepad, d-pad right is J. On foot, on a bike
  or in an ordinary car, J goes through what's on: a
  courier run (fetch a parcel and bring it across town in time), a sightseeing tour (a
  tourist driven past three sights and back). A tourist at a pedestrian square meets
  the car at a nearby pavement and returns to that same kerb. The Regulars offer work for Jarka's pub
  crowd: bring a parked car to a yard (dents come off the pay), and once they know you,
  set a debtor's car on fire (ram it till it burns; nobody gets hurt) and a getaway (pick
  Venca up with two stars on you, lose the police, then drop him off).
  Jarka also offers the opening chapter of *Praha je malá*, **The Wrong Škoda**.
  Cycle through offers with K after asking for work. Bring the silver car to the
  pub and follow Jarka’s instructions. A failed chapter can be retried. Once
  completed, it leaves the phone rotation in that save. Sit in a taxi and you get fares to pick up
  and drive; in an ambulance, patients to take to hospital; in the cab of a tram you
  took over, a shift of five stops; in a fire engine, burning cars to put out with the
  water cannon before they blow up. The HUD shows the objective, the time left, the
  distance and the pay, and a green pillar marks the place (an arrow at the edge of the
  screen points to it when it's out of view). Being quick pays more. Failing or giving
  up costs nothing. The jobs you've done are kept in the saved game, along with how
  three made-up factions think of you (`src/factions.ts`; the Regulars' later jobs wait
  for their good opinion). `?mission=courier` (or `taxi`, `ambulance`, `tram`, `fire`,
  `tour`, `fetch`, `wreck`, `getaway`, `wrong-skoda`) starts one at once.
  Ask Fofr for work on foot in first person for a neighbourhood delivery. Follow the
  walking directions right up to the marked sender. Face them and press E to take the parcel. Deliver
  it to the recipient under the arrow with E (on touch, use the parcel button). Where
  the local footpaths are too short for a delivery, Fofr offers its cross-town run.
- **Taxis**: on foot near a street, press T (on touch, "Taxi") and pick how to get one
  (`src/taxi.ts`): wave down a free taxi that is passing by, or order one through Zipp or Hopla, two
  made-up ride-hailing apps that cost less and whose drivers speed, tailgate and push
  through gaps. The nearest free taxi in the traffic (or a new one out of sight) drives
  to the lane next to you and waits 90 seconds; the hint says roughly how long it will
  be, and holding Space fast-forwards the wait. Press E beside it to get in, then a
  number (or tap) to pick one of ten well-known places (Old Town Square, Wenceslas
  Square, Main Station, Anděl, Prague Castle, Vyšehrad…). It finds its own way there
  along the one-way streets, sped up like a tram ride until the last 200 m, and you
  pay at the end from your money (a street taxi 60 Kč plus 36 Kč a km, the apps less; the meter shows in the hint, and a crash means a free ride). E gets you out
  early, and T cancels a taxi on its way. On touch, the same Taxi button changes to
  **Close taxi menu** while choosing and **Cancel taxi** while a driver is coming or
  waiting. Cancelling releases the driver without a charge; opening the menu again
  clears the old notice so you can book another taxi. As on a tram, the police can't arrest you
  in a taxi, and your stars fade twice as fast.
- **On a phone or tablet** on-screen controls appear (add `?touch` to get them on a
  desktop). The left thumb has a round stick: on foot, push it the way you want to go
  and you walk there (a full push runs); in the car, point it the way you want to
  drive on screen and the car steers round to it (reversing, the back follows it). In
  first and third person, where the camera turns with the car, the stick is a steering
  wheel instead: push across to steer, and with "Stick only", up drives on and down brakes,
  then backs up; driving a tram, it picks the way at the next junction relative to the
  tram's nose. Put
  your thumb down away from the stick and the stick moves under it. In the car, lane
  assist is a toggle above the stick, showing the speed limit it keeps to while it's
  on; the right thumb has the gas and brake (roll from one to the other without
  lifting), the handbrake and "Get out". To drive with one hand, choose "Stick only"
  under Driving on the settings' Controls tab: how far you push is the gas, pointing back brakes,
  then backs up turning round until the car can drive off the way you point, letting go coasts, and the pedals go away. "Back on road" is top right, under the
  sound and settings buttons. On foot, “Jump” works even at a tram stop; waiting
  has its own button. Long HUD lists scroll within a compact panel. Pinch the map to zoom (`src/touch.ts`).
  Scroll over the map to zoom; scrolling a menu leaves the camera unchanged.
  Switching windows or apps releases held controls, including the horn and water
  cannon. Touch controls also release when the browser loses their pointer capture.
  Releasing a movement key in a developer field still stops movement; scenario
  `input-release` checks this and window focus in the running game.
- **Full screen and installing** (`src/install.ts`, `public/manifest.webmanifest`): the
  corner's expand button goes full screen and asks for landscape where the browser has
  the Fullscreen API. Settings → "Play as an app" installs the game where the browser
  offers it (Chrome and Edge, through `beforeinstallprompt`; there is no service
  worker), and on iPhone and iPad explains Share → Add to Home Screen instead. An
  iPhone's browser can't go full screen, so there the corner button opens that
  explanation. The installed app opens full screen and hides the button. To test
  the button where the browser doesn't offer installation, dispatch a fake
  `beforeinstallprompt` event with `prompt` and `userChoice` on `window`.
- **Controls card** (bottom right, `src/keyhelp.ts`): a cut-out of the keyboard with the
  keys for what you're doing lit up and a word under each; hovering a lit key gives the
  full sentence. H or its "hide" button folds it to a small button, and the game
  remembers that. The developer panel's key isn't on it. With a game controller the
  card is a list of the pad's buttons instead (`#help-pad` in `index.html`).
- **Game controllers** (`src/gamepad.ts`): the left stick points where to go, the
  triggers are gas and brake, X gets in or out, A jumps or brakes, d-pad right is J
  (jobs) outside the metro, and Menu opens settings. In a panel, the stick or d-pad moves focus and A activates the selected
  control; left/right adjusts sliders and selection lists. Returning from another
  window requires releasing held buttons before pressing them again.
  When a dialog opens over another one, controls follow the front dialog.
  `node scripts/check-controls.mjs` checks focus, pointer and controller handling.
- **Sound and settings.** Two buttons in the top right corner: sound on or off (also
  M), and the settings, with the start screen's choices during play: language, sound,
  graphics (also G) and weather (also P). On a phone the credits are in there too
  (`src/settings.ts`).
  Settings, credits, privacy, newsletter signup and feedback pause the game while open:
  the city stops stepping (no traffic, people or trams are updated) while the picture
  keeps being drawn (`node scripts/check-paused-physics.mjs`, plan 036).
- **Saved games** (`src/save.ts`): the browser keeps an automatic save and games
  saved by hand from the settings, including money and tickets. Saves are checked
  before continuing; damaged or unsupported saves stay listed so they can be
  deleted. Older saves without a date, radio station or broken-lamp state still
  open. A car type no longer available resumes on foot with the rest of the save
  intact. `node scripts/check-save.mjs` checks this without loading the map.
  Failed manual save changes show a message inside settings and keep the current
  game open. Loading, starting again or returning to the menu only restarts after
  the required storage change succeeds. Automatic saves stay quiet; failure and
  retry checks are in `scripts/check-save-failures.mjs`.
- **Getting in and out of cars** (`src/getin.ts`). Press E by a car and you go to the
  nearer front door, it opens, you duck in and it shuts behind you; E again and you
  get out the same way (on the other side if the driver's door is against a wall).
  The player reaches for the handle on the chosen side before the door swings.
  A departing driver keeps the clothes and seated pose seen through the glass and
  rises through the open door. If the driver’s side is blocked, the player waits
  for them to clear the passenger door before sitting down. On the way in, the player leads
  with one knee and ducks below the roof while the shoulder camera stays outside.
  Taking a car with someone at the wheel: from the driver's side you reach in and
  haul them out onto the road, from the other side they get out of their own door
  and run. Press E again on the way to the door to change your mind. A car that is
  still rolling faster than a walk is left at once, without the door, and vehicles
  built from boxes (buses, lorries, the fire engine, the ambulance, the dustcart) have no door to
  swing: you step up to the cab and in.
- **Street furniture.** Bins, recycling containers, glass bells, benches, poster cases
  and concrete planters come loose when a car hits them hard enough: a bin, a container
  or a glass bell at about 8 km/h, a planter at 11 (it's heavy: it costs the car a lot of
  speed and slides), a poster case at 15, a bench at 18. Bike stands, parking machines,
  street cabinets, bollards and post boxes are bolted down and need about 22–25 km/h. They're thrown on ahead of
  the car, tumble and come to rest however they land, and a car that runs into one
  again shoves it along. A container standing on its castors rolls. The car loses little
  speed to a bin and much more to a parking machine. A bin hit hard spills its rubbish,
  a container that goes over spills some, and a glass bell spills broken bottles. Each
  sounds like what it's made of: steel, timber or glass. Slower, they stop the car like
  anything else. One thrown at a parked car dents it and bounces off, and one thrown at
  another knocks it on. Traffic waits for a piece lying in the road or goes round it,
  and only after a wait edges past at a crawl, nudging it aside. People walk round it,
  and a tram shoves it off the track. On foot you can run a bin over, walk a container
  away on its castors and kick a loose piece along; a heavy one hardly moves. They
  stand again once their tile has been out of range and comes back
  (`src/looseFurniture.ts`, `docs/furniture.md`).
- **Signs.** Like the lamp posts, the traffic signs' posts and the direction plates and
  boards go over when a car hits them hard enough (about 13 km/h for a sign, 16 for a
  board); slower, they stop it. Knocked over, a sign (like a lamp post, a stop's sign
  and a chalkboard) comes loose: it's thrown, tumbles and comes to rest however it
  lands, as the loose furniture does, and can be shoved on; its grid cells are freed so
  the car carries on. A tram or bus stop's sign goes
  over at about 15 km/h. A café's or bakery's chalkboard (drawn close up only) goes over
  at a walking pace, or when you run into it on foot. Gantries over the road stay up.
  The signs stand again when their tile is made again, a stop's sign once it's out of
  view, a chalkboard once its wall is drawn again (`src/signFalls.ts`,
  `src/stopSign.ts`).
- **Trees.** A young street tree (a crown under about 2.2 m across its radius, a thin
  stem) snaps at its foot when a car hits it at about 20 km/h, and a small one (up to
  3.2 m) at about 32 km/h; small conifers at about 22. It falls the way the car was going,
  trunk and crown, and lies across the street until its tile is made again. The car
  loses a quarter to a half of its speed. A car ploughs through a shrub from about 9 km/h,
  pressing it flat. Bigger and old trees stand whatever hits them (`src/treeFalls.ts`).
- **Stop shelters.** A car into a shelter at more than about 11 km/h shatters its glass
  (not drawn, but there): heard breaking, its crumbs thrown, and the car goes on in
  under the roof; the posts and the light box stay solid. Slower, the glass stops it
  (`src/shelterGlass.ts`).
- **Lamp posts** go over when a car hits one at about 18 km/h, and come loose: the pole
  is thrown on, tumbles and lies where it lands, its light out (`src/lamps.ts`,
  `looseFurniture.launch`). A tram wire's steel pole goes the same way at about 32 km/h,
  bringing its span wire down (`src/wires.ts`; `scenarios/wire-pole-knock.ts`).
- **Traffic lights.** A light's pole goes over at about 14 km/h and comes loose like a
  lamp post, with every light on it, which go dark (`src/signals.ts`;
  `scenarios/signal-knock.ts`). The junction's cycle runs on regardless.
- **Lamps.** A hard knock (from about 16 km/h) smashes the headlamp or tail lamp it lands
  on, which then stays dark and lights nothing at night; the headlamps behind a police
  ram frame never break. The tail lamps light up when a car brakes, by day as well
  (`knock` in `src/car.ts`, the pools of light in `src/lamps.ts`).
- **Police.** Knocking people over, pulling drivers out of their cars, wrecking
  traffic, ramming or stealing a police car and speeding past the police (20 km/h over
  the limit) earn stars, up to five. Driving into parked or already-crashed cars also
  counts when the impact exceeds 12.6 km/h and you're moving into the other car;
  light parking contact and another car hitting you while stopped do not. Repeated
  crash offences have a one-second cooldown. A crash witnessed by police immediately
  gives at least one star, including in an emergency vehicle (`parked-car-crime`).
  One police car patrols in the traffic round you.
  Once you're wanted, one car comes after you at one or two stars, two at three, four at
  four and six at five; another is sent 10–20 s after it's wanted at one star, down to
  2–4 s at five, from 140–300 m off (`CHASERS`, `SEND`, roughly as GTA V sends more
  police every 10–20 s). A crime none of them saw is phoned in by whoever saw it (within
  35 m, in view) or heard it (a shot or a blast, within 120 m): with one witness 10–16 s
  later, with nine 6–8 s, and with nobody about not at all (`Police.witnesses`, scenario
  `police-witness`). Victims can report too, including people knocked down or pulled
  from their cars. Every report raises the wanted level to at least one star. Further
  reports add two thirds of what a police witness would count, or a third for a wrecked
  car or a dodged fare. Each call restarts the time before a star is lost. At one star,
  police have 40 seconds out of sight to respond and search, including when you're on
  transit or driving an emergency vehicle; higher stars keep their usual shorter
  escape timers. They go to where it happened rather than to you, and search round it the way
  the caller saw you go: the police only know where you are while they can see you, and
  otherwise make for where they last saw you. Within 8 m they notice you
  whatever is between; further off they need a clear line, a car that isn't after you
  yet sees behind it only within 30 m, and nobody sees you on another level (from the
  street over the tunnel you're in). The dark, mist and rain or snow bring their sight
  in, to about half in thick mist (`Police.sees`, `dim`).
  Once they've lost you they search (`Police.lookout`, scenario `police-search`): the
  car nearest goes to where you were, the others to street corners round it, ahead the
  way you were going and each to a different one, further out the longer it takes, at
  about 45 km/h. Officers out on foot look round the spot for a few seconds and go back
  to their car, and the helicopter sweeps its light round it.
  Police cars chase you along the streets and ram you; one stuck behind another goes
  round it to come up alongside you rather than ramming it. With two or more after you
  while you drive, the nearest stays on your tail and up to half of them go round by
  other streets to cut you off (`Police.cutOff`, scenario `police-cutoff`): each to a
  different place 45–320 m ahead on the way you're likely to drive, one it reckons
  it gets to well before you, and waits there to go for you as you come. Turn off and
  they look again; if nowhere is in time, it comes after you instead. Some carry a ram
  frame on the nose, more of them the more stars you have. From two stars, when you're doing more than
  about 30 km/h, a car behind you now and then tries a PIT manoeuvre (`pitting` in
  `src/police.ts`, more often with more stars, `PITS` and `PIT_REST`): it pulls up beside
  your back wheels, keeps pace, then steers into your rear quarter. A blow from the side
  behind a car's middle swings its tail out faster than the back tyres hold it, so you spin
  for a second or so with the steering barely answering (`Car.upset` and `SPIN` in
  `src/car.ts`; any driven car spins this way, a police car you clip at the back too, not
  bikes, buses or lorries). You can beat it: brake or swerve away as it comes alongside
  (it gives up when it can't keep its place), or steer against the spin, which gets you
  back three times as fast (scenario `police-pit`).
  From three stars they also set up roadblocks (`src/roadblock.ts`, scenario
  `police-roadblock`): out of your sight, 110–330 m ahead on the way you're likely to
  drive (straight on at each junction, along the street network), police cars park across
  the street nose to nose in a V pointing at you, with a gap between the noses of 3 m at
  three stars, 2.7 m at four and 2.4 m at five, which a careful driver can get through.
  Wider streets get up to four cars from four stars (none on tram tracks, bridges or in
  tunnels). An officer from each car stands behind it and, armed, shoots as you come; stop
  near them and they come to arrest you. Ramming through works, but the parked cars are
  harder to shift than moving ones and it costs you speed and damage. Once you're past
  (or 450 m off, or after a minute and a half, or the chase is over) the officers get back
  in and the cars drive off (while you're still wanted they join the chase, as any patrol
  nearby would); the cars wait for their doors to finish closing before driving or
  returning to patrol traffic. Police doors advance with simulation even off camera
  (`police-door`). Out of sight they simply go. When you're on foot they stay
  on the road and make for the kerb where you'll be in a moment rather than where you
  were; running off along their street, they go round you (at least 3 m to one side if
  you're in the road) and on past you, then stop level with you or ahead. Near you and in
  sight (24 m) they stop where they are. Then (or when you stop the car) an
  officer gets out (their door stays open till they're back; a car rammed or shot at
  while it's moving pulls up first, scenario `police-door`) and runs after you, to
  your door if you're in a car, round a building, wall or fence that's in the way
  rather than into it (scenario `police-footway`). They stop at arm's length, facing you, spread round you
  rather than piling into one spot (two don't make for the same door of your car). Once they have hold of you it takes them a moment
  (about a second and a half on foot, two and a half at the door of a car you've
  stopped in) and then you're busted (the police keep the car). Walking off doesn't
  shake them (they keep pace beside you), and running gets you out of their hands, but
  an officer runs to where they'd meet you rather than at you, and one close by sprints
  for a couple of seconds (then is winded for four) and dives at your legs once they'd
  reach you: you go down, they kneel over you and
  cuff you where you lie, and get you up onto your knees and your feet (scenario
  `police-tackle`). With a few strides' start you get away. An officer you outrun (more
  than 14 m behind and falling back for a second and a half) goes back to the car if it's
  within 40 m, and the car comes after you again to let them out ahead of you; one who has
  lost sight of you goes back after 14 s even if they never got to where they last saw
  you (scenario `police-foot-chase`). Police cars that had given up nearby (after an
  arrest, say) rejoin the chase when you're wanted again, before new ones are sent.
  In a car, drive off before
  they open the door. The arrest is played out (`src/arrest.ts`): the officer opens
  your door and has you out of the car, your hands go up, they step behind you and
  put the handcuffs on, and you're turned round and walked to their car and put in the
  back (the officer walks round you to your side, not through you), while the
  other officers stand round a few steps off and nobody shoots (scenario `arrest-foot`). The screen fades to black on the way;
  you are then taken to the station and the picture fades back in. You can outrun them on foot, or take the police car they've
  left behind (E) and drive off in it. Its blue lights keep flashing while you're at
  the wheel, even when stopped, and switch off when you get out. In a police car, fire
  engine or ambulance, <kbd>X</kbd> (R3 on a controller, a "Blue lights" button on
  phones) goes from the lights to the lights and siren, then off, then back.
  With the siren on, traffic gives way to you as it does to the game's own emergency
  vehicles (`src/traffic.ts`). Each driver takes a moment to notice it. A car in front
  moves over to the right, or to the left on a one-way street when you're coming up
  on its right, slows down and stops by the side once you're close. On a street too
  narrow to let you by, it drives on instead. Cars coming the other way keep right and
  slow down, and stop if you're in their lane. Cars about to cross your path at a
  junction wait. Nobody honks at you, and a siren car standing still is only driven
  round slowly (scenario `siren-yield`).
  The police go easier on you in a fire engine or an ambulance: taking one is still a
  carjack, but stars above the first go three times as fast out of sight, and while you're not
  wanted they let speeding go and someone knocked over counts about a third as
  much; heat below one star drains away by itself. Witnessed crashes still get at least
  one star (`ON_DUTY` in `src/police.ts`,
  `scenarios/emergency-duty.ts`). From three stars a helicopter
  joins in and sees you over the rooftops, and the officers carry pistols: while you drive
  and they can see you from close enough (5–24 m) they stop and shoot, and from four stars
  they shoot out of the cars too. Stopped in a car, they come to your door instead. At
  someone on foot without a gun they never shoot, at any number of stars: they run you
  down and tackle you. Carrying the pistol (developer panel) from two stars, all but the
  officer nearest you stand and shoot, with better aim, and a hit does twice the harm; the
  nearest still comes in to take you (`firing` in `src/police.ts`, scenario `police-unarmed`). Gunshots send people running. Stay out of
  sight and the stars go one at a time; they blink while nobody can see you
  (`src/police.ts`, `src/helicopter.ts`).
- **Your own helicopter.** Look for one in Zítkovy sady by Palackého náměstí,
  on the school field at Na Vítězné pláni, and at hospitals and airfields across Prague.
  The full list of landing spots is in `src/helipads.ts`. Press E to get in.
  W/S fly, A/D turn, Space climbs and Shift comes down. Climb above a building’s roof to fly over it.
  Land on open ground, a bridge deck or a flat or gently sloping roof and press E to
  step out. Both skids need support. A pitched roof or an overhanging skid prevents
  landing. In flight, press E to jump out, then press Space to open your parachute
  and steer with A/D. On a controller, press X then A. On touch, tap Jump out
  then tap Jump. You can bail out after engine failure too. If you splash down,
  you return to dry land. Impacts, gunfire and nearby vehicle explosions damage the aircraft.
  At 100% damage the engine fails, and the helicopter explodes on impact. Once you
  fly away from a pad, another helicopter can appear there when the pad is out of
  sight. The game clears away older helicopters left elsewhere when they are out of view.
- **Health.** Shots hurt you, far less in a car (the car takes most of it), and so
  does being run down, knocked over by a tram or thrown off a bike. A bar under the
  stars shows how much you have left once you're hurt, and it comes back by itself
  after a few quiet seconds. When it runs out you're wasted: you fall where you are
  and come round outside the nearest hospital, no longer wanted (`src/guns.ts`).
  After an arrest you leave Bartolomějská 14 on foot. At three stars or more
  you leave through the Soudní entrance at Pankrác if it's on the map.
  Both releases and all eight hospital
  exits face away from the door. Ambulance jobs use the same hospital entrances.
- **Your pistol** (developers only). Players have none: the developer panel's Pistol
  box hands it out, and that browser keeps it (the controls card and the touch Shoot
  button show only then). Hold the mouse button over the map to shoot where it points, or F
  (RB on a pad, Shoot on a touch screen) to shoot ahead, at the nearest car roughly that
  way; from a car the mouse shoots out of the window. Bullets stop at walls, cars and
  trams and never hit anyone: people in the way are passed by and run. Each bullet
  damages the car it hits (enough of them set it burning) and smashes a lamp it lands
  on. Gunfire is a crime (a star when the police hear it close by), and shooting a
  police car brings its crew out after you (`src/pistol.ts`).
- **Burning cars.** A car that's taken enough knocks (crashes, police bullets, a blast
  nearby) starts to smoke, then catches fire and a few seconds later blows up.
  Cars take less damage from collisions, with extra protection for the car you drive
  when touch controls are active. An explosion leaves
  a charred wreck that smoulders for a while and can't be driven. If your own car
  catches fire, get out: still inside when it goes, you're wasted. Every two seconds,
  flames can set another vehicle within about 1.5 metres on fire. The blast knocks
  people over, hurts you if you're near and shoves cars around. Vehicles within about
  two metres of the exploding vehicle's body catch fire and can spread the fire further.
  Blowing up a car you've crashed into is a crime, a police car more so
  (`src/fire.ts`).
- **Crash debris.** A crash near the camera throws sparks off metal, crumbs of safety
  glass that mostly fall where the car broke, bits of paint and plastic that fly further,
  bounce and slide to a stop, and a puff of grit; a scrape along a wall keeps sparking.
  The pieces are real size (glass a centimetre or two), lit like the rest of the street,
  and lie flat where they land for 15–25 s; each glass crumb has four faces that catch
  the sun or mirror the sky, so a patch of it glints as you walk past. An explosion throws burning embers and
  charred pieces far around. Smoke and flames face the camera, so they read from the
  street as well as from above (`src/debris.ts`, `src/particles.ts`).
- **Crash slow motion** (`src/crashCam.ts`, Settings → Controls → Crash slow motion, on by default; a saved choice to turn it off is kept).
  In the street views, a big moment of your driving plays at 0.3× speed between black
  bars, as in a film: a hit that changes the car's speed by 40 km/h or more in one step
  (so a brush with a police car in a chase doesn't count), a quarter of a second in the
  air with the body 60 cm off the ground, going over a bridge's parapet, or a car tipping
  over at more than 50 km/h. It eases in over 0.12 s and holds 1–1.6 s, longer while the
  car is still in the air, falling or tumbling (5 s at most), then eases out over 0.35 s;
  then nothing more for 10 s. The camera takes one of five angles (`SHOTS`): beside the
  car, further off and higher, ahead and a little aside with the car coming at it, low
  ahead, or behind and above. Each kind of moment has its favourites (a flight the wide
  one, so the whole of it is in view), picked at random among the first three and not the
  same as last time, on either side. An angle is taken only with nothing between the
  camera and the car (`TileWorld.sightBlocked`: a building, the ground, a wall of the
  collision grid, a fence or hedge, a tree, another bridge's deck or the car's own deck's
  parapet), nearer if need be; when something comes between as the camera drifts after
  the car, it cuts to another, and with none clear the game only slows. Not in the
  headset, from above, in a tunnel or under a bridge, in a door's animation or an arrest,
  nor while a scenario steps the world itself (its waits run at full speed). The
  `crash-slowmo` scene checks it in the live game.
- **Dents.** A car is dented where it was actually hit, pushed in the way the blow went
  (a wall's or the other car's): a car keeps up to eight blows, and one that lands near
  an earlier one pushed the same way deepens it. Around each the metal goes in most where
  the blow landed and less towards its edge, crumpled in uneven folds, the bonnet or boot
  lid buckling where an end is crushed; a nose or tail hit spreads along the bumper. The
  parts at one spot come in together and close up on each other only inside the crumple
  zone, so panels don't pass through the trim behind them, and the push eases off above
  the doors so the roof stays clear of the people inside (the seated driver moves in
  with a crushed door). A rolling car is dented where each landing meets the ground: a
  hard landing on the side caves the side and the edge of the roof in, one on the roof
  (which gives twice as easily) flattens the glasshouse, at most 35 cm at a corner, and an
  overturned car sits lower on the crushed roof or side it lies on (`ROLL_DENT`,
  `Car.landed`). Where the metal went in deepest the paint is duller and
  scratched to bare metal in streaks. The blows go to the shaders in a small texture, a
  row a dented car (`Car.dent`, `DENT_SHAPE`, `SCRAPED` and `DENT_GLSL` in `src/car.ts`,
  `crumple` in `src/webgpu/vehicles.ts`); a car with no dents pays only for a branch, and
  every car in view dented cost about 0.4 ms a frame on an M5 (High). Saves keep the
  blows; older saves' corner and side levels turn into blows at those places.
  A window near a hard blow (pushed in about a quarter of a metre there) breaks the way car glass
  does. The windscreen is laminated and stays in, crazed in spider webs: a small crushed
  spot, cracks running out from it, broken rings round it, and a crack where two webs
  meet. The side and rear windows are toughened and craze all over into centimetre
  cubes, frosted pale, and at level 3 pieces of them are gone, so you see into the car.
  From further off the cracks fade into an even frost instead of glittering
  (`brokenGlass` in `src/webgpu/vehicles.ts`, `BROKEN_GLASS_GLSL` in `src/car.ts`).
- **Fire brigade.** When a car catches fire, a fire engine is called from a few hundred
  metres away, drives to it by the streets, and its crew of three gets out and sprays
  the car with hoses. A car nobody is driving burns 45–75 seconds before it blows up,
  which gives the engine time to arrive; your own car and cars chased by the police
  still go in 4–6 seconds. Once the fire is out, the crew climbs back aboard and the
  engine drives away. Crew and engines can be run over. Engines flash blue lights
  (police cars chasing you use the same code) and sound a siren: a slow two-tone for the
  engine, a faster rising and falling wail for the police, both gone by about 450 m. Cars
  ahead of one slow down and keep right as far as the street allows, and the police and
  engines take red lights at no more than 5 m/s (`src/brigade.ts`, `src/water.ts`,
  `src/beacons.ts`). The developer panel's "Set the nearest car on fire" button is the
  quickest way to see it.
  You can take an engine like any car (it counts as a carjack, and the crew who are out
  run after you for a while). Hold <kbd>F</kbd> in it (a button on phones) to spray the
  water cannon 17 m ahead: it puts out burning cars and knocks people and officers over
  gently, which counts as a crime. The tank lasts about 30 seconds and refills slowly;
  a blue bar under the health bar shows it (`src/cannon.ts`).
  If the road ends just outside cannon range, the engine closes the last few metres
  along a clear approach. Its crew finishes a smouldering wreck before taking another fire.
- **Ambulances.** A person hit by a car going faster than about 30 km/h, by a tram you
  drive, or caught near a blast stays on the ground instead of getting up after a few
  seconds; so does anyone a stray police bullet hits on the pavement. An ambulance is
  called from a few hundred metres away, drives to them by the streets (and through
  pedestrian zones, as the fire engine does) with red and blue lights and a quick two-tone
  siren, and its two paramedics get out and see to the patient for about nine seconds.
  Someone only hurt gets up and walks on. Someone badly hurt (a car faster than about
  48 km/h, a tram, a close blast, a bullet) is carried to the back of the ambulance by
  the two paramedics and driven away. Someone nobody comes to gets up on their own
  after four minutes. You can take an ambulance like any car (a carjack; the paramedics
  who are out run after you for a while). The developer panel's "Leave the nearest
  person hurt" button is the quickest way to see it (`src/ambulance.ts`,
  `scenarios/ambulance.ts`).
  From the pavement you can see the seats and steering wheel through the ambulance windows.
  Its street model carries the Prague service lettering, ECG trace and reflective checks
  (artwork in `assets/cars/prague-ambulance.svg`). Its side graphics use a
  single row of triangles between the wheel cutouts and the roof. The body and
  glass share an indexed mesh. The overhead camera uses the simpler roof model.
- **Dustcarts.** Within about 6 km of the Old Town Square, from 5:00 to 23:00, two
  dustcarts are out on their rounds near you (three between 6:00 and 12:00). Each keeps
  to the side streets at about 20 km/h, with its amber lamps flashing and two dustmen riding on the
  steps at the back. Every 16–32 m it stops beside a house. The dustmen jump down, go in
  (old-town bins are kept in the passage or the courtyard) and wheel a bin out to the
  lift at the back, which tips it. They take the bin back in, sometimes come out with a
  second one, then climb back on. Cars behind wait, or get past where the street is
  wide enough. That wait also applies to traffic joining the cart's lane at a
  junction. If the cart is crashed into or set on fire, the crew walk off and
  leave any bin where it stands; so do the ones on foot when you take it. Take it while
  they ride on the steps and they stay on, holding tight, with the amber lamps still
  going. Past about 40 km/h, or with a hard stop, a sharp swerve or a crash, they fall
  off. A fallen dustman runs after the cart and climbs back on if you stop for him
  (stood still and empty for 6 seconds, it's given up on); 45 m behind, he gives up
  and walks off. Hitting a dustman with your car knocks him over, as it
  does anyone else (`src/refuse.ts`, `scenarios/dustcart.ts`).
- **Developer panel**: press <kbd>`</kbd> (or add `?dev`). The search sits on top; below
  it are five tabs (Place, World, Picture, Driving, Testing), and the browser remembers
  the last one opened. Type a street for instant
  matches from the area's `names.json`, press Enter to look up a full address on
  OpenStreetMap's Nominatim, paste coordinates or a Google Maps / Mapy.cz link, or pick
  a spot on an OpenStreetMap map (right-click there copies its coordinates); the game
  loads the tiles there and drops you on the pavement. "Copy link" gives a `?start=`
  link; `?place=` takes one of the test places in `src/testkit.ts`. The panel shows your
  coordinates (with a copy button) and links to the spot on Google Maps, Street View
  (facing your way) and Mapy.cz. In free camera mode, drag the map to pan and
  scroll to zoom. Right-drag or Shift-drag to orbit the centre of the view. Drag
  up for a more angled view and down to look straight down. The Rotation and Tilt
  sliders let you set either angle separately. Straight down resets both angles
  to a north-up view. Searching or picking a spot on the map moves the camera. First person looks out at eye height (1.75 m) the
  way you face, with a wider 55° view. Settings → Camera view offers From above, First person and Third person and remembers your choice; the start screen's View row is the same choice (`playerView` in local storage), so whatever is picked there is what the game begins in and what Settings shows. ?fps and ?tps preselect it on the start screen. V cycles through those views on foot. First-person controls in Settings let you adjust the field of view, look sensitivity and walking camera movement. You can look down to see your feet or up to see the roofline. The camera URL options take precedence for that visit. At street level, people and their bikes are
  drawn life size there rather than 1.35× (`FIGURE_SIZE`). In a car or the helicopter it
  follows from behind and above like a driving game's chase camera, the car in the lower
  third, swinging round after it as it turns. It looks a little into a bend, eases over
  kerbs and bumps instead of following each one, hangs back a little further and widens
  its view by up to 7° towards 100 km/h, and comes in at once when a wall is behind the
  car. A click takes the mouse to look round with
  (Esc lets go); right-drag or Shift-drag looks round too. Driving, the view swings
  back behind the car smoothly once you stop looking round and the car has moved a couple
  of metres; turned while standing, it stays where you left it. In third person on foot the
  camera hangs a few metres back, just right of your head; a wall behind you brings it in
  at once and it eases back out, it rises only partly with a jump, and stepping into or
  out of a car blends from one camera to the other. These cameras ease with critically
  damped springs, so they move the same at any frame rate (`src/followCamera.ts`). On foot it plays like a
  first-person game: the mouse turns you, W/S walk the way you look and A/D step sideways (`t.eyes = { yaw, pitch }` in
  scripts). The left stick walks forward, back or sideways relative to the view, and in a
  car or helicopter it steers like a wheel (on the map it points the way to go). On a
  controller the right stick looks around. On a touchscreen, drag the street with your
  free thumb. In open space the third-person camera shows your feet at its neutral
  pitch. Next to a wall, the lens lowers toward your shoulder as it moves in.
  In first and third person each footfall follows the distance you actually cover.
  First-person footsteps and landings are about 3 dB quieter than the original mix;
  third-person footfalls are another 6 dB quieter. They stay silent from above.
  Stone, grass, gravel and settled snow have different footfalls. A paved path across a
  lawn sounds like pavement, even while the grass on either side crunches under snow.
  In first person you can see your body when you look down. Your head and hair
  stay out of view but still cast a shadow. The view rises slightly between
  steps and settles on landing. As you approach a wall,
  the camera draws closer to your body so you can look into a shop window at arm’s length. The walking camera follows the system’s reduced-motion
  setting unless you choose Gentle movement or Keep steady. Nearby traffic, bells and sirens move across the stereo
  field as you turn. It loads 400 m round
  you, where the haze closes in, and draws only the tiles you look towards (ones already
  drawn stay when you turn); a tile coming into view shows a few meshes a frame, and only
  one tile joins the scene a frame anywhere, so none stalls the game (`View` in
  `src/tiles.ts`). Shadows only reach as far as the view from above would
  show. The ground's layers write no depth (from above nothing is behind the ground), so
  in first person each tile's plain ground goes into the depth first, 0.3 m low, and hides
  what lies behind a crest or down a slope (`GROUND_DEPTH` in `src/surface.ts`).
  Outside tunnels, once the paving and road markings are drawn, the same ground
  writes depth again just 1.5 cm below the surface. This hides grass and buried
  trunks behind the pavement without clipping the paint. Tree grates need paving
  under their corners and edge centres within 3 cm of the fitted plane.
  Along straight streets with surveyed paving backed by grass, the game keeps
  an uphill bank off the footway by carrying the street grade across the paving
  with a 1.5% fall towards the road. It also sets trunks clear of the lawn edge
  where the survey places them against the kerb (`src/map/lawnPavement.ts`).
  From the street there is a sky (`src/webgpu/dome.ts`, the scene's background while the
  horizon can be in view; the free camera gets it tilted past 25°): blue overhead paling to
  the horizon, the sun where it really stands or the moon, stars on a clear night, and
  clouds. The fair-weather banks form over the same moving pattern that shades the
  ground. Seen from a bridge they have broad bases and sunlit sides. The sky and its
  water reflection read four neighbouring views from `cloud-bank.webp`, loaded the
  first time the camera sees the sky. `assets/sky/clouds.py` bakes these views through
  a 230 m-deep volume, at seven heights above the horizon that crowd towards it, where
  the view through the clouds changes fastest. `Sky.update` works out the colours (`DOME` in `src/sky.ts`), and the
  haze takes the horizon's colour, so the far end of a street fades into the sky. The
  Hradčany ridge and St Vitus remain visible beyond the nearby tiles in clear air.
  Eight photographs from the 3D survey carry depth, so the cathedral, palace and
  lower roofs shift against each other as you cross the river. At most two views
  blend at once. In the evening the southern palace front, St Vitus and St George's
  towers share the city's monument lighting and fade out after midnight. A separate
  67 KiB atlas loads only when those lights come into view. The ridge fades in at
  a distance, out in thick mist, and yields to the ordinary city as you approach it.
  Rebuild it with `uv run castle_horizon.py`
  in `pipeline/`.
  Broadleaf trees within about 150 m are drawn as a second model made to be stood under
  (`src/map/streetTree.ts`, `src/webgpu/streetTrees.ts`): a trunk with bark, boughs that
  fork, and at every branch end flat sprays of leaves (`public/street-trees.webp`, from
  `assets/trees/`), in the tree's own colour, turning and falling through the year to
  leave bare twigs. Each spray attaches by the stem at the bottom of its atlas image,
  with its tips pointing away from the wood. The atlas centres each stem rather
  than the whole fan. Sprays fit the surveyed crown and sway around their wooden
  attachment; their free ends flutter independently. Bark grain follows each bough
  around its bends. Thick trunks flare into rounded ridges at the roots. On High
  and above the base has 24 sides, reducing to nine up the trunk. The bottom
  ring extends below the soil so the downhill side stays planted on a bank.
  On High and above, up to eight nearby mature deciduous trees on grass
  also have exposed roots and a fringe of shaded soil. The roots follow the
  slope, taper into the ground and stop at paving (`src/map/treeRoots.ts`).
  Younger branches taper into smoother twigs. The two broadleaf forms share branch centre lines across
  detail levels (`src/map/broadleaf.ts`). Larger trees carry two additional
  upright leaders. Some sprays grow from forks closer to the trunk.
  To export the two summer broadleaf models and a spruce with embedded bark and foliage, run
  `uv run --project pipeline python assets/trees/export.py /tmp/prague-trees`.
  The GLBs stand on the ground in metres, Y up. For fitting the trees to other
  surveyed crowns, `_CROWN` holds the original local position, `_ANCHOR` the
  attachment, and `_PART` the wood flag, trunk fraction, seasonal seed and shade.
  The tree pool divides each page by distance to the camera and reuses both instance
  buffers as you walk. A tree keeps its model for another six metres at the changeover
  so standing near it does not make it switch back and forth (`TreePool.street`).
  Farther away, each broadleaf tuft uses eight points around its rim. From above
  it has its original outline again.
  With a level street camera, distant trees behind the player use those crowns
  too. Nearby trees stay detailed on every side for their shadows. Turning
  reveals the boughs ahead, and looking steeply into the canopy restores the
  full circle of street trees.
  Surveyed shrub beds grow in patches of low, spreading and taller bushes. Crowns
  taper at bed edges beside paths. On unsurveyed park grass, small groups can grow
  more densely around existing crowns, leaving open grass between stands and beside paths.
  Low drifts follow some stretches of mapped park paths, set back from the walking
  surface. A few have cream or blush flower heads in late April and early May.
  At the front of the border, creeping blue flowers alternate with taller violet
  spires. Their leaves follow the slope and the blooms follow the flower-bed season.
  Neighbouring shrubs overlap. Leaf fans fill the lower forks, with shorter twigs
  and individual leaves showing at the irregular outer tips. The overhead view draws
  only the larger sprays. From the street, conifers have a tapered trunk, exposed lower
  branches and overlapping whorls of needles. From above, the larger sprays sit over the plain tiers
  (`shrubGeometry`, `coniferGeometry` and `TreePool.canopy`). On High and Ultra the view from above has them too: sprays
  laid like shingles over every broadleaf crown's tufts, which keep its shape, shade and
  shadow underneath, and over shrubs and conifers; a spray whose leaves have fallen is not
  drawn. The free camera uses the street models once tilted more than 35°. The hole that opens the floors above you in a
  passage is off, windows mirror the sky by how flat you look along the wall, and what
  stands beside a lamp takes no more than a ceiling of its light (`WALL_MOST`). Seen at a
  slant the river is a mirror of that sky (`skyAt`, with a darker band for the far bank),
  and wet ground mirrors the sky low over the far end of the street. Under Testing: pause, one frame at a time, slow
  motion or 2–4×, money, stars, full health, nothing hurts, into a new car of any type,
  the test places, and the scenarios (see Testing above).
  **Log crimes and police reactions to the console** (Testing → Police) writes
  `[Police]` records to the browser console. It defaults on for localhost, loopback
  addresses and `.localhost` names, and off elsewhere; the switch works on every
  host and remembers your choice. Records explain collisions that did not count as
  crimes, crimes seen by police (including heat below one star), witness counts and
  delayed calls, sight limits and obstructions, dispatch delays and responses, and
  losing sight or a star. Repeated vehicle contacts are limited to one record per
  second per other car. These diagnostics stay in the console and are not telemetry.
  **Watch approaching buses and trams** follows the next vehicle to your platform
  while you hold Space. Release Space to return to the player.
  "Helicopter next to me" parks one on the nearest open ground (flown like the one on
  Palackého náměstí, see Playing).
- **Driving sliders** (developer panel → Driving, `src/driveTune.ts`): multipliers on the
  handling of whatever vehicle you drive: acceleration, top speed, brakes, grip, grip lost
  at speed, fastest turning, turning circle, steering response, slowing when coasting, and
  how much rain and snow matter. They work in Arcade and Physical
  handling (Physical ignores grip lost at speed and fastest turning: its tyres decide those); 1× is the game as it ships. Each slider runs from 0.1× to 10× on a log scale
  (rain and snow from 0× to 5×) and says in a line what it does. Your own car's steering
  answers fifteen times as fast as the specs in `car.ts` give, and its turning circle is
  1.65 times as wide (`BASE` in `driveTune.ts`); those are the sliders' 1×. The values stay in this browser until Reset;
  double-click a slider to put it back to 1×, and Copy values copies them all.
- **VR** (`src/vr.ts`, an early version): play in a phone headset such as the
  Daydream View or a Cardboard, in Chrome on Android. Where the phone can show VR, the
  start screen has **Play in VR** and the settings' **Camera view** has a **VR** choice
  beside From above, First person and Third person (none of these show where it can't). VR
  isn't in the start screen's View row, since picking it reloads the page; on a page opened
  for VR that row is hidden and **Play without VR** starts from above. VR
  is drawn with WebGL, which only a fresh start can switch to, so picking it reloads the
  page; the game is saved as the page goes, and the start screen then offers **Start in
  VR** or **Continue in VR**, with **Play without VR** beside it. The choice is remembered
  (`playerView` in local storage, as for the other views); `?vr` asks for it from the URL.
  Out of the headset (Chrome's back button) the game shows **Play in VR** and **Play
  without VR** over the street. Picking another view leaves VR without a reload; the page
  stays on WebGL until its next start. (Chrome has no way yet to draw a headset with
  WebGPU for players; `docs/webgpu-vr.md` has the options.) Put the phone in the headset once VR has started. Chrome draws the lens correction and follows your head with the
  phone's sensors. You see the street from your own eyes; in a car you sit in the driver's
  seat. You walk the way your head faces, by one of three means:
  - the Daydream controller, paired from **Connect Daydream controller** (shown only
    with `?daydream`) over Web Bluetooth (not the old Daydream app): the touchpad walks or drives (top forward,
    sides sideways or steering), clicking it is E (get in or out), the app button runs,
    and the volume buttons turn you 30° at a time (not working yet, see below);
  - a gamepad (an Xbox controller works): the left stick walks forward, back and
    sideways relative to where you look (or steers in a car), and the right stick turns
    you smoothly, up to 90° a second;
  - nothing in hand: look well down for a second to start walking, again to stop.

  Chrome needs a secure address for VR: the beta and production sites, or `localhost`
  (on a phone over USB, `adb reverse tcp:5191 tcp:5191`). The first time, Cardboard asks
  for the camera so it can scan a viewer's QR code. The Daydream View has no code, so
  decline the camera and skip the scan. If declining opens Chrome's app info instead,
  go back and VR starts with the standard Cardboard lens settings.
  The graphics tier sets headset resolution when entering VR, from 45% on Lowest
  to 75% on High and Ultra, which keep the previous resolution. `?vrscale=0.3…1` overrides it for
  the visit. Leave and re-enter VR to apply a new resolution.
  With **Camera view → VR** selected, **Shorter view in VR** appears in Settings.
  It is off by default, keeping the usual 400 m horizon. Turning it on limits the
  view to 120 m and adds haze to reduce drawing work. This choice is saved separately
  from the graphics tier and takes effect on entering VR, without another page reload.
  Distant buildings disappear into the haze sooner. The page buttons, minimap and
  HUD aren't shown in the headset; the hidden minimap also stops drawing.
  Real Cardboard stereo on a Pixel 5, checked without a viewer on 22 November,
  remained well below 60 FPS. A shorter-view sample reached 22.3 FPS standing at
  the Old Town Square, but a moving sample was about 14 FPS. These samples preceded
  the final crowd and shader-retention changes. See the [stereo optimisation notes](performance-log.md#22-november-2026--stereo-vr-optimisation-and-optional-shorter-view)
  for comparisons and limits.

  In a car you sit in the driver's seat; in a bus, lorry,
  dustcart, fire engine or ambulance, up in the cab on the left behind the windscreen
  (`VR_CAB` in `car.ts`). The windows of the vehicle you drive are left out, so their
  tint and reflections don't fog the view; other vehicles keep theirs. Parts of the
  street car are modelled only from outside, so you see out through them. Checks: `window.__vr` (`fps`, `headH`,
  `headPitch`).

  The Daydream controller hasn't worked yet (tried 20 Nov 2026 on a Pixel 11 Pro). Chrome
  pairs with it and finds its data characteristic (service `fe55`, characteristic `0001`,
  notify), and starting notifications succeeds, yet no report ever arrives, whatever you
  press. Its other characteristics are `0002` (write) and `0003` (read), and reading
  `0003` fails with "GATT operation failed for unknown reason". The likely cause: a
  controller once set up with the Daydream app wants an encrypted, bonded link, and keeps
  its data from anything else. Write-ups from 2016–2017 got data simply by turning on
  notifications for `0001`. Not tried yet: forgetting it in Android's Bluetooth settings,
  then Google's reset (on USB power, hold App and Home together for up to 3 s), then
  pairing again from the game.

  For a phone whose Chrome can't be inspected remotely (Chrome allows that only with USB
  debugging on, not over wireless debugging alone), `?vrlog=<port>` sends the controls'
  state twice a second to `http://localhost:<port>/`: VR on or off, frame rate, movement,
  the Daydream controller's report count, raw bytes and characteristics, and every
  gamepad's axes and pressed buttons. Run any small listener that prints POST bodies, and
  pass the port through with `adb reverse tcp:<port> tcp:<port>`.

### Towing in free roam

Open the map with N and zoom out to find the gold **TOW** buttons. Pick a
[municipal tow yard](https://www.sshmp.cz/stranky/odtahova-parkoviste) and
enter the yellow recovery truck with E. No story progress is required.

Press **J** for the nearest available wreck. Dispatch also offers a job
automatically after a few seconds in the cab. **K** cycles through the
remaining wrecks, and **J** accepts the one shown. On touch, use the same
offer card as for a taxi fare. You can also select an orange payout on
the map to preview that wreck. Each offer gives the street, district,
distance, equipment and pay.

Once you accept, follow the job marker. Press **J** twice to give up.
Use **Y** or tap the HUD action for the truck equipment.

- **Crane** at Pátkova, Jankovcova, Lublaňská, Motol and Chodov. Park
  parallel, 3–5 m away, with the bed alongside the wreck. Press Y to
  deploy stabilisers and wheel slings. Press again to lift and stow.
- **Winch** at Kundratka, Těšnov, Jinonice, Dubeč and Písnice. Line up
  directly ahead of the wreck, leaving about 5 m between bumpers. Press
  Y to tilt the bed and attach the cable. Press again to winch it aboard.

The truck stays parked while the equipment is deployed. Follow the
directions or choose another yard. Stop at the green bay and press Y
to unload. Collect 700–1,250 Kč after the car is off the truck.
Each site takes ten minutes of play to restock. Saves retain the truck and earnings. Loads and cooldowns
last for the current session.

### Praha je malá

On foot or in an ordinary car, press J for an offer, K to preview the next
one, J to accept. On touch, use the job card. Story chapters retire after
success in this save. Failure and cancellation leave them available. Several
contacts can offer work at once. Within each chain finish one job to open
the next. The order below also gives the IDs for `?mission=<id>`, which
starts a chapter directly, bypassing story locks and replaying its opening
cinematic even if you have already completed it.

| Contact | Chapters in order |
| --- | --- |
| The Regulars | `just-one-beer` → `wheres-my-skoda` |
| Jarka and Láďa | `wrong-skoda` → `keg-almighty` → `pub-robbery`. The first also opens `gone-in-60`, then `garage`. |
| Venca | `tram-heist` → `mind-the-gap` |
| The Rank | `welcome-to-prague` → `five-stars` → `surge-pricing` → `the-passenger` → `airport-wars`. These jobs supply their own taxi. |
| Fofr | `do-not-open` → `cash-on-delivery` → `thirty-minutes` → `return-to-sender` → `last-delivery` |
| Buyers | The Regulars open `keep-the-change`, The Rank opens `off-the-meter`, Fofr opens `paper-trail`. |
| Patra | After `last-delivery`, play `affordable-housing` → `historical-accident` → `public-consultation` → `missing-billion` → `luxury-living`. The first also opens `presidential-treatment`. |
| Film crew | `quiet-on-set` → `italian-job` |
| Independent | `moving-day`, `first-snow` |

The first briefing of each chapter and encounter includes a short animated
street scene. The camera uses the Prague map around the pickup or featured
location without moving the player. A staged street stands in if the map
tiles are unavailable. The scene loads the featured vehicles and animated Rocketbox cast at
street-level detail even when you play from above. Advance the dialogue to
skip the scene, including while its models load. The system setting
for reduced motion selects a still frame. Repeatable work goes straight to
the objective. Look for the film camera, luggage, kegs, skis or furniture
on the assigned car. They follow it through turns and over hills.

Press **I** or tap your wallet to open the district map and property register.
Buy a safehouse or garage first, then expand to unlock larger businesses.
Each site has three levels. Use directions to visit your garage for repairs
or your safehouse to rest. Businesses pay every five minutes of active play.
Your save keeps the deeds, income clock and district standings.

Local jobs and investments erode rival control, then strengthen your hold.
Failed jobs cost ground. Business defence swings 65 points. Your buyer and
finale decisions can hand territory to allies or developers. Controlling
a district adds 50% to local income. Patra at 75 strength or more halves it.

**Beer Run** (`?mission=beer-run`) is Jarka’s six-pub quiz night in
Žižkov. Follow the pub signs on foot. Press E or tap **Share a beer**
to meet each regular. Listen to the stories. At Sedmá židle, use K or
tap **Next answer** to choose, then E or **Give answer** to submit.
The team earns 900 Kč and six points with the Regulars, plus 300 Kč
for a correct answer. There’s no timer or prerequisite.

For **The Prague Marathon**, open the directions map with N and choose the
H at Hotel Orion in Holešovice. Approach on foot. Press Y or tap the hotel
button to wait for Sunday at 08:00 for free. The wait earns no business
income. The job is available from the beginning, Sundays from 08:00 until
noon. Accept with J. The black sedan and passenger are outside the hotel.

The closures begin when Mr Vorel boards. After the skippable race start,
you have 18 minutes to reach Na Bělidle in Smíchov. Red lines on the maps
mark the race streets. Drive around them or switch to public transport,
a boat or another vehicle. Skipped journeys count against the clock.
Keep Vorel close on foot. If you lose him, follow the marker back within
20 seconds. Walk at least 75 metres together near the finish.

Base pay is 6,000 Kč. Each of these earns another 500 Kč.

- Take no new vehicle damage.
- Travel at least 600 metres on public transport.
- Arrive with more than three minutes left.
- Keep Vorel above 75% composure. Avoid collisions, hard stops and sharp turns.
- Take the shortcut by the west end of Palackého most.

Retry after failure or cancellation. The meeting closes the job for that
save. To start directly, use `?day=sun&time=08:00&mission=prague-marathon`.

For **The Tram Heist**, catch the indicated line in the indicated direction.
The marker points to the middle door. Board with E when the tram arrives,
use E again to take the case, then get off. On touch, use the action button.
If you miss the tram, follow the marker to the next platform. If the driver
hands the case in, you have at most a minute to collect it on foot. Lose the
police and walk the case to Venca. A service must be running for the job to
be offered.

**The Last Delivery** and **Luxury Living** let you choose a destination.
Use K, D-pad left or tap the destination control to preview another. Stop at the marked
buyer to commit. The first decision affects reputation and the next offer.
The finale pays according to the outcome. Saves keep completed jobs and
choices. As with other jobs, unfinished routes do not resume after loading.

**Repeatable work** includes `chop-shop`, `hill-climb`, `night-race` (22:00
to 06:00), `contraband`, `repo`, `shortcuts`, `derby`, `hot-parcel`,
`business-defence` and `rival-delivery`. The Regulars' existing `getaway`
is also repeatable. `garage` lets you pick a car from the collection.
Optional encounters arrive as phone offers while free and unwanted.
Try `runaway-bride`, `suitcase`, `red-light`, `last-tram`, `parking-inspector`,
`imposter`, `billionaire`, `film-crew`, `lost-tourist` or `old-acquaintance`.

**Accidental Extra** (`?mission=film-crew&car=coupe`). Pick a straight
with room to turn. Drive straight at 25–45 km/h for two seconds, then
turn at least 65° in either direction without stopping. The director calls
for a stop 18 metres along your path from the bend. The green band on
the meter is the stopping window. Brake and hold still within four metres
of the mark for 700 Kč. Land within 1.5 metres for another 300 Kč.
The brake prompt estimates stopping distance, so allow for hills and
the way your vehicle handles. Press K or tap **Retake here** to start a
new take where you are. Damage and missed cues also trigger retakes.

**Parking Inspector** (`?mission=parking-inspector`). Reach the blue
hatchback on Na Bělidle before the inspector does. After you get in,
you have 100 seconds to park. Use K or **Next space** to compare gaps.
The markings follow the selected row of parked vehicles. Approach from
either end, straighten up to within 10°, leave at least 35 cm of clearance
at both ends and keep all four corners inside the lines. Hold still for a
second. Base pay is 600 Kč, with 150 Kč for no new damage and 250 Kč for
a marked tight space.

**Moving Day.** The white Půjč si VRAK van starts parked along the curb,
clear of tram stops. When you get in, the job picks a delivery 1.3–2.2 km
from the parked van in a straight line, or the closest available match
on smaller maps. Its rear latch is faulty.
Hard cornering or a collision can throw the doors open and send one of
three chairs sliding out. Park, get out and walk up to the fallen chair.
Press **E** to pick it up, carry it to the rear of the van and press **E**
again to load it. Press **E** at the rear to close both doors, or get
straight back in. You can finish with the doors open, but brisk acceleration,
ordinary turns and sustained speeds above 39 km/h can send another chair
sliding out. The vehicle countdown pauses during recovery. Drive more than
70 m away and Jarka deducts 250 Kč for the lost chair. Wrecking or
overturning the van ends the job without payment.

**Testing and tuning.** With the development server running, use
`node scripts/mission-playtest.mjs moving-day surge-pricing` for selected
jobs or omit IDs for the whole roster. Run this in the scene test browser,
which resets progress between jobs. The report lists each objective, its
straight-line distance, any complete satnav distance available at that
instant and the remaining clock. Dedicated scenarios handle service jobs,
The Wrong Škoda and The Tram Heist. Elsewhere the script jumps between
objectives, stages pursuit spacing and derby damage, and clears heat.
These checks exercise live traffic, passenger boarding, transit and payment.
They cannot measure the time or difficulty of an uninterrupted drive.

**Citywide stop checks.** With the Prague development server running, use
`npm run check:mission-stops`. The checker reads the game's named job pool,
hospital list, tram lines, sights, tow sites and fixed mission locations.
It streams the built map in batches in the scene browser without advancing
the simulation. Each street check uses the game's kerb finder. The report
keeps both the original and resolved coordinates. Same-name stops on
different streets or platforms stay separate.

- `npm run check:mission-stops -- --filter Újezd` checks matching names,
  stop types, tile keys and job labels. Use `--filter hospital` for hospital
  entrances. Filtered runs have their own output by default.
- `--url http://localhost:5203/ --port 5273` selects a development server
  and scene server. Use a fresh scene port with `--map` for a staged map.
- See `docs/evidence/mission-stops.md` for links to flagged locations and
  `docs/evidence/mission-stops.json` for every check, saved after each batch.
  Coordinates are latitude then longitude and distances are metres.
  `--out path/to/report.json` changes the output paths.
- Exit code 0 means the selected checks passed, 1 means findings need review,
  and 2 means the scan could not finish or some map data was unavailable.

These checks cover local access, including lane distance, passenger
boarding range, handoffs on foot and fixed vehicle spawns. They cannot
establish a route from every origin or model traffic, temporary blockages
or procedurally chosen contacts and parking gaps. Reproduce findings in
the relevant live scenarios before moving a marker.

For timing, `node scripts/scene.mjs run job-balance` samples twelve plans
each for nine distance-sensitive jobs. It estimates road distance using
the same 1.3 factor as the service jobs. The time checks allow for stops.
Night Race and Gone in 60 Czech Seconds stop taking bookings when too
little time remains before dawn. See also `job-film` for briefing lifecycle
and `empire` for district, investment and save behaviour.

## How it works

The [findings for optimisation plans 007–012](optimisation-findings-007-012.md)
record the measurements, merge decisions and pending landmark asset activation.

- **Procedural look.** The ground is real geometry, one mesh per surface kind
  triangulated from OSM and coloured by world-space GLSL patterns (`src/shading.ts`,
  `src/surface.ts`): asphalt, granite setts, slabs, grass,
  water. Rails, zebras, lane markings and parking-bay outlines are thin strips on top.
  Nearby markings look repainted together. The `paint` pattern (`pPaint` in `src/shading.ts`
  and `src/webgpu.ts`) samples world-space noise at a 140 m scale, so wear stays consistent
  across tiles and visits. Roughly 30% of the area gets fresh paint, 40% lightly worn,
  20% weathered and 10% old, with gradual transitions. Local chips and tyre marks vary
  along each line. Even fresh paint follows the texture of the surface underneath.
  At each zebra's kerbs lies Prague's red tactile paving (`tactile` in `src/ground.ts`, the
  `tactileStuds` and `tactileRibs` patterns): a warning strip of studs 0.4 m deep along the
  kerb, the zebra's width (shortened where a corner's kerb curves away), and a ribbed guide
  strip 0.8 m wide from it back across the pavement to the house front or 4 m. The kerb is
  where the road's surface stops past the zebra's end, beyond a parking lane mapped across
  it; none where a house, another road or water is behind it.
  IPR's flower beds are planted through the season (the `flowerbed` pattern, `BED_SEASON`
  in `src/groundSeason.ts`): bare earth from late October to mid-April, tulips and pansies
  into May, the summer's bedding from June to September, each bed in one colour (red,
  pink, white, violet, orange or yellow, picked over some 40 m), plants grown into a cover
  with flowers specked over them up close and the bed's mixed colour from afar.
  The general pavement is asphalt grey; slab squares are lighter, and park paths stay
  warm. Squares use their own OSM `surface` tag where one exists. Otherwise, a clear
  majority of mapped pedestrian and service ways crossing the square can supply its
  surface; Old Town Square takes the setts mapped on the ways through it. At street level on WebGPU the setts use a 2.5 m scan, including the worn stone faces and recessed joints.
  On High and Ultra, street level also gives the slabs, concrete and asphalt a closer finish
  (`stoneSlabs`, `castConcrete` and `pAsphalt` in `src/webgpu.ts`). Each granite slab has
  its own shade, the grain of quartz and mica, sand in the joints and paler worn edges, and
  has settled a little its own way. Concrete pours differ slightly in their mix and show the
  aggregate, pores and broom lines, with water marks, the odd hairline crack and moss in
  the chipped sawn joints. Asphalt has darker dug-up patches, sawn in as rectangles
  turned their own way on each stretch of street and sealed with a bitumen band, and it
  cracks into blocks a couple of metres across (`cellBorder`), some cracks sealed. The joints and slab edges are lit as relief. From above and on
  Medium and lower the ground keeps its simpler patterns.
  Walls without windows (party walls and the like) get the same treatment close by
  (`bareWall` and `bareWallNormal` in `src/webgpu/buildings.ts`): the plaster scan's grain in
  their colour and in the light, greyer mended patches in rough rectangles, and near the foot
  the odd place where the plaster has come away and the brick shows. Rain streaks on all
  walls are narrow and run a few metres down from where the water spilled.
  Granite kerbs (`kerbWear`) know how far each point is from their street edge (`kerbAt`,
  built in `kerbStones` in `src/ground.ts`): the edge is rounded, with a small nick
  roughly every 50 m on average. The face grows grimier towards the gutter and carries tyre marks. Sand
  lies in the joint behind. Lawns seen from the street run drier and lusher in broad
  swathes and are a little less vivid than from above.
  Road paint seen from the street (`pPaint`) lets the asphalt's pits show through as grey
  dots, carries a dull film of traffic dirt in broad drifts and long dark tyre smears, and
  the edges of lines and bars are worn back a little and chipped here and there where the paint is
  older (read from the strip's `hold` attribute).
  Paint on setts lies on the stones and not in the joints: `groundLayers` gives each paint
  vertex the laying of the setts under it plus `PAINT_ON_SETTS` (0 off setts), and the
  shader draws the setts' joints and humps through the paint as the setts themselves are
  drawn (the scan in street view, else plain blocks).
  Tram rails from the street (`railProfile`): only the running head is bright and polished
  (and glossier than before); the keeper lip is rusty, the groove holds grime, rust and sand,
  and a strip of black bitumen seals the rail in each side, rust-stained in places.
  After dark shop signs light up (`SHOP_LIGHTS`, set in `sky.ts` with the lamps): the
  lettering on fascias and projecting boards glows warm white till half past eleven (a
  pharmacy's green), and bars, pubs, cafés, restaurants and exchange offices have neon in
  their trade's colour, a bright tube with a wide glow, till half past two. The chalkboards
  on the pavement stay unlit. (`streetGlassLight` in `src/webgpu/buildings.ts`; the trades
  and colours are `NEON_WORDS` and `SIGN_COLOURS`. The street facade's fragment stage is at
  WebGPU's limit of 12 uniform buffers, so the styles are shader constants.)
  Setts, mosaic, slabs and concrete are laid along the edges of what they cover, not along
  the map's north (`src/laying.ts`). On mosaic paths and pavements, rows follow nearby
  straight edges at least five metres long, preferring a kerb running alongside.
  At bends, adjacent triangles can have different directions with separate texture
  coordinates so the stones keep their shape. Elsewhere each joined piece takes one direction from
  its outline (its long sides weigh most; a square grid fits both arms of an L round a block
  corner), leaving out where the tile's edge cut it. Where pieces meet at an angle their
  joints meet at a seam. A surface merged across a junction of streets at other than right
  angles takes a direction between theirs. `node scripts/check-laying.mjs` checks it. Walking
  routes add no ribbon over a square of the same material; cobbled
  footways use setts, and island/link routes leave the pavement clear while keeping
  real path sections through lawns. A named
  square's outline keeps its mapped lawns and ponds, with real paths through them.
  Surveyed and inferred lawns receive the same treatment; a link paved differently
  from the square remains visible.
  These surface rules leave the walking network and street kerbs alone. The city's
  technical map supplies ground-level courtyards, maintained green, gardens, pitches
  and woods where OSM has no more specific surface. OSM ground and roads draw above
  those surveyed shapes. Inside Prague the pavements come from the same map
  (`pipeline/pavements.py`): each one from the kerb to the wall as surveyed, with the
  traffic islands, medians and tram-stop platforms, paved with what OSM's footways on
  it say (Prague's pale mosaic, asphalt, earth for a park's path, setts for a cobbled
  walking street; one that says nothing is paved like its nearest neighbour). The
  footways' own 3 m ribbons are left out where they run on a surveyed pavement, so
  only paths the survey doesn't have keep one, with square ends: through parks,
  across estates and past the city limits. A named square's paving gives way to
  surveyed sidewalks that follow the kerb. The open plaza, mapped pedestrian areas
  and car parks keep their paving, and a block's gardens start behind the pavement.
  Where a street runs over an underpass, the map has the street's carriageway on the
  underpass's roof and the underpass's own pavement on the ground under it: there the
  roof is the street's surface, and that pavement (with the median's, between two
  carriageways) is left out, or it lay across the street as a pale band.
  Where the trams have a bed of their own beside the street, what it is made of comes from
  the aerial photographs (`tram_beds.py`, below). `DERIVED_PAVEMENTS=1` builds the
  ground without any of this, to compare. Rebuild the `ground` layer for these changes; use
  `pipeline/beige_report.py` to measure the remaining unmapped ground in an area's tiles.
  Land that OSM gives a use but no surface still gets one: fields with crop rows
  (farmland, nurseries), concrete work yards (industrial land, garages, farmyards),
  gravel ballast on railway land, and bare earth on building sites, brownfields and
  quarries (`_area_kind` in `pipeline/osm_area.py`).
  Pitches, courts, playgrounds and running tracks take their colour from what OSM says
  they are made of (`leisure`, `sport`, `surface`): grass, artificial turf, clay, sand,
  a red running track, or a grey, blue, green or red hard court. Where no surface is
  tagged, size and sport decide, and the colour of a hard court is picked from the
  feature's id so it never changes. Courts of a standard size get their lines (tennis,
  basketball, volleyball, handball and futsal halls, football pitches), and a track
  mapped as a centre line becomes a band of lanes with grass inside (`pipeline/sports.py`;
  the lines are the tile's `marks`). The looks and colours are in `src/map/pitches.ts`.
  OSM rarely maps the gardens and lawns in a suburb or a housing estate, so a street
  block of family houses, or of flats with plenty of room round them, gets grass
  between the buildings (`_gardens` in `pipeline/osm_area.py`); denser inner-city
  blocks, shops, offices and schools stay paved. Gardens get a few trees and shrubs,
  scattered by where they are so they're the same every visit, clear of the houses,
  paths and the trees already there (`gardenTrees` in `src/map/vegetation.ts`).
  The mapped trees (IPR's survey and OSM's) are as tall and as wide as the surface
  models show them, with their crown's outline and its colour in IPR's summer photo
  (`pipeline/tree_sizes.py`). The trees made up in woods, parks and gardens stand only
  where the photo shows leaves, as high as the canopy there; where it shows a crown no
  mapped tree covers (a courtyard, a private garden) one is made up for it.
  Buildings get roof tiles laid down
  each face's slope, slate and gravel on flat roofs. It all stays sharp at any zoom.
  Where a roof's faces meet and end is marked too: lighter ridge and hip tiles, valleys
  lined with metal and darker either side, a gutter along the eaves, verge trims, flashing
  under a wall, and a kerb with a coping round a flat roof. The edges are those of IPR's
  model: the tile worker finds, for every roof triangle, which of its edges lie on the
  outline of its face and what meets it there (`src/map/roofEdges.ts`; another roof face
  below is a ridge, above a valley, a wall rising above it flashing, nothing an eave or a
  verge) and passes a distance to each in the facade attribute's spare numbers; the shader
  draws the lines (`roofLines` in `src/webgpu/buildings.ts`).
  A lit window at night shows a room: the pixel's ray is followed from the glass into a box
  as wide as the bay, as high as the storey and 4.2 m deep, and what it meets first is
  drawn (`room` in the same file: ceiling with the lamp's glow, walls, a back wall with a
  dado and a door or picture, the floor; a quarter of the windows have a blind half down).
  Along the edge of every carriageway runs a kerb of grey granite with a darker gutter
  inside it (`kerbs` in `src/ground.ts`), wherever what lies beside it is not carriageway.
  The kerb is raised: the carriageway (asphalt, setts, parking bays and the trams' own bed of ballast)
  lies 12 cm below the pavement, with the granite's face between them, so a tree pit or a
  traffic island in the street stands up out of it too. The terrain has one height for a
  street and its pavements, so the step is made in the game (`src/kerbDrop.ts`): each tile
  gets a picture of its carriageway, the ground's height is the terrain's less the kerb
  there (with a ramp a quarter of a metre wide on the pavement's edge), and the ground's
  layers are built to match, so cars, trams and people stand on the lowered street. The
  12 cm is the same everywhere and is not surveyed; there are no dropped kerbs at
  crossings or driveways. Within 24 m of a bridge or a tunnel the street comes back up
  level with the pavement, as their decks and floors have no step. `?flatkerbs` shows the
  ground as it was, to compare.
  The carriageway itself is worn (`streetWear`, in the gutter's own mesh): a dark stripe of
  oil down each lane, heavier where cars wait before a junction, and now and then a patch of
  newer asphalt laid along the street. Lanes, widths and junctions are the map's; which spot
  has a patch is made up, the same each time. Surveyed pavements are Prague's mosaic in one of
  three layouts, by stretches of some 44 m (`pavementStones` in `src/webgpu/mosaic.ts`):
  scattered stones, a chessboard on the diagonal, or a diagonal lattice of dark lines; which
  stretch has which is not surveyed. At street level the WebGPU view uses six-centimetre
  cubes with chipped edges, mineral flecks and shallow joints, following the scale of
  the city's cut limestone mosaic. Where a mosaic path meets grass, a 13 cm row of
  granite stones follows the inside edge. A broken strip of soil and contact shading
  soften the lawn side. The bevel is shaded, so walking height stays unchanged.
  The IPR ground footprints exclude grass even where the lawn outline overlaps
  the building. A street running within 1.15 m along a wall gets a strip of paving
  that reaches under recessed doors (`frontagePaving` in `src/map/footing.ts`).
  The 30 cm granite top and the street face share the same height
  samples as the road edge. Each cap is level across its width. Grass placement and foot contacts
  count that width as stone, including around traffic islands.
  Cut granite blocks follow the bends of the kerb,
  with narrow joints across it. On High and Ultra, in first and third person, the kerbs, stone
  steps and tram rails are lit as though they had depth (`kerbHeight`, `stairHeight` and
  `railHeight` in `src/webgpu.ts`): sunken joints, kerb stones and step blocks that have
  settled a little each their own way, a dish worn into the middle of each tread, the
  rail's groove. Each is a height field turned into a normal per pixel, so nothing is added
  to the geometry; the joints fade before they are only a pixel or two wide, where they
  would glitter, and all of it fades with distance. The same pixels get a roughness: rail
  heads and the worn middle of the steps catch the sun, and all of them shine more when
  wet. Rendered walls get the plaster's own grain as relief. It shows in sunlight and rain
  more than in shade, which is lit evenly from the sky. `CLOSE_RELIEF` in
  `src/streetSurface.ts` switches it (set from the tier in `src/graphics.ts`). Grass has lusher and thinner clumps, blades close up,
  and daisies and dandelions while the trees are in blossom. Tile rows and metal seams are
  lit and shaded by where the sun stands (`rowRelief`), and roof windows and metal roofs
  flash the sun where they lean half-way between it and the camera. Every car has a soft
  shade under it (`CarPool.under`: one mesh for all of them), and cruise boats and ferries
  trail a wake (`src/webgpu/wake.ts`). On Ultra the sun's shadows go through a filter of our
  own (`src/webgpu/shadows.ts`): it reads how far above a pixel its caster stands and widens
  the edge by 3.6 cm a metre, so a shadow is sharp at the foot of a wall and soft across the
  street (`?softshadows=on|off`). On Low and Lowest a person's shadow is that of a plain
  six-cornered shape as tall as they are, whatever they are doing, because a person's 506
  vertices drawn again for the shadow map cost a phone about a millisecond a frame on a full
  square (`PEOPLE_SHADOWS` in `src/figures.ts`; from the street people always cast their own
  shape; `?peopleshadows=full|simple|none` chooses for one visit).
  At night a landmark is lit by the floodlights at its foot all the way up, fading towards
  its top, spires included (`TALL` in `src/webgpu/lamps.ts`; the floodlights themselves are
  the surveyed festive lighting). As in Prague, that lighting goes off at midnight and comes
  back with the street lamps the next evening (`floodlightsAt` in `src/lamps.ts`).
- **Facades** are put together bay by bay and storey by storey from 144 parts: windows,
  doors, gateways and shopfronts in fourteen looks (`src/facades.ts`): three for
  19th-century tenements (neo-Renaissance, Art Nouveau and the plain houses of Žižkov
  and Karlín), houses of 1912-1925, baroque houses and plainer burgher houses, functionalist
  blocks and interwar apartment houses, the plain post-war houses and Socialist Realism of 1939-1953, infill since the 1990s, panel housing as built and as insulated since, and
  family houses. A building's style and looks come from its age where IPR's data has it
  (`pipeline/building_age.py`: Art Nouveau mostly for tenements of 1890-1914, for
  instance), else from where it stands and how tall it is: baroque in Old Town, Malá
  Strana and Hradčany, panel housing for tall blocks far out, family houses under about
  8 m, tenements with some functionalism elsewhere. All walls of a building take the same
  look; on panel blocks the loggias and staircase windows run up in columns, and on
  nearly half the older houses the stucco round the windows is a paler shade than the
  wall (a mask of it, `public/facades-mask.webp`, is made with the atlas). Window axes are about 3 m apart, as in a Prague tenement, with plain plaster
  between the windows, and floors are as tall as the style's (a tenement's 3.7 m over a
  4.4 m ground floor, a panel block's 2.85 m), stretched a little so that whole floors
  fill each wall up to its cornice. Party walls (a building's side wall standing
  back to back with its neighbour's, and showing where the neighbour is lower) are
  plastered without windows. So is a wall with another building's OSM outline just
  outside it (a neighbour in the next tile, or one whose own wall IPR doesn't have),
  unless that building is lower than 4 m or than 40 % of the wall. Each building gets its own plaster colour: mostly ochres,
  yellows, creams and stone-like sands and greys, with a few pale greens, pinks and
  blues, mixed differently for each style. The parts were
  drawn by an image model as twelve sheets, each asked for with an earlier sheet as a
  style reference (the briefs are next to them in `assets/facades/`; the fifth, the
  tenements' windows and portals, after a neo-Renaissance house in Mělnická), and are
  cut and packed by `assets/facades/build_atlas.py`. Phones and tablets load them at half size.
  At street level the WebGPU renderer fits recessed doors and windows, sash bars,
  projecting sills and stone hoods to nearby ordinary buildings. Where a continuous
  strip of wall is clear, a zinc downpipe passes over the cornice and ends in a
  cast-iron shoe above the paving. Its collars and wall straps share the façade
  draw, and a street plate can use another patch of plaster beside it. The meshes follow
  the mapped walls, including their sloping feet and existing passages. Opening
  positions and ornament are inferred from the façade artwork. In first and third person,
  historical façades give the first floor a centrepiece, a pair of end bays or alternating
  window hoods, with simpler windows above. Some ground floors have a house entrance,
  barred windows and a stretch of plaster. Others have groups of wider display windows
  with painted frames, Czech shop signs and occasional folding awnings. Window jambs
  have a constant depth above a separate horizontal sill. Modern infill can have facing
  brick or stone cladding, with window bays aligned vertically. Some flats have partly
  drawn curtains or lowered blinds. The same opening sizes and spacing carry
  on along the street beyond the range of the detailed meshes. The plaster grain
  covers two metres per repeat. The atlas builder sizes the glazing within each
  storey before measuring the openings. This leaves room for tall tenement sashes,
  smaller Old Town casements and low cellar lights.

  Panel houses use a 3.6 m room bay. Long walls repeat entrance sections, with
  stairwell lights above the doors on the access side and pairs of loggias on the
  sunnier elevation. Exposed concrete shows its joints. On insulated blocks, painted
  window bays alternate with pale balconies and some households have enclosed their
  loggia with sliding glass. The panel layout is inferred from the wall geometry.
  On functionalist frontages, steel ribbon windows run nearly pier to pier. Where a long
  wall shares an eave with an inward-rising pitched roof, the generator uses a residential
  interwar façade with divided casements. Fronts of four or more bays have stacked
  balconies at the ends, with rounded rendered parapets.
  Ordinary windows get physical depth through the first three upper floors.
  Nearby loggias have a slab, a guard and a rear door 0.92 m back, up to twelve upper
  floors. On the first four upper floors, some households have geranium boxes on
  their guards, a drying rack or a striped towel, or a small table with a potted herb.
  The placement follows each deck, rail and doorway. Enclosed loggias can have a
  table inside. Foliage and blossoms follow the façade’s existing seasonal treatment.
  These details share the wall mesh and material. On High, up to 24 nearby walls qualify within 42 m (Ultra: 36 within 56 m). Lowest
  and the overhead camera use the original flat geometry. Photo landmarks keep
  their authored models.
- **Portraits and the loading screen.** Characters are half-length portraits drawn by
  an image model, ten to a sheet, and cut apart by `assets/portraits/cut.py` into
  `public/portraits/` (the sheets never line up, so the seams are found per row); faces
  that came out too alike were regenerated one at a time (`assets/portraits/faces/`). The
  loading screen puts three of them in front of a skyline of a real view, drawn from
  the 3D city by `pipeline/skyline.py`, with poster shapes over the panels' cut edges;
  its skyline follows the selected season, time and weather, including a saved game's
  date when continuing it;
  a conversation shows the speaker rising out of a frame (`src/portraits.ts`).
- **Weather** (`src/weather.ts`): clear, cloudy, rain, a thunderstorm, mist or snow,
  each a mix of cloud, rain, storm, snow and mist that the weather moves between over
  half a minute. In a storm the rain drives in on the wind, and lightning flickers
  every few seconds and thunders a moment later. It
  picks the next one every 20 to 60 minutes of the game's clock, by the game's date (rain in
  summer, snow in winter); a picked weather stays.
  Mist is marked **beta** on the start screen and is available only through an
  explicit choice. While it is in beta the seasonal roll leaves it out, and live
  weather and restored automatic weather show Cloudy instead. Cloudy comes up about
  a quarter of the time in autumn, winter and spring and a fifth in summer.
  Picking weather in the developer panel applies it immediately, including rain,
  mist and the ground's wetness or snow cover, even while the simulation is paused.
  The P key and the ordinary settings retain the gradual transition.
  Clouds hide the sun and fade the shadows, and the sky's light turns grey by day and
  orange from the city at night (`src/sky.ts`). Rain falls as streaks and snow as
  flakes in a box round the view that stays put in the world, so you move through
  them; mist lies in drifting banks in the streets (a stack of sheets up to 7.5 m, so
  the roofs stand out of it) with clear air between them. Looking out of your own eyes
  the sheets begin 12 to 50 m away, since a nearer one is a level line across every wall
  and trunk it cuts; the thin mist that comes with rain and snow isn't drawn there at
  all, and real mist closes the street in at 150 m instead. The developer panel's
  **Mist → Mist shape** also offers **Local volumes** on WebGPU (`?mist=volume`,
  or `?mist=sheets` to force the original mode). These are separate terrain-following
  banks, about 40 × 28 m and 0.15–2.2 m above ground, with drifting 3D noise and soft
  edges (`src/localmist.ts`, `src/webgpu/localmist.ts`). Each ray uses 8–16 samples
  (12 by default) and stops at opaque scenery using the viewport depth. All banks
  share one draw and one depth copy; they render at the game's resolution. Banks
  over water are wider and three times denser, with a gentler increase along the
  banks. Their placement follows the loaded water polygons and the water surface,
  rather than bridge or quay height. **More mist over water** adjusts this effect;
  zero restores the same scattered banks as on dry streets.
  Width, spacing, height, density and sampling are adjustable and saved in this browser;
  Reset restores both modes' defaults. The legacy WebGL renderer retains the layered
  banks. Saved tuning values are limited to each control's range; invalid numbers
  keep the defaults (`node scripts/check-mist-settings.mjs`).
  `node scripts/check-local-mist.mjs` checks wall occlusion, viewing a bank
  from inside, MSAA changes, resizing, stable placement and denser river mist at
  water-surface height in the real WebGPU renderer.
  The fog of
  rain and snow is measured from the camera so the ground is hazier than the roofs. The
  street-level camera sees shorter rain streaks and smaller flakes around eye height.
  The weather fades the far end of the street sooner in a storm or snowfall. A local
  height map stops precipitation under the ground, roofs and bridge decks. It samples
  a 72 m square in strips and follows the camera as you walk. The
  ground gets wet in the rain (darker paving, puddles mirroring the sky and the lamps,
  rings where the drops hit; up close, the setts' worn tops, the asphalt's stones, the
  middle of stone steps and the rail heads shine more than the rest) and dries over several minutes; snow settles on the
  ground, the roofs, the cars and the tree tops, and melts slower still. Under snow,
  and from December to February, the broadleaf trees lose their leaves down to the
  branches; pines, spruces and some of the hedges stay green. On the roads
  and pavements it lies whole through the night; from about six in the morning the
  traffic clears it, a little more with every busy hour (by the game's clock), to wet
  slush with patches of snow by the afternoon, the roads before the pavements, while
  snow still falling covers them again, fastest at night (`WEATHER_GLSL` in `src/shading.ts`). A wet road takes a quarter
  of the tyres' grip and snow nearly half, for the cars you and the police drive.
  Cars on a wet road throw up spray behind them (`src/spray.ts`), and in snow lying on
  the street they leave tracks.
  Rain hisses and patters, the tyres hiss louder in the wet, and a wind blows while it
  snows, all made in Web Audio (`src/audio.ts`).
- **Night** (`src/lamps.ts`): the street lamps are IPR's, about 130,000 of them: on
  poles, on walls, the Old Town's gas lamps, floodlit monuments, tunnels and
  underpasses (`pipeline/build_lamps.py`), with the lamps of IPR's second layer (the
  documentation of finished works, which fills whole neighbourhoods the survey misses)
  and those only OSM has. A lamp the layers put on a post in a roadway hangs over
  the street on cables instead, over the middle between its kerbs (the post is often
  surveyed a little to one side), or stands on the kerb beside it. The lamp builder checks the paved
  roadway out to the measured kerb on each side where it extends beyond the
  nominal lane width. Posts in the outer third of the road within one lane of the
  kerb move to the verge when there is room. Rebuild the lamps after changing road
  tiles. A tram track on the
  street's asphalt or setts counts as roadway 3.5 m wide, so the lamps over the tracks
  where only trams and buses run (Lidická by Anděl) hang too; the game strings their
  cables across the track to the first wall each way, as it does across a street.
  On narrow streets such as Plaská and Mělnická, a regularly spaced row of surveyed
  lamps near the centre can also hang from cables when façades face each other
  across the street. This check uses the full paved road surface and requires
  clearance from the kerb, including where the mapped driving lanes are narrower.
  On the Zborovská block by the police station, each cable carries two lamps across
  the width of the street.
  At street level on Medium and above, up to twenty fixtures within 40 m show their
  fittings. Road lamps have tapered steel poles with service doors and curved arms.
  The LED heads have flat lens arrays and the older sodium heads have dropped bowls.
  Cable lamps hang from clamps above their enamel shades, and park globes sit in
  metal collars. These are representative models. The map supplies the locations.
  The steel shafts, far and near, are galvanised: a photographic zinc texture with its
  spangle and pale oxide patches, projected from the world's axes so no two poles match
  (`src/zinc.ts`, through `src/triplanar.ts`), under the same wear as other poles, with road dirt
  splashed up the foot and rain run down the shaft (`LAMP_POLE_WEAR` in `src/wear.ts`).
  Where there are still none, the game adds its own on lit
  streets and paths: hung on cables between houses that stand close, on poles
  elsewhere, small globes along footpaths. Lit means tagged lit in OSM, or untagged
  with a lamp near, with buildings along it, or on the way (300 m at most) from such a
  stretch to the next lit street (`pipeline/street_lighting.py`, `lit.bin.gz`). Streets
  tagged dark and roads between fields stay dark. Round the view the lamps get a pole and a glowing head,
  and every lamp and every driving car's headlights and rear lights add a pool of
  light to a light map: a texture over the view, drawn from above each frame. The
  ground, walls, trees, cars and people read their light from it by position, so the
  light costs one texture read a pixel however many lamps there are; its alpha keeps
  the height of the ground under the lamps, so their light stays off the roofs. Cars
  cast shadows into that map, so it is drawn a second time at a quarter of the size
  with only the shadows that climb (those of lights lower than the car's roof, the
  headlights), and what stands more than about 3 m above the lit ground (a tree's crown
  over a parked car, the wall behind a van in someone's headlights) takes its light
  from that copy instead. What stands in the light is worked out in the pools' shader
  from a few boxes: a car is its body and a cabin on it, their corners rounded; a person
  (on Ultra) a body round at the front and back with a head on it, standing on the
  ground; a bicycle or motorbike a thin frame that keeps half the light off, with its
  rider sitting on it; vans, buses, trams and posts stay boxes (`CAR_SHAPED` and
  `PERSON_SHAPED` in `src/lamps.ts`). Until 27 November 2026 people and bikes were
  whole boxes too, and someone standing by a lamp cast a crate's shadow in third
  person. The map spreads its texels over the whole view, 16 cm each from the street on
  Ultra, and up close they showed: a shadow's edge was a staircase of big squares. So in
  first and third person on High and Ultra the ground's lights are drawn once more into
  a small map, 40 m across from 8 m behind you to 32 m ahead (`LAMP_MAP_NEAR`, `NEAR`
  in `src/lamps.ts`), half as many texels across as the first, 4 cm each on Ultra.
  Materials read it there and fade to the first map over its outer tenth. On Ultra, on WebGPU,
  the three lamps that light the spot 6 m ahead of you most cast real shadows within 8 m of
  it, as the sun does (`CLOSE` in `src/lamps.ts`, `src/webgpu/lampShadows.ts`): each has a
  depth map 2048 texels across, about 1 cm a texel there, seen from its head, of the people,
  avatars, cars and two-wheelers (on `LAMP_CAST_LAYER`, `src/figures.ts`), each in its pose of
  the moment. Within that circle the light their boxes kept off is given back (their pools
  drawn once more by themselves into the right half of the near map) and the light their
  real shadows keep off is taken away, pixel by pixel, so the shadows have legs and arms and
  fall on the cars and the people too. Towards the circle's edge the boxes' shadows come
  back; a lamp fades in or out of the three over half a second. The maps are drawn every
  24 ms, as the sun's is: on Újezd at night the three passes took about 3 ms of the main
  thread each time, so about 1.5 ms a frame at 60 fps. A lit material can read at most 16
  textures on WebGPU, so the near map and the kept light share one. On High and Ultra the headlights' cones in the air stop at
  the first car in their way. Helicopter searchlights use a separate soft volume,
  sampled through the air so the beam remains visible from inside it in first and
  third person. Their daytime ground glow fades smoothly at the edges.
  Lamp glints drawn as separate quads are confined to car roofs. Ground reflections
  use the wet ground materials and the selected reflection mode; dry grass and
  paving receive diffuse lamplight without floating reflection streaks.
  The lamps come on at dusk (earlier under heavy cloud),
  and a share of the windows is lit by the hour, most in the evening.
- **Tiles.** The map streams in 250 m tiles (`src/tiles.ts`) around the camera. Each
  tile has its own ground, buildings, tree-page leases, collision grid, parked cars and piece of
  the street graphs (joined across tiles by OSM node ids), so start-up doesn't depend
  on the area's size. A tile's files are fetched all at once, and the heavy part of
  building it runs in web workers (`src/tileWorker.ts`): the ground's geometry
  (`src/ground.ts`), IPR's buildings, the roofs of OSM buildings (on their straight
  skeletons, `src/map/skeleton.ts`), the
  windows' positions on every wall, trees, walls and the collision grid. The main
  thread joins up the street graphs, makes the meshes and parks the cars.
  A tile is loaded in two stages. The city's traffic and people live up to 300 m from
  you, so every tile within about that distance gets its collision grid, heights,
  bridges and tunnels, fences, poles, street graph and parked cars (`make`, one worker
  job, about 0.1 s). Its ground, buildings, trees and sky view are made only when the
  tile comes within 100 m of the edge of the view (`dress`, `drawBeyond` in
  `TileWorld`, about half a second of worker time) and taken away again 40 m further
  out (`undress`), while the tile itself stays loaded. While a landmark downloads,
  the tile can already show its ground, road markings and simple buildings, with
  collision from the base map. Once the model and the detailed tile are ready,
  the game swaps in the new scenery, collision, passage layout and stair heights
  together. Visible tiles sharing a landmark switch in the same frame.
  When a mesh retires, both its
  render object and its geometry are disposed. WebGPU otherwise retains the mesh and
  vertex arrays in its render-object registry even after releasing the GPU buffers.
  Shared materials remain available to the next tile. On foot that is about 6 of the
  14 loaded tiles. Zooming out, the tiles are drawn for the height the camera is
  heading for; the developer panel's free camera draws everything loaded.
  `src/tileWorkers.ts` dispatches one job per worker and gives required tile jobs
  priority over optional neighbour lighting. `src/skyRefresh.ts` coalesces lighting
  refreshes and ignores stale results; the worker-count default is unchanged.
  Which tiles are round the camera is worked out again only when the view changes
  (`TileWorld.picks`, the exact same view as the frame before, as when standing still,
  reuses it), while retries, builds and retirement still run every frame;
  `node scripts/check-tile-selection.mjs` compares it with the original selection
  ([plan 035](../plans/035-reuse-tile-selection.md)).
- **Buildings** come from IPR Praha's open 3D model (CityGML LOD3: real roofs, towers
  and domes), which covers the whole city. OSM buildings that the model doesn't have
  (newer ones, sheds, anything past the city limits) are extruded from their footprints.
  Where IPR's houses are drawn, the collision grid follows them too: the ground IPR's
  buildings stand on (the tile's `solid`, `solid_ground` in `pipeline/ipr_buildings.py`),
  plus the OSM buildings IPR doesn't have (`noIpr`), not the footprints of those it does.
  Before this, a house IPR draws in a gap between two OSM footprints (the hospital front
  on Sokolská) could be driven through, and OSM outlines larger than the drawn walls
  (a church's buttresses) stopped you short of them. A mapped street or path that goes
  right through a building, at least 3 m inside, stays open as wide as it is. That covers
  an archway OSM didn't tag, or a house over a street. A way that only clips a corner, or
  ends inside, as a driveway at a gate does, doesn't. Tiles built before this have no
  `solid` and keep OSM's footprints, and so does `?osm`.
- **Trees** are IPR's surveyed ones (`pipeline/ipr_trees.py`)
  plus OSM's; where both have a tree within 2.5 m, IPR's stands. The build also drops
  rows of OSM points in a surveyed travel lane when at least three distinct IPR
  trunks beside it show the same sideways shift. On Národní it skips five known
  misplaced OSM nodes and uses IPR's surveyed trunks between the parking bays. IPR says which are
  conifers and which fruit trees, and so does OSM sometimes (`leaf_type`, `genus`).
  Conifers are their own shape (`pineGeometry` in `src/map/vegetation.ts`, evergreen in
  winter), fruit trees are small. The woods, parks and gardens are filled up with made-up
  trees, 30% of them conifers in woods, but not next to a surveyed one; young woods (see
  "Young woods" under Unmapped ground) get small, dense ones. Nothing grows on the tracks: a
  made-up tree keeps its trunk 3.5 m off a railway's middle (2.2 m off a tram's) and half its
  crown more, and a surveyed tree standing on a track is left out (`trackClearance` in
  `src/map/vegetation.ts`; not under a bridge, where the room under the deck decides). Mapped
  woods, parks and the survey's green areas run on over 11 km of Prague's railways, and the
  scatter planted trees between the rails there. The dark woodland floor fades out
  over the grass beside it (`woodEdges` in `src/ground.ts`). Rebuild them with
  `uv run build_tiles.py <area> --layers ground`, then `ipr_terrain.py <area>`.
  Run `uv run ipr_trees.py --refresh` first to fetch the latest IPR inventory.
  A crown's top is where the surface models have it; its lower part is drawn out downwards
  in the shaders to where a city tree's crown begins, a sixth of the tree's height above the
  ground and never under 2.2 m (`CROWN_BASE` in `src/map/vegetation.ts`). Left as made for
  the view from above, the crown filled only the top third of the tree, a ball of leaves on
  a long bare pole that read as a palm from the street or across the river. From above
  nothing moves sideways; the shadows are longer by the crown's new depth.
  A broadleaf tree is its crown of tufts on a trunk, with a few boughs up into the crown
  (`crownShape`): the trunk's foot is put on the ground in the vertex shader, from how
  far below the crown the ground is, which rides in each tree's `yearly` number (`STEM`).
  Bare in winter, a tree shows branches running out from the trunk across the whole
  crown, forking twice on the way (`bareTwig`), so from above it is spokes that divide;
  seen from the side (first person) the lines on the tufts down the crown's sides are
  left out, where they would hang like a willow's, and the boughs show instead. Fallen leaves
  gather under broadleaf trees from early October. They thin out from 15 November
  and are gone by 1 December, even without snow. A sheet in each tree’s autumn
  colour lies on the ground, cut into clumps by
  the shader, folded away the rest of the year (no extra draw; on steep ground it is
  level, so it floats on one side and is buried on the other).
  On Medium and above, street views replace those clumps near the eye with individual
  fallen leaves (`src/streetLitter.ts`, `src/webgpu/streetLitter.ts`): curled maple
  and linden shapes with stems, veins and mottled ochre, rust and brown surfaces.
  Their edges follow the local ground, avoiding water, buildings and abrupt steps.
  One mesh holds up to 3,600 leaves within 22 m; placement runs in short slices
  when you move or tiles change. Summer and overhead views hide it, and snow covers
  it gradually. The overhead tree geometry and its existing litter stay unchanged.
  Rendering keeps fixed-capacity mesh pages per tree shape (`src/trees.ts`). A tile
  leases pages containing only its own trees; unloading the tile clears the pages
  for reuse without changing the surveyed or generated tree data. Pages hold 1,200
  broadleaf or 128 shrub/conifer instances. Startup prepares 30 broadleaf, 20 shrub
  and 24 conifer pages; a denser view can add pages without dropping trees.
  Broadleaf shadows use an eight-point rim at every graphics tier, including Ultra,
  while the visible crowns keep their full geometry. `?treeShadows=full` restores
  the original detailed shadows; `?treeShadows=simple` explicitly selects the default.
  The existing twig mask, tree outlines,
  instance buffers and draw count are retained; shrubs and conifers are unchanged.
  `node scripts/check-tree-shadows.mjs` checks
  topology and draw-range restoration; add `--url http://localhost:5191/` for real
  renderer checks and seasonal screenshots. Run `node scripts/check-tree-pool.mjs
  --url http://localhost:5191/` for the existing reuse and shader-preparation checks;
  add `--full-shadows` to check the original detailed mode.
- **Landmarks** (so far Mánes with Šítkovská vodárenská věž, the Týn Church, the Old Town Hall with its tower, St Nicholas at Old Town Square, the Jan Hus memorial and the Marian column on the square, the National Theatre, the Rudolfinum, the Municipal House with the Powder Tower, House Okamura in Břevnov, and the Dancing House) are cut out of IPR's
  photorealistic 3D model instead: a textured mesh of the whole city from oblique aerial
  photographs (summer 2023, about 5 cm/px), published as an I3S scene layer.
  Custom landmarks share one repeating detail texture. The red channel supplies
  plaster and rain streaks, green supplies masonry courses, and blue supplies
  wood grain and brushed metal. Regenerate it with
  `uv run --project pipeline python pipeline/landmark_detail.py`.
  During GLB export, `pipeline/landmark_finishes.py` assigns the surface family
  from each atlas tile name and estimates local ambient occlusion from nearby
  faces. The mesh's `extras.finishView` points to a buffer with one byte per
  vertex (three bits for the finish, five for occlusion). Photos, lettering
  and panes keep their own artwork. The loader projects detail in metres and
  both renderers add angle-dependent highlights on metal.
  Custom landmark windows use the street panoramas and sky from the reflection
  shader in both WebGPU and WebGL. Modern glass gets four times the reflection
  of historic panes. The Dancing House and O2 arena keep their full-strength glass.
  `pipeline/landmark_glass.py` picks the pane tiles by name when exporting a GLB.
  `src/landmarkGlass.ts` marks the matching vertices once at load time, using
  `assets/landmark-glass.json` for older atlases. Rebuild a landmark after changing
  its atlas and remove its old fallback entry when the GLB carries `glassPanes`.
  At the Dancing House, you can walk between the inclined columns on Resslova and
  the curved lobby windows behind them. The outer ribs stand clear of the inner
  glazing, and the panes reflect the sky and riverbank as the viewing angle changes.
  The concrete corner tower stands on a separate pier. Both Prague maps use the
  same custom exterior. The GLB carries its pavement and column outlines so a map
  that falls back to the original survey also keeps its mapped passages.
  Rebuild it with `uv run --project pipeline python assets/dancing-house/build.py`.
  [Dancing House model credits](../assets/SOURCES.md#dancing-house)

  From Celetná, the street passes through the stone vault of Prašná brána.
  An enclosed gallery above the pavement connects the tower to Obecní dům.
  At the entrance on náměstí Republiky, a glass and iron canopy projects below
  Špillar’s mosaic. Both Prague maps use one custom model for the two buildings
  and keep the original survey as a fallback. To rebuild it, run
  `uv run --project pipeline python assets/municipal-house/build.py`.
  The builder reads IPR sheet `BD3_Prah_6-1.gml` from `pipeline/.cache/ipr/`
  and samples roof colours from `public/data/praha_now/landmarks/obecni.glb`.
  [Municipal House and Powder Gate credits](../assets/SOURCES.md#municipal-house-and-powder-gate)

  At the head of Václavské náměstí, the historic National Museum has a ribbed
  glass dome, four slate corner domes and two glazed courts. The staircase
  and fountain share the building’s mesh. The GLB contains the walking surface
  for the terrace and the height of each tread on both maps. The figures and
  water are static. The original survey remains the fallback.
  Rebuild with `uv run --project pipeline python assets/national-museum/build.py`.
  [National Museum credits](../assets/SOURCES.md#national-museum)

  Jindřišská věž has a slate roof, a copper gallery and four clock faces
  that follow the game time. In the GLB, each entry in the node’s
  `clockHands` array gives the first vertex, count, pivot in metres after
  node scale, horizontal right vector (X, Z) and period in minutes.
  Rotate the hands clockwise from noon. Rebuild just the tower with
  `uv run --project pipeline python assets/city-landmarks/jindrisska_vez.py`.
  [Tower credits](../assets/SOURCES.md#jindřišská-věž)

  On Petřín, the lattice lookout tower has two observation galleries, spiral
  stairs and an entrance pavilion on eight supports. Mánes spans the channel
  beside the Šítkov water tower on five open bays, with the gallery roof and
  island terrace visible from the embankment. The swimming stadium in Podolí
  has its glazed indoor hall, descending grandstands, outdoor pools and diving
  tower. Each model can be rebuilt with `build.py` in its asset directory:
  `assets/petrin-tower/`, `assets/manes/` or `assets/podoli-pool/`.
  [Architectural sources](../assets/SOURCES.md#petřín-mánes-and-plavecký-stadion-podolí)

  Across náměstí Jana Palacha, the Rudolfinum concert hall and Charles University’s
  Faculty of Arts each have a custom exterior. The Rudolfinum faces the square
  with its staircase and loggia. Across the tram tracks, the faculty building has
  a recessed entrance arcade and two interior courtyards. Their editable sources
  are in `assets/jana-palacha/`. [Sources](../assets/SOURCES.md#náměstí-jana-palacha)

  At Karlův most, the Old Town tower’s vaulted passage sits at bridge-deck
  height, beside a low stone parapet on the square. At the Lesser Town end,
  two pointed gates frame the short open-air space between the towers. The
  Kampa landing follows the surveyed pavement grade. On the Old Town side the
  raised apron slopes down into Křižovnické náměstí. The bridge surface and
  the walker's footing follow that slope through the change of level. The existing stone
  arches and statues continue across the river. Rebuild the tower models with
  `uv run --project pipeline python assets/bridge-towers/build.py`.
  [Tower sources](../assets/SOURCES.md#charles-bridge-towers)

  House Okamura in Břevnov has a custom exterior with sixteen brick cylinders
  rising to different heights, recessed windows and open roof terraces.
  It uses the full-city map’s existing landmark footprint and survey fallback.
  Rebuild it with `uv run --project pipeline python assets/okamura/build.py`.
  Fantova budova, the historic main station building facing Wilsonova, has a custom
  model of its entrance gable, twin clock towers, glazed canopy and gallery windows.
  Both galleries meet modelled end pavilions with recessed windows, tiled roofs and
  glazed ridge lanterns. Gilded winged wheels crown the two outer clocks. The south
  pavilion has red panels around its end windows, and the north pavilion has oval
  windows and curved iron balconies facing the street. The central roof and platform
  wall follow the IPR survey. To rebuild it, run
  `uv run landmarks.py praha fantova` in `pipeline/`, then
  `uv run --project pipeline python assets/fantova/build.py` at the repository root.
  Run the landmark command for `centrum` as well to register the historic-centre placement.
  Across Wilsonova, four glazed stairwells stand on the forecourt. The model uses their
  individual footprints and a surveyed crown elevation of 220.4 m, with transparent panes,
  arched steel frames and a stair landing visible inside (`src/map/stationStairwells.ts`).
  The National Theatre uses the same custom model in top-down, first-person and
  third-person views. Its curved slate roof,
  gilded crest and three-horse chariots rise above the open Národní loggia and the
  carriage porch facing the river. The main structure follows IPR's survey. The
  columns, carved bays and roof surfaces share one texture atlas. The game loads
  the model with the theatre's usual tile and uses its roofs for rooftop landings.
  To rebuild `public/national-theatre.glb`, run
  `uv run --project pipeline python assets/national-theatre/build.py` from the
  repository root. It reads the cached Prague theatre survey from
  `pipeline/.cache/landmarks/praha/divadlo.mesh.glb`, produced by
  `uv run landmarks.py praha divadlo` in `pipeline/`.
  Žižkovský tunel's north portal is a custom model too, built from code (no photographs
  on it): `uv run --project pipeline python assets/zizkov-portal/build.py` writes
  `public/zizkov-portal.glb`. Scenario `zizkov-portal`.
  The Pražský Semmering's lower viaduct in Hlubočepy is built from code the same way
  (`assets/semmering-viaduct/build.py` writes `public/semmering-viaduct.glb` and its
  `placement.json`): the stone arches, piers and steel span under the map's deck, from
  IPR's 3D model of bridges and a photograph. The deck, its parapet and the railway are the
  map's; the model meets the deck's height and outline as the praha map of 4 December 2026
  has them (`DECK`, `NORTH`, `SOUTH` in the script), so measure them again if the deck
  moves. Its piers are solid on the ground. Scenario `semmering-viaduct`.
  The Jan Hus Memorial uses a custom model in all views. The bronze groups, stepped
  granite base and carved inscriptions share one texture atlas. The model follows
  the existing solid footprint in both Prague maps. The lawn between the steps and
  the fence follows the mapped park outline. If the custom file fails to
  load, the tile uses its original survey mesh. Rebuild the app asset from the
  checked-in atlas with `uv run --project pipeline python assets/jan-hus/build.py`.
  On Václavské náměstí, St Wenceslas rides downhill above the four patron saints.
  At the Old Town end of Charles Bridge, Charles IV stands above the four university
  faculties on Křižovnické náměstí. Both monuments ship with the game and use the
  same models in driving and pedestrian views. Rebuild them with
  `uv run --project pipeline python assets/square-monuments/build.py`.
  The other four Old Town Square landmarks also have custom models. The Old Town
  Hall has a projecting Orloj with static astronomical and calendar dials, a
  stone gallery above the tower clocks and a corbelled oriel chapel. Its council
  houses follow the surveyed roof ridges and dormers. The Gothic portal, carved
  Renaissance window and the recessed windows on the garden side are modelled
  in depth. The Orloj uses separate photographic dial plates and sculpted
  figures on either side. Týn Church has two tiers of
  turrets on each spire. The Old Town church of St Nicholas has a copper dome,
  open bell lanterns and a modelled south front. The Marian Column includes the
  balustrade, shrine, corner angels and the Virgin’s star halo.
  Run `uv run --project pipeline python assets/old-town-square/build.py` to
  rebuild all four, or append `radnice`, `tyn`, `mikulas` or `sloup` to build
  individual models. The Town Hall reads IPR building 80697 from
  `pipeline/.cache/ipr/BD3_Prah_7-1.gml` and uses the projection from the
  full-city map index. The two churches read their original survey GLBs from
  `public/data/praha_now/landmarks/`, generated by `uv run landmarks.py praha tyn mikulas`
  in `pipeline/`. The column needs only its checked-in sources.
  The square’s perimeter houses are also bundled with the game. The north row
  runs from Schier House to Zlatý kříž, the east row from Kinský Palace to the
  White Unicorn. The south frontage faces the Orloj, and four houses on
  Mikulášská face the garden beside St Nicholas. To rebuild a frontage, run
  `uv run --project pipeline python assets/old-town-square/<side>/build.py`
  with `north`, `east`, `south` or `west`. Each builder writes its meshes to
  `public/old-town-square/` and its own geographic placement file.
  At Anděl, Zlatý Anděl faces the tram junction and Nový Smíchov runs north
  along the block behind Plzeňská. Around Karlovo náměstí, Charles Square Center,
  Novoměstská radnice and the Church of St Ignatius have custom exteriors.
  The three commercial buildings have recessed storefronts, glazed doors and
  canopies, with thresholds set from the pavement along each frontage.
  Rebuild these five models and their placement records from IPR sheets
  `BD3_Prah_7-1.gml` and `BD3_Prah_7-2.gml` with
  `uv run --project pipeline python assets/city-landmarks/andel_karlovo.py`.
  For the station, prison and hospital entrance buildings, run
  `uv run --project pipeline python assets/city-landmarks/build.py --recovery`.
  In `recovery.py`, the doorway, outward angle and pavement setback determine
  the origin and exit heading read by `src/recovery.ts`. Check the landing
  against traffic, kerbs and steps when moving a door.
  Both Bartolomějská street façades are built in `bartolomejska.py`. Only
  No. 14 is a release point. No. 7 is a separate landmark on the opposite side.
  At Pankrác, `pankrac.py` places the entrance on the long Soudní wing
  (135647) and adds the low fences along the mapped footpath. The adjoining
  building (136697) is part of the same model.
  `hospital_fronts.py` builds the eight hospital entrances and gates.
  `hospital_elevations.py` sets the window spacing, wall finishes and signs
  on the surveyed street façades. Heights are relative to the pavement at
  each exit. VFN uses the
  pedestrian door beside the vehicle gate on U Nemocnice, Vinohrady the gate
  beside the Šrobárova lodge and Bulovka the south entrance of Building 3.
  At Thomayerova the pedestrian lane runs through the right opening when
  facing the gate from the street. At Motol the adult entrance opens onto
  the terrace at 308.76 m. Footbridge 107440106 connects it to the bank
  above the parking area. Both sites load their walking surfaces before
  choosing the nearest walkable spawn. Check all eight releases with
  `node scripts/scene.mjs run hospital-entrances` on the full-city map.
  At Emauzy on Slovany, the church and its gilded concrete spires load beside the
  surveyed cloister. Rebuild the church alone with
  `uv run --project pipeline python assets/city-landmarks/emauzy_church.py`.
  The full-city map also has custom landmarks beyond the historic centre.
  At Kongresové centrum Praha in Nusle, the public footway runs beneath the
  south façade and the enclosed hotel link spans the west approach. To rebuild
  the Congress Centre alone from IPR sheet `BD3_Prah_7-2.gml`, run
  `uv run --project pipeline python assets/city-landmarks/congress_centre.py`.
  At Barrandovské terasy, the glazed restaurant tower overlooks curved, walkable
  garden terraces above the Vltava. Rebuild the site from IPR sheet `BD3_Prah_7-4.gml`
  with `uv run --project pipeline python assets/city-landmarks/barrandovske_terasy.py`.
  At the Střešovice public transport museum, the tram tracks fan out to the numbered
  doors under four shed gables. Rebuild the depot alone from `BD3_Prah_8-0.gml`
  with `uv run --project pipeline python assets/city-landmarks/stresovice_vozovna.py`.
  At Zbraslav, the sala terrena opens from the park into the courtyard of the
  three Baroque wings. Rebuild the château alone from IPR sheet `BD3_Prah_8-7.gml`
  with `uv run --project pipeline python assets/city-landmarks/zbraslav.py`.
  In Dejvice, the four numbered entrances to the National Technical Library open onto the
  campus forecourts. Rebuild the library alone from IPR sheet `BD3_Prah_7-0.gml` with
  `uv run --project pipeline python assets/city-landmarks/national_technical_library.py`.
  In Kinského zahrada, the lower garden path leads past the fountain to the villa’s balcony.
  A second portico opens onto the uphill walk. Rebuild Letohrádek Kinských alone from
  `BD3_Prah_7-1.gml` with `uv run --project pipeline python assets/city-landmarks/letohradek_kinskych.py`.
  At Břevnov Monastery, the basilica’s south clock gable faces the approach
  and its copper bell tower rises beside the abbey courtyard. Rebuild the church
  alone with `uv run --project pipeline python assets/city-landmarks/brevnov.py`
  using the cached IPR sheet `BD3_Prah_8-1.gml`.
  In Holešovice, four floors of ribbon windows project over the recessed gallery entrance
  on Dukelských hrdinů. Rows of skylights cover the great hall at Veletržní palác.
  To rebuild the palace alone from IPR sheet `BD3_Prah_6-0.gml`, run
  `uv run --project pipeline python assets/city-landmarks/veletrzni_palac.py`.
  Vinohradská tržnice has a glazed clerestory and copper-capped turrets over its
  entrances on Vinohradská and Slezská. To rebuild the market hall alone from
  IPR sheet `BD3_Prah_6-2.gml`, run
  `uv run --project pipeline python assets/city-landmarks/vinohradska_trznice.py`.
  At Branický pivovar on Údolní, a covered timber bridge links the malt house to
  the old brewhouse. The kiln cowl rises above the guild arms on the street gable.
  Rebuild the brewery alone from `BD3_Prah_7-4.gml` with
  `uv run --project pipeline python assets/city-landmarks/branicky_pivovar.py`.
  At Václav Havel Airport in Ruzyně, the public drop-off roads pass Terminal 1’s
  scalloped entrance canopy and Terminal 2’s taller, curved departure hall.
  Both terminal fronts fit on the full-city map. Rebuild just the airport with
  `uv run --project pipeline python assets/city-landmarks/airport.py` using
  the cached IPR sheet `BD3_Klad_1-9.gml`.
  In Troja, both arms of Trojský zámek’s sculpted staircase lead from the garden to the great hall door.
  To rebuild the palace alone, run `uv run --project pipeline python assets/city-landmarks/troja.py`.
  At Rangherka in Vršovice, stone steps lead from the square to the terrace below the château’s entrance balcony.
  Rebuild it from IPR sheet `BD3_Prah_6-2.gml` with `uv run --project pipeline python assets/city-landmarks/rangherka.py`.
  At the Hvězda ice rink in Vokovice, the path from Na Rozdílu runs under the club balcony
  and past the recessed glass entrance. The hall behind it has a shallow roof curved in both directions.
  To rebuild the rink alone from IPR sheet `BD3_Prah_8-0.gml`, run
  `uv run --project pipeline python assets/city-landmarks/hvezda_rink.py`.
  On the full-city map, Eden stadium in Vršovice has a roof lined with solar panels, a red seating bowl and four numbered corner entrances.
  Rebuild the stadium from IPR sheet `BD3_Prah_5-2.gml` with `uv run --project pipeline python assets/city-landmarks/eden_arena.py`.
  In Libeň, the O2 arena’s glazed concourse projects over its north entrance.
  You can cross the forecourt and climb the steps to the ticket doors.
  To rebuild just the arena, run `uv run --project pipeline python assets/city-landmarks/o2_arena.py`.
  On Karlínské náměstí, broad stone steps lead to the three portals of Saints Cyril and Methodius.
  The clock towers flank the choir at the far end of the nave. Rebuild the church from
  IPR sheet `BD3_Prah_6-1.gml` with `uv run --project pipeline python assets/city-landmarks/karlin_church.py`.
  In Karlín, you can walk from the park through Invalidovna’s clocked north entrance
  to the fountain in its courtyard. Rebuild the model from IPR sheet `BD3_Prah_5-1.gml`
  with `uv run --project pipeline python assets/city-landmarks/invalidovna.py`.
  Libeňský zámek overlooks the park on Zenklova. The clock and Prague coat of arms
  sit above the entrance balcony, with a second copper lantern over the courtyard chapel.
  Rebuild the château alone from IPR sheet `BD3_Prah_5-0.gml` with
  `uv run --project pipeline python assets/city-landmarks/libensky_zamek.py`.
  At Jinonický zámek, the vaulted entrance from Na Vidouli passes below the clock turret.
  A second arch links the lower and upper courts. Rebuild just the château from IPR sheet
  `BD3_Prah_9-3.gml` with `uv run --project pipeline python assets/city-landmarks/jinonice.py`.
  In Michle, eight brick buttresses support the metal tank of Kotěra’s water tower
  at Zelená liška. Rebuild the tower alone with
  `uv run --project pipeline python assets/city-landmarks/vrsovicka_vodarna.py`.
  In Chodov, the northwest gate of Chodovská tvrz opens into a circular courtyard
  surrounded by glazed arches and a shingled roof.
  On Vítkov, two staircases lead up to the terrace around Jan Žižka’s horse. A passage runs
  beneath the landing, and the south path continues under the hall’s entrance canopy.
  At Vyšehrad, the Basilica of Saints Peter and Paul has twin openwork stone spires,
  three recessed west portals and patterned slate roofs. Its full-city survey entry
  retains the original mesh as a fallback. To rebuild the basilica alone from
  IPR sheet `BD3_Prah_7-2.gml`, run `uv run --project pipeline python assets/city-landmarks/vysehrad.py`.
  [Basilica model and photograph credits](../assets/SOURCES.md#vyšehrad-basilica)
  At náměstí Míru, St. Ludmila’s twin clock towers flank the rose window.
  You can climb the nineteen steps from the square to the carved west portal.
  On Sladkovského náměstí in Žižkov, staircases climb to the north transept and
  the portal beneath St Procopius’s clock tower. Rebuild the church alone from
  IPR sheet `BD3_Prah_6-1.gml` with `uv run --project pipeline python assets/city-landmarks/svaty_prokop.py`.
  At Žižkovská věž, the viewing cabins have recessed glazing and ten dark figures
  climb the three shafts. Průmyslový palác at Výstaviště has two exhibition
  wings, a glazed entrance gable and an open frame beneath the clock. In Podolí,
  both waterworks halls have tall windows and round lights above them. Eleven
  river figures stand on the south tower façade. In Dejvice, Hotel International’s
  stepped tower ends in a lantern, spire and star above the entrance on Koulova.
  In Obora Hvězda, you can walk through the avenue gate to the six-pointed
  summer pavilion. The copper roof folds over the star’s wings, each with
  red-and-white shutters. [Hvězda model sources](../assets/SOURCES.md#letohrádek-hvězda)
  At Jiřího z Poděbrad, the Church of the Most Sacred Heart has a broad clock
  tower above its brick nave. The house at Ambrožova 1565/8 in Žižkov has a raised
  stair bay and an arched stone doorway. Behind the timber fence, shrubs flank the gate,
  with a tall silver birch on the left and two shorter conifers on the right. Rebuild the models and their
  footprints with `uv run --project pipeline python assets/city-landmarks/build.py`
  using the cached IPR building sheets. [Žižkov, Výstaviště and Podolí credits](../assets/SOURCES.md#žižkov-výstaviště-and-podolí) · [Dejvice and Vinohrady credits](../assets/SOURCES.md#dejvice-and-vinohrady)

  Prague Castle has 30 custom exterior landmarks on both Prague maps. The Third
  Courtyard includes the Old Provostry, granite obelisk and St Vitus’s Golden Gate.
  The western towers have octagonal belfries and tapering stone spires, with
  recessed panels, carved leaves along the ribs and stone finials.
  Above the porch, the south transept window has modelled stone tracery and inset
  grisaille glass. The Great South Tower has a clock, gilded grille and two arcaded
  copper lanterns under a gilded Bohemian lion. The curved copper helmet and
  four onion-capped turrets rise above the weathered grey stone of the shaft.
  The New Provostry and chapter houses line Vikářská. On the
  opposite side of the cathedral, Vladislav Hall has stone cross-windows above the
  gardens. The New Royal Palace wings and Holy Cross Chapel enclose the courtyards.
  The New Royal Palace has slate roofs above the South Gardens and red-tiled
  cross-wings. Its two Third Courtyard balconies stand on columns. Below the
  garden, the former Theatine monastery and adjoining houses line Zámecké
  schody. The Paradise Garden wall follows the stairs with stepped coping and
  recessed arches. The map continues to supply its collision line.
  St George’s Basilica, the convent, the Rosenberg and Lobkowicz palaces, the
  burgrave’s house, Golden Lane and the defensive towers continue east to the gates.
  Six palaces surround Hradčanské Square. In the Royal Garden, Queen Anne’s
  Summer Palace has a columned loggia below a curved copper roof, alongside the
  Ball Game Hall and the Riding School. Close models stream with their tiles.
  Charles Bridge uses the distant Hradčany skyline.
  Rebuild the models and placement data with
  `uv run --project pipeline python assets/prague-castle/build.py` from the root.
  It reads the full-city tiles and IPR building sheet `BD3_Prah_7-1.gml` in
  `pipeline/.cache/ipr/`. In a worktree, pass `--sheet` with the path to the
  existing sheet. [Asset credits](../assets/SOURCES.md#prague-castle).

  At St Nicholas on Malostranské náměstí, steps lead from the sloping square to
  a recessed oak doorway beneath the west balcony. Paired columns support its
  stone balustrade. The curved façade has recessed arched windows, projecting
  pediments and a statue of St Nicholas in the upper niche.
  Eight pairs of arched windows line the south side of the nave. In the college
  courtyard, the shorter north wall meets a polygonal stair. Gabled dormers rise
  from the tiled roof, with a small copper lantern on the north-east wing.
  The dome stands on a windowed drum behind the east choir. The municipal tower
  has its own street door beneath the Lesser Town arms, a bronze bell behind
  sloping louvres, a railed gallery and four dials with raised, fixed hands.
  Both maps use the same model. Rebuild it
  with `uv run --project pipeline python assets/mala-strana-nicholas/build.py`.
  It reads the full-city survey generated by `uv run landmarks.py praha mikulas-ms`
  in `pipeline/`. Each area's survey model serves as its fallback.
  `pipeline/landmarks.py` takes the mesh's pieces over the landmark's OSM footprints
  (a little wider) and keeps the triangles inside. Blender (`pipeline/landmark_bake.py`)
  then bakes their colours onto the landmark's clean model from IPR's city model
  (LOD3): straight walls and roof edges, without the mesh's trees and lumps, about 100
  faces and one texture of about 5 cm per pixel (Mánes: 1.2 MB, against 2 MB and
  18,000 triangles for the mesh's own). Roofs take their colours from straight above,
  as the camera sees them; walls from straight in front, except where that meets the
  underside of something (an onion dome bulging over the simpler drum LOD3 has), which
  the camera never sees, so they take what's above instead. The game hides IPR's and OSM's buildings in that
  footprint and draws the model there (`landmarkModel` in `src/tiles.ts`). The photographs have the day's light
  in them, so the model is lit evenly, as if every face looked up, and still darkens at
  night. The collision footprint stays OSM's. `pipeline/landmark_colours.py` writes a
  separate `.warm-v1.glb` final model with the photograph's warm-colour adjustment
  baked in; the active GLB scene carries `landmarkColourVersion: 1`. The browser skips
  its pixel pass for that marker and still adjusts older unmarked GLBs. The output
  manifest references the versioned files. To convert existing assets without
  rebuilding geometry, run `uv run --project pipeline python pipeline/landmark_colours.py
  --area-root public/data/centrum_now --output-root /tmp/sop-landmark-colours/centrum_now`
  (add `--dry-run` to validate without writing). Keep the old GLBs and original
  manifest until the new app is live: an older client would adjust the warmed files
  again. Review the staged manifest and assets before activating them in shared data.
  A monument OSM doesn't map as a building (the Jan Hus memorial) isn't in the tiles:
  its OSM outline is copied into `MONUMENTS` in `landmarks.py`. It is cut to that outline
  with hardly any margin, keeps its lowest metre (its steps), and is marked `solid` in
  `landmarks.json`, so the game stamps its footprint into the collision grid as it does
  a building's.
- **Roof colours.** Pitched roofs are terracotta tiles (a palette matched to reference photos of Prague's roofs, brick-red rather than orange, with each tile a little redder or duller than the next; the landmarks' photographs get the same warming in the final GLB, or on load for older models, and where a landmark's photograph shows a red roof, the roof shader draws the same tiles at the photograph's brightness: `shadeLandmark` in `src/shading.ts` and its port in `src/webgpu/buildings.ts`), as nearly all of them are in Prague;
  flat roofs generated from footprints use bitumen, gravel or membrane, with the sheet
  seams aligned to the building walls. OSM's `roof:material` and `roof:colour` can make
  a roof grey slate or green copper instead, down to single building parts (the cathedral's grey roofs
  and copper domes), and `pipeline/roofs.py` corrects landmarks OSM gets wrong or leaves
  out, including wings of the Castle that both OSM and IPR draw as one building.
  Churches OSM says nothing about get slate. IPR's roofs take their colour triangle by
  triangle, from the OSM building or part holding at least half of the triangle (seen
  from above): IPR's triangles can be much bigger than a small part, such as a bay's
  copper roof.
  A flat roof nobody measured gets its tile colour greyed (`flat_roof` in
  `pipeline/ipr_buildings.py`: 35 % of the terracotta in grey), which came out pink in
  big plain faces. The game draws those eight exact colours as a warm grey instead
  (`PINK_FLAT` in `src/tileWorker.ts`), so no rebuild is needed; at the next rebuild of
  the buildings, lower the share in `flat_roof` to 0.12 and the table matches nothing.
  The level top of a pitched roof (a tenement's or a mansard's crown, the slopes rising
  to it) is drawn as sheet metal whatever the photos called it (`src/map/crownRoofs.ts`).
- **Stop shelters.** OSM maps many tram and bus stop shelters as small buildings that IPR
  doesn't have; the game draws them as a glass-roofed shelter on posts with a bench and an
  advertising panel, not as a little house (`src/map/stopShelters.ts`). Maps built since
  the pipeline marks them (`shelter` on the building, from `amenity=shelter`) use the
  mark; older maps take small narrow buildings along a tram track for shelters, which
  leaves bus-stop shelters as houses until the next rebuild.
- **Colours from the photo mesh.** Where `pipeline/mesh_colours.py` has run, IPR's
  buildings take their real colours from IPR's photorealistic mesh instead of the
  palette: each roof face its colour and material (tiles, slate, sheet metal, copper;
  flat roofs bitumen, membrane, gravel, planted or paving), and each building its
  plaster. Only faces under 3° count as flat: the shallow back slopes of tenements,
  which IPR codes flat up to 14°, are sheet metal (`LEVEL` in `pipeline/ipr_buildings.py`). The photographs were taken on a summer
  morning, so the light is taken out first: the sun's direction and a light model are
  measured on the data itself (`--calibrate`), samples in the shade of other buildings
  are left out, and walls or roof faces seen only in shade count as unsure (their
  colour can't be recovered from the near-black shadows). Unsure roof faces take the
  colour of the rest of their roof, and a building's faces of one material that differ
  only a little are evened out; unsure walls take the colour of a measured neighbour they share a wall
  with (`borrow_walls`), else the palette. The facade's style comes from the building's
  age (IPR's Stáří zástavby, `pipeline/building_age.py`) where that is known. At the High
  graphics setting roofs also get aerials, chimney pots, small dormers and thicker moss
  (`src/map/roofClutter.ts`, `?clutter=on|off`). In the cold months and under snow one chimney
  in five lets out a wisp of smoke (`src/chimneySmoke.ts`). A roof cover given in
  `roofs.py` or OSM still wins. Only colours and material classes leave the pipeline;
  the game draws its own tiles, slate, metal pans between standing seams (`sheetRoof`
  in `src/shading.ts` and `src/webgpu/buildings.ts`), and on flat roofs bitumen in metre-wide
  rolls with their laps and patched repairs, membrane sheets with paler welds, gravel,
  sedum and paving, all with sun-bleached patches and grime round the drains. The rolls,
  patches and glazing bars run square to the roof's walls: `roofEdges.ts` works out each
  flat roof's direction from its outline and keeps it in the fraction of the material
  number. A dark roof the photos call bitumen but which is clearly coloured is drawn as
  what it more likely is: blue as a glass roof, olive or brown as a dried-out sedum roof
  (`darkRoofAs`). Weathering and facades go on top. Mansards (roof faces steeper than 60°)
  get a row of windows (`mansardCoords` in `src/facades.ts`). Roof windows are found in
  the mesh's colours (level 14, `detect_windows`); chimneys are placed by rule on the
  ridges (`pipeline/roof_details.py`), since the mesh is too coarse to show them; both
  go into the building's own triangles, so they cast shadows and take the weather.
  What stands on flat roofs is made up by rule too (`src/map/roofDetails.ts`, roofs from
  `src/map/iprRoofs.ts` or OSM footprints): lift houses on tall blocks or a hatch on lower
  ones, rows of air-conditioning units with fans on top and a duct from each row, vents,
  vent stubs, a walkway of slabs from the way up to the plant on bigger roofs, skylights on
  halls and solar panels. It's seeded by the roof, so a roof keeps the same things.
  In `centrum`, walls are measured for 42 % of buildings and 93 % of roof faces get a
  colour.
- **Building import over water.** IPR footprints with at least 60% of their area
  over mapped water are omitted, keeping moored boats out of the building model.
- **Underground buildings.** OSM buildings tagged `location=underground` (the passage
  under the main station's forecourt, civil-defence shelters, underground garages) are
  left out (`extract` in `pipeline/osm_area.py`). Where IPR had nothing over them, the
  game used to extrude them as boxes, and they were solid to cars.
- **Streets on a building's roof.** A street mapped a layer up but not as a bridge or
  a tunnel runs on the roof of what's under it: Wilsonova (layer 1) over the main
  station's hall, which stood solid across the six lanes. A building on the ground
  there loses what the street's carriageway covers (`on_roof` in
  `pipeline/osm_area.py`, by the tags' width), with the median between its
  carriageways (gaps under 8 m, `ROOF_GAP`) and without the scraps left over (under
  25 m², `ROOF_SCRAP`). Not service roads: those mapped a layer
  up are rooftop car parks, on the roof itself. In Prague the hall is the only
  building it cuts (November 2026).
  At the station itself, the upper kerbs continue across the entrances to the
  lower concourse. The map follows the upper carriageways and their central
  reservation between those entrances (`pipeline/wilsonova.py`). Indoor footways
  and stairs confined to basement floors stay out of the surface walking network.
  Farther south, the lower pick-up road passes under both carriageways. The upper
  deck follows the surveyed kerbs and preserves the lightwell in the median.
  Traffic uses the deck height on Wilsonova and the original ground down the ramps.
  The lining of the neighbouring tunnel ends where the ramp opens to the sky.
- **Magistrála.** From the main station to the Liberecká end of V Holešovičkách,
  each direction follows its own smoothed height profile through junctions and over
  bridges. The profiles preserve the climb and the slope towards the kerbs.
  Ground and bridge decks use separate profiles wherever the roads cross at different levels.
  At a slip road on a shared deck, a three-lane road can divide into two
  through lanes and one exit lane. Where the lane counts agree and the slab
  has room, the through lanes continue straight and the outer lane fans out
  alongside painted chevrons. The reverse layout handles an entrance ramp.
- **Roads joining bridges.** A short piece of the upper carriageway can disappear where
  the approach meets a bridge at an angle over another street. During assembly,
  `pipeline/bridge_joins.py` checks the approach across its width against the deck,
  the raised ground at its end and the road below. Where the upper road drops and
  recovers within 16 m, the deck and the driving graph can continue to that landing.
  A shallow gap along one side needs no raised pad: both sides must meet the
  deck within 0.2 m, followed by a short graded apron onto the supported road.
  The apron ends where the next two metres have a compatible grade. The terrain
  mesh follows that new transition across all lanes, including changes of level
  partway along a driving edge.
  The lower street keeps its terrain. To compare map builds, run
  `node scripts/check-bridge-decks.mjs praha --ride-joins --save joins.json`.
  Its ride check ranks joins by how much the pitch over a 4 m span changes in 2 m of travel.
  Add `--junctions` to review the first 24 m of each connected driving arm
  at bridge ends. This follows the assigned level, even when another deck is
  nearby. It reports joins over 1.5 m, at least three consecutive missing
  metre samples, rises or drops over 3 m at more than 30% grade within 16 m,
  and overlapping surfaces that come within 0.5 m then separate by over 2 m
  in either direction. A single bridge can appear at both ends. Inspect the
  coordinates in `junctions.findings` at street height before deciding on a
  repair. These findings do not change the deployment gate.
  The tracks have a checker of their own: `node scripts/check-rails.mjs praha --save
  rails.json` (add `--against` an earlier run's file to see what changed, `--strict` to
  fail on new places) lays every railway and tram track as `src/ground.ts` does and walks
  it a metre at a time. On the praha map of 4 December 2026: 748 km of railway with 183
  breaks over 0.5 m and 749 steps over 1 m where stretches meet, most of them where a track
  carried over a dip (`carriedRails`) meets the ground (up to its 1.2 m lift by design,
  more where one OSM way ends inside a lift or two tiles decide differently); 354 km of
  tram track with 205 steps over 1 m, nearly all deck/ground: gaps of a few metres in a
  deck's `deckRails` (the tram ramp up to Barrandov), laid on the ground 20–29 m below.
  A railway carried over a dip (`carriedRails` in `src/ground.ts`) now runs on from where it
  rises RAIL_LIFT over the ground to where it's back within 0.15 m of it, and ends on the
  ground; a tile's pieces of track are joined end to end first; at a switch the branches
  are worked out again from the highest one's height there; a track's end against a bridge
  starts at the deck's height (the deck it runs along, not one crossing over it); and each
  tile gets the railway beyond its edge, 400 m of it with the ground's heights and the deck's
  where it runs onto a bridge (`railReach`, `pipeline/rail_reach.py`), so two tiles work a
  track out alike where they meet. Where the tile beyond has a ground mesh, the heights are
  its mesh's along the track (kept by `tin_tiles.py`), so assemble again after new meshes. Against the same map: breaks over 0.5 m 183 → 73, steps
  where stretches meet 1,137 → 143 (over 1 m 749 → 111). Where the ground under a track
  falls far steeper than a railway can (12 % at 50.1300, 14.2581: the map's track beside its
  embankment, or a hollow the terrain model has), the track is still carried up to 20 m clear.
  A tram's track is settled by height where its levels from the map left a step in it
  (`structures.settle_levels`): it was laid on flyovers it only crosses under at an angle
  (Těšnov, Strašnice, Nusle) and under decks it runs on where the street there is paved as
  a street (Hlávkův most over Štvanice, Libeň, the ramp up to Barrandov). A short run that
  steps more than 1 m at both ends takes the level of the runs either side when that level
  is there all along it and the track then runs on without a step. Tram steps over 0.5 m
  142 → 43, breaks along a stretch 124 → 115.
  A tram that comes into view takes the level `deckRails` gives its track there
  (`railLevelAt` in `src/tiles.ts`), so one already up on a high deck isn't put on the
  street under it; from there it moves on and off decks as anything else does.
  Where a surveyed ballast bed meets the street, the tile shares approach heights with
  the worker so the wheels and rendered tracks follow the same transition.
  A bridge outline with no street or track on it (a tram's deck from `osm_area.track_decks`)
  that the map ends short of the wall it comes off is carried on to that wall
  (`to_wall` in `pipeline/structures.py`): the tram's bridge by Mezi Vodami ended 1.5 m in
  front of its ramp, with the street 6.5 m down between them.
- **Crossing widths.** At junctions where road surfaces merge, zebra bars are limited
  to the crossed street's width plus 2 m on each side, adjusted for the crossing angle.
- **Terrain.** IPR's bare-earth model on a 4 m grid per tile: the ground, buildings,
  walls, trees, cars, people, trams and the camera sit at their real height, cars
  pitch, roll and roll downhill, and the ground is hill-shaded.
  Missing samples after the city survey and optional LiDAR come from ČÚZK DMR 5G.
  The first build downloads the required 4 km blocks at 2 m spacing into
  `pipeline/.cache/dmr5g`. Each block overlaps its neighbours by a sample on
  either side for interpolation. Use `--no-dmr-gaps` with `ipr_terrain.py` or
  `window.py` to reproduce the older extrapolation offline. Rebuild adjacent
  tiles together when switching sources to avoid steps along the old map.
  Railway profiles use the terrain lattice where the city scan ends, skipping
  terraces and water. At level crossings, paired through tracks keep their
  crossing panels and kerb openings even on flat ground.
  On exposed carriageways the terrain mesh also checks short dips against the 2023 LiDAR.
  Where the road on both sides meets the scan and the scan follows a smooth grade
  through the dip, the mesh uses the scanned surface across the affected lanes.
- **Street placement.** Traffic-light poles and shared-bike rows move towards the
  pavement when their mapped positions fall on a carriageway. Tram-wire supports
  move out of the road too; a span is omitted when neither side can support it.
- **Bridges and tunnels** have heights of their own, above and below the bare ground
  (`pipeline/structures.py`). Where one meets a street on the ground it's at the
  ground's height, and in between its height runs evenly from end to end, along the
  ways and through junctions (Blanka's underground ramps).
  Components whose anchors are all known, tunnels included, use a distance-weighted
  harmonic graph solve, linear on chains and continuous at junctions. Components
  with an unknown anchor retain the previous two-nearest model, so an out-of-map
  portal cannot erase a supported tunnel interior. (Tunnels kept the two-nearest
  model until 18 November 2026: past the cover rule's pins both nearest pins lay by
  one portal, so each half of the Strahov tunnel ran level from its own portal and
  the halves met under Strahov in a ramp of 103 %, where players got stuck;
  `TUNNELS_HARMONIC = 0` brings it back to compare.) Selection uses
  every way in a component, preserving bridge/tunnel joins. See
  `docs/bridge-height-continuity.md` and `docs/tunnel-propagation-compatibility.md`.
  Bridge continuations are resolved across chunks before a loose end is tied to
  the ground. Explicitly mapped different decks remain separate even where their
  inferred heights are close, while a shared OSM node keeps a physical join.
  Rebuild affected `streets` chunks and then terrain for these rules; old street
  caches remain readable, and mixed old/new records in one connected bridge
  component require a streets refresh before terrain can be built. See
  `docs/bridge-contact-results.md` for evidence and remaining height limitations.
  Bridges follow IPR's 3D
  model of Prague's bridges wherever it has them, so a deck rises and falls as the
  real one does. Tunnels keep a few metres of ground over them, more away from their
  portals, and wherever two cross on different OSM layers, the upper one clears the
  lower. They're put on levels (bridges 1, 2, …, tunnels -1, -2, …) so that ones
  crossing at different heights never share one. A bridge's outline as OSM draws it
  (man_made=bridge) shares a level with the streets on it, all the way along a deck
  that climbs. (Until 18 November 2026 only the ones near the height of the street
  that covers most of it did: Wilsonova's viaduct falls 10 m to Bulhar, where its two
  carriageways got a level of their own and the outline stood as a slab 6 m over
  them, the trams laid on its top; `OUTLINE_ALONG = 0` brings it back to compare.)
  A railway or tram bridge that OSM maps only as its tracks tagged bridge, with no
  outline and no street's bridge over it, gets one from the tracks: each track's bed,
  2.5 m either side, the tracks side by side joined (`track_decks` in `osm_area.py`).
  Without it there was no bridge at all, only a gap in the embankment open to the sky
  (the tram over Mezi Vodami). A railway viaduct's outline is at its track's height, from the embankments where the
  track comes off it (`track_ends` in `structures.py`), and a way under it that the
  outline covers in plan isn't its deck: the Semmering's lower viaduct in Hlubočepy was
  laid at the valley's floor, at the height of a footbridge over the stream beneath it.
  The rails on such a viaduct are on its level wherever they follow its own track
  (`OnLevels.own_track`; the terrain layer keeps those tracks as `tracks`): the
  footbridge runs along under it, and a stretch of track was laid on the footbridge, 23 m down.
  A railway near its track but not along it crosses under or over it and isn't on it (the
  line in the valley under the same viaduct). A way that runs along the track the
  outline's length is on its deck whatever its own profile says: Branický most's footway,
  at its ends' height, put the railway bridge 5 m over the Vltava.
  A bridge with only tram tracks on it gets its ends the same way, where the tracks come
  off it onto the street: the tram viaduct over Krejcárek in Libeň lay flat at IPR's top,
  223.5 m, 10–25 m over the streets at either end.
  A railway bridge's track gives its ends only where it leaves through the outline's ends,
  not where branches leave its side (Vysočany's deck lay 7.5 m under the main line), and
  with its ends known IPR's top doesn't make it one height. Unless the tracks pass under
  it: where IPR's deck is more than 3 m over both ends it keeps IPR's top (the railway
  bridge over Argentinská took a tram's street under it, 7.8 m down). A track's end on
  another bridge's outline isn't an embankment, as it reads the street under that bridge.
  A railway with no railway bridge's own track isn't on a deck carrying a car road (the
  yard at Malešice under the Štěrboholská radiála, laid 12 m up). Each tile settles its
  railway together with 150 m of it beyond its edges, so neighbouring tiles agree where
  they meet. One railway outline holding tracks on IPR's decks more than 3 m apart is cut
  between them into a piece per height: at Vysočany the main line at 213.5 m and branches
  crossing under it at 206 m were one deck, a slope patched with IPR's faces, with steps
  along the branches and the main line's end 5 m under its deck.
  The railway's tunnels (`railway=rail` with `tunnel=yes`) are tunnel levels with the track
  on their floor, as the streets' tunnels are (`pipeline/rail_tunnels.py`,
  `structures.rail_tunnel_pieces`). Before December 2026 the map laid no track in them
  and the terrain didn't know of them: at Vysočany two tracks leave a deck at 206 m through
  tunnels under the main line's embankment (212–213 m), come out into a cutting at 205.5 m
  and run 30 m onto a bridge at 206 m, and nothing was drawn between the two decks, so both
  ended in mid-air. The ways come from the extract of OSM's tracks `di_tracks` keeps, with
  its moved nodes, so a tunnel ends exactly where the tiles' rails stop. They are worked
  out after the bridges' decks. A portal's height is the track's it runs on into: on a
  railway bridge's deck (within 6 m of the portal) the deck's; else the cutting's floor
  along the track (the lowest ground in 40 m, unless the ground comes back up to within
  1 m of the portal's after it, a dip such as a street under the line 30 m out of the
  Vítkov tunnels, where it's the portal's own ground), and within a railway's 3.5 % of a
  deck further on. Never the lowest ground round the portal, as a road tunnel's: at
  Vysočany's south portal that is the street under the deck, 2–7 m down. Tracks coming
  out of one mouth (portals within 8 m) share its height: two tracks 4 m apart in a Vítkov
  tunnel otherwise lay 2 m apart, and the level's 4 m lattice laid each in a saw-tooth.
  Between its portals a tunnel runs evenly, and evenly through where its tracks meet
  inside. Each railway tunnel is on a level of its own where it runs near another tunnel,
  whatever their heights (the two Vítkov bores come within a few metres of each other).
  Where the terrain model's slope over a mouth reaches out past OSM's portal (the ground
  at the portal 2 m or more over the cutting's floor), the tunnel is carried out along the
  track to the floor (`rail_tunnels.extend`; 32 ends, 284 m in praha), and its mouth gets
  a face there as a street tunnel's does, as wide as the bore (run on sideways across the
  main line's embankment beside Vysočany's tunnels, it put that bridge's end 4.5 m down).
  Until then the track was cut back to the floor (`rail_portals.py`, 31 places, 268 m),
  which left the mouth buried and the track running into the slope. The tunnel's outline
  covers its whole way, and its stretch in `bridgeTracks` (level below 0) takes the open
  track's metres along it out of a portal, which the game then doesn't lay on the ground
  as well. A tunnel that never goes 2.5 m under the ground is track on the ground
  (`rails`, `tunnel: true`). A bridge outline mapped over
  another (`layer` 2 and up) stays apart from the one under it: at Michle the main line's
  bridge over Záběhlická's was one deck at the street's height, 8.3 m under the railway.
  A tram track running off a deck over a notch in the ground (the bridge drawn short of its
  abutment) gets a pad at the deck's height, as a street does (`structures.track_pads`):
  at Malešice a tram track came off its bridge onto the floor of the railway cutting it
  crosses, 6 m down.
  A railway's deck instead runs on along its tracks to where the embankment meets it, up
  to 8 m past OSM's outline (`structures.rail_deck_ends`): west of Balabenka the yard's
  deck ended over the slope down to the street under it, and every track stepped under a
  parapet across it.
  The metro stations' corridors and
  stairs (OSM tags them as tunnels too) are left out, both as tunnels and from the
  walking network: footways and stairs underground that are indoors, reach a metro
  entrance or come within 30 m of a station or platform. Underpasses away from the
  metro stay. A connected tunnel that never reaches 2.5 m below the ground is
  treated as a passage at street level; its streets lose their tunnel tag when no
  underground level covers them.
  A bridge with a street on it is paved as pavement from parapet to parapet, with the
  carriageway laid over it between granite kerbs. The carriageway is as wide as the
  street, or wide enough for its tram tracks with a lane either side (on most Legií
  OSM's 7 m leaves the tracks out). Where the survey has no deck for a bridge, each end
  is as wide as the street on the ground it carries on from, measured over that
  street's last 25 m, and the carriageway goes over from one end's width to the
  other's (`bridge_ends` in `pipeline/kerbs.py`, the edges' `deck`): on the D0 at Řepy
  the bridges were 10.75 m wide against 14 m on the ground, with the deck showing in
  wedges between. The lanes keep to the narrower end, and a kerb that would lie on
  another street's carriageway (a slip road drawn over the motorway it joins) is left
  out. Bridges in `BALUSTRADES` (`src/ground.ts`; most
  Legií so far) get a stone balustrade instead of the plain parapet: a rail on balusters
  between pillars, each with a stone ball on top.
  Charles Bridge's deck is a straight band. OSM's outline of it takes in the piers'
  cutwaters, the triangles sticking out on both sides, which would otherwise be raised
  to the deck with a parapet round them. `pipeline/charles_bridge.py` finds them in
  the outline (the corners well out from the walkway's centre line) and writes
  `src/charlesBridge.json`: each pier's outline, the parapet line across it and the
  statues on it. The game (`src/statues.ts`) cuts the cutwaters off the deck's level
  and draws them as stone piers about 4 m below it, with a body under the arches. On
  the parapet over each pier stand its statues and groups, thirty of them, and
  Bruncvík on his column beside the bridge. They're low-poly figures on pedestals,
  facing the walkway, listed by OSM's name with how many figures each has and the odd
  feature: Nepomuk's bronze and halo of stars, the Calvary's crucifix with Mary and
  John, the Pietà, the groups on rocks, mitres, croziers, books and the Christ child.
  Within 75 m in a street view, the John of Nepomuk monument uses its photographed bronze,
  gilded palm and stars, coat of arms and three cast plates. The entire monument
  shares one texture atlas and one draw. The lighter figure returns beyond 90 m
  or when you switch to the overhead view.
  Each tile builds its share into one mesh at the deck's height, and the pedestals are
  cut out of the deck's level, so you walk round them. The bridge's lamps are gas
  lanterns on slim posts standing on the parapets: the surveyed lamps within 2.5 m of a
  parapet's line are moved onto it and drawn so (`bridgeLamp`), and the floodlights in
  the river under the arches are left out. `?nostatues` leaves out the statues and
  piers, keeps the deck as OSM has it and the lamps as the survey has them.
  Once the tile is drawn, each gas lantern sits at the height and centre of the
  coping beneath it. The close models show fluted iron columns or curved wall
  brackets, with brass burners and six mantles behind clear glass. At dusk
  the mantles light up beneath an enamel reflector. Beyond 40 m the lamps use their
  simpler heads. At street level the wall shows courses of sandstone and
  separate coping stones. The pedestrian deck is paved with granite setts.
  From the river and Kampa the sixteen vaults are open from one side to the other,
  with wedge-shaped arch stones, a coursed soffit and cutwaters reaching the water.
  Their four groups share one atlas and load within 400 m of the bridge in a street
  view. The original deck, piers and tile draw are used overhead.
  Cars, trams and people drive or walk onto a bridge or into a tunnel where it meets
  the street and off it at the far end; parapets and tunnel walls keep them in, and
  whatever is on one level and another passes by. Under a bridge a round hole opens in
  it above you, as in a passage; in a tunnel a wider one opens down to it, the ground
  round you shown as bare earth. Everything else under the ground stays hidden
  (`track` and `view` in `src/tiles.ts`, the meshes in `src/ground.ts`). The car
  network keeps the tunnels and the magistrála, so traffic drives through them.
  At street level, a road tunnel has a lit concrete ceiling and tiled walls. The
  mapped tunnel way sets the ends of the roof, leaving the approaches open to daylight.
  The floor follows the map. Its headroom and finishes are inferred. From inside,
  the renderer omits just the pieces of the terrain mesh that enter the lane
  (`src/map/tunnelInterior.ts`, `src/map/tunnelEarth.ts`). A tunnel's outer walls stop
  half a metre under the ground over them, so an underpass only 5 m under its street
  doesn't show their tops in it (`tunnelLayers` in `src/ground.ts`).
  Where two tunnel levels overlap at about one height (Žižkovský tunel's shelter
  galleries, level -1 beside the main passage on -2), the smaller level's walls are left
  out within a metre of the larger one's floor, which keeps its walls whole: the
  galleries' walls stood across the passage, and with both levels' walls left out the
  corners of each opening were posts (`sharedBore`). Smaller by reach in the tile (its
  outline's diagonal), not by area: a passage runs on, a gallery complex is compact, and
  in the junction's tile the galleries once had 16 m² more floor than the passage. The lining leaves out a wall across
  the way only within 6 m of the way's ends (`WAY_OUT`, the way out at a portal), not at
  the notches in a floor's outline where a gallery joins.
  Where a wall at a step in the ground stands across a tunnel's way with the tunnel's
  floor at its foot, it is the tunnel's portal: the wall is open to 4.4 m over the
  floor and only the lintel above is drawn (`tunnelDoors`, `DOOR_H`). Such a wall comes
  from a floor listed in `pipeline/terrain_floors.json` (Divadelní under Národní), or
  from the face the pipeline puts across a tunnel's way where it goes into a hillside
  (`_faces` in `pipeline/dtm_heights.py`). Žižkovský tunel's north portal at the end
  of Thámova has a model of its own in front of that face (`assets/zizkov-portal`,
  `src/customLandmark.ts`): the rendered headwall, the granite arch, the funnel of side
  walls out to two piers, ivy over the rest of the face (its outline taken from the map)
  with rubble walling under it beyond the piers, the railing along the top, the 2.7 m
  height limit and the pedestrian zone and tunnel name signs, and a tube that darkens
  inwards and ends black 40 m in. From street level the black end is left out and the
  tunnel's lit lining shows past the tube; from inside the tunnel the whole tube is (its
  walls stood in the lining, and its end was a wall you walked through); from above,
  where the lining isn't drawn, both are there (`landmarkTube` in `src/surface.ts`).
  The game draws it only where the map has the face, a level
  forecourt at its foot (`hasFace`). Its front is drawn before the tiles' coarse depth,
  which slopes across the face and cut a triangle of sky out of the headwall.
  Seen from above, the tunnel isn't drawn behind the opening (the tiles' coarse depth
  hides it), so the opening is filled with the tunnel's dark there (`DOOR_DARK`, a
  layer with `aboveOnly`); from street level that coarse depth and the fill are hidden
  (`tunnelEarthView` in `src/surface.ts`), the ground's own depth does its work, and
  you see into the lined tunnel. A tunnel's level reaches 12 m out of each portal at
  the portal's height (`PORTAL` in `pipeline/structures.py`), but only 4 m out of an end
  on a listed floor, less where the floor climbs away (`FLOOR_PORTAL`, `floor_reach`: 4 m
  flat over the ramp out of Žižkovský tunel left a step of 0.5 m) (a tunnel's outline is its way's width and 1.5 m of
  walkway either side, or for a way for walking or cycling with its width mapped that
  width alone, `own_width`: Žižkovský tunel's was 7.5 m wide, past its headwall and its
  ramp's walls, with gaps either side of both mouths from inside): the floor has the
  street's own height up to the mouth, and the 12 m left a step of 0.26 m across the road
  where the level ended (4 m, a step of 0.5 m on the ramp out of Žižkovský tunel). Out
  of a face the outline ends `FACE_PAST` in front of it all along it, even where the way
  meets the face at an angle. From inside a tunnel the walls' backs and the ground's depth
  are drawn in the tunnel's dark (`earthView` in `src/surface.ts`): drawn in depth alone,
  they let the sky through past a mouth's edges. The lining stops where the ground over
  it runs out, and its ceiling keeps its height to there (`clip` in
  `src/map/tunnelInterior.ts`): it came down to the floor as a curtain in both of
  Žižkovský tunel's mouths. A portal model's front is drawn from both sides from inside,
  so the mouth has the arch's shape.
  A road can change levels partway along an edge. Traffic, buses and the developer
  tool that puts a car back on the road use the level at that point along the lane.
  A named deck or tunnel is used where the loaded tile has its surface and height.
  A ground-level crossing under the same bridge still follows the ground.
- **Life.** Arcade car physics against the 0.5 m collision grid (`src/car.ts`), in
  which buildings raised 3 m or more off the ground (OSM `min_height`, like a covered
  bridge between two houses) leave the way under them open; AI
  traffic that keeps to its lane, brakes for anything ahead, pulls out round a car
  standing in its way where the street has room (and waits behind it where it hasn't).
  Drivers start steering around parked cars even across straight-through junctions
  and keep their order when returning to the same lane from opposite sides.
  Traffic honks at you standing in its lane (the whole queue behind you joins in, later and
  less often; a cyclist rings the bell), after 5–10 s goes round you too, on whichever
  side has room and on through a junction the street crosses straight, with the queue
  following. A car stopped close behind you backs up to make room to turn if the way
  behind it is clear. Traffic gives way to the right (`src/traffic.ts`) and stops at red
  lights; pedestrians on the footpath network who round its
  corners, step past parked cars and bikes in their way, leap out of the way of fast
  cars and get knocked over, then get up again (`src/people.ts`). Bicycles do not
  make pedestrians run or leap away. Traffic and
  people live within about 330 m of the player.
  Pedestrians step round each other too, keeping right when they meet someone; on a
  path too narrow to pass they fall in behind someone slower, and when two meet in a
  doorway one waits and then turns back. They spread across footpaths, squares and
  pedestrian streets. A street the walking network follows down its middle (one without
  a pavement mapped as a path of its own) is walked on its pavement, a little in from
  the kerb, found from the map's carriageways (`src/carriageway.ts`) when people first
  walk it. Where only the far side has one, they cross to it and stay there until it
  ends. Without a pavement wide enough, they keep to the street's edge, as in an
  old-town lane or a living street. Walls, buildings, fences and hedges stop them
  however they move (a tree or a post in the way, they step round), and paths that
  run on inside a building (an indoor corridor, a way through a block with no passage
  open in the map) aren't walked. The `pedestrian-paths` scenario checks passing,
  walls and pavements.
  When the game replenishes people and ordinary traffic, it prepares each nearby
  street's spawn weight once for that pass (`src/spawn.ts`). Cars still check the
  current traffic before each placement, and pavement-driving cars are gathered
  before each pedestrian-obstacle step.
- **Narrow streets.** Where a two-way street has under 4.6 m to drive in, between the
  kerbs or between the parked cars, the traffic keeps to the middle and slows with the
  width, from 30 km/h at 4.6 m to 18 km/h at 3 m (`narrowSpeed` in `src/network.ts`).
  Lanes and speed go stretch by stretch: where the survey has a street narrowing part of
  the way along (some 2,900 streets in Prague, often for 12 to 50 m where parking starts
  on one side), only that stretch is narrow (`stretchesOf` in `src/laneMiddle.ts`). A
  narrow place of 12 m or more, with gaps under 20 m in it, is cut into pieces whose
  widths lie within 0.4 m of each other, each as wide as its narrowest point; the wide
  parts keep their usual width and speed. The lane eases towards the middle before a
  narrow stretch, 0.1 m sideways for each metre along, and back out after it.
  Two vehicles meeting on such a street pass each other at 12 km/h where there is room
  for both, 20 cm or more between them. Where there isn't (two cars with about 4.3 m
  between the parked cars, a bus and a car with 5 m), they take turns
  (`src/narrowRuns.ts`). Taking turns goes by street: a street narrow anywhere is taken
  in turns as a whole, as narrow as its narrowest stretch. A car about to drive along
  narrow streets claims them, as far as the next street it could wait on or 150 m, and
  one coming the other way that couldn't pass it waits at the end of the street before
  until it is through. No car starts on a narrow street, nor so near one that, already
  moving, it would roll in before it could stop to wait; they come in from its ends, as
  do parked cars joining the traffic over the pavement.
  Taking turns stretch by stretch, with cars waiting partway along
  a street, locked cars in a grid of narrow streets; how that was measured and why the
  game does it this way is in [Narrow streets along their length](narrow-streets.md). Once a
  car waits for an oncoming one, no more go in behind the first. A car that has
  waited a few seconds goes another way instead if it is going nowhere in particular
  (not a bus, a taxi on a job, a lorry), which also keeps two cars in a grid of narrow
  streets from each waiting for the street the other holds. It takes the fewest streets
  from that junction to a street it could wait on (not narrow, not a dead end, long
  enough for the car), and only if it may go into every narrow street on the way now; it
  claims them all at once (AI council topic 14). With no such way it keeps waiting. Only one car at a time
  goes into a narrow dead end, as it has to come back out. Your car standing in the
  street, or coming the other way, and a wrecked car are waited for too. Someone stuck
  behind a car that stands still for no reason it can see (not at a light, a bus stop
  or in a moving queue) goes in anyway after 20 s, and `Traffic.narrowEscapes` counts
  how often. This came from the AI council (topic 9);
  `node scripts/check-narrow-meeting.mjs` drives two vehicles at each other on streets
  from 2.9 to 5.4 m, on a wide street with a 40 m pinch, and two into a dead end,
  checks that no car starts on a narrow street or too near one to stop, and puts a car
  that turns aside on a small street map with the way on held, clear, or a dead end.
  Swerving round something keeps within the surveyed kerbs, empty bays included, and a
  car ahead of a siren pulls over only where the room between the parked cars lets it
  by, both rather than OSM's width tag.
- **Crowds.** The busier the streets around you, the more people: 500 to 600 round the
  Old Town Square and on Charles Bridge, a couple of hundred in Vinohrady or on a
  housing estate, a few dozen on the edge of town. They come and go out of sight as
  you move, turn up more often on the busier streets and, at a junction, lean towards
  the busier way. How busy a street is comes from a footfall map
  (`pipeline/build_footfall.py`, `src/footfall.ts`). There's no open data on where
  people walk, so it's pieced together from what draws them: OSM's shops, cafés,
  sights, schools and pedestrian streets, how many buses, trams, trains and metro
  trains leave each stop on a weekday, and a short hand-made list of the places
  tourists crowd.
- **People waiting at stops** (`src/stopWaiting.ts`; `scenarios/bus-stop-waiting.ts`,
  `tram-stop-waiting.ts`, `funicular-waiting.ts`). At the bus and tram stops and the
  funicular's stations near you a few people stand round the sign, facing the street, some on their
  phones: more where more lines stop, on busier streets and at the busy hours (nobody
  publishes how many wait at a stop, so the roads' hourly load from TSK's counts stands in
  for it). Passers-by stop to wait one at a time; a stop that comes into view already has
  its people. When a bus pulls up, a few get off at its doors (more at a busy stop, at the
  busy hours and at the end of the line) and those waiting for its line walk to the nearest
  door and get in; the bus waits until they have, up to 25 s. Some give up after a while
  and walk on. Trams work the same way: people stand along the platform behind the sign
  (a tram is some 30 m long), get off at a door of each section and get on at the nearest
  one, and the tram waits for them. On the Petřín funicular (and the NH hotel's) they stand
  on either side of the track at each station, wherever there's ground (OSM doesn't say
  which side the platform is on), and nobody waits out of hours. The cars keep to the
  clock, so they don't wait for anyone. Three times as many wait for Petřín's as the
  street's busy hours would say, and half as many for the hotel's: a guess, as nobody
  counts them. On a tram you drive, `src/passengers.ts` lets people off and brings
  passers-by over; the people waiting for its line get on too, and the doors stay open
  until they have.
  A bus you drive does the same: pull up with its front by a stop's sign, stand still and
  press **X** (the Doors button on a touch screen) to open the doors. A few passengers get
  off, more at the end of its line (when the stop's name is the one on its display), and
  the people waiting for its number get on; a bus without a line only lets people off. It
  can't move off with the doors open; they shut by themselves once nobody is left to get on
  or off, or press X again (`scenarios/bus-doors.ts`). Close up (first and third person) each
  door's two glazed leaves swing in about their outer edges, as on the Citaros in PID's
  fleet, over about a second (`Car.passengerDoors`, slots 3 and 4 of the car door swing,
  which a bus's cab doors don't use); traffic buses open them while they stand at a stop and
  shut them in their last second and a half there. From above the doors don't move.
- **Tour groups** (`src/tours.ts`, `scenarios/tour-group.ts`). By day (most from about
  10:00 to 18:30, fewer in heavy rain and on lower crowd settings) up to three guided groups
  go round the sights near you: the Orloj, the Týn church, Charles Bridge, the Lennon Wall,
  the Castle and others (`TOUR_STOPS`, placed in front of each sight by hand from OSM; which
  sights tours stop at isn't published anywhere). A group of 7–16 stands round its guide
  in a half circle, a few looking about, for a minute or two, then follows the guide, who
  holds up a bright umbrella rain or shine, slowly along the footpaths to the next sight a
  few hundred metres on, waiting for anyone who falls behind. After two to five sights the
  tour ends and everyone goes their own way. Groups start out of sight, as if they'd been
  there a while. Someone frightened off or knocked down leaves the group; without its
  guide, or held up for 45 s, the group breaks up. Passers-by give way to a guide and to
  anyone standing in a group or at a stop.
- **Bikes and motorbikes.** Cyclists and motorcyclists ride with the traffic, and bikes
  and motorbikes stand on the pavements around you: E gets you on one. A collision that
  knocks a rider off or hits an unattended bike
  leaves the bike lying on its side until someone gets on. Take one from someone
  riding it and they're pushed off (knocked down if it was going), then run. Hit
  something hard and you're thrown off (a motorbike takes a harder knock than a
  bicycle). Get out of anything doing more than about 15 km/h (car, bike or tram)
  and you fall and get hurt.
- **Riding a bike or motorbike** (`src/twoWheel.ts`, in every view, for the one you ride;
  riders in the traffic keep to their lanes as before). It turns by leaning: steering
  asks for a lean and the rider takes a moment to get there, so turning in and swerving
  lag a little, and at speed the turns are wide (a motorbike at 40 km/h, leaned 43°, goes
  about 16 m round). At walking pace the handlebars steer it directly. The tyres' grip is
  shared between leaning, braking and accelerating: the throttle eases off in a bend by
  itself, but the brakes don't stand the bike up for you, so braking hard while still
  steering into a bend slides it out from under you, and you slide along the road beside
  it. Rain and snow take grip away, so it leans less (30° on a wet road instead of 43°),
  and a shower starting mid-bend can slide it out. The brakes stop a motorbike from 50
  km/h in about 11 m and a bicycle from 25 in about 5.5 m; the handbrake button is the
  back brake alone, which skids. Braking hard down a street steeper than about 15 % sends
  you over a bicycle's handlebars. Pedalling has an extra push at low speed: 450 W up
  to 18 km/h, fading to the normal 250 W by 29 km/h. This gives quicker starts while
  keeping level cruising around 32 km/h, with about 24 up a 4 % street, 19 up 8 % and
  14 up 12 %; downhill it coasts up to about
  50. Stopped on a hill, the rider puts a foot down. Pedalling or accelerating takes it
  forward again after a light collision bounces it backwards, including uphill.
  Kerbs: a bump head-on, but riding straight at one faster than about 22 km/h on a
  bicycle (36 on a motorbike), or at a
  step much higher than a kerb, throws you over the bars; crossing one at a shallow angle
  (under about 20° to its line) washes the front wheel out. The `bike-handling` scene
  checks it. The developer panel's Grip, Steering response and Acceleration sliders also
  set how far you can lean, how fast you lean, and how hard you pedal. On foot,
  Space jumps (not at a tram stop, where it waits for a tram); in the air, a car can't
  knock you over. Move towards a bridge parapet, roof edge or steep drop and jump. Press Space again
  (Jump on touch, A on a controller) during the fall to open a parachute. It stays
  open until you land. Steer through freefall with A/D or the stick. W dives for speed. Under the canopy,
  You lean with the wing as you turn. W pitches you forward for speed and S leans you back for a slower landing. With the chute
  packed, drops onto solid ground are harmless up to 6 m. Beyond that, impact speed
  determines the damage, and a fall of 25 m or more is fatal. If you land in the
  river you return to where you jumped. Jump at a car that's standing still and you climb onto it and can
  walk over its bonnet, roof or boot and drop off the other side. If it drives off with
  you on top, you ride along until it goes faster than about 30 km/h and throws you off.
  From street level, the player keeps their walking avatar on either vehicle. Nearby
  traffic riders use the same close-avatar pool. Cyclists turn the cranks while
  pedaling and hold their angle while coasting. A motorcyclist keeps both boots
  on the pegs through a turn. Both riders put the left foot down at a stop.
  Up close, `src/twoWheelerStreet.ts` builds the roadster and city bikes. Šlapeto
  has a curved pink frame and a white basket. Pedálek has a broad silver frame,
  blue skirt guards and a shallow front rack. The wheels turn with distance
  travelled, even while coasting. The overhead camera uses the lightweight
  figures and bikes from `figures.glb`. Rebuild the fitted hand and foot motion
  with `node assets/rocketbox/actions.mjs` and check contact with
  `node scripts/check-riding-poses.mjs`.
- **Shared bikes.** Rows of bikes use real station locations, but fictional operator
  names: Pedálek for the blue nextbike bikes and Šlapeto for the pink Rekola bikes
  (`src/bikeshare.ts`, `build_bikes.py` below). Taking one starts a rental,
  and leaving it within 25 m of a station of the same system returns it and ends the
  rental; left anywhere else it's only parked and still yours. You pay as you go by the
  system's GBFS pricing plan where available (nextbike: 39 Kč per begun half hour,
  at most 500 Kč a day); Šlapeto uses a fictional game price of 1 Kč/minute. Each
  interval is charged when it begins, and the hint shows the price so far. A rented bike left
  more than 300 m from you, burnt out or gone costs a fee of 500 Kč (1,000 Kč when the nearest
  station of its system is over 3 km away).
  Rental time and fares continue across the weekly clock rollover; a lost bike pays
  its final interval before cleanup ends the rental. Stations with unknown operators
  or invalid pricing plans do not offer bikes. `node scripts/check-bikeshare.mjs`
  checks rental accounting and cleanup offline.
- **Buses.** A few red and white city buses drive Prague's real bus lines around you
  (`src/buses.ts`, from PID's timetables): each follows its line from junction to
  junction, shows its number and where it's going on the boards at the front and by the
  front door, pulls up at its stops for 10 to 15 seconds and goes on, holding up the
  traffic behind it. Where a line leaves the streets on the map, the bus carries on along
  the main roads and is replaced once out of sight; without `buses.json` all buses just
  drive the main roads. You can take one like any car, but it's slow to pick up speed,
  wide in the turns and shoves smaller cars aside. On both the full-size bus and the minibus,
  you can see the validator at the entrance, the driver's glazed partition
  and the raised seats over the wheels. The close minibus is a short-bonnet
  conversion with a raked windscreen and a blue roof. Its driver and displays
  sit further back. A nearby full-size bus also shows its line number in amber
  above the rear window. From above, the route number sits ahead of the roof fans.
- **Bus timetables.** The departure board at a bus stop shows the next scheduled boarding
  departure per line at that platform alongside countdowns for simulated buses approaching
  the stop. Schedules use representative weekday, Saturday and Sunday service in game time.
  The map loads the platform's timetable when you approach a stop. See [the bus timetable plan](../plans/038-bus-timetables.md).
  The Prague map also contains a pilot for line 227. Its buses join loaded roads out of sight
  and follow the published stop sequence for each trip. They wait at a stop if early, and
  actual road traffic can delay them. The board uses the live countdown when it can match
  the simulated bus to the scheduled trip at that platform.
- **Bus stops and riding a bus** (`src/busstops.ts`, `scenarios/bus-ride.ts`). Every stop of
  the bus lines has a sign on the pavement beside where the bus pulls up: a blue plate with
  a black bus, lying flat so it reads from above, and the stop's name on the pole. It goes
  past the surveyed kerb and off the whole carriageway (its parking bays and the trams' bed
  count as road), never back into it from a wall, and up only once the ground there has
  loaded. A tram stop's pole does the same, out from the track on its right to the first
  ground off the carriageway, the pavement or the platform between the track and the cars
  (on its left where the right has none: an island between the tracks). Standing at one, the board lists the buses coming to it and to the stop of the
  same name across the street, counted down from where they are. Few buses are about at a
  time, so when none of your side's lines has one on its way, one is sent: it joins the
  line 220–400 m back, out of sight, and comes along it. Hold Space to wait, as at a tram
  stop. When it stands at the stop, E gets you on (F takes it over, throwing the driver
  out, as a carjacking). The strip lists the stops ahead: W/S or a tap picks one and the
  ride runs at 6× until 200 m before it; Shift speeds up at any time; E gets you off at the
  next stop, or at once while it stands. Held up for 10 seconds between stops, E lets you
  off where it is, and held up within 40 m of your stop you get off by yourself. The PID
  ticket covers buses (10 seconds to buy one), and riding without one risks an inspection
  at each stop you ride to, as on a tram: the bus waits there for your answer. Nobody
  parks at a bus stop: parking keeps the kerb clear from a bus's length behind the stop to
  just past it (`busStopZones`, asked by the tiles' parking through `world.noParking`).
- **Lorries.** Box trucks and articulated lorries use only the motorways and,
  further than 6.5 km from the Old Town Square, the trunk and
  primary roads (the suburbs with the depots and warehouses); they never appear in the
  centre or in parking spaces, and one that turns onto another kind of street is removed.
  They are slow to pick up speed and swing wide in the bends. The refrigerated
  lorry has a short day cab. The tractor has a tall sleeper and a curtain-sided
  trailer. At street level the cabs share a section-based builder (`src/lorryCab.ts`).
  The tractor and trailer carry different fixed registrations. Each lorry keeps
  its original simplified body above the street-detail range.
- **People and two-wheelers** are a small kit built in Blender from code
  (`assets/figures/build.py` → `public/figures.glb`): a low-poly person with a skeleton
  and clips for standing, walking, jogging, running, jumping, falling, getting up,
  riding, getting into a car, hauling someone out of one, and an arrest (hands up,
  handcuffed, led away, and the officer's side of it; and a tackle: the dive, being
  brought down, cuffed on the ground and got up again), plus a bike and a motorbike. The walk, jog and run place the feet first (on
  the ground they stay put, rolling from heel to ball) and reach them with the legs;
  in the game the two gaits either side of someone's speed are blended, in step. At
  load, `src/figures.ts` plays every clip through and bakes the posed vertices into
  textures, so the whole crowd is one instanced draw call. Rebuild with `blender -b --factory-startup -P assets/figures/build.py`; add
  `-- --preview DIR` to render a few frames of every clip.
  People are dressed for the game's date when they're made (`WARDROBE` in
  `src/figures.ts`): coats in the cold months, bare arms mostly in summer. In rain (not in
  snow) three in five of the walkers put up an umbrella (`src/umbrellas.ts`): one
  more instanced mesh over the crowd, drawn only while it rains.
- **Life-size people in first person** (`src/rocketbox.ts`): from street level the 24
  passers-by nearest you on High (within 36 m, less in a crowd; 32 within 45 m on Ultra,
  fewer and nearer below High) are drawn as avatars from the
  Microsoft Rocketbox library instead, walking, jogging, running and standing with that
  library's motion-captured clips; their feet keep pace with how fast they actually move.
  Each person switches to their detailed model when it finishes loading. If one model
  is missing or slow, other people can still appear, including uniformed crews whose
  base model and outfit are ready.
  The civilian in the navy overshirt wears the same outfit on foot, on a bicycle and
  on a motorbike. Up close, the fabric weave and bevelled trainer soles are visible.
  The lighter street model carries the same face and outfit in the shared crowd atlas.
  In a crowd, a nearer walker can take a detailed model's place from a civilian farther
  away. Walkers at similar distances keep their models as they pass one another.
  On Medium and above, ordinary walkers farther down the street wear those same
  fourteen outfits on lighter models. Their idle, walk, jog and run poses are baked
  into a texture, so walkers in the same outfit can share a draw call. The limit
  is twice the tier's close-avatar allowance, up to 64. The overhead view keeps
  its original figures. Rebuild the models and clothing atlas with
  `node assets/rocketbox/crowd.mjs` after building the full avatars.
  Each civilian outfit also comes in a few hand-picked colourways (`src/avatarDyes.ts`),
  dyed in the shader at the texture's garment regions, so the fourteen outfits make 125
  looks. A pedestrian's colourway is picked by chance from the
  colours their overhead figure wears, mostly the ones nearest its top, so winter's dark
  coats bring out dark colourways. They wear the same one on the close model and the
  street model. Skin, shoes, belts, inner layers and white stripes keep their texture.
  In the cold months (`WARDROBE.cold` above a half, December to February) the four outfits
  with shorts, a strappy top, a T-shirt or rolled sleeves aren't worn by passers-by: those
  people come in a jacket, a cardigan, a blazer or a long-sleeved dress instead (`WINTER` in
  `src/rocketbox.ts`). The models have no winter coats. The player keeps the character they chose.
  Drivers and uniformed crews keep their outfits. To add a colourway or an outfit, mark
  the garment's rects in the body texture (512 units, rows from the top) and list its
  colours there; the shader has a GLSL and a TSL copy (`src/webgpu/avatars.ts`). Every
  avatar shares one dyed shader up close and one in the street crowd, with the regions as
  uniforms (on WebGPU read from the mesh being drawn). Each avatar is compiled as it loads,
  one after another (`Rocketbox.warmKind`; yours behind the loading screen when the game
  opens in a street view), and nobody is shown life size in an avatar before that: the
  crowd draws them meanwhile. The avatars share their shaders, their shadow's too on
  WebGPU (`configureRenderer`), so this mostly finds them built and catches the few
  variants. Each avatar is also drawn for two frames shrunk to nothing where you are, for
  the shadow pass, which `compileAsync` leaves out. Without it, stepping into the street
  mid-game built 5–10 shaders in the first frame with people up close; with it, at most 3
  a frame. Keep it that way: a shader per avatar was compiled the
  first time each outfit came into view, mid-walk. The street crowd loads once you're
  on the street; its shaders are compiled before anyone walks in it (`compileAsync`),
  then each batch is drawn once, shrunk to nothing, one a frame, for the builds that
  only a draw makes (on WebGPU each batch has its own, and the shadow pass). Without
  that, its first frame built 15–18 shaders on WebGPU.
  On WebGPU, High and Ultra also group close people with the same model and material
  into shared colour draws, and merge each model's opaque parts for its shadow draws
  (`src/avatarBatches.ts`, `src/webgpu/avatarBatches.ts`). Each person keeps their own
  pose and clothing colours. When uploading the shared bone buffer, after the renderer
  updates the world transforms, the batch reads each rig's current pose afresh. An earlier
  skeleton read during render preparation must not leave the moving avatar a frame behind.
  The skinning node also lives on the original batch material: three.js observes that
  material when deciding whether to refresh GPU bindings. A node added only during
  conversion leaves colour draws using old bones between shadow-map refreshes, making
  the player jump back and forth while walking. `scripts/check-avatar-batches.mjs`
  checks this refresh decision as well as the uploaded poses.
  Original rigs guide occlusion culling; transparent and unsupported parts retain their
  original rendering. The retained batches are warmed
  before they replace those originals, including after switching up from a lower tier.
  Custom uses them with High's close-avatar budget or greater. `?avatarBatches=off`
  keeps the original rendering for comparison. Read this part when changing avatar
  shaders, warm-up, culling or tier transitions: replacement materials must refresh
  with their originals, and manager-owned shader graphs must be released on disposal.
  The player's model starts loading alongside the animation clips. The player gets
  a random avatar each session and keeps it when switching between
  first and third person, including after the detailed models are freed and reloaded.
  In third person the player turns into a sideways step while the camera keeps looking
  ahead. Backing up runs the stride in reverse, at the speed the player actually travels.
  Faster movement lengthens the stride. The slow-run and sprint clips top out
  at about 190 and 227 footfalls per minute. The supporting shoe rolls about the
  ball of the foot while the hips travel past it. Starting from rest shifts weight
  from a supported pose; reversing follows the slowdown through zero. After a
  sidestep the feet keep their landing direction until the next movement.
  During a sidestep the chest, neck and head turn back toward the player's sightline
  while the feet keep the captured step. Looking behind the body releases that turn.
  Phone calls, falls and other actions keep their own head poses.
  On uneven ground the player's knees and ankles follow the floor under each shoe.
  The captured swing and toe-off still set the step. Crossing an open edge, standing
  on a car or leaving the ground releases the terrain adjustment.
  Standing, each takes turns with a few ways of waiting (`STANDING`: shifting their weight,
  looking round, texting or calling on a phone, with a phone in the hand). In the rain
  anyone with their umbrella up holds it in the left hand, with Rocketbox's umbrella clip
  standing and that clip's left arm over the walk when moving.
  The player and nearby pedestrians keep their avatar when they jump, fall, get up or
  interact with a car. These actions follow the figure animation's clock. Rebuild
  them from `public/figures.glb` with `node assets/rocketbox/actions.mjs` after editing
  the poses. The two dustmen use the male-adult-10 and male-adult-17 avatars with their
  own high-visibility jackets, reflective bands and work trousers. Their riding pose follows
  the truck's steps on slopes, and the bin handle stays within reach as the bin tilts. From above
  they use the simpler figures in crew colours. Rebuild their clothing textures with
  `python3 assets/rocketbox/workwear.py` (Pillow, NumPy and basisu).
  Nearby police, paramedics and firefighters also use uniformed avatars. Police wear navy
  jackets marked POLICIE. Medics kneel to treat a patient, and firefighters wear helmets
  and brace the nozzle as they spray. Service outfits load when the crew is close enough
  to see. A nearby responder can take the place of a more distant civilian in the same
  avatar budget. Separate courier and rider groups use their usual figures.
  The avatars' code (with the
  texture and mesh decoders only they use) and the files (about 18 MB, in `public/rocketbox/`)
  load the first time first person is on (`src/lifesize.ts` imports `src/rocketbox.ts`
  then). A game opening in first or third person starts on them while the map loads:
  your own avatar and the clips at once, the crowd's once the map is in (so they don't
  hold up its tiles), and after Start the loading screen waits, 15 seconds at most, for
  your avatar and its shaders (`preload` and `warm`), so the game doesn't open on your
  stand-in. Two minutes after leaving first person, paused or not, they're freed again
  (`freeAfter`); the next look from the street loads them from the browser's cache
  (`scenarios/life-size-lazy.ts`). `?rocketbox=0` keeps the
  usual figures, to compare (`window.__drive.lifeSize.enabled` from a script or `bench.mjs --ab`).
  Rebuild with `assets/rocketbox/build.sh`; the avatars' list is in both it and `AVATARS`.
  The clips are read from Rocketbox's original FBX files and moved onto the avatars' own
  bone axes (`assets/rocketbox/clips.mjs`): converting them in Blender gives each file
  different axes, and the knees bent backwards. They're stored as 16-bit numbers, the
  standing ones at 15 frames a second, and joints that hardly move (most fingers) as one pose.
- **Birds** (`src/birds.ts`): by day in dry weather, flocks of pigeons arrive from beyond
  the view, wheel round a spot above the roofs for a minute or so and leave; over the
  river they're a few gulls gliding. Overhead and at a distance, one instanced mesh draws
  their silhouettes and a wingbeat narrows the span. A flock comes down as the overhead
  camera zooms in and shrinks away among the roofs. From the street, nearby pigeons have
  folded, barred wings, a green and violet collar and pink feet. The head dips to peck, then
  bobs as the bird walks. On takeoff the flight feathers spread and beat at the shoulders.
  Up to 24 close pigeons share these model parts (`src/streetBirds.ts`).
  `t.flock('pigeon' | 'gull')` puts one over you.
  On the ground, small groups of pigeons peck about on open ground just past the edge
  of the view; they take off when you come within 3 m on foot or a moving car within
  7 m, climb into a flock, circle nearby and come down on open ground again or fly off.
  `t.pigeons(ahead)` puts a group in front of you.
- **Café terraces** (`src/terraces.ts`): from 10 April to 27 October the cafés,
  restaurants and pubs that OpenStreetMap tags with `outdoor_seating` (and its beer
  gardens) have tables under square parasols outside: 1,212 places in `praha`
  (`pipeline/build_terraces.py` → `terraces.json`; a map without the file has none). OSM
  doesn't say where the tables stand or how many, so each place gets a row of two to
  six on the open ground nearest its point on the map, along the house, wherever a
  table fits clear of walls, roads and water; on a narrow pavement that may be one, or
  none. In first and third person the nearest tables have folding chairs on crossed
  steel frames, wooden slats and supporting ribs under the parasol. Up to 24 settings
  share two batches, one for the furniture and one for the coloured canvas. The
  overhead view and distant tables share the original single mesh. Nothing collides
  with them yet.
- **Cars** are built the same way (`assets/cars/build.py` → `public/cars.glb`): one
  low-poly body per type (hatchback, city car, saloon, coupé, estate, SUV, people carrier, 1980s saloon,
  van, small van, pickup, taxi, police), shaped for
  the view from above, where the bonnet, cabin, windows and roof show, with a little
  of the sides, wheels and lights towards the edges of the screen; on top, the black
  scuttle and the wipers under the windscreen, an aerial, a glass roof panel on the
  saloon and the SUV, and the ribs pressed into the van's roof. `src/car.ts` puts
  each car's colour on the paint. At street level the cars within the close-car range (graphics table) have rounded
  tyres, recessed rims and dark wheel wells. The wheels roll with distance travelled
  and the front pair turns into a bend. Distant cars and the overhead view use the
  simpler wheels. Up close, each body has light clusters fitted to its actual wings,
  brake and reversing lenses, fictional badges and matching Czech plates at
  the front and rear. The same individual lamps go dark when broken. Tinted windows reveal
  the dashboard, steering wheel and upholstered seats. The mirrors, latches and inner
  armrests move with their doors (`<type>_door1` to `4`, each with its origin on the hinge).
  The handle sits ahead of the door seam even
  where the window slopes past it. Open both doors to see the fixed centre pillar and
  painted sill. The inside trim follows the wheel arch without repeating the outside
  panel's creases. The wiper blades follow the curved windscreen, with their pivots on
  the black strip below the glass. Check the handles with `node scripts/check-car-fittings.mjs`.
  Check that bonnet and engine-cover edges meet the wings before compression with
  `blender -b --factory-startup --python-exit-code 1 -P assets/cars/check_joins.py`.
  Each street body downloads separately when its type comes within 14 m of the close-car range of the street
  camera. Inside the close-car range the sculpted shell takes over when ready. Until then the car
  keeps its fitted wheels and original body. The new shells share those wheel mounts and
  door pivots. The hatchback has a short bonnet, a raked tailgate under a small spoiler and
  a broad painted pillar behind the rear doors, the estate a longer roof, and the SUV a
  taller, blunter nose with black cladding round its arches and along its sills. The estate,
  the SUV, the people carrier and the state police car carry low roof rails that follow the
  roof on three feet. The van's cab sits behind its front wheels, with a short bonnet, a
  fixed quarter light between the windscreen and each door, and a high waist. Each has an amber
  repeater on the front wings, red reflectors in the rear bumper and a tailpipe under
  it. The cars have a fuel flap on the right; those with a tailgate have a rear wiper and a
  high brake light, and the van a pair of back doors with hinges. The pickup is a
  full-size truck: a bonnet at chest height, a tall grille, a shallow band of glass and a
  recessed, ribbed load bed. At street level the paint and glass mirror the street more
  faintly and out of focus than from above (`CAR_REFLECT.street` in `src/car.ts`): a
  sharp, bright street on every panel made smooth bodies look crumpled.
  Each kind of car has a front and a back of its own: slim
  lamps with a daytime strip and a narrow grille on the hatchback, an upright grille in a
  bright frame on the estates and liftbacks, a deep grille over lamps in the bumper on the
  SUV, tall lamps and an unpainted bumper on the vans, a grille the size of a door on the
  pickup. A design is drawn on the body's own skin, each part placed by how far across the
  car and how far up the bumper it is. The close models share panel and glazing tools in
  `assets/cars/coachwork.py`. The estate's long roof ends over a low loading lip, while
  the liftback has a sloping rear window and a raised edge above the number plate.
  The full-size van has a raised roof and pressed steel rear doors. The bonnet meets
  a recessed six-sided grille with the number plate on the bumper below it. Each
  headlamp pairs a broad reflector with one outboard projector. The van’s GLB includes
  a fitted floor (`undertray: true`) that clears the fog lamps. The compact van has
  asymmetric glazed doors and a rear wiper. Both have a load partition, a sliding-door
  track and a ribbed roof. Only the cab doors open. The GLB stores the fore-aft position
  and height of the windscreen header in `cabHeader` for the mirror and visors.
  Rebuild both with `blender -b --factory-startup --python-exit-code 1 -P assets/cars/cargo.py`
  or add `-- van` or `-- smallvan` to build one.
  The pickup has a separate crew cab and short bed, with running boards under the doors
  and a rear bumper step. From above the tailgate you can see the ribbed floor, wheel
  housings and tie-downs. Rebuild the close model with
  `blender -b --factory-startup --python-exit-code 1 -P assets/cars/rancher.py`.
  The side windows' frames, seals and glass share their divisions along every
  edge: with different counts the corners opened into slits one could see through.
  Four more kinds stand and drive among the others. The city car (`mini`, the Schade Pico
  and its like) is 3.6 m long, with a wheel at each corner, a short curved bonnet
  and upright rear lamps flanking the hatch. Its plate sits low in the bumper.
  Rebuild it with `blender -b --factory-startup --python-exit-code 1 -P assets/cars/pico.py`.
  The people
  carrier (`mpv`) is a tall family car whose windscreen runs on from a short bonnet, with a
  quarter light beside it, a panoramic roof and a pair of folding seats visible through
  the rear glass. Rebuild that body with
  `blender -b --factory-startup --python-exit-code 1 -P assets/cars/prostor.py`.
  The small van (`smallvan`) is a panel van
  on a car's floor, mostly white; some of the delivery vans on the pavements are these.
  The 1980s saloon (`classic`, the Schade 140 L) is rare: a three-box body with flat
  panels, rectangular lamps in bright frames, bright bumpers, a rubbing strip along the
  doors, rear-wheel drive and weak brakes, in the solid colours of its day. Its louvred
  rear engine lid, pillar vents and slim rain gutters are visible from the pavement.
  Rebuild it with `blender -b --factory-startup --python-exit-code 1 -P assets/cars/classic.py`.
  The city car
  has six broad spokes, while the pickup rides on six-lug steel wheels with wide tyres.
  The estate has paired spokes and the SUV has two-tone forks. The taxi has seven
  swept spokes and the people carrier has eight. Through the alloys you can
  see the brake disc turn past the caliper. To reuse these assemblies in another engine,
  run `node assets/cars/export_wheels.mjs /tmp/wheels.glb`. The uncompressed glTF file
  contains one `<type>_wheels` group per car, in metres with +X forward, +Y up and +Z
  to the right. Attach just the matching group to the car. Steer the front `_hub` nodes
  around Y and roll each `_wheel` around its parent's Z axis, preserving its initial
  orientation. The calipers steer with the hubs and the wheel wells stay on the body.
  Colours are in `COLOR_0`. The browser builds the same parts from `src/streetWheels.ts`.
  For complete cars in another engine, run `node assets/cars/export_cars.mjs /tmp/prague-cars`.
  Each standalone GLB contains the close body, doors, wheels and cabin in the same
  coordinate system. The files need no external textures or meshopt decoder. Keep
  the door nodes' local origins as their pivots. Tint the `Paint` material and
  multiply by the linear vertex colours for the baked shading. The lamp and plate
  materials remain separate. Drivers, registration characters and live instrument
  graphics come from the game and are omitted from this export.
  Run `node assets/cars/export_commercial.mjs /tmp/prague-commercial` for the
  two buses, two lorries, dustcart, fire engine and ambulance. Their assembly code
  lives in `src/commercialBodies.ts`. The exporter uses ImageMagick 7 to embed
  the two service liveries as PNGs. For bus doors, rotate each door group around
  its local Y axis by the stored `openAngleY` in radians. Live route boards,
  occupants and flashing lights are separate from the body. On both buses
  the `displays` extra gives each board’s centre (x, y, z), width and height in metres.
  The `_PAINTED`
  vertex attribute marks tintable panels (1), headlamps (2 and 4) and tail lamps
  (6 and 8). The exported colours already include the default paint.
  `cars.glb` is packed with meshopt, as the street bodies are (1.7 MB, 0.5 MB on the wire).
  Rebuild it without re-baking the seated drivers by calling `build.build(); build.export()`
  from a Blender script. Each close body has a separate generator.
  The civilian estate has a separate body with a raked tailgate, a roof spoiler, a
  recessed grille and paired projectors under clear covers. Its GLB includes the four
  hinged doors, paint and glass materials and baked shading in `_CAVITY`. It shares
  the game's wheel and cabin layouts. Rebuild just that model with
  `blender -b --factory-startup --python-exit-code 1 -P assets/cars/avanta.py`.
  The five-door hatchback has a shorter bonnet, a quarter light in each rear door
  and tall corner lamps on either side of the hatch. Its generator shares door
  fittings, curved glass and the material export with the estate in
  `assets/cars/coachwork.py`. Rebuild the hatchback with
  `blender -b --factory-startup --python-exit-code 1 -P assets/cars/vima.py`.
  The SUV has a panoramic roof with two panes between raised rails, cladding around
  the wheel arches and separate upper and lower headlights. Rebuild it with
  `blender -b --factory-startup --python-exit-code 1 -P assets/cars/torra.py`.
  The taxi shares the estate's front panels and lamp assemblies. Its shorter wheelbase
  and sloping rear glass fit the liftback body. Both faces of the roof sign read TAXI,
  and the TAXI PRAHA lettering on the two front doors swings out with them. Rebuild it
  with `blender -b --factory-startup --python-exit-code 1 -P assets/cars/liftback.py`.
  The Kronberg Silhouette 3.0 S is a rare two-door sports coupé that appears in traffic
  and parking spaces. It has rear-wheel drive, a six-cylinder engine and stronger brakes
  than the saloon. Cornering grip increases gradually from 50 to 100 km/h. In Arcade
  handling, steering also becomes gentler through that speed range. The door shoulders rise toward the broad rear arches, with a low roof,
  a small lip on the engine cover and a full-width tail lamp. Up close, the thin centre
  light joins two deeper outer lamps. Twin rolled exhaust tips sit beside the diffuser
  fins in an opening below the plate. At the nose, four small light elements surround
  each recessed projector under a clear oval lens. The close version lives in
  `silhouette.py` and `silhouette_ends.py` and shares two material groups with the
  other close cars. Build it with
  `blender -b --factory-startup --python-exit-code 1 -P assets/cars/coupe.py`.
  The silver patrol estate shares panels with the civilian estate. The white
  municipal saloon has its own wheelbase, roof, rear glass and boot. Each door
  carries its own section of the livery. Both cars keep the optional front frame.
  Rebuild them with `blender -b --factory-startup --python-exit-code 1 -P assets/cars/patrol.py`
  or add `-- police` or `-- police_city` to build one.
  The sedan uses its own generator (`assets/cars/sedan.py`). It has a recessed
  sunroof, clear-coated paint, dark rear glazing and separate lamp bowls below clear
  covers. Its shaped undertray closes the floor between the bumpers, and the rear
  arch lips move with the doors. Each tyre sits on its own ground sample when the car straddles a kerb.
  The brake calipers steer with the front hubs while the discs and wheels rotate.
  Folded sun visors follow the windscreen header, and the passenger grab handles sit
  inside the headlining. The speedometer reads road speed and the centre display goes
  dark in a parked car.
  Occupied cars draw a seated driver. The three static poses in `car-drivers.glb` load
  on the first close view of an occupied car and share instance batches across models.
  At your own wheel your life-size avatar sits there instead (`CarPool.seatPlayer`); the
  static pose stands in while it can't be drawn, and in the free camera.
  The live avatar bends its knees to keep its shoes above the cabin floor in the
  car's own frame, including during rollovers. The adjustment fades as it gets out.
  `node scripts/check-player-footing.mjs` checks every avatar upright, on either
  side and upside down, as well as walking foot placement.
  The doors stay in the body's instanced mesh. Each door vertex carries its hinge and number, and
  each car supplies its four opening angles to the vertex shader (`Car.open`,
  `webgpu/vehicles.ts`). The bus is built from boxes in `src/car.ts`. Rebuild with
  `blender -b --factory-startup -P assets/cars/build.py`; `-- --preview DIR` renders
  them from above. During loading, `CarPool.prepare` creates one body per type
  and separate courier-box variants without consuming the game's random numbers.
  Each body keeps a 128-car instance page, covering the measured peak of 104
  hatchbacks. Paint is a linear per-instance colour applied only to vertices marked
  as painted; glass, tyres and courier boxes retain their fixed colours on both
  renderers. Empty pages stay hidden, and denser views get another retained page,
  so no visible car is dropped. New shared-bike or custom colours use the existing
  type page; the first burnt body of each type gets its own page when first seen.
  Check preparation, page reuse, paint uploads and renderer behaviour with
  `node scripts/check-car-pool.mjs --url http://localhost:5191/ --case all` against
  a running dev server. Add `--baseline http://localhost:5192/` with a pre-plan-015
  server to compare every palette/box combination vertex by vertex, burnt colours,
  and an order-independent hash of 1,000 seeded cars. See
  [plan 015](../plans/015-paint-cars-per-instance.md) for measured draw counts.
  A parked four-wheeler keeps its matrix (sat on the ground, pitched and rolled to the
  slope) until it moves, turns, is tracked onto another level or a tile comes or goes
  (`TileWorld.terrainRevision`), instead of sampling the ground under its wheels every
  frame; `node scripts/check-car-transforms.mjs --url …` checks the kept matrices
  against the original calculation ([plan 032](../plans/032-cache-parked-car-transforms.md)).
- **Helicopters**, yours and the police's, are one model built the same way
  (`assets/helicopters/build.py` → `public/helicopters.glb`, `-- --preview DIR` renders
  it): a light twin-engined utility helicopter, the fuselage and cowling lofted through
  rounded sections, with the main and tail rotors as objects of their own on their hubs.
  `src/helicopter.ts` paints the livery onto the parts named Paint, Band and Stripe
  (red for yours, the police's white and blue). The rotors turn with the world's time,
  not the screen's, and turning blades leave two faint copies trailing behind them, so
  they read as spinning from above at any frame rate, footage included.
- **Trams** run Prague's real lines (`src/trams.ts`), taken from OSM's route
  relations: each line goes round its whole route there and back. How many trams a line
  has out follows PID's timetable for the game clock's day and hour (`src/clock.ts`):
  a tram every few minutes on a weekday afternoon, fewer at weekends and in the
  evening, and only the night lines 91–99 after midnight. Trams join a line where the
  gap is widest and leave service out of sight. When the clock jumps (the time picked
  on the start screen, a night in the cells or in hospital, the dev panel's time
  slider) every line is laid out afresh for the new hour, keeping only a tram you're on,
  driving or waiting for; the `tram-clock-jump` scenario checks it. When a driver jumps off, the tram keeps coasting alongside the player even while the camera catches up. The departure boards count down from where the trams really are, so a
  tram held up in traffic shows up late there too. Each tram counts the seconds it has
  stood for something in the way and makes them up by cutting its stops short (to 8
  seconds at the least). They stop at
  every stop, keep to the track's speed limit, slow down for curves and brake for the
  tram in front and for anything on the track. A car left on the track that holds a
  tram up for 15 seconds gets pushed aside, slowly. A blocked traffic car gets 30
  seconds to clear the track, or 12 seconds outside the view, before the same recovery.
  Once a tram is pushing one car, the next one standing in its way goes along with it
  after a second (pushing one at a time, two cars nose to tail held trams up for good).
  A player-controlled car is never selected for this recovery. They're the types Prague runs, about
  as often as in its fleet: the Škoda 15T, Tatra T3R.P in coupled pairs, the Škoda 14T,
  the Tatra KT8D5R.N2P and the new Škoda 52T, with the line number on the roof in the
  line's colour. Each section of a tram lies along the track on its own, so it bends
  round a corner as the real one does. The bodies are built like the cars
  (`assets/trams/build.py` → `public/trams.glb`, `-- --preview DIR` renders them), from
  the real lengths and liveries. They run all over the city at once, so they come into
  view on their own timetable; only the ones near the camera are drawn. On the pavement,
  the destination reads across the cab and beside the first entrance. The T3's folding
  doors and the modern sliding doors reveal the steps or level floor when boarding.
  After dark the saloon lights pick out the seats and handrails through the glazing.
  Both cars of a coupled T3 carry a platform-side destination display. At street
  level the T3 uses a separate curved shell (`src/tatraBody.ts`). Its side panels,
  glazing, lamps and cab follow the same cross sections. The pantograph and roof
  equipment come from the distant mesh. The close 15T uses the later 15T4 cab
  and a low floor over the bogies (`src/forCityAlfa.ts`). Its raised driver's desk
  and windscreen share the profile used for the wiper and route display. The 14T
  has two wide entrances in each suspended section and a single-leaf rear door.
  Its paired sliding doors nest on separate tracks over the narrow centre window.
  The silver 14T uses dark fleet digits and the others have pale digits. Numbers
  follow the model’s series, independent of actual vehicle assignments in Prague.
  The 52T has five double doors and four bogies, with the centre section suspended.
  The cab has a glazed partition. Its lights and the offset red panel follow
  the swept end profile in `src/forCityPlus.ts`.
  The 15T and KT8 ride on bogies at the ends and under the two articulations.
  The KT8 has a driving cab at each end. Its centre has a dropped floor with
  a level entrance, while the two end sections have stepped entrances. The
  side display sits in a fixed window clear of the sliding doors.
  To use the street models in another engine, run
  `node assets/trams/export.mjs /tmp/prague-trams`. Each GLB is a complete tram
  on straight track, in metres with +X forward, +Y up, +Z right and the nose at
  the origin. Position each section at the midpoint of two points on the route,
  sampled `trackHalfSpan` metres ahead of and behind its centre. The centre is
  `front + length / 2` metres behind the nose. Animate `OpenDoors` from zero to
  one on the body and windows together. `COLOR_0` contains linear paint colours
  and `_STREETGLOW` carries optional night emission weights. The driver seat
  and headlamp coordinates are section-local. The game supplies the driver,
  destination text and fleet digits. The display meshes have UVs for replacement.
  The `FleetNumber` mesh stores the inclusive `fleetSeries` in its extras and
  the lettering colour in `COLOR_0`.
  Close models are prepared one section at a time as a tram approaches.
  On WebGPU their shader pipelines are also prepared asynchronously at the outer
  approach distance, before the detailed model is shown. The existing exterior
  stays visible until that finishes. Retained preparation meshes share the fitted
  geometry, including its door morph targets, so later trams of that type reuse
  the prepared shaders (`src/modelWarmup.ts`, `src/tramStreet.ts`). Read this when
  changing tram geometry, materials or graphics transitions: a changed material,
  tier or post-processing target must be prepared again, and retiring preparation
  objects must never dispose the shared geometry or materials.
  The game's shader preparations share a queue. Temporary avatar-material and
  scene-visibility changes are made when a queued job collects its objects, then
  restored immediately. A loading-screen timeout does not mark compilation as
  finished or allow a second compile to overlap the first.
- Embedded tram rails show a polished running head and a dark flange groove on the
  inside. They are let into whatever the street is paved with there, as the survey has it
  (asphalt or setts run on between and beside the rails, as they mostly do in Prague), with
  no concrete strip of their own: the survey doesn't say where a track lies in concrete
  panels. In a bed of ballast the track lies on concrete sleepers, its rails standing
  their whole height (`formedRailway` without its own ballast strip), and a granite kerb
  edges a bed of ballast or grass. At walking height the asphalt picks up the aggregate
  and small surface normals of a four-metre road scan.
- **Tram tracks** are OSM's `railway=tram` ways, including those mapped on the same way
  as a street or a bus lane (`highway=busway` or `service` with `railway=tram`, as on
  Lidická and round Anděl: about 300 ways across Prague): `pipeline/osm_area.py` takes
  the track from a way before deciding what kind of street it is. Where they lie comes
  from the technical map: `pipeline/di_tracks.py` moves each OSM node on a tram track
  onto the nearest surveyed track axis that runs the same way and is nearer to that
  track than to its neighbour (at most 3.2 m). OSM traces the tracks from aerial
  photos: half its track nodes in Prague move by 0.1 m or less, one in ten by more
  than 0.4 m, and in Újezd one moved 2.7 m, off the kerb it ran into. The tiles' rails (`osm_area.py`) and the
  lines the trams run along (`build_lines.py`) move the same nodes the same way, so a
  tram stays on its drawn track and the lines still share their points at the switches.
  The network, switches, bridges and tunnels stay OSM's. Where the survey has no axis
  (about 2% of Prague's track nodes, mostly the newest lines), OSM's position is kept.
  The railways and Petřín's funicular move the same way onto their own surveyed axes
  (a node only ever goes to an axis of its own kind): about three in four railway nodes
  in Prague, median 0.12 m, with the rest in yards and depots the survey leaves out,
  and the funicular by up to 0.5 m. Hlavní nádraží's tracks (`station_tracks.py`) move
  with them. `uv run di_tracks.py` reports how far each kind moved.
- **Railway tracks** (OSM's `railway=rail`, out of tunnels) are drawn on the ground as
  a ballast bed with sleepers and two rails at standard gauge (`railwayLayers` in
  `src/ground.ts`). Each pair of steel heads shares a cross-section at bends and
  stands 16 cm above the centre of the bed. The 75 mm heads have 1,435 mm
  between their inner faces. Following [Semmering](https://github.com/filipnavara/semmering-demo/blob/main/turnouts.js),
  `src/map/railway.ts` distinguishes a diverging pair from a diamond by outgoing
  directions, shares one long sleeper until the branches separate and adds
  check rails opposite the crossing. The pipeline assigns bridge stretches to `bridgeTracks` with
  `structures.OnLevels`, using their alignment with the bridge's ways. A railway tunnel's
  track is in `bridgeTracks` too, on its tunnel level (below 0), and drawn on the tunnel's
  floor (`tunnelLayers`); the tiles' `rails` have no track in tunnels. A railway
  crossing beneath a road bridge or footbridge stays on the ground. The renderer uses
  these assignments and the surveyed bridge-track overlays. Older maps without either
  keep the tracks on the ground until their ground layer is rebuilt.
  Where the ground under a track falls more than 1.2 m below the grade the railway
  runs at (3.5 %, from the ground within 60 m either way), the track is on a bridge the
  map doesn't have (the terrain model is bare earth, and OSM often maps the street under
  it as the tunnel: Sulická under the tracks by Praha-Krč), and it's drawn there at that
  grade on a concrete deck of its own (`carriedRails`, `liftedRailway`), as the trains
  ride it. It is only drawn: nothing walks or drives on it.
  Snow lies on the ballast and the sleepers but never on the rails (their own pattern,
  `railHead`, in both renderers' `weathered`): the trains keep them clear.
  The sleepers are geometry: a busy tile (3 km of track round Karlín) gains about 16,000
  triangles, under 4 % of its ground.
- **Overhead wires** (`src/wires.ts`) are built with each tile over its tram tracks: a
  contact wire 5.6 m above every track, where the pantographs reach, and every 30 m or so
  a span wire across the tracks, anchored to a building front when one is within 11 m
  (as in the old town's narrow streets) or else hung from a pole beside the track.
  Posts stay at least 2.2 m from each tram track's centre line, including bends
  and tracks in neighbouring tiles. Where a tile edge runs between the tracks
  and there is no room for both posts, a short braced arm can carry the wires
  from one side. Each tile still draws only its own contact wires.
- **Transmission lines** (`pipeline/build_power.py`, `src/map/powerGrid.ts`) use
  OSM's mapped towers and their connecting spans, with approximate lattice
  shapes and wire sag. Heights come from OSM where tagged, or from the line
  voltage otherwise. They are scenery. Older maps have no transmission layer;
  `?nopower` hides it on maps that do.
- **Posts** (`src/posts.ts`): the wires' poles and the lamp posts are solid, and nobody
  parks round one. Drive into one slowly and you bounce off; hit a lamp post at more
  than 18 km/h or a wire pole at more than 32 km/h and it goes over the way you were
  going, and you carry on slowed. Either is thrown on as a loose body and lies where it
  lands. A fallen lamp goes dark, and a fallen wire pole brings its span wire down with it.
- **Fences and hedges** (`src/fences.ts`, `src/map/fences.ts`): OSM's `barrier=fence` and
  `barrier=hedge` lines are cut into sections of up to 3 m, drawn as pickets between two
  rails and as a leafy box (a tagged `height` is used, else 1.2 m and 1.5 m). From
  the pavement, the garden fences show woven wire and tension strands, fasteners
  on weathered boards, or painted iron bars. The street camera loads these finishes
  into the existing fence panels. A car
  goes through a fence at more than about 5 km/h, and the section it hits lies down
  the way it was going (and stays down); a hedge takes 18 km/h, slower than that a car
  bounces off. On foot you can't walk through either, but you can jump a fence lower than
  about 1.6 m. A fence on ground more than 2.5 m above or below what you stand on is on
  another level and doesn't stop you, as it doesn't stop a car (`LEVELS`): a handrail on
  the hillside over Žižkovský tunel stopped walkers in the tunnel under it. Unlike the walls, they aren't in the tile's collision grid (the people
  and traffic of the city ignore them). Older tiles have none: rebuild the `ground`
  layer (`uv run build_tiles.py <area> --layers ground`).
  A hedge's shape is rounded and a little uneven: a narrower foot, bellied sides, round
  shoulders and a slightly crowned top, its height and width varying by a few
  centimetres along it. Where the hedges stand is mapped; that unevenness is made up.
  From the street (first or third person, WebGPU) a hedge within 60 m is a hornbeam
  hedge: its body wears the photographed face of a clipped one, and over it stand
  clusters of hornbeam leaves, some half sunk and dark, some standing proud, stirring in
  the wind (`src/streetHedges.ts`, `src/webgpu/streetHedges.ts`; the two pictures are
  generated, `assets/hedges/`). The skin and leaves follow the same cross sections
  as the body, including bends and changes in slope. Where a mapped hedge just
  overlaps a road beside a rising verge, the hedge and its collision line move
  together onto the verge. The leaves are made a 20 m patch at a time as you come near
  and thinned with distance. A hedge a car has flattened loses them. The leaves are a
  hornbeam's whatever the hedge really is, and every cluster's place is made up.
- **Grass from the street.** On Medium and up with WebGPU, the lawn within 24 m of
  a street camera has short tufts, with longer patches and finer edges by the paths.
  The blades bend in wind, follow the ground’s seasonal colour and disappear under snow.
  The walker's surface check and the lawn both use the same polygon edges, grouped
  in four-metre bands for quicker lookups (`src/map/footing.ts`).
  The placement code in `src/map/lawn.ts` needs only a grass mask and a height
  sampler. Each six-metre cell holds up to 1,224 cards ordered by fade distance.
  `lawnElements` gives the number of indices to draw at a given distance from
  the cell centre. The game skips the rest, including every card in overhead view.
  Run `node assets/grass/export.mjs /tmp/park-lawn.glb` with ImageMagick 7 to
  export a static sample with the cutout texture embedded. The geometry is in
  metres with Y up. `_FADE_END` records each tuft’s cutoff distance. Wind and
  seasonal colours are not baked into the sample.

- **Walls from the street**: near walls get the shade and dirt that make a house stand on
  its pavement. Under every window sill and under the ground floor's cornice the plaster
  is darker, fading out downwards (`SILL_SHADE`, `CORNICE_SHADE` in
  `src/map/streetFacade.ts`: thin sheets just in front of the wall, part of the walls
  modelled near you). Along a modelled wall's foot a strip of shade lies on the pavement,
  darkest at the wall (`FOOT_SHADE`). Every wall, modelled or not, is darker where it
  meets the ground and carries splashed dirt to an uneven height of a few dozen
  centimetres, and from close by the plaster is mottled and grainy (`wallFoot` in
  `src/webgpu/buildings.ts`; the WebGL path has the foot only). All of it is made up from
  the wall's shape; none of it says how dirty a real house is.
  A raised doorway in a modelled wall has stone steps up from the pavement, and while
  the wall is modelled they are solid: a car stops against them as against the wall
  (`stepAt` in `src/streetFacades.ts`, asked by `World.cellAt`).
  If steps load around a player already standing there, their next movement can
  leave that overlap within 0.8 m, with walls, fences and other steps still blocking
  the way (`src/walkOverlap.ts`). A wall's height above
  the ground is measured in the tile worker on the ground of its building's tile, which
  stops at that tile's edge. Before a wall is modelled it is measured again on the ground
  of the loaded tiles round it, so a building across a tile edge still stands on its
  pavement (on Vinohradská the foot and the steps were up to 0.9 m above it, with the
  plain wall below the foot showing as a pale band).
- **Surveyed walls, fences and railings** (`pipeline/dtm_walls.py`): where the technical
  map's survey covers a tile (30 m of its lines or more), its walls ("Zeď"), fences
  ("Plot") and railings ("Zábradlí", set 3, in `pipeline/.cache/dtm/ZPS_KR/`) stand in
  place of OSM's fences, of the fences made up round family houses, and of OSM's walls
  where the survey has a wall within 2 m (a thick garden wall is two outlines in the
  survey, which aren't used, so OSM's stays). They carry `"s": 1` and a height in the
  tile: an enclosing wall is 2 m, another 1 m, a fence 1.5 m, a railing 1 m (the map has
  no heights for them). Every wall and fence in such a tile is cut where something goes
  through: on the streets' and paths' surfaces, across each mapped street and path, in
  passages through buildings, at the gates of family houses' plots and within 0.8 m of
  a building. OSM's town walls, the crash barriers and the hedges stay (a hedge along a
  surveyed line goes). Outside the survey everything is OSM's.
  `uv run dtm_walls.py <area> --tiles --before <old tiles folder>` counts the metres per
  tile, and with `--crossings` the graph's edges and the gates that a wall or a fence
  closes. Rebuild the `ground` layer to get them, then `ipr_buildings.py` and
  `ipr_terrain.py`, which depend on it.
- **Street railings and chains** (`src/map/railingPlaces.ts`, `src/map/railings.ts`): the
  survey's railings (`kind: "railing"`; on maps built before it, a surveyed fence 1 m
  high) are modelled, not painted on a card: steel tube posts at most 2 m apart, a top
  rail and a second one a little under half way up. In the historic core (Staré Město,
  Malá Strana, Hradčany) they are anthracite; elsewhere about two in three are Prague's
  old red and white (white posts, a white band centred on each and red between), the rest anthracite, the same along a 40 m stretch. Where the
  survey breaks a group of railings at every bollard (most of it in spans of 1 to 2.8 m,
  and any group within 4 m of such a one that is short too), it is a chain hung between
  cast-iron bollards 0.76 m tall, as round the Hus memorial. On most zebras over a trunk
  to tertiary road a railing stands 0.45 m behind each kerb on both sides, from 2.1 m off
  the zebra's middle for up to 7 m, as far as the pavement goes, and not across a mapped
  path that comes to the kerb (half its width, 1 m at least, either side of its middle):
  one beside the zebra over Hartigova railed off the ramp up from Žižkovský tunel. The colours, and that
  those railings stand there, are made up. Fences in the core are iron bars. Done in the
  tile worker from the tile's data, so older maps get them without a rebuild. A car
  knocks a section over like a fence. A railing stands on the higher ground a little either
  side of its line (`ON_TOP`): the survey draws it on a wall's line, the step itself, and
  along the ramp out of Žižkovský tunel it stood at the foot of the walls.
- **Crash barriers** are a third kind of the same sections (`kind: "guard_rail"` in a
  tile's `fences`): a steel beam 0.75 m high on a post every 2 m. They come from OSM's
  `barrier=guard_rail` where it is mapped (not those on a bridge or with a `layer` above
  the ground: a barrier stands on the ground, and the rails on Nuselský most's central
  reservation stood in the valley), and elsewhere `pipeline/barriers.py` puts them
  along both edges of every motorway and expressway carriageway on the ground (the outer
  edge and the central reservation), open where another road's surface meets it; slip
  roads, bridges and tunnels get none of their own. A mapped barrier without a bridge
  tag can still run along a deck: Liberecká's central reservation barrier is one way of
  1.7 km, and over Davídkova it stood on the street under the bridge and stopped every
  car. When the tiles are put together, a stretch of barrier within 3 m of a bridge's or
  a tunnel's carriageway and within 30° of its direction gets that carriageway's `level`
  (`pipeline/barrier_levels.py`; the nearest carriageway decides, so past a
  deck's end the barrier is back on the ground), and the game stands it on that level's
  heights; one along a street crossing under the deck stays on the ground. A car meets a barrier as a line, not
  as a row of posts: drifting into it, even at motorway speed, it scrapes along and is
  turned back, and it breaks through only when it comes at the barrier's face at more
  than 50 km/h, which costs half of that speed. On foot a barrier stops you unless you
  jump. `scripts/check-guard-rails.mjs` checks all of that. Needs the `ground` layer
  rebuilt, like the fences.
- **Boats** on the Vltava (`src/boats.ts`): a few white cruise boats go slowly up and
  down the river, and pedal boats, every third a swan, paddle about round the islands.
  The river is only a ground layer, so the water of the loaded tiles is where they can
  go: each boat looks ahead and to both sides and turns towards the more open water,
  and turns back short of a weir. They're put on the water near you and taken away
  when they fall far behind; they keep to the water's height, so they pass under the
  bridges. Each boat is drawn as a single mesh. At night,
  when the street lamps come on, the cruise boats' cabin windows light up and they
  show their navigation lights (red to port, green to starboard, white on the mast
  and at the stern).
- **Sound** (`src/audio.ts`, Web Audio API). Your engine and tyres are made in code:
  the engine's note follows the revs up through the gears (lower for a van, higher for
  a motorbike, none on a bike), and the tyres hiss on asphalt, rumble over setts at the
  rate the wheels meet the stones (from the street's OSM `surface`), and squeal in a
  slide. The four nearest trams are recordings of Prague trams from Freesound, cut
  into clips by `pipeline/build_audio.py` (sources and licences in
  `public/audio/SOURCES.md`): the rumble and the motors' whine as loops that follow
  the tram's speed, the wheels' squeal in tight curves, pulling away from a stop and
  pulling in as it happens, and the bell at you or a car on the track ahead. The
  bogies' clicks over the rail joints are made in code. The four nearest cars, buses and
  lorries within 60 m (not bikes) have a softer engine of their own, its note rising
  through the gears with their speed, and the whoosh of their tyres, panned to their
  side and pitched up or down as they come or go (levels in `PASSING`,
  `src/soundmix.ts`; the mixer's "Traffic around you"). Helicopters thud with their
  blades, whine and rumble: the one you fly on the engine's slider, spinning up and
  winding down with its rotor, and the two nearest others (police helicopters, one
  you've just left) on the traffic's, heard from up to 450 m (`ROTORS`). Crashes are
  made in code too (`src/crashsound.ts`), yours and any car's within 150 m: a soft knock
  for a bump at walking pace, crumpling metal from about 10 km/h, breaking glass from
  about 30 km/h, and each thing hit sounds its own (a wall's thud, a lamp post's clang,
  a hedge's rustle, a tram's heavy blow, a dull thud for someone hit). Anything that
  notices a blow calls `crash` in `src/impacts.ts`; a car isn't heard again within
  0.3 s unless it hits harder, and a hard one turns the rest down for a moment
  (levels in `CRASH` and `crashMix`, `src/soundmix.ts`; the mixer's "Bangs").
  Under it all is the city's own
  sound, long stereo loops from the same script, each as loud as where you are and the
  time of day call for: two layered Old Town crowds (each six stretches of the
  recordings at once, a murmur with no words to make out), full on the busiest squares
  and well down and muffled in side streets, by how busy the streets within 150 m are
  (the footfall map, 1 at the Old Town Square), and quiet at night;
  distant traffic by day and a low hum by night; and birds where it's quiet (a
  blackbird at dawn and dusk, small garden birds by day, a morning chorus early on),
  none in rain or snow, and none within 40 m of a trunk or primary road, fading back
  in by 150 m. It starts with the first key press or tap (the browser's rule);
  M turns it off and on, and it goes quiet in the metro.
- **Car radio.** While driving a car, use R to cycle stations or the controls under
  the speed display to pick one, step backwards/forwards or switch the radio off.
  Its on/off state is remembered; a station is selected randomly when it starts,
  and leaving a car prepares another station for the next car. Static ends when
  the stream plays or fails.
- **Police** patrol with the traffic. Chasing cars find their way with an A* search over
  the street graph (both ways along every street) and drive it with the same physics as
  your car; within 40 m and in sight of your car they head straight for it. Which car
  cuts you off, and where, is looked at every 1.5 s: the places ahead are the ones a
  roadblock would pick from (`ahead` in `src/roadblock.ts`), and a car is sent to one
  only if its A* way there, at 13 m/s plus a moment to set off, gets there with a fifth
  of your time to spare, and first comes onto your road ahead of you rather than behind
  (`CUT_PACE`, `CUT_MARGIN`).
  After you on foot, the route ends in the traffic lane nearest you, clear of the parked cars,
  and a car that finds another police car already stopped just ahead waits behind
  it. What the police see
  is checked with rays over the collision grid; the helicopter needs no line of sight.
  Officers on foot go straight where nothing's in the way; otherwise an A* search over
  0.7 m squares of the collision grid, within 30 m round the straight line, finds them a
  way round (`Police.footway`, about a millisecond, up to 10 ms over 100 m), redone when
  where they're going moves 3 m or every 1.5 s, and they head for the furthest point of
  it they can walk straight to.
  Shots are decided when they're fired (likelier to hit close up, with more stars and
  against someone standing still) and drawn as a streak flying to where the bullet went.
- **Parking** follows TSK Praha's paid-parking data: each street section gets spaces ×
  measured occupancy cars (day or night), placed in OSM's parking lanes and lots and
  then along the kerb (`src/parking.ts`). The game checks the terrain under each
  parked car and skips places steeper than 30% across or 40% along the car.
  Where public IPR/TSK technical parking strips are available, their polygons replace
  approximate OSM parking areas within the occupancy section. Cars and painted
  outlines use those strips; additional kerbside rows, their paint and pavement
  parking are suppressed there. The broad occupancy polygons still determine demand,
  not which side of a street permits parking. The public feed omits orientation;
  overlapping OSM orientation is retained, otherwise strip width determines it.
  Mixed and visitor zones use white parking dashes 50 cm long and 25 cm wide,
  with 50 cm gaps (TP 133 §7.3, V 10d). Resident zones keep a solid blue line.
  Parking skips likely tram islands where a separate tram bed and the nearest
  carriageway enclose a strip about 1 to 4.5 m wide, unless a surveyed bay occupies it.
  Zero paid-space strips and other regulation types are not filled with paid parking.
  Refresh with `cd pipeline && uv run parking_geometry.py --refresh`, then
  `uv run build_parking.py praha` and `uv run build_tiles.py praha --layers parking`.
  `fetch_sources.py` refreshes the strips too. The snapshot is cached in
  `.cache/parking/technical-sections.json`; fetch native EPSG:5514 and transform
  locally, since the service's default WGS84 conversion is displaced here. These
  are current published strips, while occupancy remains the latest downloaded month.
  Without a cached snapshot, builds retain the original parking behaviour.
  A parking-only build updates `sections` in the existing map tiles and records
  `parkingBuilt` in the index. It keeps all other layers and the geometry build date,
  so the existing road-height fit remains valid; it requires the same tile grid.
  Outside the paid zones (most of the east and
  south of the city and everything past the city limits) each spot's chance of a car
  comes from the buildings within about 60 m (`src/parkingDemand.ts`): the floor area
  (footprint × storeys) of flats and tenements, terraced and mid-rise houses, family
  houses and places of work, taken from the tile and its eight neighbours. Flats fill
  the street (about 90 % day and night), family houses keep their cars on the plot
  (about 30 %, so 15–25 % on a sparse villa street), offices, shops, halls and
  factories fill by day and mostly empty at night (70 % and 30 %), and where little is
  built the share falls towards nothing; more building round a spot raises it (floor
  area to the power 0.3, capped at 115 % of the typical street). A mapped car park is
  a third fuller than the kerb beside it, and one with no building in reach keeps 8 %.
  Paved ground that OSM maps no car park on (yards round halls and shops, from the
  technical map) becomes an inferred lot, `lots` with `"i": 1`, laid out in rows with aisles.
  The rates are measured against TSK's own counts: `scripts/parking-demand-sample.py`
  and `scripts/check-parking-demand.mjs` set the rule against the 3,183 sections with
  both occupancies. TSK's medians run higher than the rule for family houses (about 50 %
  against 24 %), because paid zones exist where parking is scarce and the cars here
  would otherwise stand in driveways (family-house plots now get a car on the drive: 30 % by day, 55 % at night, `drives` in the tiles); for flats they run a little
  lower (77–80 % against 83–89 %). Nothing changes inside the paid zones; `?oldparking`
  brings back the old flat 20 % / 45 % for comparison. Bay lines are painted as Prague paints them,
  along the street side of the bays with short lines across at each end and none along
  the pavement: solid blue in residents' zones, white dashes in the mixed (violet) and
  visitors' (orange) ones. Most kerbside parking has no mapped area, only the street's
  row of cars; in a TSK section such a row gets its zone's line along its traffic side,
  stopping 5 m short of a zebra (`kerbPaint` in `src/parking.ts`). Outside the zones
  these rows are left unpainted. Cars stand parallel, angled or
  perpendicular as OSM tags each parking area (`orientation`) and each side of the
  street (`parking:<side>:orientation`, or the older `parking:lane:<side>`); where it
  doesn't say, an area under 4.5 m wide is parallel, up to 5.6 m angled and wider
  perpendicular. Angled bays slant forwards along the lane beside them, so cars nose
  in. Sides tagged as having no parking (or parking mapped separately) get
  no kerbside cars, and no car is left sticking out into a traffic lane. Underground, multi-storey and rooftop car parks stay empty.
  A parked car's whole footprint must clear tree trunks, street railings, chains and crash barriers at street level.
  Parking also stays clear of the approaches to mapped outdoor stairways.
  Mapped service aisles inside a lot stay clear even when the traffic graph
  does not route through the lot.
  The ground must also support the corners of the car. A normal kerb is fine,
  but a corner hanging over a retaining step rules out the spot.
  As in Prague, some cars stand half or fully on the pavement, often vans and often
  at corners or where the kerb is otherwise empty. Only on residential streets
  too narrow for kerbside parking do residents park in rows on the pavement.
  On other eligible streets, including Resslova, each pavement spot has a 7% chance
  of a car (20% at corners), with a 45% chance of choosing a delivery van.
  Every half minute or so, one in
  view sets off along the pavement at walking pace before it bumps down into the
  street (`src/pavement.ts`).
- **Roads** are marked from OSM `lanes`: dashed dividers, double centre lines on four
  lanes or more, edge lines on the main roads. The paint and the traffic share one
  rule for where a street's middle is (`src/laneMiddle.ts`), since OSM's line is
  often off it (2.3 m at Na Petynce, where the cars had their wheels on the
  pavement), and the gap changes along a street: Na Petynce's carriageway lies 3.2 m
  south of the line at its west end and on it at its east end. Where the technical
  map has the carriageway under most of a street, the middle is measured across it
  every 4 m, between the surveyed edges of the asphalt, less a standard depth of
  parking along either side: 2.1 m for parallel bays, 4.5 m for angled ones and 5 m
  for perpendicular ones. The parking comes from OSM's tags or from TSK's survey of
  the paid zones where its bays run along that edge; the survey only says which kind
  of bay lines the kerb, not how deep it is, since its polygons are drawn a few
  decimetres either way. A bay drawn partly on the pavement takes off no more than it
  reaches onto the asphalt, plus half a metre: Lípová's angled bays lie half on the
  pavement. A survey strip takes the layout OSM tags on the parking
  over it only along the stretch that parking covers; where the strip runs on
  past it (Lípová's angled bays end some 10 m before Ječná, where a parallel space
  follows), the rest is judged by its own width. Jumps at side streets and driveways are left out and the
  line is smoothed, so it drifts no faster than 10 cm a metre. Where a divided
  road continues with the same lanes and width, the paint joins the two surveyed
  lines gradually over the last and first 16 m of the adjoining sections. This keeps
  the edge lines and dashes continuous through bends such as Poděbradská. Where a
  lane starts before the asphalt reaches its full width, the solid edge line follows
  the surveyed kerb 40 cm inside it. The driving paths and dashed dividers keep
  their positions. The lanes and the
  centre line follow that measured line, the same for both directions, and parked
  cars keep clear of a lane band that narrows to fit (`measureStreets`, run once per
  street as its tile loads, from the survey of the tile and the tiles round it, so
  every tile agrees). Where the surface runs on past one side of a sample (the other
  carriageway of a divided road beside it, a car park with no kerb between), that side
  is taken the street's width from the kerb on the other, and not counted as a kerb;
  before, such samples were dropped and a one-way carriageway beside its pair (Wilsonova,
  Legerova) wasn't measured at all. A two-way street is measured up to WIDER past its
  width or past its kerbs, whichever lie further apart: OSM's width comes from its lanes
  alone, and Vinohradská above the Museum, Prokopova and Husitská, 14-15 m from kerb to
  kerb with parking along them, used to come out too wide to be theirs. A piece too short to measure (under 16 m: between two junctions
  close together, in a junction's mouth where the asphalt widens round the corners)
  carries on the street before and after it, the same way within 30°: their measured
  middle and width, going over from the one to the other along it (`carriedOn`).
  Measured on its own, half of such pieces came out more than 1.5 m wider than the
  street round them. Elsewhere (bridges, tunnels, a short piece with no measured street
  on either side, the edge of the
  loaded map, a survey that doesn't cover the street) the middle is halfway between
  the kerbs measured once for the whole street, less any parking OSM tags along
  them. A one-way street of several lanes has them laid out from its surveyed
  right kerb instead, so where OSM splits a street as it gains a turning lane the
  other lines run on and the new one starts on the left. Without both kerbs (the
  right one on such a one-way street), where the middle would be more than 2.5 m from
  OSM's line, or where the kerbs stand more than 5 m further apart than the street is
  wide (a lay-by, a square beside it), OSM's line stays the middle (`roadPaint` in
  `src/ground.ts`, `laneOffset` in `src/network.ts`;
  `node scripts/check-lane-middle.mjs`, scenario `lane-middle`). In Prague their
  shape comes from the city's digital technical map (`pipeline/dtm.py`), which has every carriageway,
  lay-by and parking bay as surveyed, so the asphalt ends where the real kerb does,
  rounded street corners and traffic islands included. The survey draws a corner's
  curve as a few straight pieces, so the corners are rounded off (up to 1.5 m along
  each side) and hairline gaps between neighbouring surfaces closed; a parking bay's
  short sides stay nearly square. The survey's carriageways are those on the ground,
  plus any it has on a deck where OSM has an ordinary street running along it for 8 m
  or more (5. května over the roof of Pražského povstání station); the survey's green
  under such a deck is left out. A street crossing under the deck doesn't count, and
  where OSM has the deck as a bridge only the metres the street on the ground runs along
  it are taken (the streets in the valley under Nuselský most had brought its whole deck
  down onto the ground). OSM only says what a street is
  paved with: each part of the surveyed surface takes the paving of the nearest street,
  and cobbles reach at most 4 m past a cobbled street's kerb (a car park beside it is
  asphalt). Where a cobbled street meets an asphalt one, the more important street
  (by OSM's class, asphalt between equals) keeps its paving across the junction, out
  to the surveyed surface's edge, so the other street's paving ends in a straight line
  along it instead of in wedges along the halfway lines (`_paving_owners` in
  `pipeline/osm_area.py`, within 20 m of where the two meet). Each side's kerb, for the parked cars, is measured straight across from
  the street's centre line to where the surveyed surface ends (`pipeline/kerbs.py`).
  Past the city limits, and on the few streets the map doesn't have (about 2 %, mostly
  new ones), the asphalt reaches out to each kerb as OSM suggests: past the lanes to
  take in a tram track running in the street and a tagged parking lane, and where the
  pavement is mapped as its own way beside the street, up to that pavement's inner edge.
- **Passages through buildings** (OSM `tunnel=building_passage`: gateways, arcades,
  Prague's pasáže) are cut out of the buildings' collision footprint and stay in the
  street graphs, so cars, traffic and people go through. The importer leaves out passages
  tagged underground and indoor passages whose floors are all below zero. At Hlavní
  nádraží this keeps the lower concourse and its shop windows off Wilsonova. Many pasáže are mapped as
  `tunnel=yes` or `covered=yes|arcade` instead; such a way at street level (no lower
  layer or level, bar an arcade one layer down) counts as a passage when at least
  half of it runs inside buildings, or an arcade 3 m of it (`passage_tags` in
  `pipeline/osm_area.py`), rather than as a tunnel under the ground or a metro
  station's corridor. A tram track at street level that runs through buildings (its
  own arch, as beside Letenská's street and footway passages, or outlines drawn over
  the street) is kept open too, 3.6 m wide, wherever it does (`TRAM_PASSAGE`), so
  you can drive and walk along it. While you're in one, a round
  hole opens in the floors above you so you can still see yourself (`CUTAWAY` in
  `src/shading.ts`).

`src/map/` holds the map-building modules shared with the 1945 project it came
from (geometry helpers, buildings with roofs on their straight skeletons, trees).
The skeleton is the game's own code (`src/map/skeleton.ts`); `scripts/check-skeleton.mjs`
tests it, and `scripts/roof-compare.mjs` measures every such roof in a sample of tiles so
that two versions of the roof builder can be compared.

## Known issues

- **Bridges and tunnels.** A bridge IPR's model doesn't have (a newer one) slopes
  evenly from one end to the other, and tunnels' depths are a guess (OSM has none).
- **Past the city limits** the buildings come from OSM, and where OSM gives neither a
  height nor a number of storeys, the height is a guess from the kind of building and
  the size of its footprint (sheds, cottages, one- or two-storey houses, halls). The
  terrain there carries on flat at the height of the nearest ground IPR has.
- **The countryside past the map's edge** (`?countryside`, a trial: plan 021) is made in
  the browser from OpenStreetMap vector tiles as you drive out: streets, land, water,
  woods and extruded buildings, plainer than the map. Its streets carry on from the
  map's own at the junction each of those ends at, its ground swings from the map's
  edge to real hills over 500 m and is level across roads, traffic and people are as
  thin as the place, and the title names the town or village. Bridges and tunnels
  follow the ground (a motorway bridge runs along the valley floor), water lies on
  whatever slope the elevation data has, there are no lamps, trams, buses or parking
  out there, and it needs a 300 MB file of central Bohemia beside the map
  (`VITE_COUNTRYSIDE_URL`) and Mapzen's elevation tiles at AWS. Not measured on a phone.
  For trying places further out, `?countryside=live` (or "Past the map's edge" in the
  developer tools) reads the whole planet from Protomaps' daily build instead, through
  the dev server only (their server lets few sites read it, and the builds aren't for
  players), as far as 150 km from the middle of the map. Further away (Brussels, say),
  the developer tools' address search and map open the game again centred on the place
  you picked (`?at=lat,lon`): all of it countryside read live, with no Prague map,
  trams, lamps or saved games.
- **Parking doesn't fit.** About 30 % of the cars TSK counts don't fit into the
  narrow streets (without standing in the traffic lane) and are left out.
- **Angled and perpendicular parking along the kerb** past the city limits stands just
  outside the carriageway, since OSM street widths usually leave it out. Where the
  pavement there is narrow, the cars end up on it; where a building is in the way,
  they're left out. (In Prague the technical map's parking bays are part of the street.)
  Inside car parks, away from any street, angled bays slant an arbitrary way.
- **Street widths past the technical map** are guessed from the class and the setting
  (family houses, blocks of flats, open land), cut to the room between the buildings,
  and not from the class alone: a village street is about 5.5 m and under 4.6 m cars
  take turns slowly (`pipeline/lanes.py`, plan 031). Through roads there have a gravel
  shoulder, and the land nobody mapped beside them is rough grass, a verge
  (`pipeline/verges.py`), with a pavement only where OSM tags one (`sidewalk=*`).
- **Tram termini without a loop.** Where the map has no way to turn round at the
  end of a line (5 and 6 at Nádraží Holešovice, 13 at Zvonařka, 17 at Libuš, 19 at
  Pankrác), the tram reverses where the track allows it, or waits until it's off
  screen and reappears on the other track. The timetables set how often each line runs,
  not the departures themselves, and they come from one typical weekday, Saturday and
  Sunday (public holidays run as normal days). Lines 32 and 40 have no track on the
  map, and the historic lines 41 and 42 are left out. In the smaller areas
  (`centrum`, `ujezd`) the lines carry on past the edge of the map, and so does a tram
  you're riding.
- **Traffic lights** come from OSM, which has about 2,200 in Prague at some 620
  junctions; junctions without them in OSM have none in the game. Each junction runs
  two phases (along its main street and across it), so turning traffic gets no arrow
  of its own, trams and pedestrians ignore the lights, and the lights never switch to
  flashing amber at night.
- **Traffic** without lights only gives way to the right and steers around others.
  The lane assist sometimes clips a corner.
- **Hairpins.** Where a street turns nearly back on itself (Sekaninova's two one-way
  branches by Na Slupi), a car swings out to a turning circle of 4.5 m and comes round
  into the other lane, over the kerb if the junction is narrower than that. Traffic
  going nowhere in particular takes another street there if there is one
  (`junctionCurve` and `nextEdge` in `src/network.ts`;
  `node scripts/check-hairpin-turns.mjs`).
- **Narrow streets.** Cars take turns only at the ends of a street; they never pull
  into a gap between parked cars or a driveway to let someone by, and a car that has
  gone in can't back out. A street narrow for part of the way is taken in turns all
  along, so a car waits at the end of a long street for a short pinch in it. A narrow
  place shorter than 12 m (a bollard, a bay of two cars) doesn't count, and a narrow
  stretch is as narrow as its narrowest point, so cars sometimes take turns where they
  could just about pass. In a grid of narrow streets two cars now and then end up
  facing each other where two narrow streets join, each holding the street the other
  wants, until one squeezes past after 20 s ([Narrow streets along their length](narrow-streets.md)).
  Buses on streets with under 5 m between
  the parked cars stop at each car and edge past it, as they did before.
- **Crowded narrow pavements jam.** Where many people come both ways along a pavement too
  narrow to pass (the south side of Karlova at midday), they can stand blocking each other
  for minutes instead of stepping into the empty street. A tour group caught in such a jam
  breaks up.

## Not yet in the game

- Factions that hold parts of town and react to you in the streets
  (`plans/004-missions-and-factions.md`). The campaign already tracks standing and choices.
- Visible damage on cars.
- Sound for people (voices, shouts).

## Building the map

<!-- read_when: rebuilding map layers, changing pipeline caches, or validating staged map generations -->

There are three ways to get a map. The game can read the public one over the internet
(`VITE_DATA_URL`, as in the README). `node scripts/download-map.mjs <area>` copies an
area of it into `public/data` (centrum about 55 MB, ujezd 4 MB, praha 1 GB in 38,000
files; `--countryside` adds the 283 MB past the map's edge), which is enough for
everything except changing the map: the pipeline can't rebuild part of a downloaded
map, as it works from its own caches in `pipeline/.cache`. To change the map, build it:

### Your first build

You need [uv](https://docs.astral.sh/uv/) (it brings Python and the pipeline's packages),
Node.js, [osmium](https://osmcode.org/osmium-tool/) (`brew install osmium-tool` or
`apt install osmium-tool`) and, for the landmarks, [Blender](https://www.blender.org/)
on the PATH (or `$BLENDER`). The script checks for osmium and Blender before it starts
(`--quick` doesn't need Blender). On Windows, osmium comes from conda-forge
(`conda install -c conda-forge osmium-tool`) or from WSL. Then, from the repository's root,
in any shell:

```bash
uv run pipeline/build_map.py ujezd   # a few streets under Petřín
npm run dev                          # then http://localhost:5191/?area=ujezd
```

`build_map.py` runs every step below in order for one area (`ujezd`, `centrum` or
`praha`) and makes the same map as the public game, apart from the month of the data
it downloads. It starts with `pipeline/fetch_sources.py`, which fetches what the
steps don't download on their own:

- OpenStreetMap: Geofabrik's Czech Republic extract, about 950 MB, kept until you
  ask for a newer one with `--refresh-osm`;
- this month's digital technical map from IPR (sets 2 and 3: the surfaces, and the
  kerbs and walls with their surveyed heights; about 400 MB);
- IPR's 2025 surface model at 1 m, the heights of roofs and tree tops (1.5 GB to
  download, 3.7 GB unpacked), for the ground cover and the trees;
- TSK's paid-parking counts, from the copy kept in
  [parkovani-praha](https://github.com/jonasjancarik/parkovani-praha) (TSK's own
  server needs a login).

Each step downloads the rest itself: IPR's 3D buildings, terrain and bridges, its
aerial photos and photorealistic mesh, PID's timetables and the bike feeds. Running
the script again brings a built area up to date and skips what hasn't changed.

`--quick` leaves out the two steps that read IPR's photorealistic mesh, the roof and
wall colours (`mesh_colours.py`) and the landmarks (`landmarks.py`, which needs
Blender). For `praha` the colours are a night's run and many gigabytes; the landmarks
take minutes. Without them the roofs and walls get the colours guessed from OSM and
the landmarks are missing.

Start with `ujezd`. From a fresh clone on 12 November 2026 it took about 40 minutes,
half of it downloading, and left 5.6 GB in `pipeline/.cache` (3.4 GB of it the surface
model); running it again took 2 minutes. Then `centrum`. `praha` takes from about two
hours (with warm caches) to a night, and tens of gigabytes.
[Rebuilding the map](rebuilding-the-map.md) has measured times, how to keep the
previous map while rebuilding, and how to check the result against it.

The public map is built without IPR's LiDAR raster (`ipr_lidar.py`, below): it is
used only in experiments. A build uses it only when the command asks for it
(`ipr_terrain.py --survey-scan` or `--ipr-lidar`), so importing it into
`pipeline/.cache` doesn't change what the same commands build, and a build that asks
for it stops if it's missing. `terrainOptions` in the map's `index.json` says whether
it was used.

### Train platforms and sheds

Run `cd pipeline && uv run rail_platforms.py` with osmium installed, the Prague
extract in `.cache/osm/praha.osm.pbf` and the matching assembled map in
`public/data/praha_now`. This refreshes `src/map/railPlatforms.json` without
rewriting the map. Regenerate it when the station footprints or track axes change.
It uses the Prague grid and ships with the game so existing maps can use it.

The generator uses surface train platform polygons from OpenStreetMap, preserves
holes, leaves space for trains along the assembled track axes and clips the original
edges separately from the paving. It matches mapped buffer stops to degree-one
track ends. The 55 cm boarding height above the rail, support spacing, seats and
vault sections are modelled approximations. The twin vaults at Hlavní nádraží
and the other replacement canopies use the mapped building footprints. Roof
supports and seats need a clear patch of platform. The pedestrian floor and the
rendered paving use the same local grade filter. The generator matches canopy
footprints to the separate collision polygons so the space under a roof stays
walkable. Keep adjacent station buildings and enclosed rooms in the collision map.

The two turntables at the Vršovice depot (50.061005, 14.460173 and 50.060757,
14.459991) use the mapped pit outlines. Each bridge sits in a fixed position
aligned with opposing approach tracks. The rectangular transfer table at
Masarykovo nádraží is excluded from this model.

Run `node --test scripts/test-station-railway.mjs scripts/check-ground-areas.mjs scripts/test-rail-mouths.mjs`
for geometry checks. Check the station approaches with
`node scripts/check-rails.mjs praha --near 50.082,14.436,420 --heads --strict`.
Omit `--near` and its coordinates to walk the entire map. With `--heads --strict`,
any missing support at a railway centre or either head fails the check. The
existing 40 cm outline tolerance applies. Use `--save` for the ground height
difference and end flag. `--against` compares height breaks and joins to an
earlier report and still checks every probe for support.

At skew joints the approach runs until both outer head edges fit the deck.
Internal seams continue into the next tile. Where a straight approach grazes
the rim for several metres, the deck and approach can move their shared vertex
up to 60 cm inboard. The steel and sleepers ease out the slab surface lift at
the joint. Exposed tunnel fragments shorter than a sleeper spacing use the
approach track when the ground is at floor height.
Review tile 60_62 beneath the vaults, 60_61 for the south switchwork, 52_52
for Smíchov and 42_50 for the curved side platform at Jinonice.

### Railway tunnel profiles

Railway portals and their inner linings use the same arch profile for bores
4–12 m wide. The sides rise 3.2 m before the curve begins. The crown rises
another half bore width, up to 5.1 m where cover permits. The dimensions
approximate the Semmering demo's section. Narrow gaps and wide galleries
keep the shallow profile. At a portal the nearest tunnel way determines
the opening, since a pedestrian passage can share a level with a railway.

At Hlavní nádraží the three bores share one headwall under Vinohradská.
`src/map/vinohradyCutting.ts` fits the wall and yard in local Prague metres
across four terrain tiles. Its track heights interpolate the three tunnel
floors. Recheck the alignment if the map origin or rail geometry changes.

For walled road approaches such as Letenský tunel, the terrain fit checks
the bore grade against the open road 10 and 16 m back. Run the
`tunnel-cutting` scene to drive through the transition at 35 km/h.

Run `node --test scripts/check-tunnel-interior.mjs scripts/check-ground-areas.mjs`
to check the crown, ground cover, seams and a mixed railway and pedestrian site.
Inspect the east end of Vítkov and the north end of the Vinohrady tunnels from
track height.

### Railway grades and terminal stops

The map-wide fit uses the existing terrain meshes. After a Prague map build,
or after changing the local rail assignment, regenerate the profile and then
check the fitted result in a fresh process.

```sh
node scripts/check-rails.mjs praha --rail-only --write-grades src/map/railGrades.json
node scripts/check-rails.mjs praha --rail-only --heads --strict
node --test scripts/test-rail-grades.mjs scripts/test-station-railway.mjs
```

The first command reports the **unfitted** network. The second reads the same
overlay as the game. It requires the map build stamp, tile size and origin
to match. Omit `--rail-only` to include trams. The solver joins endpoints,
leaves crossings separate and relaxes heights within 90 samples of a step.
A carried span can descend to the terrain. Deck, tunnel and ground heights
are lower bounds. The fit addresses local steps and preserves sustained
inclines, so a clear step report does not certify realistic gradients.

The generator also records stopblocks facing into clear degree-one sidings
at their fitted elevation. The full map axes distinguish real ends from
tile boundaries and switches. The platform extract supplies mapped buffer
stops, turntables and traversers. Refresh it before fitting a changed layout.
The game merges the two stop lists and retains mapped stops if the grade
overlay is unavailable.

### Targeted railway metadata updates

<!-- read_when: refreshing trains.json or bridgeTracks from an existing map, or deciding whether a railway change needs terrain regeneration -->

A change confined to `trains.json` and the tiles' `bridgeTracks` can use the existing
map and terrain cache. `bridgeTracks` assigns railway stretches to bridge levels.
`structures.OnLevels.rails` works out those assignments from the track's alignment
with the bridge's ways. Start by identifying the fields the change affects. Changes
to heights, bridge levels, street graphs or the inputs used by `tin_record.own`
require the corresponding producer stages in the staged rebuild sequence below.

Use a checkout containing the pipeline change and stage a separate copy of the map.
On macOS, an APFS clone makes this quick and shares the existing file data:

```bash
rail_stage="$(mktemp -d /tmp/sop-rail-map.XXXXXX)"
cp -cR public/data/praha_now "$rail_stage/praha_now"
```

On other filesystems, use an ordinary independent copy. Keep the staging folder
outside the checkout's `public/` directory, where a map's many files can stall the
development server's watcher.

1. Load the source map's `index.json` and the matching cached
   `pipeline/.cache/layers/praha/terrain.json`. The cache supplies `ways` with their
   bridge levels. Compare each candidate tile's actual level IDs, kinds and outlines
   with the cache. A matching `wayLevels` boolean flag only confirms feature support.
   An edited outline can be retained when its level IDs
   and supporting ways still agree. Use the tile's current outline for the assignment.
2. Visit railway tiles with bridge structures and calculate their assignments with
   the existing implementation. For each tile, the essential calls are:

   ```python
   on = structures.OnLevels(terrain["ways"], {})
   on.tiles[key] = tile["structures"]
   tracks = on.rails(key, tile["rails"], kind="rail")
   before = tin_record.own(tile, None)
   tile["bridgeTracks"] = tracks
   assert tin_record.own(tile, None) == before
   ```

   Reuse one `OnLevels` instance across tiles. Keep the stretches below level 0: they
   are the railway tunnels' tracks, from the terrain's `tracks` (`layers.tunnel_tracks`),
   which `OnLevels.rails` doesn't give. Treat missing `bridgeTracks` as an
   empty list when deciding which tiles to write. Write changed assignments atomically
   in the staged copy. Verify that every other tile field matches the source and
   that the terrain mesh input digest is equal before and after the edit. The copy's
   height and mesh payloads can then be reused. If these checks fail, rebuild the
   affected producer stage.
3. Generate `trains.json` with `uv run --with osmium build_trains.py praha` from an
   isolated checkout's `pipeline/` directory, with its own writable cache and
   `public/data` pointing at the staging folder. A previously built
   train file can be reused when its source inputs and local coordinate projection
   still match. Inspect the builder's missing-station and disconnected-track reports
   and record the coverage that was actually produced.
4. Give the staged `index.json` a fresh UTC `built` stamp and record the pipeline
   commit. Update the `built` stamp of sidecars such as `road-fit.json` when it
   matches the old index stamp and their geometry-dependent inputs remain valid.
   Record the source index hash,
   changed tile keys, input versions and validation results in a build manifest.
5. Check the staged data and use the scene-testing workflow to run the real game:

   ```bash
   node scripts/check-data-format.mjs "$rail_stage"
   node scripts/scene.mjs run train-ride --fresh --map "$rail_stage"
   ```

   `--map` takes the parent folder containing `praha_now/`. For a normal browser
   preview, point the isolated checkout's `public/data` at that folder and verify
   the `built` stamp through its HTTP map index. Inspect the railway at normal
   overhead zoom and pedestrian eye height. Put the test subject on the deck for
   those views so the player's under-bridge cutaway leaves the tracks visible.

The 2 December 2026 S-train update changed 129 of 14,595 tiles, adding about 140 KB
of bridge metadata, plus a 34 KB train file. The cached train inputs served 14
stations and left Zlíchov unconnected. Those counts describe that build; recalculate
the affected tiles and coverage for each update. Publication uses a fresh map version
through the [deployment workflow](#deploying).

### The steps

What `build_map.py` runs, for `centrum`:

```bash
cd pipeline
uv run fetch_sources.py            # the OSM extract, the technical map, the surface model, the parking counts
uv run build_parking.py centrum    # TSK paid-parking sections (read by build_tiles)
uv run build_tiles.py centrum --resume --no-assemble     # OSM's buildings, ground, streets → .cache/layers/
uv run ipr_buildings.py centrum --resume --no-assemble   # IPR's 3D buildings
uv run mesh_colours.py centrum --resume                  # real roof and wall colours from IPR's photo mesh
uv run ipr_buildings.py centrum --resume --no-assemble   # again, to put the colours in
uv run ipr_terrain.py centrum --resume --no-assemble     # IPR's terrain, bridges and tunnels, hill shading
uv run --group cover ground_cover.py build centrum --no-assemble   # what the unmapped ground is made of, from aerial photos
uv run ipr_greenery.py build centrum --no-assemble       # IPR's surveyed lawns, shrubs, hedges and flower beds
uv run ipr_utility.py build centrum --no-assemble        # manhole covers, storm drains, traffic-light poles
uv run --group cover tram_beds.py build centrum --no-assemble   # what the trams' beds are made of, from aerial photos
uv run layers.py centrum --strict  # puts the tiles together → public/data/centrum_now/
uv run --with osmium build_traffic_signs.py centrum  # traffic signs and lane arrows from OSM's rules → traffic-signs.json
uv run build_signals.py centrum    # traffic lights at junctions from OSM (and cyclists' boxes, from traffic-signs.json) → signals.json
uv run build_river.py centrum      # the river's fairway, weirs and ferries → river.json
uv run build_lines.py centrum      # tram lines from OSM's route relations → lines.json
uv run build_metro.py centrum      # the metro from PID's timetables → metro.json
uv run --with osmium build_trains.py centrum   # the trains on the inner ring → trains.json
uv run build_buses.py centrum      # PID routes and platform timetables → buses.json and bus-timetable-*.json
uv run build_footfall.py centrum   # how busy the streets are → footfall.png
uv run build_lamps.py centrum      # street lamps from IPR's utility map → lamps.bin.gz
uv run build_bikes.py centrum      # shared bikes' stations from GBFS feeds → bikes.json
uv run build_terraces.py centrum   # cafés, restaurants and pubs with tables outside (OSM) → terraces.json
uv run --with osmium build_shops.py centrum      # ground-floor shops, cafés and pubs (OSM) for the shopfronts → shops.json
uv run --with osmium build_addresses.py centrum  # house numbers (RÚIAN via OSM) for the plates by the doors → addresses.json, addresses/
uv run --with osmium build_street_furniture.py centrum  # benches, bins, bike stands, bollards, cabinets, plaques … (OSM) → street-furniture.json
uv run build_districts.py centrum  # parts of town from OSM's cadastral areas → districts.json
uv run build_power.py centrum      # transmission towers and overhead lines (OSM); skipped without .cache/osm/centrum.osm.pbf
uv run landmarks.py centrum        # landmarks from IPR's photorealistic mesh → landmarks/
```

For `praha` two more layers come before the strict assembly: `young_woods.py build`,
then a plain `layers.py praha` and `tree_sizes.py build` (the tree sizes are measured
on assembled tiles). `--no-assemble` keeps the game's tiles as they were until
`layers.py --strict` checks every layer and writes them all at once.

Areas (`ujezd`, `centrum`, `praha`) are defined in `pipeline/osm_area.py`.

- **Shared bikes.** `build_bikes.py` reads nextbike Praha's public GBFS feed and
  Rekola's parking-map station feed directly. With `GOLEMIO_API_KEY` set (from
  [api.golemio.cz/api-keys](https://api.golemio.cz/api-keys)), it can add other systems
  from Golemio's `/v2/vehiclesharing/gbfs`. Feeds are cached in `.cache/bikes/` for a
  day. Operator names in the output are fictional, real operator/app links are
  omitted, and Rekola's data is paired with the fictional game price above.

- **Skylines.** `uv run skyline.py hradcany` (or `--all`) draws a real Prague view as a
  red screen-print silhouette into `public/skylines/`, for the loading screen and the
  backdrop behind character portraits. It reads the praha caches of `ipr_buildings.py`
  and `ipr_terrain.py`; the views (camera spot, direction, field of view, landmark) are
  listed in `VIEWS` at the top of `pipeline/skyline.py`. Each landmark is drawn black and
  its place in the picture goes to `skylines.json`, which the loading screen uses to
  stand it tall beside the menu.
- **Layers.** The map is built in layers, and each step rebuilds only its own
  (`pipeline/layers.py`): `build_tiles.py` makes the OSM buildings, the ground (land
  use, streets and pavements, parking areas, walls, rails, crossings, trees), the
  street networks and the paid parking; `ipr_buildings.py` and `ipr_terrain.py` add
  IPR's buildings and terrain. Every step ends by putting the tiles together from all
  the layers, rewriting only the files that changed. So after changing how pavements
  are drawn, `uv run build_tiles.py centrum --layers ground` rebuilds just the ground
  (it then says to run `ipr_terrain.py`, which works out the bridges and tunnels from it); after
  changing the street networks, `--layers streets`. The layers are kept in
  `pipeline/.cache/layers/`.
- **Staged rebuilds and resume.** For a complete rebuild, work in an isolated copy
  with its own writable caches and output; keep the active map in place until the
  new generation has passed validation. No other pipeline job should write to that
  copy. Run these commands from its `pipeline/` directory to prepare the base
  layers. [Rebuilding the map](rebuilding-the-map.md) lists the full sequence.

  ```bash
  uv run build_tiles.py praha --jobs 4 --resume --no-assemble
  uv run ipr_buildings.py praha --jobs 4 --resume --no-assemble
  uv run ipr_terrain.py praha --jobs 4 --resume --no-assemble
  ```

  Follow with the cover and tree steps for the area and the final strict assembly.
  For `praha`, assemble once before measuring tree sizes, run
  `uv run --group cover tree_sizes.py build praha --no-assemble`, then run
  `uv run layers.py praha --strict`.

  Repeat for `centrum` and `ujezd` when needed. `--resume` is opt-in: it skips only
  OSM chunk layers and whole IPR stages with matching grid, local sources,
  processing code, library versions and output hashes. IPR stages also check
  output options such as `--no-roof-details` or `--no-survey`. Worker count and
  assembly timing can vary between runs. Missing, damaged or interrupted outputs
  are rebuilt. Code outside a layer's processing dependencies, such as the audio
  builder, leaves its cache valid.
  Local OSM cuts also track their parent source, requested box and osmium
  executable. Replacing the country extract invalidates its area and chunk cuts. Overpass builds cannot reuse
  completed OSM chunk layers through resume because they lack a local source identity.
  Ordinary commands still rebuild the requested layers and assemble immediately.

  `--no-assemble` defers tile JSON and index assembly; IPR binaries are still written
  inside the isolated output. `layers.py --strict` checks chunk completion, the full
  grid, current local dependencies, IPR/terrain completion and binary hashes before
  writing assembled tiles. It requires both IPR stages and the new completion
  records, so old caches must be rebuilt once. Validation does not activate or deploy
  the result; switch the complete validated generation separately.

  Both IPR stages depend on the buildings, ground and street chunks because those
  chunks determine which tiles exist. The building stage also uses ground-water
  polygons to identify boats. Terrain uses the survey packages, hand-drawn
  terrain corrections, IPR bridge files and DMR 5G rasters when enabled. Large
  sources use path, size, mtime and ctime for identification, so copying a source
  to another location invalidates its cache.
- **Build measurements.** Each builder reports preparation, processing, writing,
  assembly and complete command durations. OSM chunks also report extraction laps
  (DTM streets, kerbs, cobble assignment, land unions and gardens), feature counts,
  cache hits and worker peak memory. Chunk results print as they finish; IPR sheets
  retain deterministic processing order. Worker durations overlap and must not be
  added together as whole-build time. Peak memory is the process lifetime maximum.
  For throughput comparisons, keep source data and settings fixed, distinguish cold
  and warm caches, and compare complete command durations after other builds finish.
  The earlier timings below are historical, not a measurement of the current pipeline.
- **Terrain grid.** A tile's heights are a 63 × 63 grid whose outer rows lie on the
  tile's edges (a step of 250 / 62 ≈ 4.03 m), so neighbouring tiles share them and
  the ground meets without a step. Data built before 29 September 2026 used a flat
  4 m step that stopped 2 m short of the edge, which shows as straight lines across
  roads and grass on slopes; the game still reads it. To rebuild the terrain for the
  whole city (from the main checkout, with no other pipeline job running):

  ```bash
  cd pipeline
  uv run ipr_terrain.py praha      # then centrum and ujezd, if you use them
  ```

  Nothing else needs rebuilding. The first run reads every terrain sheet again at the
  new step, so it takes a few minutes longer than usual.
- **The dense terrain model.** `ipr_terrain.py` reads IPR's terrain sheets as
  Shapefiles (`TER_<sheet>_shp` on ArcGIS Online, kept zipped in `pipeline/.cache/ipr/`,
  downloaded when missing): the same model as the CityGML ones but unthinned, about six
  times the points. The default since 16 November 2026; `--coarse` reads the CityGML
  ones (`TER_<sheet>_gml`) as before, for comparing. `docs/terrain-tin-plan.md` has how
  they compare.
- **Rivers and streams.** Where OpenStreetMap has only a centre line, the ground
  build uses its tagged width in metres (up to 100 m). It joins consecutive lines of
  equal width before drawing the banks. Existing water polygons take precedence.
  Seasonal, intermittent, covered and underground reaches are skipped, as are
  culverts and tunnels. One exception is the Rokytka under Poděbradská (way
  30963926), tagged as a tunnel where IPR shows two bridge decks over the channel.
  The terrain keeps the water beneath those decks. On inferred banks the step line
  sets the edge 35 cm above water so the nearest dry sample up the slope cannot
  turn it into a tall quay. The game skips the stone paving along these banks.
  Changes need fresh ground tiles, terrain and meshes.
- **[Terrain V2](terrain-v2.md)** fits roads and crossing levels in selected
  geographic windows on a cloned map. The scene runner mounts its sparse
  overlay for regression tests and independent drives on unseen streets.
- **Steps in the ground.** IPR's terrain model has a point about every 10 m, so on its
  own a quay wall or a retaining wall is a broad ramp. `pipeline/dtm_heights.py` corrects
  the grid from the technical map's survey (DTM ZPS: its lines carry heights): streets
  take the heights of their own kerbs, water its level, and the ground beside a bank or
  a retaining wall the height it has clear of the ramp. Original street vertices more
  than 30 m from the bare terrain are rejected before interpolation; their attached
  segments are skipped, keeping gross source errors from spreading into the ground.
  With `--survey-scan` (IPR's 2023 LiDAR raster, imported by `pipeline/ipr_lidar.py`;
  not on the public map), a vertex
  more than a metre below every height the scan has within 2 m of it is moved up to the
  lowest of them (a kerb's corner 2 m under the junction of Svornosti and Lidická sank
  the crossing into a pit), except by the map's bridges and in its tunnels. `--ipr-lidar`
  does this too, unless `--no-survey-scan`.
  Separate components of a survey line stay separate. The survey log reports rejected
  vertices, and in `off_scan` those moved up to the scan. See `docs/river-terrain-findings.md` for the checks and remaining limits.
  A car street is then level from kerb to kerb, with the pavement a grid cell beyond:
  each grid point on it takes the mean of both kerbs' surveyed heights across from it
  (`_level_across`), not the heights of whichever kerb is nearest, so hillside streets
  don't lean and twist from cell to cell. Kerbs of a street passing under or over it
  don't count, and where streets meet their heights are blended over a cell.
  Points under a bridge are left as the ground below it, but the street is levelled right
  up to the bridge's outline (without that, its last metres before a bridge over a
  cutting kept the cutting's heights and sagged).
  `ipr_terrain.py --no-level` builds without it, to compare.
  Under a bridge no survey or scan sees the street, and over a cutting the terrain
  model fills it in between the banks: under footbridges the sweep of December 2026
  found humps of 1.5–4 m in car streets (Kbelská 3.3 m). A car street's stretch under
  bridges, up to `HUMP_SPAN` long, is now no higher than the line between its own
  heights `HUMP_CLEAR` clear of them either side (`_lower_humps`); a dip stays (a
  street going down under a railway). `--set HUMP=1000` in `window.py` turns it off.
  The street's last metres before a bridge are flat at the bridge's height out to where
  the ground comes within a metre of it (`abutment` in `pipeline/structures.py`).
  Where a dual carriageway's two bridges end side by side, the flat ground before them
  (`pads` in `pipeline/structures.py`) also takes in the strip between the carriageways,
  at their mean height, where it lies a metre or more lower and not under the decks
  (`twin_pads`): in front of the D0's bridges at Řepy that strip had sunk into a pit
  with walls round it.
  The [Italská profile pilot](road-profile-pilot.md) tries a separate, survey-fitted
  road surface with `?roadprofiles` and a generated file for the current map build.
  A short underpass that IPR's terrain model shows as an open cutting (it leaves the
  deck over it out, as it does every bridge's) is turned round to match the model
  (`structures.cuttings`): a tunnel cars use, under 80 m, crossed by a car street whose
  terrain dips over 2 m under it while the street is about level from side to side. The
  underpass goes on the ground in its cutting, and the street over it onto a short
  bridge (a way marked `cut`, without the flat terraces of `pads`). Each end of that bridge
  has the street's height past it, the highest out to `CUT_END` (6 m): the ground under
  the end is the model's slope into the cutting, and 5. května's northbound deck over
  Kongresová came down 0.5 m under the street it runs on into, a jump for a car. The street keeps its
  edge on the ground, with the deck's stretch as a level (`OnLevels.over_cutting`), and
  the game paints that stretch on the deck (`onDeck` in `src/ground.ts`). Such an edge
  is marked `overCutting`, and the ground mesh isn't held to the lattice where it comes
  off the deck, as it is at a landing `bridge_joins` moved along an edge (`tin_tiles.py`):
  beside the cutting's rim the lattice lay 0.35 m under the deck and the LiDAR, and the
  step was back at Kongresová. Under such a
  bridge the ground is the terrain model's cutting. The build log lists each one
  (`cutting: …`). See `docs/road-surface-findings.md`.
  An underpass that tram tracks cross stays a tunnel: a street with trams is wider than
  its car lanes, and only the lanes are ways to put on bridges. Národní over Divadelní
  got two decks 3 m wide lying askew over a pit, the tracks and the pavements between
  and beside them left in the air. The log's `under tram tracks: …` names every short
  underpass with tracks over it (ten in praha), whether or not the terrain model has a
  cutting there; in November 2026 Divadelní was the only one it kept from being cut.
  The optional `ipr_terrain.py praha --survey-companion-decks` adds a missing
  carriageway to a cutting bridge the build already found. The DTM must place both
  carriageways on the same bridge footprint. Surveyed kerbs from the added road must
  agree with the terrain heights at its approaches. The deck joins those approaches
  and the street underneath stays on the ground. If the new deck would put nearby
  bridge levels out of height order, the trial build stops. `dtm_structures.py LAT LON --ground`
  lists nearby survey objects, their placement levels, measured height ranges and
  source quality. Both commands use the local DTM packages.
  Each grid point also has a label
  (plain ground, water, or a terrace at a retaining wall's foot or on its top, whose
  outline is in the tile's `terraces`), stored after the heights in `<tile>.height.bin`.
  A wall has a terrace on both sides (`STRIP`, `TOP_STRIP` in `pipeline/dtm_heights.py`),
  so the street past the foot's strip and the wall's top never share a label in a cell;
  plain ground narrower than 1 m between two terraces goes to the newer one (`SLIVER`), so
  no thread of ground at another height runs between them;
  an edge two terraces share is drawn once, from the higher label (`shared` in
  `src/stepEdges.ts`). The top's strip ends square where its wall ends; those ends
  aren't walls, and the step lines there run level (`soft_edges`), so no wall stands
  across a path past a wall's end. Labels are numbered per tile; the step lines read across a tile's
  edge by numbers that are the same in every tile (`terrace_ids`). Where the labels
  in a grid cell differ, the game reads the height at a point from the corners with that
  point's own label (`heightSampler` in `src/terrain.ts`), cuts the ground's layers
  along the actual outlines (`src/terrain-cut.ts`, including enclosed terraces and
  holes) and puts a wall there (`src/ground.ts`). Quays, parapets and freestanding
  walls share the bridge sandstone. The top course follows the coping. Dry retaining
  walls use cast concrete. The worker measures along the outline through cuts and bends
  and uses elevation for the horizontal concrete joints. Run
  `node assets/ground/concrete.mjs` with `cwebp` installed to reproduce the texture.
  Cuts on the same level are merged
  before triangulation so temporary line extensions cannot introduce tile-edge
  cracks. Map format 2. It works
  on arrays over the whole area (a few GB and about a quarter of an hour for `praha`).
  Bridges come off the street above a quay wall, not the quay below it
  (`abutment` in `pipeline/structures.py`). Ground pulled to a nearby bridge also
  shares the same bridge support at tile-edge lattice points, even when the drawable
  bridge polygon appears in only one tile. Separate deck levels keep their existing
  pull order; conflicting support is rejected before export. See
  `docs/bridge-ground-edge-diagnosis.md` for the source comparison.
  The top of a step that drops 0.8 m or more stops cars and people (`src/stepEdges.ts`:
  solid in the tile's collision grid, with a low parapet; a quay less than 2.5 m above
  the water has none, the water stops you there). The edge is open over the width of
  each street, path or stairs on the ground that crosses it, and at each end of a bridge
  (the flat terrace before it is a step over the ground under the deck). A street or path
  that runs on into a tunnel opens no gap for its last 4 m (`INTO_TUNNEL`): it passes
  under the step through the tunnel's mouth, so the parapet runs on over the mouth as a
  railing (Divadelní under Národní; the tunnel's level lets you through below). `node
  scripts/check-step-edges.mjs <area>` counts the edges and lists the car streets that
  cross the highest drops (places where the terrain or the map is wrong), how many
  metres of parapet have a top that jumps from the metres either side of it (a sawtooth
  from above) and the roughest places; `--data <folder>` reads a copy of a map, and
  `--sides plane` reads the ground by a step from its own side's slope (`sampling` in
  `src/terrain.ts`, a trial, off in the game), and `--lines off` leaves a map's step
  lines out. `?nostepedges` turns the edges off.
  Straight outdoor stairways with a usable ground profile get granite treads
  and visible nosings from their mapped walk edges (`src/map/stairs.ts`). The stone
  (`stairStone` in `src/webgpu.ts`) lays each step in two or three blocks with
  staggered joints, wears the middle of each tread paler and smoother, and darkens and
  streaks the risers; the geometry's `trackCoord` gives it the step and the metres
  across the flight.
  Where the technical map surveys a flight, it is drawn from the survey instead, and
  flights OpenStreetMap lacks are drawn too (`pipeline/dtm_stairs.py`): the stairway
  outline (ZPS polygons, Schodiště) gets heights from its surveyed edges (ZPS lines,
  Hranice schodiště), a plane fitted to them gives the way it climbs, and the outline is
  cut straight across into treads of about 16 cm risers, with the flat ends left as
  landings. Flights that bend, branch or don't fit one plane are left out, as are sills
  under 12 cm, and the mapped stairs stay where no surveyed flight covers them. The
  game's terrain is smoother than the survey, so each flight is shifted to follow the
  ground under it, averaged over a few treads so the risers stay even. For isolated
  rectangular flights on straight paths, `src/map/stairFit.ts` uses the path direction
  and width to cut full treads across the walk. Where both paving edges run alongside
  the flight, each tread follows them. It levels a metre of paving at each end
  and joins them with the same slope used for walking. Complex flights keep their
  original outlines. Stair faces and nosings use depth testing and writes so the nearest
  stone hides the faces behind it from either approach. Side faces meet the slope
  at their corners. At street level the ground masks buried parts of the stairs
  and building walls before the grass is drawn. Ground tiles carry them as `flights`
  (top height and outline of each tread, and the nosing lines).
  Walking follows the smooth profile beneath the treads. A flight drawn in the map over
  the top of a wall beside it keeps to its own side of the wall (narrower, `WALL`), and up
  to 3.5 m at each end, a third of a short flight, may be left to the landing where the
  ground leans across it (`LANDING`): the stairs beside Divadelní's ramp down under
  Národní. At the south end of
  Štefánikův most, the lower sidewalk joins two flights of stairs beneath the road.
  The DTM ZPS transport edges run from 187.0 to 186.7 m Bpv. The walker and the rendered
  terrain use those landings. The two mapped stairways have a handrail along the
  bridge side, and the carriageway keeps its own bridge level
  (`src/map/bridgeWalk.ts`).
  Where the rules make a place worse than the
  terrain model alone (seen in the game), list it in `pipeline/terrain_keep.json` (a box
  in degrees and why) and it stays as the terrain model has it. A wall the survey doesn't
  have as one (it came out as a slope) goes in `pipeline/terrain_walls.json` (a line in
  degrees and why): the plaza over Divadelní's cutting by the National Theatre, and the
  tram's ramp by Mezi Vodami (its lines taken from IPR's dense terrain model).
  `pipeline/dense_walls.py` can find such walls citywide, the top edges of the dense
  model's steep triangles put through the same step test as the survey's, but only as a
  trial (`ipr_terrain.py --dense-walls`): in December 2026 they doubled the city's walls
  and broke more streets, tile seams and tunnels than they mended (council #16). In the
  trial a line on a car street's carriageway is cut off it, a cutting's edge under the
  street as OSM draws it (Radlická), and one mostly on a carriageway goes whole, since
  its leftover pieces can pass the test where the line didn't (Legerova).
  [How the mesh uses them](terrain-tin-plan.md).
  A street's last metres before an underpass that stays a tunnel, raised to the street
  above as if they were inside it, go in `pipeline/terrain_floors.json` (an outline in
  degrees and why): the LiDAR's street level inside, a terrace of its own with the
  carriageway in it, and the highest ground out from its edge for the lattice points on
  top beside it, except at its open end (`FLOOR_SCAN` and its neighbours in
  `pipeline/dtm_heights.py`). A floor keeps to a straight line along its length fitted
  to its points (`_floor_fit`), so it can be a ramp: Žižkovský tunel's out of its south
  mouth rises 2.2 m. A tunnel whose end is on a floor takes the floor's height there,
  the lowest corner round it (`structures.floor_portal`): a floor narrower than a cell
  has few lattice points, and the portal's usual reading took the ground over its walls. It needs the terrain built with `--survey-scan`; without
  the scan a floor takes the terrain model's height where that is lower.
  [Places fixed by hand](hand-fixes.md) lists every such place.
  Rendered tile edges also share a world-aligned 2 m height profile and perimeter
  stations (`src/terrain-edges.ts`), including tiles without steps, so differing
  clipped-outline refinement cannot open a gap on a curved slope. This changes
  edge geometry, not the stored lattice or gameplay height sampler.
- **Caches.** Every OSM chunk and every IPR sheet is read only once. What comes out
  is kept (`pipeline/.cache/osm/*.parsed.pkl`, `pipeline/.cache/ipr/parsed/`) and read
  again only when the source changes. Chunks and sheets are worked on side by side
  (`--jobs`, by default two fewer than the machine has cores, capped at eight).
  IPR XML parsing in source coordinates is also kept in `.cache/ipr/source/`, shared
  between the three areas; building rings are streamed to keep peak memory down.
  Projection, triangulation, tile packing and terrain rasterization remain
  area-specific. This adds disk usage and a cache write on the first parse, while
  later areas reuse the parsed source. DTM streets and land share one load per
  worker, and kerb width and survey coverage share samples for the same road lines.
  Buildings-only extraction skips DTM and unrelated feature geometry.
  Run the synthetic pipeline regression tests without rebuilding map data:

  ```bash
  cd pipeline
  uv run --group cover python -B -m unittest discover -s . -p 'test_*.py'   # or npm test from the root
  ```

  They run on Windows too (`npm test` in PowerShell or Command Prompt). Pipeline code
  reads and writes text with `encoding="utf-8"`; Windows would otherwise use the
  locale's code page. `npm test` and CI make a missing encoding an error.
  To save a pipeline script's output to a file on Windows, set
  `$env:PYTHONIOENCODING = "utf-8"` first, or its Czech names and arrows can't be printed.
- **OSM.** With `pipeline/.cache/osm/czech-republic-latest.osm.pbf` from
  [Geofabrik](https://download.geofabrik.de/europe/czech-republic.html) (about 950 MB)
  the chunks are cut locally with osmium. The centre builds in under half a minute
  the first time and in about 15 seconds after that; the whole city, with IPR's
  buildings and terrain, in about 11 minutes the first time (it was 42 before the
  layers and caches), and its ground alone in about a minute and a half, plus 40
  seconds for the terrain. Without it the pipeline asks Overpass (set
  `OVERPASS_URL=https://maps.mail.ru/osm/tools/overpass/api` if overpass-api.de
  refuses). `build_tiles.py` works in 2 km chunks with a 150 m overlap, so buildings
  and streets on a chunk border come out whole.
- **Technical map.** `build_tiles.py` checks IPR's open data for this month's
  digital technical map (DTM kraje, set 2: the surfaces as polygons) when it builds
  the ground or the streets, and downloads any district that's new (57 GeoPackages,
  about 130 MB) into `pipeline/.cache/dtm/ZPS_OPL/`. They're read once, in about 15
  seconds, into `pipeline/.cache/dtm/surfaces.pkl`; `uv run dtm.py` does the same on
  its own. Offline, it uses whatever it downloaded last; with nothing downloaded, every
  street is sized from OSM. Set 3, the lines and points (kerbs with their surveyed
  heights, walls, fences, railings; 57 packages, about 270 MB), is downloaded only by
  `fetch_sources.py`, into `pipeline/.cache/dtm/ZPS_KR/`. The terrain's survey heights
  (`dtm_heights.py`) and the walls (`dtm_walls.py`) read it; without it the terrain
  has no quay or retaining walls and the streets aren't levelled from their kerbs.
  The surveyed tram track axes are in another set, transport infrastructure (DI, JVF,
  57 districts, about 31 MB): `build_tiles.py` downloads what's new into
  `pipeline/.cache/dtm/DI/` alongside set 2, and `di_tracks.py` keeps the matched track
  moves in `moves.pkl` there until the OSM extract or the DI files change. A new DI
  file rebuilds the ground and the streets; rebuild the lines (`build_lines.py`) with
  them.
- **IPR.** `ipr_buildings.py` and `ipr_terrain.py` download the SMO-5 sheets they need
  (2.5 × 2 km, about 150 MB each for buildings) into `pipeline/.cache/ipr/` from IPR's
  ArcGIS Online catalogue. Sheets come in blocks of 10 × 10 named after a town, and the
  city spills over from Praha (`Prah`) into Beroun (`Bero`), Kladno (`Klad`), Kralupy
  (`Krav`) and Český Brod (`Cbro`); the pipeline reads all five. Coordinates go S-JTSK → WGS84 with the Czech datum shift →
  local metres (going straight to the datum-less local projection puts everything
  ~25 m off); IPR wall bases then sit a median 0.55 m from OSM building edges.
- **Landmarks.** `LANDMARKS` in `pipeline/landmarks.py` names each landmark and the OSM
  buildings it replaces; `uv run landmarks.py <area> [name…] [--level N] [--raw]` makes
  them, after `build_tiles.py` and `ipr_buildings.py` (it takes the footprints and the
  clean models from the tiles). It needs Blender (on the PATH, in /Applications or
  `$BLENDER`); `--raw` keeps the mesh's own triangles instead. The mesh's pieces are
  kept in `pipeline/.cache/mesh/`; compressed responses are checked before caching.
  A cached gzip that fails to decode is fetched again and replaced only after a decodable
  response; failed retries leave the previous file intact and stop the build.
  The finest level (16) is the default. How to add one, check it and fix what goes
  wrong: `.agents/skills/landmarks/SKILL.md`. The
  generated final manifest names `.warm-v1.glb` files; originals remain beside them.
  `--rebake` bakes again from the inputs kept in `pipeline/.cache/landmarks/` after a
  change to the bake. A wall's lowest metres that no photograph shows repeat the wall
  above them, and `PAINT_OVER` marks roof spots where a tree is painted over
  (`pipeline/landmark_fill.py`).
  Repository skills live in `.agents/skills`; `.claude/skills` is a compatibility symlink.
- **Mesh colours.** `mesh_colours.py <area>` needs the area's IPR sheets parsed
  (`ipr_buildings.py` once) and writes `pipeline/.cache/mesh_colours/<area>.json.gz`,
  which `ipr_buildings.py` reads (`--mesh-colours off` to leave it out). It downloads the
  mesh at level 13 (about 110 MB for `centrum`, into `pipeline/.cache/mesh/`, shared
  with the landmarks) and level 14 for the roof windows (about 2 GB for `centrum`;
  `--no-windows` skips it), and measures tiles side by side (`--jobs`); `centrum` takes
  about 15 minutes. It saves every 100 tiles, and `--resume` goes on after a stop (for
  the whole city, a night's run). `ipr_buildings.py --no-roof-details` leaves out the chimneys and
  roof windows. `--windows-only` keeps the table's colours and only finds the roof
  windows again (how many of them are false, and what the detector checks:
  `docs/evidence/roof-windows/`). `--debug` writes, per tile, the mesh from above next to the measured
  colours and a table; `--calibrate [--every 6]` estimates the light and the white
  balance again and prints the constants to put in the script.
- **Missing footprints.** Morávkova 1685/8 and 1685/10 share one cadastral footprint.
  The map uses the ČÚZK outline for RÚIAN building 146965833 and models its two low,
  dark roof sections. The street façade uses the two paint colours, pale band, windows
  and doors from the reference photo, with dark slatted gates and low masonry along
  the street. The supplement yields to a matching footprint in OpenStreetMap.
  For a local preview, rebuild the Prague buildings layer for chunk `13,5`.
- **Roof corrections.** `pipeline/roofs.py` lists landmarks by OSM id, and outlines
  (in WGS84) for parts of buildings OSM draws as one. After changing it, run
  `build_tiles.py <area> --layers buildings` and then `ipr_buildings.py <area>`.
- **Tram lines.** `build_lines.py` takes every tram line's two route relations (one
  per direction) and joins them into a loop along the track network, stops (with their
  platform letters) and speed limits included; it prints any line or direction it can't follow. Lines stay whole
  where they leave the area. With the local extract it takes about 10 seconds. It also
  adds how often each line runs, hour by hour, from PID's timetables:
  `pid_timetable.py` downloads the GTFS feed (about 50 MB, again when it's a week old)
  into `pipeline/.cache/pid/` and reduces it to a summary of every tram and metro trip.
  A refresh checks the ZIP for damage and the required CSV files before replacing the
  cached feed. Failed refreshes stop and keep the previous files; the feed and summary
  are each replaced only after a complete write.
  Without it, every line runs every 8 minutes.
- **Traffic lights.** `build_signals.py` needs the streets layer and the local OSM
  extract. It puts each `highway=traffic_signals` node on the car network's streets that
  pass it and run the way it faces (`traffic_signals:direction`, else towards the nearer
  end), when that end is a junction within 60 m; a light mapped on the junction itself
  stops cars short of the streets crossing there. Junction nodes within 40 m of each
  other share one cycle (a crossing of two dual carriageways is four nodes); the main
  street gets the longer green. Lights for a pedestrian crossing alone are left out.
  It takes a few seconds, even for the whole city.
- **Traffic signs.** `build_traffic_signs.py` reads the local OSM extract (with pyosmium:
  `uv run --with osmium`) and IPR's powered traffic signs (downloaded once into
  `.cache/utility/powered-signs.json`), and infers the signs from the rules OSM records:
  one-way streets, give way and the main road, crossings, zones, speed and vehicle limits,
  turn bans, the lanes' arrows, and the direction plates and boards where OSM names where a
  street leads (`docs/traffic-signs.md`). About 25 seconds for the whole city.
- **Metro.** `build_metro.py` takes the metro from the same timetables: each line's
  stations in order with the typical minutes between them, how often it runs,
  every station's entrances (PID's feed has them all, 331), and the track from the
  feed's shapes, with how far along it each station is. It follows the current
  timetable, so a station closed for works (Flora, as of autumn 2026) isn't there.
- **Trains on the inner ring.** `build_trains.py` (with pyosmium: `uv run --with osmium`)
  takes the S- and R-trains from the same timetables, for the stations in its `INNER`
  list. Each pattern of those stations that trains call at in turn is a line (lines with
  the same pattern, S7 and R16 say, make one, under the ref that runs most), with the
  typical minutes between stations, trips per hour, and where the trains are going at
  either end. Its track is the drawn one: OSM's `railway=rail` ways moved onto the
  surveyed axes (as `di_tracks.py` moves the tiles' rails), followed from station to
  station by the shortest way that keeps near the timetable's own shape; it prints any
  stretch more than 15 m off that shape, and tunnels (`tunnel=yes`) are kept as
  distances along the track. The feed has no entrances for the railway: OSM's
  `railway=train_station_entrance` nodes near a station, else its station building's
  entrances, else the station itself. It also lists the metro stations within a walk of
  each railway station, for changes. Widen the ring by adding names to `INNER`.
- **Parts of town.** `build_districts.py` needs the local OSM extract: it takes the
  cadastral areas (`boundary=cadastral`, the katastrální území, which is what people
  call the parts of town) once into `pipeline/.cache/osm/cadastral.osm.pbf` and keeps
  each one reaching into the area whole, simplified to 4 m. The whole city has 112 of
  them and the `praha` box reaches into the villages round it (255, about 540 kB).
  Without the file there are no titles.
- **Footfall.** `build_footfall.py` needs the local OSM extract and uses PID's
  timetables when it can get them (see Tram lines); it counts the departures at every
  stop once and keeps them in `pipeline/.cache/pid/departures.json`. The whole city
  takes about 15 seconds. 1 on the map is as busy as the Old Town Square, so `ujezd`,
  which doesn't reach it, measures against the last `centrum` or `praha` built.
  Without the map, every street counts as equally busy and about 240 people are about
  everywhere.
- **Sounds.** Unlike the map, the clips in `public/audio/` are committed; run
  `uv run build_audio.py` (needs ffmpeg) only to change how they're cut. It downloads
  the Freesound previews it needs into `pipeline/.cache/audio/freesound/` (no login
  needed). Add a new recording's source and licence to `public/audio/SOURCES.md`.
- **Parking.** `build_parking.py` reads the monthly TSK occupancy GeoJSON collected by
  `~/projects/parkovani-praha` (set `PARKING_DATA` to point elsewhere).
- **Unmapped ground.** `ground_cover.py build <area>` (extra packages in their own
  group: `uv sync --group cover`) works out what the ground nothing maps is made of,
  from IPR's 2024 colour and infrared aerial photographs and IPR's 2025 1 m surface
  model, and writes the `cover` layer: grass, trees (as wood), dirt, gravel and asphalt,
  with roofs, sheds and site clutter left as they are. Run it after `ipr_terrain.py`
  (it needs the heights); `layers.py` then puts the result into the tiles as the
  `cover_*` areas the game draws, so there is no flag. Photographs are fetched once, as
  JPEG at 0.25 m, into `pipeline/.cache/cover/photos/` (about 0.5 MB a tile, 3 GB for
  the city); each tile's answer is kept under a key of its inputs, so a second run
  only redoes tiles whose ground, heights or photographs changed. The surface model
  (`DSM_1m.zip` from IPR's open data, 1.5 GB, unzipped to
  `pipeline/.cache/cover/dsm_ipr/`) must be there. The same file also has the
  prototype's other commands (`classify --method model|jev`, `train`, `sheet`, `score`
  against hand labels, and `ortho`, the painted photo shown with `?ortho`, not
  convincing yet).
- **Tram beds.** `tram_beds.py build <area>` (`cover` group, after `ground_cover.py`, whose
  photographs it reads) decides what every tram track lies in. Where a track has a bed of
  its own comes only from the technical map: its beds (`tramvajová dráha`), its bed edges
  between kerbs (`ZPS_KR` transport edges of kind 9, read once into
  `.cache/dtm/tram_bed_edges.pkl`), or a narrow strip of pavement a track runs along.
  Elsewhere the tracks lie in the street's own paving, whatever the photographs show:
  granite round the rails in Národní or Korunní is as warm as ballast. What a bed is made of
  comes from the 2024 photographs, in 8 m pieces of a strip 1.8 m either side of the track,
  compared with the carriageway beside it: greener in the infrared photograph, and not as
  low as weedy ballast, is grass; warmer, lighter, or light in the sun whatever the street
  (grey granite ballast below the Museum on Vinohradská) is ballast; like the street, the
  bed is the street's asphalt. Where an OSM car road runs through a bed (Legerova across
  the bed at the Museum, Bělohorská's bus lane on the tracks), its width is asphalt; the
  grass and ballast are cut to the bed's outline, and a strip of it narrower than 2.5 m
  left between them goes to its neighbour. The numbers are averaged over 20 m of track first; the
  crowns of trees over a track (the surface model) are left out, and a piece in a house's
  shadow takes the class of the nearest piece of its bed in the sun. `layers.py` puts the
  layer into the tiles (`merge_beds`): beds found between bed edges join `roads.trambed`,
  every tile with a bed gets `bed_gravel`, `bed_grass` and `bed_sett` (the rest of a bed is
  asphalt), and a bed on a pavement strip comes as `raised_gravel` or `raised_grass`, drawn
  at the pavement's height. A map without the layer draws every bed as ballast, as before.
- **Young woods.** `young_woods.py build <area>` (same `cover` group; it needs the ground
  and terrain layers and IPR's surface model, not the ground cover) finds where a mapped
  wood is still low: inside a wood, where the canopy top (80th percentile over 9 m, surface
  model minus terrain) is between 1.5 and 7 m, in patches of at least 250 m2. It writes the
  `young` layer, and `layers.py` puts the polygons into the tiles as `areas.young_wood`;
  the game plants small, close trees there instead of full-grown ones
  (`treeInstances` in `src/map/vegetation.ts`). `survey` only reports the share. The
  surface model only covers the city, so a wood outside it stays as it was. Results are
  kept per tile under a key of the wood outlines and heights, and changing
  `young_woods.py` does not invalidate the other layers.

Sizes after the 1 October 2026 local rebuild: centrum is 234 tiles and about 38 MB;
the whole city is 14,595 tiles, 247,013 OSM buildings and IPR buildings in 5,703
tiles, about 655 MB. IPR building and terrain binaries are gzipped (`.bin.gz`)
and unpacked by the game. The caches (OSM extract and IPR sheets) are about
7.5 GB, and what the pipeline keeps of them once read about 2 GB more.

## Deploying

The beta at <https://beta.streetsofprague.com> runs on Cloudflare, not mbxp.
Deploy it with `scripts/deploy-cloudflare-beta.sh`.

The old mbxp deployment remains available through `scripts/deploy-mbxp.sh`,
but the public beta address no longer points to it.
<https://streets-beta.jonasjancarik.cz> remains an alternate address.
`scripts/deploy-mbxp.sh` builds committed code, syncs `public/data/` from this
machine, and restarts the `streets-of-prague` container on `127.0.0.1:3017`.
Each map is kept on the server in its own folder, `data/<id>`, named after a
fingerprint of its files and served at `data/<id>/`, so a deploy never changes the
map under the running game and browsers never mix files of two maps. Unchanged
files are hard links to the previous map's, so only what differs is sent and
stored. `current` and `current-data` on the server name the live commit and map,
and `releases/<commit>/data-id` the map each release went out with. To put an
earlier map back, run `DATA_ID=<id> scripts/deploy-mbxp.sh`. Old folders in `data/`
are not removed automatically. `scripts/deploy-mbxp.sh --cloudflare-map` sends no map at
all: the beta then reads the one production serves (`deploy/data-version`, from
`data.streetsofprague.com`), which allows deploying it from anywhere once a map is uploaded.
The `urad-ai-poc` tunnel routes the hostname there. `scripts/httpd.conf` gives
JSON the content type Cloudflare needs for compression.

Since 8 November 2026 the beta runs on Cloudflare, which is where
beta.streetsofprague.com points now: `scripts/deploy-cloudflare-beta.sh` deploys any
committed code (no release) as the assets-only Worker `streets-of-prague-beta`, and
uploads the local map to R2 as `beta-<id>`, with the same fingerprint as on mbxp, unless
it's the map production serves (`deploy/data-version`), which it then uses by name. An
unchanged map isn't sent again; a changed one is a new upload of the whole map (about
1.4 GB), and an interrupted one is finished by running the script again. Its forms and
statistics go to production's Worker, as mbxp's do. The hostname is a Worker custom
domain now; to send it back to mbxp, remove the custom domain and recreate the proxied
CNAME to the tunnel, `9e92b145-1491-421a-942e-b33e6cb89a09.cfargotunnel.com`.

Both beta scripts build with `VITE_CHANNEL=beta`, which makes the game the test version
(`src/testversion.ts`): its start screen says the regular game is at
play.streetsofprague.com and has a "What's new here" sheet, a "Test version" button in
the game's corner opens the same sheet, and feedback messages say they came from it.
The list in the sheet is `deploy/beta-notes.json` (English and Czech lines, and `after`,
the release they were written after), baked into the build by `vite.config.js` through
`scripts/beta-notes.mjs`. The list is left out when `after` isn't the latest release or
when the beta is that release itself; running the script prints the notes, the commits
since the release and a warning when the notes are missing or behind. A list the player
hasn't opened yet has a red dot. To see it locally, run the dev server with
`VITE_CHANNEL=beta`.

The main site serves the app as Worker static assets, with a small Worker for the
newsletter signup, the feedback form and the statistics (below). That Worker answers at
<https://play.streetsofprague.com> and at <https://streetsofprague.com>, and
`GAME_MOVED` in `deploy/address` says which of the two is the game. With `GAME_MOVED=yes`
it is `play.`: a page asked for at `streetsofprague.com` is then redirected (301) to the
same path and options there, while `/api` and the game's files keep answering at both,
so a game left open in a tab keeps working. Empty, the game is at `streetsofprague.com`
and `play.` is a second address for it. Only `/api/*` and the page itself (`/`) run the
Worker; everything else comes straight from the assets. `scripts/local-two-hosts.sh`
runs the Worker locally as both addresses and `node scripts/check-two-hosts.mjs` checks
what they answer.
<https://streets.jonasjancarik.cz> permanently redirects to the game through a
Cloudflare Redirect Rule on `jonasjancarik.cz`, preserving paths and query strings.
Its map data comes from the R2 bucket at
<https://data.streetsofprague.com>, under the immutable prefix named in
`deploy/data-version`. The bucket also answers at
<https://streets-data.jonasjancarik.cz>, which has to stay connected: releases up to
v0.1.0 have that address built in. Each of the two hostnames needs its own Cache Rule
in its zone (eligible for cache, edge TTL from the origin's `Cache-Control`), or
Cloudflare serves every file straight from R2 without caching it. Local development loads `data/` next to the app, and mbxp
its own copy (above); only `scripts/deploy-cloudflare.sh` sets the R2 URL at build
time.

The map's files have a format number: `FORMAT` in `pipeline/layers.py` writes it
into each `index.json`, with the time and commit the map was built from, and the
game refuses a map whose number isn't its own `DATA_FORMAT` (`src/data.ts`). Raise
both together whenever a change means older code couldn't read the new files.
`scripts/check-data-format.mjs <folder or URL>` compares a map with the committed
code; the upload, release and both deploy scripts run it first.

After rebuilding map data, configure a bucket-scoped R2 S3 remote named `streets:`
in rclone (or set `R2_REMOTE` to another remote and bucket path). Use a temporary
Object Read & Write key for the `streets-of-prague-data` bucket; keep its access
key and secret outside this repository. Run `scripts/upload-data.sh <new-version>`
to upload and checksum-check the areas the game ships (`praha`, `centrum`, `ujezd`, their
parking and `countryside`; lattice builds and previews in `public/data` stay local). The
bucket locks what it is sent, so nothing can be taken out of a version afterwards. It refuses a version name that is
already on R2; `--resume` finishes an interrupted upload of the same files, and
fails if an object in that version has changed. Commit the updated
`deploy/data-version` and app code, then release (below), which runs
`scripts/deploy-cloudflare.sh`. That script checks the R2 index and its format, typechecks, builds only the app assets, validates
Cloudflare Build Output with `cf deploy --prebuilt --dry-run`, and deploys it. With
`--dry-run` it stops before deploying.
The two targets can be updated independently.

### Anonymous statistics

The Cloudflare build reports how well the game runs, errors and what gets played,
without anything that identifies a player, to the Worker in `worker/index.js`;
players can switch it off in the settings. `node scripts/telemetry-dashboard.mjs`
builds a local dashboard from the reports. See [docs/telemetry.md](telemetry.md).

### Newsletter and feedback

The game has two small forms, both answered by the Worker in `worker/index.js`, which
is the only thing they talk to, so either can move to another service without the game
changing. The beta has no Worker of its own and uses production's. One visitor address
can try five times a minute and only the game's own pages are let in, since every use
sends an email. Each form stays out of the game until it is set up.
The form endpoints accept `POST` and preflight `OPTIONS`; other methods return
`405` with `Allow: POST, OPTIONS` and do not contact the email services.
The forms wait at most 30 seconds for response headers or an error response's body.
Successful headers finish immediately. If no headers arrive, acceptance is unknown;
the form keeps the typed fields and enables a manual retry without sending again
automatically. A stalled error body shows the existing generic failure message.

**Newsletter.** The start screen and the settings have a link to sign up for news about
the game by email (`src/newsletter.ts`). `/api/subscribe` passes the address to
[Brevo](https://www.brevo.com), which sends an email with a link to confirm; only then
is the address on the list, and the link leads back to the game, which says so. Nothing
is stored outside Brevo. The form offers the emails in English or Czech, with the game's
language picked to begin with. Turnstile, Cloudflare's check that a real browser is
signing up, keeps scripts from having confirmation emails sent to strangers; most
players see nothing of it.

**Feedback.** The settings have a "Send feedback" link (`src/feedback.ts`).
`/api/feedback` emails the message to the address in `deploy/feedback` through
Cloudflare's email sending, with the player's address (if they gave one) as the one a
reply goes to. The game adds its version, the browser and graphics card, the graphics
level and renderer, the frame rate, how long the page has been open, the HUD's tally,
the last few errors the page saw, and where the player was, in the form the scenarios
use, so the spot can be replayed (the scene-testing skill). For performance reports it
adds the frame times of the last minute of play and of the whole session (median, 95th
and 99th percentile, stutters over 100 ms and 250 ms, the main thread's and the GPU's
work per frame), the latest stutters with their causes, where Auto moved the graphics
level (`src/framelog.ts`), and from `src/devicereport.ts` the real system version,
phone model and browser version where Chromium gives them, memory and cores, the WebGPU
adapter, Chrome's processor load, and when the graphics device was lost and why.

Setting each part up (Brevo, the domain's mail records, Turnstile, email sending), the
settings in `deploy/newsletter` and `deploy/feedback`, checking a change without sending
real email, and what to look at when something doesn't arrive are all in
`.agents/skills/player-forms/SKILL.md`. `node scripts/check-worker.mjs` checks the
Worker with the services behind it replaced by stand-ins.
`node scripts/check-form-deadlines.mjs` checks the real submit handlers with mocked
requests and controlled time, without sending email or loading CAPTCHA.

Incoming mail to `news@streetsofprague.com` and `jonas@streetsofprague.com` is
archived privately in R2 and forwarded to Gmail by a separate mail Worker.
See [Email for Streets of Prague](email.md) for configuration, deployment
and the distinction between receiving mail and sending replies.

### Releases

How the game's version, the map data version and the map format fit together, and how
to roll back, is in [docs/versioning.md](versioning.md).

Versions are git tags on `main` (`v1.2.3`), published as GitHub releases at
<https://github.com/jonasjancarik/streets-of-prague/releases>. With main committed
and pushed, `scripts/release.sh patch --notes-file docs/releases/vX.Y.Z.md` (or
`minor`, `major`, or a number such as `v1.2.3`) works out the next version from the latest one, typechecks, checks that the map named in
`deploy/data-version` is on R2 in the format the code reads, then tags the commit,
creates the release with written player-facing notes comparing it with the previous
production release, appends the map data version and compatibility, and runs
`scripts/deploy-cloudflare.sh` (`--no-deploy` skips that). Production only runs
released versions: the deploy script refuses a commit that isn't a release tag, so
new code reaches production through `release.sh` and a rollback by checking out an
earlier tag. `scripts/deploy-cloudflare.sh --untagged` is the way round it for an
emergency. Code that isn't ready for a version goes to the beta. The build reads
`git describe` (see `vite.config.js`), and the settings panel shows it with the
build date: `v1.2.3`, or `v1.2.3-5-gabc1234` for commits made after the tag, followed by the map data version
(`deploy/data-version` on Cloudflare; elsewhere the day the map was built).

## Credits

The credits for the map data, sounds and libraries are in the
[README](../README.md#credits).

### Licences for added assets

The game isn't commercial, but it may take donations (a "buy me a coffee" link), so
treat every asset as if it were for commercial use:

- Fine: CC0, CC BY (credit it in the README's Credits), our own recordings, and anything royalty-free
  that allows commercial use (e.g. Sonniss GDC bundles, Pixabay).
- Not fine: anything non-commercial (CC BY-NC, BBC Sound Effects, Meta AudioGen
  output), and AI tools whose free tier bars commercial use.
- Record each sound or texture that comes from outside, with where it came from, its
  licence and its author, next to the files (`public/audio/SOURCES.md`, `assets/SOURCES.md`).
