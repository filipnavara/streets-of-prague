"""The furniture OpenStreetMap maps along Prague's streets, for the street models.

    uv run build_street_furniture.py praha    # → public/data/praha_now/street-furniture.json

Litter bins (`amenity=waste_basket`), bike stands (`amenity=bicycle_parking`, stands or
unspecified; one inverted U for every two bikes of `capacity`, in a row along the
street), parking machines (`vending=parking_tickets`), bollards (`barrier=bollard`, a
point, or every 1.6 m along a mapped row), post boxes (`amenity=post_box`) and the
recycling containers of a collection point (`amenity=recycling` with
`recycling_type=container`: one container in its colour for each kind it takes, in a
row along the street), benches, street cabinets (`man_made=street_cabinet`), advertising
columns, poster cases (`advertising=poster_box|totem|board`), freestanding billboards,
dog-bag dispensers, phone boxes converted to book exchanges, public clocks on poles,
street-level transport ticket machines, Z-BOX and AlzaBox parcel lockers, textile containers, drinking fountains,
Stolpersteine (`memorial=stolperstein`, brass cobbles in the
pavement) and memorial plaques (`memorial=plaque`: a ray from the nearest street to the
point, as build_shops.py has, for the game to find the wall). Each item turns with the street it stands by, the nearest
mapped way within 30 m: its local x runs along that street and its local +z faces it.

street-furniture.json: {"kinds": [name, ...], "points": [[x, y, kind, angle], ...],
"plaques": [[sx, sy, px, py], ...]} (a mapped sandpit outline also carries width and depth after the angle) in
the area's local metres (+x east, +y north); the angle is the street's, in whole
degrees anticlockwise from east. The game's kinds are by name (MAPPED in
src/map/furniture.ts), so this file's order can't drift out of step with them. Without the osmium
command-line tool it reads the extract with pyosmium
(`uv run --with osmium build_street_furniture.py praha`).
"""

import json
import math
import re
import sys
from collections import Counter

from pyproj import Transformer
from shapely import STRtree
from shapely.geometry import Point, Polygon
from shapely.ops import nearest_points, transform

from build_shops import features
from build_tiles import PBF, cut
from osm_area import AREAS, OUT
import playground_equipment

KINDS = ["bin", "bike stand", "parking machine", "bollard", "post box",
         "glass", "clear glass", "paper", "plastic", "cartons", "metal", "stolperstein",
         "bench", "cabinet", "advertising column", "poster case", "drinking fountain",
         "billboard", "double billboard", "dog bags", "book booth", "lit billboard", "lit double billboard",
         "two-faced clock", "three-faced clock", "four-faced clock", "ticket machine", "touch ticket machine", "newsstand",
         "Z-BOX", "AlzaBox", "textile container", *playground_equipment.KINDS.values(), "boat spring rider"]
# Prague's colours: green bells for coloured glass, white for clear, blue paper, yellow
# plastic, orange cartons, grey metal (the city's sorting guide).
RECYCLING = [("recycling:glass_bottles", "glass"), ("recycling:glass", "glass"), ("recycling:white_glass", "clear glass"),
             ("recycling:paper", "paper"), ("recycling:plastic", "plastic"), ("recycling:plastic_bottles", "plastic"),
             ("recycling:plastic_packaging", "plastic"), ("recycling:beverage_cartons", "cartons"),
             ("recycling:cans", "metal"), ("recycling:scrap_metal", "metal")]
CONTAINER_GAP = 1.6  # m between the middles of neighbouring containers
STAND_GAP = 0.9
BOLLARD_GAP = 1.6


def street_level(tags):
    return not (tags.get("indoor") == "yes" or tags.get("location") in ("indoor", "underground") or
                tags.get("access") == "private" or any(tags.get(k, "0") != "0" for k in ("level", "layer")))


def parcel_locker(tags):
    if tags.get("amenity") != "parcel_locker" or not street_level(tags):
        return None
    # Prefer the mapped brand. Other networks may also handle parcels for these carriers.
    brand = (tags.get("brand") or tags.get("name", "")).casefold().replace("-", "").replace(" ", "")
    if brand == "zbox" or tags.get("brand:wikidata") == "Q121537464":
        return "Z-BOX"
    if brand == "alzabox" or tags.get("brand:wikidata") == "Q115254158":
        return "AlzaBox"
    return None


def transit_furniture(tags):
    """Select an outdoor station machine or freestanding clock the street model can represent."""
    if not street_level(tags):
        return None
    if tags.get("amenity") == "clock" and tags.get("display") == "analog":
        faces = tags.get("faces")
        if tags.get("support") == "pole" or ("support" not in tags and faces == "3"):
            return {None: "three-faced clock", "2": "two-faced clock", "3": "three-faced clock", "4": "four-faced clock"}.get(faces)
    if "public_transport_tickets" in tags.get("vending", "").split(";"):
        operator = tags.get("operator", "").lower()
        if operator and not (operator.startswith(("dpp", "dopravní podnik")) or operator in ("cz:dpp", "pid")):
            return None
        card = any(tags.get("payment:" + method) == "yes" for method in
                   ("cards", "debit_cards", "credit_cards", "contactless", "visa", "mastercard", "maestro"))
        return "touch ticket machine" if card else "ticket machine"
    return None


def newsstand_trade(tags):
    """News retailers to check against actual footprints when the tile loads."""
    if tags.get("indoor") == "yes" or tags.get("location") in ("indoor", "underground") or tags.get("amenity"):
        return False
    if any(tags.get(k, "0") != "0" for k in ("level", "layer")) or tags.get("access") == "private":
        return False
    shop = tags.get("shop")
    if shop == "newsagent":
        return True
    if shop not in ("kiosk", "tobacco"):
        return False
    return (tags.get("building") == "kiosk" and shop == "tobacco") or bool(
        re.search(r"\b(trafik\w*|novin\w*|tabák)\b", tags.get("name", ""), re.I))


def furniture_source(area):
    w, s, e, n = AREAS[area]
    tf = Transformer.from_crs("EPSG:4326", f"+proj=tmerc +lat_0={(s + n) / 2} +lon_0={(w + e) / 2} +k=1 +x_0=0 "
                              "+y_0=0 +ellps=WGS84 +units=m", always_xy=True)
    pbf = PBF.parent / f"{area}.osm.pbf"
    if not pbf.exists():
        if not PBF.exists():
            sys.exit(f"needs the OSM extract {PBF} (see 'Building the map' in docs/handbook.md)")
        pbf = cut((w - 0.01, s - 0.01, e + 0.01, n + 0.01), pbf)

    return tf, pbf


def playground_rows(area):
    """Just the play equipment, for updating an existing area's furniture sidecar."""
    tf, pbf = furniture_source(area)
    return sorted([round(p.x, 1), round(p.y, 1), KINDS.index(kind), round(math.degrees(angle)) % 360, *(size or [])]
                  for kind, p, angle, size in playground_equipment.equipment(
                      features(pbf, ["playground", "leisure"]), tf, AREAS[area]))


def furniture(area):
    w, s, e, n = AREAS[area]
    tf, pbf = furniture_source(area)
    lines, roads = [], []
    for tags, g in features(pbf, ["highway"]):
        hw = tags.get("highway", "")
        if g.geom_type != "LineString" or hw in ("construction", "proposed", "platform"):
            continue
        line = transform(tf.transform, g)
        lines.append(line)
        if hw.removesuffix("_link") in {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential"}:
            roads.append(line)
    road_tree = STRtree(roads)
    tree = STRtree(lines)

    def angle_at(p, ways=tree):
        """The way the nearest street runs by p, turned so that the item's local +z (the
        right of that way: (sin a, -cos a)) points at the street."""
        i = ways.query_nearest(p, max_distance=30)
        if not len(i):
            return 0.0
        line = ways.geometries[i[0]]
        d = line.project(p)
        a, b, foot = line.interpolate(max(0, d - 1)), line.interpolate(min(line.length, d + 1)), line.interpolate(d)
        angle = math.atan2(b.y - a.y, b.x - a.x)
        if (foot.x - p.x) * math.sin(angle) - (foot.y - p.y) * math.cos(angle) < 0:
            angle += math.pi
        return angle

    points, counts = [], Counter()

    def add(x, y, kind, angle):
        points.append([round(x, 1), round(y, 1), KINDS.index(kind), round(math.degrees(angle)) % 360])
        counts[kind] += 1

    def row(p, kind, count, gap, angle):
        dx, dy = math.cos(angle), math.sin(angle)
        for k in range(count):
            off = (k - (count - 1) / 2) * gap
            add(p.x + dx * off, p.y + dy * off, kind, angle)

    plaques = []
    for tags, g in features(pbf, ["amenity", "barrier", "vending", "memorial", "man_made", "advertising", "shop"]):
        amenity, barrier, memorial = tags.get("amenity"), tags.get("barrier"), tags.get("memorial")
        geo = transform(tf.transform, g)
        if barrier == "bollard" and geo.geom_type == "LineString":
            steps = max(1, int(geo.length // BOLLARD_GAP))
            for k in range(steps + 1):
                q = geo.interpolate(k * geo.length / steps)
                if w <= tf.transform(q.x, q.y, direction="INVERSE")[0] <= e:
                    add(q.x, q.y, "bollard", angle_at(q))
            continue
        ad = tags.get("advertising")
        if ad == "billboard":
            # A wall, roof or gantry needs its own mounting. Keep the pole model off them.
            if tags.get("support") not in (None, "pole", "pedestal", "ground", "trunk") or tags.get("location") in ("roof", "rooftop", "indoor"):
                continue
            faces = tags.get("sides", tags.get("faces", "1"))
            if faces not in ("1", "2"):
                continue
            if g.geom_type == "LineString" and not g.is_closed:
                # The way traces the face across its width.
                (ax, ay), (bx, by) = geo.coords[0], geo.coords[-1]
                board_angle = math.atan2(by - ay, bx - ax)
                g = g.interpolate(.5, normalized=True)
                geo = transform(tf.transform, g)
            elif g.geom_type == "Point":
                board_angle = angle_at(geo, road_tree) + math.radians(65)
            else:
                continue
            # A mapped compass bearing describes the normal to the printed face.
            bearing = (tags.get("direction") or tags.get("orientation") or "").split(";")[0]
            try:
                degrees = float(bearing)
                if math.isfinite(degrees):
                    board_angle = math.radians(180 - degrees)
            except ValueError:
                pass
            if w <= g.x <= e and s <= g.y <= n:
                kind = "double billboard" if faces == "2" else "billboard"
                if tags.get("lit") in ("yes", "automatic"):
                    kind = "lit " + kind
                add(geo.x, geo.y, kind, board_angle)
            continue
        if newsstand_trade(tags) and (g.geom_type == "Point" or g.geom_type == "LineString" and g.is_ring):
            # A closed shop way describes the outline. Its representative point must
            # be inside the polygon, not an arbitrary vertex along the shop wall.
            loc = Polygon(g.coords).representative_point() if g.geom_type == "LineString" else g
            if w <= loc.x <= e and s <= loc.y <= n:
                centre = transform(tf.transform, loc)
                add(centre.x, centre.y, "newsstand", angle_at(centre))
            continue
        if g.geom_type != "Point":
            # osmium export can return both a closed way and its area. Use the way,
            # as pyosmium does, so a collection point is only expanded once.
            if g.geom_type != "LineString":
                continue
            if amenity not in ("bicycle_parking", "recycling") and tags.get("man_made") != "street_cabinet":
                continue
            g = g.representative_point() if g.is_closed else g.interpolate(.5, normalized=True)
            geo = transform(tf.transform, g)
        if not (w <= g.x <= e and s <= g.y <= n):
            continue
        p = geo
        if memorial == "stolperstein":
            add(p.x, p.y, "stolperstein", angle_at(p))
        elif memorial == "plaque":
            i = tree.query_nearest(p, max_distance=30)
            if len(i):
                foot = nearest_points(lines[i[0]], p)[0]
                if foot.distance(p) > 1:
                    plaques.append([round(foot.x, 1), round(foot.y, 1), round(p.x, 1), round(p.y, 1)])
        elif barrier == "bollard":
            add(p.x, p.y, "bollard", angle_at(p))
        elif amenity == "bench":
            # (A bench faces its street or path: its seat is towards local -z, so turn it round.)
            add(p.x, p.y, "bench", angle_at(p) + math.pi)
        elif tags.get("man_made") == "street_cabinet":
            add(p.x, p.y, "cabinet", angle_at(p))
        elif tags.get("advertising") == "column":
            add(p.x, p.y, "advertising column", angle_at(p))
        elif tags.get("advertising") in ("poster_box", "totem", "board"):
            add(p.x, p.y, "poster case", angle_at(p))
        elif "excrement_bags" in tags.get("vending", "").split(";"):
            angle = angle_at(p)
            if "waste_basket" in (amenity or "").split(";"):
                add(p.x, p.y, "bin", angle)
            add(p.x, p.y, "dog bags", angle)
        elif amenity == "public_bookcase" and tags.get("public_bookcase:type") == "phone_box" and tags.get("indoor") != "yes":
            add(p.x, p.y, "book booth", angle_at(p))
        elif (kind := parcel_locker(tags)):
            add(p.x, p.y, kind, angle_at(p))
        elif (kind := transit_furniture(tags)):
            add(p.x, p.y, kind, angle_at(p))
        elif amenity == "drinking_water":
            add(p.x, p.y, "drinking fountain", angle_at(p))
        elif amenity == "waste_basket":
            add(p.x, p.y, "bin", angle_at(p))
        elif amenity == "post_box":
            add(p.x, p.y, "post box", angle_at(p))
        elif tags.get("vending") == "parking_tickets":
            add(p.x, p.y, "parking machine", angle_at(p))
        elif amenity == "bicycle_parking" and tags.get("bicycle_parking", "stands") in ("stands", "wall_loops", "rack") \
                and tags.get("access") != "private" and tags.get("covered") != "yes":
            try:
                capacity = int(tags.get("capacity", "4"))
            except ValueError:
                capacity = 4
            row(p, "bike stand", max(1, min(8, (capacity + 1) // 2)), STAND_GAP, angle_at(p))
        elif amenity == "recycling" and tags.get("recycling_type") == "container":
            kinds = []
            for key, kind in RECYCLING:
                if tags.get(key) == "yes" and kind not in kinds:
                    kinds.append(kind)
            if "glass" in kinds and "clear glass" not in kinds:
                kinds.insert(kinds.index("glass") + 1, "clear glass")
            angle = angle_at(p)
            dx, dy = math.cos(angle), math.sin(angle)
            for k, kind in enumerate(kinds):
                off = (k - (len(kinds) - 1) / 2) * CONTAINER_GAP
                add(p.x + dx * off, p.y + dy * off, kind, angle)
            if tags.get("recycling:clothes") == "yes" and street_level(tags):
                # Preserve the measured row's other container positions. A clothes-only
                # site has its box at the point; on a mixed site put it at the row's end.
                off = (len(kinds) + 1) / 2 * CONTAINER_GAP if kinds else 0
                add(p.x + dx * off, p.y + dy * off, "textile container", angle)
    # The bag supply is often tagged on its bin. Mount it alongside the bin, where both
    # are usable, also when the mapper recorded the two as coincident nodes.
    bins = {(x, y) for x, y, kind, _ in points if KINDS[kind] == "bin"}
    for point in points:
        x, y, kind, degrees = point
        if KINDS[kind] == "dog bags" and (x, y) in bins:
            angle = math.radians(degrees)
            point[:2] = [round(x + .57 * math.cos(angle), 1), round(y + .57 * math.sin(angle), 1)]
    play = playground_rows(area)
    points.extend(play)
    counts.update(KINDS[row[2]] for row in play)
    points.sort()
    plaques.sort()
    print(f"{len(points)} items:", ", ".join(f"{k} {v}" for k, v in counts.most_common()), f"and {len(plaques)} plaques")
    return {"kinds": KINDS, "points": points, "plaques": plaques}


if __name__ == "__main__":
    area = sys.argv[1] if len(sys.argv) > 1 else "centrum"
    path = OUT / f"{area}_now" / "street-furniture.json"
    path.write_text(json.dumps(furniture(area), separators=(",", ":")), encoding="utf-8")
    print("wrote", path, path.stat().st_size, "bytes")
