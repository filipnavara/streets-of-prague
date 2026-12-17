---
read_when: Changing the traffic signs, the direction plates and boards, their posts or faces, the lanes' painted arrows, or pipeline/build_traffic_signs.py.
---

# Traffic signs and lane arrows

OpenStreetMap maps almost no traffic signs in Prague: a few hundred `traffic_sign`
points, mostly city limits. It does record the rules the signs announce, and the Czech
rules put each sign in a known place. So the signs are inferred from the rules
(`pipeline/build_traffic_signs.py` → `traffic-signs.json`, about 75,000 signs in
`praha`). No public inventory of the city's real signs turned up (TSK keeps one), so
none of this is a survey of where the posts actually stand.

## What the rules give

The pipeline reads the car streets, the tagged nodes and the turn restrictions from
the OSM extract. A junction is where three or more ends of public streets meet (a
service road's mouth is not one; nor is it a junction in the traffic rules). Every sign
stands on the right of the traffic it is for, 0.8 m beyond half the street's width,
facing that traffic.

| Signs | From | Where |
|---|---|---|
| One way, no entry | `oneway` on town streets (secondary to living street), 15 m or longer | Where it starts from a junction, for those turning in; where it ends at one, for those who would turn in against it |
| Give way, stop | `highway=give_way|stop` with `direction`, else towards the nearer junction | At the mapped node |
| Give way (inferred) | Junctions without mapped give-way or stop and no lights within 30 m, where a road of tertiary class or above runs through | On each lesser street 4 m before the junction, not on living streets (leaving one, drivers give way by the rules alone) |
| Give way and roundabout | `junction=roundabout` | On each street into it |
| Main road | Junctions whose side streets give way | On the through road leaving the junction, at most one per 40 m for the same traffic |
| Crossing | `highway=crossing` marked (`uncontrolled`, `marked`, `zebra`), not with lights | On each side, 1 m before it |
| Lit crossing | IPR's technical map: its powered traffic signs (`dopravní značka`, code 605270), which record a position only | A crossing sign within 6 m of one becomes a lit box |
| Speed bump | `traffic_calming` bump, hump, table, cushion | At it, for the traffic coming up |
| Zone 20/30/40, living street, pedestrian zone, and their ends | `maxspeed:type`, `zone:maxspeed`, `source:maxspeed`; `highway=living_street|pedestrian` | Where a street of the zone meets a car street outside it: the zone's sign for those going in, its end for those coming out |
| Speed limit, and its end | `maxspeed` other than the town's 50, outside zones | A prohibition holds only to the next junction, so after every junction, and where the limit starts between junctions; an end sign where it goes back to 50 between junctions |
| Weight, height, no lorries, no motor vehicles, "mimo dopravní obsluhy" plate | `maxweight` (to 60 t), `maxheight`, `hgv`, `motor_vehicle`/`access`; the plate for `destination` or `delivery` | Like the speed limits |
| No left/right turn; ahead, left or right only | Turn restriction relations (not no-U-turn: most are for the routing of dual carriageways) | On the street coming up to the junction, 12 m before it, if it is 14 m long or more |

The same sign for the same traffic within 3 m is kept once. The file also lists, for the
streets into each junction, OSM's `turn:lanes` (`:forward`/`:backward` on two-way
streets) and the junction's position.

## In the game

`src/map/signs.ts` puts up a tile's signs in the land worker; `src/signs.ts` loads the
file (with the lamp survey's three-second deadline), draws the faces and makes the mesh.
A sign the pipeline put on the game's carriageway moves out past the kerb, one out in
the pavement moves in to 0.5 m from the kerb. Where a house front stands at the kerb, the
sign hangs on the wall from two arms, its edge to the wall (in the old town's lanes). The
worker finds that wall on the map's footprint, to a centimetre, but the houses drawn are
IPR's survey, whose fronts can stand a metre in front of or behind it: once a tile's houses
are built, a ray at the arms' height finds the drawn front within 1.4 m and the sign moves
onto it (`mountOnWalls` in `src/signs.ts`, from each sign's `mounts`; the direction plates
too). The arms reach 6 cm on into the wall.
Signs for the same traffic within 1.2 m of each other share a 60 mm galvanised post,
two to a post besides plates: the more important on top (priority, then prohibitions
and zones, then orders, then information), each plate under the sign it came with. The
lowest sign's bottom is 2.1 m above the pavement. Free-standing posts are solid in the
collision grid.

The faces are drawn on a canvas in the Czech designs (vyhláška 294/2015, checked against
the sign drawings on Wikimedia Commons), one cell per sign in the file, including each
speed, weight and height value, with decimal commas: the red ring 80 mm of a 700 mm disc
with a thin white rim, give way's 100 mm border and round corners, the white line inside
the edge of the blue signs, B 11's red bar between the car and the motorcycle, B 16's
height over a small "m", and the zone signs as white plates with "ZÓNA" (or "PĚŠÍ ZÓNA")
over the sign, their ends greyed and struck through; the living street is the wide blue
sign. The lettering is the nearest common narrow sans to the DIN-like Czech one (no font
is bundled). Each face is
planar-mapped onto its own outline (disc, triangle, octagon, diamond, square,
rectangle) with a grey back and a folded rim. A whole tile's signs are one draw. The lit
crossing boxes show the sign both ways and glow after dark (`lightSigns`, with the lit
windows' night value). The signs are drawn in the street views only: from above they are
too small to read. `&nosigns` leaves them out.

## Paid parking

Prague's paid-parking zones are signed from TSK's sections (the same data the parked
cars and the kerb lines use: `parkingSigns` in `src/parking.ts`), not from the file. Where
a section starts along a kerbside row, and every 70 m along it, a post on the traffic's
right carries IP 12 and an E 13 plate under it, as they stand in the city:

- blue (`RES`, residents): P, a car and "RÉSERVÉ"; the plate "PO–PÁ 08–20 h S PLATNÝM
  PARKOVACÍM OPRÁVNĚNÍM" over a blue band with the area;
- purple (`MIX`): P, a car and the parking meter; "NEBO S PLATNÝM…", a purple band;
- orange (`VIS`, visitors): the meter sign; "PO–PÁ 08–20 h MAX. 2 h", an orange band.

The area comes from the section's code: P5-1403 is in area 51; districts whose sections are
numbered 0xxx (or 9xxx) give the district alone. The hours are the common ones, not each
area's own (some are signed round the clock). The signs are added to the atlas as tiles
load, in cells kept free for them (`SPARE_CELLS`, `signIndex`), so no tile's mapping moves.
The left side of a one-way street gets none (its sign would face away), nor does the kerb
within 5 m of a zebra. `&noparkingsigns` leaves them out.

## Direction signs

OSM names where a street leads in `destination` on the street itself, after the junction
(`destination:forward`/`:backward` on a two-way street; a plain `destination` there is
taken as the forward one), with `destination:ref`, `destination:symbol` and
`destination:colour`. About 1,300 ways have it in Prague, nearly all main roads and their
slip roads: the old town's lanes have none. For the traffic coming up to each junction
(`direction_signs`), every street on from it that is named is a branch, with its turn from
the way the traffic comes. A branch that only crosses to another junction within 40 m
(across a dual carriageway) takes the name of the street straight on from there, and a
link that short gets no signs of its own. Where no branch is named, the street coming up
may name its lanes (`destination:lanes` with `turn:lanes`). U-turns are left out.

- **Arrow plates**, 6 m before the junction on a post: one per branch, straight on first,
  then left to right, two places to a plate and at most two plates a branch. Within 30° of
  straight on the plate is square with an up arrow; otherwise it points left or right. The
  road numbers stand on the first plate in badges (red for motorways and one- or two-digit
  roads, green for E roads, white otherwise), and the airport has its symbol. Blue for
  places further out, white where every place is one of the city's parts (`districts.json`)
  or "centrum", green to the motorway, as `destination:colour` says where it is mapped. On
  the wall where there is no pavement, like the other signs.
- **Boards**, 70 m before the junction on trunk, primary and secondary roads with two
  branches or more: blue (green when every branch is), 2.6 m wide on two posts, with the
  junction drawn as a stem and a line out to each branch's head, its places beside it on
  a panel of its own colour. Only where the board's whole width is clear of houses.

- **Gantries** over the carriageway, in place of the board, on motorway and trunk
  carriageways with two lanes or more coming up to the junction (two where OSM gives none)
  and primary ones with three. A panel hangs over each run of lanes going the same way.
  The lanes come from `destination:lanes` (with `destination:ref:lanes` and
  `destination:symbol:lanes`) where the street coming up has it. Otherwise the named
  branches are shared out over `turn:lanes`: a turn over the lanes turning that way (the
  outermost lane where the lanes don't say), straight on over the rest. One panel is
  enough over lanes turning off, where only the exit is named; none for the lanes
  straight on alone. The gantry stands at the nearest `man_made=gantry` OSM maps over the
  street within 300 m (only a few dozen of OSM's 131 are over roads), else 110 m before the
  junction, following the street back through the ways it runs on into. It needs 35 m.
  In the game (`gantry` in `src/map/directions.ts`):
  - The carriageway's edges are found on the game's own road out from the street's line,
    and the lanes shared out evenly between them.
  - Each panel hangs over its lanes, narrowed where they are narrower than 3.3 m, its
    bottom 5.3 m up, with an arrow over each lane: down for straight on, up and out for
    a lane turning off.
  - A truss of two chords and zigzag braces spans the road between two posts on concrete
    footings, a metre past each edge. Where only the right-hand lanes have a panel, it is
    an arm from a post on the right.
  - About 50 in the city.

About 830 junction approaches get plates and 75 a board. Each tile draws its signs' faces
on a canvas of its own (`directionLayout` packs them; `src/signs.ts` draws them in a
narrow sans, narrowed to fit), one draw per tile with a material of its own.

## Lane arrows

The arrows painted in the lanes before a junction come from `turn:lanes`
(`turnArrows` in `src/laneArrows.ts`). Where the street seen from above has other arrows
than OSM says, `pipeline/osm_fixes.json` corrects the way's tags for the game alone: each
fix names the tags it replaces, what showed otherwise and when, and holds only while OSM
still has those tags (the build names a fix it leaves out, to be looked at again). They are in the lanes `roadPaint` divides the
carriageway into: on a one-way street between the kerb less its parking and the left
kerb, on a two-way street on the right of the line between the directions (off the
middle where OSM counts more lanes one way than the other). Where OSM gives the junction more lanes than
the street's lane lines show and they would be narrower than 2.5 m, the street has
widened for a turning lane, so they spread over the surveyed asphalt up to the kerb or a
parking bay (3 m a lane at most), but never past a painted edge line.

Each arrow is 5 m long. A turn bends out of the shaft in a curve and ends in a head
pointing the way of the turn: sideways for left and right, at 40° for a slight turn.
With "through" too, the bend leaves the shaft partway up and stays closer to it, at
two thirds of the size, as the arrows on Ječná have it. The whole symbol keeps 0.3 m
clear of its lane's lines; in a narrow lane the bend and its head are drawn smaller, and
a lane under 1.4 m gets none.

The first arrow is 6 m short of where the junction's widest street begins, a second
25 m further back if the street is long enough. A zebra in the way pushes them back
behind it. With more than one lane, solid lines part the lanes from 10 m before the
nearer arrows up to the zebra or the junction, even where the street's own lines are
dashed or missing. A street too short for them (a link between dual carriageways) has none,
nor do setts, bridges and tunnels.

At traffic lights a stop line (V5, 0.5 m wide) runs across the lanes into the junction
where the cars stop for red: `signals.json`'s stop distance for that street
(`pipeline/build_signals.py`), the same place `src/signals.ts` stops them. It runs from
the line between the directions (the far kerb on a one-way street) to 0.35 m short of the
near kerb, ends at the edge of a tram bed beside the lanes, and keeps 1 m off a zebra.
A street with no light of its own stops 3 m short of the kerb of the street it crosses,
on its own side, reached along it at the angle the two meet: the kerbs the survey has
for that street (`kerbs.py`), the narrower of its pieces either side of the junction.
Before, it was half the crossing street's width from OSM's lanes, which leaves out the
parking along it: Křížová northbound stopped 10 m past its lights. Where that, or a
zebra with lights at the start of the street's last piece, puts the stop within 2 m of
that piece's start or past it (a short piece after a node that only splits the street,
Ječná at I. P. Pavlova: the line 16 m out, before the zebra, on a 13 m piece), the stop
moves to the piece before, as for a light standing there (246 streets in Prague). The
lines between the lanes then end at the stop line up to the junction itself, past the
short piece (`onTo` in `src/laneArrows.ts`). Such moved stops come within reach of more
of OSM's cyclists' boxes (V Botanice and Karlovo náměstí westbound, as the aerial has
them).
Where there is one, the arrows stand at least 1.5 m behind it and the solid lines between
the lanes end at it, and so do the street's own lines between its lanes (`cutOut` in
`src/streetPaint.ts`; the line between the directions and the edge lines run on).
Where the tram runs down the middle of a two-way street on a bed of its own and OSM
draws one line for both directions over it (Vinohradská at Legerova), each direction's
lanes, arrows and stop line lie between the bed and where the asphalt ends on that side,
no further than its surveyed kerb (`besideBeds` in
`src/laneMiddle.ts`), not round the line between the directions, which put a lane on the
tracks and drew the line between the lanes askew across them. The traffic keeps to the
right one of those lanes, as painted (`bedStreets`, measured once per street from the
survey round its tile, like the carriageway).

Where OSM maps a cyclists' box (V19, a `cycleway=asl` node on the street, its `direction`
the traffic it is for), `build_traffic_signs.py` lists it under `boxes` in
`traffic-signs.json`, and `build_signals.py` gives it to the street into a junction with
lights whose stop it lies within 12 m of, going its way: the cars stop 4 m further back
(the street's `boxes` entry in `signals.json`), unless that would put them off the
street's own stretch. Where the box is mapped more than 5 m further on than that, it lies
where it is mapped and the cars stop behind it, still short of a crossing and clear of
the streets crossing at the junction (8 streets in Prague, Vinohradská before Legerova
among them). The stop line moves back with them; ahead of it each lane is red
with a white bicycle, up to a thin front line where the cyclists stop, and the lines
between the lanes run on through the box to that line. About 1 550 boxes are mapped in
Prague; some 740 of them fit a street with lights.
`node scripts/check-lane-arrows.mjs` checks the fit, the zebras and the stop lines.

Where a two-way street parts into its two one-way carriageways short of the junction
(Vinohradská, 30 m before Legerova), the place it parts is no junction: a light on the
carriageway beyond it, or on the island on that carriageway's left, belongs to the
junction it runs into, and the cars stop there (`split` and `ahead` in
`build_signals.py`). Before, the stop line stood where the street parts, 20 m short of the
real one by the zebra. A one-way street with no lane count in OSM but `turn:lanes` has as
many lanes as that names (`lanes_each_way` in `build_traffic_signs.py`; that link has two,
each with its own box), for its paint and its traffic alike, its lanes laid from its right
kerb (counted before the street is measured). OSM draws that link askew to its kerbs, from
the middle of the street where it parts over to the kerb; a one-way street up to 40 m
long takes the straight trend of its measured middle right to its ends (`trend` in
`src/laneMiddle.ts`), which aren't measured, rather than levelling off there, so its lanes
run along the kerb. Its `turn:lanes` give it arrows, and the
solid line between them, though it ends at a node that only joins it to the next way, 10 m
short of the junction: `traffic-signs.json` lists such an end of a one-way way with lights
within 25 m of it, flagged, and the game paints it only where its cars have a stop line.

The other junction markings are inferred at tile load time (`src/junctionPaint.ts`).
On a two-lane main street with a clear continuation, the centre line becomes solid
for 10 m on each approach, with short dashes across the side street. Both approaches
must fit the drawn road and clear the zebra crossings and tram tracks. At a one-way
fork the two existing inner edge lines bound the diagonal hatching. It stops at a
kerb or a conflicting road and needs room for at least three strokes. These rules
leave complex junctions to the ordinary lane paint. They don't infer permitted turns.

## Checks

`node scripts/check-traffic-signs.mjs` covers placement against the kerb and walls,
posts, order, plates, the geometry, reading the file, the paid-parking signs and wall signs moving onto the drawn wall. The pipeline's inference is
`pipeline/test_traffic_signs.py` (one-way, priority, crossings, lit crossings, zones,
speed limits after junctions, limits with plates, turn bans, lane arrows and direction
signs, gantries), and the check script covers the direction plates' faces, canvas and
posts, and the gantries' posts and clearance.

## Not done

No no-stopping signs (OSM barely records them), no roadworks.

To do: the paid-parking signs' details are the same everywhere, where the real ones depend
on the place. The area ("OBLAST 51") is inferred from the section code, and districts with
one area may be signed differently (Praha 1's own numbering is unchecked). The hours
(PO–PÁ 08–20 h) and the visitors' limit (MAX. 2 h) vary by district and zone, and some
areas are signed round the clock: they want a table per district (or per section) from
TSK or the districts. And there is no section number plate (P5-1403) under them: each would
need a cell of its own, or a per-tile canvas like the direction plates'. A gantry's place
is inferred where OSM maps none, and only exits OSM names get one, so long stretches of
the main roads have none. The zone tagging in OSM has gaps, so a zone sign can stand inside a zone
where one street is untagged, and a speed limit of 30 may be signed on a street that is
really part of a zone.
