---
read_when:
  - Starting work on railway or tram tracks that dip, wave or break
  - Deciding how a bridge, a tunnel or its portal gets its heights
  - Adding a rule to pipeline/structures.py for one place
  - Changing check-rails.mjs or check-bridge-decks.mjs
---

# Tracks, bridges and tunnels: what four places say about the rules

Written 9 December 2026 on the map built 7 December (pipeline d3390f39, dense, survey
scan, TIN, step lines). Four places that each got several one-place fixes and are still
wrong were measured again, and the measures were then run over the city:

| Place | Where |
|---|---|
| Michle, rail yard and bridges | 50.056158, 14.478144 |
| Balabenka, bridges | 50.104214, 14.480625 |
| Davídkova and Liberecká | 50.117919, 14.469005 |
| Hlubočepy | 50.041301, 14.404261 |

This is research. No rule was changed. It extends [the road plan](road-plan.md) to
tracks and structures; the plan's step 2 ("decide the levels where two meet") is the
same problem seen from the road.

## The checks pass these places

Within 500 m of each place, the three offline checks report little:

| | check-rails | check-bridge-decks | check-road-flatness |
|---|---|---|---|
| Michle | no railway break or join; 4 tram breaks, worst 1.1 m | no join over 1 m | worst bump 1.6 m |
| Balabenka | 1 railway join (1.1 m), 4 tram breaks | footway joins to 4.3 m, car streets fine | worst bump 1.2 m |
| Davídkova | nothing | nothing over 1 m | worst bump 0.6 m |
| Hlubočepy | 3 tram joins, two of 23 m at a tile seam | 2 joins over 1 m | worst bump 1.6 m |

No street here has a bump of tens of metres in this build. If players still see one,
it is on a map built otherwise (the public map is built without the LiDAR rules).

The checks pass because of what they measure. `check-rails` counts a jump between two
samples a metre apart beyond a 5 % grade: a tram track that falls 6 m in 18 m is a
33 % ramp, and each metre of it is a "break" of 0.3 m, under the limit. No check asks
whether a track is as flat as a track is, whether two tracks side by side are level
with each other, or whether a deck is above the ground and a tunnel under it.

## Three measures that find them

Scratch scripts, kept in `docs/evidence/profile-research/` (not committed). They lay
every track as `check-rails` does and add:

- **Grade over 20 m**: over 3 % for the railway, 9 % for trams.
- **Wave**: a sample's height against the straight line through the samples 12 m
  either side; over 0.15 m for the railway, 0.25 m for trams.
- **Beside**: the height against the nearest other track 1.2–7 m to the side (not one
  more than 3 m off, which is a line on another level); over 0.3 m.

And for every bridge and tunnel level, per tile, on a 2 m grid: the clearance under a
deck (deck minus ground) and the cover over a tunnel's floor (ground minus floor).

| City, 7 December map | Railway (813 km) | Trams (366 km) |
|---|---|---|
| Steeper than the limit over 20 m | 32.8 km (4.0 %) | 1.2 km (0.3 %) |
| Wavier than the limit | 92.8 km (11.4 %) | 6.0 km (1.7 %) |
| Off the track beside it | 54.6 km (6.7 %) | 8.3 km (2.3 %) |

| City | Pieces (level × tile) | What is wrong |
|---|---|---|
| Bridges | 1,779 | 93 have deck more than 1 m under the ground somewhere; 19 % of deck area has under 0.5 m of clearance |
| Tunnels | 476 | 45 have floor above the ground somewhere; 3.3 % of tunnel area has under 2.5 m of cover |

Low clearance near a deck's ends is right (a deck lands on its abutment), so the 19 %
is an upper bound, not a count of faults. A deck under the ground and a tunnel's floor
over it are always faults.

## What is wrong at the four places, and why

Each cause below was checked against OpenStreetMap's tags at the spot.

| Place | What the game has | Cause |
|---|---|---|
| Michle, Chodovská at 50.05488, 14.47229 | Both tram tracks fall 6 m and climb back within 20 m; the street beside them has a 1.6 m dip | The Botič runs under the street in a culvert (`tunnel=culvert`, layer −1). Nothing is tagged a bridge, so the tracks lie on the ground, and the ground has the stream's bed |
| Balabenka, Zenklova at 50.10679, 14.47254 | Tram tracks fall 5 m | The same: the Rokytka in a tunnel under the street |
| Michle, by Jižní spojka at 50.05236, 14.47925 | Tram tracks wave 4 m, the busway leans 80 % | A `man_made=bridge` outline covers the tracks, but the tram's own way has no bridge tag. The tracks are laid on the ground under the outline |
| Balabenka, Krejcárek tram bridge at 50.09818, 14.47401 | A 2.5 m hump over 15 m on the deck | Two bridge ways and an outline: pieces of one level with different heights |
| Balabenka, Spojovací at 50.10404, 14.48191 | Deck 4–5 m under the ground, street leaning 58 % | Bridge ways, a way on the ground and an outline within 5 m of each other at an end. The ground beside the deck is the other carriageway's |
| Libeň, railway at 50.10426, 14.48052 | Both mouths of a 100 m railway tunnel are torn open (see "Tunnel mouths" below) | A real tunnel through the embankment of the line above, with a bridge straight off each mouth. The face over each mouth takes its foot and its top from the terrain, and the abutments' terraces cut through the bore |
| Hlubočepy, Modřanská at 50.03955, 14.40939 | A footway tunnel with 1.0–2.9 m of cover | The floor comes from the ground at the mouths, not from the street above |
| Hlubočepy, Barrandov tram bridge at 50.03655, 14.39839 | `check-rails` reports a 23 m join at a tile seam | A 3-sample scrap of track at the tile's edge is laid on the ground under the deck. Not looked at in the game: it may be the check alone |
| All four, railway | 7–15 % of track metres wavier than 0.15 m; tracks 0.4–0.7 m off the track beside them in Michle's yard | The track takes the lattice's height under it, one point at a time |

Three things repeat:

1. **A way's height is read off the ground, and the ground is a mix.** The terrain has
   the stream bed, the cutting, the other carriageway. A track on it inherits all of
   them. Only the railway over a dip is carried at its own grade (`carriedRails`), and
   only where the dip passes a test.
2. **Tags decide what is a structure.** A culvert under a street makes no bridge, and
   a track inside a bridge's outline stays on the ground. Each of these has been met with a rule for its place.
3. **Each way is solved near its own structure.** Nothing says "these two ways cross
   and one must clear the other", or "these tracks run side by side".

## Tunnel mouths: Libeň, Blanka, Žižkov

The same fault three times, each met its own way:

| Mouth | What was wrong | What was done |
|---|---|---|
| Blanka by Trojský most | The terrain model's ramp from road to hill ran over the mouth; the lanes climbed it | A wall across the way where the ground starts to rise (`FACE_RISE` in `dtm_heights.py`), found by walking the terrain along the way |
| Žižkovský tunel, Thámova | Thámova's paving covered the mouth; the railway's embankment is 11 m over it | The same face, made as wide as the street, its terrace moved to the road's side, and a modelled portal (`assets/zizkov-portal`) |
| Libeň railway tunnel | Both mouths torn open | A zone of its own for a railway's mouth (`MOUTH_COVER`), see "What was built" below |

Libeň, on the 7 December map. The tunnel's floor is level at 106.0–106.2 m; the line
above runs on an embankment at 112.7 m; each mouth is the end of a bridge. Looked at
in the game from track level, both mouths are a hole with slabs of the hill hanging
over it, strips of wall at odd angles, and the street beyond showing through.

At the south mouth the tile has this within 14 m:

- The face's line runs across the track with its foot at 99.6–106.0 m. The low end is
  the street under the bridge: the face was found by walking the terrain along the
  way, and before this mouth the terrain along the way is 6.5 m under the track.
- Its top is a terrace at 108.4 m, the abutment's bench. That is 2.4 m over the floor,
  so it cuts through the bore. The hill only reaches 112 m some 20 m further in.
- Three more terraces meet there (105.7 m, the track beside; 109 m and 110–112 m, the
  embankment's walls), each cut along its own line by the retaining-wall rules.

So three rules each did what they do, on the same 15 m of ground, and none knows a
tunnel comes out there. The build does know the case: it reports "4 portals on the
deck" among the railway tunnels' 47.

What the three share, and what a rule for mouths needs:

- **Where the mouth is** comes from the profile and the hill, not from the terrain
  along the way. Walking out from inside along the tunnel's profile, the mouth is
  where the hill clear of the mouth (to the sides, and further in) no longer covers a
  clear height and a roof. The terrain in front of a mouth may be a street 6 m down
  (Libeň), a ramp (Blanka) or paving over the hole (Žižkov).
- **The face** is one upright wall across the way at the mouth, square to the track.
  Its foot is the floor. Its top is the hill's height behind it, never less than the
  bore's crown. It is as wide as the bore plus what the hill needs either side, and
  its opening is the bore's shape.
- **The ground behind the face**, over the bore, is the hill's surface carried forward
  to the face from where it is clear of the mouth. The LiDAR and the survey there
  have the portal's own face and wing walls as slopes and ledges.
- **The zone is the tunnel's.** From a few metres outside the mouth to where the cover
  is whole, and a bore's width either side, no retaining wall, terrace, step line or
  street rule cuts the ground. Walls the survey has there are the portal's own.
- **In front**, the track's formation is at the profile: a deck where the map has one,
  else a cutting with walls along it where the ground beside stands over the track.
- **A custom model** replaces the face where a portal is worth one (Žižkov). The zone
  and the ground behind it are the same either way, so the model only has to fit the
  opening.

### What was built (9 December)

The part of this that a railway's mouths need, tried on Libeň in a window build
(`window.py praha 50.10426 14.48052 --survey-scan`):

- **The zone** (`mouth_zone` in `dtm_heights.py`): the bore's strip from the face in to
  where the ground along the way reaches its highest within 30 m, a metre wider than
  the bore either side. Its lattice points stand at that height at least, no other
  wall's rule moves them, and it is part of the face's terrace. Mouths within 2 m of
  each other share one terrace. At Libeň the ground over the bores went from 108.4 m
  to 112.6–113.1 m at both ends (35 lattice points).
- **A mouth on a bridge** (`deck_end`, set in `rail_tunnels.extend`): where the track
  out of a portal is on a railway bridge within a few metres, the face stands at OSM's
  portal. No face is looked for along the terrain in front, which is the street under
  the bridge.
- **The opening over an abutment** (`doorSill` in `src/ground.ts`): the game opened a
  wall over a tunnel only where the tunnel's floor was at the wall's foot. Libeň's south
  face has the street at its foot, 6.5 m under the track, so it was a blank wall across
  both tracks. For a railway tunnel the wall is now drawn under the floor (the abutment)
  and over the opening (the lintel).
- **The ground over a bore isn't an embankment** (`BORE_OVER` in `structures.py`): with
  the hill restored over the north mouth, the bridge 5 m beyond it read that hill as
  its embankment and its deck's end rose 0.6 m. A deck's end no longer reads ground
  within 3 m of a railway tunnel's way.

In the game both south bores now open in one wall over the bridge, and the north mouths
keep their portals with the hill whole behind them. `check-rails` and
`check-bridge-decks` give the same figures round Libeň before and after.

Three other railway mouths, old code against new in window builds and in the game:
Chuchelský tunel's south mouth, Vítkov's east mouths and the Vinohrady tunnels' at
Nusle. 26–263 lattice points move in the mouth's tile at each, the railway's figures
in `check-rails` are the same, and each looks the same or a little better (twin bores
in one wall, fewer slits beside a face). They were ragged before and still are: the
cutting's sides in front of them are the terrain model's ramps, which this doesn't touch.

Not done: the mouth's place still comes from OSM's portal or the terrain in front, not
from the profile and the hill; road and foot tunnels are untouched (Blanka's and
Žižkov's rules are as they were); the face's top is the highest ground along the way,
not the hill clear of the mouth to its sides. The city hasn't been rebuilt with it.

### The formation is graded (10 December)

`pipeline/rail_grade.py`, after the survey's rules and before the bridges: each track
between two junctions gets a smooth line through what the ground says along it (fitted
to the absolute error, so a pit or a hump is an outlier), and the lattice within 3 m of
the track takes that height, less and less out to 6 m. The corners of every cell a
track runs through are the formation's whatever they had: the track in front of Libeň's
west bore runs in a cutting one lattice column wide, and rode 1 m up its side. Tracks
side by side share a height only when their lines are within 0.6 m; a ramp beside the
main line keeps its own. Left alone: stretches whose ground is more than 1.2 m off the
line (carried there), bridges, tunnels' own tracks, car streets, water, terraces and
the ground over a bore. `--no-rail-grade` builds without it.

Windows built with and without it (lattice alone, 250–300 m round each place):

| | wave over 0.15 m | grade over 3 % | beside-track over 0.3 m |
|---|---|---|---|
| Libeň | 9.2 → 1.6 % | 1.0 → 0.9 % | 4.9 → 3.2 % |
| Michle yard | 5.9 → 1.4 % | 14.1 → 13.6 % | 2.9 → 2.7 % |
| Hlubočepy | 11.0 → 1.7 % | 15.6 → 13.5 % | 6.1 → 5.0 % |
| Hlavní nádraží | 6.7 → 0.5 % | 2.8 → 2.2 % | 3.1 → 1.4 % |

Breaks and joins in `check-rails` and `check-bridge-decks` are the same at all four
(Libeň: none; "off its deck" 4 → 1 m). The grade figures at Michle and Hlubočepy are
the carried stretches and seams, which this doesn't touch.

Still wrong round Libeň: two waves of 0.7–0.8 m north of Na Žertvách (50.10641,14.47994
and 50.10705,14.47971), where tracks 2–3 m apart in height run side by side closer than
the lattice can hold; the cutting's ragged sides at the mouths; the low fascia band left
at some deck ends. The city hasn't been rebuilt with either rule.

### Libeň's mouths against the aerial photograph (10 December)

The photograph of the north mouths shows a trench with vertical walls: two tracks wide
at its north end, the east track into its bore at a jog in the east wall, the west
track on 19 m more to its own. The mouths were in the right places (the longer bore
carried out 20 m from OSM's portal); four things round them weren't:

- The mesh had pits in the hill over both bores. The lattice's ground over a mouth is
  dtm_heights' (the LiDAR has the cutting running on under OSM's portal), and
  `tin_tiles.py` took the LiDAR there. A mouth's terrace is listed with `cover` and its
  mesh keeps the lattice's ground.
- The strip over a bore stood at the highest ground in 30 m, not at the hill it comes
  out of: the shorter bore runs 20 m under a bank 2 m lower than the embankment, and a
  wall 1.5 m high stood along it. It is the first ground 3 m up that stays level for
  6 m (`MOUTH_FLAT`), and the plain ground a lattice step beside the strip, within
  2.5 m of its height, takes it (`MOUTH_BESIDE`).
- The longer bore stopped 8 m short of its bridge over Na Žertvách, the next line's
  abutment over the track between. A tunnel carried out to within 10 m of a deck its
  track stays on runs to the deck (`rail_tunnels.DECK_JOIN`).
- The trench's sides were the terrain model's ramps. Along each side of the open track
  out of a mouth, 3 m from its middle, a wall stands for as long as the ground 4 m
  further out is 2.5 m or more over the track, to the first bridge, and not on the side
  of another track or of a mouth's own strip (`dtm_heights._rail_cuttings`).

At six other tunnels (Chuchle, Vinohrady, Vítkov east and west, Holešovice, Malešice),
windows with and without these: breaks, joins and bridges the same or fewer (Vítkov
west: track breaks over 0.5 m 7 → 3, wave over 0.15 m 2.1 → 0.9 %), cutting walls found
at five. What was still wrong there after that, and why:

- A mound in the trench beside the longer bore, its hill's edge a slope: the bore comes
  out 4.5 m from the shorter one's track, its strip and face reached over that track,
  and lattice points on the track's floor were in its terrace. A mouth's ground keeps
  2.2 m off the middle of a track that runs out of another mouth (`RAIL_CLEAR`), on
  along the track the map cuts where its bridge starts.
- A ramp in the corner between the shorter bore's face and the cutting's wall: the wall
  began at OSM's portal, the face 2 m inside it. The wall begins at the face.
- A pit 5 m deep with a wall round it on the hill between the two strips, and cracks
  along their sides: beside a strip the mesh took the LiDAR again, and a sliver of plain
  ground in the corner between the strips read the trench's floor across the terrace.
  The mesh keeps the lattice's unpaved ground within 6 m of a mouth's terrace
  (`tin_tiles.COVER_NEAR`), and mouths' terraces that join are closed a lattice step
  wide where the terrain model has the hill (not at Vítkov's west mouths, where that
  filled the cutting and stepped the track 0.7 m).
- A wall 1.5 m high along the shorter bore's strip up on its bank: `MOUTH_FLAT` never
  found the bank, which stands at the face already. It is looked for from the track's
  height, and the strip stands at the bank's highest.
- The strips are ballast where the hill beside them is grass: that is the map's own
  green (the technical map's), and the aerial photograph has gravel over the bores too.

- The shorter bore's mouth was cut: half its opening had wall across it, at a slant.
  Three causes, each a rule of its own. Joining the two mouths' terraces rounded the
  corner where the cutting meets the face, by nearly the cutting's half width (square
  corners now, `dtm_heights._joined`). The wall's foot along the face was smoothed
  round the corner with the hill beside it, both plain ground on the low side, so the
  face's first metres had their foot 1–3 m over the track and no opening
  (`step_lines.CLIFF`: nothing is smoothed across a 2 m jump with steady ground either
  side). And the mesh gave the outline between the hill and the cutting wall's strip,
  which is no wall, the surface's height at its points, the cutting's floor among the
  samples at its end: the hill's corner hung 3 m down into the cutting
  (`tin_tiles.own_ground`: the samples on the outline's own sides only).

The six other tunnels again, with and without: breaks, joins and bridges the same.
Left at Libeň: a crease a few decimetres deep along the shorter bore's strip, and the
hill over its mouth tilts from the bank up to the embankment across the face.

### The city rebuilt: three more rules (10 December)

The first city build with the formation and the mouths' rules had 102 railway breaks
over 0.5 m where the build of 7 December had 75. Three causes, none of them a place's:

- **A pit where four outlines meet.** At a corner where outlines join, the piece of an
  outline between two labels' changes can be one point long, read with the sides across
  the corner: a breakline 0.25 m long with heights from the wrong side, and the mesh a
  pit 1.1 m deep under the track (tile 98_65: 227.64 m, 228.77 m without it). The hill's
  own samples at an outline (`own_ground`) had made it show. `tin.runs` makes no run of
  a single point that shares neither side with the one before it.
- **The formation stopped dead.** Where a track's ground goes more than 1.2 m off its
  line the formation ended, and where the ground had been sloping that left a step of
  up to 1.2 m across the track. It eases back to the ground as it was over 20 m
  (`rail_grade.eased`), not towards a pit under 4 m long or a bridge. On the lattice
  alone, new places 49 → 16.
- **A terrace across the tracks.** A wall's strip drawn over the line stands at the
  wall's top, 1.3 m over the rails either side (Běchovice, 50.0841, 14.5852: 233.8 m,
  the LiDAR 232.5). A terrace a track crosses within 40 m, with the track's own ground
  at both ends, takes the line under the track (`rail_grade.crossed`); a longer one, or
  one the track ends on, is a platform or a wall along the line and stays.

The city rebuilt, railway against the build of 7 December:

| | 7 December | first build | pit and easing | and the terrace |
|---|---|---|---|---|
| breaks over 0.5 m | 75 | 102 | 91 | 80 |
| over 1 m | | | 21 | 18 |
| joins over 0.5 m | 79 | | 79 | 74 |
| off its deck | 89 m | | 72 m | 70 m |

Tram tracks 106 → 102 breaks, 31 → 27 joins, the same in every build since the first.
Bridges: the same four named ones over the limits (Štefánikův's join 2.69 → 3.15 m,
not looked at). The terrace rule took 13 breaks away and made one (50.05516, 14.46133,
0.73 m). Of the 80, 46 are at places that had none on 7 December and 43 of that day's
are gone: the formation moves where a break falls as well as how many there are.

### Three blemishes at Libeň's west mouth (10 December)

- **Ballast twice, then none.** The map's tunnel starts in front of the wall across its
  mouth (2 m and more), and the game laid its track on the tunnel's floor from there.
  For the first metres that bed stood 5 cm over the ground's own track and hid its
  sleepers and rails; for the last 1.5 m before the face nothing showed, the tunnel's
  track being under the ground's slope up the face (the ground is drawn as depth over
  what is under it). A tunnel's track is now the tunnel's from the face in, and the
  ground's in front of it, where the ground is within 0.5 m of the floor
  (`underCover` in `src/ground.ts`, and the same in `check-rails`). Not where the
  ground in front is lower (a mouth onto a bridge) or higher (a slope the floor runs
  under): counted as open up to 2 m over the floor, the city had 10 new joins of 1–1.9 m.
  `scripts/test-rail-mouths.mjs`.
- **Grass in the cutting's corner.** The map's green on the hill reaches a little past
  the wall's line and lay on the cutting's floor. In front of a face the floor is
  ballast, up to 3 m either side of the track and 1.5 m on past its end (a face isn't
  square to its track), as far as the ground stays at the track's height
  (`floorRows`). A plain strip 6 m wide lay on the hill beside the Vítkov tunnels'
  north mouth, where the face is skew and the cutting narrower.
- **A crease in the hill behind the face.** The face is wider than the bore, and behind
  it beside the bore's strip a lattice point kept the terrain model's slope, 209.3 m
  under a bank at 210.4 m: a wall up to the next track's formation. Every point of a
  mouth's terrace stands at the mouth's height at least (`dtm_heights._stand`).

The city rebuilt with all three: the railway's 80 breaks and 74 joins over 0.5 m and
the trams' 102 and 27 as before, no new place in either list, 36 tiles' meshes refitted;
the same four named bridges over the limits. A tunnel's door, lining and bore still go
by the map's track: only the drawn track is cut at the face.

Other mouths then showed what Libeň's doesn't (the sheets of Hlavní nádraží, Karlín and
Balabenka):

- **A skew face.** The ground's track run to the face at its middle lay with a corner
  of its bed on the pavement over Hlavní nádraží's tunnels (layers are cut along the
  terrain's steps and each side takes its own height). Beside an open piece the
  track's triangles off the floor are dropped (`onFloor`).
- **A floor in the open.** Where the map's tunnel is longer than the hill, its floor
  lies in front of the face too (16 m at Karlín's portal, 13 m at Balabenka), over the
  ground's track wherever the mesh doesn't hide it: a gravel pad with no track, the
  tunnel's own having been cut at the face. The tunnel's track is laid from where its
  floor starts, over the ground's and in step with its sleepers, so whichever shows,
  the track runs on. At Libeň the floor in front of the face is under the mesh and the
  ground's track is the one seen.
- **No cutting.** The ballast floor only out to a wall: where the ground runs on level
  past 3 m it stays as the map has it (a gravel pad on Karlín's lawn otherwise).

### Rail ribbons (10 December)

On the branch that joins this work with the road and tram ribbons, `tin_tiles.py
--rail-ribbons` (a trial, `pipeline/rail_ribbons.py`) gives the railway's tracks on the
ground their beds the way the car streets get their carriageways:

- The network round a tile: the map's tracks, merged across tiles and cut where they meet,
  less their stretches on decks and in tunnels. A track is on a level only where it runs
  along one of the tile's `bridgeTracks`, not where it crosses one: north of Vysočany's
  tunnels the main line runs over both bores at 23°, and cut where they pass under it,
  its ends were pinned 7 m down to the tunnels' floor (a bed cut 6 m into the embankment).
- One sparse solve for all the pieces: the LiDAR's ground at a station every metre, a
  reading counting for less by the square of how far off the line it is; the line's
  curvature penalised; pieces that meet at a switch at one height; a piece's end at a
  deck or a tunnel on that level's height, with no reading taken for the last 12 m
  before it (a third of a short piece), where the LiDAR has the street under the deck or
  the hill over the mouth.
- On the surface, the tram ribbons' way of laying a bed (`tram_ribbons.apply`, 1.6 m
  either side, the ground beside it out to 4 m), over the tile and its 20 m margin, then
  cut back to the tile. A flat pad and the ground over a tunnel's mouth are held, and
  their outlines keep their heights: the LiDAR has no face at a mouth, and the face
  beside the next track's bed was levelled as the lattice's own bulge, a hole in the wall
  over Libeň's west mouth.

On a window of 25 tiles round Libeň's tunnels (50.1030, 14.4825; `window.py --survey-scan`,
then `tin_tiles.py --tiles` with and without the flag), 32.8 km of railway:

| | without | with |
| --- | --- | --- |
| breaks over 0.5 m | 2 | 0 |
| breaks over 0.2 m | 5 | 0 |
| joins over 0.2 m | 3 | 2 |

The main line north of the tunnels sagged at its bridge's end and now runs level onto
the deck; the mouths look as they did. Not yet together with `--road-ribbons` and
`--tram-ribbons` (a level crossing is the street's: the carriageway is held). The
lattice's formation (`rail_grade.py`) still runs before it.

On the city (11 December, 762.8 km of railway; "before" is the last build without the
road and tram ribbons' branch):

| over 0.5 m | before | ribbons | and the meshes' heights beyond a tile's edge |
| --- | --- | --- | --- |
| breaks | 80 | 30 | 20 |
| joins | 74 | 96 | 67 |
| of them a seam, carried one side | 16 | 28 | 8 |
| of them a seam on the ground | 18 | 14 | 4 |

The ribbons alone made the seams worse. The game carries a track over a dip, a tile at a
time, and reads the railway beyond the tile's edge from the map (`railReach`), which had
the lattice's heights there; the tile next door lays its track on its mesh. By Výstaviště
(50.10335, 14.42627) the lattice has a point 6 m up beside the track: the tile it is in
had the bed's level ground, and its neighbour read the spike and carried its track 5.7 m
up to the seam. Now `tin_tiles.py` keeps what each mesh has along its tile's tracks
(`.cache/tin/<map>/rail-heights/`), and the assembly gives the railway beyond an edge
those heights where the tile there has a mesh (`rail_reach.laid`). So the order is
`layers.py`, `tin_tiles.py`, `layers.py` again: the second assembly changes only
`railReach`, and no mesh goes stale by it.

Six more rules took the joins from 67 to 22 and the breaks from 20 to 17, none of them
the ribbons' own:

- **A yard's bridge runs the way its tracks do** (`structures._deck_axis`). The road and
  tram ribbons' map layer gives a track tagged as on a bridge a deck where OSM has no
  outline (`osm_area.track_decks`), the beds of tracks side by side joined. Over a street
  under a yard that outline is wider than long (Hostivice, 50.0849, 14.2551: five tracks,
  12 m of bridge by 25): its ends were looked for across the tracks, none was found, and
  the deck took the street's height, 3.8 m under every track at both ends. Its axis is
  now the direction of the tracks tagged as on a bridge that cross its long side, where
  their beds cover half of it or more (one tagged track crossing another bridge's long
  outline doesn't). 16 joins at two places gone.
- **Tracks join only where one ends on another** (`rail_reach.joined`). The railway's
  lines were unioned, which cuts two tracks wherever they cross in plan, one passing
  under the other's bridge too. Under Branický most's approach (50.0384, 14.3964) the
  lower track has a small bridge of its own at the crossing, and from that junction that
  isn't there it was settled onto the viaduct's level, 17 m up.
- **A track is on a deck's stretch only if it stays on it** (`rail_reach.RailReach.deck`,
  `STAYS`). By Vršovice (50.0525, 14.4647) a flyover crosses the yard's tracks at 22
  degrees, inside the angle that counts as running along it, and the tracks beyond the
  next tile's edge were read as running onto its deck: that tile carried them 8 m up to
  the seam. 11 joins gone.

- **A railway deck's end over a dip takes the embankment past it** (`structures.past_dip`).
  The map's outline of a bridge often stops short of the real one. By Holešovice's
  station (50.0993, 14.4401) the yard's bridge over the street is drawn 23 m long; the
  bare earth stays at the street's 187 m for 12 m past its south end and 56 m past its
  north one, under the station; the tracks either side stand on embankments at 193.7 m,
  and the deck lay 6 m under them. Where the track by the outline's end would be carried
  more than 1.2 m over the ground (the game's grade and reach: `carriedRails`), the end
  takes the ground where the track comes down onto it, within 100 m. Railways only.
  489 tiles' terrain changed; joins 48 → 31, breaks 22 → 17, nothing new over 0.5 m,
  and the road bridges' figures are the same to the line.

- **An untagged track beside a bridge's tagged one is under it** (`structures.OnLevels.rails`,
  `TAGGED_ON`). By Libeň (50.0923, 14.4650) the tracks on the ground (LiDAR and the
  surface model: 201 m) run under the viaduct within a metre of its own track for 95 m,
  and were laid on its deck 12 m up. OSM tags the viaduct's tracks as on a bridge and
  these not; the tag was dropped before the railway was put on its levels, and now
  reaches that step (`rail_reach.RailReach.bridged`). An untagged track with no tagged
  one within 12 m stays where it was: 49 tiles have such track on a deck, mostly low
  bridges OSM draws as an outline alone. Track laid off its deck 78 → 41 m.
- **A deck's own track is the same line as the deck's** (`src/ground.ts` `endsOn`,
  `staysOn`; `rail_reach` `STAYS_BY`). Near it and within 26 degrees of it was enough:
  where Libeň's low tracks cross under the viaduct's at 13 and at 7 degrees, the game
  took four metres of each off the ground as the deck's and carried the track either
  side up to it, and the reach beyond the tile's edge did the same. A piece of track is
  a deck's where both its ends lie on the deck's track (0.1 m), and a track's end runs
  onto a deck where it is by its track (0.25 m) 3 m on and 3 m back, or the deck's
  track ends there.

`check-rails.mjs` paired any two ends within 0.6 m: two tracks that far apart where they
cross a tile's edge, one on the ground and one carried, were three joins by Libeň. An
end that meets another exactly is no longer paired with a third.

Of the 22 left, 13 are carried track meeting a deck. At 50.1304, 14.2584 (15.8 m) the
join is older than this branch. On the map's northern rim, past IPR's terrain model, the
made-up ground falls 12 % towards the decks (50.1639, 14.3995): 10 joins and 5 breaks in
three tiles, with nothing to fix them against. One 3.7 m join by Branický most (50.0377,
14.3986) came with the yard's rule. Not looked into.

Not a join, and wrong: under Branický most's approach (50.0388, 14.3958) the lower
track's own small bridge is on the viaduct's level, 16 m over the track (LiDAR and the
surface model have it at 210.5 m throughout; the two outlines overlap and make one
piece of level 2 in the terrain). The track either side is carried up to it, so the
check sees no step and the game has a hump. The terrain's levels would have to keep
the two apart.

### A road bridge drawn short of a ramp (11 December)

Spojovací's flyover over Čuprova (50.1042, 14.4817): the southbound deck ran down 6 m
over its last 60 m to a node on the ground at 199 m, while the northbound one stayed at
205 m. The map draws both about 15 m short of the south abutment. `abutment` lifts such
an end where the ground on along the street steps up (1 m within 2 m, in 8 m); the
northbound end has that step, the southbound one has no surveyed wall, and the terrain
model makes its abutment a ramp, 199.2 m to 205.4 m in 14 m.

`abutment_ramp` (`structures.py`): for a car street's bridge, ground rising 2.5 m
within 10 m in the 24 m past the end is the abutment, the end takes the height where it
levels off (under 8 %), and the street's metres in between come up as a pad, as with a
step. Only where IPR's deck over the bridge's end is within 1.5 m of that height.

Without IPR's deck the rule fired at 15 ends in the city. Five small bridges on streets
that climb some 30 % out of a stream's valley stood 2 to 7 m over their streets
(Motoristická 50.0783, 14.3869; Podmoráň; Jižní spojka at 50.0524, 14.4796; two service
roads), and three got better (the Pražský okruh at Řepy's 6 m join, Na Cikánce 2.2 m).
IPR has no deck at any of those ends, so with it the rule fires at Spojovací alone and
the three stay as they were: confirming them needs another source.

City, against the build before the rule: Spojovací's join 0.35 → 0.05 m, joins over 1 m
on all bridges 119 → 118, the named bridges as before; railway joins 22 → 22, breaks
17 → 18 (0.51 m at 50.0772, 14.2278 on the western rim, not looked at).

### A deck with two heights along its edges (11 December)

Libeň's viaduct (50.0923, 14.4650) had walls in a zigzag along both edges of its deck.
Its outline is smooth; the deck had two heights on the lattice. Inside IPR's footprint
it was on IPR's faces, 213.3 m (the surface scan has 213.5 m), and at the lattice's points
just past the footprint, which a level's heights reach `PAD` beyond, on the line between
its track ends, 211.1 m. The game reads the deck's edge between those points, so both
edges sagged 2 m in the lattice's staircase. Main's pipeline has the same deck with 211.9
and 213.2 m; the ends' rules of this branch made the gap larger.

`own_profile` now carries a deck on from IPR's faces where IPR has none: the middle
offset of the faces from the ends' line, in every 8 m along the deck (`FACE_BIN`). On
Libeň's tiles the edges and the east end are within 0.1 m of the scan.

Only where IPR has the bridge itself (faces over most of the outline, `ipr_has`). The
first city build, without that, moved two decks off the scans they had matched: a railway
bridge at Hostivař (50.0615, 14.5165), where IPR's faces over half of it are 2.2 m under
the track, went down to them, and a tram bridge at Modřany (50.0021, 14.4071), with faces
up to 2.8 m over its tracks along a third, went up. Four railway joins of 2.1 m and four
tram joins up to 3 m. Those faces are in both decks without the rule too, where IPR has
them: not looked at.

City, against the build before: railway breaks 18, joins 22; tram joins 33; bridges 300
joins over 0.5 m, 118 over 1 m: all as they were. Tram breaks 99 → 94, which this build
shares with main's commits since the last one, not told apart. One place is worse:
Branický most's deck is 0.45 m higher past IPR's footprint (IPR's faces are 0.44 m over
the ends' line all along it), and the join of the carried track with it at 50.0377,
14.3986, 3.7 m before, is 4.2 m. That join is the hump under Branický most, still open.

## The experiment: a track as one smooth line

If a track is a smooth line, how often does the ground have to move to meet it?

For every stretch of track of 40 m or more, a line was fitted to the heights the game
lays today: least absolute deviation, so a pit is an outlier and not a target, with a
penalty on bending strong enough for a railway's or a tramway's vertical curves
(`fit.py`). No other data was used.

| City | Wavier than the limit, before → after | Steeper, before → after | Ground more than 0.5 m off the line |
|---|---|---|---|
| Railway, 771 km fitted | 92.6 km → 0.6 km | 31.6 km → 21.1 km | 3.4 km, in 666 runs, worst 5.6 m |
| Trams, 332 km fitted | 5.6 km → 0.5 km | 1.1 km → 0.2 km | 1.4 km, in 250 runs, worst 6.3 m |

At the four places the runs are the faults in the table above and little else: at
Michle 13 tram runs (116 m) and 2 railway runs (7 m) in 39 km of track.

So for 99.6 % of track the ground is already within 0.5 m of a smooth line, and the
waves are lattice noise the line removes. The rest is about 900 runs in the city. Each
is a place where something has to be decided: a culvert, a deck, a cutting, a fill.
That is a list short enough to classify by rule and to review.

The fit has limits. It ran per tile stretch, not per line from junction to junction,
so a fault at a tile's edge is cut in two. It used the game's heights, not the LiDAR.
The railway's 21 km still steeper than 3 % were not looked at: some are real (Pražský
Semmering), some are a line laid across two levels. And nobody has seen it in the game.

## Rules this points to

In order of what they rest on. None is built.

1. **The profile comes first, the ground follows.** Every railway line, tram track
   and car street gets one vertical profile from junction to junction: a robust smooth
   fit to all the heights along it, within its class's limits on grade and bending.
   The ground across its width then takes the profile, and feathers into the terrain
   outside it. Today it is the other way round. The road plan's step 4 says the same
   for streets; the road profile pilots did it for single streets as overlays.
2. **Every place the ground leaves the profile is classified, by what is there.** A
   run where the ground is more than about 0.5 m off the profile is one of:
   - under it, with water in a culvert or tunnel crossing: fill over a culvert, no
     bridge (Chodovská, Zenklova);
   - under it, inside a mapped bridge or its outline: on the deck, whatever the way's
     own tags say (the tram by Jižní spojka);
   - under it, with another way crossing below: a bridge the map doesn't have;
   - over it: a cutting, with walls where the slope is steeper than the terrain holds,
     or a tunnel when the cover is more than a clear height and a roof;
   - none of these: reported by the build and left as the terrain has it.
3. **A crossing is a constraint.** Two ways that cross without a shared node are apart
   by a clear height (about 2.5 m over a footway, 4.5 m over a street, 6 m over a
   railway). Layers say which is on top; the profiles say the heights; the solve keeps
   the gap.
4. **A mouth belongs to its tunnel.** See "Tunnel mouths" below: the mouth's place,
   its face and the ground round it come from the tunnel's profile and the hill clear
   of the mouth, and no other rule works inside that zone. An underpass's floor comes
   from the street above (street minus clear height minus slab), so a short underpass
   can't end up with a metre of cover (Modřanská).
5. **A deck is one surface and is never under the ground.** Its height comes from the
   profiles of the ways on it. Where the terrain is above a deck, the terrain is wrong
   there (the other carriageway, an abutment) and goes down, or the piece isn't a
   bridge.
6. **Tracks side by side are level with each other.** Tracks within a few metres at
   nearly one height are solved as a group and share a cross-level, unless a wall or a
   mapped level separates them. A yard is a plane, not 30 lines.
7. **A way is laid whole.** Which level a stretch is on is decided for the way, not
   for each tile's scrap of it.

## Checks to add first

The rules can't be judged without these, and they are cheap:

- `check-rails`: grade over 20 m, wave over 12 m and the height against the track
  beside it, with `--against`, as in the scratch script.
- `check-bridge-decks`: per structure, deck area under the ground and tunnel area with
  floor above the ground or under 2.5 m of cover, leaving out a deck's last metres.
- A list of the runs where the ground is more than 0.5 m off a track's fitted line,
  each with what crosses there. It is the worklist for rule 2.
- The four places in `scripts/road-places.json`, so every report lists them.

## Not known

- How many of the city's 412 portal faces look like Libeň's. Only Libeň's two mouths
  were looked at in the game for this note. The 45 tunnel pieces with floor above the
  ground are where to look first.
- The same fit for car streets. The flatness check already measures their waves; the
  count of runs where the ground must move was not made for them.
- How rule 1 meets the steps in the ground (walls, terraces) and the TIN. The pilots'
  trouble was beside banks and under decks.
