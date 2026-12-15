---
read_when:
  - Changing cycle symbols, lane dividers, painted tapers or clearances at crossings
  - Updating OSM paint data in traffic-signs.json
---

# Road markings

The game lays paint on the current street surface in the ground worker. There is
no photographic layer at runtime. The [reconstruction pilot](road-marking-reconstruction.md)
records the separate orthophoto experiment. [Traffic signs](traffic-signs.md)
covers the turn arrows.

## Map inputs

From `pipeline/`, run `uv run --with osmium build_traffic_signs.py praha` to
refresh the signs and paint from the local extract. Reload the game. Terrain,
street graphs and elevation meshes are unchanged. The full map build runs
this step. Beta deployment uploads the existing map, so refresh the signs
before deploying if the map predates this layer.

The optional `paint` array in `traffic-signs.json` contains one row per tagged
way. Each row holds the ordered node IDs, a nullable boolean for
`lane_markings`, and the right and left cycling treatment in way order
(`lane`, `advisory`, `shared` or null). A two-way way where OSM counts the lanes
each way (`lanes:forward`, `lanes:backward`) adds a fifth item, `[along, against]`.
Both endpoints of the routing edge must
belong to one unambiguous way. The reader swaps sides for a reversed edge.
Older files still draw procedural markings. They lack the cycle symbols and
explicit divider overrides. A simplified edge spanning several ways may lose
its tags. Separate paths and contraflow layouts need their own geometry.

## Layout

- A lane count describes space for traffic. Many residential roads tagged
  with two lanes have no painted line. Without an explicit marking tag, omit
  the two-way residential divider at 30 km/h or below, below 6 m driving
  width or with mapped kerb parking. Keep it where cycle or turn data needs
  it. Living streets generally have no centre line.
- Where both mapped crossing ends agree with the surveyed kerbs, the zebra
  can extend across a flared junction mouth. Outer stripes shorten at curved
  kerbs. An open side street without a matching kerb retains the width limit.
- A two-way street with more lanes one way than the other (Lípová before Ječná:
  one lane south, two north) shares its width evenly between all its lanes.
  The line between the two directions moves off the middle and is solid where
  there are three lanes; the lanes going the same way get a dashed line. The
  traffic keeps to the outermost lane on its side by the same split
  (`lanesEachWay` and `divide` in `src/laneMiddle.ts`). Without a count each
  way, each direction takes half the lanes as before.
- The ground pass in `src/streetPaint.ts` cuts the actual paint around zebra
  bars and tram beds. It preserves dash phase through interruptions and adds
  solid ends where there is room. At a split into opposing carriageways,
  short diverging guides require a surveyed median with asphalt on both sides.
- A parallel parking strip ending before a zebra can acquire a tapered white
  outline and diagonal hatching. The wedge must fit on the asphalt, clear
  of other bays, arrows, lines, trams and crossings. This adds no parking
  spaces and does not change traffic or pedestrian routing.
- Cycle paint follows the surveyed driving width and nearby bay edges. Shared
  lanes get a bicycle with two chevrons. Advisory lanes get short dashes and
  dedicated lanes a continuous separator where there is room. Narrow sections
  can retain the bicycle alone. Symbols move along the street to avoid
  conflicts, or disappear when no clear spot fits.

These are visual defaults. A review of 240 shuffled aerial crops outside
detailed parking coverage found visible dividers on only 5 of 20 readable
two-way residential examples with two or more lanes in the second sample.
A single aerial image cannot distinguish an empty bay from a parking ban.
The study did not change parking demand or permissions.

## Checks

Run `node scripts/check-street-paint.mjs`, `node scripts/check-lane-middle.mjs`
and `node scripts/check-traffic-signs.mjs` from the checkout. Run
`uv run python -m unittest test_traffic_signs` from `pipeline/`. Check Hartigova
west of Jeseniova for the bay taper and advisory lane, Peroutkova for shared
cycling, Na Lhotech for a quiet residential stretch and U Branek at U Továren
for the guide lines. Check overhead and at pedestrian height.

## Examples

At U Branek the crossing spans the flared junction mouth and the divider
splits around the raised median. [Compare the earlier view](images/markings-branek-before.jpg).

![U Branek from above and on foot](images/markings-branek-after.jpg)

On Hartigova the cycle lane passes the hatched end of a parking bay before
the zebra. [Compare the earlier view](images/markings-hartigova-before.jpg).

![Hartigova from above and on foot](images/markings-hartigova-after.jpg)
