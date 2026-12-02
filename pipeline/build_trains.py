"""Trains on Prague's inner ring, for the game: public/data/<area>_now/trains.json.

    uv run --with osmium build_trains.py praha

The S- and R-trains are ridden the way the metro is (src/metro.ts): walk up to a
station's entrance, pick a station, and watch your train along the real track while
the clock moves on by the timetable. Only the stations in INNER take part, the ring
of stations round the centre; widen it by adding names.

From PID's timetables (pid_timetable.py), for each pattern of INNER stations a train
calls at in turn: the lines that run it, the minutes between its stations, which way
the trains are going at either end, and trips per hour by hour of the day. Lines that
call at the same INNER stations (S7 and R16 between hlavní nádraží and Smíchov) make
one, under the ref of the one that runs most often.

The track is the drawn one: OpenStreetMap's `railway=rail` ways from the local extract,
moved onto the surveyed axes as the tiles' rails are (di_tracks.py), and followed from
station to station by the shortest way that keeps near the feed's own shape of the
trip. Stretches in a tunnel (`tunnel=yes`) are kept as distances along it.

The feed has no entrances for the railway's stations: OSM's
`railway=train_station_entrance` nodes near the station, else the entrances of its
station building, else the station itself. And the changes to the metro: the metro
stations within a walk of each railway station, with the walk's time.
"""

import heapq
import itertools
import json
import math
import pickle
import statistics
import sys
from collections import Counter, defaultdict

import numpy as np
import shapely
import shapely.ops
from pyproj import Transformer
from shapely import LineString, Point

import di_tracks
from build_lines import PBF
from osm_area import AREAS, OUT
from pid_timetable import CACHE as PID_CACHE
from pid_timetable import summary

# The ring round the centre, by the feed's station names.
INNER = (
    "Praha-Smíchov", "Praha hlavní nádraží", "Praha Masarykovo nádr.", "Praha-Vršovice",
    "Praha-Eden", "Praha-Libeň", "Praha-Vysočany", "Praha-Holešovice", "Praha-Bubny",
    "Praha-Výstaviště", "Praha-Dejvice", "Praha-Podbaba", "Praha-Krč", "Praha-Kačerov",
    "Praha-Zlíchov",
)
# How a station is named in the game, where the feed shortens it.
NAMES = {"Praha Masarykovo nádr.": "Praha Masarykovo nádraží"}
COLOUR = "#251E62"  # PID's colour for its trains
MIN_SHARE = 0.15  # a stopping pattern needs this share of a line's trips (and…
MIN_TRIPS = 4  # …at least this many a weekday) to count
SNAP = 60  # m: a station's track is the rail nearest to it on the trip's shape, within this
FAR = 15  # m: a matched stretch farther than this from the feed's shape is reported
SPREAD = 6  # m: how far from the shape a rail can lie before it costs much more to follow
TUNNEL_GAP = 20  # m: tunnel stretches closer than this are one
ENTRANCE_REACH = 250  # m from the station for an OSM station entrance
WALK = 1.3  # m/s, along streets 1.3 times as long as the straight line
TRANSFER_REACH = 600  # m: metro stations within this of a railway station are a change
OSM_CACHE = PID_CACHE.parent / "trains" / "osm.pkl"


def display(name):
    return NAMES.get(name, name)


def read_osm(pbf, bbox):
    """OSM's railway tracks and station entrances in bbox (w, s, e, n), from the extract:
    ({node: (lon, lat)}, {way: ({tags}, [nodes])}, [entrance (lon, lat, tags)]). Cached
    next to the timetables until the extract changes."""
    stamp = (pbf.stat().st_mtime, bbox)
    if OSM_CACHE.exists():
        cached = pickle.loads(OSM_CACHE.read_bytes())
        if cached["stamp"] == stamp:
            return cached["nodes"], cached["ways"], cached["entrances"]
    import osmium

    w, s, e, n = bbox
    inside = lambda lon, lat: w <= lon <= e and s <= lat <= n
    nodes, ways, entrances, station_nodes, candidates = {}, {}, [], set(), []
    print("build_trains: reading the railway from the OSM extract…")
    for o in osmium.FileProcessor(str(pbf)).with_locations().with_filter(osmium.filter.KeyFilter("railway", "entrance", "building")):
        if o.is_node():
            if not o.location.valid() or not inside(o.location.lon, o.location.lat):
                continue
            tags = dict(o.tags)
            if tags.get("railway") == "train_station_entrance":
                entrances.append((o.location.lon, o.location.lat, tags))
            elif "entrance" in tags:
                candidates.append((o.id, o.location.lon, o.location.lat, tags))
        elif o.is_way():
            tags = o.tags
            station = tags.get("building") == "train_station" or tags.get("railway") == "station"
            if tags.get("railway") != "rail" and not station:
                continue
            try:
                pts = [(nd.ref, nd.lon, nd.lat) for nd in o.nodes]
            except osmium.InvalidLocationError:
                continue
            if not any(inside(lon, lat) for _, lon, lat in pts):
                continue
            if station:
                station_nodes.update(ref for ref, _, _ in pts)
            else:
                for ref, lon, lat in pts:
                    nodes[ref] = (lon, lat)
                ways[o.id] = ({"railway": "rail", "tunnel": tags.get("tunnel", "no"), "service": tags.get("service", "")},
                              [ref for ref, _, _ in pts])
    entrances += [(lon, lat, tags) for ref, lon, lat, tags in candidates if ref in station_nodes]
    OSM_CACHE.parent.mkdir(parents=True, exist_ok=True)
    OSM_CACHE.write_bytes(pickle.dumps({"stamp": stamp, "nodes": nodes, "ways": ways, "entrances": entrances}))
    return nodes, ways, entrances


class Rails:
    """The railway's tracks as a graph in local metres: nodes, and edges with their
    length and whether they're in a tunnel."""

    def __init__(self, xy, ways):
        self.xy = xy  # node → (x, y)
        self.adj = defaultdict(list)  # node → [(node, edge index)]
        a, b, tunnel = [], [], []
        for tags, nds in ways.values():
            nds = [n for n in nds if n in xy]
            for p, q in itertools.pairwise(nds):
                if p == q:
                    continue
                k = len(a)
                a.append(p), b.append(q), tunnel.append(tags.get("tunnel", "no") not in ("no", ""))
                self.adj[p].append((q, k))
                self.adj[q].append((p, k))
        self.a, self.b, self.tunnel = a, b, np.array(tunnel, dtype=bool)
        pa = np.array([xy[n] for n in a]).reshape(-1, 2)
        pb = np.array([xy[n] for n in b]).reshape(-1, 2)
        self.length = np.hypot(*(pb - pa).T)
        self.mid = shapely.points((pa + pb) / 2)
        ids = list(xy)
        self.ids = ids
        self.tree = shapely.STRtree(shapely.points(np.array([xy[n] for n in ids]).reshape(-1, 2)))

    def nearest(self, p, reach):
        """The track node nearest to p, within reach (m), or None."""
        k = self.tree.query_nearest(Point(p), max_distance=reach)
        return self.ids[int(k[0])] if len(k) else None

    def follow(self, start, end, shape):
        """The nodes from start to end along the tracks, keeping to the shape (a
        LineString); and the edges taken. None where they don't connect."""
        cost = self.length * (1 + (shapely.distance(self.mid, shape) / SPREAD) ** 2)
        best, prev, done = {start: 0.0}, {}, set()
        heap = [(0.0, start)]
        while heap:
            c, n = heapq.heappop(heap)
            if n in done:
                continue
            if n == end:
                break
            done.add(n)
            for m, k in self.adj[n]:
                d = c + cost[k]
                if d < best.get(m, math.inf):
                    best[m], prev[m] = d, (n, k)
                    heapq.heappush(heap, (d, m))
        if end not in best:
            return None
        path, edges, n = [end], [], end
        while n != start:
            n, k = prev[n]
            path.append(n)
            edges.append(k)
        return path[::-1], edges[::-1]


def patterns(trips, inner):
    """The stopping patterns of a line's trips at the INNER stations, each the way its
    direction-0 trips go: {pattern: [(trip, times from its first station, reversed,
    when it calls at its first INNER station, s after midnight)]}."""
    out = defaultdict(list)
    for t in trips:
        calls = [(s, m) for s, m in t["stops"] if s in inner]
        # A station called at twice (a train reversing) keeps its first call.
        seen, kept = set(), []
        for s, m in calls:
            if s not in seen:
                seen.add(s)
                kept.append((s, m))
        if len(kept) < 2:
            continue
        back, at = t["dir"] == "1", t["dep"] + kept[0][1]
        if back:
            kept = kept[::-1]
        first = kept[0][1]
        out[tuple(s for s, _ in kept)].append((t, [abs(m - first) for _, m in kept], back, at))
    return out


def per_hour(runs, day):
    """Trips per hour (both directions, halved) by when they call at their first INNER
    station."""
    per = [0] * 24
    for t, _, _, at in runs:
        if day in t["days"]:
            per[(at // 3600) % 24] += 1
    return [x / 2 for x in per]


def lines_from(data, inner):
    """The inner ring's lines: [{refs, pattern, times, runs, towards}]."""
    by_ref = defaultdict(list)
    for t in data["trips"]:
        if t["kind"] == "train":
            by_ref[t["ref"]].append(t)
    merged = {}
    for ref, trips in by_ref.items():
        pats = patterns(trips, inner)
        total = sum(len(r) for r in pats.values())
        for pat, runs in pats.items():
            weekday = sum(1 for t, *_ in runs if "weekday" in t["days"])
            if len(runs) < MIN_SHARE * total or weekday < MIN_TRIPS:
                continue
            m = merged.setdefault(pat, {"pattern": pat, "runs": [], "refs": Counter()})
            m["runs"] += runs
            m["refs"][ref] += len(runs)
    out = []
    for m in merged.values():
        pat, runs = m["pattern"], m["runs"]
        times = [statistics.median(ts[i] for _, ts, *_ in runs) for i in range(len(pat))]
        # Where the trains are going, either way: the most common end of their trips.
        fwd = Counter(t["to"] for t, _, back, _ in runs if not back)
        bwd = Counter(t["to"] for t, _, back, _ in runs if back)
        out.append({
            "refs": [r for r, _ in m["refs"].most_common()], "pattern": pat, "times": times, "runs": runs,
            "towards": [(bwd or fwd).most_common(1)[0][0], (fwd or bwd).most_common(1)[0][0]],
        })
    # Lines that run most often first.
    return sorted(out, key=lambda m: -len(m["runs"]))


def shape_between(shape, a, b):
    """The part of the feed's shape (a LineString) between points a and b."""
    da, db = shape.project(Point(a)), shape.project(Point(b))
    if da > db:
        da, db = db, da
    part = shapely.ops.substring(shape, da, db) if db - da > 1 else LineString([a, b])
    return part if part.length > 1 else LineString([a, b])


def tunnels_along(line, rails, edges):
    """The tunnel stretches of the matched edges, as [from, to] m along line."""
    spans = []
    for k in edges:
        if not rails.tunnel[k]:
            continue
        d0, d1 = sorted((line.project(Point(rails.xy[rails.a[k]])), line.project(Point(rails.xy[rails.b[k]]))))
        if spans and d0 - spans[-1][1] < TUNNEL_GAP:
            spans[-1][1] = max(spans[-1][1], d1)
        else:
            spans.append([d0, d1])
    return [[round(a, 1), round(b, 1)] for a, b in spans if b - a > 30]


def match(line, stations, shape, rails, report):
    """The line's track: from its first station to its last along the rails, keeping to
    the shape. (path, each station's distance along it, tunnels) or None."""
    at = [stations[k]["xy"] for k in line["pattern"]]
    snapped = []
    for k, p in zip(line["pattern"], at):
        on = shape.interpolate(shape.project(Point(p)))
        n = rails.nearest((on.x, on.y), SNAP) or rails.nearest(p, SNAP)
        if n is None:
            report.append(f"  {display(stations[k]['name'])}: no track within {SNAP} m")
            return None
        snapped.append(n)
    nodes, edges = [snapped[0]], []
    for i in range(len(snapped) - 1):
        part = shape_between(shape, rails.xy[snapped[i]], rails.xy[snapped[i + 1]])
        got = rails.follow(snapped[i], snapped[i + 1], part)
        if got is None:
            report.append(f"  {display(stations[line['pattern'][i]]['name'])} – {display(stations[line['pattern'][i + 1]]['name'])}: the tracks don't connect")
            return None
        nodes += got[0][1:]
        edges += got[1]
        off = shapely.distance(shapely.points([rails.xy[n] for n in got[0]]), part)
        if off.max() > FAR:
            report.append(f"  {display(stations[line['pattern'][i]]['name'])} – {display(stations[line['pattern'][i + 1]]['name'])}: "
                          f"up to {off.max():.0f} m off the timetable's shape")
    full = LineString([rails.xy[n] for n in nodes])
    path = full.simplify(1.0)
    ds = []
    for n in snapped:
        d = path.project(Point(rails.xy[n]))
        ds.append(max(d, ds[-1] if ds else 0))
    return ([[round(x, 1), round(y, 1)] for x, y in path.coords], [round(d, 1) for d in ds],
            tunnels_along(path, rails, edges))


def shapes(shape_ids):
    """The feed's shapes by id, [(lon, lat), …]."""
    import zipfile

    from pid_timetable import feed, rows
    pts = defaultdict(list)
    with zipfile.ZipFile(feed()) as z:
        for r in rows(z, "shapes.txt"):
            if r["shape_id"] in shape_ids:
                pts[r["shape_id"]].append((int(r["shape_pt_sequence"]), float(r["shape_pt_lon"]), float(r["shape_pt_lat"])))
    return {k: [(lon, lat) for _, lon, lat in sorted(v)] for k, v in pts.items()}


def trip_shapes(refs):
    """For each line ref, the shape ids of its trips one way and the other ({ref: Counter})."""
    import zipfile

    from pid_timetable import feed, rows
    out = defaultdict(Counter)
    with zipfile.ZipFile(feed()) as z:
        routes = {r["route_id"]: r["route_short_name"] for r in rows(z, "routes.txt")
                  if r["route_type"] == "2" and r["route_short_name"] in refs}
        for r in rows(z, "trips.txt"):
            if r["route_id"] in routes and r["shape_id"]:
                out[routes[r["route_id"]]][r["shape_id"]] += 1
    return out


def entrances_of(station, found, tf):
    """A station's entrances (local metres): OSM's station entrances near it, else the
    station."""
    x, y = station["xy"]
    near = [tf.transform(lon, lat) for lon, lat, tags in found]
    picked = [p for p in near if math.dist(p, (x, y)) < ENTRANCE_REACH]
    return [[round(a, 1), round(b, 1)] for a, b in picked] or [[round(x, 1), round(y, 1)]]


def transfers(stations, data, tf):
    """Changes to the metro: [{train, metro, s}], the walk in seconds, nearest first."""
    metro = {s for t in data["trips"] if t["kind"] == "metro" for s, _ in t["stops"]}
    out = []
    for st in stations.values():
        for m in metro:
            ms = data["stations"][m]
            d = math.dist(st["xy"], tf.transform(ms["lon"], ms["lat"]))
            if d < TRANSFER_REACH:
                out.append({"train": display(st["name"]), "metro": ms["name"], "s": round(d * 1.3 / WALK)})
    return sorted(out, key=lambda c: (c["train"], c["s"]))


def main(area: str = "praha") -> None:
    w, s, e, n = AREAS[area]
    centre = ((w + e) / 2, (s + n) / 2)
    tf = Transformer.from_crs(
        "EPSG:4326",
        f"+proj=tmerc +lat_0={centre[1]} +lon_0={centre[0]} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m",
        always_xy=True,
    )
    data = summary()
    ids = {k for k, st in data["stations"].items() if st["name"] in INNER}
    missing = set(INNER) - {data["stations"][k]["name"] for k in ids}
    if missing:
        print("build_trains: not in the timetables:", ", ".join(sorted(missing)))
    stations = {k: {**data["stations"][k], "xy": tf.transform(data["stations"][k]["lon"], data["stations"][k]["lat"])} for k in ids}
    lines = lines_from(data, ids)

    if not PBF.exists():
        sys.exit(f"needs the OSM extract {PBF} (see 'Building the map' in docs/handbook.md)")
    # The railway round Prague, wider than the inner ring so a line can leave it and come back.
    osm_nodes, ways, found = read_osm(PBF, (14.2244, 49.9419, 14.7068, 50.1774))
    moves = di_tracks.moved(osm_nodes, ways)
    xy = {}
    for k, (lon, lat) in osm_nodes.items():
        lon, lat = moves.get(di_tracks.key(lon, lat), (lon, lat))
        xy[k] = tf.transform(lon, lat)
    rails = Rails(xy, ways)
    print(f"build_trains: {len(ways)} railway ways, {len(rails.a)} track segments, {len(moves)} nodes on surveyed axes")

    all_refs = {r for m in lines for r in m["refs"]}
    used = trip_shapes(all_refs)
    feed_shapes = shapes({sid for c in used.values() for sid in c})
    out_lines, report = [], []
    for m in lines:
        at = [stations[k]["xy"] for k in m["pattern"]]
        # The shape that passes closest to the line's stations.
        cands = [LineString([tf.transform(*p) for p in feed_shapes[sid]]) for r in m["refs"] for sid in used[r] if sid in feed_shapes]
        shape = min(cands, key=lambda ln: sum(ln.distance(Point(p)) for p in at))
        name = f"{'/'.join(m['refs'])}: {display(stations[m['pattern'][0]]['name'])} – {display(stations[m['pattern'][-1]]['name'])}"
        before = len(report)
        got = match(m, stations, shape, rails, report)
        if before < len(report):
            report.insert(before, name)
        if got is None:
            continue
        path, ds, tunnels = got
        out_lines.append({
            "ref": m["refs"][0], "refs": m["refs"], "kind": "train", "colour": COLOUR, "path": path, "tunnels": tunnels,
            "towards": [display(x) for x in m["towards"]],
            "stations": [{
                "name": display(stations[k]["name"]), "at": [round(v, 1) for v in stations[k]["xy"]],
                "t": round(m["times"][i]), "d": ds[i], "entrances": entrances_of(stations[k], found, tf),
            } for i, k in enumerate(m["pattern"])],
            "perHour": {day: per_hour(m["runs"], day) for day in ("weekday", "saturday", "sunday")},
        })
        print(f"line {name}: {len(m['pattern'])} stations, {m['times'][-1] / 60:.0f} min and {ds[-1] / 1000:.1f} km, "
              f"{sum(out_lines[-1]['perHour']['weekday']):.0f} trains a weekday each way, "
              f"tunnels {', '.join(f'{a:.0f}–{b:.0f} m' for a, b in tunnels) or 'none'}")
    if report:
        print("build_trains: check these:")
        print("\n".join(report))
    reached = {st["name"] for ln in out_lines for st in ln["stations"]}
    for k in ids:
        if display(stations[k]["name"]) not in reached:
            print(f"build_trains: no line reaches {display(stations[k]['name'])}")
    result = {"lines": out_lines, "transfers": transfers({k: stations[k] for k in ids}, data, tf)}
    out = OUT / f"{area}_now" / "trains.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(out_lines)} lines, {len(result['transfers'])} changes to the metro; {out.stat().st_size / 1e3:.0f} kB → {out.relative_to(OUT.parent)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
