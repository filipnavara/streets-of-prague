---
read_when:
  - Making the countryside reach past central Bohemia, or the whole Czech Republic playable
  - Working on ?at=, ?countryside, the countryside file or LIMIT in src/countrysideTiles.ts
  - Moving the world's origin (reloading centred on the player, or shifting the world in place)
---

# The whole Czech Republic: plan

Written 7 December 2026, before any of it is built. Today players can drive out of Prague
into central Bohemia (`?countryside`, on play and beta), and the developer tools can open
a world centred anywhere on the planet (`?at=lat,lon`), but only through the dev server.
This plan sets out how to let players drive anywhere in the country, in stages that each
ship on their own.

## Where it stops today

- **The map file.** The countryside is read from `central-bohemia.pmtiles` (283 MB on
  R2, 13.4–15.6° E, 49.5–50.65° N: Kladno, Beroun, Příbram, Kolín, Mladá Boleslav).
  Past that there is nothing to read, except Protomaps' daily planet build, which only
  the dev server reaches (`?countryside=live`). Their builds aren't meant for a game's
  players, so that can't ship.
- **The 150 km limit** (`LIMIT` in `src/countrysideTiles.ts`). The GPU's 32-bit
  coordinates hold a few centimetres up to 150 km from the world's origin. The rest of
  the game's own numbers are JavaScript doubles and would be fine much further out, but
  the tile meshes are built in world metres (`tileWorker.ts` adds the tile's corner to
  every vertex), so they lose precision with the GPU. Ostrava is about 280 km from
  Prague, Cheb about 150 km.
- **`?at=` worlds** (centred away from Prague) read the live planet build, don't save the
  game, and have no trams, lamps or other data files.

## Stage 1: a map file of the country

- Cut the country out of a Protomaps planet build with the go-pmtiles CLI
  (`pmtiles extract … --region=<border>.geojson --maxzoom=15`), using the border buffered
  by about 20 km, so the towns on the border and the roads over it carry on. A dry run
  first gives the size: the central Bohemia file works out to about 14 KB per km², so
  expect about 1.1 GB cut to the border and under 2 GB with the buffer.
- Put it on R2 under its own dated name outside the map versions
  (`countryside/czechia-<date>.pmtiles`), and point `VITE_COUNTRYSIDE_URL` at it in both
  deploy scripts. `scripts/upload-data.sh` copies `countryside/**` into every map
  version today, which is fine at 283 MB but not at 2 GB.
- Keep the build command in a script, so the file can be cut again when OSM has moved on.
- Check the credits name OpenStreetMap and Protomaps for the countryside.
- Check on the Pixel 5 that opening the bigger file doesn't slow the first countryside
  tiles (PMTiles reads by range, so it shouldn't).

At the end of stage 1 nothing changes for players except that the countryside reaches
the full 150 km from Prague (Plzeň, Hradec Králové, Pardubice, Liberec, České
Budějovice) instead of stopping at central Bohemia's edge.

## Stage 2: reload centred on the player

When the player gets far enough from the world's centre, the game saves itself, reopens
the page centred where the player is and puts them back. Most players will never see it:
by road it's well over an hour from Prague, and even a helicopter takes about half an hour.

**Two kinds of world.**
- The *Prague world*: the built map plus the countryside around it, centred on the map.
- An *away world*: `?at=lat,lon`, countryside only, centred on a point.

**When to reload.** At 120 km from the centre (a margin under `LIMIT` larger than the
distance tiles load ahead). The new world is the Prague world if the player is within
about 100 km of Prague's map, otherwise an away world centred on the player. The gap
between 100 and 120 km keeps a player on that line from bouncing between the two.
`src/dev.ts` already chooses between the two (`reopen`, `REACH`), so the rule should live
in one place both use.

**What it takes.**
1. `?at=` reads the country file in production; the live planet build stays for the dev
   server and places outside the country.
2. Away worlds save the game. Saves already store latitude and longitude, not game
   metres; they also need the world's centre (save format v3), so Continue reopens the
   right world, and `listSaves`/`readSave` need to see games saved in any world, not only
   `AREA`'s.
3. After a reload made this way, skip the start screen and continue straight away, with a
   loading screen that says where you're going (“Driving on to Brno…”).
4. Carry over what the save doesn't: a mission under way, a police chase, a passenger.
   What can't be carried over is dropped and the player is told. Traffic and people
   start again, which out there is hardly noticed.
5. The helicopter. `settled()` doesn't save while you're flying, so either the save
   learns to hold a helicopter in the air, or the reload waits until you've landed (the
   limit is far enough out that waiting is possible).
6. Copy for the loading screen and for anything dropped, in English and Czech.
7. A scenario (scripts/scene.mjs) that teleports the player past 120 km, follows the
   reload and checks where they came back, in what, and with what.

## Stage 3: shift the world in place

The same move without the reload: when the player is far enough out, everything moves by
the same amount in one frame and the player is back near zero, as Kerbal Space Program
does. No loading screen, and traffic, people and missions carry on.

**What it takes.**
1. Tiles built around their own corner. Tile and countryside vertices are in world metres
   today; they need to be tile-local, with the tile's group placed at the corner. That's
   needed anyway for the shift to help precision, and costs nothing per frame.
2. One `shiftOrigin(dx, dy)` that every system with world positions answers: cars,
   people, police, missions' places, collision grids, the occlusion culler, sound
   sources, instanced meshes (about 96 places call `setMatrixAt`), lamps, weather, the
   shadow camera and the camera. The 32-bit arrays are where a missed one hides; one that
   is missed shows up as a car falling through the road.
3. A dev option that shifts the world every few seconds, and a scenario comparing every
   position in latitude and longitude before and after a shift.
4. Keep stage 2's reload as the fallback (for changing between the Prague world and away
   worlds, and for anything that can't be shifted yet).

## Later, probably not: camera-relative rendering

Microsoft Flight Simulator, Unreal 5's Large World Coordinates and Cesium keep positions
in 64-bit and send the GPU only offsets from the camera, worked out on the CPU every
frame. It's the most general answer, but three.js assumes one fixed origin, and for a
game at street level, stage 3 gives the same result for much less work. Worth reopening
only if something fast (a jet) has to cross the country without a stop.

## Open questions

- How players get there: driving out from `?countryside`, or a choice of town on the
  start screen. The town list could come from the map file itself; the dev tools' search
  uses Nominatim, whose usage policy doesn't allow a public game's traffic.
- Whether `?countryside` becomes the default once the country file is out.
- Phone cost of far countryside worlds: none of it has been measured on a phone.
