---
name: scene-testing
description: How to check what happens in Streets of Prague (driving, crashes, police, fares, trams, weather, camera views) by scripting the real game in headless Chrome with scripts/scene.mjs, the test API in src/testkit.ts (window.__test) and the scenarios in scenarios/. Use when verifying a gameplay change, reproducing a bug the user describes, replaying coordinates or a "Copy this situation" snippet the user pasted, looking at a model, a dent or any visual change from above and at eye height (t.look's contact sheet), taking a screenshot of a place or from a camera angle, or adding a regression scenario. Not for frame times (use scripts/bench.mjs and the performance skill).
---

# Testing in the game

Don't write throwaway Playwright scripts, and don't test in the browser pane. The game
has a test API and a runner that keeps it loaded, so a check takes seconds, and one
command shows a change from every side.

## The fast path

1. The dev server must be up: `npm run dev` in your checkout (port 5191 in the main one;
   in a worktree its own port, which `node scripts/worktree-setup.mjs` prints and
   scene.mjs finds by itself; `curl -s localhost:<port> >/dev/null && echo up`).
2. Run commands. The first one starts this session's scene server in the background
   (the game loaded in headless Chrome, 10–40 s) and leaves it running; the next ones
   take a second or two. Pass the window and situation on that first command, since
   the server keeps them: `--size 1816x1117`, `--place`, `--time`, `--weather`,
   `--date` (`10-20` or a season), `--graphics`, `--extra "&tps"`. The game runs
   without being drawn, and only pictures (`shot`, `t.shot`, `t.look`, `t.film`) are
   drawn, once the tiles in view have loaded. `--draw` draws every frame, for what is
   only made while drawing (a frame time, the culling, a mirror); a scenario that needs
   that says `draws: true`. Keep `--graphics` at High (the default) for checks of how
   things behave: Lowest has a quarter of the crowd, half the traffic and less street
   detail, and scenarios about those fail there.
3. Anything longer than a line goes in through `--stdin`, not files patched between runs:

   ```bash
   node scripts/scene.mjs eval --stdin <<'EOF'
   await t.go('staromak');
   const c = t.car('hatch', { ahead: 8 });
   t.dent(c, c.spec.L / 2, 0.3, 9);
   return (await t.look(c, { name: 'dent' })).sheet;
   EOF
   ```

   `t` is `window.__test` (and `__drive` holds the game's raw objects). A bare
   expression is returned as it is; with `;` or `return`, it's a function body.
4. Look with `t.look` (below): one sheet, one Read. Show the user the sheets that matter.
5. If the check is worth repeating, make it a scenario (below) and run it:
   `node scripts/scene.mjs run <name>`; `run all` before committing gameplay changes.

Each edit to browser source reloads the game (yours and every other session's, in a
shared checkout), and a reload starts the world afresh. So put the setup (place, car,
dents) in each command rather than counting on the last one's. When other sessions are
saving files all the time ("Execution context was destroyed", or a command that waits
for a load it didn't cause), work in a git worktree of your own: a new session in a
worktree in the desktop app, or `git worktree add .claude/worktrees/<name> -b <branch>`
(see "Scenes in a busy checkout" in docs/handbook.md). The hook at session start sets it
up (`node scripts/worktree-setup.mjs` does it by hand): the main checkout's map data
and packages linked, not copied, and a dev server port of its own. Start `npm run dev`
there in the background; scene commands then play the game from that server, which
only your saves reload, and need no `--url`. Your commits go on the worktree's branch.

Staying in the shared checkout, run your own dev server without live reloading and
point the scene server at it:
`SOP_STILL=1 npx vite --host 127.0.0.1 --strictPort --port <port>` in the background, on
a port nobody uses (other sessions follow this recipe too: check with
`curl -s localhost:<port>` first, and avoid 5191–5199), then
`--url http://127.0.0.1:<port>/` on the first command. It shows your edits once you
`stop` the scene server and the next command starts it again. Stop that dev server when
you're done: on Windows, stopping the background task can leave `vite` itself listening,
so check the port and end that `node … vite.js` process too.

### Looking at a change: `t.look`

`await t.look(subject, opt)` takes the subject from several sides at once and saves one
labelled sheet (`$TMPDIR/scene/<name>.jpg`, its path in `.sheet`). The eight default
views, in four columns, are the two checks CLAUDE.md asks for and the angles that come up
most: `top` (straight down from the game's normal 100 m: does it read from above?),
`high` (a three-quarter view from above), `third` (third person as the game frames it:
the chase camera at rest behind a car, over the right shoulder on foot), `close` (a
close-up of the near part, a dented corner say), and `front-left`, `front-right`,
`rear-left`, `rear-right` at standing eye height (1.6 m: does it look real from the
street?). All but `top` are drawn as first person draws (life-size people, a 55° lens,
the sky). The camera is placed from the subject's position, heading and size, so there's
no heading arithmetic; it looks up at what stands above the eye (a lamp's head); and a
camera that would stand in a building comes in to just short of its wall (its label
says "nearer: a wall").

- Subject: a car (`t.car(…)`, `t.drive(…)`), a lamp post or pole (`t.post(r)`; taken as
  6 m tall, `size: { H: 9 }` for the tall ones on the squares), anything with `x, y` (and
  `h`, `spec`), a place name or `[lat, lon]` (with `heading` and `size` in the options),
  or nothing / `'me'` for you or your car.
- `views`: names (`top`, `high`, `third`, `close`, `front`, `left`, `rear`, `right` and the
  four corners) or `{ from, dist, eye, elev, top, at, chase, close, label }`: `from` in
  degrees round the subject from its front (90 = its left side), `dist` metres from the
  point looked at, `eye` height above the ground, `elev` degrees to look down from
  instead, `top` a height to look straight down from, `at: [forward, left, up]` the point
  looked at in metres from the subject's middle (`{ from: 20, dist: 1.8, at: [c.spec.L / 2, 0.5, 0] }`
  for a closer look at a front corner).
- `rows: { 'before': () => …, 'after': () => … }` shoots the same views after each setup,
  one row each: try a value in the page (`c.blows[0].depth = 0.6; c.dentVersion++`, a
  uniform, a constant exported as an object such as `DENT_SHAPE` via
  `await import('/src/car.ts')`) next to the current one, and edit the source once, with
  the value that won.
- `name`, `width` (each picture: 560 px in four columns, 640 in three), `columns`,
  `settle` (frames before each picture, 5), `keep` (leave the camera on the last view).
- It returns each view's camera too: `t.cam = r.views[2].cam` looks from it again,
  and `t.shot(name)` takes that one large.
- The world is paused while it shoots, so every picture shows the same moment.

### What not to spend time on

- The browser pane for testing: without `&go` it stops at the title screen, a script
  there times out after 45 s while the map loads, it slows down when hidden, and other
  sessions' saves reload it under you. Use it only to show the user something,
  opening a `?go&spot=…` link ("Copy this situation").
- Hand-made camera poses for a car or a person: `t.look`. Raw `t.cam` is for a
  place, or a pose `t.look` returned.
- Searching `src/testkit.ts` for names: the API is listed below. The ones most often
  looked for: `t.drive(type)` puts you in a new car at once and `t.enter(car)` in an
  existing one (`t.press()` is the E key, walking to the door first); a car's `x`, `y`
  are metres east and north, `h` its heading in radians (0 east, anticlockwise:
  `t.where().heading` gives compass degrees), `spec.L`, `spec.W`, `spec.H` its size.

### Scene servers

Each Claude Code session gets its own port (5300–5699, from its session id), so sessions
don't move each other's player. A server stops itself after 10 minutes without a command
(`--idle <minutes>` when it starts; 0 for never), when the session that started it ends,
or when its dev server stops answering. `node scripts/scene.mjs servers` lists those
running on the machine, `stop` stops this session's, and `stop --all` stops every one.
`--once` loads the game just for one command; `--fresh` does that too, for URL options
the running server didn't start with.

A command waits while another session runs a benchmark ("Waiting for the benchmark
from …" on stderr), and at most three sessions run scenes at once; the rest queue
(`scripts/game-lock.mjs`). Leave it waiting. Between commands a scene server's game
stands still (`t.rest()`; the next command wakes it), and under a benchmark. Other options: `--show` (a visible window), `--out`
(where screenshots go).

## The API (`src/testkit.ts`)

Units are the everyday ones: places as `[lat, lon]` or a name from `PLACES`, headings
in compass degrees (0 north, 90 east), speeds in km/h.

- `t.go(where, { heading })`: loads the tiles and puts you there on foot (or in your
  vehicle). `t.where()`: lat/lon, heading, street, mode.
- `t.onFoot()` prepares a scenario on foot through normal landing/exit actions and
  resets the camera to follow at its normal zoom. `t.run()` does this before every
  scenario. An airborne helicopter is staged on nearby clear ground and descends
  through `t.wait` controls; failure to land or disembark fails preparation.
- `t.time('21:30')`, `t.weather('rain' | … | 'auto')`, `t.season('autumn' | '10-20')` (the game's date), `t.set({ money, stars, health })`.
  `t.flock('pigeon' | 'gull')` puts a flock of birds over you (they fly on; shoot within a second or two).
  `t.pigeons(ahead = 8)` puts pigeons on the ground in front of you; they fly up when you or a moving car come near.
- `t.drive(type)`: gets out of whatever you're in and into a new car on clear ground
  ahead (`hatch`, `sedan`, `suv`, `van`, `taxi`, `police`, `pickup`, `truck`, `bus`,
  `moto`, `bike`…, the keys of `SPECS` in `src/car.ts`). `t.car(type, opt)`: just
  parks one. `t.exit()` gets you out.
  `t.carView(car)` reports actual player/camera distances, the production cleanup
  view radius and whether the car is out of sight. Use it to assert a placement
  premise: `t.car` can find a different clear spot than the requested `ahead` distance.
- `t.boats()`: loaded boats with kind, location, mooring status, safe bank coordinates
  and water/bank heights. `t.boardBoat()`: ordinary interaction from the current bank
  position, returning whether you boarded. `t.exit()` uses the same safe bank rule.
  `boat-boarding` checks all three waiting boats; `scripts/check-boat-access.mjs`
  checks rejected quays, walls and railings without a browser.
- `t.ferries()`: PID's ferries (line, sailing or not, the landing each lies at, the next
  one, each landing's spot on the bank). `t.boardFerry()` is E at a landing; `t.ticket()`
  says how the fare stands, `t.ticket(true)` buys one first. `t.roll = 0` makes the inspector sure to check
  you at the next ferry landing (1: never; null again afterwards), `t.inspection()` says how
  that stands, `t.payFine()` pays, and `t.frames()` lets the live game look once between
  waits (inspections and the HUD are looked at once a frame, not in `t.wait`). `t.cruiseToEnd(back)` puts a
  cruise boat on the fairway before the end of the stretch nearest you, `t.cruiseAt(where, dir)`
  at the point of the fairway nearest a place, `t.cruise()` says
  where it is, which way it goes and whether it's turning. Scenarios `ferry-ride`,
  `cruise-lock` and `cruise-weir`; offline, `scripts/check-river.mjs` and `scripts/check-river-boats.mjs`.
  With a dev server on another port pass `--url http://localhost:<port>/` to every
  command, `run` included: without it the command loads the game from port 5191.
- The metro and the trains on the inner ring (`src/metro.ts`): `t.metroRide(from, to)` is E
  at a `from` station's entrance (with a ticket) and picking `to`, returning the legs
  (`line`, `kind` metro or train, `from`, `to`, a `walk` before it or `then` after) and the
  minutes; the ride then plays in the live game. `t.metroState()` says how it stands
  (`phase`, `step`, `line`, `quiet`, `stars`, the `view` with its hole's radius `r`, each
  car's height `z` and whether it's `open` or seen in a tunnel, and the `ground` levels
  under the view); `t.metroSkip()` is E during it. `t.metroEntrances(name)` gives a
  station's signs, `t.metroTrackAt(ref, d)` the point `d` m along a line's track (with its
  heading and the track's length). Wait for `t.metroState().phase` to be null before the next ride: an
  arrival closes the screen. Scenario `train-ride` (over the Vltava, the Vinohrady tunnel,
  mixed trips, the police).
- `t.gun(on)`: players have no pistol; this hands it out (or takes it away) for the page,
  as the developer panel's Pistol box does for good. `t.shoot(at)` returns null without it.
- `t.watchCrashes()`: from now on, each crash the sound is told of (`src/impacts.ts`) as
  `{ kind, kmh, mine }`; `.stop()` when done. Scenario `crash-sound` (wall, lamp post,
  parked car). The sound itself is measured offline (sound-levels skill, `bangs.mjs`).
- `t.dent(car, along, left, levels)` crumples a car as a blow that far along and to the left of
  its middle would, square to its outline there (metres; a level pushes in `DENT_SHAPE.deep`,
  `src/car.ts`), and returns a copy of `car.blows`.
- `t.ignite(car)` sets a car on fire; `t.fire(car)`: whether it burns, is a wreck, still
  has flames, what the fire engine sent to it is doing (`go`, `work`, `leave`) and how
  many hoses are on it, whether its roof cannon sprays and how far away it is.
- `t.fireApproach(car, metres)` places a responding engine at a clear road endpoint that distance from a test fire. It returns false if no approach fits. The engine drives the remaining distance and uses its ordinary cannon and hose crew.
- `t.enter(car)` takes an existing car through the normal entry path, including theft.
  It, `t.drive` and `t.exit` are instant. `t.press()` is E as the player presses it:
  to the door, in (or out) through it, which takes a second or so of `t.wait`; with a
  driver at the wheel it plays the theft. `t.toDoor(car, n)` stands you by door n (1 the
  driver's, 2 the other front one), `t.wallBeside(car, n)` turns the ground beside door n into a
  wall (it returns the function that removes it), `t.fromDoor(car, n)` is how far you are from where you'd
  stand to use it. `t.arrested()` is how far an arrest has got
  (`door`, `out`, `hands`, `cuff`, `lead`, `seat`, `back`) or null. `t.bust()` arrests you
  on the spot (by the nearest officer on foot, if any), even inside a scenario;
  `await t.settled()` waits for the move to the cell to load. Scenario `arrest-car`.
  `t.busLines()` lists loaded PID identifiers/destinations; `t.busLine(car, ref)` assigns
  one of those lines to a test bus. `t.policeCar()` finds the nearest police vehicle;
  `t.policeLights(car)` reports whether its flashing lamps are active.
- `t.courier()`: the nearest delivery courier in traffic. `t.bags()`: the bag you carry and those
  lying about; `t.toBag()` stands you by one, `t.interact()` presses E on foot, `t.clearBags()`
  starts clean, `t.peopleNear(x, y, r)` lists the people round a spot (with how fast each walks).
- Bus stops (`src/stopWaiting.ts`): `t.busStops(r)` lists the stops near you (whether each sign
  is up), `t.busWaiting()` the people waiting at each stop near the view, `t.callBus()` sends a
  bus to the nearest stop, `t.busPassengers()` counts who got on and off. For tram stops and
  the funicular's stations, `t.stopWaiting('tram' | 'funicular')` and
  `t.busPassengers('tram' | 'funicular')`. The signs, and the
  people at them, come with frames drawn: loop `await t.frames()` after `t.go`.
  In a bus you drive, `t.pullUp()` puts it by the sign of the nearest stop near the view,
  standing, `t.busDoors()` is X (its doors), `t.busStand()` says whether they're open and
  which stop the bus stands by. Scenarios `bus-stop-waiting`, `bus-doors`, `tram-stop-waiting`, `funicular-waiting`.
- Tour groups (`src/tours.ts`): `t.tours()` lists them (`id`, `phase` talk or walk, the
  `sight` they're at, the `next` one, `size`, `spread` from the guide, `behind`: the furthest
  anyone is from their place, `group`: which way the group stands from the guide).
  `t.tour(name, then)` starts one at a sight in view and returns its id, `t.sights(r, from)`
  says how far each sight is from the paths (and, `from` a sight, the walk to it),
  `t.endTours()` ends them all, `t.toursEnded()` counts why tours ended. Scenario `tour-group`.
- Christmas markets (`src/marketCustomers.ts`, from 26 November to 6 January: `t.season('12-15')`):
  `t.markets()` lists those trading near the view (`stalls`, `spots`, the `sellers` standing
  inside the stalls, and the `people` at
  the counters, each with `at`: whether they've reached theirs). A market in the way of a
  footpath stops tours: after moving stalls (`TREES` in `src/christmasTree.ts`) run `tour-group`.
  Scenario `christmas-market`.
- Jobs (`src/missions.ts`): `t.job()` says what is on (`idle`, `offer`, `on`), the job, its
  step and objective, seconds left, pay, where it wants you, seconds out of the vehicle
  (`out`), the last outcome and the books (`done`, `failed`, `earned`, `rep`).
  `t.startJob(id)` starts one at once, `t.pressJ()` is the phone key, `t.offerJob(id)`
  puts an offer up, `t.autoJobs(on)` turns on the offers nobody asked for (off in test
  runs), `t.jobTime(s)` sets the seconds left, `t.toJob(back)` puts you and your vehicle
  at the job's place, `t.clearJobs()` starts the books again. `t.jobCar()` is the car a
  fire call set burning, `t.aimAtCar(car, back)` points your engine at it, `t.cannon(on)`
  holds the water cannon. `t.takeTram()` puts you in the cab of the nearest tram,
  `t.tram()` reports it, `t.tramDoors()` is X. `t.upgradeSave(old)` runs a saved game
  through the format's version steps.
- `t.push(kmh, heading?)`: sets your car going. `t.post(r)`: the nearest standing
  lamp or pole; `t.post(r, 18)`: the nearest your car has a clear 18 m run up to, with the car put there. `t.aimAt(post, back)`: puts your car `back` m before it, facing it,
  on a run clear of walls and other cars. `t.runway(heading)`: metres to the first wall.
  `t.post(r, runUp, beyond, 'signal')`: the same for a traffic light's pole (or pass a
  predicate for any post). `t.fence(r, kind)`: the nearest standing fence section
  (`'railing'`, `'fence'`, `'hedge'`, `'rail'`, `'chain'`), `t.knockFence(s, heading)`
  lays it down as a car going that way would.
- `t.wallRun(back = 12)`: puts your car on a clear approach to a broad wall and returns
  its heading and wall plane, or null. It checks the full car, nearby vehicles, tram
  circles, posts and fences. `wall-crash` coasts from 60 km/h, records actual wall
  impacts and keeps the final speed check below 15 km/h.
- `t.clearing(r = 18, search = 400)`: moves your car to the nearest open ground at least
  `r` m from walls, posts, fences, cars and trams (Old Town Square works with
  `t.clearing(18, 120)`), for sliding about; `handbrake-slide` uses it.
- `t.nav()`: the directions (`src/satnav.ts`): where they lead, whether the way reaches
  the spot or only the end of the loaded streets, its length, how far along you are and
  the turns. `t.navTo(lat, lon)` picks a spot as the map would, `t.navTo()` stops.
  Lane assist is `run: true` in `t.wait` controls. Standing, only a few hundred metres
  of streets are loaded; drive with real-time pauses between waits for the rest to
  stream in (scenario `satnav-route`).
- `t.route(from, to)`: the shortest way by car through the streets loaded now (those
  within some 700 m of you): `{ length, line }`, the line as `[lat, lon]` points, or null
  where the streets don't join up. `t.follow(line, kmh)` drives your car along such a
  line and reports `{ arrived, seconds, jump, strayed, kink, kinkAt }` (`jump`: the
  biggest change in the ground's height from one sixth of a second to the next; `kink`:
  how the car rides, the sharpest change of grade in the surface it drives on, its own
  level, over three samples a sixth of a second apart, in metres, and `kinkAt` where).
  `repy-bridge-ride` drives the D0 over its Řepy bridges with it. `t.countryside()`:
  whether the game was opened with `?countryside` (`--extra "&countryside"`); the
  scenarios `countryside-edge`, `-traffic`, `-taxi` and `-police` need it and skip
  themselves without.
- `t.heights(where)`: the heights at a place, `{ level: metres }` for the ground (0) and
  each bridge or tunnel level there, in the game's metres (above 180 m). What lies over a
  street: `drive-through` checks that nothing stands 3 m over Wilsonova's carriageways at
  Bulhar, where a slab did (a car drives under such a slab, so driving through doesn't
  show it).
- `t.builtMap()`: whether your current position is inside an available prebuilt tile
  and the exact map extent from `index.json`. Unlike `t.countryside()`, this checks
  your location and excludes generated countryside, including the outer part of a
  partial edge tile.
- `t.orderTaxi()` orders an app taxi on foot, `t.taxi()` says how it stands (`state`,
  `near`, `to`), `t.boardTaxi()` gets in, `t.taxiTo(n)` picks the n-th place of its list.
  `t.boardTram(seconds)` waits for a tram to stop near you and gets on it (scenario `takeover-button`).
  `t.takeTram()` takes over the nearest tram. `t.takeTram(minKmh)` selects one
  already moving at that speed on a clear stretch of loaded track and returns false
  if none qualifies. `t.tramRunClear()` checks the track ahead of the tram you drive.
- `t.navLine()` returns the polyline shown on the minimap, its cumulative
  distances and the player's progress along it. It returns null without a route.
  `t.probe()` also gives `traffic` and `people` (how many are about) and `place` (the
  last title shown for the part of town or the village).
- `t.wait(seconds, controls)`: runs the world in 1/60 s steps with
  `{ move, turn, run, brake, jump, aim }` held (the live loop pauses meanwhile). `aim`
  is the touch stick: `{ h, mag }`, a heading in the game's radians (0 east, anticlockwise).
- `t.thumb(seconds, heading, mag = 1)`: drives your car with the stick alone (the
  one-handed "Stick only" setting, `stickOnly` in `src/touch.ts`), the thumb held toward a
  compass heading. Scenario `stick-only`.
- `t.probe()`: position, speed, car type/damage/burning/broken lamps/braking/ram, money, stars, police cars,
  health, ticket, time, weather, date.
- `t.look(subject, { views, rows, name })`: a labelled sheet of the subject from above
  and from the street at once (see "Looking at a change" above). The free camera it uses
  takes `street: true` (drawn as first person draws) and `fov` besides the fields below.
- `t.camera({ at, height, tilt, heading, level })` looks from anywhere without moving you
  (tilt 0 = straight down, up to 75); `height` is metres above the terrain at the
  target. Both the eye and the look-at point follow that terrain. When comparing
  terrain changes, use an unaffected target and record the actual eye position and
  orientation: identical camera options alone do not establish an identical pose.
  The picture's top is north whatever the heading, so a tilted view facing east or west
  comes out on its side: pass `level: true` to keep the horizon level.
  `t.camera(null)` follows you again.
  `t.view(zoom)` zooms the ordinary camera.
- `t.aimAt(post, back)` checks walls, cars and the current tram collision circles
  for the whole car along its approach. A blocked approach is rejected instead of
  placing the car inside a tram. Moving traffic can still change after setup; this
  is fixture clearance, not a paused or disabled-traffic test.
- `t.shot(name)`: a screenshot (the car-name and district captions hidden).
- `t.film(name, seconds, controls, { fps, hud })`: footage as numbered screenshots
  (`name-0001.png` …), the world stepped evenly between them, the HUD hidden unless
  asked for. Start the server with `--size 1920x1080` for full-HD frames; ffmpeg or the
  trailer project (`trailer/`) turns them into video.
- `t.check(name, pass, detail)` records a result in a scenario.
- `t.paused`, `t.speed`, `t.unhurt`, `t.snapshot()`, `t.run(name)` are what the
  developer panel uses. Each scenario restores the previous `t.unhurt` setting on exit.

Missing something? Add it to `src/testkit.ts` (and the `Game` interface, wired in at
the end of `main()` in `src/main.ts`) rather than reaching into `__drive` from a
scenario, and mention it in this file.

## Scenarios

`scenarios/<name>.ts`, typechecked with the rest:

```ts
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'A car at 50 km/h knocks a lamp post over',
  async run(t) {
    await t.go('vodickova');
    t.time('14:00');
    t.weather('clear');
    await t.drive('hatch');
    const post = t.post(80);
    if (!t.check('a post nearby', !!post)) return;
    t.aimAt(post!, 18);
    t.push(50);
    await t.wait(2);
    t.check('the post is down', !!post!.down);
    await t.shot('lamp-knock');
  },
} satisfies Scenario;
```

Set the time and weather yourself: the server's page keeps whatever the last command
left. Check numbers with ranges and put the measured value in `detail`, so a failure
says how far off it was. A scenario with no checks counts as failed.

Each run begins on foot with the ordinary camera; each scenario must create or enter
the vehicle it needs. Helicopter preparation can advance the clock by up to 45
simulated seconds. Its staging teleport resets traffic, police actors, fires,
brigade and ambulance state. `police.reset()` retains wanted heat, but the normal
descent simulation can change it and other world state. Set all required time,
date, weather, wallet, health, wanted and actor state after preparation, inside the
scenario. Manual `t.go`,
`t.drive` and `t.exit` keep their existing gameplay constraints. This does not reset
the whole world or resolve ambulance/tow behavior. `vehicle-entry-order` runs
`heli-bridge` followed by `lamp-knock` and retains both complete assertion results.
Set an explicit heading in `t.go` when car placement depends on it: the car factory
searches ahead of the player. `wall-crash` starts from its original northwest heading, then `wallRun` finds a
clear approach instead of inheriting traffic or obstacles from earlier scenarios.

The same scenarios run in the developer panel (`` ` ``, Testing): "Run and watch" plays
one in real time, "Run all" lists which pass.

## What the user sends

- **Coordinates** like `50.08730, 14.42060` (latitude first, copied from the panel or
  its map): `t.go([50.0873, 14.4206])`, or `t.camera({ at: [...] })` to look without
  going.
- **"Copy this situation"**: a few lines starting with `await t.go(...)` (place,
  heading, time, weather, money, stars, car, camera). Paste it into `eval` as it is to
  get to the same state, then investigate or turn it into a scenario. It also gives how
  they were looking: the free camera (`t.camera`), first person (`t.eyes = { yaw, pitch }`)
  or the zoom (`t.view`), and a last comment line with the graphics setting, reflections,
  renderer and window size; replay those with `serve --size WxH --graphics <tier>` (and
  `--extra "&reflections=mirror"` when it says mirror).
- Google Maps / Mapy.cz links work in the panel's search; to use one here, take the
  numbers out (`parseSpot` in `src/dev.ts` shows the formats).

## Pitfalls met so far

- A car put down touching another stops dead in its first step (it's pushed apart).
  `t.aimAt` and `t.car` check for that; do the same if you place cars by hand.
- Crashing a car doesn't hurt the driver. Only shots, explosions, being thrown off a
  bike or motorbike and rolling over do (`hurt` in `src/main.ts`), so don't test for
  health after an ordinary crash. A car's `roll` (`src/rollover.ts`) says whether it is
  rolling or lying on its side or roof; scenario `rollover`.
- Tiles near where you go are loaded by `t.go` / `t.camera({ at })`; far from you,
  traffic and people aren't spawned, so the free camera shows empty streets away from
  the player.
- Parked cars are drawn only within the normal camera's view radius of the free camera's
  target. A top-down `t.camera({ height: 363 })` of a street shows no cars until you
  `t.view(4)` first (`t.view(1)` afterwards); counting `tile.cars` doesn't need it.
- Where a bridge crosses a quay or a street, a spot is both on the deck and under it. `t.go` to
  walkable ground puts you on the ground; to water or anything else not walkable, on the deck
  (`boat-boarding` goes to a boat's place on the water first, then to its bank below).
- Import game modules through `t`, not by URL: after an edit Vite serves a file under a
  versioned URL, and importing it again gives a second, empty copy (that's how
  `posts` once looked empty).
- Headless Chrome here is fine for behaviour and screenshots, not for timing (see the
  performance skill and `scripts/bench.mjs`).
