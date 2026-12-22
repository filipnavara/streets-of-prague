"""Today's OpenStreetMap for one box of Prague, classified into what the game draws,
in local metres (a transverse Mercator centred on the area: +x east, +y north).

Used by build_tiles.py, which calls extract() chunk by chunk; the areas themselves
are defined here in AREAS.
"""

import math
import os
import random
import zlib
from pathlib import Path

import numpy as np
import osmnx as ox
import pandas as pd
import shapely
import shapely.affinity
import shapely.ops
from pyproj import Transformer
from shapely import STRtree
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

import barriers
import di_tracks
import dtm
import lanes
import pavements
import plots as garden_plots
import roofs
import sports
import verges
import wilsonova
import worn_paths
from build_cache import Timings
from kerbs import Kerbs, bridge_ends, estimate, tapered

AREAS = {
    # west, south, east, north (WGS84)
    "ujezd": (14.3985, 50.0765, 14.4155, 50.0865),
    # The historic centre: Hradčany and Malá Strana to Vinohrady, Smíchov and
    # Vyšehrad's edge to Letná's slope. About 4.3 x 3 km.
    "centrum": (14.390, 50.068, 14.450, 50.095),
    # The whole city (its administrative bounding box), 34 x 26 km.
    "praha": (14.2244, 49.9419, 14.7068, 50.1774),
    # Three 1 x 1 km pieces of the outer ring, to try street widths where the technical
    # map is thin or missing (plan 031): Nad Vinicemi in the north, Uhříněves's edge
    # in the south-east, and Vinoř in the east.
    "outer_n": (14.3849, 50.1523, 14.3989, 50.1613),
    "outer_se": (14.5571, 49.9972, 14.5711, 50.0062),
    "outer_e": (14.6936, 50.1093, 14.7076, 50.1183),
}

OUT = Path(__file__).resolve().parent.parent / "public" / "data"

CAR_ROADS = {"motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link", "secondary",
             "secondary_link", "tertiary", "tertiary_link", "residential", "unclassified", "living_street", "service"}
ROAD_WIDTH = {
    "motorway": 22, "trunk": 16, "primary": 14, "secondary": 12, "tertiary": 10, "residential": 8,
    "motorway_link": 7, "trunk_link": 7, "primary_link": 7, "secondary_link": 7, "tertiary_link": 6.5,
    "unclassified": 7, "living_street": 6, "service": 5, "pedestrian": 6,
    "footway": 3, "path": 2, "steps": 3, "cycleway": 2.5, "track": 3, "bridleway": 2,
}
LANE_WIDTH = 3.25
# Ways that may run through a building at street level: a pasáž, a gateway, an arcade.
PASSAGE_WAYS = {"footway", "path", "pedestrian", "steps", "corridor", "cycleway", "living_street", "service"}
# A way tagged tunnel=yes or covered (not tunnel=building_passage) is taken for a
# passage through buildings when at least this much of it is inside them; an arcade
# (covered=arcade), which runs along the street under the buildings' fronts, when
# ARCADE metres of it are.
INSIDE = 0.5
ARCADE = 3.0
# A tram track at street level that runs through buildings or closer to them than
# half this (an arch, or outlines drawn over the street it runs in) is kept open this
# wide where it does, and TRAM_REACH metres on, so you can drive along it as the tram does.
TRAM_PASSAGE = 3.6
TRAM_REACH = 3.0
COBBLES = ("sett", "cobblestone", "unhewn_cobblestone", "paving_stones")
# These OSM nodes put trees in the Národní traffic lane. IPR's surveyed trunks
# span the real row at the kerb, beyond the normal 2.5 m duplicate check.
MISPLACED_TREES = {"node/12052510184", "node/12052661477", "node/12052681021",
                   "node/12053152658", "node/12053175674"}
SQUARE_EDGE = 0.5  # m: avoid a remnant of a route ribbon along a square's edge
# `meadow` (meadows, grassland, scrub) and `lawn` (mown grass, and the lawns of housing
# estates) are kept apart from `park` and `garden` because they dry out differently in
# summer (src/groundSeason.ts); everything else treats them as the same green.
NATURAL_GROUND = ("park", "garden", "meadow", "lawn", "wood", "orchard", "water",
                  *sports.PITCH_KINDS)
# A car road at least this much of whose centre line runs on the technical map's
# surveyed surface is drawn from the survey (dtm.py); others, from OSM's tags.
SURVEYED = 0.5
# How far past its kerb a cobbled street's cobbles may reach (into its parking bays).
SETT_REACH = 4.0
FENCE_TOLERANCE = 0.25  # m: how far a fence's line may be straightened
GRID = 0.01  # metres, for overlaying the survey's surface
HOLE_STEP = 2.0   # m: a surveyed street is checked for holes in the survey's surface this often
HOLE_BARE = 0.5   # share of a step's width the survey must cover, or the step is a hole
HOLE_MIN = 4.0    # m: shorter holes are left (a crossing, a gap between two carriageways)
SURFACE_CELL = 100.0  # m: the survey's surface is cut into squares this size to find what lies near a street
SPARSE_OTHER = 0.04  # of a block's area: a few shops or sheds in a mostly empty block don't make it commercial
ROOF_ALONG = 3.0  # m of a street on the ground inside a raised carriageway over a tunnel for it to be the tunnel's roof (_roofs)
ROOF_GAP = 2.5  # m: a gap between a roof's carriageways up to twice this is a median on the roof too
ROOF_REACH = 8.0  # m round a tunnel's way that a roof is taken (_roofs)
SLIVER_AREA = 0.05  # m²: a walk's piece left smaller than this goes (_without)
DECK_ALONG = 8.0  # m of a street on the ground inside a raised carriageway for it to count as the street's (_deck)
DECK_NEAR = 15.0  # m: how much of a raised carriageway round a street gives its direction (_along)
DECK_ALIGN = 0.8  # cosine: a street within some 37° of a raised carriageway's direction runs along it
SETTLED_REACH = 30.0  # m: how far from a family house unmapped land counts as its surroundings
STREET_NEAR = 12.0  # m: the streets and pavements this near a block are the ones its plots face


_footfalls = {}


def _footfall(area):
    """The area's footfall map (worn_paths.Footfall), read once per worker; None if it has
    not been made (build_footfall.py)."""
    if area not in _footfalls:
        _footfalls[area] = worn_paths.Footfall.load(OUT / f"{area}_now")
    return _footfalls[area]


def _pavement_sides(tag):
    """(left, right): whether OSM says the street has a pavement on that side (sidewalk=*)."""
    both = tag("sidewalk") or tag("sidewalk:both")
    return tuple(both in ("both", "yes", side) or tag(f"sidewalk:{side}") == "yes" for side in ("left", "right"))


def road_width(hw, width=None, lanes=None):
    """Carriageway width: the width tag, else lanes x 3.25 m, else by class."""
    if width:
        return width
    if lanes and hw in CAR_ROADS and hw not in ("service", "living_street"):
        return lanes * LANE_WIDTH + (1.0 if hw.startswith(("motorway", "trunk", "primary")) else 0.5)
    return ROAD_WIDTH.get(hw, 6)


# What extract() asks OSM for.
FEATURE_TAGS = {
    "building": True, "building:part": True, "highway": True, "landuse": True, "leisure": True,
    "natural": True, "waterway": True, "railway": True, "amenity": True, "entrance": True,
    "barrier": ["wall", "city_wall", "fence", "hedge", "guard_rail"], "man_made": ["bridge", "pier"],
    "place": ["islet", "island", "square"], "historic": ["city_gate", "castle_wall"],
    "bridge": True, "area:highway": True,
}


def features_from_json(data):
    """The features extract() works on, from OSM data already read into osmnx's JSON
    (as ox.features_from_xml would make them, without reading the file again)."""
    gdf = ox.features._create_gdf([data], Polygon(), FEATURE_TAGS)
    return feature_rows(gdf.drop(columns=list(set(gdf.columns) & {"changeset", "timestamp", "uid", "user", "version"})))


def feature_rows(gdf):
    """(geometries, each feature's tags) of an osmnx features table. The table has a
    column for every tag any feature has (a thousand in the centre), so each feature
    keeps only its own: much smaller to keep and quicker to go through."""
    fr = gdf.reset_index()
    rows = [{} for _ in range(len(fr))]
    for c in fr.columns:
        if c != "geometry":
            v = fr[c].values
            for k in pd.notna(v).nonzero()[0]:
                rows[k][c] = v[k]
    return fr.geometry.values, rows


def extract(area: str, bbox=None, centre=None, source=None, features=None, ground=True,
            buildings_only=False, timings=None, stats=None) -> dict:
    """Fetch and classify everything in the area; geometry stays as shapely objects.

    `bbox` (WGS84) overrides the area's box, e.g. for one chunk of a large area, and
    `centre` (lon, lat) keeps the local metres of the whole area, so chunks line up.
    `source`: an .osm XML file already cut to the box, instead of asking Overpass;
    `features`: the features already read (features_from_json).
    `ground`: False leaves out the land use and the streets' surfaces ("areas" and
    "roads" come back empty), including unrelated land polygons and parking lots.
    `buildings_only`: only buildings and roof parts, without DTM or street work.
    `timings` and `stats`: optional dictionaries filled with durations and counts;
    they are not included in the returned geometry.
    """
    timer = Timings(timings)
    w, s, e, n = bbox or AREAS[area]
    lon0, lat0 = centre or ((w + e) / 2, (s + n) / 2)
    tf = Transformer.from_crs(
        "EPSG:4326",
        f"+proj=tmerc +lat_0={lat0} +lon_0={lon0} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m",
        always_xy=True,
    )
    x0, y0 = tf.transform(w, s)
    x1, y1 = tf.transform(e, n)
    clip = box(x0, y0, x1, y1)

    if features is None:
        ox.settings.use_cache = True
        ox.settings.cache_folder = str(Path(__file__).parent / ".cache")
        use_overpass_mirror()
        features = feature_rows(ox.features_from_xml(source, tags=FEATURE_TAGS) if source else ox.features_from_bbox((w, s, e, n), FEATURE_TAGS))
    geoms, rows = features
    if stats is not None:
        stats["features"] = len(rows)
    timer.lap("features")

    def col(row, k):
        v = row.get(k)
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return None
        return v

    def add_passage(g, hw, width):
        # A way through a building at street level (a gateway, an arcade, a pasáž):
        # drawn like any street, and cut through the building's footprint.
        for ls in _lines(g.intersection(clip)):
            passages.append({"hw": hw, "w": round(width, 1), "pts": _coords(ls)})

    def add_way(row, g, hw, width):
        cls = "road" if hw in CAR_ROADS else "path"
        if col(row, "bridge") not in (None, "no"):  # yes, viaduct, cantilever, …
            cls = "bridge"
        if cls != "bridge" and hw in ("path", "track", "bridleway") and col(row, "surface") not in ("paving_stones", "sett", "asphalt", "cobblestone"):
            cls = "dirt"
        if cls == "road" and col(row, "surface") in COBBLES:
            cls = "sett"  # most streets are asphalt; the rest keep their cobbles
        if cls == "path" and hw in ("pedestrian", "footway") and _square_surface(col(row, "surface")) == "square_setts":
            cls = "sett"  # a cobbled walking street has the same stones as its neighbours
        if hw == "footway" and col(row, "footway") == "crossing":
            crossings.extend(_coords(ls) for ls in _lines(g.intersection(clip)))
            return
        if hw not in CAR_ROADS and cls != "bridge":
            # What the surveyed pavement under it is paved with (pavements.py).
            paved_ways.extend((ls, "unpaved" if cls == "dirt" else col(row, "surface"), hw == "pedestrian") for ls in _lines(g))
        if hw in ("footway", "path") and col(row, "footway") not in ("traffic_island", "link"):
            sidewalks.extend((ls, width / 2, col(row, "footway") == "sidewalk") for ls in _lines(g))
        if hw in CAR_ROADS:
            # Sized kerb to kerb once the pavements and tracks are all in (kerbs.py).
            est = {**estimate(width, lambda k: col(row, k), not col(row, "width") and not col(row, "lanes")), "hw": hw,
                   "tunnel": col(row, "tunnel") not in (None, "no"), "pavement": _pavement_sides(lambda k: col(row, k))}
            car_ways.extend((ls, est, cls, hw != "service") for ls in _lines(g))
            return
        if ground:
            at_ground = (col(row, "bridge") in (None, "no")
                         and _ground_level(col(row, "layer"))
                         and _ground_level(col(row, "level")))
            # On paving these tags describe a route, not another surface. A part
            # crossing mapped greenery still needs a real path; decide below.
            route = at_ground and hw == "footway" and col(row, "footway") in ("traffic_island", "link")
            # (Widened into a ribbon once every way is in: pavements.ribbon.)
            walking_surfaces.append((g, cls, col(row, "surface"), at_ground, route))
            walking_widths.append((width / 2, hw == "footway" and col(row, "footway") == "sidewalk"))

    buildings = []
    parts = []  # building parts whose roof OSM describes (roofs.py), to colour IPR's roofs by
    areas: dict[str, list] = {}
    road_lines: dict[str, list] = {}
    walking_surfaces = []  # (line, class, surface tag, ground level, route only on paving)
    walking_widths = []  # for each of those: (half width, tagged as a street's pavement)
    paved_ways = []  # (line, surface tag, a walking street?) of the ways for walking
    rails, walls, fences, trees, weirs, crossings, passages = [], [], [], [], [], [], []
    marks = []  # painted lines on pitches, courts and tracks (sports.py), as polylines
    lots = []  # each parking area on its own, with how the cars stand in it
    homes = []  # landuse=residential, where gardens may be (see _gardens)
    streets = []  # car roads other than service roads, which cut residential areas into blocks
    car_ways = []  # (line, what its tags say, class, a street?), sized after the loop
    mapped_rails = []  # crash barriers as OSM maps them
    track_bridges = []  # railway and tram tracks on a bridge, for the bridges OSM has no outline of
    street_bridges = []  # streets and paths on a bridge, which carry their own decks
    sidewalks = []  # footways and paths with their half widths, which may run along a street
    drivable = []  # every car way as the road it covers, to keep inferred parking off it
    below = []  # (outline, orientation) of car parks under the streets (layer < 0)
    service = []  # those of them that aren't streets: they run through blocks of gardens
    wall_buildings = []  # wall polygons also mapped as buildings, for short gateways
    maybe = []  # ways that are passages if they run through buildings (passage_tags)
    tunnel_lines = []  # the ways in tunnels, which the map leaves out: what runs under a street's roof (_roofs)
    waterways = []
    extra_water = None
    trams = []  # tram tracks at street level, open where they run through buildings (TRAM_PASSAGE)
    squares = []  # (polygon, own surface, named outline only); decide after all ways and land
    square_ways = []  # (line, mapped surface) on the ground, including untagged ways
    stops = []  # (x, y) of public transport stops, which people cross the grass to reach (worn_paths.py)
    entrances = []  # (x, y) of the doors OSM maps on buildings, where those paths start
    ground_ways = set()  # the OSM ids of the passages among the ways tagged as tunnels

    # Every geometry into local metres in one go.
    if buildings_only:
        # (With the streets on buildings' roofs, which cut those buildings: on_roof.)
        chosen = [k for k, row in enumerate(rows) if col(row, "building") or col(row, "building:part")
                  or on_roof(col(row, "highway"), lambda t, row=row: col(row, t))]
        geoms, rows = np.asarray(geoms, dtype=object)[chosen], [rows[k] for k in chosen]
    else:
        # Draw physically surveyed through tracks even when maintenance has
        # interrupted their service. Keep the original features unmodified.
        works = [k for k, row in enumerate(rows) if col(row, "railway") in ("disused", "construction")]
        if works and (kept := di_tracks.retained()):
            rows = list(rows)
            for k in works:
                if rows[k].get("id") in kept:
                    rows[k] = {**rows[k], "railway": "rail"}
        # The tram, railway and funicular tracks onto their surveyed axes (di_tracks.py),
        # still in WGS84, where build_lines moves the same nodes for the trams' lines.
        tracks = [k for k, row in enumerate(rows) if col(row, "railway") in di_tracks.TAGS]
        moves = di_tracks.moved() if tracks else {}
        if moves:
            geoms = np.asarray(geoms, dtype=object).copy()
            geoms[tracks] = di_tracks.move_lines(geoms[tracks], moves)
    geoms = shapely.transform(geoms, lambda c: np.column_stack(tf.transform(c[:, 0], c[:, 1])))
    timer.lap("project")
    # The carriageways of the streets on a building's roof (on_roof), which a building on
    # the ground under them loses: by the tags' width, the same whichever layers are built.
    roof_ways = [g.buffer(road_width(col(row, "highway"), _float(col(row, "width")), _float(col(row, "lanes"))) / 2,
                          cap_style="flat", join_style="round")
                 for g, row in zip(geoms, rows)
                 if isinstance(g, (LineString, MultiLineString)) and on_roof(col(row, "highway"), lambda t, row=row: col(row, t))]
    # (Closed over the gaps between its carriageways: a median is on the roof too.)
    roofed = unary_union(roof_ways).buffer(ROOF_GAP / 2).buffer(-ROOF_GAP / 2) if roof_ways else None
    cut_by_streets = 0
    for g, row in zip(geoms, rows):
        if g is None or g.is_empty:
            continue
        osm_id = f"{row['element']}/{row['id']}"
        if not g.intersects(clip):
            continue

        b = col(row, "building")
        cover = roofs.OVERRIDES.get(osm_id) or roofs.cover(col(row, "roof:material"), col(row, "roof:colour"))
        if not b and cover and col(row, "building:part") and isinstance(g, (Polygon, MultiPolygon)):
            parts += [{"id": osm_id, "cover": cover, "rings": _rings(poly)}
                      for poly in _polys(g.buffer(0).intersection(clip)) if poly.area >= 1]
        if b and isinstance(g, (Polygon, MultiPolygon)):
            # Under the ground: a passage under a station's forecourt, a shelter or
            # a car park. Nothing of it stands above the street.
            if b == "construction" or col(row, "location") == "underground":
                continue
            g = g.buffer(0).intersection(clip)
            # Standing on the ground under a street on its roof: not where the street runs.
            cut = (roofed is not None and (_float(col(row, "min_height")) or 0) < ROOF_RAISED
                   and (_float(col(row, "layer")) or 0) <= 0 and g.intersects(roofed))
            if cut:
                g = g.difference(roofed)
                cut_by_streets += 1
            if col(row, "barrier") in ("wall", "city_wall") or col(row, "historic") == "castle_wall":
                wall_buildings.extend(_polys(g))
            for poly in _polys(g):
                # (Nor the slivers and scraps a cut leaves at a kerb or between streets.)
                if poly.area < 4 or (cut and (poly.area < ROOF_SCRAP or poly.buffer(-1.0).is_empty)):
                    continue
                buildings.append({
                    "id": osm_id,
                    "kind": b,
                    "name": col(row, "name"),
                    "h": _height(row, col, osm_id, poly.area),
                    "minh": _float(col(row, "min_height")) or 0,
                    "roof": col(row, "roof:shape"),
                    "church": b in ("church", "cathedral", "chapel") or col(row, "amenity") == "place_of_worship",
                    "part": bool(col(row, "building:part")),
                    **({"cover": cover} if cover else {}),
                    # A tram or bus stop's shelter mapped as a building (src/map/stopShelters.ts).
                    **({"shelter": 1} if col(row, "amenity") == "shelter"
                       and col(row, "shelter_type") in (None, "public_transport") else {}),
                    # A town wall or bastion also mapped as a building (the Hunger Wall):
                    # kept only where IPR's model has a building on it (layers.py).
                    **({"townWall": 1} if col(row, "barrier") in ("wall", "city_wall")
                       or col(row, "historic") in ("citywalls", "castle_wall") else {}),
                    "rings": _rings(poly),
                })
            continue

        if buildings_only:
            continue
        if isinstance(g, Point) and col(row, "entrance") in worn_paths.DOORS:
            entrances.append((g.x, g.y))
            continue
        if isinstance(g, Point) and (col(row, "highway") == "bus_stop" or col(row, "railway") in ("tram_stop", "halt", "station", "subway_entrance")):
            stops.append((g.x, g.y))
            continue
        # Track first: a tram lane that is also a street or a bus lane (Lidická, Anděl's
        # busways: OSM maps both on one way) carries its rails too.
        rw = col(row, "railway")
        on_bridge = col(row, "bridge") not in (None, "no") and isinstance(g, (LineString, MultiLineString))
        if on_bridge and col(row, "highway"):
            street_bridges.append(g)
        # Open metro depot sidings share the ordinary track geometry. Exclude
        # covered sections and negative levels even without a tunnel tag.
        if (rw == "subway" and col(row, "service") in ("yard", "siding")
                and all(col(row, key) in (None, "no") for key in ("covered", "tunnel", "indoor"))
                and col(row, "location") not in ("underground", "indoor")
                and all(_ground_level(col(row, key)) for key in ("layer", "level"))):
            rw = "rail"
        if rw in ("tram", "funicular", "rail") and isinstance(g, (LineString, MultiLineString)) and col(row, "tunnel") != "yes":
            for ls in _lines(g.intersection(clip)):
                rails.append({"kind": rw, "pts": _coords(ls), **({"bridge": True} if on_bridge else {})})
            if on_bridge and not col(row, "highway"):
                track_bridges.append(g)
            if (rw == "tram" and col(row, "bridge") in (None, "no")
                    and _ground_level(col(row, "layer")) and _ground_level(col(row, "level"))):
                trams.append(g)
        hw = col(row, "highway")
        if hw and isinstance(g, (LineString, MultiLineString)):
            if hw in ("proposed", "construction", "elevator", "platform", "bus_stop") or basement_passage(row, row["id"]):
                continue
            if (ground and hw in ("pedestrian", "footway", "living_street", "service")
                    and col(row, "footway") != "crossing" and col(row, "tunnel") in (None, "no")
                    and col(row, "bridge") in (None, "no")
                    and _ground_level(col(row, "layer"))
                    and _ground_level(col(row, "level"))):
                square_ways.extend((ls, _square_surface(col(row, "surface"))) for ls in _lines(g.intersection(clip)))
            width = road_width(hw, _float(col(row, "width")), _float(col(row, "lanes")))
            passage = passage_tags(hw, lambda k: col(row, k))
            gate = gate_candidate(hw, g, lambda k: col(row, k))
            if passage == "maybe" or gate:
                maybe.append((row, g, hw, width, gate))  # decided once all the buildings are in
                continue
            if passage:
                add_passage(g, hw, width)
            elif col(row, "tunnel"):
                tunnel_lines.extend(_lines(g))
                continue
            add_way(row, g, hw, width)
            continue
        if ground and hw == "pedestrian" and isinstance(g, (Polygon, MultiPolygon)):
            squares.append((g.buffer(0), col(row, "surface"), False))
            continue

        if rw in ("tram", "funicular", "rail") and isinstance(g, (LineString, MultiLineString)):
            continue

        if col(row, "barrier") == "guard_rail":
            # Not one on a bridge or a raised road (Nuselský most's central reservation,
            # layer 2): a fence stands on the ground, so it would stand in the valley.
            if isinstance(g, (LineString, MultiLineString)) and not col(row, "bridge") and not _above(col(row, "layer")):
                mapped_rails.extend(_lines(g.intersection(clip)))
            continue

        if col(row, "barrier") in ("fence", "hedge"):
            # A fence or hedge round a plot is a closed way, which osmnx may hand over as a polygon.
            line = g.boundary if isinstance(g, (Polygon, MultiPolygon)) else g
            if isinstance(line, (LineString, MultiLineString)):
                item = {"kind": col(row, "barrier")}
                h = _metres(col(row, "height"))
                if h and 0.3 <= h <= 4:
                    item["h"] = round(h, 1)
                for ls in _lines(line.intersection(clip)):
                    fences.append({**item, "pts": _coords(ls.simplify(FENCE_TOLERANCE))})
            continue

        if col(row, "barrier") in ("wall", "city_wall") or col(row, "historic") in ("city_gate", "castle_wall"):
            if isinstance(g, (LineString, MultiLineString)):
                for ls in _lines(g.intersection(clip)):
                    walls.append({"kind": col(row, "barrier") or col(row, "historic"), "name": col(row, "name"), "pts": _coords(ls)})
            continue

        if ground and col(row, "waterway") in ("river", "stream") and isinstance(g, (LineString, MultiLineString)):
            width = channel_width(row, col)
            if width:
                waterways.append((g, width))
            continue

        if col(row, "waterway") in ("weir", "dam") and isinstance(g, (LineString, MultiLineString)):
            for ls in _lines(g.intersection(clip)):
                weirs.append(_coords(ls))
            continue

        if col(row, "natural") == "tree" and isinstance(g, Point):
            if osm_id in MISPLACED_TREES:
                continue
            tree = [round(g.x, 1), round(g.y, 1)]
            if _conifer(col(row, "leaf_type"), col(row, "genus"), col(row, "species")):
                tree.append(1)
            trees.append(tree)
            continue

        if ground and isinstance(g, (Polygon, MultiPolygon)):
            if col(row, "landuse") == "residential":
                homes.append(g.buffer(0))
            kind = _area_kind(row, col)
            if kind == "pitch":
                for kind, part, painted in sports.classify(col(row, "leisure"), col(row, "sport"), col(row, "surface"),
                                                           col(row, "area"), g.buffer(0), osm_id):
                    areas.setdefault(kind, []).append(part)
                    marks.extend(painted)
            elif kind == "square":
                outline = col(row, "place") == "square" and not col(row, "area:highway")
                squares.append((g.buffer(0), col(row, "surface"), outline))
            elif kind == "parking" and _below(col(row, "layer")):
                # A car park on a level under the streets (layer < 0) shows only where
                # nothing runs over it: decided once the carriageways are known.
                if col(row, "parking") not in UNDER_COVER:
                    below.append((g.buffer(0), col(row, "orientation")))
                continue
            elif kind:
                areas.setdefault(kind, []).append(g.buffer(0))
            if kind == "parking" and col(row, "parking") not in UNDER_COVER:
                o = col(row, "orientation")
                for poly in _polys(g.buffer(0).intersection(clip)):
                    lots.append({"o": o if o in ORIENTATIONS else None, "poly": poly})
            elif (col(row, "man_made") == "bridge" or col(row, "bridge")) and not b:
                areas.setdefault("bridge", []).append(g.buffer(0))

    if waterways:
        extra_water = channel_water(waterways, areas.get("water", []))
        if not extra_water.is_empty:
            areas.setdefault("water", []).append(extra_water)
    if area == "praha":
        _add_moravkova_1685(buildings, tf, clip)
    timer.lap("feature_loop")
    if stats is not None:
        stats.update(buildings=len(buildings), car_ways=len(car_ways), sidewalks=len(sidewalks), cut_by_streets=cut_by_streets)
    if buildings_only:
        return {"buildings": buildings, "parts": parts}

    # Passages tagged as tunnels or as covered ways: the ones that run through buildings.
    if maybe or trams:
        shapes = [Polygon(b["rings"][0], b["rings"][1:]) for b in buildings]
        btree = STRtree(shapes)
        for g in trams:
            hits = btree.query(g.buffer(TRAM_PASSAGE / 2), predicate="intersects")
            if not len(hits):
                continue
            crowded = g.intersection(unary_union([shapes[k] for k in hits]).buffer(TRAM_PASSAGE / 2))
            if crowded.length >= 1:
                add_passage(g.intersection(crowded.buffer(TRAM_REACH)), "tram", TRAM_PASSAGE)
        for row, g, hw, width, gate in maybe:
            if gate:
                # A wall can be much thinner than the way through it. Require a
                # complete crossing, not a tunnel ending in or grazing a building.
                through = any(g.crosses(wall) and g.boundary.disjoint(wall) for wall in wall_buildings)
            else:
                hits = btree.query(g, predicate="intersects")
                inside = unary_union([shapes[k] for k in hits]).intersection(g).length if len(hits) else 0
                through = inside >= (min(ARCADE, INSIDE * g.length) if col(row, "covered") == "arcade" else INSIDE * g.length)
            if through:
                add_passage(g, hw, width)
                if row["element"] == "way":
                    ground_ways.add(int(row["id"]))
            elif col(row, "tunnel"):
                tunnel_lines.extend(_lines(g))
                continue
            add_way(row, g, hw, width)

    timer.lap("passages")

    # The streets as surveyed, where the technical map has them (within Prague).
    surface = shapely.intersection(dtm.streets((w, s, e, n), tf.transform), clip, grid_size=GRID)
    # Where OSM has a street on the ground but the survey has it above (on a deck), the
    # survey's carriageway is the street's surface, and its ground under it isn't seen.
    raised = dtm.raised((w, s, e, n), tf.transform)
    on_ground = [ls for ls, est, cls, _ in car_ways if cls != "bridge" and not est["tunnel"]]
    deck = _deck(raised, on_ground, [ls for ls, _, cls, _ in car_ways if cls == "bridge"])
    if not deck.is_empty:
        deck = _areas(shapely.intersection(deck, clip, grid_size=GRID))
        surface = _areas(shapely.union(_areas(surface), deck, grid_size=GRID))
    # The streets are measured kerb to kerb on the survey's carriageways, the raised ones a
    # street on the ground meets included: a bridge's own width comes from its deck there
    # (the ramps at Radotín came out a lane narrow without it). Only drawn where _deck says.
    met = _met(raised, on_ground)
    measure = _areas(shapely.union(_areas(surface), _areas(shapely.intersection(met, clip, grid_size=GRID)), grid_size=GRID)) \
        if not met.is_empty else surface
    # A street on a tunnel's roof: the survey has its carriageway up on the roof and the
    # underpass's pavement on the ground under it, which was drawn over the street, a pale
    # band across Jeremiášova's carriageways by Stodůlky. The roof's carriageway is the
    # street's surface (after the kerbs are measured: it can reach past them to the
    # underpass's mouth), and the pavements under it go (below).
    street_roofs = _roofs(raised, on_ground, tunnel_lines + [ls for ls, est, _, _ in car_ways if est["tunnel"]])
    if not street_roofs.is_empty:
        surface = _areas(shapely.union(_areas(surface), _areas(shapely.intersection(street_roofs, clip, grid_size=GRID)), grid_size=GRID))
    timer.lap("dtm_streets")
    kerbs = Kerbs(sidewalks, [LineString(r["pts"]) for r in rails if r["kind"] == "tram"], [w[0] for w in car_ways], measure)
    timer.lap("kerb_index")
    # Streets with no width, lanes or survey: by their setting and the room there is (lanes.py).
    # (Only the mapped fences and walls: the plots' fences are made later, from the streets.)
    setting = lanes.Setting(buildings, [*fences, *walls])
    car_lines = [w[0] for w in car_ways]
    lanes.apply(setting, kerbs, car_lines, [w[1]["hw"] for w in car_ways], [w[1] for w in car_ways],
                [not w[1]["guessed"] for w in car_ways])
    timer.lap("street_widths")
    if not ground:
        return {
            "area": area, "bbox": (w, s, e, n), "box": (x0, y0, x1, y1), "clip": clip,
            "buildings": buildings, "parts": parts, "areas": {}, "roads": {}, "rails": rails,
            "walls": walls, "fences": fences, "trees": trees, "weirs": weirs, "crossings": crossings, "passages": passages,
            "ground_ways": ground_ways, "marks": [], "ways": [],
            "lots": lots, "kerbs": kerbs, "drives": [], "setting": setting, "plots": [], "patches": {}, "sheds": [],
        }
    lines = [w[0] for w in car_ways]
    measured = kerbs(lines, [w[1] for w in car_ways])
    shares = kerbs.surveyed(lines)
    # A bridge the survey has no deck for is as wide as the street it carries on from
    # (only where it's drawn: shoulders, guard rails and verges leave bridges out).
    decks = [w[2] == "bridge" for w in car_ways]
    ends = bridge_ends(lines, kerbs, [w[1] for w in car_ways], decks, [d and s < SURVEYED for d, s in zip(decks, shares)])
    timer.lap("kerb_measure")
    surveyed, sett_near = [], []  # (centre line, cobbled?) of streets drawn from the survey
    cells = None  # the survey's surface in squares, for _survey_holes (made when first needed)
    overhead = []  # the carriageways of car ways not in a tunnel, which hide what lies under them
    for k, ((ls, est, cls, street), (left, right), share) in enumerate(zip(car_ways, measured, shares)):
        # Each side out to its kerb, and round ends so streets join up at crossroads.
        # (The pieces are merged with all the others below, so not one by one here.)
        # A bridge as wide as the street on the ground is, at each end, goes over from
        # one to the other along its length, with square ends that meet that street.
        pieces = [tapered(ls, (left, right), ends[k])] if k in ends else [
            ls.buffer(left, single_sided=True), ls.buffer(-right, single_sided=True),
            ls.buffer(min(left, right), cap_style="round", join_style="round")]
        drivable.extend(pieces)
        if not est["tunnel"]:
            overhead.extend(pieces)
        if street:
            streets.extend(pieces)
        else:
            service.extend(pieces)
        if cls != "bridge" and share >= SURVEYED:
            # The survey has this street: it's drawn from there (below); what OSM
            # says is only what it's paved with.
            surveyed.append((ls, cls == "sett", est["hw"], left, right))
            if cls == "sett":
                sett_near.append(ls.buffer(max(left, right) + SETT_REACH))
            if not est["tunnel"]:
                cells = cells or _Cells(surface)
                holes = _survey_holes(ls, left, right, cells)
                if holes:
                    road_lines.setdefault(cls, []).extend(holes)
            continue
        road_lines.setdefault(cls, []).extend(pieces)
    timer.lap("road_buffers")
    # The car parks under the streets, less what of them a street on the ground covers: the
    # one on the main station's lower drive (way 1293039163, layer -1) runs on under
    # Wilsonova, and its residents' blue bay lines were painted across the six lanes.
    if below:
        over = unary_union(overhead) if overhead else Polygon()
        for g, o in below:
            open_ = g.difference(over) if not over.is_empty else g
            # (Not the slivers left between a street's carriageways: too small to park in.)
            kept = [part for part in _polys(open_) if part.area >= BELOW_MIN_AREA and not part.buffer(-1.0).is_empty]
            if not kept:
                continue
            open_ = unary_union(kept)
            areas.setdefault("parking", []).append(open_)
            for poly in _polys(open_.intersection(clip)):
                lots.append({"o": o if o in ORIENTATIONS else None, "poly": poly})
    if not surface.is_empty:
        # Each street's own carriageway is paved like the street, the more important
        # street through the junction (_paving_owners); what's left goes to the nearest
        # street, cobbles where it's a cobbled one close by, asphalt elsewhere,
        # including the surveyed car parks and lanes OSM doesn't have.
        # (Snapped to a centimetre grid: the survey's surface and the Voronoi cells meet
        # at countless near-coincident edges, which exact overlay trips over. Snapping
        # can also squash a sliver into a line, so only the areas are kept each time.)
        surface = _areas(surface)
        setts = Polygon()
        if sett_near:
            region, own = _paving_owners(surveyed, surface)
            setts = _areas(shapely.intersection(region, unary_union(sett_near), grid_size=GRID))
            setts = _areas(shapely.intersection(surface, setts, grid_size=GRID))
            # Only where it carries on a cobbled street's own paving: a corner the
            # nearest street reaches past another street's carriageway is left as it
            # is, not made an island of setts.
            pieces = shapely.get_parts(setts)
            setts = _areas(unary_union(pieces[shapely.intersects(pieces, own.buffer(.05))])) if len(pieces) else setts
        road_lines.setdefault("sett", []).append(setts)
        road_lines.setdefault("road", []).append(_areas(shapely.difference(surface, setts, grid_size=GRID)))
    timer.lap("cobble_voronoi")
    # Route-only links may cross the housing-estate lawns inferred from blocks,
    # or surveyed green that OSM hasn't mapped. Decide after those surfaces too.
    land = {f"dtm_{kind}": _areas(geom.intersection(clip).difference(deck))
            for kind, geom in dtm.land((w, s, e, n), tf.transform).items()}
    timer.lap("dtm_land")
    # The footpaths as ribbons with square ends (pavements.py).
    meet = pavements.joints([g for g, *_ in walking_surfaces])
    walking_surfaces = [(pavements.ribbon(g, half, meet), *rest)
                        for (g, *rest), (half, _) in zip(walking_surfaces, walking_widths)]
    # The pavements, islands and tram beds the technical map has surveyed (pavements.py).
    walks = {} if pavements.DERIVED_ONLY else dtm.walks((w, s, e, n), tf.transform)
    if walks and not street_roofs.is_empty:
        # (And not under the medians between a roof's carriageways.)
        walks = _without(walks, street_roofs.buffer(ROOF_GAP).buffer(-ROOF_GAP))
    paved, walked = pavements.surveyed(
        walks, surface, paved_ways,
        unary_union([g for k, g in land.items() if k != "dtm_yard"]), clip, stats)
    timer.lap("surveyed_pavements")
    # Where family houses stand on land nobody mapped (no residential area, no survey,
    # no mapped use), that land is gardens and meadow too, not pavement.
    spoken_for = [*(g for k, v in areas.items() if k not in NATURAL_GROUND for g in v),
                  *(g for v in road_lines.values() for g in v), *land.values(), *(p for p, _, _ in squares), walked]
    # (A block of gardens starts behind the surveyed pavement, not at the kerb, so the
    # plots, their fences and gates stand at the pavement's back edge.)
    gardens, lawns, plot_fences, drives, on_plots = _gardens(
        homes, buildings, [*streets, *(p for p in shapely.get_parts(shapely.simplify(walked, 0.1)) if p.geom_type == "Polygon")], clip,
        [LineString(f["pts"]) for f in fences] + [LineString(wl["pts"]) for wl in walls],
        unmapped=[g for g in spoken_for if not g.is_empty],
        ways=[g for g in [*service, *road_lines.get("path", []), *road_lines.get("dirt", []), *(ws[0] for ws in walking_surfaces)]
              if not g.is_empty and g.geom_type in ("Polygon", "MultiPolygon")])
    fences.extend(plot_fences)
    timer.lap("gardens")
    natural = unary_union([gardens, lawns, *(g for k in NATURAL_GROUND for g in areas.get(k, [])),
                          *(g for k, g in land.items()
                            if k in ("dtm_green", "dtm_garden", "dtm_wood", "dtm_pitch"))])
    # A named square can contain mapped, surveyed or inferred lawns. Decide its
    # paved remainder only after all those sources are in; explicit surface areas
    # keep their paving even when green also covers them.
    square_lines = [line for line, _ in square_ways]
    square_tree = STRtree(square_lines) if square_lines else None
    named_squares, explicit_squares = [], []
    for poly, surface_tag, outline in squares:
        if outline and not natural.is_empty:
            poly = _areas(poly.difference(natural))
        if poly.is_empty:
            continue
        kind = _square_surface(surface_tag) if surface_tag is not None else _square_from_ways(poly, square_ways, square_tree)
        areas.setdefault(kind or "square", []).append(poly)
        (named_squares if outline else explicit_squares).append(poly)
    # The surveyed pavements take the place of the footways' ribbons along them; mapped
    # pedestrian areas and car parks keep their own paving.
    walking_surfaces = pavements.without_survey(walking_surfaces, [beside for _, beside in walking_widths], walked)
    kept = pavements.square_paving_mask(named_squares, explicit_squares, areas.get("parking", []), walks, surface)
    for key, geom in pavements.outside(paved, kept).items():
        road_lines.setdefault(key, []).append(geom)
    timer.lap("surveyed_pavements")
    for cls, geom in _walking_surfaces(walking_surfaces, areas, natural):
        road_lines.setdefault(cls, []).append(geom)
    timer.lap("squares_walking_surfaces")
    # A gravel shoulder beside the through roads sized from their setting (lanes.py).
    # After the walking surfaces, which take a square's paving for a path's.
    strips = lanes.shoulders(setting, kerbs, lines, [w[1]["hw"] for w in car_ways], [w[1]["guessed"] for w in car_ways],
                             measured, [w[2] == "bridge" for w in car_ways], SURVEYED)
    if strips:
        wet = unary_union(areas.get("water", []))
        areas.setdefault("square_loose", []).append(unary_union(strips).difference(wet))
    timer.lap("shoulders")
    # Crash barriers along the motorways and expressways (barriers.py). Kept out of
    # `fences` until here: they are not something a street is sized against or a
    # garden's edge.
    rails_beside = barriers.guard_rails(lines, [w[1]["hw"] for w in car_ways], measured,
                                        [w[2] == "bridge" or w[1]["tunnel"] for w in car_ways], drivable, mapped_rails)
    fences.extend({"kind": "guard_rail", "pts": _coords(piece)}
                  for ln in rails_beside for piece in _lines(ln.intersection(clip)) if piece.length >= 1)
    timer.lap("guard_rails")
    lots.extend(_inferred_lots(dtm.parking((w, s, e, n), tf.transform).intersection(clip),
                               [land.get("dtm_yard", Polygon()), *areas.get("yard", [])],
                               lots, buildings, drivable, natural, [w[0] for w in car_ways], clip))
    timer.lap("inferred_lots")
    road_polys = {k: unary_union(v) for k, v in road_lines.items()}
    own_decks = track_decks(track_bridges, areas.get("bridge", []), street_bridges)
    if own_decks:
        areas.setdefault("bridge", []).extend(own_decks)
    if stats is not None:
        stats["track_decks"] = len(own_decks)
    area_polys = {k: unary_union(v).intersection(clip) for k, v in areas.items()}
    if extra_water is not None and not extra_water.is_empty:
        area_polys["channel"] = extra_water.intersection(clip)  # terrain only, for the banks
    # The paths' ribbons tidied (plan 018), before they are cut to the chunk.
    keep_off = [*(road_polys[k] for k in ("road", "sett") if k in road_polys), area_polys.get("water", Polygon()),
                *(Polygon(b["rings"][0], b["rings"][1:]) for b in buildings)]
    for k in ("path", "dirt"):
        if k in road_polys and not pavements.DERIVED_ONLY:
            road_polys[k] = pavements.tidy(road_polys[k], keep_off)
    road_polys = {k: g.intersection(clip) for k, g in road_polys.items()}
    timer.lap("road_land_unions")
    area_polys.update(land)
    if area in ("praha", "centrum") and w < 14.436 and e > 14.433 and s < 50.085 and n > 50.081:
        lots = wilsonova.upper_road(road_polys, area_polys, lots, clip, tf.transform)
    if not gardens.is_empty:
        area_polys["garden"] = unary_union([area_polys.get("garden", gardens), gardens])
    if not lawns.is_empty:
        area_polys["lawn"] = unary_union([area_polys.get("lawn", lawns), lawns])
    # Roadside verges (verges.py): the narrow grass along a carriageway, and outside the
    # survey the land nobody mapped, which would otherwise be paved to the fields' edge.
    footprints = [Polygon(b["rings"][0], b["rings"][1:]) for b in buildings]
    carriageway = unary_union([road_polys.get(k, Polygon()) for k in ("road", "sett")])
    grassy = unary_union([area_polys.get(k, Polygon()) for k in ("lawn", "park", "meadow", "dtm_green")])
    verge = unary_union([
        verges.strips(grassy, carriageway),
        verges.unmapped(clip, [*area_polys.values(), *road_polys.values(), *footprints, *(lot["poly"] for lot in lots),
                               *(LineString(r["pts"]).buffer(3.0) for r in rails)],
                        lambda xs, ys: dtm.covered(*tf.transform(xs, ys, direction="INVERSE")),
                        [footprints[k] for k, b in enumerate(buildings) if b["kind"] in NOT_HOMES and not b["part"]],
                        [(ls, half, side) for (ls, est, cls, _), (left, right) in zip(car_ways, measured)
                         if cls != "bridge" and not est["tunnel"]
                         for half, side, on in ((left, 1, est["pavement"][0]), (right, -1, est["pavement"][1])) if on])])
    if not verge.is_empty:
        area_polys["verge"] = _areas(verge.intersection(clip))
    if stats is not None:
        stats["verge_m2"] = round(verge.area)
    timer.lap("verges")
    grass = unary_union([lawns, area_polys.get("meadow", Polygon()), area_polys.get("dtm_green", Polygon()), area_polys.get("verge", Polygon())])
    if not grass.is_empty:
        flats = dict(enumerate(footprints))
        blocks = [k for k, b in enumerate(buildings)
                  if b["kind"] in ("apartments", "residential", "dormitory") and not b["part"] and flats[k].area >= 250]
        # A list, not one joined shape: worn_paths only asks whether a line crosses any.
        obstacles = [*flats.values(), area_polys.get("water", Polygon()), area_polys.get("parking", Polygon()),
                     road_polys.get("road", Polygon()), road_polys.get("bridge", Polygon()),
                     *(LineString(f["pts"]).buffer(0.3) for f in [*fences, *walls])]
        worn = worn_paths.worn_paths(grass, flats, blocks, stops,
                                     [ls for ls, _, _ in sidewalks], [w[0] for w in car_ways], obstacles,
                                     entrances, _footfall(area))
        core, rim = worn_paths.ribbons(worn)
        if core is not None:
            area_polys["worn"] = _areas(core.intersection(clip))
            area_polys["worn_edge"] = _areas(rim.intersection(clip))
        if stats is not None:
            stats.update(worn_paths=len(worn), entrances=len(entrances))
    timer.lap("worn_paths")
    return {
        "area": area, "bbox": (w, s, e, n), "box": (x0, y0, x1, y1), "clip": clip,
        "buildings": buildings, "parts": parts, "areas": area_polys, "roads": road_polys, "rails": rails,
        "tree_road": carriageway, "surveyed_surface": surface,
        "walls": walls, "fences": fences, "trees": trees, "weirs": weirs, "crossings": crossings, "passages": passages,
            "ground_ways": ground_ways, "marks": marks,
        # Every street and path on the ground with half its width: what a surveyed wall
        # or fence mustn't close (dtm_walls.py).
        "ways": [(ls, half) for ls, half, _ in sidewalks] + [(ls, 3.0) for ls in lines],
        "lots": lots, "kerbs": kerbs, "drives": drives, "setting": setting,
        # What stands on the plots of family houses (plots.py), drawn over the garden.
        "plots": [{"b": p["b"], "poly": p["poly"], **({"gate": p["gate"]} if p["gate"] else {}), **({"strip": 1} if p["strip"] else {})}
                  for p in on_plots.get("plots", [])],
        "patches": {kind: unary_union(on_plots[key]).intersection(clip) for kind, key in (("paving", "paving"), ("bed", "beds"), ("pool", "pools"))
                    if on_plots.get(key)},
        "sheds": on_plots.get("sheds", []),
    }


SQUARE_SURFACES = {
    "sett": "square_setts", "cobblestone": "square_setts", "unhewn_cobblestone": "square_setts",
    "paving_stones": "square", "concrete:plates": "square", "paved": "square", "concrete": "square",
    "asphalt": "square_asphalt",
    "compacted": "square_loose", "unpaved": "square_loose", "sand": "square_loose",
    "gravel": "square_loose", "fine_gravel": "square_loose",
}


def _square_surface(value):
    """The drawn surface of one square or of a line that crosses it."""
    return SQUARE_SURFACES.get(str(value).strip().lower()) if value is not None else None


def _ground_level(value):
    """A missing or single numeric zero level; ambiguous/multiple levels stay drawn."""
    if value is None:
        return True
    try:
        return float(str(value).strip()) == 0
    except (TypeError, ValueError):
        return False


def _along(g, lines, tree):
    """The pieces of `lines` inside the carriageway `g` that run along it, each with the
    carriageway's width there. A street crossing under it is left out: under Nuselský
    most each of five streets passes some 10 m through each 9.5 m carriageway."""
    out = []
    for k in tree.query(g, predicate="intersects"):
        for piece in _lines(g.intersection(lines[k])):
            if piece.length < 1:
                continue
            # The carriageway's direction near the piece: the long side of the smallest
            # rectangle round the part of it within DECK_NEAR m.
            rect = g.intersection(piece.buffer(DECK_NEAR)).minimum_rotated_rectangle
            if rect.geom_type != "Polygon":
                continue
            corners = np.asarray(rect.exterior.coords)[:3]
            sides = np.diff(corners, axis=0)
            lengths = np.hypot(*sides.T)
            if lengths.min() == 0:
                continue
            axis = sides[np.argmax(lengths)] / lengths.max()
            a, b = np.asarray(piece.coords[0]), np.asarray(piece.coords[-1])
            if np.hypot(*(b - a)) and abs(np.dot(b - a, axis)) / np.hypot(*(b - a)) >= DECK_ALIGN:
                out.append((piece, lengths.min()))
    return out


def _met(raised, lines):
    """The surveyed carriageways above the ground that streets on the ground pass through
    or under for DECK_ALONG m or more in all, as one shape."""
    if not len(raised) or not lines:
        return Polygon()
    tree = STRtree(lines)
    keep = [g for g in raised
            if sum(g.intersection(lines[k]).length for k in tree.query(g, predicate="intersects")) >= DECK_ALONG]
    return unary_union(keep) if keep else Polygon()


def _roofs(raised, lines, tunnels):
    """The surveyed carriageways above the ground (dtm.raised) that a street on the ground
    runs through for ROOF_ALONG m or more and a way in a tunnel (`tunnels`) passes under:
    the street on the tunnel's roof, as one shape. Only within ROOF_REACH m of the tunnel's
    way: a bridge's whole carriageway can be one strip 600 m long (Nuselský most)."""
    if not len(raised) or not lines or not tunnels:
        return Polygon()
    tree, under = STRtree(lines), STRtree(tunnels)
    keep = []
    for g in raised:
        hits = under.query(g, predicate="intersects")
        if len(hits) and sum(g.intersection(lines[k]).length for k in tree.query(g, predicate="intersects")) >= ROOF_ALONG:
            keep.append(g.intersection(unary_union([tunnels[k].buffer(ROOF_REACH) for k in hits])))
    return unary_union(keep) if keep else Polygon()


def _without(walks, cut):
    """The survey's walks ({kind: polygons}) less `cut`, the pieces left of each."""
    out = {}
    for kind, polys in walks.items():
        left = shapely.get_parts(shapely.difference(polys, cut, grid_size=GRID))
        left = left[np.isin(shapely.get_type_id(left), (3, 6)) & (shapely.area(left) > SLIVER_AREA)]
        if len(left):
            out[kind] = left
    return out


def _deck(raised, lines, bridges=()):
    """The surveyed carriageways above the ground (dtm.raised) that a street on the ground
    runs along for DECK_ALONG m or more, as one shape. Where OSM has the deck as a bridge
    (`bridges`, its bridge ways, run along it too), the bridge is drawn from that and only
    the metres the street on the ground runs along it are kept, not the whole deck."""
    if not len(raised) or not lines:
        return Polygon()
    tree = STRtree(lines)
    over = STRtree(list(bridges)) if len(bridges) else None
    keep = []
    for g in raised:
        along = _along(g, lines, tree)
        if sum(p.length for p, _ in along) < DECK_ALONG:
            continue
        if over is not None and sum(p.length for p, _ in _along(g, bridges, over)) >= DECK_ALONG:
            keep.append(g.intersection(unary_union([p.buffer(w, cap_style="flat") for p, w in along])))
        else:
            keep.append(g)
    return unary_union(keep) if keep else Polygon()


def _walking_surfaces(ways, areas, natural=None):
    """Remove only a ground-level ribbon that repeats a square's material.

    Keep unknown explicit materials, unlike an untagged route, and keep bridges
    and raised ways. Use full polygons before chunk/tile clipping so an edge or
    a hole has the same treatment on both sides of a seam.
    """
    if natural is None:
        natural = unary_union([g for k in NATURAL_GROUND for g in areas.get(k, [])])
    squares, paving = {}, {}
    for kind in ("square", "square_setts", "square_asphalt", "square_loose"):
        poly = unary_union(areas.get(kind, []))
        paving[kind] = poly
        # Enlarge into surrounding paving, never into a lawn or pond. In particular
        # a green hole narrower than 1 m must not disappear under the edge margin.
        squares[kind] = poly.buffer(SQUARE_EDGE).difference(natural.difference(poly))
    all_squares = unary_union(list(squares.values()))
    green = natural.difference(unary_union(areas.get("water", [])))
    distinct = {kind: unary_union([green, *(p for k, p in paving.items() if k != kind)])
                for kind in {_square_surface(tag) for _, _, tag, _, route in ways if route and tag is not None}}
    for geom, cls, tag, at_ground, route in ways:
        kind = _square_surface(tag)
        if route:
            # A route tag is not evidence that an explicitly different material
            # is redundant (e.g. an asphalt link across granite setts).
            geom = _areas(geom.intersection(green if tag is None else distinct[kind]))
        if at_ground:
            mask = all_squares if tag is None else squares.get(kind)
            if mask is not None and not mask.is_empty:
                geom = _areas(geom.difference(mask))
        if not geom.is_empty:
            yield cls, geom


def _square_from_ways(poly, ways, tree):
    """Inherit only a clear majority of at least 30 m of mapped, ground-level ways."""
    if tree is None:
        return None
    lengths = {}
    total = 0.0
    for i in tree.query(poly, predicate="intersects"):
        line, kind = ways[i]
        length = line.intersection(poly).length
        total += length
        if kind:
            lengths[kind] = lengths.get(kind, 0.0) + length
    if not lengths or total == 0:
        return None
    kind, length = max(lengths.items(), key=lambda item: item[1])
    return kind if length >= 30 and length >= 0.6 * total else None


CONIFERS = ("picea", "pinus", "abies", "larix", "taxus", "thuja", "juniperus", "cedrus", "pseudotsuga", "cupressus", "tsuga", "chamaecyparis", "metasequoia")


def _conifer(leaf_type, genus, species):
    """Whether an OSM tree's tags say it is a conifer (needles, or a conifer's genus)."""
    if leaf_type:
        return str(leaf_type) == "needleleaved"
    name = str(genus or species or "").strip().lower()
    return name.startswith(CONIFERS)


def basement_passage(tags, way_id=None):
    """A passage or indoor walking route entirely below street level."""
    if way_id in wilsonova.LOWER_WAYS and (_below(tags.get("layer")) or _below(tags.get("level"))):
        return True
    if tags.get("tunnel") == "building_passage":
        if tags.get("location") == "underground":
            return True
    elif tags.get("highway") not in ("footway", "pedestrian", "corridor", "path", "steps"):
        return False
    return tags.get("indoor") == "yes" and all(_below(level) for level in str(tags.get("level", "")).split(";"))


def gate_candidate(hw, line, get):
    """A short pedestrian tunnel under a wall, with both ends at street level."""
    return (hw in ("footway", "path", "pedestrian") and line.length <= 8
            and get("tunnel") == "yes" and _float(get("layer")) == -1
            and not get("covered") and not get("indoor") and get("location") != "underground"
            and str(get("level") or "0").strip() == "0")


def passage_tags(hw, get):
    """Whether a way is a passage through a building at street level, by its tags
    (`get`: a tag's value or None): True for tunnel=building_passage, "maybe" for a
    way tagged as a tunnel or as covered that could be one (it is if it runs through
    buildings, INSIDE), else False. Not below the street: a metro station's corridors,
    an underpass."""
    tunnel, covered = get("tunnel"), get("covered")
    layer = _float(get("layer")) or 0
    if tunnel == "building_passage":
        return layer >= -1
    if hw not in PASSAGE_WAYS or not (tunnel == "yes" or (not tunnel and covered in ("yes", "arcade"))):
        return False
    # Arcades are often put a layer down, under the building.
    if layer not in (0, -1) or (layer == -1 and not covered) or str(get("level") or "0").strip() != "0":
        return False
    return "maybe"


# A building whose underside is this high (m) or more stands over the street, not under it
# (RAISED in src/tiles.ts).
ROOF_RAISED = 3.0
# Gaps narrower than this between the carriageways of streets on a roof are cut with them:
# the median between Wilsonova's carriageways over the station hall was left standing as
# a strip of the hall 7 m high and 145 m long.
ROOF_GAP = 8.0  # m
ROOF_SCRAP = 25.0  # m²: a piece of a building cut by such streets smaller than this goes


def on_roof(hw, get):
    """Whether a way is a street on the roof of what's under it: mapped a layer up but
    not as a bridge or a tunnel (`get`: a tag's value or None). Wilsonova (layer 1) runs
    over Hlavní nádraží's hall like that, and the hall stood solid across its six lanes.
    Not service roads: those mapped a layer up are rooftop car parks (Šestka, Westfield
    Černý Most, Globus, garages), on the roof itself, not at the street's height."""
    if hw not in CAR_ROADS or hw == "service" or (_float(get("layer")) or 0) < 1:
        return False
    return get("bridge") in (None, "no") and get("tunnel") in (None, "no") and get("covered") in (None, "no")


def use_overpass_mirror():
    """OVERPASS_URL=https://maps.mail.ru/osm/tools/overpass/api when overpass-api.de refuses us."""
    if os.environ.get("OVERPASS_URL"):
        ox.settings.overpass_url = os.environ["OVERPASS_URL"]
        ox.settings.overpass_rate_limit = False


# How cars stand in a parking area or along a street (OSM `orientation` on parking
# areas, `parking:<side>:orientation` on streets).
ORIENTATIONS = ("parallel", "diagonal", "perpendicular")
# Car parks with no cars to see from above.
UNDER_COVER = ("underground", "multi-storey", "rooftop")
BELOW_MIN_AREA = 15.0  # m²: what's left of a car park under the streets, to count as one


def _below(layer):
    """Whether OSM's `layer` puts a thing under the ground's level."""
    try:
        return float(str(layer).split(";")[0]) < 0
    except (TypeError, ValueError):
        return False


def _above(layer):
    """Whether OSM's `layer` puts a thing over the ground's level."""
    try:
        return float(str(layer).split(";")[0]) > 0
    except (TypeError, ValueError):
        return False


def channel_width(row, col):
    """Metres of open water. A negative layer alone can just mean a bridge overhead."""
    if any(col(row, key) not in (None, "no") for key in ("covered", "intermittent", "seasonal", "bridge")):
        return None
    if col(row, "location") == "underground":
        return None
    tunnel = col(row, "tunnel")
    # OSM calls the whole crossing a tunnel. IPR's twin decks stand six metres
    # above the continuous Rokytka channel here. Keep actual culverts closed.
    if tunnel not in (None, "no") and not (tunnel == "yes" and row["element"] == "way" and row["id"] == 30963926):
        return None
    try:
        width = float(str(col(row, "width")).strip().removesuffix("m").replace(",", "."))
    except ValueError:
        return None
    return width if 0 < width <= 100 else None


def channel_water(ways, mapped):
    """Only buffer reaches without mapped banks. Flat ends stop at tunnel mouths."""
    banks = unary_union(mapped)
    by_width = {}
    for line, width in ways:
        by_width.setdefault(width, []).extend(_lines(line))
    strips = []
    for width, lines in by_width.items():
        # Merge before buffering so a bend at a shared node has no wedge of dry land.
        line = shapely.line_merge(MultiLineString(lines))
        for part in _lines(line.difference(banks) if not banks.is_empty else line):
            strips.append(part.buffer(width / 2, cap_style="flat"))
    return unary_union(strips)


def _area_kind(row, col):
    lu, le, na, am = col(row, "landuse"), col(row, "leisure"), col(row, "natural"), col(row, "amenity")
    if na == "water" or lu in ("basin", "reservoir") or col(row, "waterway") == "riverbank":
        return "water"
    if lu == "orchard" or lu == "vineyard":
        return "orchard"
    if lu == "allotments":
        return "garden"
    if na == "wood" or lu == "forest":
        return "wood"
    if lu == "meadow" or na in ("scrub", "grassland"):
        return "meadow"
    if lu == "grass":
        return "lawn"
    if le in ("park", "garden") or lu in ("village_green", "recreation_ground"):
        return "park"
    if le in ("pitch", "playground", "sports_centre", "track"):
        return "pitch"
    if am == "parking":
        return "parking"
    if col(row, "area:highway") or col(row, "highway") == "pedestrian" or col(row, "place") == "square":
        return "square"
    if lu in ("cemetery",) or am == "grave_yard" or le == "golf_course" or na in ("wetland", "heath"):
        return "park"
    # Land that has a use but no mapped surface, which would otherwise stay plain:
    # fields round the city, work yards, railway land, and ground being dug up.
    if lu in ("farmland", "plant_nursery", "greenhouse_horticulture"):
        return "field"
    if lu in ("industrial", "garages", "farmyard"):
        return "yard"
    if lu == "railway":
        return "ballast"
    if lu in ("construction", "brownfield", "landfill", "quarry") or na in ("bare_rock", "sand"):
        return "bare"
    return None


INFERRED_WIDTH = 4.4  # least width of a stretch of paving that gets bays (a row of cars plus a bit)
INFERRED_AREA = 60  # m², the smallest inferred car park
INFERRED_REACH = 3  # m, how close to a car way it must be for cars to get in
COURTYARD = 0.65  # share of an outline touching buildings above which a yard is a courtyard, not a car park


def _inferred_lots(parking, yards, lots, buildings, drivable, natural, car_lines, clip):
    """Paved ground that is used for parking but that OSM doesn't map as a car park:
    what the survey colours as parking, and the open paving in work yards, less the
    mapped car parks, buildings, car ways and green ground. Kept where the paving is
    wide enough for a row of cars, big enough, and reached by a car way. The yards
    and not the surveyed parking are skipped where buildings round them on most sides
    (a courtyard). Each comes back as a lot marked "i" (inferred), which the game lays
    out with aisles."""
    shapes = [Polygon(b["rings"][0], b["rings"][1:]) for b in buildings]
    # (Grown one by one before joining: a footprint that crosses itself can't be joined.)
    walls = unary_union([s.buffer(1) for s in shapes]) if shapes else Polygon()
    taken = unary_union([*(lot["poly"] for lot in lots), walls, *drivable, natural]) if (lots or drivable) else unary_union([walls, natural])
    yard = unary_union([y for y in yards if not y.is_empty]) if any(not y.is_empty for y in yards) else Polygon()
    free = shapely.difference(unary_union([parking, yard]), taken, grid_size=GRID)
    if free.is_empty:
        return []
    free = _areas(free.buffer(-INFERRED_WIDTH / 2, join_style="mitre").buffer(INFERRED_WIDTH / 2, join_style="mitre"))
    near = STRtree(car_lines) if car_lines else None
    beside_walls = walls.buffer(0.5) if not walls.is_empty else None
    out = []
    for poly in _polys(free):
        if poly.area < INFERRED_AREA or near is None:
            continue
        if not len(near.query(poly.buffer(INFERRED_REACH), predicate="intersects")):
            continue
        survey = poly.intersection(parking).area / poly.area
        if survey < 0.5 and beside_walls is not None and poly.boundary.intersection(beside_walls).length > COURTYARD * poly.boundary.length:
            continue
        out.append({"o": None, "poly": poly, "i": 1})
    return out


# Buildings that don't decide what a block is: sheds and garages stand in gardens too.
OUTBUILDINGS = {"garage", "garages", "shed", "carport", "roof", "hut", "cabin", "greenhouse", "kiosk", "service"}
# Buildings that aren't homes: a block with much of these stays paved.
NOT_HOMES = {"commercial", "retail", "office", "industrial", "warehouse", "school", "university", "hospital",
             "public", "civic", "government", "church", "hotel", "dormitory", "kindergarten"}


def _gardens(homes, buildings, streets, clip, barriers=(), unmapped=None, ways=()):
    """OSM maps a suburb or a housing estate as one residential area and rarely maps
    the gardens and lawns in it, so the ground between the buildings would all be
    paved. Cut the residential areas along the streets (not service roads) into blocks.
    A block is green where it's mostly homes and either family houses covering less
    than 45 % of it, or blocks of flats with lots of room round them (under 30 %, a
    housing estate; inner-city blocks with paved courtyards are denser). All of it
    but a strip round each building: 0.8 m round a house, 2 m round anything bigger.
    Where the block is family houses, each gets a plot (_plots) with hedges and fences
    along its edges; these are returned as fences, apart from where OSM maps a barrier
    (`barriers`), places for cars on its drive, a paved strip from the gate and now and
    then a shed, a bed or a pool (plots.py; `ways` are the surfaces of the service roads
    and paths, which may run through a block and are kept clear). Returns (the gardens,
    the estate lawns, those fences, those places, the rest of what plots.furnish makes):
    the family houses' gardens are private and kept watered, a housing estate's lawn is
    mown public grass that dries out more."""
    region = unary_union(homes).intersection(clip) if homes else Polygon()
    shapes = [Polygon(b["rings"][0], b["rings"][1:]) for b in buildings]
    tree = STRtree(shapes)
    # Land in no residential area but round family houses, in no mapped use either
    # (`unmapped` is what is spoken for): green too, without plots and fences.
    implied = Polygon()
    if unmapped is not None:
        family = [shapes[k] for k, b in enumerate(buildings) if not b["part"] and shapes[k].area <= 350
                  and b["kind"] not in NOT_HOMES | OUTBUILDINGS | {"apartments"}]
        if family:
            implied = unary_union([h.buffer(SETTLED_REACH) for h in family]).intersection(clip)
            # The residential areas first: most family houses stand in one, so little is
            # left, and only the mapped land that touches what is left has to be joined.
            # (`unmapped` as a list of shapes; joining all of a chunk's mapped land into
            # one shape here took longer than the rest of the gardens together.)
            implied = implied.difference(region)
            if isinstance(unmapped, list):
                pieces = [g for g in shapely.get_parts(np.asarray(unmapped, dtype=object)) if g.area > 0] if unmapped and not implied.is_empty else []
                hits = STRtree(pieces).query(implied, predicate="intersects") if pieces else []
                # Each piece cut to what is left first: the pieces are large (a chunk's
                # 1,900 that touch it had 540,000 points) and joined whole took seconds.
                near = shapely.intersection(np.asarray(pieces, dtype=object)[np.sort(hits)], implied) if len(hits) else []
                near = [g for g in near if not g.is_empty]
                unmapped = shapely.union_all(near) if near else Polygon()
            implied = implied.difference(unmapped)
            implied = implied.buffer(-3).buffer(3)  # not the slivers between things
    if region.is_empty and implied.is_empty:
        return Polygon(), Polygon(), [], [], {}
    cut = unary_union(streets) if streets else None
    blocks = [(b, True) for b in _polys(region.difference(cut) if cut is not None else region)] if not region.is_empty else []
    if not implied.is_empty:
        blocks += [(b, False) for b in _polys(implied.difference(cut) if cut is not None else implied)]
    out, lawns, fences, drives = [], [], [], []
    made = {"plots": [], "paving": [], "beds": [], "pools": [], "sheds": []}
    # (Polygon by polygon: joined surfaces span the chunk, and each block needs only its own.)
    ways = [g for g in shapely.get_parts(np.asarray(ways, dtype=object)) if g.area > 0] if len(ways) else []
    way_tree = STRtree(ways) if len(ways) else None
    # (The streets round each block only: the whole chunk's, grown, is a shape every
    # block's plots would be laid against again.)
    street_parts = [g for g in streets if not g.is_empty]
    street_tree = STRtree(street_parts) if street_parts else None
    # The mapped barriers, grown, joined block by block: lines laid against all of a
    # chunk's barriers as one shape cost seconds a chunk.
    grown = np.array([b.buffer(1.0) for b in barriers], dtype=object)
    grown_tree = STRtree(grown) if len(grown) else None
    for block, fenced in blocks:
        if block.area < 100:
            continue
        near = tree.query(block, predicate="intersects")
        main = [k for k in near if buildings[k]["kind"] not in OUTBUILDINGS and not buildings[k]["part"]
                and block.contains(shapes[k].representative_point())]
        if not main:
            continue
        covered = sum(shapes[k].area for k in main)
        other = sum(shapes[k].area for k in main if buildings[k]["kind"] in NOT_HOMES)
        houses = sum(shapes[k].area for k in main if shapes[k].area <= 350 and buildings[k]["kind"] not in NOT_HOMES | {"apartments"})
        share = covered / block.area
        if (other > 0.3 * covered and other > SPARSE_OTHER * block.area) or not (share < 0.3 or (houses >= 0.7 * covered and share < 0.45)):
            continue
        green = block.difference(unary_union([shapes[k].buffer(0.8 if shapes[k].area <= 350 else 2) for k in near]))
        if fenced and houses < 0.7 * covered:
            lawns.append(green)
            continue
        out.append(green)
        if fenced and houses >= 0.7 * covered:
            homes_here = [(buildings[k]["id"], shapes[k]) for k in main]
            through = unary_union([ways[k].intersection(block) for k in way_tree.query(block, predicate="intersects")]) if way_tree is not None else Polygon()
            beside = sorted(street_tree.query(block.buffer(STREET_NEAR), predicate="intersects")) if street_tree is not None else []
            street_edge = unary_union([street_parts[k] for k in beside]).buffer(1.5) if len(beside) else Polygon()
            x0, y0, x1, y1 = block.bounds  # (the fences stay within 0.3 m of the block)
            barriers_near = grown_tree.query(shapely.box(x0 - 1, y0 - 1, x1 + 1, y1 + 1)) if grown_tree is not None else []
            mapped = unary_union(grown[np.sort(barriers_near)]) if len(barriers_near) else Polygon()
            got = garden_plots.furnish(_plots(block, homes_here), homes_here, [(buildings[k]["kind"], shapes[k]) for k in near],
                                       green, street_edge, mapped, through)
            fences.extend(got["fences"])
            drives.extend(got["drives"])
            for key in made:
                made[key].extend(got[key])
    return (unary_union(out) if out else Polygon()), (unary_union(lawns) if lawns else Polygon()), fences, drives, made


MIN_PLOT = 60  # m2: a smaller cell goes to the neighbour it shares most edge with


def _plots(block, homes):
    """Divide a block of family houses into one plot per house: the Voronoi cell round
    each footprint (sampled every 3 m along its outline, a little way in so terraced
    houses that share a wall don't coincide), cut to the block. A long house gets a long
    plot, and terraced houses plots running from the street to the back. Cells under
    MIN_PLOT merge into a neighbour. Returns [(building id, plot)]; `homes` is [(id, footprint)]."""
    if len(homes) < 2:
        return [(homes[0][0], block)] if homes else []
    pts, owner, seen = [], [], set()
    for k, (_, shape) in enumerate(homes):
        inner = shape.buffer(-0.3) if shape.area > 20 else shape
        if inner.is_empty:
            inner = shape
        ring = max(shapely.get_parts(inner), key=lambda g: g.area).exterior
        n = min(60, max(4, int(ring.length / 3)))
        for x, y in shapely.get_coordinates(shapely.line_interpolate_point(ring, np.linspace(0, 1, n, endpoint=False), normalized=True)):
            key = (round(x, 1), round(y, 1))
            if key not in seen:
                seen.add(key)
                pts.append(key)
                owner.append(k)
    if len(pts) < 3:
        return [(homes[0][0], block)]
    cells = shapely.get_parts(shapely.voronoi_polygons(shapely.multipoints(pts), extend_to=block.envelope, ordered=True))
    if len(cells) != len(pts):
        return []
    joined = {}
    for cell, k in zip(cells, owner):
        joined.setdefault(k, []).append(cell)
    plots = {}
    for k, cs in joined.items():
        plot = _areas(shapely.make_valid(shapely.intersection(shapely.union_all(shapely.buffer(cs, 0.01, join_style="mitre")), block)))
        if not plot.is_empty:
            plots[k] = plot
    for k in sorted(plots, key=lambda k: plots[k].area):
        if plots[k].area >= MIN_PLOT or len(plots) < 2:
            continue
        near = [(plots[k].boundary.intersection(plots[o].buffer(0.1)).length, o) for o in plots if o != k]
        length, o = max(near)
        if length > 0:
            plots[o] = _areas(shapely.make_valid(plots[o].union(plots[k].buffer(0.02, join_style="mitre"))))
            del plots[k]
    return [(homes[k][0], plot) for k, plot in plots.items()]


JUNCTION_REACH = 20.0  # m round a cobbled street's meeting with an asphalt one
# Which street keeps its paving through a junction: the more important one, and
# asphalt over cobbles between equals (a cobbled side street ends at the main road).
THROUGH_RANK = ["service", "living_street", "unclassified", "residential", "tertiary_link", "tertiary",
                "secondary_link", "secondary", "primary_link", "primary", "trunk_link", "trunk",
                "motorway_link", "motorway"]


def _paving_owners(lines, surface):
    """Where the cobbled streets' paving goes, from (centre line, cobbled?, highway,
    left, right) of each street: (the region, to be cut to the surface; the cobbled
    streets' own carriageways, which every piece of cobbles must touch).

    Each street first takes its own carriageway, as wide as the survey has it (parking
    lanes included), the street that goes through a junction first, so a side street's
    paving ends in a straight line along the through street's edge instead of in
    wedges along the bisectors. The rest (corner curves, bays, car parks) goes to the
    nearest street (_nearest). Only plain street buffers are overlaid here: the
    surface itself is far bigger and is cut once, by the caller."""
    def rank(line):
        return THROUGH_RANK.index(line[2]) if line[2] in THROUGH_RANK else -1, not line[1]

    cobbled_near = [l[0].buffer(max(l[3], l[4]) + 15) for l in lines if l[1]]
    if not cobbled_near:
        return Polygon(), Polygon()
    near = shapely.STRtree(cobbled_near)
    # Asphalt streets matter only where they meet cobbled ones.
    lines_near = [l for l in lines if l[1] or len(near.query(l[0], predicate="intersects"))]
    # Streets of the same rank and paving can share their overlaps, so each such group
    # is laid as one piece, the through streets first.
    groups = {}
    for line, (left, right) in zip(lines_near, _surfaced_widths(lines_near, surface)):
        ls = line[0]
        groups.setdefault(rank(line), []).extend([ls.buffer(left, single_sided=True, join_style="mitre"),
                                                  ls.buffer(-right, single_sided=True, join_style="mitre")])
    taken, cobbled = Polygon(), []
    for key in sorted(groups, reverse=True):
        own = _areas(unary_union(groups[key]))
        if not key[1]:  # cobbled
            cobbled.append(_areas(shapely.difference(own, taken)))
        taken = _areas(shapely.union(taken, own))
    cobbled = _areas(unary_union(cobbled))
    nearest = _nearest([l[:2] for l in lines], surface)
    # Only round the junctions where a cobbled street meets an asphalt one: elsewhere
    # (two ways side by side, say) the nearest street decides, as it always has.
    def ends(of, on):
        pts = shapely.points([c for l in of for c in (l.coords[0], l.coords[-1])])
        return pts[shapely.dwithin(pts, shapely.union_all(on), 1.0)]

    setts = [l[0] for l in lines_near if l[1]]
    asphalt = [l[0] for l in lines_near if not l[1]]
    if not asphalt:
        return nearest, nearest
    ends = np.concatenate([ends(setts, asphalt), ends(asphalt, setts)])
    zone = _areas(shapely.union_all(shapely.buffer(ends, JUNCTION_REACH)))
    if zone.is_empty:
        return nearest, nearest
    region = shapely.union(shapely.intersection(cobbled, zone), shapely.difference(nearest, shapely.intersection(taken, zone)))
    return _areas(region), _areas(shapely.union(cobbled, shapely.difference(nearest, zone)))


def _surfaced_widths(lines, surface, reach=3.0):
    """How far the survey's surface reaches either side of each street's centre line
    (left, right): the median across its middle, away from the junctions at its ends,
    at least to its kerbs and at most `reach` past them. Measured along rays across
    the street to the nearest edge of the surface."""
    fs = np.array([.3, .4, .5, .6, .7])
    ox, oy, ex, ey, owner = [], [], [], [], []
    for i, (ls, _mark, _hw, left, right) in enumerate(lines):
        p = shapely.line_interpolate_point(ls, fs, normalized=True)
        a = shapely.get_coordinates(shapely.line_interpolate_point(ls, fs - .02, normalized=True))
        b = shapely.get_coordinates(shapely.line_interpolate_point(ls, fs + .02, normalized=True))
        d = b - a
        n = np.hypot(*d.T)
        ok = n > 0
        if not ok.any():
            continue
        p, d, n = shapely.get_coordinates(p)[ok], d[ok], n[ok]
        normal = np.column_stack([-d[:, 1], d[:, 0]]) / n[:, None]  # to the left
        for side, sign, kerb in ((0, 1, left), (1, -1, right)):
            end = p + sign * normal * (kerb + reach)
            ox.extend(p[:, 0]); oy.extend(p[:, 1]); ex.extend(end[:, 0]); ey.extend(end[:, 1])
            owner.extend([(i, side)] * len(p))
    widths = [[left, right] for _ls, _m, _hw, left, right in lines]
    if not owner:
        return widths
    ox, oy, ex, ey = map(np.array, (ox, oy, ex, ey))
    rays = shapely.linestrings(np.stack([np.column_stack([ox, oy]), np.column_stack([ex, ey])], axis=1))
    length = np.hypot(ex - ox, ey - oy)
    segs = []
    for ring in shapely.get_parts(shapely.boundary(surface)):
        c = shapely.get_coordinates(ring)
        segs.append(np.stack([c[:-1], c[1:]], axis=1))
    if not segs:
        return widths
    segs = shapely.linestrings(np.concatenate(segs))
    hit = length.copy()
    r, e = shapely.STRtree(segs).query(rays, predicate="intersects")
    if len(r):
        pts = shapely.intersection(rays[r], segs[e])
        dist = shapely.distance(shapely.points(ox[r], oy[r]), pts)
        np.minimum.at(hit, r, dist)
    shapely.prepare(surface)
    inside = shapely.contains_xy(surface, ox, oy)
    found = {}
    for k, (key, d) in enumerate(zip(owner, hit)):
        if inside[k]:
            found.setdefault(key, []).append(d)
    for (i, side), d in found.items():
        kerb = widths[i][side]
        widths[i][side] = min(kerb + reach, max(kerb, float(np.median(d))))
    return widths


def _nearest(lines, surface):
    """The part of the surface nearer to a line marked True than to any marked False:
    Voronoi cells round points every 2 m along the lines."""
    pts, marks, seen = [], [], set()
    for ls, mark in lines:
        n = max(2, int(ls.length / 2) + 1)
        for x, y in shapely.get_coordinates(shapely.line_interpolate_point(ls, np.linspace(0, 1, n), normalized=True)):
            key = (round(x, 1), round(y, 1))
            if key not in seen:
                seen.add(key)
                pts.append(key)
                marks.append(mark)
    marks = np.array(marks, dtype=bool)
    if marks.all() or len(pts) < 3:
        return surface if marks.all() else Polygon()
    cells = shapely.get_parts(shapely.voronoi_polygons(shapely.multipoints(pts), extend_to=surface.envelope, ordered=True))
    try:
        union = shapely.coverage_union_all(cells[marks])
    except shapely.errors.GEOSException:
        # The fast union assumes cells that meet exactly; now and then they don't, and
        # a plain overlay trips over the same near-coincident edges. Grown by a
        # centimetre, the cells overlap and join cleanly.
        union = shapely.union_all(shapely.buffer(cells[marks], 0.01, join_style="mitre"))
    return _areas(shapely.make_valid(union))


class _Cells:
    """A chunk's surveyed street surface cut once into SURFACE_CELL m squares and indexed.
    What of it lies near a street is taken from the squares there: overlaying the whole
    surface for each street (in Jižní Město 425,000 vertices, for 857 streets) took over
    two hours of a chunk's build. The squares don't overlap, so areas measured on them
    add up to the areas on the whole surface."""

    def __init__(self, surface, cell=SURFACE_CELL):
        pieces = []
        if not surface.is_empty:
            x0, y0, x1, y1 = surface.bounds
            pieces = [shapely.clip_by_rect(surface, x, y, x + cell, y + cell)
                      for x in np.arange(x0, x1, cell) for y in np.arange(y0, y1, cell)]
            pieces = [p for p in pieces if not p.is_empty]
        self.pieces = np.array(pieces, dtype=object)
        self.tree = STRtree(self.pieces) if len(pieces) else None

    def near(self, g):
        """The surface's pieces within `g`, cut to it (an array, maybe empty)."""
        if self.tree is None:
            return np.array([], dtype=object)
        hit = self.tree.query(g, predicate="intersects")
        cut = shapely.intersection(self.pieces[hit], g)
        return cut[~shapely.is_empty(cut)]


def _survey_holes(ls, left, right, cells):
    """The stretches of a street the survey has but whose surface it lacks (Legerova at
    Vrchlického sady: 20 m of carriageway missing from the survey, which a roadside verge
    then filled with grass). Each is drawn from OSM's width, like a street the survey
    doesn't have; None where there is none. `cells`: the survey's surface (_Cells)."""
    if cells.tree is None or ls.length < HOLE_MIN:
        return None
    near = cells.near(ls.buffer(max(left, right) + 1))
    half = min(left, right)
    runs, run = [], []
    for a in np.arange(0, ls.length, HOLE_STEP):
        b = min(a + HOLE_STEP, ls.length)
        strip = shapely.ops.substring(ls, a, b).buffer(half, cap_style="flat")
        covered = shapely.area(shapely.intersection(near, strip)).sum() if len(near) else 0.0
        bare = strip.area > 0 and covered < HOLE_BARE * strip.area
        if bare:
            run.append((a, b))
        if (not bare or b >= ls.length) and run:
            runs.append((run[0][0], run[-1][1]))
            run = []
    holes = [shapely.ops.substring(ls, a, b).buffer(half, cap_style="flat") for a, b in runs if b - a >= HOLE_MIN]
    return holes or None


TRACK_DECK = 2.5  # m either side of a track on a bridge OSM has no outline of: a track bed's width
TRACK_COVERED = 0.5  # share of a track's bridge under a mapped outline or a street's bridge for it to be that one


def track_decks(tracks, outlines, streets):
    """The decks of the railway and tram bridges OSM maps only as tracks tagged bridge, with no
    man_made=bridge outline (`outlines`) and no street's bridge (`streets`, lines) over
    most of them: each track's bed, TRACK_DECK either side, the tracks side by side joined.
    Without one there was no bridge at all, and the ground under it was a gap in the
    embankment open to the sky (the tram over Mezi Vodami, IPR's bridge 1000087,
    December 2026)."""
    if not tracks:
        return []
    cover = unary_union([*(o.buffer(0) for o in outlines), *(s.buffer(TRACK_DECK + 1.0) for s in streets)])
    beds = []
    for g in tracks:
        for ls in _lines(g):
            if ls.length < 1:
                continue
            if not cover.is_empty and ls.intersection(cover).length >= TRACK_COVERED * ls.length:
                continue
            beds.append(ls.buffer(TRACK_DECK, cap_style="flat"))
    if not beds:
        return []
    return [p for p in _polys(unary_union(beds)) if p.area >= 4]


def _areas(g):
    """Only the polygons of a geometry. Making it valid or snapping it to a grid can
    leave lines where a sliver collapsed, and an overlay of polygons with lines fails
    ("mixed-dimension")."""
    parts = shapely.get_parts(g)
    keep = parts[np.isin(shapely.get_type_id(parts), (3, 6))]  # Polygon, MultiPolygon
    return shapely.union_all(keep) if len(keep) else Polygon()


# ČÚZK RÚIAN building 146965833 (Morávkova 1685/8 and 1685/10).
# The jogs in the cadastral outline locate the seam between the two roof sections.
MORAVKOVA_1685 = (
    (14.597219583, 50.033310489), (14.597289946, 50.033261816),
    (14.597283804, 50.033258196), (14.597358169, 50.033207240),
    (14.597435998, 50.033253850), (14.597365219, 50.033302486),
    (14.597371343, 50.033306195), (14.597297374, 50.033357276),
)


def _add_moravkova_1685(buildings, tf, clip):
    points = [tf.transform(*point) for point in MORAVKOVA_1685]
    footprint = Polygon(points)
    if not footprint.intersects(clip):
        return
    a, b, c, d, e, f, g, h = points
    west = tuple((x + y) / 2 for x, y in zip(b, c))
    east = tuple((x + y) / 2 for x, y in zip(f, g))
    for entrance, height, ring in (
        (8, 5.8, [west, c, d, e, f, east]),
        (10, 6.0, [a, b, west, east, g, h]),
    ):
        section = Polygon(ring).intersection(clip)
        if section.area < 4:
            continue
        # Retire the supplement when a building covering this section comes from OSM.
        if any(not other["part"] and not other["minh"]
               and section.intersection(Polygon(other["rings"][0], other["rings"][1:])).area > section.area / 2
               for other in buildings):
            continue
        buildings.append({
            "id": f"ruian/146965833-{entrance}", "name": f"Morávkova 1685/{entrance}",
            "kind": "semidetached_house", "h": height, "minh": 0, "roof": "flat",
            # The IPR model at this tile predates the house.
            "cover": "slate", "church": False, "part": False, "noIpr": True,
            "rings": _rings(section, tolerance=0),
        })


def _height(row, col, osm_id, area):
    h = _float(col(row, "height"))
    if h:
        return h
    lv = _float(col(row, "building:levels"))
    if lv:
        return lv * 3.4 + 1.0
    return _guess_height(col(row, "building"), area, random.Random(zlib.crc32(osm_id.encode())))


# Where OSM gives neither a height nor a number of storeys (much of it past the city
# limits, where IPR's model stops), guess from the kind of building and its footprint:
# most of these are sheds, garden cottages and family houses. The guess is seeded by
# the OSM id, so a building comes out the same in every build and every chunk.
SMALL = {"garage", "garages", "shed", "carport", "hut", "cabin", "kiosk", "service", "static_caravan",
         "transformer_tower", "houseboat", "toilets", "container", "allotment_house", "greenhouse"}
HALLS = {"industrial", "warehouse", "barn", "farm_auxiliary", "transportation", "hangar", "manufacture",
         "retail", "supermarket", "storage_tank", "sports_hall", "cowshed", "stable", "parking"}
HOUSES = {"house", "detached", "semidetached_house", "terrace", "bungalow", "farm"}


def _guess_height(kind, area, rnd):
    storeys = lambda n: n * 3.4 + 1.0 + rnd.uniform(-0.4, 0.4)  # noqa: E731
    if kind in ("church", "cathedral"):
        return 18 if area > 150 else 8 + rnd.uniform(0, 3)
    if kind == "chapel":
        return 4.5 + rnd.uniform(0, 1.5) if area < 40 else 9 + rnd.uniform(0, 3)
    if kind == "roof":  # a canopy: over a petrol station, a platform
        return 4 + rnd.uniform(0, 1)
    if kind == "ruins":
        return rnd.uniform(3, 6)
    if kind in SMALL or area < 25:
        return (2.5 if area < 40 else 3.2) + rnd.uniform(0, 0.8)
    if kind in HALLS:
        if area < 80:
            return 3.5 + rnd.uniform(0, 1)
        return min(14, 5 + math.sqrt(area) / 12 + rnd.uniform(0, 2))
    if kind == "bungalow":
        return storeys(1)
    if kind in HOUSES:
        return storeys(rnd.choice((1, 2, 2)) if area < 250 else rnd.choice((2, 3)))
    if kind == "apartments":
        return storeys(rnd.randint(3, 5) if area < 500 else rnd.randint(4, 10))
    # building=yes, residential, civic, commercial, school, ...: by the footprint alone.
    if area < 60:
        return storeys(1) - 0.8
    if area < 250:
        return storeys(rnd.choice((1, 2, 2)))
    if area < 600:
        return storeys(rnd.randint(2, 3))
    if area < 1500:
        return storeys(rnd.randint(2, 4))
    return min(14, 6 + math.sqrt(area) / 15 + rnd.uniform(0, 2))


def _float(v):
    try:
        return float(str(v).split(";")[0].replace("m", "").strip())
    except (TypeError, ValueError):
        return None


def _polys(g):
    if g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    if isinstance(g, MultiPolygon):
        return list(g.geoms)
    return [p for p in getattr(g, "geoms", []) if isinstance(p, Polygon)]


def _lines(g):
    if isinstance(g, LineString):
        return [g] if not g.is_empty else []
    return [ln for ln in getattr(g, "geoms", []) if isinstance(ln, LineString)]


def _coords(ls):
    return [[round(x, 2), round(y, 2)] for x, y in ls.coords]


def _metres(v):
    """A height tag ("1.8", "1,8 m") in metres, or None."""
    try:
        return float(str(v).replace(",", ".").replace("m", "").strip()) if v is not None else None
    except ValueError:
        return None


def _rings(poly: Polygon, tolerance=0.15):
    poly = poly.simplify(tolerance)
    outer = [[round(x, 2), round(y, 2)] for x, y in list(poly.exterior.coords)[:-1]]
    holes = [[[round(x, 2), round(y, 2)] for x, y in list(i.coords)[:-1]] for i in poly.interiors]
    return [outer, *holes]
