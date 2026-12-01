"""Outdoor play equipment from OSM nodes, line axes and equipment footprints."""
import math

from shapely import STRtree
from shapely.affinity import rotate
from shapely.geometry import Polygon, box
from shapely.ops import transform

KINDS = {"swing": "swing", "springy": "spring rider", "slide": "slide", "sandpit": "sandpit"}


def accessible(t):
    return (t.get("access") not in {"no", "private", "customers", "permit"}
            and t.get("indoor", "no") == "no" and t.get("location") not in {"indoor", "underground", "roof", "rooftop"}
            and all(t.get(k, "0") == "0" for k in ("level", "layer")))


def axis(polygon):
    corners = list(polygon.minimum_rotated_rectangle.exterior.coords)
    edges = [(math.dist(a, b), math.atan2(b[1] - a[1], b[0] - a[0])) for a, b in zip(corners, corners[1:3])]
    (length, angle), (depth, _) = sorted(edges, reverse=True)
    return angle, length, depth


def equipment(features, projection, bounds):
    """Yield (kind, projected centre, angle, optional full width/depth in metres)."""
    grounds, restricted, items = [], [], {}
    for tags, geom in features:
        kind = KINDS.get(tags.get("playground"))
        if not kind and tags.get("leisure") != "playground":
            continue
        shape = transform(projection.transform, geom)
        shapes = list(shape.geoms) if shape.geom_type == "MultiPolygon" else [shape]
        for g in shapes:
            if g.geom_type == "LineString" and g.is_ring:
                g = Polygon(g.coords)
            if g.is_empty or not g.is_valid:
                continue
            if tags.get("leisure") == "playground" and g.geom_type == "Polygon":
                (grounds if accessible(tags) else restricted).append(g)
            if kind and accessible(tags) and g.geom_type in {"Point", "Polygon", "LineString"}:
                # osmium exports a closed way twice, once as a ring and once as an area.
                items[kind, g.normalize().wkb] = (kind, g, tags)

    parks, forbidden = STRtree(grounds), STRtree(restricted)
    outlines = {kind: STRtree([g for k, g, _ in items.values() if k == kind and g.geom_type == "Polygon"])
                for kind in KINDS.values()}
    west, south, east, north = bounds
    seen = set()
    for kind, g, tags in items.values():
        size = None
        if g.geom_type == "Polygon":
            p = g.centroid
            if not g.covers(p):
                p = g.representative_point()
            angle, width, depth = axis(g)
            if kind == "sandpit":
                # Fit a timber rectangle inside a round or irregular border. Very large
                # sand areas can surround other equipment, so limit the model's extent.
                width, depth = min(10, width), min(10, depth)
                for _ in range(12):
                    rim = box(p.x - width / 2, p.y - depth / 2, p.x + width / 2, p.y + depth / 2)
                    if g.buffer(.015).covers(rotate(rim, angle, origin=p, use_radians=True)):
                        break
                    width *= .9
                    depth *= .9
                else:
                    continue
                if depth < .9:
                    continue
                size = [round(width, 2), round(depth, 2)]
        else:
            p = g if g.geom_type == "Point" else g.interpolate(.5, normalized=True)
            if len(outlines[kind].query(p, predicate="intersects")):
                continue
            if g.geom_type == "LineString":
                a, b = g.coords[0], g.coords[-1]
                angle = math.atan2(b[1] - a[1], b[0] - a[0])
                if kind == "slide" and tags.get("incline") == "up":
                    angle += math.pi
            else:
                hosts = parks.query(p, predicate="intersects")
                # Follow the containing play area's layout when the mapper gave no bearing.
                angle = axis(min((grounds[i] for i in hosts), key=lambda poly: poly.area))[0] if len(hosts) else 0
                try:
                    bearing = float(tags.get("direction", ""))
                    if math.isfinite(bearing):
                        angle = math.radians(90 - bearing)
                except ValueError:
                    pass
        lon, lat = projection.transform(p.x, p.y, direction="INVERSE")
        key = (kind, round(p.x, 1), round(p.y, 1))
        if west <= lon <= east and south <= lat <= north and key not in seen and not len(forbidden.query(p, predicate="intersects")):
            seen.add(key)
            model = "boat spring rider" if kind == "spring rider" and tags.get("playground:theme") == "ship" else kind
            yield model, p, angle, size
