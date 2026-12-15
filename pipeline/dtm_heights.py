"""Surveyed heights for the terrain, from the digital technical map (DTM kraje, ZPS).

IPR's terrain model (ipr_terrain.py) has a point about every 10 m, so a quay wall, a
retaining wall or the edge of a cutting comes out as a broad ramp. The technical map
was surveyed on the ground: the lines of set 3 (kerbs and other edges of streets,
walls, buildings, steps, terrain edges) carry a height at every vertex, and the
polygons of set 2 say which surface each line bounds. apply() uses them to correct
the terrain's lattice:

- before interpolation, a surveyed street vertex more than SURVEY_OFFSET from the
  bare terrain is left out, together with the segments attached to it. This catches
  gross source errors (kerbs at 294 m beside kerbs at 194 m near Nosticova), before
  they become plausible-looking intermediate heights and spread into the bank. So is
  one more than SUNK below all the bare terrain within SUNK_REACH (kerbs 21 m down
  under náměstí Míru, too little for SURVEY_OFFSET). Where IPR's 2023 LiDAR raster is
  there, a vertex more than OFF_SCAN below every height it has within SCAN_REACH is
  moved up to the lowest of them (a kerb's corner 2.2 m under the junction of Svornosti
  and Lidická sank the crossing into a pit), but not by a bridge or in a tunnel;
- a lattice point on a surveyed street surface (carriageway, pavement, parking, tram
  track, platform…) takes its height from the surveyed points along that surface's own
  edge, so the street above a wall never mixes with the quay below it. Where those
  nearest points are more than LEVELS apart within UNDER_BRIDGE of one of the map's
  bridges, one surface has two levels (Rašínovo nábřeží over the embankment's passage
  under Palackého most): the point takes the upper level, the street over the passage,
  where averaging made a pit 3 m deep;
  (not where the map has a tunnel or an underpass and the survey is well below the
  terrain model: that's the street in the underpass, and the ground is the one over it);
- a car street is levelled across from its kerbs (_level_across), and then, on the
  ground and where the LiDAR is imported, takes the scan's road between them
  (_scan_streets, see SCAN_ACROSS): the kerbs alone made streets lean, twist and wave on
  the 4 m lattice;
- the ground within SHOULDER of a surveyed street is level with it, and from there to
  FEATHER goes over into the slope (moved by what the survey changed on the street
  points round about, fading with the distance);
- a lattice point on water takes the water's level: the lowest terrain within WATER_REACH
  on the water, which is the river's surface clear of the banks' ramps, and is marked as
  water (the game reads the height on either side of a bank from that side's points);
  then the water is made to lie as water does (level_water): a river's or a pond's surface
  falls only at a weir, so no point of its wide water is higher than the wide water it
  is joined to, give or take POOL_FALL a metre, and narrow water (a bank's edge, a brook,
  a mill race, a lock) no higher than the pool it runs into, give or take STREAM_FALL. The
  terrain model has the banks' ramps and bridges' piers in narrow water, and past its
  edge (outside the city) no river at all: the ground there carries on at the height of
  the nearest known ground, which for the Vltava north of Sedlec is the plateau above it;
- where the terrain model has nothing (`unknown`), the land within sight of the water
  rises from it no steeper than VALLEY, so a river that leaves the model runs in a
  valley, not in a slot cut into the plateau;
- a lattice point on the land beside water, within the terrain model's ramp (BANK), takes
  the height of the nearest surveyed street within STREET_NEAR, or, where a surveyed wall
  runs along the bank, of the nearest land clear of the ramp. A natural bank, with no
  wall, stays the slope it is;
- a surveyed wall on land with the ground well higher on one side than on the other
  (STEP_MIN between points PROBE either side, and no more than that further out: a step,
  not a hillside) is a retaining wall. The lattice points within REACH of it take the
  lowest height the terrain model has out to REACH on their own side below the wall, the
  highest above it, and the strip STRIP wide at the wall's foot is marked as a terrace.
  The terrace stops at the kerbs of a car street on the ground: a street isn't stepped.
  A strip's far edge, or a wall line where the map and the survey disagree by a metre or
  two, used to run along or across carriageways in walls of up to 12 m (Pod Plynojemem,
  Lysolajské údolí, Chotkova's hairpin, nábřeží Edvarda Beneše). Tried and dropped:
  dropping the wall's line on a street (it took the wall's heights with it, and the
  embankments by the river came out stepped); taking a street at a wall's foot into the
  terrace (the terrace's end lay across it: Řevnická and U Trezorky, 5 m); keeping the
  terrace over a street whose edge alone the wall's line touches (Lysolajské údolí and
  Boleslavova kept theirs, and the steps it was for stayed).

Everything else keeps the terrain model's height, and so do the places listed in
terrain_keep.json: looked at in the game and found worse with the survey than without
(a tangle of ramps and walls the rules above get wrong). Add a place there rather than
bend a rule for it.

The other way round, terrain_walls.json lists walls the survey misses, drawn by hand from
its lines: the edge of náměstí Václava Havla over Divadelní's cutting is surveyed as a
paved area's edge, 3 m over the street beside it, not as a wall. A drawn wall is taken as
a retaining wall without the test for one, and its terrace goes on its top: the street at
its foot keeps its heights, and its own points beside the wall come down to it (the
survey bounds the street with the line along the wall's top, so they had the top's
height).

terrain_floors.json lists what neither can do: the street's own ground out of the mouth
of an underpass that stays a tunnel, between the walls up to the street over it
(Divadelní under Národní). The last metres before a mouth are in the tunnel's strip,
where the survey's low kerbs count as the underpass's and the ground as the one above:
the open street stood 4 m too high there, a bank across the mouth that the game's people
walked down from the street on top. A listed floor is the LiDAR's ground at each of its
lattice points and a terrace of its own, carriageway and all, so the ground steps at its
outline: a wall across the mouth (the game leaves the tunnel's opening in it) and along
the sides. The lattice points on top beside it, a cell and a half out, take the highest
ground out from its edge, as on a wall's top: the bank ran up over them too.

The marks are what lets the game make a step of a wall. Each lattice point has a label:
0 the plain ground, 1 water, 2 and up a terrace of its tile, whose outline the tile lists
("terraces"). Where the labels in a lattice cell differ, the game reads the height at a
point from the corners with that point's own label alone (src/terrain.ts), cuts the
ground along the outlines and puts a wall there (src/ground.ts).

Walls the survey hasn't (the tram's ramp by Mezi Vodami, a flat top 6.5 m over the street
between vertical walls) are drawn by hand (terrain_walls.json). As a trial they can come
from IPR's dense terrain model (dense_walls.py, DENSE_WALLS, ipr_terrain.py --dense-walls):
they join the survey's in the step test, which decides for them as for its own, but not
the water's banks or the streets' fences. Off by default since council #16: they doubled
the city's walls (41,852 step lines to 85,937), and broke more streets, seams and tunnels
than they mended.

Source: DTM kraje – ZPS, datový podklad © IPR Praha (CC BY 4.0).
"""

import pickle
import warnings
import sqlite3
import struct
import zlib
import tempfile
import zipfile

import numpy as np
import shapely
from pyproj import Transformer
from shapely.ops import substring
from scipy import ndimage, sparse
from scipy.sparse import csgraph
from scipy.spatial import cKDTree
from shapely import STRtree

import build_cache
from dtm import CACHE, PACKAGES, _wkb

LINES = CACHE / "ZPS_KR"
# Surfaces whose height the survey gives along their edges, by the DTM's object code.
SURFACES = {
    "010000000503": "road", "010000032003": "roadside", "010000000703": "pavement",
    "010000000903": "cycleway", "010000001103": "parking", "010000001303": "island",
    "010000001503": "median", "010000001703": "ramp", "010000002403": "tram",
    "010000005303": "platform",
}
# Not handling areas (010000005503, "manipulační plocha": yards, depots, loading areas):
# they are surveyed along their rims only, and a yard 100 m across took its rim's average,
# 1.5 m under the ground in Modřany (49.99402, 14.42114) where the terrain model and the
# LiDAR agree to a centimetre. Without them, plain ground within 0.3 m of the LiDAR in
# eleven test windows 68.2 → 68.8 % (76.3 → 77.2 % with `--dense`), walls and streets as
# before.
# Lines measured on the surface they bound. Walls, buildings and railings are left out:
# theirs may be the height of the wall's crown or of something standing on the ground.
ON_GROUND = {"010000030402": "kerb", "010000032302": "inner"}
# Walls, for where they are (a bank with one is a step, not a slope), not for their heights.
WALLS = {"010000030202": "wall edge", "010000016802": "wall"}
# And the walls it hasn't, from IPR's dense model (dense_walls.py), put through the same test:
# a trial, off unless asked (ipr_terrain.py --dense-walls).
DENSE_WALLS = False
VERSION = 4  # keep original 3D lines: validate vertices before densifying them
SPACING = 1.5  # m between the points taken along a surveyed line
SURVEY_OFFSET = 30.0  # m from the bare terrain: gross errors, not the few metres of a quay's ramp
# A vertex this far below the lowest bare terrain within SUNK_REACH is not on the ground
# either: far deeper than a street's underpass, with no slope or quay nearby to reach it.
# Under náměstí Míru the survey has kerbs whose every few vertices are 20 m down (inside
# SURVEY_OFFSET), and they sank the square into a pit; so near Spořilov and by the main
# station, 25 m down. What else is that deep is in the map's tunnels, which go back to the
# terrain further on anyway. (At 8 m it also took kerbs at the foot of Radotín's quarry,
# 8–12 m under the terrain model's smoothed edge, and lifted the street there.)
SUNK, SUNK_REACH = 15.0, 16.0
# The stairs and escalators down to such a sunk floor are surveyed too, their vertices
# anywhere between the street and the floor: a vertex within SUNK_STAIRS of a sunk one and
# more than SUNK_STAIRS_DROP below the lowest bare terrain round it goes with it. At
# náměstí Míru the metro vestibule's floor (222 m, 20 m down) was rejected but its stairs'
# vertices at 225–236 m were not, and they sank the end of Ibsenova into a pit 12 m deep
# (November 2026). Only next to a vertex SUNK deep, so an underpass's ramp stays.
SUNK_STAIRS, SUNK_STAIRS_DROP = 8.0, 3.0
# Then along the flights: a vertex joined to a rejected one by a surveyed line (in the same
# line, or a line starting where the other's vertex is) and more than SUNK_STAIRS_TOP below
# the lowest bare terrain goes too, and so on up the line. The top step of a flight at
# náměstí Míru (239.9 m, 2 m down and 11 m from the nearest rejected vertex) left single
# lattice points 1–2 m deep in the kerb of the square's road.
SUNK_STAIRS_TOP = 1.0
# m: a vertex more than OFF_SCAN below every height the 2023 LiDAR raster has within
# SCAN_REACH of it is under the ground the scan saw, and is moved up to the lowest of
# them. The range, not the scan's height at the vertex, so a kerb at the foot of a wall
# (which a 1 m raster has halfway up) stays. The kerb's corner at Svornosti and
# Lidická: 2.2 m under the junction, drawn as one straight line 89 m long, and the
# junction sank into a pit 2 m deep. Moved, not dropped: each street surface takes its
# heights from the points along its own edge, and without the corner the junction took
# the kerbs' low ends further down the street, a pit as deep. Only below: a vertex above
# the scan is mostly an elevated road surveyed as ground (Jižní spojka, Vysočany, the
# ramps up to Hlávkův most), and brought down to the ground under it, it broke the
# streets' joins with their bridges (4 m at Hlávkův most) and put steps in links. Not
# within UNDER_BRIDGE of the map's bridges nor in its tunnels either: the scan has the
# bridge's abutment over the street below (Hořejší nábřeží under Palackého most, its
# kerbs moved 3 m up) and the ground over a tunnel.
OFF_SCAN, SCAN_REACH = 1.0, 2.0
ON_EDGE = 0.15  # m: a surveyed point this close to a surface's edge belongs to it
FEATHER = 14.0  # m from a surveyed street: as far as the ground beside it follows it
CUT_OUT, CUT_RISE, CUT_VOTES, CUT_SQUARE, CUT_WIDTH = 6.0, 3.0, 8, 16.0, 6.0  # (see --cut-streets)
SHOULDER = 5.0  # m from a surveyed street: the ground is level with it (more than a lattice cell)
FEATHER_BLUR = 5.0  # m: over how far the streets' changes are averaged
OVERHANG = 12.0  # m from a surveyed street: a mapped carriageway this near one is the same street, drawn on past its edge
UNDER = 2.0  # m below the terrain model, in a tunnel of the map's: surveyed under the ground
UNDER_SIDE = 4.0  # m either side of the tunnel that counts as in it
FEW = 3  # a surface with fewer surveyed points than this keeps the terrain model's heights
# A surface is surveyed along its edges, and its height between them is theirs: across a
# street, from kerb to kerb, at most 10–15 m from one. Some surfaces are far wider than a
# street and surveyed only round their rims: the land inside the Řepy interchange on the
# D0 (50.0753, 14.2895) is one roadside surface of 44,000 m² with nine holes, its lattice
# points a median 38 m from a surveyed point, up to 200 m. A point took its six nearest
# rim points, those by the motorway below, and the bank 7 m above it, where the terrain
# model and the LiDAR agree, came out as a flat pit at the motorway's height. Further
# than SURVEY_REACH from every surveyed point of its surface, a point comes back to the
# terrain model, wholly by SURVEY_GONE (not in a tunnel, where the model is the hill).
SURVEY_REACH = 12.0  # m
SURVEY_GONE = 24.0  # m
LEVELS = 3.0  # m between the surveyed points nearest a lattice point under a bridge: a surface on two levels
UNDER_BRIDGE = 6.0  # m round a bridge that count as under it (how far its deck's heights reach)
IPR_ABUTMENT = 5.0  # m at each end of a deck on IPR's bridge (cut_shape) that the ground stays up under
# A car street under a bridge stands no higher than the line between its heights clear of
# the bridge either side (_lower_humps): no survey or scan sees the street under a deck,
# and over a cutting the terrain model fills it in between the banks (Kbelská under its
# footbridge rose 3.3 m in 5 m, and the ring road's slip roads at Řepy 2.6 m).
HUMP = 0.3  # m over that line a street point under a bridge may stand
HUMP_SPAN = 60.0  # m: a longer stretch under bridges is left as it is (a street along a viaduct)
HUMP_SIDE = 1.0  # m past the street's half width that's lowered with it
HUMP_CLEAR = 12.0  # m clear of a bridge where the street's own heights are taken (the fill's slope reaches past UNDER_BRIDGE)
# A short underpass under a wide street (Na Veselí and Táborská under 5. května at
# Pankrác): the survey draws the street on top and the road below as one surface, and
# its kerbs run on under the street. The street's lattice points beside the map's bridge,
# which is shorter than the real one, took the road's kerbs below, for their surface's
# heights and for levelling the street across: a pit 6 m deep and a trench of 2 m. A
# kerb in one of the map's tunnels (the tunnel's outline, UNDER_SIDE either side, not
# past its ends) more than LEVELS below the highest surveyed point within SUNK_ROUND is
# the underpass's; no lattice point outside the tunnels takes it. The highest of those
# that aren't up on something (`aloft`, `_on_decks`): Čuprova runs under the railway
# beside a cycle path's tunnel, and its kerbs, 18 m under the railway's deck, were taken
# for the tunnel's. Its surveyed pieces there had no kerb left on the ground, so the
# deck's kerbs counted as the street's on a viaduct (see CARRIED_GRADE): a ridge of the
# railway's height across the street.
SUNK_ROUND = 20.0  # m
# With the LiDAR as the ground (`sharp`), a street point surveyed more than ALOFT_FROM
# over the scan mixes in the survey, all of it from ALOFT_TO (see where it's used).
ALOFT_FROM, ALOFT_TO = 2.0, 3.0  # m
# The 2023 LiDAR decides between two levels. The bare-earth scan has the ground and no
# bridges, so a surveyed point more than LEVELS above the highest the scan has within
# SCAN_REACH is up on something (`aloft`). Inside one of the map's bridges (DECK_SIDE
# either side of its way or within its outline) it's the bridge's deck, surveyed as
# ground: no lattice point takes it, as no lattice point outside a tunnel takes an
# underpass's kerbs. The D0 in its cutting under the bridge of Na Radosti took the
# deck's kerbs 9 m up (the upper-level rule below) and had a hump 8 m high. (Outside the
# map's bridges a point aloft stays: the ramps up to Hlávkův most and Jižní spojka are
# drawn as streets on the ground and surveyed on the viaduct, and the street needs
# them.) And where a lattice point's nearest surveyed points are on two levels, LEVELS
# apart, the scan picks the one it agrees with to SCAN_AGREE, if it agrees with one and
# not the other; otherwise the rules below decide as before. Within UNDER_BRIDGE of a
# bridge, outside its outline, it doesn't pick the lower. A kerb within END_CLEAR of where
# one of the map's bridges comes down to the ground isn't a deck's: OSM ends bridges a few
# metres short of their abutments, and there the deck's kerbs are the street's on from the
# bridge, whose end takes the ground's height, and where the scan has the road below the
# lower level isn't picked there either. Without them the slip road at Malovanka
# (OSM's bridge ending 5 m before the street is back on the ground, over the road down to
# the tunnel) and the paths off Hlávkův most's north end (over the quay) ended 6–7 m over
# the ground they meet. Outside the map's bridges a kerb aloft is the street's own,
# `carried` on a bridge or viaduct the map doesn't draw, where it's within CARRIED_GRADE
# times the distance (and no less than CARRIED_LEAST) of the height of the nearest kerb
# of its surface that isn't aloft, or where its surface has none: the ramps up to
# Hlávkův most and Jižní spojka are drawn as streets on the ground and surveyed on the
# viaduct. One that isn't is a deck's over the street, surveyed as ground, and that
# surface's lattice points don't take it: the railway over Čuprova, 18 m over the
# street's kerbs 8 m away, was a hump 8 m high (and the surveyed pieces of the street
# under it are small: where fewer than six of their kerbs are left, the farthest of them
# counts again). Nor is one with its surface's kerbs on the map's bridges within DECK_GAP
# on both sides of it, within LEVELS of the line between them: it's the same deck, where
# OSM draws two outlines with a gap between them. Under the railway bridges over Na
# Botiči at Michle the survey has the decks' edges along the street, 12-18 m over its
# kerbs, and 9 m of them between two outlines; with no kerb of that surface on the
# ground, they were carried, and the street under them a ridge 13 m high.
DECK_SIDE = 2.0  # m
END_CLEAR = 6.0  # m
CARRIED_GRADE, CARRIED_LEAST = 0.15, 1.0  # (m per m, m)
DECK_GAP = 10.0  # m
BOTH_SIDES = -0.5  # cosine: deck kerbs this far round from each other are on both sides
SCAN_AGREE = 1.5  # m
# Below a wall from the survey. A surveyed surface can reach over a retaining wall: OSM
# and the technical map draw the street above it a few metres past the wall's line, or a
# road at the foot of a wall into its own polygon (the Strahov tunnel's exit under
# Patočkova, where the trunk link at 269 m took Patočkova's kerbs at 276–279 m and had a
# hump 10 m high, and the terrace above it a pit 8 m deep). Where the scan has a lattice
# point flat (lowest and highest within SCAN_REACH less than SCAN_AGREE apart) and
# more than LEVELS under all its nearest kerbs, and none of those kerbs is aloft (so
# they're on the ground the scan has, not on a viaduct over this point), the point is
# below a wall from them: it takes the scan's height and is no street point, unless
# it's within END_CLEAR of where a bridge comes down: OSM ends bridges short of their
# abutments, so the street's last metres are on the deck, and the bare-earth scan has
# the road under it (5. května at 50.0387, 14.4880 went 6 m down into a trench). Where its
# nearest kerbs are on two levels and those of the upper aren't aloft, the scan picks
# the lower within UNDER_BRIDGE of a bridge too. And after the street rules have moved
# the ground (levelling across a street whose width reaches over the wall, feathering
# the slope beside it), any lattice point where the scan is flat and more than LEVELS
# off it, outside tunnels, the map's bridges' outlines, END_CLEAR round their ends and
# the points that took a kerb aloft, takes the scan's height (`scan_held`, before the water, banks and walls).
# Not a street crossing over a tunnel either: the bare-earth scan has the tunnel's floor
# there, and Jeremiášova over the footway's underpass by Stodůlky went back down to it,
# a trench 4 m deep across both carriageways (December 2026).
# On 36 test places it moved 20–900 points each, nearly all from 3–4 m off the LiDAR to
# within 0.5 m: torn ground at the main station's metro entrance, beside Wilsonova, the
# Strahov exit.
WATER_REACH = 16.0  # m: further than the terrain model's ramp at a bank reaches
POOL_WIDE = 10.0  # m from the bank: water this wide is a river's or a pond's, level between weirs
POOL_FALL = 0.001  # the most its surface falls a metre along (a metre a kilometre: the Berounka's is 0.6)
STREAM_FALL = 0.05  # and narrower water's: a brook, a mill race, a lock
WEIR_BAND = 22.0  # m either side of a weir's line: there the water does fall (and the lowest terrain within WATER_REACH is the other pool's)
POOL_LOWEST = 0.1  # of a pool's points: its lowest tenth is the water running off, not its level
SLUICE = 40.0  # m: a gap this narrow between the ends of two weirs is a sluice in the same weir
VALLEY = 0.35  # the steepest the land rises from the water where the terrain model has nothing
AWASH = 0.15  # m above the water: the least the land at its edge is
BANK = 10.0  # m from the water: the land the terrain model's ramp spoils
STREET_NEAR = 8.0  # m: a surveyed street this close gives the bank its height
WALL_NEAR = 6.0  # m: a surveyed wall this close makes the bank a walled one
INLAND = 24.0  # m: how far the land clear of the ramp may be
PIECE = 4.0  # m: a wall is judged piece by piece
PROBE = 7.0  # m either side of a wall: where the ground's heights are compared
STEP_MIN = 1.5  # m between them: a retaining wall
STEP_WEAK = 0.9  # m: still one, along a wall that is one elsewhere
SLOPE = 1.6  # times that much twice as far out, or more: a wall on a hillside, not a step
WATER_CLEAR = 8.0  # m from the water: nearer, the wall is the bank's, which is a step already
BESIDE = 1.5  # m: two wall lines this close are one wall's two faces; the lower one is the step
RUN_MIN = 12.0  # m: shorter stretches of retaining wall are left alone (their ends make more mess than they make steps)
REACH = 10.0  # m either side of a retaining wall: as far as the terrain model's ramp reaches
# A car street passing under one of the map's bridges in a cutting: 5. května crosses
# Hvězdova and its slip roads on short bridges off embankments 6 m high. The survey has no
# wall there, and the terrain model's ramp from the embankment down to the street ran
# across the lattice at an angle, a torn slope in teeth with the guardrails on top in
# zigzags. Along each side of such a street, CUT_OUT past its edge, a wall goes wherever
# the terrain model PROBE further out is CUT_RISE or more over the street's middle, from
# under the deck out to CUT_RUN past its edges at most, the terrace on its top (see
# _drawn). It stops where another car street's middle crosses it (a street joining
# there) or runs into the lane of one that doesn't meet it (slip roads side by side). (A wall across each of the bridge's ends instead, tried
# first, left the slope as it was and put 24 bridges' joins out by over half a metre.)
CUT_RISE, CUT_OUT, CUT_RUN = 2.5, 1.0, 40.0  # m
# The face over a tunnel's mouth. The terrain model rises from the road to the hill over
# its 10 m between points, so the road in front of a portal ran up the face as a ramp and
# the mouth was buried: Blanka's lanes by Trojský most climbed it with their markings on,
# and the paving of Thámova covered the mouth of Žižkovský tunel. At each end of a tunnel
# that comes out on the ground, a wall goes across the tunnel's way where the ground along
# it starts to rise (FACE_FOOT over the lowest of the FACE_BACK m before), if within
# FACE_UP further in it stands FACE_RISE over that, searched from FACE_LOOK[0] m out of
# OSM's portal to FACE_LOOK[1] m in; FACE_SIDE past the tunnel's sides either way, the
# terrace on the hill's side (see _drawn); and on sideways while the ground FACE_PROBE
# behind it stands FACE_RISE over the road, FACE_WIDE at most, up to another street's
# carriageway (a tunnel's too): Thámova ends in a wall as wide as the street, the
# railway's embankment 11 m over it, and a face as wide as the tunnel left the slope's
# paving either side of the mouth. (Run on over the carriageways, the faces of Blanka's
# two tubes became one wall across the slip road beside them.) The game opens the wall over the tunnel's
# floor (tunnelDoors in src/ground.ts), and the tunnel's outline reaches a little past it
# (structures.FACE_PAST). It stands FACE_IN or more inside OSM's portal: the street up to
# the portal is a car street, and on one a step has no heights (step_lines.CROSS), so
# Blanka's face 2 m out in front of the portal was a ramp again.
FACE_IN = 2.0  # m
FACE_FOOT, FACE_RISE, FACE_BACK, FACE_UP, FACE_SIDE = 1.0, 3.0, 6.0, 10.0, 2.0  # m
FACE_WIDE, FACE_PROBE = 12.0, 6.0  # m
# Past the tunnel's sides a face reaches on only where the ground in front, FACE_PROBE out
# of the tunnel, lies FACE_DROP or more below the ground behind: a step, the slope beside
# the mouth. Brusnický tunel's faces ran on 15 m across Patočkova's flat junction, 6 m over
# the road on both sides, as walls standing on it.
FACE_DROP = 1.5  # m
FACE_LOOK = (-12.0, 30.0)  # m
# The face's terrace (_drawn's `top`): a road tunnel's on the hill's side, as a drawn
# wall's: the road in front is its cutting's carriageway, which the cuttings and the car
# streets already step (on the road's side, Blanka's two faces broke into pieces with the
# sky through them). A footway's on the road's side: Žižkovský tunel's on the hill's side
# was 8 m deep, across the railway on the embankment over it, and its ends, where the
# face cuts into the slope, stood across the tracks as walls with parapets: from above, a
# bridge over the railway. Its forecourt is the terrace now, and the top plain ground.
WALKS = {"footway", "path", "cycleway", "pedestrian", "steps", "bridleway", "corridor"}
# A railway tunnel's mouth is ground of its own. Libeň's tunnels under the Vysočany line's
# embankment (212.7 m) leave their bridges over Sokolovská at 206 m: the face was found by
# walking the ground in front, the street 6.5 m under the deck, its top was the abutment's
# bench 2.4 m over the floor, through the bore, and three retaining walls' terraces met
# over the mouth, each cut along its own line: slabs of the hill over a hole. From the
# face in to where the hill stands over the bore (within MOUTH_NEAR of the highest ground
# along the way in the next MOUTH_IN, or of MOUTH_COVER over the track where the ground in
# front says its height), the bore's strip is the face's terrace, marked before any other
# wall's, no other wall moves its ground, and it stands at that height at least.
# The strip is MOUTH_SIDE wider than the bore either side, and no more: the second of Libeň's
# bores comes out 20 m before the first, and its open track runs 4.5 m from the first's
# middle.
MOUTH_IN, MOUTH_NEAR, MOUTH_COVER, MOUTH_SIDE = 30.0, 0.5, 8.0, 1.0  # m
MOUTH_JOIN = 2.0  # m: mouths' terraces nearer than this are one
MOUTH_FLAT, MOUTH_LEVEL = 6, 0.5  # m along the way, m: the hill is level this far on
# The cutting a railway runs in out of a tunnel's mouth has walls. The terrain model has
# its sides as ramps and the LiDAR as what stands there, and the track ran out of Libeň's
# shorter bore between two ragged slopes where a retaining wall holds the next track up
# 5 m over it, 3 m away. Along each side of the open track from the mouth, RAIL_CUT_OUT
# from its middle, a wall goes for as long as the ground RAIL_CUT_PROBE further out is
# CUT_RISE or more over the track (RAIL_CUT_RUN at most, and to the first bridge), the
# terrace on its top; not on the side another track runs on.
RAIL_CUT_OUT, RAIL_CUT_PROBE, RAIL_CUT_RUN, RAIL_CUT_AT, RAIL_CUT_DECK = 3.0, 4.0, 60.0, 2.0, 2.0  # m
# The mouth's ground keeps RAIL_CLEAR off the middle of a track that runs out of another
# mouth beside it: Libeň's longer bore comes out 4.5 m from the shorter one's track, its
# strip and its face reached over that track, and the lattice points on the track's floor
# in its terrace made the hill's edge a slope down into the trench.
RAIL_CLEAR = 2.2  # m
MOUTH_BESIDE = 2.5  # m: ground beside a mouth's strip this near its height is the same hill
FACE_FLOOR = 10.0  # m: no face this near a street's floor drawn by hand (terrain_floors.json)
LONE =2.0  # m: a surveyed point this far above or below every point round it is a spike or a pit
STRIP = 8.0  # m: the width of the terrace marked at a wall's foot (two lattice cells)
# A terrace this wide on a retaining wall's top too (0: none). The foot's strip stops at
# a car street's kerbs, often after the footway, a cell or less: the street past it and
# the ground on the wall's top were then both plain ground, and where the wall runs
# across the lattice at an angle a cell had corners of both, so the game read the top
# from the street's corners too and the wall's top sagged to the street (Československého
# exilu, nábřeží Edvarda Beneše's sawtooth). Marked after every wall's foot, and not over
# any. On nine test places (15 November 2026), read through the game's own sampler a
# metre either side of each surveyed wall: the top sagging over 1 m 623 → 481 m of 9,600,
# the step under half its usual height 418 → 359 m; the streets' checks no worse.
TOP_STRIP = 8.0  # m
SLIVER = 1.0  # m: plain ground narrower than this between a wall's terrace and one beside it goes to the newer one (mark)
# A listed floor (terrain_floors.json): its lattice points take the LiDAR's lowest within
# FLOOR_SCAN (beside a wall the scan's cell has its top too), none more than FLOOR_SLOPE
# over a straight line along the floor fitted to them (_floor_fit). The points out to FLOOR_RIM beside it (a cell and a half)
# take the highest ground out from its edge where that is FLOOR_LIFT or more over them,
# but not at its open end: where the ground 2–4 m out from the edge is less than
# FLOOR_OPEN over the floor.
FLOOR_SCAN, FLOOR_SLOPE, FLOOR_RIM, FLOOR_LIFT, FLOOR_OPEN = 1.0, 0.3, 6.0, 0.3, 1.0  # m
FLOOR_FIT = 4.0  # m: a floor's points spread less than twice this along it take their middle height
TOP_LEAST = 32.0  # m²: a smaller piece of it is left out (two lattice cells)
# A top strip's square ends are where the strip was cut, not a wall: a step line there runs
# level (`soft_edges`, step_lines.py). Where a 14 m wall in Podolí (50.04845, 14.40551) ends
# at a path, the strip's end stood 5 m over the ground falling away past it, a wall across
# the path. (Its far side too made the walls' tops rougher: jumps over 15 cm along them
# 166 → 229 m round Vyšehrad, 19 → 36 m by Beneše's.)
SOFT_NEAR = 1.0  # m from a wall's line, still the wall
SOFT_END = 0.5  # m: an outline past the line's end shortened by this is the strip's end
# A car street's cross-section: its height is the mean of each kerb's surveyed points
# within ALONG either way along the street (the nearer the more), the two kerbs counting
# alike; a kerb with none so near looks out to ALONG_FAR. Survey points out to KERB_OUT
# past the street's half width are its kerbs (the lines along its edge, a kerb's top).
# The pavement out to LEVEL_OUT past the kerb is level with the street too: the lattice
# is 4 m, so a narrow street's edges are read from the points just outside it.
# A kerb point more than OTHER above or below the street's height from its own surface
# there is another street's: one passing under or over it, a slip road beside it.
ALONG, ALONG_FAR, KERB_OUT, LEVEL_OUT, OTHER = 5.0, 15.0, 1.5, 4.0, 1.0
# The car streets on the ground from IPR's 2023 LiDAR, where it's been imported. The
# survey gives a street its kerbs, not the road between them, and the rules above make a
# street of them one case at a time: on a 4 m lattice it leant, twisted and waved, and
# where a rule took the wrong kerbs it had a pit (5. května before its bridge over
# Hvězdova: 4 m deep, from the kerbs of Hvězdova in its cutting). The bare-earth scan
# has the road itself. Along each street, every metre, the scan is read at SCAN_ACROSS
# of the way from its line to each kerb and the middle value taken (a parked car's
# shadow, a kerb, the bank where the map draws the street a little off: not the mean),
# smoothed along the street over SCAN_SMOOTH (a real street's waves within 2 m are under
# 4 cm), and every lattice point of the carriageway, and of the surveyed street beside
# it out to LEVEL_OUT, takes that height: level from kerb to kerb.
# Not where the scan can't be the street. Within SCAN_CLEAR of one of the map's bridges
# or tunnels, and of a surveyed point SCAN_OFF or more above or below everything the
# scan has within SCAN_REACH of it (a deck's kerbs, a viaduct the map doesn't draw, an
# underpass: two levels in one place), the rules above decide as before, and from there
# the scan comes in over SCAN_EASE. And where no surveyed point within SCAN_SURE bears
# the scan out, it counts less the further it is from what the street had: not at all
# from SCAN_FAR (the terrain model against the scan alone: an excavation, a new road).
SCAN_ACROSS = np.array([-0.8, -0.4, 0.0, 0.4, 0.8])
SCAN_FEW = 3  # of them with a height, at least
SCAN_SMOOTH = 3.0  # m along the street (a Gaussian's sigma)
SCAN_CLEAR, SCAN_EASE = 6.0, 8.0  # m
SCAN_OFF = 2.0  # m
# Nearer one than that the scan still counts along a street as far as it runs on unbroken
# from where it's clear: it's the street's own ground up to the edge of an abutment or a
# portal, where it changes by more than SCAN_BREAK within SCAN_SPAN m along the street (no
# street is that steep), and from there on it's the ground under a deck or over a roof.
# (At Malovanka the slip road down to the tunnel is surveyed under its roof, 6 m below
# the scan: mixed in over a few metres, the two made a street at neither height.)
SCAN_BREAK, SCAN_SPAN = 1.2, 3
SCAN_MIX = 1.0  # m: further than this from what the street had, the scan counts wholly or not at all
# A street has a shoulder: the ground out to SCAN_SHOULDER past its kerbs, further than a
# lattice cell, is level with it, where the scan round the point is within SCAN_BESIDE
# of the street's height (a bank, a garden wall, a front garden: not the next street up
# the hill or a quay) and the point isn't on another street's carriageway. On a 4 m
# lattice a point just outside the kerb is a corner of the cells the carriageway's edge
# lies in: left on the bank, it tilted the street's edge up it.
SCAN_SHOULDER = 4.5  # m
SCAN_BESIDE = 2.0  # m
# All of the scan round the point, not just some of it: beside a retaining wall the scan
# within a metre of a point on its top reaches down the wall's face to the street, and the
# top's first row of points came down to the street (Československého exilu: the wall's
# top dipped 8 m to the street twice; the step lines read it from those points).
SCAN_SHOULDER_WHOLE = False  # (trial, 15 November 2026: walls better, roads worse; see the plan)
# Nor past a wall: a point whose way to its street crosses one of the survey's wall lines
# is the wall's top (or a garden behind it), whatever the scan round it says.
SCAN_SHOULDER_WALLS = False  # (trial)
# (The scan round the point: within SCAN_POINT of it. Within 2 m, a point on the edge of
# a wall's top had the foot's height in reach too, and the street at the foot took it:
# nábřeží Edvarda Beneše over the quay road lost a row of points and leant 135 %.)
SCAN_POINT = 1.0  # m
SCAN_SEAM = 0.5  # m: where streets' heights within two lattice points are further apart than this, they aren't blended
SCAN_SURE = 12.0  # m
SCAN_NEAR, SCAN_FAR = 2.0, 3.0  # m
BLEND = 3.0  # m: where two streets meet, their levels are blended over this far (a Gaussian's sigma)


class Reach:
    """How far the ramps reach at walls and banks: the terrain model's are some 10 m
    wide. In a 1 m laser scan (`sharp`, prototype) they're a metre or two."""

    def __init__(self, sharp=False):
        self.reach, self.bank, self.strip, self.inland, self.water_reach = (
            (4.0, 3.0, 4.0, 8.0, 8.0) if sharp else (REACH, BANK, STRIP, INLAND, WATER_REACH))
        # (Where the ground beside a wall is read from: past the ramp, and past where the
        # survey's line and the scan's step may lie apart.)
        self.near = 1.5 if sharp else REACH / 5


def _tables(package, codes):
    """(code, level, WKB) of each object of the wanted kinds in a package."""
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(package) as z:
        name = next(n for n in z.namelist() if n.endswith(".gpkg"))
        db = sqlite3.connect(z.extract(name, tmp))
        for (table,) in db.execute("select table_name from gpkg_contents").fetchall():
            code = table.split("#")[-1][:12]
            if code not in codes:
                continue
            cols = {r[1] for r in db.execute(f'pragma table_info("{table}")')}
            level = "UrovenUmisteniObjektuZPS" if "UrovenUmisteniObjektuZPS" in cols else "0"
            for blob, lv in db.execute(f'select shape, {level} from "{table}" where shape is not null'):
                yield code, int(lv or 0), blob
        db.close()


def _inside(blob, box):
    """The geometry in a GeoPackage blob if it reaches into a box, else None. Read from
    the blob's envelope where it has one, without parsing the geometry."""
    if (blob[3] >> 1) & 7:
        x0, x1, y0, y1 = struct.unpack("<4d", blob[8:40])
        if x1 < box[0] or x0 > box[2] or y1 < box[1] or y0 > box[3]:
            return None
    g = shapely.from_wkb(_wkb(blob))
    if g is None or g.is_empty:
        return None
    x0, y0, x1, y1 = g.bounds
    return g if x1 >= box[0] and x0 <= box[2] and y1 >= box[1] and y0 <= box[3] else None


def survey_packages():
    return sorted(PACKAGES.glob("*.zip")) + sorted(LINES.glob("*.zip"))


def survey(area, bbox, margin=60.0):
    """The survey on the ground within a WGS84 box, in S-JTSK: (surface polygons,
    original lines measured on the ground as (n, 3) arrays, the walls' lines as
    (n, 2) arrays). Keep vertices intact until their heights have been checked against
    the terrain; interpolating first hides source errors. Kept per area."""
    to_krovak = Transformer.from_crs("EPSG:4326", "EPSG:5514", always_xy=True)
    w, s, e, n = bbox
    cx, cy = to_krovak.transform([w, w, e, e], [s, n, s, n])
    box = (min(cx) - margin, min(cy) - margin, max(cx) + margin, max(cy) + margin)
    packages = survey_packages()
    from osm_area import AREAS  # (here: it pulls in osmnx)
    # The area's own box under the area's name, which window.py reads the survey from; any
    # other box under a name of its own. A check's few streets once took the area's place
    # and every window after it had no survey (8 December 2026).
    own = [float(v) for v in bbox] == [float(v) for v in AREAS.get(area, ())]
    cache = CACHE / "heights" / (f"{area}.pkl" if own else f"{area}-{zlib.crc32(repr([float(v) for v in bbox]).encode()):08x}.pkl")
    key = [VERSION, [build_cache.identity(p) for p in packages], list(bbox), SURFACES, ON_GROUND, WALLS, SPACING,
           [build_cache.function_key(f) for f in (survey, _tables, _inside, _along, _wkb)], build_cache.runtime_key()]
    got = build_cache.load_pickle(cache, key)
    if got:
        return got["polys"], got["lines"], got["walls"]
    print(f"dtm heights: reading the survey from {len(packages)} packages", flush=True)
    polys, lines, walls = [], [], []
    for p in sorted(PACKAGES.glob("*.zip")):
        for _, level, blob in _tables(p, SURFACES):
            g = _inside(blob, box) if level == 0 else None
            if g is not None:
                polys.append(shapely.force_2d(g))
    for p in sorted(LINES.glob("*.zip")):
        for code, level, blob in _tables(p, {**ON_GROUND, **WALLS}):
            g = _inside(blob, box) if level == 0 else None
            if g is None:
                continue
            # Separate components: flattening a MultiLineString invents a segment
            # between unrelated ends, with interpolated heights that were not surveyed.
            for part in shapely.get_parts(g):
                c = shapely.get_coordinates(part, include_z=True)
                if len(c) < 2:
                    continue
                if code in WALLS:
                    walls.append(c[:, :2].copy())
                else:
                    lines.append(c)
    cache.parent.mkdir(parents=True, exist_ok=True)
    build_cache.atomic(cache, pickle.dumps({"key": key, "polys": polys, "lines": lines, "walls": walls}, protocol=5))
    return polys, lines, walls


def _along(c, spacing=SPACING):
    """A surveyed line's vertices and points every `spacing` metres between them."""
    out = [c[:1]]
    for a, b in zip(c[:-1], c[1:]):
        k = max(1, int(np.ceil(np.hypot(*(b - a)[:2]) / spacing)))
        out.append(a + (b - a) * (np.arange(1, k + 1) / k)[:, None])
    return np.concatenate(out)


def _up_the_flights(lines, local, floor, rejected, valid):
    """Rejects, in place in `valid`, what SUNK_STAIRS_TOP says: vertices joined by a surveyed
    line to a rejected stairs vertex and more than SUNK_STAIRS_TOP below the bare terrain."""
    low = valid & np.isfinite(floor) & (local[:, 2] < floor - SUNK_STAIRS_TOP)
    if not rejected.any() or not low.any():
        return
    # Neighbours: the vertices before and after in each line, and vertices at the same spot.
    ends = np.cumsum([len(c) for c in lines])
    starts = ends - np.array([len(c) for c in lines])
    a = np.arange(len(local) - 1)
    a = a[~np.isin(a + 1, starts)]
    pairs = [np.column_stack([a, a + 1])]
    finite = np.flatnonzero(np.isfinite(local[:, :2]).all(axis=1))
    same = cKDTree(local[finite, :2]).query_pairs(0.05, output_type="ndarray")
    if len(same):
        pairs.append(finite[same])
    pairs = np.concatenate(pairs)
    pairs = np.concatenate([pairs, pairs[:, ::-1]])
    frontier = rejected.copy()
    while True:
        hit = frontier[pairs[:, 0]] & low[pairs[:, 1]] & valid[pairs[:, 1]]
        if not hit.any():
            return
        k = np.unique(pairs[hit, 1])
        valid[k] = False
        frontier[:] = False
        frontier[k] = True


def _survey_points(lines, to_local, at, lowest=None, scan=None, counts=None, spared=None):
    """Validate original vertices against bare terrain, then sample only intact runs.

    Keep isolated valid vertices as anchors, but never connect across a rejected one.
    Unknown terrain outside the built grid gives no reason to reject a finite vertex.
    `lowest`, if given, is the lowest bare terrain within SUNK_REACH of a point: a vertex
    more than SUNK below it is rejected too (see SUNK). `scan`, if given, is the LiDAR's
    `(xs, ys, reach) -> (lowest, highest)` in the survey's coordinates: a vertex more than
    OFF_SCAN below the lowest is moved up to it (see OFF_SCAN), and counted in
    `counts["off_scan"]`, unless `spared(local xy)` says it's by a bridge or in a tunnel;
    so are the points sampled between the vertices (`counts["off_scan_between"]`).
    Transform and sample in one batch so this also scales to the city's survey.
    """
    if not lines:
        return np.zeros((0, 3)), 0
    raw = np.concatenate(lines)
    x, y = to_local.transform(raw[:, 0], raw[:, 1])
    local = np.column_stack([x, y, raw[:, 2]])
    ground = np.full(len(local), np.nan)
    finite_xy = np.isfinite(local[:, :2]).all(axis=1)
    ground[finite_xy] = at(local[finite_xy, :2])
    valid = np.isfinite(local).all(axis=1) & (~np.isfinite(ground) | (np.abs(local[:, 2] - ground) <= SURVEY_OFFSET))
    if lowest is not None:
        floor = np.full(len(local), np.nan)
        floor[finite_xy] = lowest(local[finite_xy, :2])
        with np.errstate(invalid="ignore"):
            deep = np.isfinite(floor) & (local[:, 2] < floor - SUNK)
            valid &= ~deep
            if deep.any():
                below = valid & np.isfinite(floor) & (local[:, 2] < floor - SUNK_STAIRS_DROP)
                if below.any():
                    k = np.flatnonzero(below)
                    d, _ = cKDTree(local[deep, :2]).query(local[k, :2], distance_upper_bound=SUNK_STAIRS)
                    valid[k[np.isfinite(d)]] = False
                _up_the_flights(lines, local, floor, deep | (below & ~valid), valid)
    if scan is not None:
        lo, _ = scan(raw[:, 0], raw[:, 1], SCAN_REACH)
        with np.errstate(invalid="ignore"):
            off = valid & (local[:, 2] < lo - OFF_SCAN)
        if spared is not None and off.any():
            k = np.flatnonzero(off)
            off[k[spared(local[k, :2])]] = False
        local[off, 2] = lo[off]
        if counts is not None:
            counts["off_scan"] = int(off.sum())
    points, start = [], 0
    for line in lines:
        end = start + len(line)
        good = valid[start:end]
        edges = np.flatnonzero(np.diff(np.r_[False, good, False]))
        for a, b in zip(edges[::2], edges[1::2]):
            points.append(_along(local[start + a:start + b]))
        start = end
    points = np.concatenate(points) if points else np.zeros((0, 3))
    if scan is not None and len(points):
        # The points between the vertices too: a line drawn straight from a vertex on a
        # street to the next one 68 m on, on the ground under a bridge, cut 4 m under
        # the street between them (Lidická at Palackého most's end: a pit on the tram
        # tracks), with both vertices on the scan.
        lo, _ = _scan_local(scan, to_local)(points[:, :2], SCAN_REACH)
        with np.errstate(invalid="ignore"):
            off = points[:, 2] < lo - OFF_SCAN
        if spared is not None and off.any():
            k = np.flatnonzero(off)
            off[k[spared(points[k, :2])]] = False
        points[off, 2] = lo[off]
        if counts is not None:
            counts["off_scan_between"] = int(off.sum())
    return points, int((~valid).sum())


def _scan_local(scan, to_local):
    """The LiDAR's `(xy, reach) -> (lowest, highest)` at points in the local metres, or
    None: `scan` takes S-JTSK, so back through WGS84 (krovak_to_local in reverse); a
    stand-in transform without its two steps (the tests') has one plane for both."""
    if scan is None:
        return None
    from pyproj.enums import TransformDirection
    steps = getattr(to_local, "to_wgs", None), getattr(to_local, "to_local", None)

    def at(xy, reach):
        if not len(xy):
            return np.zeros(0, dtype=np.float32), np.zeros(0, dtype=np.float32)
        if steps[0] is None or steps[1] is None:
            return scan(xy[:, 0], xy[:, 1], reach)
        lon, lat = steps[1].transform(xy[:, 0], xy[:, 1], direction=TransformDirection.INVERSE)
        kx, ky = steps[0].transform(lon, lat, direction=TransformDirection.INVERSE)
        return scan(np.asarray(kx), np.asarray(ky), reach)
    return at


def bridge_ends(lines):
    """Where the map's bridges come down to the ground, from their ways (lines): the ends
    no other bridge way has, or passes within a metre of."""
    lines = [line for line in lines if line.length > 0]
    if not lines:
        return np.zeros((0, 2))
    tree = STRtree(lines)
    ends = []
    for i, line in enumerate(lines):
        for p in (line.coords[0], line.coords[-1]):
            near = tree.query(shapely.Point(p), predicate="dwithin", distance=1.0)
            if not any(j != i for j in near):
                ends.append(p[:2])
    return np.array(ends, dtype=float).reshape(-1, 2)


def _on_decks(points, bridges, scan_here, ends=()):
    """(Which surveyed points are aloft, which are on one of the map's bridges' decks,
    which are a deck's within END_CLEAR of a bridge's end): see DECK_SIDE."""
    aloft = np.zeros(len(points), dtype=bool)
    if scan_here is None or not len(points):
        return aloft, aloft.copy(), aloft.copy()
    _, hi = scan_here(points[:, :2], SCAN_REACH)
    with np.errstate(invalid="ignore"):
        aloft = points[:, 2] > hi + LEVELS
    decked = np.zeros(len(points), dtype=bool)
    k = np.flatnonzero(aloft)
    if len(k) and len(bridges):
        decks = [shape.buffer(DECK_SIDE) for shape in bridges]
        decked[k[np.unique(STRtree(decks).query(shapely.points(points[k, :2]), predicate="intersects")[0])]] = True
    at_end = np.zeros(len(points), dtype=bool)
    if len(ends) and decked.any():
        k = np.flatnonzero(decked)
        d, _ = cKDTree(np.asarray(ends, dtype=float)).query(points[k, :2])
        at_end[k[d < END_CLEAR]] = True
        decked &= ~at_end
    return aloft, decked, at_end


def _carried(points, up, ground, deck=None):
    """Which of `points` (x, y, z: one surface's kerbs) are carried on a viaduct: the
    ones `up` within CARRIED_GRADE (see there) of the nearest of the `ground` ones, or all
    `up` with no `ground` to go by; but not those with `deck` ones (on one of the map's
    bridges) within DECK_GAP on both sides and within LEVELS of the line between them: the
    same deck, between two outlines."""
    out = np.zeros(len(points), dtype=bool)
    if not up.any():
        return out
    if not ground.any():
        out[up] = True
    else:
        d, j = cKDTree(points[ground, :2]).query(points[up, :2])
        out[up] = np.abs(points[up, 2] - points[ground, 2][j]) <= np.maximum(CARRIED_LEAST, CARRIED_GRADE * d)
    if deck is not None and deck.any() and out.any():
        dk = points[deck]
        tree = cKDTree(dk[:, :2])
        for k in np.flatnonzero(out):
            near = tree.query_ball_point(points[k, :2], DECK_GAP)
            if len(near) < 2:
                continue
            v = dk[near, :2] - points[k, :2]
            d = np.maximum(np.hypot(v[:, 0], v[:, 1]), 1e-6)
            # (Deck on both sides, not only on one: a viaduct the map calls ground runs on
            # from a bridge's end, and its kerbs there are its own: Jižní spojka over the
            # tram and busway at Michle lost them, and the busway a step of 3.4 m. And on
            # the line between them: the deck may climb across the gap, 3.6 m over 11 m.)
            a, b = np.nonzero((v / d[:, None]) @ (v / d[:, None]).T < BOTH_SIDES)
            z = dk[near, 2]
            across = z[a] + (z[b] - z[a]) * d[a] / (d[a] + d[b])
            if len(a) and np.abs(points[k, 2] - across).min() <= LEVELS:
                out[k] = False
    return out


def _under_decks(tree, xy):
    """Which points are inside one of the map's bridges' outlines."""
    under = np.zeros(len(xy), dtype=bool)
    if tree is not None and len(xy):
        under[np.unique(tree.query(shapely.points(xy), predicate="within")[0])] = True
    return under


def _sunk_in_tunnels(points, tunnels, shape, x_of, y_of, step, aloft=None, streets=()):
    """(Which surveyed points are an underpass's kerbs, which lattice points are in one of
    the map's tunnels, which are on a street crossing over one): see SUNK_ROUND. `tunnels`: (line, width) in local metres; `aloft`:
    which points are up on something (`_on_decks`), none by default; `streets`: the car
    streets on the ground as (line, half width), those crossing over a tunnel not in it."""
    sunk, tunnelled, over = np.zeros(len(points), dtype=bool), np.zeros(shape, dtype=bool), np.zeros(shape, dtype=bool)
    if not tunnels or not len(points):
        return sunk, tunnelled, over
    holes = [line.buffer(width / 2 + UNDER_SIDE, cap_style="flat") for line, width in tunnels]
    tunnel_line = {id(h): line for h, (line, _) in zip(holes, tunnels)}
    inside = np.unique(STRtree(holes).query(shapely.points(points[:, :2]), predicate="intersects")[0])
    if len(inside):
        ground = np.flatnonzero(~aloft) if aloft is not None else np.arange(len(points))
        round_ = cKDTree(points[ground, :2]).query_ball_point(points[inside, :2], SUNK_ROUND) if len(ground) else [[] for _ in inside]
        highest = np.array([points[ground[r], 2].max() if r else -np.inf for r in round_])
        sunk[inside] = points[inside, 2] < highest - LEVELS
    for hole in holes:
        bx0, by0, bx1, by1 = hole.bounds
        ia, ib = max(0, int(np.ceil((bx0 - x_of(0)) / step))), min(shape[1] - 1, int(np.floor((bx1 - x_of(0)) / step)))
        ja, jb = max(0, int(np.ceil((by0 - y_of(0)) / step))), min(shape[0] - 1, int(np.floor((by1 - y_of(0)) / step)))
        if ia > ib or ja > jb:
            continue
        bi, bj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
        here = shapely.contains_xy(hole, x_of(bi), y_of(bj))
        # Not on a street crossing over it (a footway under Modřanská at Zlíchov: the
        # street's points took the footway's floor, pits 2–3 m deep in the carriageway).
        for line, half in _crossing(hole, tunnel_line[id(hole)], streets):
            on = here & shapely.contains_xy(line.buffer(half), x_of(bi), y_of(bj))
            over[bj[on], bi[on]] = True
            here &= ~on
        tunnelled[bj, bi] |= here
    return sunk, tunnelled, over


def _crossing(hole, line, streets):
    """The streets of `streets` ((line, half width)) that cross `hole` more than 30° off
    the direction of the tunnel `line` there (not one running through it)."""
    out = []
    for street, half in streets:
        if half <= 0 or not street.intersects(hole):
            continue
        for part in shapely.get_parts(street.intersection(hole)):
            if part.geom_type != "LineString" or part.length < 1:
                continue
            (x0, y0), (x1, y1) = part.coords[0], part.coords[-1]
            m = line.interpolate(line.project(shapely.Point((x0 + x1) / 2, (y0 + y1) / 2)))
            a = line.interpolate(max(0.0, line.project(m) - 1.0))
            b = line.interpolate(min(line.length, line.project(m) + 1.0))
            dx, dy = b.x - a.x, b.y - a.y
            if abs((x1 - x0) * dx + (y1 - y0) * dy) < np.cos(np.pi / 6) * np.hypot(x1 - x0, y1 - y0) * np.hypot(dx, dy):
                out.append((street, half))
                break
    return out


def _level_across(grid, on, points, streets, x_of, y_of, step, spacing=1.0):
    """Level the car streets across: every lattice point `on` a surveyed street within
    half a street's width of its centre line takes the height of that street's
    cross-section there (see ALONG). Each surface took the heights of the surveyed points
    nearest each lattice point, which on a wide street are one kerb's: on a hillside the
    street leant and twisted from cell to cell. In place; returns how many points moved."""
    lines = [(ls, half) for ls, half in streets if half > 0 and ls.length > 0.5]
    if not lines or not on.any() or not len(points):
        return 0
    dense, ids, stations, tangents = [], [], [], []
    for k, (ls, _) in enumerate(lines):
        s = np.linspace(0, ls.length, max(2, int(np.ceil(ls.length / spacing)) + 1))
        p = shapely.get_coordinates(shapely.line_interpolate_point(ls, s))
        t = np.gradient(p, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        dense.append(p), ids.append(np.full(len(s), k)), stations.append(s), tangents.append(t)
    dense, ids, stations, tangents = map(np.concatenate, (dense, ids, stations, tangents))
    halves = np.array([half for _, half in lines])
    tree = cKDTree(dense)

    def project(xy):
        dist, near = tree.query(xy)
        d, t = xy - dense[near], tangents[near]
        return ids[near], stations[near] + (d * t).sum(axis=1), t[:, 0] * d[:, 1] - t[:, 1] * d[:, 0] > 0, dist

    gj, gi = np.nonzero(on)
    line, station, _, dist = project(np.column_stack([x_of(gi), y_of(gj)]))
    keep = dist <= halves[line] + LEVEL_OUT
    gj, gi, line, station = gj[keep], gi[keep], line[keep], station[keep]
    pl, ps, side, pd = project(points[:, :2])
    lengths = np.array([ls.length for ls, _ in lines])
    # (Along the street itself: past its end, the kerbs are the next street's.)
    kerb = (pd <= halves[pl] + KERB_OUT) & (ps >= -1) & (ps <= lengths[pl] + 1)
    pl, ps, side, pz = pl[kerb], ps[kerb], side[kerb], points[kerb, 2]

    # Per street: the lattice points against its kerb points, a tent of weights along it.
    order, porder = np.argsort(line, kind="stable"), np.argsort(pl, kind="stable")
    lb = np.searchsorted(line[order], np.arange(len(lines) + 1))
    pb = np.searchsorted(pl[porder], np.arange(len(lines) + 1))
    level = np.full(grid.shape, np.nan, dtype=np.float32)
    for k in np.flatnonzero((lb[1:] > lb[:-1]) & (pb[1:] > pb[:-1])):
        every, kerbs = order[lb[k]:lb[k + 1]], porder[pb[k]:pb[k + 1]]
        every, kerbs = every[np.argsort(station[every])], kerbs[np.argsort(ps[kerbs])]
        for c in range(0, len(every), 512):  # (a long street in pieces: the matrix stays small)
            g = every[c:c + 512]
            p = kerbs[np.searchsorted(ps[kerbs], station[g[0]] - ALONG_FAR):np.searchsorted(ps[kerbs], station[g[-1]] + ALONG_FAR, "right")]
            _cross_sections(level, gj[g], gi[g], station[g], ps[p], side[p], pz[p])
    # Where two streets meet, the points on either side of the line between them took
    # their heights from different streets: blended over a cell, it's no step.
    done = np.isfinite(level)
    if not done.any():
        return 0
    blur = BLEND / step
    blended = ndimage.gaussian_filter(np.where(done, level, 0), blur) / np.maximum(ndimage.gaussian_filter(done.astype(np.float32), blur), 1e-6)
    grid[done] = blended[done]
    return int(done.sum())


def _cross_sections(grid, gj, gi, station, ps, side, pz):
    """The heights of lattice points at `station` along a street, sorted, from its kerb
    points at `ps` (on the left: `side`, heights `pz`): see ALONG. Twice: the second time
    without the kerb points more than OTHER off the first (another street's, see OTHER).
    How many points got one."""
    if not len(ps):
        return 0
    gap = np.abs(station[:, None] - ps[None, :])
    ours = np.ones(len(ps), dtype=bool)
    for _ in range(2):
        means = []
        for this in (side & ours, ~side & ours):
            mean = np.full(len(station), np.nan)
            for reach in (ALONG, ALONG_FAR):
                w = np.clip(reach - gap, 0, None) * this[None, :]
                total = w.sum(axis=1)
                todo = np.isnan(mean) & (total > 0)
                mean[todo] = (w[todo] * pz[None, :]).sum(axis=1) / total[todo]
            means.append(mean)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            level = np.nanmean(np.vstack(means), axis=0)
        ok = np.isfinite(level)
        if not ok.any():
            return 0
        ours = np.abs(pz - np.interp(ps, station[ok], level[ok])) <= OTHER
    grid[gj[ok], gi[ok]] = level[ok]
    return int(ok.sum())


def _scan_streets(grid, on, streets, sides, scan_here, apart, sure, x_of, y_of, step, spacing=1.0, free=None, fences=()):
    """The car streets on the ground from the LiDAR (see SCAN_ACROSS): every lattice point
    of a street's carriageway, and of the surveyed street surface out to LEVEL_OUT past
    its kerbs, takes the height the scan has along the street there, level from kerb to
    kerb. `on`: the lattice points on a surveyed street surface; `sides`: each street's
    kerbs, metres left and right of its line; `scan_here`: the LiDAR's `(xy, reach) ->
    (lowest, highest)`; `apart`: metres from each lattice point to where the scan can't be
    the street (a bridge or tunnel of the map, a surveyed point on another level than the
    scan); `sure`: metres to the nearest surveyed point the scan agrees with; `free`: the
    lattice points that may be a street's at all (not those under a bridge). In place;
    returns the lattice points it set, as a mask."""
    done = np.zeros(grid.shape, dtype=bool)
    free = np.ones(grid.shape, dtype=bool) if free is None else free
    lines = [(ls, np.clip(side, 1.0, 15.0)) for (ls, half), side in zip(streets, sides) if half > 0 and ls.length > 0.5]
    if not lines:
        return done
    dense, ids, tangents, counts = [], [], [], []
    for k, (ls, _) in enumerate(lines):
        n = max(2, int(np.ceil(ls.length / spacing)) + 1)
        p = shapely.get_coordinates(shapely.line_interpolate_point(ls, np.linspace(0, ls.length, n)))
        t = np.gradient(p, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        dense.append(p), ids.append(np.full(n, k)), tangents.append(t), counts.append(n)
    dense, ids, tangents = map(np.concatenate, (dense, ids, tangents))
    left, right = np.array([side[0] for _, side in lines])[ids], np.array([side[1] for _, side in lines])[ids]
    normal = np.column_stack([-tangents[:, 1], tangents[:, 0]])  # (to the left)

    # The scan across the carriageway at every metre of every street: the middle value.
    across = np.where(SCAN_ACROSS[None, :] > 0, SCAN_ACROSS[None, :] * left[:, None], SCAN_ACROSS[None, :] * right[:, None])
    z = np.full(across.shape, np.nan)
    for a in range(0, len(dense), 500_000):  # (in pieces: the transform's arrays)
        at = dense[a:a + 500_000, None, :] + normal[a:a + 500_000, None, :] * across[a:a + 500_000, :, None]
        z[a:a + 500_000] = scan_here(at.reshape(-1, 2), 0)[0].reshape(-1, across.shape[1])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # (none there)
        middle = np.where(np.isfinite(z).sum(axis=1) >= SCAN_FEW, np.nanmedian(z, axis=1), np.nan)
    # How much the scan counts at each (see SCAN_CLEAR, SCAN_SURE).
    u, v = (dense[:, 0] - x_of(0)) / step, (dense[:, 1] - y_of(0)) / step
    inside = (u >= 0) & (v >= 0) & (u <= grid.shape[1] - 1) & (v <= grid.shape[0] - 1)
    gu, gv = np.clip(np.round(u), 0, grid.shape[1] - 1).astype(int), np.clip(np.round(v), 0, grid.shape[0] - 1).astype(int)
    have = _bilinear(grid, u, v)
    gap = apart[gv, gu]
    with np.errstate(invalid="ignore"):
        weight = np.clip((gap - SCAN_CLEAR) / SCAN_EASE, 0, 1)
        unsure = sure[gv, gu] > SCAN_SURE
        weight = np.where(unsure, weight * (1 - np.clip((np.abs(have - middle) - SCAN_NEAR) / (SCAN_FAR - SCAN_NEAR), 0, 1)), weight)
        mixed = np.abs(have - middle) > SCAN_MIX
    weight = np.where(inside & np.isfinite(middle) & np.isfinite(weight), weight, 0.0)
    # Unbroken from where it's clear (see SCAN_BREAK): the stretches between breaks, each
    # wholly the scan's if any of it is clear.
    ends = np.cumsum(counts) - 1
    broken = np.zeros(len(dense), dtype=bool)  # (between each station and the next)
    broken[ends] = True
    for k in range(1, SCAN_SPAN + 1):
        with np.errstate(invalid="ignore"):
            jump = ~(np.abs(middle[k:] - middle[:-k]) <= SCAN_BREAK) & (ids[k:] == ids[:-k])
        jump |= ((gap[k:] <= 0) | (gap[:-k] <= 0)) & (ids[k:] == ids[:-k])
        for o in range(k):
            broken[o:len(jump) + o] |= jump
    stretch = np.r_[0, np.cumsum(broken[:-1])]
    clear = np.bincount(stretch, weights=(weight >= 0.999) & ~unsure, minlength=stretch[-1] + 1) > 0
    # And unbroken from one edge of the map's streets into the next, where they meet end to
    # end: Divadelní's last 21 m before its underpass under Národní are an edge of their
    # own, all of it within SCAN_CLEAR of the tunnel, and kept the lattice's slope up to
    # Národní, 3 to 5 m over the street.
    tips = np.r_[ends - np.asarray(counts) + 1, ends]
    pairs = cKDTree(dense[tips]).query_pairs(0.05, output_type="ndarray")
    if len(pairs):
        a, b = tips[pairs[:, 0]], tips[pairs[:, 1]]
        with np.errstate(invalid="ignore"):
            run_on = (np.abs(middle[a] - middle[b]) <= SCAN_BREAK) & (gap[a] > 0) & (gap[b] > 0)
        joined = sparse.coo_matrix((np.ones(int(run_on.sum())), (stretch[a[run_on]], stretch[b[run_on]])), shape=(len(clear), len(clear)))
        _, group = csgraph.connected_components(joined, directed=False)
        clear = np.bincount(group, weights=clear, minlength=group.max() + 1)[group] > 0
    reached = clear[stretch] & inside & np.isfinite(middle) & (gap > 0) if SCAN_BREAK > 0 else np.zeros(len(dense), dtype=bool)
    weight = np.where(reached, np.maximum(weight, np.where(unsure, weight, 1.0)), np.where(mixed, np.where(weight >= 0.999, weight, 0.0), weight))
    target = np.full(len(dense), np.nan)
    start, sigma = 0, SCAN_SMOOTH / spacing
    for n in counts:
        part = slice(start, start + n)
        start += n
        ok = weight[part] > 0
        if not ok.any():
            continue
        total = ndimage.gaussian_filter1d(np.where(ok, middle[part], 0.0), sigma, mode="nearest")
        share = ndimage.gaussian_filter1d(ok.astype(float), sigma, mode="nearest")
        target[part] = np.where(share > 0.05, total / np.maximum(share, 1e-9), np.nan)
    weight = np.where(np.isfinite(target), weight, 0.0)

    # Each lattice point from the street nearest it. (Only those near a street at all.)
    out = float(max(left.max(), right.max())) + max(LEVEL_OUT, SCAN_SHOULDER)
    close = np.zeros(grid.shape, dtype=bool)
    close[gv[inside], gu[inside]] = True
    close = ndimage.binary_dilation(close, iterations=int(np.ceil(out / step)) + 1) & np.isfinite(grid) & free
    gj, gi = np.nonzero(close)
    xy = np.column_stack([x_of(gi), y_of(gj)])
    tree = cKDTree(dense)
    dist, near = tree.query(xy, distance_upper_bound=out + spacing, workers=-1)
    ok = np.isfinite(dist)
    gj, gi, xy, near = gj[ok], gi[ok], xy[ok], near[ok]

    def beside(xy, near):
        d, t = xy - dense[near], tangents[near]
        off = t[:, 0] * d[:, 1] - t[:, 1] * d[:, 0]  # (to the left of the street: positive)
        return np.abs(off), np.where(off > 0, left[near], right[near]), np.abs((d * t).sum(axis=1)) <= spacing
    off, reach, along = beside(xy, near)
    kerbed = along & (off <= reach)
    # (A point past the nearest street's kerb may be on another's carriageway: a wide
    # street beside a narrow one. Then it's that one's.)
    rest = np.flatnonzero(~kerbed & along & (off <= reach + max(LEVEL_OUT, SCAN_SHOULDER)))
    for a in range(0, len(rest), 200_000):
        part = rest[a:a + 200_000]
        _, others = tree.query(xy[part], k=24, distance_upper_bound=float(max(left.max(), right.max())) + spacing, workers=-1)
        for k in range(1, others.shape[1]):
            other = others[:, k]
            todo = (other < len(dense)) & ~kerbed[part]
            if not todo.any():
                continue
            o_off, o_reach, o_along = beside(xy[part[todo]], other[todo])
            on_it = o_along & (o_off <= o_reach)
            hit = part[todo][on_it]
            near[hit], off[hit], reach[hit], along[hit], kerbed[hit] = other[todo][on_it], o_off[on_it], o_reach[on_it], True, True
    mine = along & (kerbed | (off <= reach + np.where(on[gj, gi], max(LEVEL_OUT, SCAN_SHOULDER), SCAN_SHOULDER))) & (weight[near] > 0)
    gj, gi, xy, near, kerbed = gj[mine], gi[mine], xy[mine], near[mine], kerbed[mine]
    # (And on the street's own ground: where the scan round the point is far off the
    # street's height, the point is up a bank, on a wall or on another street beside it.)
    lo, hi = scan_here(xy, SCAN_POINT)
    with np.errstate(invalid="ignore"):
        slack = np.where(kerbed, SCAN_OFF, SCAN_BESIDE)
        mine = (target[near] >= lo - slack) & (target[near] <= hi + slack)
        if SCAN_SHOULDER_WHOLE:
            mine &= kerbed | ((hi <= target[near] + SCAN_BESIDE) & (lo >= target[near] - SCAN_BESIDE))
    if SCAN_SHOULDER_WALLS and len(fences):
        k = np.flatnonzero(mine & ~kerbed)
        if len(k):
            ways = shapely.linestrings(np.stack([xy[k], dense[near[k]]], axis=1))
            crossed = shapely.STRtree(list(fences)).query(ways, predicate="intersects")[0]
            mine[k[np.unique(crossed)]] = False
    gj, gi, near = gj[mine], gi[mine], near[mine]
    if not len(gj):
        return done
    level = np.zeros(grid.shape, dtype=np.float32)
    share = np.zeros(grid.shape, dtype=np.float32)
    level[gj, gi], share[gj, gi] = target[near], weight[near]
    done[gj, gi] = True
    # (Where two streets meet, blended over a cell, as _level_across; not where they're
    # at two heights side by side.)
    blur = BLEND / step
    blended = ndimage.gaussian_filter(level, blur) / np.maximum(ndimage.gaussian_filter(done.astype(np.float32), blur), 1e-6)
    lowest = ndimage.minimum_filter(np.where(done, level, np.inf), size=5)
    highest = ndimage.maximum_filter(np.where(done, level, -np.inf), size=5)
    level = np.where(highest - lowest <= SCAN_SEAM, blended, level)
    grid[done] += share[done] * (level[done] - grid[done])
    return done


def _lower_humps(grid, street, streets, bridges, x_of, y_of, step):
    """Lower the humps in car streets under bridges (see HUMP): each street's stretch
    under one of `bridges` (polygons) goes no higher than the straight line between its
    heights HUMP_CLEAR clear of it either side; a dip stays (a street going down under
    a railway). `streets`: (line, half width). Points lowered join `street`. Returns how
    many points it lowered."""
    if not len(bridges) or not len(streets):
        return 0
    tree = STRtree(list(bridges))
    clear = STRtree([b.buffer(HUMP_CLEAR) for b in bridges])
    gx, gy = x_of(0), y_of(0)
    at = lambda xy: _bilinear(grid, (xy[:, 0] - gx) / step, (xy[:, 1] - gy) / step)
    lowered = 0
    for line, half in streets:
        if line.length < step or not len(tree.query(line, predicate="intersects")):
            continue
        d = np.arange(0.0, line.length + 0.01, 1.0)
        xy = shapely.get_coordinates(line.interpolate(d))
        pts = shapely.points(xy)
        under = np.zeros(len(d), dtype=bool)
        under[np.unique(tree.query(pts, predicate="intersects")[0])] = True
        near = np.zeros(len(d), dtype=bool)
        near[np.unique(clear.query(pts, predicate="intersects")[0])] = True
        h = at(xy)
        # Each run of samples under a bridge, out to where the street is clear of all of them.
        k = 0
        while k < len(d):
            if not under[k]:
                k += 1
                continue
            a = k
            while a > 0 and near[a]:
                a -= 1
            b = k
            while b < len(d) - 1 and (near[b] or under[b]):
                b += 1
            k = b + 1
            if d[b] - d[a] > HUMP_SPAN or not (np.isfinite(h[a]) and np.isfinite(h[b])):
                continue
            if near[a] or near[b]:
                # A slip road can start inside the margin of a broad bridge.
                # Trust that end only for a clear, isolated rise that falls
                # back to the same grade on the far side of the crossing.
                if (under[a] or under[b] or near[a] == near[b] or
                        abs(h[b] - h[a]) > 0.06 * (d[b] - d[a]) or
                        not np.any(h[a:b] > max(h[a], h[b]) + 2.0)):
                    continue
            piece = shapely.LineString(xy[a:b + 1])
            area = piece.buffer(half + HUMP_SIDE, cap_style="flat")
            x0, y0, x1, y1 = area.bounds
            ia, ib = max(0, int(np.ceil((x0 - gx) / step))), min(grid.shape[1] - 1, int(np.floor((x1 - gx) / step)))
            ja, jb = max(0, int(np.ceil((y0 - gy) / step))), min(grid.shape[0] - 1, int(np.floor((y1 - gy) / step)))
            if ia > ib or ja > jb:
                continue
            gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
            inside = shapely.contains_xy(area, x_of(gi), y_of(gj))
            gi, gj = gi[inside], gj[inside]
            if not len(gi):
                continue
            along = d[a] + shapely.line_locate_point(piece, shapely.points(x_of(gi), y_of(gj)))
            line_h = np.interp(along, [d[a], d[b]], [h[a], h[b]])
            with np.errstate(invalid="ignore"):
                hump = grid[gj, gi] > line_h + HUMP
            grid[gj[hump], gi[hump]] = line_h[hump]
            street[gj[hump], gi[hump]] = True
            lowered += int(hump.sum())
    return lowered


def _bilinear(grid, u, v):
    """The grid's heights at fractional columns u and rows v; NaN off the grid."""
    h, w = grid.shape
    ok = (u >= 0) & (v >= 0) & (u <= w - 1) & (v <= h - 1)
    u, v = np.clip(u, 0, w - 1.001), np.clip(v, 0, h - 1.001)
    i, j = u.astype(int), v.astype(int)
    fu, fv = u - i, v - j
    out = (grid[j, i] * (1 - fu) + grid[j, i + 1] * fu) * (1 - fv) + (grid[j + 1, i] * (1 - fu) + grid[j + 1, i + 1] * fu) * fv
    return np.where(ok, out, np.nan)


def _retaining(lines, at, dry):
    """The stretches of the walls that hold the ground up: [(points, low)], low = 1 where
    the lower ground is on the left of the line, -1 on its right. `at(points)`: the
    ground's height; `dry(points)`: whether a point is clear of the water."""
    # The survey draws one wall as several lines end to end.
    lines = [shapely.linestrings(c) for c in lines if len(c) > 1]
    if not lines:
        return []
    lines = [shapely.get_coordinates(g) for g in shapely.get_parts(shapely.line_merge(shapely.multilinestrings(lines)))]
    found = []  # per wall line: (points, pieces that are a step, those that surely are, low side of each)
    mids, lows, owners, where = [], [], [], []
    for k, c in enumerate(lines):
        c = _along(c, PIECE)
        d = c[1:] - c[:-1]
        length = np.hypot(d[:, 0], d[:, 1])
        n = np.column_stack([-d[:, 1], d[:, 0]]) / np.maximum(length, 1e-9)[:, None]
        m = (c[1:] + c[:-1]) / 2
        with np.errstate(invalid="ignore"):
            near, far = at(m + n * PROBE) - at(m - n * PROBE), at(m + n * 2 * PROBE) - at(m - n * 2 * PROBE)
            step = (length > 1e-6) & (np.abs(far) < SLOPE * np.abs(near)) & (near * far > 0) & dry(m)
            weak, sure = step & (np.abs(near) >= STEP_WEAK), step & (np.abs(near) >= STEP_MIN)
        low = -np.sign(np.nan_to_num(near))
        found.append((c, weak, sure, low))
        idx = np.flatnonzero(weak)
        mids.append(m[idx]); lows.append(n[idx] * low[idx, None]); owners.append(np.full(len(idx), k)); where.append(idx)
    if not sum(len(m) for m in mids):
        return []
    mids, lows, owners, where = np.concatenate(mids), np.concatenate(lows), np.concatenate(owners), np.concatenate(where)
    # A wall has two faces, each a line of its own: the step is at the lower one.
    for a, b in cKDTree(mids).query_pairs(BESIDE):
        if owners[a] == owners[b]:
            continue
        if (mids[b] - mids[a]) @ lows[a] > 0.15:
            found[owners[a]][1][where[a]] = False
        elif (mids[a] - mids[b]) @ lows[b] > 0.15:
            found[owners[b]][1][where[b]] = False
    runs = []
    for c, weak, sure, low in found:
        k = 0
        while k < len(weak):
            if not weak[k]:
                k += 1
                continue
            e = k
            while e + 1 < len(weak) and weak[e + 1] and low[e + 1] == low[k]:
                e += 1
            pts = c[k:e + 2]
            # A stretch counts from where the step is slight, if somewhere along it it's plain.
            if sure[k:e + 1].any() and np.hypot(*(pts[1:] - pts[:-1]).T).sum() >= RUN_MIN:
                runs.append((pts, int(low[k])))
            k = e + 1
    return runs


def _drawn(lines, at):
    """The walls drawn by hand (terrain_walls.json) as _retaining's stretches: [(line,
    low, True)], low = 1 where the terrain model's ground PROBE out is lower on the line's
    left. A wall the survey misses stands over a street in a cutting, so its terrace goes
    on top (see apply)."""
    out = []
    for line in lines:
        c = _along(shapely.get_coordinates(line), PIECE)
        d = c[1:] - c[:-1]
        n = np.column_stack([-d[:, 1], d[:, 0]]) / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]
        m = (c[1:] + c[:-1]) / 2
        with np.errstate(invalid="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            rise = np.nanmean(at(m + n * PROBE) - at(m - n * PROBE))
        if np.isfinite(rise) and rise:  # (not one outside the area being built)
            out.append((line, int(-np.sign(rise)), True))
    return out


def portal_face(line, at):
    """Where the face over a tunnel's mouth stands (see FACE_RISE), `line` running into
    the tunnel from its portal: (metres along it, negative out of the portal; the road's
    height in front), or None where the ground doesn't rise over the tunnel there."""
    c = shapely.get_coordinates(line)
    u = c[1] - c[0]
    u = u / (np.hypot(*u) or 1)
    s = np.arange(FACE_LOOK[0], min(FACE_LOOK[1], line.length) + 0.5, 1.0)
    inside = shapely.get_coordinates(shapely.line_interpolate_point(line, np.maximum(s, 0.0)))
    xy = np.where(s[:, None] < 0, c[0] + u * s[:, None], inside)
    with np.errstate(invalid="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        h = at(xy)
        back, up = int(FACE_BACK), int(FACE_UP)
        for k in range(back, len(s)):
            base = np.nanmin(h[k - back:k])
            if np.isfinite(base) and h[k] - base >= FACE_FOOT:
                if np.nanmax(h[k:k + up + 1]) - base >= FACE_RISE:
                    return float(s[k]), float(base)
                return None
    return None


def tunnel_portals(ways):
    """The ends of the map's tunnels that come out on the ground (structures' ways, their
    `grade`), for apply's `portals`: (line running in, width, whether it's a way for
    walking and cycling only, whether it's the railway's, whether it comes out straight onto
    a bridge)."""
    out = []
    for w in ways:
        if w["kind"] != "tunnel" or len(w["pts"]) < 2:
            continue
        for end, pts in ((0, w["pts"]), (-1, w["pts"][::-1])):
            if w.get("grade") and w["grade"][end]:
                out.append((shapely.LineString(pts), w["w"], w.get("hw") in WALKS, bool(w.get("rail")), bool(w.get("deck_end", {}).get(end))))
    return out


FACE_OWN = 0.9  # |cos| (25°) between a carriageway and a road tunnel at its mouth for it to be the tunnel's own


def own_lane(lane, line, own, u, walking):
    """Whether a car street's carriageway (`lane`, round its centre line `line`) is the
    tunnel's own road out of its mouth, which a face crosses: one at the mouth (`own`,
    round the face's middle) running on along the tunnel (`u`). A way for walking has
    none: at Kralupská a footway's tunnel passes under the street, 2 m from the face's
    middle, and the face ran across its carriageway as a wall 6 m high (December 2026)."""
    if walking or not lane.intersects(own):
        return False
    # An aligned slip road can pass beside the mouth on the upper bank.
    # Require the centreline itself to reach the bore.
    if not line.intersects(own):
        return False
    s = line.project(own.centroid)
    a = shapely.get_coordinates(line.interpolate(max(0.0, s - 1.0)))[0]
    b = shapely.get_coordinates(line.interpolate(min(line.length, s + 1.0)))[0]
    d = b - a
    return abs(float(np.dot(d, u))) >= FACE_OWN * (float(np.hypot(*d)) or 1.0)


def mouth_zone(line, s, half, at, floor=None):
    """A railway tunnel's mouth as ground of its own (see MOUTH_COVER): (the bore's strip
    from the face, `s` along `line`, in to where the hill covers it; the height the
    ground over it stands at least), or None where the hill is there from the face on.
    `half`: the face's half width; `floor`: the track's height in front, where the ground
    says it."""
    s = max(s, 0.0)
    d = np.arange(s, min(s + MOUTH_IN, line.length) + 0.5, 1.0)
    if len(d) < 3:
        return None
    xy = shapely.get_coordinates(shapely.line_interpolate_point(line, d))
    with np.errstate(invalid="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        h = np.asarray(at(xy), dtype=float)
        if not np.isfinite(h).any():
            return None
        top = float(np.nanmax(h))
    if floor is not None and np.isfinite(floor):
        top = min(top, floor + MOUTH_COVER)
    there = np.flatnonzero(h >= top - MOUTH_NEAR)
    reach = float(d[there[0]] - s) if len(there) else float(d[-1] - s)
    if reach < 1.0:
        return None
    # The strip stands where the ground has come up FACE_RISE over the track and stops
    # climbing, not at the highest further in: Libeň's shorter bore runs 17 m under a bank
    # 4 m over its track before the embankment 2 m higher, and its strip stood at the
    # embankment's height all the way, a wall 1.5 m high along it up on the bank.
    low = np.fmin.accumulate(np.where(np.isfinite(h), h, np.inf))
    if floor is not None and np.isfinite(floor):
        low = np.minimum(low, floor)
    for k in range(len(h) - 1):
        ahead = h[k:k + MOUTH_FLAT + 1]
        if np.isfinite(h[k]) and h[k] - low[k] >= FACE_RISE and np.nanmax(ahead) - h[k] <= MOUTH_LEVEL:
            # (The bank's highest, to where the ground climbs on: its hollows would step
            # the strip down from the ground beside it.)
            on = np.flatnonzero(h[k:] - h[k] > 2 * MOUTH_LEVEL)
            top = min(top, float(np.nanmax(h[k:k + int(on[0])] if len(on) else h[k:])))
            break
    strip = substring(line, s, s + reach).buffer(half, cap_style="flat")
    return (strip, top) if not strip.is_empty else None


def _faces(portals, at, floors=(), streets=(), zones=None):
    """The walls across the tunnels' mouths (see FACE_RISE): [(line, low, road, own)], as
    _drawn's, the road on the lower side; `road`: a road tunnel's, not a footway's; `own`:
    its own carriageway out of the mouth (`own_lane`), the only street whose points behind
    the face take the top's heights, or None. `portals`: (line, width), each line running
    into its tunnel from where it comes out on the ground, local metres; `streets`: the
    car streets as (line, half width), where a face stops. `zones`: a list that takes
    each face's mouth_zone, or None, in step with the faces."""
    floors = [f for f in floors if not f.is_empty]
    kept = [(line, half) for line, half in streets if half > 0 and line.length > 0]
    lanes = [line.buffer(half, cap_style="flat") for line, half in kept]
    lane_tree = STRtree(lanes) if lanes else None
    out = []
    for line, width, *kind in portals:
        walk, rail, deck = (kind + [False, False, False])[:3]
        if line.length < 2 or any(f.distance(shapely.Point(line.coords[0])) < FACE_FLOOR for f in floors):
            continue
        # (Straight off a bridge, the ground in front is the street under the deck and says
        # nothing of the track: the face stands at the map's portal.)
        face = (FACE_IN, np.nan) if deck else portal_face(line, at)
        if face is None:
            continue
        s, road = max(face[0], min(FACE_IN, line.length / 2)), face[1]
        c = shapely.get_coordinates(line)
        u = c[1] - c[0]
        u = u / (np.hypot(*u) or 1)
        if s < 0:
            p = c[0] + u * s
        else:
            p = shapely.get_coordinates(line.interpolate(s))[0]
            ahead = shapely.get_coordinates(line.interpolate(min(s + 1.0, line.length)))[0] \
                - shapely.get_coordinates(line.interpolate(max(s - 1.0, 0.0)))[0]
            u = ahead / (np.hypot(*ahead) or 1)
        # Across the way, its left facing out of the tunnel (low = 1).
        d, half = np.array([-u[1], u[0]]), width / 2 + FACE_SIDE
        own = shapely.Point(p).buffer(width / 2 + 0.5)
        reach = []
        for sign in (-1, 1):
            if rail:
                # A railway's face is as wide as its bore: its mouth often opens beside other
                # tracks on their embankment, and run on across them, the face put the main
                # line's bridge north of Vysočany's tunnels 4.5 m down, its end on the cutting.
                reach.append(half)
                continue
            r = np.arange(half + 1.0, half + FACE_WIDE + 0.5, 1.0)
            q = p + sign * d * r[:, None]
            with np.errstate(invalid="ignore"), warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                behind = at(q + u * FACE_PROBE)
                ok = (behind - road >= FACE_RISE) & (behind - at(q - u * FACE_PROBE) >= FACE_DROP)
            if lane_tree is not None:
                pts = shapely.points(q)
                hit, which = lane_tree.query(pts, predicate="within")
                for k, o in zip(hit, which):
                    if not own_lane(lanes[o], kept[o][0], own, u, bool(walk)):
                        ok[k] = False
            stop = np.flatnonzero(~ok)
            reach.append(float(r[stop[0]] - 1.0) if len(stop) else half + FACE_WIDE)
        face = shapely.LineString([p - d * reach[0], p + d * reach[1]])
        # (Not a railway's: it has no street of its own, and one over its portal is on the hill.)
        if lane_tree is not None and not rail:
            # (Its middle, the tunnel's width and FACE_SIDE either side, too.)
            stops = [lanes[o] for o in lane_tree.query(face, predicate="intersects")
                     if not own_lane(lanes[o], kept[o][0], own, u, bool(walk))]
            if stops:
                stops = shapely.union_all(stops)
                if stops.contains(shapely.Point(p)):
                    continue
                parts = [g for g in shapely.get_parts(face.difference(stops)) if g.length > 0]
                if not parts:
                    continue
                face = min(parts, key=lambda g: g.distance(shapely.Point(p)))
        walking = bool(walk)
        # mark() protects round end caps too. Include the same cap here or
        # it bites a semicircular hole out of the face behind the portal.
        mine = [kept[o][0].buffer(kept[o][1]) for o in lane_tree.query(own, predicate="intersects")
                if own_lane(lanes[o], kept[o][0], own, u, walking)] if lane_tree is not None and not rail else []
        mine = shapely.union_all(mine) if mine else None
        if mine is not None:
            # (Less any other car street over it: one crossing the mouth's top, as
            # Komořanská over the Komořany tunnel, keeps its ground.)
            others = [lanes[o] for o in lane_tree.query(mine, predicate="intersects")
                      if not own_lane(lanes[o], kept[o][0], own, u, walking)]
            if others:
                mine = mine.difference(shapely.union_all(others))
                mine = None if mine.is_empty else mine
        out.append((face, 1, not walking, mine))
        if zones is not None:
            zones.append(mouth_zone(line, s, width / 2 + MOUTH_SIDE, at, None if deck else road) if rail else None)
    return out


def _mouth_tracks(portals, tracks, on=False):
    """The railway's tracks out of its tunnels' mouths: [(the track's points a metre apart
    from the mouth out, RAIL_CUT_RUN at most; the way out at each; the track's index in
    `tracks`)]. `on`: past the track's end along the one that carries on from it. `portals`: tunnel_portals'; `tracks`: lines over a metre long."""
    if not len(tracks):
        return []
    tree = STRtree(tracks)
    out = []
    for line, _, _, rail, *_ in portals:
        if not rail or line.length < 2:
            continue
        mouth, inside = shapely.Point(line.coords[0]), line.interpolate(min(10.0, line.length))
        for k in tree.query(mouth.buffer(RAIL_CUT_AT), predicate="intersects"):
            track = tracks[k]
            u0 = track.project(mouth)
            # Out of the tunnel: the way along the track that leaves the bore.
            for way in (1, -1):
                probe = track.interpolate(min(max(u0 + way * 8.0, 0.0), track.length))
                if probe.distance(inside) <= mouth.distance(inside) + 4.0:
                    continue
                us = u0 + way * np.arange(0.0, RAIL_CUT_RUN + 1e-6, 1.0)
                us = us[(us >= 0) & (us <= track.length)]
                if len(us) < 2:
                    continue
                c = shapely.get_coordinates(shapely.line_interpolate_point(track, us))
                # (On along the track that carries on from this one's end: the map cuts
                # a track where its bridge starts.)
                at_k = k
                while on and len(c) < RAIL_CUT_RUN:
                    end = shapely.Point(tracks[at_k].coords[-1 if way == 1 else 0])
                    more = [(q, w) for q in tree.query(end.buffer(0.3), predicate="intersects") if q != at_k
                            for w, e in ((1, 0), (-1, -1)) if end.distance(shapely.Point(tracks[q].coords[e])) < 0.3]
                    if len(more) != 1:
                        break
                    at_k, way = more[0]
                    us = np.arange(1.0, RAIL_CUT_RUN - len(c) + 1e-6, 1.0)
                    us = us[us <= tracks[at_k].length]
                    if not len(us):
                        break
                    c = np.vstack([c, shapely.get_coordinates(shapely.line_interpolate_point(tracks[at_k], us if way == 1 else tracks[at_k].length - us))])
                ahead = np.gradient(c, axis=0)  # (the way out, whichever way the track is drawn)
                out.append((c, ahead / np.maximum(np.hypot(ahead[:, 0], ahead[:, 1]), 1e-9)[:, None], int(k)))
    return out


def _rail_clear(portals, tracks):
    """The ground RAIL_CLEAR either side of the tracks that run out of the railway's mouths,
    or None."""
    tracks = [t for t in tracks if t.length > 1]
    runs = [shapely.LineString(c) for c, _, _ in _mouth_tracks(portals, tracks, on=True) if len(c) > 1]
    return shapely.union_all([r.buffer(RAIL_CLEAR, cap_style="flat") for r in runs]) if runs else None


def _joined(a, b):
    """Two mouths' terraces as one (MOUTH_JOIN), the gap between them closed. With square
    corners: closed round, the corner where a track's cutting meets the face over the
    next bore was an arc of MOUTH_JOIN's radius, nearly the cutting's half width, and
    half the mouth had the cutting's wall across it (Libeň)."""
    return a.union(b).buffer(MOUTH_JOIN, join_style="mitre", mitre_limit=2).buffer(-MOUTH_JOIN, join_style="mitre", mitre_limit=2)


def _stand(grid, terrace, tops):
    """Each lattice point of a terrace in `tops` ({label: a height}) at that height at
    least, in place: the points raised. `terrace`: the points' labels, 0 for none."""
    of = np.full(int(terrace.max()) + 1 if terrace.size else 1, -np.inf)
    for label, t in tops.items():
        if label < len(of) and np.isfinite(t):
            of[label] = t
    with np.errstate(invalid="ignore"):
        under = (terrace > 0) & (grid < of[terrace])
    grid[under] = of[terrace][under]
    return int(under.sum())


def _off_tracks(zones, clear):
    """The mouths' own ground (`zones`, mouth_zone's) off the tracks that run out of the
    other mouths beside them (`clear`, see RAIL_CLEAR)."""
    if clear is None:
        return list(zones)
    out = []
    for z in zones:
        if z is not None and z[0].intersects(clear):
            parts = [g for g in shapely.get_parts(z[0].difference(clear)) if g.geom_type == "Polygon" and g.area >= 4.0]
            z = (max(parts, key=lambda g: g.area), *z[1:]) if parts else None
        out.append(z)
    return out


def _rail_cuttings(portals, tracks, decks, at, zones=()):
    """Walls along the railway's cutting out of a tunnel's mouth (see RAIL_CUT):
    [(line, low, True)], as _cuttings', the track on the lower side. `portals`:
    tunnel_portals'; `tracks`: the railway's tracks, `decks`: its bridges, as lines; `zones`: the mouths'
    own ground (mouth_zone), whose face is the wall where it stands beside a track."""
    tracks = [t for t in tracks if t.length > 1]
    if not tracks:
        return []
    tree = STRtree(tracks)
    deck = shapely.union_all([d.buffer(RAIL_CUT_DECK) for d in decks]) if len(decks) else None
    if deck is not None:
        shapely.prepare(deck)
    own = shapely.union_all([z[0].buffer(0.5) for z in zones if z is not None]) if any(z is not None for z in zones) else None
    out = []
    for c, ahead, k in _mouth_tracks(portals, tracks):
        if deck is not None:
            on = shapely.contains_xy(deck, c[:, 0], c[:, 1])
            if on.any():
                c, ahead = c[:int(np.argmax(on))], ahead[:int(np.argmax(on))]
        if len(c) < RUN_MIN:
            continue
        n = np.column_stack([-ahead[:, 1], ahead[:, 0]])
        with np.errstate(invalid="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            middle = at(c)
            for side in (1, -1):
                edge = c + n * side * RAIL_CUT_OUT
                good = at(edge + n * side * RAIL_CUT_PROBE) - middle >= CUT_RISE
                if own is not None:
                    good &= ~shapely.contains_xy(own, edge[:, 0], edge[:, 1])
                # (Not between two tracks of one cutting.)
                near = tree.query(shapely.points(edge), predicate="dwithin", distance=RAIL_CUT_OUT - 0.5)
                for q, o in zip(*near):
                    if o != k:
                        good[q] = False
                stop = np.flatnonzero(~good)
                # From the mouth: the first run, starting within a few metres of it.
                first = int(np.argmax(good)) if good.any() else len(good)
                if first > RAIL_CUT_AT + 4:
                    continue
                stop = stop[stop > first]
                last = int(stop[0]) if len(stop) else len(good)
                if last - first < RUN_MIN:
                    continue
                run = edge[first:last]
                if first == 0:
                    # (From the face, which stands FACE_IN inside the mouth: the corner
                    # between the two was a ramp.)
                    run = np.vstack([run[0] - ahead[0] * FACE_IN, run])
                wall = shapely.LineString(run)
                if wall.is_valid and wall.length > 1:
                    out.append((wall, -side, True))
    return out


CROSS_PAST = 12.0  # m: how far past a mouth wall's reach a street crossing over it is read for its level
CROSS_NEAR = 3.0  # m: a point on a carriageway this near a street's is that street's


def _crossing_level(line, low, p, below, mine, lane_tree, lane_lines, at, reach):
    """For the points beside a road tunnel's face (`p`): the level of the car street
    crossing over the tunnel that each lies on, on the top's side (not `below`, not the
    tunnel's own, `mine`; `below` also marks the points off the car streets), from its heights now (`at`) along its centre line between `reach`
    and `reach` + CROSS_PAST from the face, on the top's side or past its ends: a straight
    line fitted to them,
    read where the point is along the street (a street climbing away from the mouth isn't
    flattened), and no higher than their median. NaN elsewhere, and where the street has too little of it there."""
    level = np.full(len(p), np.nan)
    pick = ~below & ~mine
    if not pick.any():
        return level
    # (Within a few metres of its middle line's carriageway: the surveyed kerbs are often
    # wider than the map's width for it.)
    k, o = lane_tree.query(shapely.points(p[pick]), predicate="dwithin", distance=CROSS_NEAR)
    where = np.flatnonzero(pick)
    fits = {}
    for kk, oo in zip(k, o):
        if oo not in fits:
            fits[oo] = None
            ls = lane_lines[oo]
            t = np.linspace(0, ls.length, max(2, int(ls.length) + 1))
            q = shapely.get_coordinates(shapely.line_interpolate_point(ls, t))
            qp = shapely.points(q)
            d, u = shapely.distance(line, qp), shapely.line_locate_point(line, qp)
            foot = shapely.get_coordinates(shapely.line_interpolate_point(line, u))
            ahead = shapely.get_coordinates(shapely.line_interpolate_point(line, np.minimum(u + 0.1, line.length))) \
                - shapely.get_coordinates(shapely.line_interpolate_point(line, np.maximum(u - 0.1, 0)))
            side = np.sign(ahead[:, 0] * (q - foot)[:, 1] - ahead[:, 1] * (q - foot)[:, 0])
            # (Past the face's ends either side, too: a street over the tunnel runs along
            # its face as often as away from it.)
            beside = (u > 1e-6) & (u < line.length - 1e-6)
            far = (d > reach) & (d <= reach + CROSS_PAST) & (~beside | (side == -low))
            if far.sum() >= 3:
                with np.errstate(invalid="ignore"), warnings.catch_warnings():
                    warnings.simplefilter("ignore", RuntimeWarning)
                    hf = at(q[far])
                good = ~np.isnan(hf)
                if good.sum() >= 3:
                    fits[oo] = (ls, np.polyfit(t[far][good], hf[good], 1), float(np.median(hf[good])))
        if fits[oo] is not None:
            ls, c, mid = fits[oo]
            i = where[kk]
            # (No higher than its middle height there: a line through a few odd heights,
            # where the street meets another, tilts.)
            v = min(float(np.polyval(c, ls.project(shapely.Point(p[i])))), mid)
            # (Where two streets meet, the lower: the tunnel's own reads the top past the face.)
            level[i] = v if np.isnan(level[i]) else min(level[i], v)
    return level


def _floor_fit(floor, xs, ys, hs):
    """A listed floor's height as a straight line along its longest side, fitted to its
    lattice points' heights `hs` (their middle value where too few or too short to fit):
    `(xs, ys) -> heights`."""
    ok = np.isfinite(hs)
    middle = float(np.nanmedian(hs)) if ok.any() else np.nan
    box = shapely.get_coordinates(floor.minimum_rotated_rectangle)[:4]
    sides = np.diff(np.vstack([box, box[:1]]), axis=0)
    u = sides[int(np.argmax(np.hypot(*sides.T)))]
    u = u / (np.hypot(*u) or 1)
    along = lambda x, y: np.asarray(x) * u[0] + np.asarray(y) * u[1]  # noqa: E731
    t = along(xs, ys)[ok]
    if ok.sum() < 3 or np.ptp(t) < 2 * FLOOR_FIT:
        return lambda x, y: np.full(np.shape(x), middle)
    # (Least absolute deviations by reweighting: a point by a house is far off the line.)
    w = np.ones(len(t))
    for _ in range(10):
        b, a = np.polyfit(t, hs[ok], 1, w=w)
        w = 1.0 / np.maximum(np.abs(hs[ok] - (a + b * t)), 0.05)
    return lambda x, y: a + b * along(x, y)


def _cuttings(ways, streets, at):
    """Walls along the car streets passing under a bridge in a cutting (see CUT_RISE):
    [(line, low, True)], as _drawn's, the street on the lower side. `ways`: the map's
    bridges as (line, width); `streets`: the car streets on the ground as (line, half
    width), local metres."""
    streets = [(line, half) for line, half in streets if half > 0]
    if not ways or not streets:
        return []
    line_tree = STRtree([line for line, _ in streets])
    lanes = [line.buffer(half) for line, half in streets]
    lane_tree = STRtree(lanes)
    decks = [line.buffer(width / 2, cap_style="flat") for line, width in ways]
    deck_tree = STRtree(decks)
    out = []
    for k, (street, half) in enumerate(streets):
        spans = []  # (from, to) along the street: under a deck it crosses
        for b in deck_tree.query(street, predicate="intersects"):
            for part in shapely.get_parts(street.intersection(decks[b])):
                if part.geom_type != "LineString" or part.length < 0.5:
                    continue
                bridge = ways[b][0]
                (x0, y0), (x1, y1) = part.coords[0], part.coords[-1]
                m = bridge.project(shapely.Point((x0 + x1) / 2, (y0 + y1) / 2))
                a, c = bridge.interpolate(max(0.0, m - 1.0)), bridge.interpolate(min(bridge.length, m + 1.0))
                dx, dy = c.x - a.x, c.y - a.y
                if abs((x1 - x0) * dx + (y1 - y0) * dy) >= np.cos(np.pi / 6) * np.hypot(x1 - x0, y1 - y0) * np.hypot(dx, dy):
                    continue  # (along the bridge, not under it)
                u = sorted(street.project(shapely.Point(q)) for q in (part.coords[0], part.coords[-1]))
                spans.append((u[0], u[1]))
        if not spans:
            continue
        lo_u, hi_u = max(0.0, min(a for a, _ in spans) - CUT_RUN), min(street.length, max(b for _, b in spans) + CUT_RUN)
        n_pieces = int(np.ceil((hi_u - lo_u) / PIECE))
        if n_pieces < 1:
            continue
        edges = np.linspace(lo_u, hi_u, n_pieces + 1)
        mids = (edges[1:] + edges[:-1]) / 2
        c = shapely.get_coordinates(shapely.line_interpolate_point(street, mids))
        ahead = shapely.get_coordinates(shapely.line_interpolate_point(street, np.minimum(mids + 0.5, street.length))) \
            - shapely.get_coordinates(shapely.line_interpolate_point(street, np.maximum(mids - 0.5, 0)))
        n = np.column_stack([-ahead[:, 1], ahead[:, 0]]) / np.maximum(np.hypot(ahead[:, 0], ahead[:, 1]), 1e-9)[:, None]
        under = np.array([any(a - PIECE <= m <= b + PIECE for a, b in spans) for m in mids])
        with np.errstate(invalid="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            middle = at(c)
            for side in (1, -1):
                off = half + CUT_OUT
                rise = at(c + n * side * (off + PROBE)) - middle
                good = rise >= CUT_RISE
                # Not where another car street's middle crosses the wall's piece, nor on
                # the lane of one that doesn't meet this one. (The street's own next piece
                # of way, drawn on from its end, does neither.)
                joined = set(line_tree.query(street, predicate="intersects"))
                for q in np.flatnonzero(good):
                    a, b = edges[q], edges[q + 1]
                    piece = shapely.LineString([street.interpolate(a), street.interpolate(b)]).offset_curve(side * off)
                    if piece.is_empty or any(o != k for o in line_tree.query(piece, predicate="intersects")) \
                            or any(o not in joined for o in lane_tree.query(piece, predicate="intersects")):
                        good[q] = False
                # The runs of good pieces that reach a deck.
                q = 0
                while q < len(good):
                    if not good[q]:
                        q += 1
                        continue
                    r = q
                    while r + 1 < len(good) and good[r + 1]:
                        r += 1
                    if under[q:r + 1].any() and edges[r + 1] - edges[q] >= RUN_MIN:
                        us = np.arange(edges[q], edges[r + 1] + 1e-6, 1.0)
                        cc = shapely.get_coordinates(shapely.line_interpolate_point(street, us))
                        aa = shapely.get_coordinates(shapely.line_interpolate_point(street, np.minimum(us + 0.5, street.length))) \
                            - shapely.get_coordinates(shapely.line_interpolate_point(street, np.maximum(us - 0.5, 0)))
                        nn = np.column_stack([-aa[:, 1], aa[:, 0]]) / np.maximum(np.hypot(aa[:, 0], aa[:, 1]), 1e-9)[:, None]
                        line = shapely.LineString(cc + nn * side * off)
                        if line.is_valid and line.length > 1:
                            out.append((line, -side, True))  # the street on the wall's right when it's on the left
                    q = r + 1
    return out


def _no_steeper(grid, free, rise, rounds=400):
    """Lower the points `free` of `grid` (in place) until none is more than `rise` above
    a neighbour (its diagonal ones √2 times that); how many it lowered."""
    rows, cols = np.nonzero(free)
    if not len(rows):
        return 0
    ja, jb, ia, ib = max(rows.min() - 1, 0), rows.max() + 2, max(cols.min() - 1, 0), cols.max() + 2
    g, f = grid[ja:jb, ia:ib], free[ja:jb, ia:ib]
    g0 = g.copy()
    big = np.where(np.isnan(g), np.inf, g)
    for _ in range(rounds):
        low = big.copy()
        for dj, di, c in ((0, 1, 1), (0, -1, 1), (1, 0, 1), (-1, 0, 1), (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)):
            shifted = np.full_like(big, np.inf)
            shifted[max(dj, 0):big.shape[0] + min(dj, 0), max(di, 0):big.shape[1] + min(di, 0)] = \
                big[max(-dj, 0):big.shape[0] + min(-dj, 0), max(-di, 0):big.shape[1] + min(-di, 0)]
            np.minimum(low, shifted + rise * c, out=low)
        down = f & (low < big - 1e-3)
        if not down.any():
            break
        big[down] = low[down]
    g[f] = np.where(np.isinf(big[f]), g[f], big[f])
    return int((f & (g < g0 - 1e-3)).sum())


def level_water(level, wet, step, weir=None):
    """The water's heights (`level` at the lattice points `wet`) lying as water does.
    Wide water (POOL_WIDE or more from the bank) is a pool: joined through other wide
    water, no point of it is higher than the lowest, give or take POOL_FALL for every
    metre between them. `weir`: the points at a weir, which part the pools (and keep
    the heights they have). So do narrows: a lock, a sluice, the gap past a weir's end.
    Narrow water then is no higher than the pool it runs into, give or take STREAM_FALL
    a metre (a brook, a mill race and the water in a lock keep their fall; the ramp the
    terrain model has along a bank goes). Returns the new heights and how many points
    came down by more than a decimetre."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import dijkstra

    free = wet & ~weir if weir is not None else wet
    if not free.any():
        return level, 0
    wide = free & (ndimage.distance_transform_edt(wet) * step >= POOL_WIDE)
    h, w = wet.shape

    def lowest(nodes, into, fall, heights, sources=None):
        """Each of `nodes` at the lowest height reaching it from any of them (of
        `sources`, if given) along steps that end on `into`, gaining `fall` a metre."""
        count = int(nodes.sum())
        ids = np.full(wet.shape, -1, dtype=np.int64)
        ids[nodes] = np.arange(count)
        rows, cols, costs = [], [], []
        for dj, di in ((0, 1), (1, 0), (1, 1), (1, -1)):
            a = (slice(0, h - dj), slice(max(0, -di), w - max(0, di)))
            b = (slice(dj, h), slice(max(0, di), w + min(0, di)))
            cost = fall * step * float(np.hypot(dj, di))
            for src, dst in ((a, b), (b, a)):
                ok = (ids[src] >= 0) & (ids[dst] >= 0) & into[dst]
                rows.append(ids[src][ok])
                cols.append(ids[dst][ok])
                costs.append(np.full(int(ok.sum()), cost))
        # One more point, joined to every other by that point's own height: the shortest
        # way from it to a point is the lowest height that reaches the point.
        base = float(heights[nodes].min())
        start = ids[sources] if sources is not None else np.arange(count)
        rows.append(np.full(len(start), count))
        cols.append(start)
        costs.append(heights[nodes].astype(np.float64)[start] - base + 1e-6)
        graph = coo_matrix((np.concatenate(costs), (np.concatenate(rows), np.concatenate(cols))), shape=(count + 1, count + 1)).tocsr()
        out = heights.copy()
        out[nodes] = np.minimum(heights[nodes], dijkstra(graph, directed=True, indices=count)[:count] + base)
        return out

    out = level
    if wide.any():
        # A pool's level is what most of it has. Its lowest points are the water running
        # off at a weir's end, into a lock or a sluice: they stay as they are, and the
        # rest of the pool doesn't come down to them.
        pools, count = ndimage.label(wide, structure=np.ones((3, 3)))
        which, heights = pools[wide], level[wide]
        order = np.lexsort((heights, which))
        first = np.searchsorted(which[order], np.arange(1, count + 1))
        size = np.bincount(which, minlength=count + 1)[1:]
        usual = heights[order][first + (size * POOL_LOWEST).astype(np.int64)]
        typical = np.zeros(wet.shape, dtype=bool)
        typical[wide] = heights >= usual[which - 1] - 0.05
        out = lowest(wide, wide, POOL_FALL, out, typical)
    out = lowest(free, free & ~wide, STREAM_FALL, out)
    return out, int((level[free] - out[free] > 0.1).sum())


def weir_points(weirs, shape, x_of, y_of, step):
    """The lattice points within WEIR_BAND of a weir. `weirs`: their lines as the tiles
    have them, cut at the tiles' edges. OSM often stops a weir's line either side of a
    sluice for rafts and canoes, which is no way round the weir for the water's level:
    the loose ends of two pieces within SLUICE of each other are joined."""
    out = np.zeros(shape, dtype=bool)
    weirs = [np.asarray(w, dtype=float) for w in weirs if len(w) > 1]
    if not weirs:
        return out
    ends = np.array([w[k] for w in weirs for k in (0, -1)])
    piece = np.repeat(np.arange(len(weirs)), 2)
    tree = cKDTree(ends)
    loose = [k for k in range(len(ends)) if all(piece[m] == piece[k] for m in tree.query_ball_point(ends[k], 1.0))]
    for k in loose:
        others = [m for m in loose if piece[m] != piece[k]]
        if others:
            d = np.hypot(*(ends[others] - ends[k]).T)
            if d.min() < SLUICE:
                weirs.append(np.array([ends[k], ends[others[int(d.argmin())]]]))
    r = int(np.ceil(WEIR_BAND / step)) + 1
    for w in weirs:
        along = _along(w)
        tree = cKDTree(along)
        ia, ib = int((along[:, 0].min() - x_of(0)) / step) - r, int((along[:, 0].max() - x_of(0)) / step) + r + 1
        ja, jb = int((along[:, 1].min() - y_of(0)) / step) - r, int((along[:, 1].max() - y_of(0)) / step) + r + 1
        ia, ib, ja, jb = max(0, ia), min(shape[1] - 1, ib), max(0, ja), min(shape[0] - 1, jb)
        if ia > ib or ja > jb:
            continue
        gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
        d, _ = tree.query(np.column_stack([x_of(gi.ravel()), y_of(gj.ravel())]))
        out[ja:jb + 1, ia:ib + 1] |= (d <= WEIR_BAND).reshape(gi.shape)
    return out


def deck_shape(way):
    """A bridge way's deck as apply's `bridges` takes it. One of IPR's decks the map has as
    ground (structures.ipr_bridges) without its abutments (see cut_shape): the street's
    surveyed kerbs there are the street's, not the deck's, and dropped as the deck's they
    left the lattice the hollow's heights at Strakonická's deck end."""
    line = shapely.LineString(way["pts"])
    if not way.get("ipr"):
        return line.buffer(way["w"] / 2)
    if line.length > 3 * IPR_ABUTMENT:
        line = substring(line, IPR_ABUTMENT, line.length - IPR_ABUTMENT)
    return line.buffer(way["w"] / 2, cap_style="flat")


def cut_shape(way):
    """A cut bridge way (structures.cuttings, ipr_bridges) as apply's `cuts` takes it: its
    deck, and for one of IPR's decks the pair with how far round it counts as under it."""
    line = shapely.LineString(way["pts"])
    if not way.get("ipr"):
        return line.buffer(way["w"] / 2)
    # Not under its last IPR_ABUTMENT metres: the deck rests on its abutment there, the
    # ground at the street's height. Cut up to the end, the lattice's slope down into the
    # hollow began a cell out from the deck, holes in the street before it, and the game
    # stood a parapet across the street at the deck's end (Strakonická).
    if line.length > 3 * IPR_ABUTMENT:
        line = substring(line, IPR_ABUTMENT, line.length - IPR_ABUTMENT)
    return line.buffer(way["w"] / 2, cap_style="flat"), line.buffer(way["w"] / 2 + UNDER_BRIDGE, cap_style="flat")


def ground_water(water, over, cuts):
    """Exclude surface streets, except where IPR puts them on a deck above the channel."""
    dry = shapely.union_all(shapely.make_valid(np.array(over, dtype=object)), grid_size=0.01)
    # Only IPR cuts carry a second shape, the hollow without the abutments.
    # This includes the pavement beside each carriageway on Poděbradská.
    hollows = [c[1] for c in cuts if isinstance(c, tuple) and water.intersects(c[1])]
    if hollows:
        dry = dry.difference(shapely.union_all(hollows))
    return water.difference(dry)


def apply(area, bbox, to_local, tiles, N, step, gx0, gy0, water, boxes, roads=(), tunnels=(), keep=(), carriageways=(), streets=(), no_feather=False, no_shoulder=True, cut_streets=False, weirs=(), unknown=None, valley_smooth=True, bridges=(), drawn=(), floors=(), level_across=True, cuts=(), sharp=False, scan=None, sunk_kerbs=True, scan_levels=True, bridge_ends=(), bridge_ways=(), street_sides=None, scan_streets=True, portals=(), rail_tracks=(), rail_decks=()):
    """Correct the tiles' lattices in place (see the top of the file). Works on arrays
    over the whole area (a few GB for `praha`). `tiles`: {(i, j):
    (N + 1) x (N + 1) heights}, the lattice of tile (i, j) starting at point (i * N, j * N);
    `water`: the water's polygons in local metres; `boxes`: each tile's box; `roads`: the
    streets and paths on the ground in the tiles with water; `tunnels`: the map's tunnels
    and underpasses as (line, width); `carriageways`: those of `roads` that cars drive on;
    `streets`: every car street on the ground as (line, half its width between the kerbs); `keep`: places looked at by hand where the terrain
    model does better left as it is (terrain_keep.json), as polygons. Returns what it changed, for
    the log, with "labels" (each tile's lattice of labels) and "terraces" (each tile's
    terraces: their label and outline; and under label 1 its water, where that's not
    simply the map's: see below). `weirs`: the map's weirs as lines; `unknown`: {(i, j):
    which of the tile's points the terrain model had nothing for}; `drawn`: walls the
    survey misses (terrain_walls.json), as lines in local metres; `floors`: the streets'
    floors at underpasses' mouths (terrain_floors.json), as polygons in local metres; `bridge_ends`: where the
    map's bridges come down to the ground (`bridge_ends()`), local metres; `bridge_ways`:
    the map's bridges as (line, width), for the walls of the streets in cuttings under them
    (CUT_RISE); `portals`: the tunnels' ends on the ground as (line, width), each line
    running into its tunnel, for the walls across their mouths (FACE_RISE). `sharp` (prototype):
    the lattice is a laser scan's, which has the streets right; the survey only says
    where the streets, walls and water are, and gives no street its heights."""
    ramp = Reach(sharp)
    counts = {}
    if sharp:
        level_across, no_feather = False, True
    polys, lines, walls = survey(area, bbox)
    if DENSE_WALLS and bbox is not None:  # (not in the tests' made-up ground)
        # (And the walls the survey hasn't, from IPR's dense model: dense_walls.py.)
        import dense_walls  # (here: it reads the sheets through ipr_terrain, which imports this)
        to_krovak = Transformer.from_crs("EPSG:4326", "EPSG:5514", always_xy=True)
        cx, cy = to_krovak.transform([bbox[0], bbox[0], bbox[2], bbox[2]], [bbox[1], bbox[3], bbox[1], bbox[3]])
        extra = dense_walls.walls((min(cx) - 60, min(cy) - 60, max(cx) + 60, max(cy) + 60), walls)
        extra = [np.column_stack(to_local.transform(w[:, 0], w[:, 1])) for w in extra]
        walls = [np.column_stack(to_local.transform(w[:, 0], w[:, 1])) for w in walls]
        extra = dense_walls.off_streets(extra, streets)
        counts["dense_walls"] = len(extra)
    else:
        walls = [np.column_stack(to_local.transform(w[:, 0], w[:, 1])) for w in walls]
        extra = []
    polys = shapely.transform(np.array(polys, dtype=object), lambda c: np.column_stack(to_local.transform(c[:, 0], c[:, 1])))

    # One array over the area; neighbouring tiles share their edge points.
    i0, j0 = min(k[0] for k in tiles) * N, min(k[1] for k in tiles) * N
    i1, j1 = max(k[0] for k in tiles) * N + N, max(k[1] for k in tiles) * N + N
    grid = np.full((j1 - j0 + 1, i1 - i0 + 1), np.nan, dtype=np.float32)
    for (i, j), arr in tiles.items():
        grid[j * N - j0:j * N - j0 + N + 1, i * N - i0:i * N - i0 + N + 1] = arr
    bare = grid.copy()
    x_of = lambda i: gx0 + (i + i0) * step  # noqa: E731
    y_of = lambda j: gy0 + (j + j0) * step  # noqa: E731
    at_bare = lambda p: _bilinear(bare, (p[:, 0] - x_of(0)) / step, (p[:, 1] - y_of(0)) / step)  # noqa: E731
    reach = int(round(SUNK_REACH / step))
    lowest = ndimage.minimum_filter(np.where(np.isnan(bare), np.inf, bare), size=2 * reach + 1)

    def at_lowest(p):
        gi, gj = np.round((p[:, 0] - x_of(0)) / step), np.round((p[:, 1] - y_of(0)) / step)
        inside = (gi >= 0) & (gi < lowest.shape[1]) & (gj >= 0) & (gj < lowest.shape[0])
        out = np.full(len(p), np.nan)
        out[inside] = lowest[gj[inside].astype(int), gi[inside].astype(int)]
        return out
    shelter = [shape.buffer(UNDER_BRIDGE) for shape in bridges] + [line.buffer(w / 2 + UNDER_SIDE) for line, w in tunnels]
    shelter_tree = STRtree(shelter) if shelter else None

    def spared(p):
        out = np.zeros(len(p), dtype=bool)
        if shelter_tree is not None:
            out[np.unique(shelter_tree.query(shapely.points(p), predicate="intersects")[0])] = True
        return out
    points, rejected = _survey_points(lines, to_local, at_bare, at_lowest, scan, counts, spared)
    pts = points[:, :2]
    scan_here = _scan_local(scan, to_local) if scan_levels else None
    aloft, decked, at_end = _on_decks(points, bridges, scan_here, bridge_ends)
    sunk, tunnelled, over_tunnel = _sunk_in_tunnels(points, tunnels if sunk_kerbs else (), grid.shape, x_of, y_of, step, aloft, streets)
    over_any, carried_any = np.zeros(len(points), dtype=bool), np.zeros(len(points), dtype=bool)
    deck_tree = STRtree(list(bridges)) if scan_here is not None and len(bridges) else None
    end_tree = cKDTree(np.asarray(bridge_ends, dtype=float)) if scan_here is not None and len(bridge_ends) else None

    # Streets: each surface from the surveyed points along its own edge.
    edges = STRtree(shapely.boundary(polys))
    owner, point = edges.query(shapely.points(pts), predicate="dwithin", distance=ON_EDGE)[::-1]
    order = np.argsort(owner, kind="stable")
    owner, point = owner[order], point[order]
    starts = np.flatnonzero(np.r_[True, owner[1:] != owner[:-1]]) if len(owner) else np.empty(0, dtype=int)
    surfaces = street_points = two_levels = 0
    # The lattice points under one of the map's bridges (see LEVELS).
    # (And `beneath`: right under one, without the margin.)
    bridged = np.zeros(grid.shape, dtype=bool)
    beneath = np.zeros(grid.shape, dtype=bool)
    for shape in bridges:
        grown = shape.buffer(UNDER_BRIDGE)
        bx0, by0, bx1, by1 = grown.bounds
        ia, ib = max(0, int(np.ceil((bx0 - x_of(0)) / step))), min(grid.shape[1] - 1, int(np.floor((bx1 - x_of(0)) / step)))
        ja, jb = max(0, int(np.ceil((by0 - y_of(0)) / step))), min(grid.shape[0] - 1, int(np.floor((by1 - y_of(0)) / step)))
        if ia > ib or ja > jb:
            continue
        bi, bj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
        bridged[bj, bi] |= shapely.contains_xy(grown, x_of(bi), y_of(bj))
        beneath[bj, bi] |= shapely.contains_xy(shape, x_of(bi), y_of(bj))
    # (And `cut`: under a bridge over an underpass's cutting, structures.cuttings, where of
    # a surface on two levels it's the lower that's the ground, the street in the cutting.)
    cut = np.zeros(grid.shape, dtype=bool)
    cut_under = np.zeros(grid.shape, dtype=bool)
    for shape in cuts:
        # (A pair: the deck and how far round it counts as under it. IPR's decks the map
        # has as ground, structures.ipr_bridges, reach out to their sides only: past an
        # end the street runs on on the ground, and the cutting's lower surface there was
        # a dip 2 m deep in Strakonická just past its deck.)
        shape, grown = shape if isinstance(shape, tuple) else (shape, shape.buffer(UNDER_BRIDGE))
        bx0, by0, bx1, by1 = grown.bounds
        ia, ib = max(0, int(np.ceil((bx0 - x_of(0)) / step))), min(grid.shape[1] - 1, int(np.floor((bx1 - x_of(0)) / step)))
        ja, jb = max(0, int(np.ceil((by0 - y_of(0)) / step))), min(grid.shape[0] - 1, int(np.floor((by1 - y_of(0)) / step)))
        if ia > ib or ja > jb:
            continue
        bi, bj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
        cut[bj, bi] |= shapely.contains_xy(grown, x_of(bi), y_of(bj))
        cut_under[bj, bi] |= shapely.contains_xy(shape.buffer(1.0), x_of(bi), y_of(bj))
    street = np.zeros(grid.shape, dtype=bool)
    lifted = np.zeros(grid.shape, dtype=bool)  # took a kerb aloft (see SCAN_AGREE)
    which = np.zeros(grid.shape, dtype=np.int32)  # the surface each street point is on, from 1
    for a, b in zip(starts, np.r_[starts[1:], len(owner)]):
        if b - a < FEW:
            continue
        poly = polys[owner[a]]
        bx0, by0, bx1, by1 = poly.bounds
        ia, ib = max(0, int(np.ceil((bx0 - x_of(0)) / step))), min(grid.shape[1] - 1, int(np.floor((bx1 - x_of(0)) / step)))
        ja, jb = max(0, int(np.ceil((by0 - y_of(0)) / step))), min(grid.shape[0] - 1, int(np.floor((by1 - y_of(0)) / step)))
        if ia > ib or ja > jb:
            continue
        gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
        gi, gj = gi.ravel(), gj.ravel()
        on = shapely.contains_xy(poly, x_of(gi), y_of(gj)) & ~np.isnan(grid[gj, gi])
        if not on.any():
            continue
        gi, gj, own = gi[on], gj[on], point[a:b]
        k = min(6, len(own))
        xy = np.column_stack([x_of(gi), y_of(gj)])
        d, near = cKDTree(pts[own]).query(xy, k=k)
        d, near = d.reshape(len(gi), k), near.reshape(len(gi), k)
        # Not the kerbs of an underpass below (see SUNK_ROUND), and not a bridge's deck
        # above (see DECK_SIDE): the nearest of the others. (In a tunnel the underpass's
        # kerbs are its own.)
        inside = tunnelled[gj, gi]
        up = (aloft & ~(sunk | decked | at_end))[own]
        over = up & ~_carried(points[own], up, ~(aloft | sunk)[own], decked[own])
        over_any[own[over]] = True
        carried_any[own[up & ~over]] = True
        for here, others in ((~inside, ~(sunk | decked)[own] & ~over), (inside, ~decked[own] & ~over)):
            ours = np.flatnonzero(others)
            swap = here & (~others)[near].any(axis=1)
            if not swap.any() or not len(ours):
                continue
            d2, n2 = cKDTree(pts[own][ours]).query(xy[swap], k=min(k, len(ours)))
            d2, n2 = d2.reshape(int(swap.sum()), -1), n2.reshape(int(swap.sum()), -1)
            # (Fewer than k left: the farthest of them counts again.)
            d2 = np.pad(d2, ((0, 0), (0, k - d2.shape[1])), mode="edge")
            n2 = np.pad(n2, ((0, 0), (0, k - n2.shape[1])), mode="edge")
            d[swap], near[swap] = d2, ours[n2]
            counts["kerbs_skipped"] = counts.get("kerbs_skipped", 0) + int(swap.sum())
        wgt = 1.0 / (d * d + 0.25)
        # Two levels in one surface under one of the map's bridges (a junction over a
        # passage under it, Palackého most's east end): the upper one, the street on top,
        # not a pit halfway between. (The level nearest the terrain model's was the cutting
        # under Jižní spojka's ramps; anywhere, not only under a bridge, the rule moved
        # 78,000 points and made more steps than it took away.)
        z = points[own, 2][near]
        top, bottom = z.max(axis=1), z.min(axis=1)
        two = top - bottom > LEVELS
        split = two & bridged[gj, gi]
        low = split & cut[gj, gi]
        # (Where the scan agrees with one of the two levels and not the other, that one.)
        if scan_here is not None and two.any():
            q = np.flatnonzero(two & ~low)
            lo, hi = scan_here(xy[q], SCAN_REACH)
            with np.errstate(invalid="ignore"):
                # (The upper level on the ground the scan has, not aloft: a wall above
                # this point, not a deck. See SCAN_AGREE.)
                walled = ~((z[q] > top[q][:, None] - 1.0) & aloft[own][near[q]]).any(axis=1)
                lower = (hi < top[q] - LEVELS) & (np.abs(lo - bottom[q]) < SCAN_AGREE) & (~split[q] | _under_decks(deck_tree, xy[q]) | walled)
                if end_tree is not None:
                    lower &= end_tree.query(xy[q])[0] >= END_CLEAR
                upper = ~lower & (lo > bottom[q] + LEVELS) & (np.abs(hi - top[q]) < SCAN_AGREE)
            counts["scan_lower"] = counts.get("scan_lower", 0) + int(lower.sum())
            counts["scan_upper"] = counts.get("scan_upper", 0) + int((upper & ~split[q]).sum())
            low[q[lower]] = True
            split[q[lower | upper]] = True
        if split.any():
            wgt = np.where((split & ~low)[:, None] & (z < top[:, None] - 1.0), 0.0, wgt)
            wgt = np.where(low[:, None] & (z > bottom[:, None] + 1.0), 0.0, wgt)
            two_levels += int(split.sum())
        got = (wgt * z).sum(axis=1) / wgt.sum(axis=1)
        lifted[gj, gi] |= ((wgt > 0) & aloft[own][near]).any(axis=1)
        # (Below a wall from all its nearest kerbs: the scan's. See SCAN_AGREE.)
        below = np.zeros(len(gi), dtype=bool)
        if scan_here is not None:
            q = np.flatnonzero(~inside)
            if len(q):
                lo, hi = scan_here(xy[q], SCAN_REACH)
                with np.errstate(invalid="ignore"):
                    hit = (hi < bottom[q] - LEVELS) & (hi - lo < SCAN_AGREE) & ~aloft[own][near[q]].any(axis=1)
                if end_tree is not None:
                    hit &= end_tree.query(xy[q])[0] >= END_CLEAR
                below[q[hit]] = True
                got[q[hit]] = (lo[hit] + hi[hit]) / 2
                counts["below_wall"] = counts.get("below_wall", 0) + int(hit.sum())
        # (Far from its surveyed points, the terrain model's: see SURVEY_REACH.)
        gone = np.clip((d.min(axis=1) - SURVEY_REACH) / (SURVEY_GONE - SURVEY_REACH), 0.0, 1.0)
        gone[inside | below | np.isnan(bare[gj, gi])] = 0.0
        if gone.any():
            got = got * (1 - gone) + np.nan_to_num(bare[gj, gi]) * gone
            counts["far_from_survey"] = counts.get("far_from_survey", 0) + int((gone > 0).sum())
        grid[gj, gi] = got
        kept = (gone < 1.0) & ~below
        gi, gj = gi[kept], gj[kept]
        street[gj, gi] = True
        which[gj, gi] = owner[a] + 1
        surfaces += 1
        street_points += len(gi)

    # Right under a bridge over an underpass's cutting the ground is the cutting's, as
    # the terrain model has it, wherever the kerbs nearest came from.
    back = cut_under & street & ~np.isnan(bare)
    grid[back] = bare[back]
    street[back] = False
    if sharp:
        # The scan is bare earth. Under a bridge or viaduct the map doesn't draw as one
        # (the ramps of Pražský okruh at Černý Most, 11 m up) it's the ground below, and
        # the street surveyed on it keeps the survey, from ALOFT_FROM over the scan: its
        # kerbs are `carried` (see CARRIED_GRADE), and so are a bridge's last metres
        # (END_CLEAR). A deck's kerbs over a street are out of its surface, which then
        # comes down to the scan. (Keeping the survey wherever it was more than half a
        # metre over the scan, deck kerbs and all, kept the survey's own error: 1.5 million
        # points on the 2 m lattice, and steps over 1 m on 108 streets instead of 27.)
        # Under one of the map's bridges the scan can't see the street and fills in
        # under the deck: there it's the survey's (the D0 in its cutting under Na
        # Radosti had a bump of 1.7 m with the scan's).
        lift = np.nan_to_num(grid[street] - bare[street], nan=0.0)
        mix = np.clip((lift - ALOFT_FROM) / (ALOFT_TO - ALOFT_FROM), 0.0, 1.0)
        mix[beneath[street]] = 1.0
        grid[street] = bare[street] + mix * lift
        counts["kept_aloft"] = int((mix > 0).sum())

    # A car street is level from kerb to kerb: each of its points takes the height of
    # its cross-section, not of the kerb points nearest it (see _level_across). Not
    # under a bridge (that's the ground below it), but right up to one: the street's
    # last metres before a bridge over a cutting kept the cutting's heights and sagged.
    over_kerbs = over_any & ~carried_any  # (a deck's over every surface that has them)
    ours = ~(sunk | decked | over_kerbs)
    levelled_points = _level_across(grid, street & ~beneath, points[ours], streets, x_of, y_of, step) if level_across else 0

    # And from the LiDAR where it can be the street (see SCAN_ACROSS).
    scanned = 0
    scan_at = _scan_local(scan, to_local) if scan_streets and not sharp else None
    if scan_at is not None and len(streets):
        lo, hi = scan_at(pts, SCAN_REACH)
        with np.errstate(invalid="ignore"):
            other = (points[:, 2] > hi + SCAN_OFF) | (points[:, 2] < lo - SCAN_OFF)
            agree = ~other & np.isfinite(lo)
        pi, pj = np.round((pts[:, 0] - x_of(0)) / step).astype(int), np.round((pts[:, 1] - y_of(0)) / step).astype(int)
        inside = (pi >= 0) & (pi < grid.shape[1]) & (pj >= 0) & (pj < grid.shape[0])
        clash = beneath.copy()
        for line, width in tunnels:
            hole = line.buffer(width / 2 + UNDER_SIDE)
            bx0, by0, bx1, by1 = hole.bounds
            ia, ib = max(0, int(np.ceil((bx0 - x_of(0)) / step))), min(grid.shape[1] - 1, int(np.floor((bx1 - x_of(0)) / step)))
            ja, jb = max(0, int(np.ceil((by0 - y_of(0)) / step))), min(grid.shape[0] - 1, int(np.floor((by1 - y_of(0)) / step)))
            if ia > ib or ja > jb:
                continue
            gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
            clash[gj, gi] |= shapely.contains_xy(hole, x_of(gi), y_of(gj))
        under_roof = clash.copy()
        clash[pj[inside & other], pi[inside & other]] = True
        borne = np.zeros(grid.shape, dtype=bool)
        borne[pj[inside & agree], pi[inside & agree]] = True
        apart = ndimage.distance_transform_edt(~clash).astype(np.float32) * step if clash.any() else np.full(grid.shape, np.inf, dtype=np.float32)
        sure = ndimage.distance_transform_edt(~borne).astype(np.float32) * step if borne.any() else np.full(grid.shape, np.inf, dtype=np.float32)
        sides = street_sides if street_sides is not None and len(street_sides) == len(streets) else [(half, half) for _, half in streets]
        from_scan = _scan_streets(grid, street & ~beneath, streets, sides, scan_at, apart, sure, x_of, y_of, step, free=~under_roof,
                                  fences=[shapely.LineString(w) for w in walls if len(w) > 1])
        street |= from_scan
        scanned = int(from_scan.sum())

    # A street surveyed in an underpass is under the ground, not on it: where the map has
    # a tunnel and the survey is well below the terrain model, the terrain stays.
    under = 0
    for line, width in tunnels:
        hole = line.buffer(width / 2 + UNDER_SIDE)
        bx0, by0, bx1, by1 = hole.bounds
        ia, ib = max(0, int(np.ceil((bx0 - x_of(0)) / step))), min(grid.shape[1] - 1, int(np.floor((bx1 - x_of(0)) / step)))
        ja, jb = max(0, int(np.ceil((by0 - y_of(0)) / step))), min(grid.shape[0] - 1, int(np.floor((by1 - y_of(0)) / step)))
        if ia > ib or ja > jb:
            continue
        gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
        with np.errstate(invalid="ignore"):
            back = shapely.contains_xy(hole, x_of(gi), y_of(gj)) & street[gj, gi] & (bare[gj, gi] - grid[gj, gi] > UNDER)
        grid[gj[back], gi[back]] = bare[gj[back], gi[back]]
        street[gj[back], gi[back]] = False
        under += int(back.sum())

    # A street under a bridge has no hump the terrain model's fill put there (HUMP).
    counts["under_deck_humps"] = _lower_humps(grid, street, streets, bridges, x_of, y_of, step)

    # The ground beside a surveyed street follows it. A path down a bank or a street in a
    # cutting is narrower than the lattice, so only a point here and there falls on it;
    # with the survey a metre or two off the terrain model there, those points alone made
    # the slope ragged. What the survey changed on the street (survey minus terrain model)
    # is carried over to the ground beside it, averaged over the street points round about
    # and fading out to FEATHER: the slope keeps its shape and meets the street. (Water,
    # banks and retaining walls come after this and have the last word where they are.)
    feathered = 0
    if street.any() and not no_feather:
        change = np.where(street, np.nan_to_num(grid - bare), 0).astype(np.float32)
        mean = ndimage.gaussian_filter(change, FEATHER_BLUR / step) / np.maximum(ndimage.gaussian_filter(street.astype(np.float32), FEATHER_BLUR / step), 1e-3)
        d, (sj, si) = ndimage.distance_transform_edt(~street, return_indices=True)
        d *= step
        beside = ~street & ~np.isnan(bare) & (d < FEATHER)
        slope = bare + mean * (1 - d / FEATHER)
        if no_shoulder:
            with np.errstate(invalid="ignore"):
                beside &= np.abs(mean) > 0.05
            grid[beside] = slope[beside]
        else:
            # And right beside it the ground is level with it: a street has a shoulder.
            # The lattice is 4 m, so where a street's edge ran across a slope the cells
            # along it mixed the street's heights with the hillside's and the street's
            # edge came out in teeth. Out to SHOULDER the ground has the height of the
            # nearest street point; from there to FEATHER it goes over into the slope.
            t = np.clip((d - SHOULDER) / (FEATHER - SHOULDER), 0, 1)
            t = t * t * (3 - 2 * t)
            level = grid[sj, si]
            grid[beside] = (level * (1 - t) + slope * t)[beside]
        feathered = int(beside.sum())

    # Where the scan is flat and the street rules took the ground more than LEVELS off
    # it, the scan's (see SCAN_AGREE).
    scan_held = 0
    if scan_here is not None:
        cj, ci = np.nonzero(~np.isnan(grid) & ~tunnelled & ~over_tunnel & ~beneath & ~lifted)
        cxy = np.column_stack([x_of(ci), y_of(cj)])
        lo, hi = scan_here(cxy, SCAN_REACH)
        with np.errstate(invalid="ignore"):
            mid = (lo + hi) / 2
            off = (hi - lo < SCAN_AGREE) & (np.abs(grid[cj, ci] - mid) > LEVELS)
        if end_tree is not None:
            off &= end_tree.query(cxy)[0] >= END_CLEAR
        grid[cj[off], ci[off]] = mid[off]
        street[cj[off], ci[off]] = False
        scan_held = int(off.sum())

    # The map draws a street on to where its bridge begins, which is often a little past
    # the edge of the quay wall the bridge comes off: its last metres lie over the water,
    # and would hang down to it. They're at the height of the surveyed
    # street they run on from.
    overhang = 0
    carriageways = [g for g in carriageways if not g.is_empty]
    if water is not None and not water.is_empty:
        shapely.prepare(water)
        carriageways = [g for g in carriageways if water.intersects(g)]
    else:
        carriageways = []
    if street.any() and len(carriageways):
        d, (sj, si) = ndimage.distance_transform_edt(~street, return_indices=True)
        raised = np.zeros(grid.shape, dtype=bool)
        for road in carriageways:
            bx0, by0, bx1, by1 = road.bounds
            ia, ib = max(0, int(np.ceil((bx0 - x_of(0)) / step))), min(grid.shape[1] - 1, int(np.floor((bx1 - x_of(0)) / step)))
            ja, jb = max(0, int(np.ceil((by0 - y_of(0)) / step))), min(grid.shape[0] - 1, int(np.floor((by1 - y_of(0)) / step)))
            if ia > ib or ja > jb:
                continue
            gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
            on = ~street[gj, gi] & ~np.isnan(grid[gj, gi]) & (d[gj, gi] * step <= OVERHANG)
            if not on.any():
                continue
            on &= shapely.contains_xy(road, x_of(gi), y_of(gj))
            # (Only over the map's water: a street beside a higher one, on land, is another street.)
            on[on] = shapely.contains_xy(water, x_of(gi[on]), y_of(gj[on]))
            # (Up to the street, never down: the nearest surveyed street may as well be
            # the one along the quay below.)
            on &= grid[sj[gj, gi], si[gj, gi]] > grid[gj, gi] + 0.3
            gi, gj = gi[on], gj[on]
            grid[gj, gi] = grid[sj[gj, gi], si[gj, gi]]
            raised[gj, gi] = True
            overhang += len(gi)
        # (Marked as street only now: one such point doesn't hand its height on to the next.)
        street |= raised

    # The map's water runs on under streets it doesn't call bridges (a causeway, the road
    # across an island's tip, a quay drawn a little too far out): what's a street on the
    # ground, surveyed or mapped, isn't water.
    mapped = water
    if water is not None and not water.is_empty:
        shapely.prepare(water)
        over = [g for g in polys[STRtree(polys).query(water, predicate="intersects")]] + [g for g in roads if water.intersects(g)]
        if over:
            water = ground_water(water, over, cuts)
    # Water: the lowest bare terrain on the water round each point.
    wet = np.zeros(grid.shape, dtype=bool)
    levelled = valley = 0
    if water is not None and not water.is_empty:
        bx0, by0, bx1, by1 = water.bounds
        ia, ib = max(0, int(np.floor((bx0 - x_of(0)) / step))), min(grid.shape[1] - 1, int(np.ceil((bx1 - x_of(0)) / step)))
        ja, jb = max(0, int(np.floor((by0 - y_of(0)) / step))), min(grid.shape[0] - 1, int(np.ceil((by1 - y_of(0)) / step)))
        gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
        shapely.prepare(water)
        wet[ja:jb + 1, ia:ib + 1] = shapely.contains_xy(water, x_of(gi), y_of(gj))
        wet &= ~np.isnan(bare)
        r = int(np.ceil(ramp.water_reach / step))
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
        level = ndimage.minimum_filter(np.where(wet, bare, np.inf), footprint=xx * xx + yy * yy <= r * r, mode="constant", cval=np.inf)
        # And nothing stands higher than the water it is joined to, but across a weir.
        # (A weir where the terrain model has nothing parts nothing: neither pool's level
        # is known there, and the water takes the last one that is.)
        guessed = np.zeros(grid.shape, dtype=bool)
        for (i, j), miss in (unknown or {}).items():
            guessed[j * N - j0:j * N - j0 + N + 1, i * N - i0:i * N - i0 + N + 1] |= miss
        level, levelled = level_water(np.where(wet, level, np.inf).astype(np.float32), wet, step, weir_points(weirs, grid.shape, x_of, y_of, step) & ~guessed)
        grid[wet] = level[wet]
        # Where the terrain model has nothing, the land rises from the water as a valley's side.
        if unknown:
            guessed &= ~wet & ~np.isnan(grid)
            if guessed.any() and wet.any():
                d, (sj, si) = ndimage.distance_transform_edt(~wet, return_indices=True)
                side = grid[sj, si] + AWASH + VALLEY * d * step
                lower = guessed & (side < grid)
                grid[lower] = side[lower]
                valley = int(lower.sum())
                # Each point from its nearest water left a cliff where the nearest changes
                # (V Údolí: 56 m between the brook's valley and a pond on the plateau): the
                # made-up land comes down to no steeper than VALLEY from any of its neighbours.
                if valley_smooth:
                    valley += _no_steeper(grid, guessed, VALLEY * step)
                moved = guessed & (grid != bare)
                bare[moved] = grid[moved]

    # The land beside the water, as far as the terrain model's ramp reaches.
    bank_points = 0
    if wet.any():
        street &= ~wet
        land = ~wet & ~np.isnan(bare)
        from_water = ndimage.distance_transform_edt(~wet) * step
        spoilt = land & ~street & (from_water <= ramp.bank)
        # By a surveyed street: its height.
        if street.any():
            d, (sj, si) = ndimage.distance_transform_edt(~street, return_indices=True)
            take = spoilt & (d * step <= STREET_NEAR)
            grid[take] = grid[sj[take], si[take]]
            spoilt &= ~take
            bank_points += int(take.sum())
        # By a surveyed wall: the height of the nearest land clear of the ramp.
        if len(walls) and spoilt.any():
            gj, gi = np.nonzero(spoilt)
            d, _ = cKDTree(np.concatenate([_along(w) for w in walls])).query(np.column_stack([x_of(gi), y_of(gj)]), distance_upper_bound=WALL_NEAR)
            walled = np.zeros(grid.shape, dtype=bool)
            walled[gj[np.isfinite(d)], gi[np.isfinite(d)]] = True
            clear = land & (street | (from_water > ramp.bank))
            if clear.any():
                d, (sj, si) = ndimage.distance_transform_edt(~clear, return_indices=True)
                take = walled & (d * step <= ramp.inland)
                grid[take] = grid[sj[take], si[take]]
                bank_points += int(take.sum())

    # The land right at the water isn't below it (the terrain model has a quay awash here
    # and there, by a decimetre or a metre): the bank would be a step down from the water.
    if wet.any():
        d, (sj, si) = ndimage.distance_transform_edt(~wet, return_indices=True)
        edge = ~wet & ~np.isnan(bare) & (d <= 2.5)
        with np.errstate(invalid="ignore"):
            low = edge & (grid < grid[sj, si] + AWASH)
        grid[low] = grid[sj[low], si[low]] + AWASH

    # Retaining walls on land: the ground on either side from clear of the ramp, and a
    # terrace marked at each wall's foot.
    before = grid.copy()
    at = lambda p: _bilinear(before, (p[:, 0] - x_of(0)) / step, (p[:, 1] - y_of(0)) / step)  # noqa: E731
    from_water = ndimage.distance_transform_edt(~wet) * step if wet.any() else np.full(grid.shape, np.inf)
    def dry(p):
        gi = np.clip(np.round((p[:, 0] - x_of(0)) / step).astype(int), 0, grid.shape[1] - 1)
        gj = np.clip(np.round((p[:, 1] - y_of(0)) / step).astype(int), 0, grid.shape[0] - 1)
        return from_water[gj, gi] > WATER_CLEAR
    terrace = np.zeros(grid.shape, dtype=np.int32)  # which terrace a lattice point is on, from 1
    strips, wall_length, wall_points = [], 0.0, 0
    nearby = {}  # the terraces so far by the 64 m squares they reach into: a terrace doesn't lie over another
    squares = lambda g: [(i, j) for i in range(int(g.bounds[0] // 64), int(g.bounds[2] // 64) + 1)  # noqa: E731
                         for j in range(int(g.bounds[1] // 64), int(g.bounds[3] // 64) + 1)]
    if water is not None:
        shapely.prepare(water)

    # Trial (--cut-streets). A street under a steep bank, or over one, with no wall in the
    # survey (nábřeží Edvarda Beneše under Letná: 11 m up within a lattice cell): the
    # bank's foot ran across the lattice in teeth, over the street's edge. Such a street is
    # a terrace itself, so the ground is cut along its outline and the bank stands on it as
    # a wall. Steep: the terrain model CUT_RISE higher or lower CUT_OUT from the street, at
    # CUT_VOTES lattice points at least.
    cuts = 0
    if cut_streets and street.any():
        d, (sj, si) = ndimage.distance_transform_edt(~street, return_indices=True)
        d *= step
        ring = ~street & ~wet & ~np.isnan(bare) & (d > CUT_OUT - step / 2) & (d <= CUT_OUT + step / 2)
        with np.errstate(invalid="ignore"):
            apart = np.abs(bare[ring] - grid[sj[ring], si[ring]]) >= CUT_RISE
        # Only the stretch of the street by the bank: squares CUT_SQUARE wide round the
        # steep points, a square further each way.
        rj, ri = np.nonzero(ring)
        rj, ri = rj[apart], ri[apart]
        owners = which[sj[rj, ri], si[rj, ri]]
        cells = {}
        for o, x, y in zip(owners, x_of(ri) // CUT_SQUARE, y_of(rj) // CUT_SQUARE):
            cells.setdefault(int(o), {}).setdefault((int(x), int(y)), 0)
            cells[int(o)][(int(x), int(y))] += 1
        for o, squares_ in cells.items():
            # (Not paths: a surface narrower than a couple of lattice cells has too few points
            # of its own, and its walls come out ragged.)
            if sum(squares_.values()) < CUT_VOTES or 2 * polys[o - 1].area / max(polys[o - 1].length, 1) < CUT_WIDTH:
                continue
            by = shapely.union_all([shapely.box((x - 1) * CUT_SQUARE, (y - 1) * CUT_SQUARE, (x + 2) * CUT_SQUARE, (y + 2) * CUT_SQUARE) for x, y in squares_])
            part = shapely.make_valid(polys[o - 1]).intersection(by)
            if water is not None and not water.is_empty:
                part = part.difference(water)
            for k in sorted({k for sq in squares(part) for k in nearby.get(sq, ())}) if not part.is_empty else ():
                if strips[k].intersects(part):
                    part = part.difference(strips[k])
            for g in shapely.get_parts(part):
                if g.geom_type != "Polygon" or g.area < 4:
                    continue
                for sq in squares(g):
                    nearby.setdefault(sq, []).append(len(strips))
                strips.append(g)
                cuts += 1
                bx0, by0, bx1, by1 = g.bounds
                ia, ib = max(0, int(np.floor((bx0 - x_of(0)) / step))), min(grid.shape[1] - 1, int(np.ceil((bx1 - x_of(0)) / step)))
                ja, jb = max(0, int(np.floor((by0 - y_of(0)) / step))), min(grid.shape[0] - 1, int(np.ceil((by1 - y_of(0)) / step)))
                if ia > ib or ja > jb:
                    continue
                gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
                inside = shapely.contains_xy(g, x_of(gi), y_of(gj)) & ~wet[ja:jb + 1, ia:ib + 1]
                terrace[ja:jb + 1, ia:ib + 1][inside] = len(strips)
        if cuts:
            # The bank beside them is the terrain model's, not pulled towards the street.
            back = ~street & ~wet & ~np.isnan(bare) & (d <= FEATHER)
            back &= np.isin(which[sj, si], [o for o, q in cells.items() if sum(q.values()) >= CUT_VOTES and 2 * polys[o - 1].area / max(polys[o - 1].length, 1) >= CUT_WIDTH])
            grid[back] = bare[back]
            before = grid.copy()

    lowered = np.zeros(grid.shape, dtype=bool)  # the points a wall has put at its foot
    lanes = np.array([ls.buffer(half) for ls, half in streets if half > 0], dtype=object)
    lane_lines = [ls for ls, half in streets if half > 0]
    lane_tree = STRtree(lanes) if len(lanes) else None
    off_streets = 0.0  # m² of terrace taken off the car streets
    cuttings = _cuttings(bridge_ways, streets, at)
    zones = []
    faces = _faces(portals, at, list(floors), streets, zones)
    rail_clear = _rail_clear(portals, rail_tracks)
    zones = _off_tracks(zones, rail_clear)
    rail_cuts = _rail_cuttings(portals, rail_tracks, rail_decks, at, zones)
    # (The railway's mouths: see MOUTH_COVER.)
    owned = np.zeros(grid.shape, dtype=bool)
    least = np.full(grid.shape, -np.inf)
    # Their terraces, by index in `strips`: listed in the tile with "cover", and the tile's
    # mesh keeps the lattice's ground over them (tin_tiles.py). The LiDAR has what is
    # there, which at Libeň is the cutting running on under OSM's portal: the mesh had a
    # pit 6 m deep in the hill over each bore, a wall round it up on the embankment.
    covers = set()
    for zone in zones:
        if zone is None:
            continue
        bx0, by0, bx1, by1 = zone[0].bounds
        ia, ib = max(0, int(np.floor((bx0 - x_of(0)) / step))), min(grid.shape[1] - 1, int(np.ceil((bx1 - x_of(0)) / step)))
        ja, jb = max(0, int(np.floor((by0 - y_of(0)) / step))), min(grid.shape[0] - 1, int(np.ceil((by1 - y_of(0)) / step)))
        if ia > ib or ja > jb:
            continue
        gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
        inside = shapely.contains_xy(zone[0], x_of(gi), y_of(gj))
        owned[ja:jb + 1, ia:ib + 1] |= inside
        least[ja:jb + 1, ia:ib + 1][inside] = np.maximum(least[ja:jb + 1, ia:ib + 1][inside], zone[1])

    def mark(strip, leave=None, least=4.0, streets_too=False, own=None):
        """A wall's strip as the next terrace, off the car streets, the water and the
        terraces so far; whether anything of it was left. `leave(gi, gj)`: the lattice
        points inside it not to mark; `least`: m², smaller pieces are dropped;
        `streets_too`: the car streets in it stay (a floor: see terrain_floors.json); `own`:
        the one that stays (a road tunnel's own street behind its face)."""
        nonlocal off_streets
        hits = lane_tree.query(strip, predicate="intersects") if lane_tree is not None and not streets_too else []
        cut = None
        if len(hits):
            was = strip.area
            cut = shapely.union_all(lanes[hits])
            strip = strip.difference(cut if own is None else cut.difference(own))
            off_streets += was - strip.area
        if water is not None and water.intersects(strip):
            strip = strip.difference(water)
        if strip.is_empty:
            return False
        near = [strips[k] for k in sorted({k for sq in squares(strip.buffer(SLIVER)) for k in nearby.get(sq, ())})
                if strips[k].distance(strip) < SLIVER]
        if near:
            them = shapely.union_all(near)
            strip = strip.difference(them)
            # No ground narrower than SLIVER left between it and the terraces beside it: it
            # takes that. The foot of a footway's face beside the tram's ramp by Mezi Vodami
            # left a wedge of plain ground 0–0.7 m wide against the ramp's top, its outline
            # pieces a few centimetres long; the mesh couldn't keep them all, and the ramp
            # had a hole in its side, 6.7 m high.
            both = strip.union(them)
            closed = both.buffer(SLIVER / 2, join_style="mitre", mitre_limit=2.0).buffer(-SLIVER / 2, join_style="mitre", mitre_limit=2.0)
            gap = closed.difference(both)
            if cut is not None:
                gap = gap.difference(cut if own is None else cut.difference(own))
            if water is not None and water.intersects(gap):
                gap = gap.difference(water)
            fill = [g for g in shapely.get_parts(gap) if g.geom_type == "Polygon" and g.distance(strip) < 1e-6 and g.distance(them) < 1e-6]
            if fill:
                strip = shapely.union_all([strip, *fill]).difference(them)
                # (Less the zero-width spikes the difference leaves along the shared edges.)
                strip = strip.buffer(-0.01, join_style="mitre", mitre_limit=2.0).buffer(0.01, join_style="mitre", mitre_limit=2.0)
        parts = [g for g in shapely.get_parts(strip) if g.geom_type == "Polygon" and g.area >= least]
        if not parts:
            return False
        strip = shapely.union_all(parts)
        for sq in squares(strip):
            nearby.setdefault(sq, []).append(len(strips))
        strips.append(strip)
        bx0, by0, bx1, by1 = strip.bounds
        ia, ib = max(0, int(np.floor((bx0 - x_of(0)) / step))), min(grid.shape[1] - 1, int(np.ceil((bx1 - x_of(0)) / step)))
        ja, jb = max(0, int(np.floor((by0 - y_of(0)) / step))), min(grid.shape[0] - 1, int(np.ceil((by1 - y_of(0)) / step)))
        gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
        inside = shapely.contains_xy(strip, x_of(gi), y_of(gj)) & ~wet[ja:jb + 1, ia:ib + 1] & (terrace[ja:jb + 1, ia:ib + 1] == 0)
        if leave is not None and inside.any():
            inside[inside] = ~leave(gi[inside], gj[inside])
        terrace[ja:jb + 1, ia:ib + 1][inside] = len(strips)
        return True

    def at_foot(line, low):
        """For a wall's top strip (mark's `leave`): the points whose height is nearer the
        foot's than the top's. The survey's footway runs on under the wall's line here and
        there, and a lattice point a metre past it kept the footway's height; on the top's
        terrace, the game read the top from it."""
        def leave(gi, gj):
            p = np.column_stack([x_of(gi), y_of(gj)])
            u = shapely.line_locate_point(line, shapely.points(p))
            # (Only beside the line: past its ends, which side a point is on says nothing.)
            near = (u > 1e-6) & (u < line.length - 1e-6)
            foot = shapely.get_coordinates(shapely.line_interpolate_point(line, u))
            ahead = shapely.get_coordinates(shapely.line_interpolate_point(line, np.minimum(u + 0.1, line.length))) \
                - shapely.get_coordinates(shapely.line_interpolate_point(line, np.maximum(u - 0.1, 0)))
            up = -low * np.column_stack([-ahead[:, 1], ahead[:, 0]]) / np.maximum(np.hypot(ahead[:, 0], ahead[:, 1]), 1e-9)[:, None]
            now = lambda q: _bilinear(grid, (q[:, 0] - x_of(0)) / step, (q[:, 1] - y_of(0)) / step)  # noqa: E731
            with np.errstate(invalid="ignore"), warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                below = np.nanmin([now(foot - up * r) for r in np.linspace(ramp.near, ramp.reach, 5)], axis=0)
                above = np.nanmax([now(foot + up * r) for r in np.linspace(ramp.near, ramp.reach, 5)], axis=0)
                h = grid[gj, gi]
                # (Not where the two read alike: at a sharp bend the foot's reading lands
                # on the top beyond the other leg.)
                return near & (above - below > 1.0) & (np.abs(h - below) < np.abs(h - above))
        return leave

    wall_lines = []  # every wall's line, for the top strips' `soft_edges`
    tops = []  # the strips on the retaining walls' tops (TOP_STRIP), marked after every foot's
    # (line, low, top, lifts): `top`, the terrace on the wall's top; `lifts`, the streets
    # beside it take its heights (a drawn wall's: the survey has the line along its top);
    # "top" for a road tunnel's face, whose streets behind it are the round ends of the ones
    # that stop at the portal: they take the top's heights and are in its terrace. "walk"
    # for a footway's: its terrace is the forecourt on the road's side, and the car streets
    # there stay as they are (with them in it, Mezi Vodami's carriageway beside an
    # underpass's mouth was bent 2 m, December 2026); like a road tunnel's, no strip on top.
    mouths = [(*w[:3], "top", z[0]) for w, z in zip(faces, zones) if z is not None]
    # Mouths side by side are one terrace: Libeň's two bores come out 5 m apart, and a
    # terrace each left a slit a metre wide between their faces, the sky through it.
    whole = [line.buffer(ramp.strip * -low, single_sided=True).buffer(0).union(z) for line, low, _, _, z in mouths]
    if rail_clear is not None:
        whole = [max(shapely.get_parts(g.difference(rail_clear)), key=lambda q: q.area, default=None) if g.intersects(rail_clear) else g for g in whole]
    mouth_tops = [next((z[1] for z in zones if z is not None and z[0] is m[4]), np.inf) for m in mouths]

    def up_there(g, top):
        """Whether the terrain model has a piece of ground at a hill's height, not down in the cutting."""
        h = at(np.array([g.representative_point().coords[0]]))[0]
        return bool(np.isfinite(h) and h >= top - MOUTH_BESIDE)

    fronts = shapely.union_all([line.buffer(2 * step * low, single_sided=True).buffer(0) for line, low, *_ in mouths])
    for a in range(len(whole)):
        for b in range(a + 1, len(whole)):
            if whole[a] is not None and whole[b] is not None and whole[a].distance(whole[b]) < MOUTH_JOIN:
                # (Closed a lattice step wide: in the corner between two strips a sliver of
                # plain ground read its height from the trench across the terrace.
                # Not what that closes in front of a face or on the next track's way.)
                both = _joined(whole[a], whole[b])
                more = [g for g in shapely.get_parts(both.buffer(step).buffer(-step).difference(both))
                        if g.geom_type == "Polygon" and (rail_clear is None or g.distance(rail_clear) > 1.0)
                        and g.intersection(fronts).area < 0.5 and up_there(g, min(mouth_tops[a], mouth_tops[b]))]
                mouth_tops[a] = min(mouth_tops[a], mouth_tops[b])
                whole[a], whole[b] = shapely.union_all([both, *(g.buffer(0.01) for g in more)]), None
    mouths = [(*m[:4], None, m[4], g) for m, g in zip(mouths, whole)]
    cover_top = {}  # each mouth's terrace (its label): the height its hill stands at
    # Each: (line, low, top, lifts, own, and a railway mouth's zone and whole terrace).
    for n, (line, low, top, lifts, own, *zone) in enumerate(mouths + [(shapely.LineString(run), low, False, False, None) for run, low in _retaining(walls + extra, at, dry)] + [(*w, True, None) for w in _drawn(drawn, at)] + [(*w, False, None) for w in cuttings + rail_cuts] + [(line, low, road, "top" if road else "walk", own) for (line, low, road, own), z in zip(faces, zones) if z is None]):
        wall_lines.append(line)
        bx0, by0, bx1, by1 = line.bounds
        ia, ib = max(0, int(np.floor((bx0 - ramp.reach - x_of(0)) / step))), min(grid.shape[1] - 1, int(np.ceil((bx1 + ramp.reach - x_of(0)) / step)))
        ja, jb = max(0, int(np.floor((by0 - ramp.reach - y_of(0)) / step))), min(grid.shape[0] - 1, int(np.ceil((by1 + ramp.reach - y_of(0)) / step)))
        if ia > ib or ja > jb:
            continue
        gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
        gi, gj = gi.ravel(), gj.ravel()
        p = np.column_stack([x_of(gi), y_of(gj)])
        pt = shapely.points(p)
        d, u = shapely.distance(line, pt), shapely.line_locate_point(line, pt)
        # Beside the wall, not past its ends. (A drawn wall's street too: the survey bounds
        # it with the line along the wall's top, so it came up to the top's height.)
        on = (d <= ramp.reach) & (d > 1e-6) & (u > 1e-6) & (u < line.length - 1e-6) & ~wet[gj, gi] & ((lifts in (True, "top")) | ~street[gj, gi]) & ~np.isnan(grid[gj, gi])
        gi, gj, p, d, u = gi[on], gj[on], p[on], d[on], u[on]
        if len(gi):
            foot = shapely.get_coordinates(shapely.line_interpolate_point(line, u))
            away = (p - foot) / d[:, None]
            # Which side of the wall: the lower ground's or the higher's.
            ahead = shapely.get_coordinates(shapely.line_interpolate_point(line, np.minimum(u + 0.1, line.length))) \
                - shapely.get_coordinates(shapely.line_interpolate_point(line, np.maximum(u - 0.1, 0)))
            below = np.sign(ahead[:, 0] * away[:, 1] - ahead[:, 1] * away[:, 0]) == low
            # The terrain model's ramp runs from the foot of the wall to its top over REACH
            # at most: the ground below is the lowest out to there, the ground above the
            # highest (not simply the height REACH away: an embankment between two walls is
            # narrower than that, and the ground beyond its far wall is low again).
            with np.errstate(invalid="ignore"), warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                along = np.array([at(foot + away * r) for r in np.linspace(ramp.near, ramp.reach, 5)])
                h = np.where(below, np.nanmin(along, axis=0), np.nanmax(along, axis=0))
            # What one wall has at its foot, no other wall lifts: a rampart has a wall on
            # each face, and a battered wall is surveyed along its crown and along its
            # foot, so the ground below one line is "above" the other. Left to whichever
            # came last, points at the foot stood at the height of the top (400 spikes,
            # most of them round Vyšehrad).
            ok = ~np.isnan(h) & (below | ~lowered[gj, gi])
            if zone:  # (a railway's mouth: no street of its own)
                ok &= ~below | ~street[gj, gi]
            elif lifts in ("top", "walk"):
                # A mouth's face moves no car street but, behind it, the tunnel's own: one
                # crossing over the tunnel was lifted where it came within REACH and
                # stepped where it left (primary_link at Florenc over a service road's
                # tunnel, 3-4 m), and one without surveyed kerbs (so off `street`) was
                # pulled 4 m down at the face's foot (a trunk link over Brusnický tunel).
                lane = street[gj, gi].copy()
                if lane_tree is not None:
                    lane[lane_tree.query(shapely.points(p), predicate="within")[0]] = True
                mine = shapely.contains_xy(own, p[:, 0], p[:, 1]) if own is not None else np.zeros(len(gi), dtype=bool)
                # Clear the last cells of the approach where the scan interpolates
                # up the face. The tunnel’s own lane excludes crossing streets.
                approach = (lifts == "top") & (d <= step * 1.5) & (grid[gj, gi] > h + 0.4)
                ok &= ~lane | (mine & (~below | approach))
                if lifts == "top" and lane_tree is not None:
                    # A car street crossing over the tunnel, on the top's side, comes up to
                    # its own level and no further: the face lifts no lower than its street
                    # reads past the wall's reach. The terrain model's 4 m cells there read
                    # part of the mouth's cutting, and Komořanská over the Komořany tunnel
                    # had dips 2 m deep across its carriageway once nothing lifted them
                    # (December 2026); lifted to the top's height, Florenc's link had a hump.
                    level = _crossing_level(line, low, p, below | ~lane, mine, lane_tree, lane_lines,
                                            lambda q: _bilinear(grid, (q[:, 0] - x_of(0)) / step, (q[:, 1] - y_of(0)) / step), ramp.reach)
                    with np.errstate(invalid="ignore"):
                        lift = np.fmin(h, level)
                        up = ~np.isnan(level) & ~np.isnan(h) & (lift > grid[gj, gi]) & ~lowered[gj, gi]
                    h = np.where(up, lift, h)
                    ok |= up
            if not zone:
                ok &= ~owned[gj, gi]
            grid[gj[ok], gi[ok]] = h[ok]
            lowered[gj[ok & below], gi[ok & below]] = True
            wall_points += int(ok.sum())
        # (A drawn wall's terrace is on top: the street at its foot isn't stepped.)
        strip = line.buffer(ramp.strip * (-low if top else low), single_sided=True).buffer(0)
        n_strips = len(strips)
        foot = (mark(zone[1], streets_too=True) if zone[1] is not None else True) if zone else mark(strip, own=own if lifts == "top" else None)
        if zone:
            covers.update(range(n_strips, len(strips)))
            cover_top.update({k + 1: mouth_tops[n] for k in range(n_strips, len(strips))})
        elif foot and lifts == "top" and own is not None and len(gi):
            # A retaining wall at the side of a cutting can already have
            # lowered a point behind the portal. Only where the new terrace
            # actually owns it, keep the roof above its approach.
            roof = ~below & mine & (terrace[gj, gi] == len(strips))
            if roof.any():
                grid[gj[roof], gi[roof]] = np.fmax(grid[gj[roof], gi[roof]], h[roof])
                covers.add(n_strips)
            # A narrow cutting beside an upper road can share a lattice
            # cell with it. Separate the last stretch at the foot of the
            # face when the hillside intrudes across the lane itself.
            approach = below & mine & np.isfinite(h)
            if approach.sum() >= 2 and np.ptp(h[approach]) >= 2.0:
                floor = np.min(h[approach])
                lip = line.buffer(low * ramp.strip, single_sided=True).intersection(own.buffer(.5))
                if mark(lip, streets_too=True):
                    here = below & (terrace[gj, gi] == len(strips))
                    grid[gj[here], gi[here]] = np.minimum(grid[gj[here], gi[here]], floor + .06 * d[here])
                    covers.add(len(strips) - 1)
        if foot:
            wall_length += line.length
        if TOP_STRIP and not top and not lifts:
            tops.append((line.buffer(-low * TOP_STRIP, single_sided=True).buffer(0), at_foot(line, low), len(strips) if foot else 0, line))
    # The ground over a railway's mouth stands over its bore (see MOUTH_COVER).
    up = owned & ~np.isnan(grid) & (grid < least)
    grid[up] = least[up]
    mouth_points = int(up.sum())
    # And all of the mouth's terrace at that height at least, not the bore's strip alone:
    # the face is wider than the bore, and behind it either side the terrain model's slope
    # down to the cutting was left in the terrace, a point 1.1 m under the bank round it
    # behind Libeň's face, with a wall up to the next track's formation.
    mouth_points += _stand(grid, terrace, cover_top)
    # Beside it the hill carries on at its height: the plain ground a lattice step from
    # the strip, where it is within MOUTH_BESIDE of the strip's (not the cutting in front
    # or beside, metres down), takes the strip's height there. The strip's sides are a
    # change of label, read apart, and a bank's metre of slope beside Libeň's bore was a
    # wall with a parapet along the embankment's top.
    if owned.any():
        far, (nj, ni) = ndimage.distance_transform_edt(~owned, return_indices=True)
        beside = (far > 0) & (far <= 1.5) & (terrace == 0) & ~wet & ~street & ~lowered & ~np.isnan(grid)
        with np.errstate(invalid="ignore"):
            beside &= np.abs(grid - grid[nj, ni]) <= MOUTH_BESIDE
        grid[beside] = grid[nj, ni][beside]
        mouth_points += int(beside.sum())
    # (Not the pieces a street on the top leaves between its lanes: their outlines crossed it.)
    wall_tops = freed = 0  # `freed`: cells given back to a car street
    cut_edges = []  # the top strips' ends
    for strip, leave, foot, line in tops:
        bx0, by0, bx1, by1 = strip.bounds
        ia, ib = max(0, int(np.floor((bx0 - x_of(0)) / step)) - 1), min(grid.shape[1] - 1, int(np.ceil((bx1 - x_of(0)) / step)) + 1)
        ja, jb = max(0, int(np.floor((by0 - y_of(0)) / step)) - 1), min(grid.shape[0] - 1, int(np.ceil((by1 - y_of(0)) / step)) + 1)
        here = terrace[ja:jb + 1, ia:ib + 1]
        was = here.copy()
        if mark(strip, leave, TOP_LEAST):
            wall_tops += 1
            edge = strips[-1].boundary
            if line.length > 2 * SOFT_END:
                inner = substring(line, SOFT_END, line.length - SOFT_END)
                edge = edge.difference(inner.buffer(TOP_STRIP + 2, cap_style="flat"))
            if not edge.is_empty:
                cut_edges.append(edge)
        # The points on the top's side with the foot's height (`leave`), its car streets'
        # too, go with the foot: the top's ground must not read them.
        if foot:
            gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
            gi, gj = gi.ravel(), gj.ravel()
            free = shapely.contains_xy(strip, x_of(gi), y_of(gj)) & ~wet[gj, gi] & (terrace[gj, gi] == 0) & ~np.isnan(grid[gj, gi])
            gi, gj = gi[free], gj[free]
            if len(gi):
                low_ = leave(gi, gj)
                terrace[gj[low_], gi[low_]] = foot
        # A car street beside the strip or through it is plain ground, and the game reads it from
        # the plain corners of its cell. Where this strip took the last of them (K Celinám,
        # a living street between a wall's foot and the top of the next wall, narrower
        # than a cell: a step of 4.4 m), the corners it took go back to plain ground.
        hits = lane_tree.query(strip, predicate="dwithin", distance=step) if lane_tree is not None else []
        changed = here != was
        if len(hits) and changed.any():
            driven = shapely.union_all(lanes[hits])
            plain = (here == 0) & ~wet[ja:jb + 1, ia:ib + 1]
            some = plain[:-1, :-1] | plain[1:, :-1] | plain[:-1, 1:] | plain[1:, 1:]
            took = changed[:-1, :-1] | changed[1:, :-1] | changed[:-1, 1:] | changed[1:, 1:]
            rr, cc = np.nonzero(~some & took)
            if len(rr) and not driven.is_empty:
                on = shapely.intersects(shapely.box(x_of(ia + cc), y_of(ja + rr), x_of(ia + cc + 1), y_of(ja + rr + 1)), driven)
                for r, c in zip(rr[on], cc[on]):
                    cell = here[r:r + 2, c:c + 2]
                    cell[changed[r:r + 2, c:c + 2]] = 0
                    freed += 1

    # The streets' floors out of an underpass's mouths (terrain_floors.json), after the
    # walls: what a wall read for its foot there was the bank.
    floor_points = floor_rim = 0
    scan_floor = _scan_local(scan, to_local)
    floors = list(floors)
    every_floor = shapely.union_all(floors) if floors else None
    for floor in floors:
        bx0, by0, bx1, by1 = floor.bounds
        ia, ib = max(0, int(np.floor((bx0 - FLOOR_RIM - x_of(0)) / step))), min(grid.shape[1] - 1, int(np.ceil((bx1 + FLOOR_RIM - x_of(0)) / step)))
        ja, jb = max(0, int(np.floor((by0 - FLOOR_RIM - y_of(0)) / step))), min(grid.shape[0] - 1, int(np.ceil((by1 + FLOOR_RIM - y_of(0)) / step)))
        if ia > ib or ja > jb or not mark(floor, streets_too=True):
            continue  # (outside the area being built)
        gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
        gi, gj = gi.ravel(), gj.ravel()
        inside = terrace[gj, gi] == len(strips)
        fi, fj = gi[inside], gj[inside]
        if not len(fi):
            continue
        low = np.fmin(grid[fj, fi], bare[fj, fi])
        if scan_floor is not None:
            lo, _ = scan_floor(np.column_stack([x_of(fi), y_of(fj)]), FLOOR_SCAN)
            low = np.where(np.isfinite(lo), lo, low)
        # By a house the scan has the slope it draws under the roof, and OSM's wall and
        # the scan's are a metre or two apart: such a point is the floor too. Against a
        # straight line along the floor, not its middle height: the ramp out of Žižkovský
        # tunel to Tachovské náměstí rises 2.2 m.
        level = _floor_fit(floor, x_of(fi), y_of(fj), low)
        grid[fj, fi] = np.fmin(low, level(x_of(fi), y_of(fj)) + FLOOR_SLOPE)
        floor_points += len(fi)
        # The ground on top beside it: the highest out from the floor's edge, as on a
        # wall's top. Not within a cell of the floor's open end, where the street runs
        # on at its own height: a point lifted there tilts the street beside it.
        edge = floor.exterior
        us = np.arange(0.5, edge.length, 1.0)
        c = shapely.get_coordinates(shapely.line_interpolate_point(edge, us))
        ahead = shapely.get_coordinates(shapely.line_interpolate_point(edge, np.minimum(us + 0.2, edge.length))) \
            - shapely.get_coordinates(shapely.line_interpolate_point(edge, np.maximum(us - 0.2, 0)))
        out = np.column_stack([ahead[:, 1], -ahead[:, 0]]) / np.maximum(np.hypot(ahead[:, 0], ahead[:, 1]), 1e-9)[:, None]
        out *= -1.0 if shapely.contains_xy(floor, *(c[0] + out[0] * 0.3)) else 1.0
        with np.errstate(invalid="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            beyond = np.nanmax([at(c + out * r) for r in (2.0, 4.0)], axis=0)
        open_end = c[~(beyond - level(c[:, 0], c[:, 1]) >= FLOOR_OPEN)]
        p = np.column_stack([x_of(gi), y_of(gj)])
        d = shapely.distance(floor, shapely.points(p))
        rim = (d > 1e-6) & (d <= FLOOR_RIM) & ~shapely.contains_xy(every_floor, p[:, 0], p[:, 1]) & ~wet[gj, gi] & ~np.isnan(grid[gj, gi])
        gi, gj, p, d = gi[rim], gj[rim], p[rim], d[rim]
        if len(gi):
            foot = shapely.get_coordinates(shapely.line_interpolate_point(edge, shapely.line_locate_point(edge, shapely.points(p))))
            away = (p - foot) / d[:, None]
            walled = np.ones(len(gi), dtype=bool)
            if len(open_end):
                walled = cKDTree(open_end).query(foot)[0] > step
            with np.errstate(invalid="ignore"), warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                top = np.nanmax([at(foot + away * r) for r in np.linspace(ramp.near, ramp.reach, 5)], axis=0)
                lift = walled & (top - grid[gj, gi] >= FLOOR_LIFT)
            grid[gj[lift], gi[lift]] = top[lift]
            floor_rim += int(lift.sum())

    # Places where all this makes things worse (terrain_keep.json): as the terrain model has them.
    kept = 0
    for place in keep:
        bx0, by0, bx1, by1 = place.bounds
        ia, ib = max(0, int(np.ceil((bx0 - x_of(0)) / step))), min(grid.shape[1] - 1, int(np.floor((bx1 - x_of(0)) / step)))
        ja, jb = max(0, int(np.ceil((by0 - y_of(0)) / step))), min(grid.shape[0] - 1, int(np.floor((by1 - y_of(0)) / step)))
        if ia > ib or ja > jb:
            continue
        gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
        on = shapely.contains_xy(place, x_of(gi), y_of(gj))
        gi, gj = gi[on], gj[on]
        grid[gj, gi] = bare[gj, gi]
        wet[gj, gi] = False
        terrace[gj, gi] = 0
        kept += len(gi)

    # A surveyed height the lattice can only show as a spike or a pit is left out: a
    # surface smaller than a cell (a terrace on a roof, a ramp down to a garage) gives one
    # lattice point its height, LONE or more above or below every point round it, where
    # the terrain model had it among them. And the other way round: a point the survey
    # left where it was when it moved every point round it goes with them.
    plain = ~wet & (terrace == 0) & ~np.isnan(grid)
    hi, lo, count = np.full(grid.shape, -np.inf, dtype=np.float32), np.full(grid.shape, np.inf, dtype=np.float32), np.zeros(grid.shape, dtype=np.int8)
    total = np.zeros(grid.shape, dtype=np.float32)
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            if not dj and not di:
                continue
            src = (slice(max(0, dj), grid.shape[0] + min(0, dj)), slice(max(0, di), grid.shape[1] + min(0, di)))
            dst = (slice(max(0, -dj), grid.shape[0] + min(0, -dj)), slice(max(0, -di), grid.shape[1] + min(0, -di)))
            ok = plain[src]
            v = grid[src]
            hi[dst] = np.where(ok, np.maximum(hi[dst], v), hi[dst])
            lo[dst] = np.where(ok, np.minimum(lo[dst], v), lo[dst])
            count[dst] += ok
            total[dst] += np.where(ok, v, 0)
    with np.errstate(invalid="ignore"):
        off = plain & (count >= 4) & ((grid > hi + LONE) | (grid < lo - LONE))
        lone = off & (bare <= hi + LONE) & (bare >= lo - LONE)
        behind = off & ~lone & (np.abs(grid - bare) < LONE / 2)
    grid[lone] = bare[lone]
    grid[behind] = (total[behind] / count[behind]).astype(np.float32)
    lone_points = int(lone.sum()) + int(behind.sum())
    del hi, lo, count, total, plain

    # Per tile: its heights, its labels (0 plain ground, 1 water, 2… its terraces) and the
    # terraces' outlines within it.
    # `ids`: per tile, its terraces' labels as numbers that are the same in every tile
    # (step_lines.lattice_reader reads past the tile's edge).
    soft = None
    if cut_edges:
        soft = shapely.union_all(cut_edges).difference(shapely.union_all(shapely.buffer(np.array(wall_lines, dtype=object), SOFT_NEAR)))
        shapely.prepare(soft)
    labels, outlines, ids, soft_edges = {}, {}, {}, {}
    ring = lambda r: np.round(shapely.get_coordinates(r)[:-1], 2).tolist()  # noqa: E731
    for (i, j), arr in tiles.items():
        rows, cols = slice(j * N - j0, j * N - j0 + N + 1), slice(i * N - i0, i * N - i0 + N + 1)
        arr[:] = grid[rows, cols]
        label = wet[rows, cols].astype(np.uint8)
        listed = []
        for g in np.unique(terrace[rows, cols]):
            if g == 0 or len(listed) >= 250:
                continue
            here = [q for q in shapely.get_parts(strips[g - 1].intersection(boxes[(i, j)])) if q.geom_type == "Polygon" and q.area > 0.5]
            if not here:
                continue
            listed.append({"label": 2 + len(listed), **({"cover": True} if g - 1 in covers else {}), "polys": [[ring(q.exterior), *(ring(r) for r in q.interiors)] for q in here]})
            label[(terrace[rows, cols] == g) & (label == 0)] = listed[-1]["label"]
            ids.setdefault((i, j), {})[listed[-1]["label"]] = int(g) + 1
        if soft is not None and listed:
            here = soft.intersection(boxes[(i, j)].buffer(2 * step))
            if not here.is_empty:
                soft_edges[(i, j)] = here
        labels[(i, j)] = label
        # Its water, where streets were taken out of it.
        if mapped is not None and label.any():
            was, now = mapped.intersection(boxes[(i, j)]), water.intersection(boxes[(i, j)])
            if was.area - now.area > 1:
                here = [q for q in shapely.get_parts(now) if q.geom_type == "Polygon" and q.area > 0.5]
                listed.insert(0, {"label": 1, "polys": [[ring(q.exterior), *(ring(r) for r in q.interiors)] for q in here]})
        if listed:
            outlines[(i, j)] = listed
    changed = ~np.isnan(bare) & (np.abs(grid - bare) > 0.05)
    return {"survey_rejected_vertices": rejected, "off_scan": counts.get("off_scan", 0), "off_scan_between": counts.get("off_scan_between", 0), "sunk_kerbs": int(sunk.sum()), "aloft": int(aloft.sum()), "deck_kerbs": int(decked.sum()), "over_kerbs": int(over_kerbs.sum()), "end_kerbs": int(at_end.sum()), "kerbs_skipped": counts.get("kerbs_skipped", 0), "scan_lower": counts.get("scan_lower", 0), "scan_upper": counts.get("scan_upper", 0), **({"kept_aloft": counts["kept_aloft"]} if "kept_aloft" in counts else {}), "surfaces": surfaces, "street_points": street_points, "far_from_survey": counts.get("far_from_survey", 0), "below_wall": counts.get("below_wall", 0), "scan_held": scan_held, "levelled_across": levelled_points, "streets_from_scan": scanned, "two_levels": two_levels, "under_points": under, "under_deck_humps": counts.get("under_deck_humps", 0), "feathered": feathered, "overhang_points": overhang, "water_points": int(wet.sum()), "water_levelled": levelled, "valley_points": valley, "bank_points": bank_points,
            "kept_by_hand": kept, "cut_streets": cuts, "retaining_walls": len(strips) - cuts - wall_tops, "wall_tops": wall_tops, "street_cells": freed, "retaining_metres": round(wall_length), "rail_cuttings": len(rail_cuts), "cuttings": len(cuttings), "portal_faces": len(faces), "terrace_off_streets_m2": round(off_streets), "wall_points": wall_points, "floor_points": floor_points, "floor_rim": floor_rim, "lone_points": lone_points,
            "changed": int(changed.sum()), "mean_change": float(np.abs(grid - bare)[changed].mean()) if changed.any() else 0.0,
            "labels": labels, "terraces": outlines, "terrace_ids": ids, "soft_edges": soft_edges,
            "faces": [line for line, *_ in faces], "mouths": sum(z is not None for z in zones), "mouth_points": mouth_points}
