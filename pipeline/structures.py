"""Bridges and tunnels: the parts of the streets that aren't on the ground, with
heights of their own.

The OSM ways on a bridge or in a tunnel come from each chunk's OSM data
(structure_ways, kept with the streets layer); ipr_terrain.py works out their
heights (build) once it has the bare terrain:

- Where a bridge or a tunnel meets a street on the ground, it's at the ground's
  height; in between, heights run evenly from one such end to the next, along the
  ways (and through junctions, as in Blanka's underground ramps).
- Bridges take the height of their deck from IPR's 3D model of Prague's bridges
  wherever it has them (672 bridges, most of those in the city), which gives the
  deck its real rise and fall; a bridge IPR doesn't have runs evenly between its ends.
- Tunnels run at least a few metres under the ground above them, deeper the
  further they are from a portal.
- Where one bridge or tunnel crosses another on a different OSM layer, the upper
  one clears the lower by a storey.

Bridges (OSM's bridge ways and man_made=bridge outlines) and tunnels are then put
on levels: 1, 2, … above the ground and -1, -2, … below it, so that no two that
overlap at different heights share a level. The game gets each level's outline and
heights per tile (ipr_terrain.py writes them).

Source for the bridges' decks: IPR Praha, 3D model mostů (datový podklad © IPR
Praha, CC BY), downloaded once into pipeline/.cache/ipr/mosty/.
"""

import heapq
import io
import math
import pickle
import urllib.request
import zipfile
import zlib
from collections import defaultdict

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
import shapely
import shapely.ops
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from ipr_buildings import CACHE, krovak_to_local
from osm_area import basement_passage
import build_cache
import elevated

DENSE = 5.0  # m between the points a structure's heights are worked out at
PAD = 6.0  # m of heights past a structure's edge (more than a lattice diagonal)
COVER = 8.0  # m of ground over a tunnel, away from its portals
COVER_SLOPE = 0.25  # how quickly a tunnel goes under that cover from a portal
SHALLOW = 2.5  # m: a tunnel that never gets this far under the ground is just a passage on it
FOOT_COVER = 3.6  # m including the road slab over a pedestrian underpass
CLEAR = 5.5  # m between a bridge or tunnel and one crossing it on another layer
WATER_CLEAR = 5.5  # m between open water and a bridge over it, away from the banks
WATER_SLOPE = 0.08  # how quickly a bridge rises to that from where it leaves the ground
STAIRS_SLOPE = 0.5  # and how quickly stairs do
STAIRS_MAX = 0.8  # steeper than this isn't even stairs
ON_FOOT = {"footway", "path", "pedestrian", "steps"}
SOFT = 0.05  # how much less a link along stairs holds two heights together than one along a deck
# Tunnels with every end known take the same solve as bridges (Net.spread). With the old
# spreading each point took its two nearest pins, which past the cover rule's pins by one
# portal both lay on that side: each half of the Strahov tunnel ran level from its own
# portal and the halves met in a ramp of 100 % (0 for the old way, to compare).
TUNNELS_HARMONIC = True
BESIDE = 10.0  # m: two structures this close share lattice points (PAD, and a cell's diagonal)
SAME = 3.0  # m: two structures further apart in height than this can't share a level
# A way on a man_made=bridge outline away from the way that covers most of it is on it
# when at the height of a deck way within DECK_BESIDE m (beside it, or running on into
# it): Wilsonova's viaduct falls 10 m along its outline (0 for the old rule, to compare).
OUTLINE_ALONG = True
DECK_BESIDE = 15.0  # m
TUNNEL_SAME = 0.5  # m: a larger offset can tilt a lane into an adjacent pedestrian tunnel
STAIRS_SAME = 1.0  # m: the same for stairs (which have their own profile) and what's beside them
NO_HIGHWAY = {"proposed", "construction", "elevator", "platform", "bus_stop", "abandoned", "razed", "planned"}
STATION_FOOT = {"footway", "steps", "corridor", "pedestrian", "path"}  # a station's ways inside
STATION = 30.0  # m from a metro station, platform or stop: its corridors and stairs
ENTRANCE = 6.0  # m from a metro entrance: a corridor reached from it by a short passage on the ground
MOSTY_ITEM ="622e66a29f3d459a8dbc57939954db8c"  # IPR's mosty_shp


def structure_kind(tags):
    """'bridge', 'tunnel' or None for a way's tags. Passages through buildings are on
    the ground (see osm_area.py)."""
    if tags.get("bridge") not in (None, "no"):
        return "bridge"
    if tags.get("tunnel") not in (None, "no", "building_passage"):
        return "tunnel"
    return None


def is_subway_station(tags):
    """A metro station, its platform or its stop in OSM (a node, or a way round it)."""
    if tags.get("station") == "subway":
        return True
    return tags.get("subway") == "yes" and (tags.get("railway") in ("station", "stop", "platform")
                                           or tags.get("public_transport") in ("station", "stop_position", "platform"))


def station_ways(els, tf, ground=frozenset()):
    """The ids of the ways that are a metro station's corridors and stairs: OSM tags them
    tunnel=yes, but they're the station inside, not tunnels to walk through. Footways
    and stairs in tunnels, taken together where they meet, are left out as a whole if
    any of them is indoors (indoor=*), reaches a metro entrance (railway=subway_entrance)
    or comes within ENTRANCE metres of one (the entrance is often on a passage at street
    level that leads to the stairs), comes within STATION metres of a metro station, platform or stop, or is inside a
    station's outline. Underpasses away from the metro (under the magistrála by Hlavní
    nádraží, say) stay. The chunk's cut may hold only part of a vestibule, without the
    station (Jiřího z Poděbrad's west half): the entrances still tell. `ground`: ways tagged as tunnels that are passages through
    buildings at street level (osm_area.extract's ground_ways), neither. Explicit basement
    passages are omitted even when the cut has no other station features."""
    where = {el["id"]: (el["lon"], el["lat"]) for el in els if el["type"] == "node"}
    entrances = {el["id"] for el in els if el["type"] == "node" and el.get("tags", {}).get("railway") == "subway_entrance"}
    doors = STRtree(shapely.points([tf.transform(*where[n]) for n in entrances]) if entrances else [])
    near, outlines = [], []
    omitted = set()
    for el in els:
        tags = el.get("tags", {})
        if el["type"] == "way" and basement_passage(tags, el["id"]):
            omitted.add(el["id"])
        if el["type"] == "node" and is_subway_station(tags):
            near.append(where[el["id"]])
        elif el["type"] == "way" and is_subway_station(tags):
            pts = [where[n] for n in el["nodes"] if n in where]
            near += pts
            if len(pts) > 3 and el["nodes"][0] == el["nodes"][-1]:
                outlines.append(Polygon(list(zip(*tf.transform(*zip(*pts))))).buffer(0))
    foot = {el["id"]: el for el in els if el["type"] == "way" and el.get("tags", {}).get("highway") in STATION_FOOT
            and structure_kind(el["tags"]) == "tunnel" and el["id"] not in ground}
    if not foot:
        return omitted
    # Group the footways that meet (share a node) into one piece each.
    parent = {i: i for i in foot}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    first = {}
    for i, el in foot.items():
        for n in el["nodes"]:
            parent[find(i)] = find(first.setdefault(n, i))
    pieces = defaultdict(list)
    for i in foot:
        pieces[find(i)].append(i)
    stations = STRtree(shapely.points([tf.transform(*p) for p in near]) if near else [])
    inside = STRtree(outlines)
    for ids in pieces.values():
        nodes = {n for i in ids for n in foot[i]["nodes"]}
        pts = [tf.transform(*where[n]) for n in nodes if n in where]
        line = shapely.multipoints(pts) if pts else None
        if (any("indoor" in foot[i]["tags"] for i in ids) or nodes & entrances
                or (line is not None and (len(stations.query(line, predicate="dwithin", distance=STATION))
                                          or len(doors.query(line, predicate="dwithin", distance=ENTRANCE))
                                          or len(inside.query(line, predicate="intersects"))))):
            omitted.update(ids)
    return omitted


def structure_ways(data, tf, ground=frozenset()):
    """Every highway on a bridge or in a tunnel in a chunk's OSM data (osmnx's JSON of
    it): {id, kind, layer, hw, w, pts, nodes, grade}, `grade` saying for each node
    whether a way on the ground meets it there (or the way ends there, on its own).
    `on_ground` records only observed ground contact. A way alone in one chunk
    may continue in another: merge_ways decides loose ends after combining chunks.
    A metro station's corridors and stairs aren't tunnels (station_ways), and nor are
    the passages through buildings in `ground` (osm_area.extract's ground_ways)."""
    from osm_area import road_width, _float

    els = data["elements"]
    where = {el["id"]: (el["lon"], el["lat"]) for el in els if el["type"] == "node"}
    inside = station_ways(els, tf, ground)
    ways = [el for el in els if el["type"] == "way" and el.get("tags", {}).get("highway") not in (None, *NO_HIGHWAY)
            and el["id"] not in inside]

    def kind_of(el):
        return None if el["id"] in ground else structure_kind(el["tags"])
    on_ground, uses = set(), defaultdict(int)
    for el in ways:
        for n in el["nodes"]:
            uses[n] += 1
        if not kind_of(el):
            on_ground.update(el["nodes"])
    out = []
    for el in ways:
        tags = el["tags"]
        kind = kind_of(el)
        nodes = [n for n in el["nodes"] if n in where]
        if not kind or len(nodes) < 2:
            continue
        xs, ys = tf.transform([where[n][0] for n in nodes], [where[n][1] for n in nodes])
        try:
            layer = int(float(tags.get("layer", "")))
            mapped_layer = layer
        except ValueError:
            layer = 1 if kind == "bridge" else -1
            mapped_layer = None
        hw = tags["highway"]
        ends = {nodes[0], nodes[-1]}
        out.append({
            "id": el["id"], "kind": kind, "layer": layer, "hw": hw,
            "mapped_layer": mapped_layer,
            "w": round(road_width(hw, _float(tags.get("width")), _float(tags.get("lanes"))), 1),
            "pts": [[round(x, 2), round(y, 2)] for x, y in zip(xs, ys)], "nodes": nodes,
            "grade": [n in on_ground or (n in ends and uses[n] == 1) for n in nodes],
            "on_ground": [n in on_ground for n in nodes],
        })
    return out


def raised_outlines(data, tf):
    """The man_made=bridge outlines the map puts over others, layer 2 and up, from a chunk's
    OSM data: [{layer, pts}]. The tiles keep every bridge's outline in one area with no
    layers (osm_area.py), and the terrain joined them into one shape: at Michle the main
    line's bridge (layer 2) over Záběhlická's (layer 1) became one deck at the street's
    height, and the railway was laid on it, 8 m under the track coming onto it."""
    els = data["elements"]
    where = {el["id"]: (el["lon"], el["lat"]) for el in els if el["type"] == "node"}
    out = []
    for el in els:
        tags = el.get("tags", {})
        if el["type"] != "way" or tags.get("man_made") != "bridge":
            continue
        try:
            layer = int(float(tags.get("layer", "")))
        except ValueError:
            continue
        nodes = [n for n in el["nodes"] if n in where]
        if layer < 2 or len(nodes) < 4 or nodes[0] != nodes[-1]:
            continue
        xs, ys = tf.transform([where[n][0] for n in nodes], [where[n][1] for n in nodes])
        out.append({"id": el["id"], "layer": layer, "pts": [[round(x, 2), round(y, 2)] for x, y in zip(xs, ys)]})
    return out


def layered_outlines(outlines, raised):
    """The bridge outlines for build(): `outlines` (the tiles' bridge areas) joined up, with
    each one the map puts over others (`raised`, raised_outlines: the same outline may come
    from several chunks) apart from what's under it."""
    merged = unary_union(outlines) if outlines else None
    if merged is None or not raised:
        return [g for g in getattr(merged, "geoms", [merged]) if g is not None]
    by_layer = defaultdict(list)
    for r in {o["id"]: o for o in raised}.values():
        by_layer[r["layer"]].append(Polygon(r["pts"]).buffer(0.05))
    out, above = [], None
    for layer in sorted(by_layer, reverse=True):
        here = unary_union(by_layer[layer])
        part = here.difference(above) if above is not None else here
        out += [g for g in getattr(part, "geoms", [part]) if g.geom_type == "Polygon" and g.area > 1]
        above = here if above is None else unary_union([above, here])
    rest = merged.difference(above)
    return [g for g in getattr(rest, "geoms", [rest]) if g.geom_type == "Polygon" and g.area > 1] + out


# ---- IPR's bridges ------------------------------------------------------------------

def bridge_shapefile(download=False):
    shp = CACHE / "mosty" / "mosty.shp"
    if download and not shp.exists():
        print("  downloading IPR's bridges…")
        data = urllib.request.urlopen(f"https://www.arcgis.com/sharing/rest/content/items/{MOSTY_ITEM}/data").read()
        shp.parent.mkdir(parents=True, exist_ok=True)
        zipfile.ZipFile(io.BytesIO(data)).extractall(shp.parent)
    return shp


def bridge_files():
    shp = bridge_shapefile()
    return sorted({shp, *(p for p in shp.parent.glob("*") if p.is_file())})


def ipr_decks(local, source_manifest=None):
    """IPR's bridges' flat faces on a 1 m grid in the local metres: {cell: heights},
    cell = (round(x), round(y)). Kept per area in pipeline/.cache/ipr/parsed/.
    Optional source_manifest receives the shapefile identities used by this cache.
    """
    cache = CACHE / "parsed" / f"mosty_{zlib.crc32(local.encode()):08x}.pkl"
    shp = bridge_shapefile(download=True)
    sources = build_cache.sources(bridge_files())
    if source_manifest is not None:
        source_manifest.update(sources)
    key = [1, local, sources, build_cache.function_key(ipr_decks),
           build_cache.reach_key(build_cache.PIPELINE / "ipr_buildings.py", ["krovak_to_local"], imports=True),
           build_cache.runtime_key(build_cache.PACKAGES["terrain"])]
    got = build_cache.load_pickle(cache, key)
    if got:
        return got["decks"]
    import geopandas as gpd
    polys = [np.asarray(p.exterior.coords) for p in gpd.read_file(shp).geometry if p is not None]
    flat = []
    for c in polys:
        if len(c) < 4 or c.shape[1] < 3:
            continue
        # Newell's normal: only faces that lie flat (a deck, not its sides).
        nx = np.sum((c[:-1, 1] - c[1:, 1]) * (c[:-1, 2] + c[1:, 2]))
        ny = np.sum((c[:-1, 2] - c[1:, 2]) * (c[:-1, 0] + c[1:, 0]))
        nz = np.sum((c[:-1, 0] - c[1:, 0]) * (c[:-1, 1] + c[1:, 1]))
        if abs(nz) > 0.97 * math.sqrt(nx * nx + ny * ny + nz * nz) > 0:
            flat.append(c)
    to_local = krovak_to_local(local)
    allc = np.concatenate(flat)
    lx, ly = to_local.transform(allc[:, 0], allc[:, 1])
    cells = defaultdict(list)
    at = 0
    for c in flat:
        n = len(c)
        x, y, z = lx[at:at + n], ly[at:at + n], c[:, 2]
        at += n
        poly = Polygon(np.column_stack([x, y]))
        if not poly.is_valid or poly.area < 1:
            continue
        # The face's plane, z = a x + b y + d, through its corners.
        A = np.column_stack([x, y, np.ones(n)])
        (a, b, d), *_ = np.linalg.lstsq(A, z, rcond=None)
        x0, y0, x1, y1 = poly.bounds
        gx, gy = np.meshgrid(np.arange(math.floor(x0), math.ceil(x1) + 1), np.arange(math.floor(y0), math.ceil(y1) + 1))
        inside = shapely.contains_xy(poly, gx, gy)
        for px, py in zip(gx[inside], gy[inside]):
            cells[(int(px), int(py))].append(round(float(a * px + b * py + d), 2))
    out = {k: np.array(v, dtype=np.float32) for k, v in cells.items()}
    cache.parent.mkdir(parents=True, exist_ok=True)
    if not build_cache.sources_current(sources):
        raise RuntimeError("IPR bridge sources changed while parsing")
    build_cache.atomic(cache, pickle.dumps({"key": key, "decks": out}, protocol=5))
    print(f"  IPR's bridges: {len(flat)} flat faces over {len(out)} m²")
    return out


def deck_at(decks, x, y, guess, below=4.0, above=3.0):
    """The top of IPR's deck at (x, y) near the height `guess` (a height in metres
    above sea level), or NaN: the highest flat face within the window, which is the
    deck's surface rather than the underside or a pier below."""
    hs = decks.get((int(round(x)), int(round(y))))
    if hs is None:
        return np.nan
    ok = hs[(hs > guess - below) & (hs < guess + above)]
    return float(ok.max()) if len(ok) else np.nan


# ---- Heights along the ways -----------------------------------------------------------

class Net:
    """The structures' ways as a graph: their OSM nodes (shared where ways meet) and
    points in between every DENSE metres, each with a height to work out."""

    def __init__(self, ways, soft=frozenset()):
        self.xy, self.key, self.adj = [], {}, []
        self.soft = set()  # the links along stairs: where a height changes, it changes there
        self.climb = []  # per point: (neighbour, how far a way can rise between the two)
        self.kind = []
        self.paths = []  # per way: its points, in order
        self._non_bridge_seeds = []
        for w in ways:
            path = []
            pts, nodes = w["pts"], w["nodes"]
            for i in range(len(pts)):
                path.append(self.node(("n", nodes[i]), pts[i], w["kind"]))
                if i + 1 < len(pts):
                    (ax, ay), (bx, by) = pts[i], pts[i + 1]
                    n = max(1, math.ceil(math.hypot(bx - ax, by - ay) / DENSE))
                    for k in range(1, n):
                        path.append(self.node(("d", w["id"], i, k), (ax + (bx - ax) * k / n, ay + (by - ay) * k / n), w["kind"]))
            rate = STAIRS_SLOPE if w.get("hw") == "steps" else WATER_SLOPE
            for a, b in zip(path, path[1:]):
                d = math.dist(self.xy[a], self.xy[b]) or 0.01
                self.adj[a].append((b, d))
                self.adj[b].append((a, d))
                self.climb[a].append((b, d * rate))
                self.climb[b].append((a, d * rate))
                if w["id"] in soft:
                    self.soft.add((a, b))
                    self.soft.add((b, a))
            self.paths.append(path)
            if path and w['kind'] != 'bridge':
                self._non_bridge_seeds.append(path[0])
        self.xy = np.asarray(self.xy, dtype=float).reshape(-1, 2)
        self.h = np.full(len(self.xy), np.nan)

    def node(self, key, xy, kind):
        i = self.key.get(key)
        if i is None:
            i = self.key[key] = len(self.adj)
            self.xy.append(tuple(xy))
            self.adj.append([])
            self.climb.append([])
            self.kind.append(kind)
        return i

    def rise(self, fixed):
        """How far above its ends on the ground a way can have got at each point: a
        street's grade along streets, a flight of stairs' along stairs."""
        best = np.full(len(self.adj), np.inf)
        heap = [(0.0, int(i)) for i in fixed]
        heapq.heapify(heap)
        while heap:
            d, i = heapq.heappop(heap)
            if d >= best[i]:
                continue
            best[i] = d
            for j, more in self.climb[i]:
                if d + more < best[j]:
                    heapq.heappush(heap, (d + more, j))
        return best

    def spread(self, fixed):
        """Harmonic heights for components whose anchors are all known; legacy elsewhere.

        Linear on a chain and continuous at junctions, rather than switching
        between two nearest anchors that may both lie on one side. Return shortest
        graph distances to the nearest provided anchor, independently of heights.
        Components with no anchor stay unknown; one anchor gives a constant height.
        Components with any non-finite anchor retain the prior two-nearest
        propagation: an unknown portal outside the map must not erase a tunnel's
        supported interior and shared bridge transitions. Components containing
        tunnels with every anchor known are solved like bridges (TUNNELS_HARMONIC).
        """
        n = len(self.adj)
        self.h.fill(np.nan)
        near = np.full(n, np.inf)
        if not fixed or not n:
            return near
        heap = [(0.0, int(i)) for i in fixed]
        heapq.heapify(heap)
        while heap:
            d, i = heapq.heappop(heap)
            if d >= near[i]:
                continue
            near[i] = d
            for j, length in self.adj[i]:
                if d + length < near[j]:
                    heapq.heappush(heap, (d + length, j))

        # Topology does not change between the ground, deck and crossing passes.
        # Reuse the Laplacian; only its fixed/free partition changes.
        if not hasattr(self, "_laplacian"):
            rows, cols, values = [], [], []
            for i, neighbours in enumerate(self.adj):
                degree = 0.0
                for j, length in neighbours:
                    weight = (SOFT if (i, j) in self.soft else 1.0) / length
                    rows.append(i); cols.append(j); values.append(-weight)
                    degree += weight
                rows.append(i); cols.append(i); values.append(degree)
            self._laplacian = coo_matrix((values, (rows, cols)), shape=(n, n)).tocsr()
            self._components = np.asarray(components(self), dtype=np.int32)
            order = np.argsort(self._components, kind="stable")
            splits = np.flatnonzero(np.r_[True, self._components[order][1:] != self._components[order][:-1]])
            self._component_nodes = {int(self._components[order[a]]): order[a:b]
                                     for a, b in zip(splits, np.r_[splits[1:], n])}
            self._legacy_components = {int(self._components[i]) for i in self._non_bridge_seeds}
        comp = self._components
        anchors = defaultdict(list)
        pinned = np.zeros(n, dtype=bool)
        for i, h in fixed.items():
            pinned[i] = True
            self.h[i] = h
            anchors[int(comp[i])].append((int(i), float(h)))
        active = np.zeros(n, dtype=bool)
        limits = np.full((n, 2), np.nan)  # component IDs are their seed node indices
        legacy = {}
        for component, points in anchors.items():
            heights = np.array([h for _, h in points])
            if not np.isfinite(heights).all() or (component in self._legacy_components and not TUNNELS_HARMONIC):
                legacy.update(points)
                continue
            on = self._component_nodes[component]
            if np.all(heights == heights[0]):
                self.h[on] = heights[0]  # includes the one-anchor case, exactly
            else:
                active[on] = True
                limits[component] = [heights.min(), heights.max()]
        if legacy:
            self._spread_nearest(legacy)
        free = np.flatnonzero(active & ~pinned)
        if len(free):
            pins = np.flatnonzero(pinned & active)
            matrix = self._laplacian[free][:, free]
            rhs = -(self._laplacian[free][:, pins] @ self.h[pins])
            solved = np.asarray(spsolve(matrix, rhs), dtype=float)
            if solved.shape != free.shape:
                raise RuntimeError(f"bridge height solve returned shape {solved.shape}, expected {free.shape}")
            bad = np.flatnonzero(~np.isfinite(solved))
            if len(bad):
                i = int(free[bad[0]])
                raise RuntimeError(f"bridge height solve component {comp[i]} returned a non-finite height at node {i}")
            lo, hi = limits[comp[free]].T
            tolerance = 1e-6 + 1e-9 * np.maximum(np.abs(lo), np.abs(hi))
            bad = np.flatnonzero((solved < lo - tolerance) | (solved > hi + tolerance))
            if len(bad):
                j = int(bad[0]); i = int(free[j])
                raise RuntimeError(f"bridge height solve component {comp[i]} returned {solved[j]:.9g} m at node {i}, "
                                   f"outside fixed range [{lo[j]:.9g}, {hi[j]:.9g}] m (tolerance {tolerance[j]:.3g} m)")
            self.h[free] = solved
        return near

    def _spread_nearest(self, fixed):
        """Original propagation, restricted to selected disconnected components.

        Unknown anchors stay unknown; a node supported by two nearer finite pins
        can still have a finite height. Component selection keeps one shared model
        for tunnels and the bridges physically connected to them.
        """
        best = [[] for _ in self.adj]
        heap = [(0.0, i, i) for i in fixed]
        heapq.heapify(heap)
        while heap:
            d, i, src = heapq.heappop(heap)
            b = best[i]
            if len(b) >= 2 or any(s == src for _, s in b):
                continue
            b.append((d, src))
            for j, length in self.adj[i]:
                if len(best[j]) < 2 and not any(s == src for _, s in best[j]):
                    heapq.heappush(heap, (d + length, j, src))
        for i, b in enumerate(best):
            if i in fixed:
                self.h[i] = fixed[i]
            elif len(b) == 2:
                (da, a), (db, c) = b
                self.h[i] = (fixed[a] * db + fixed[c] * da) / (da + db)
            elif b:
                self.h[i] = fixed[b[0][1]]


# A car street's deck end the terrain sank: where the bare-earth LiDAR and IPR's surface
# model agree on the street just past the end (`scan_end`) and the ground is further than
# SUNK_END from it, the end is pinned to the scans (ipr_terrain.py --scan-deck-ends). The
# Barrandov bridge's ramp came down to ground 4-9 m under the street there, and its deck
# with it; the road model then lifted the street to the scans and left the deck hanging.
SUNK_END = 1.0  # m
SCAN_REACH = 8.0  # m on along the street past the end that the scans are read
SCAN_FIT = 0.3  # m: the scans' readings along it this close to a straight line
CAR_HW = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street",
          "service", "busway", "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link"}


def scan_end(scan, at, ahead):
    """The street's height at a deck's end `at` by the scans (`scan(xs, ys)`: where the
    LiDAR and the surface model agree, else NaN), on along it (`ahead`, pointing off the
    deck) from 1 to SCAN_REACH m and carried back to the end along a straight line; None
    where the scans see too little of it or don't read as one straight street."""
    d = np.asarray(ahead, float) / (np.hypot(*ahead) or 1)
    far = np.arange(1.0, SCAN_REACH + 0.01, 1.0)
    on = np.asarray(at, float)[None, :] + d[None, :] * far[:, None]
    h = np.asarray(scan(on[:, 0], on[:, 1]), float)
    ok = np.isfinite(h)
    if ok.sum() < len(far) // 2 + 1:
        return None
    a, b = np.polyfit(far[ok], h[ok], 1)
    if np.abs(h[ok] - (a * far[ok] + b)).max() > SCAN_FIT:
        return None
    return float(b)


def surveyed_deck_end(way, end, lower, decks, surface):
    """Extrapolate a continuous, independently surveyed carriageway to its end.

    An abutment can overhang the street which the bare-earth model kept.
    Use the surface scan only where a broad strip of it follows IPR's
    bridge faces. Either survey alone can pick up a roof over a low ramp.
    """
    if surface is None or not decks:
        return
    line = LineString(way["pts"] if end == 0 else way["pts"][::-1])
    if line.length < 20:
        return
    # Stay away from the headwall itself. One surface return beside a
    # vehicle or the parapet may be high even on a clear carriageway.
    distance = np.arange(4, min(line.length, 36), 2.)
    pts = shapely.get_coordinates(shapely.line_interpolate_point(line, distance))
    right = np.gradient(pts, axis=0)[:, ::-1] * [1, -1]
    right /= np.maximum(np.linalg.norm(right, axis=1, keepdims=True), .01)
    offsets = way["w"] * np.linspace(-.3, .3, 5)
    xy = pts[:, None] + right[:, None] * offsets[None, :, None]
    z = surface(*xy.reshape(-1, 2).T).reshape(len(pts), 5)
    centre = np.median(z, axis=1)
    bridge = [deck_at(decks, *p, h, 1, 1) for p, h in zip(pts, centre)]
    supported = np.isfinite(bridge) & ((np.abs(z - centre[:, None]) < .35).sum(axis=1) >= 4)
    if supported.mean() < .8 or not supported[:2].any() or not supported[-2:].any():
        return
    x, y = distance[supported], centre[supported]
    slope, target = np.polyfit(x, y, 1)
    if abs(slope) < .10 and np.max(np.abs(y - (slope * x + target))) < .3 and target > lower + 2.5:
        return float(target)


def elevated_entrance(net, portal, terrain, height, fixed):
    """An elevated entrance needs an actual hillside immediately behind it.

    A sample at the uncovered lip can still read the lower street. Permit
    just one such sample, on an unbranched path, before full tunnel cover.
    """
    if len(net.adj[portal]) != 1:
        return False, None
    first, _ = net.adj[portal][0]
    if net.kind[first] != "tunnel" or first in fixed:
        return False, None
    if terrain[first] >= height + COVER:
        return True, None
    onward = [k for k, _ in net.adj[first] if k != portal]
    if (terrain[first] < height - 2.5 and len(onward) == 1
            and net.kind[onward[0]] == "tunnel" and terrain[onward[0]] >= height + COVER):
        return True, first
    return False, None


def portal_approaches(ways):
    """Bridge ends continuing straight into a road tunnel across a tiny surface link.

    Looking ahead for an abutment here reads the hillside above the portal.
    Match both position and heading, including the direction across the gap.
    """
    mouths = [(w, end) for w in ways if w["kind"] == "tunnel" and w.get("hw") in CAR_HW
              for end in (0, -1) if w["grade"][end]]
    if not mouths:
        return
    points = [shapely.Point(w["pts"][end]) for w, end in mouths]
    tree = STRtree(points)
    for w in ways:
        if w["kind"] != "bridge" or w.get("hw") not in CAR_HW or w.get("ends_h") or w.get("cut"):
            continue
        for end, other in ((0, 1), (-1, -2)):
            if not w["grade"][end]:
                continue
            p = np.array(w["pts"][end])
            u = p - w["pts"][other]
            u = u / (np.linalg.norm(u) or 1)
            tip = shapely.Point(p)
            candidates = tree.query(tip, predicate="dwithin", distance=3)
            for index in sorted(candidates, key=lambda j: (tip.distance(points[j]), j)):
                tunnel, k = mouths[index]
                q = np.array(tunnel["pts"][k])
                v = tunnel["pts"][1 if k == 0 else -2] - q
                if (q - p) @ u >= .9 * np.linalg.norm(q - p) and u @ v > .95 * np.linalg.norm(v):
                    yield w, end, tunnel["nodes"][k]
                    break


def pedestrian_underpass(w, streets, underpasses):
    """Short isolated tunnels can reach the opposite portal before the usual
    cover slope gives them headroom. Require a road crossing inside the bore,
    excluding roads themselves underground and junctions at the portals."""
    if (w["kind"] != "tunnel" or w.get("hw") not in {"footway", "path", "pedestrian", "cycleway"}
            or w["layer"] >= 0 or not (w["grade"][0] and w["grade"][-1])):
        return False
    line = LineString(w["pts"])
    if line.length > FOOT_CUT_LONGEST:
        return False
    tree, lines = streets
    for k in tree.query(line, predicate="crosses"):
        for p in shapely.get_parts(line.intersection(lines[k])):
            if (p.geom_type == "Point" and p.distance(line.boundary) >= w["w"] / 2
                    and not len(underpasses.query(p, predicate="intersects"))):
                return True
    return False


def solve(ways, ground, decks, soft=frozenset(), streets=(), floors=(), scan=None, foot=None, faces=(),
          landing_scan=None, surface=None):
    """Heights along every structure way (metres above sea level), as a profile per
    way: (cumulative distance along it, heights) at its points. `ground(xs, ys)`: bare
    terrain; `decks`: IPR's bridges (ipr_decks); `soft`: the ids of the ways that are
    stairs (see stairs): between a deck and the ground it's they that take up the
    difference in height, not the deck's last metres; `streets`: the car streets on the
    ground, as lines (see ipr_ends); `floors`: the listed floors (floor_portal); `scan`:
    where the LiDAR and the surface model agree (see SUNK_END), or None.
    `surface` is the unfiltered first return, for checking a surveyed deck
    that the bare earth excludes."""
    # At a junction above a road tunnel the bare-earth grid can fall
    # towards the lower carriageway just before the bridge reaches land.
    underpasses = STRtree([LineString(w["pts"]).buffer(w["w"] / 2)
                           for w in ways if w["kind"] == "tunnel" and w.get("hw") in CAR_HW])
    net = Net(ways, soft)
    on_floor = shapely.union_all(list(floors)).buffer(1.0) if floors else None
    streets = (STRtree(streets), streets) if len(streets) else None
    if not len(net.xy):
        return net, []
    T = ground(net.xy[:, 0], net.xy[:, 1])
    try:  # (on open water: every lattice point round it is the river's)
        wet = np.isnan(ground(net.xy[:, 0], net.xy[:, 1], dry=True)) & ~np.isnan(T)
    except TypeError:
        wet = np.zeros(len(T), dtype=bool)
    fixed = {}
    for w in ways:
        # Only its ends: a way on the ground meeting a bridge halfway along (stairs up
        # from the valley under Nuselský most, say) meets it at the deck's height.
        for k, (n, g) in enumerate(zip(w["nodes"], w["grade"])):
            if g and k in (0, len(w["nodes"]) - 1):
                i = net.key[("n", n)]
                ahead = np.subtract(w["pts"][0], w["pts"][1]) if k == 0 else np.subtract(w["pts"][-1], w["pts"][-2])
                if w.get("ends_h"):
                    # (A tram's deck over a footway's cutting: the track's height on past it.)
                    fixed[i] = w["ends_h"][0 if k == 0 else 1]
                elif w.get("cut"):
                    # A street's bridge over a cutting (cuttings) ends on the cutting's slope,
                    # and the ground under its end is the terrain model's, left as it was
                    # under the deck: 5. května's northbound deck over Kongresová came down
                    # to 0.5 m under the street it runs on into (a car jumped there). Its end
                    # is the street's height on past it, the highest out to CUT_END (the
                    # terrain model's ramp runs on a few metres).
                    d = ahead / (np.hypot(*ahead) or 1)
                    on = net.xy[i] + d * np.linspace(2.0, CUT_END, 5)[:, None]
                    h = ground(on[:, 0], on[:, 1])
                    fixed[i] = float(np.nanmax(h)) if np.isfinite(h).any() else T[i]
                elif w["kind"] == "bridge":
                    # A bridge drawn from past the edge of its wall: the street's last metres,
                    # from the wall to where the bridge begins, are at the bridge's height
                    # (ipr_terrain.py lifts the ground there; see pads).
                    over = (lambda h, at=net.xy[i]: np.isfinite(deck_at(decks, at[0], at[1], h, RAMP_DECK, RAMP_DECK)))
                    fixed[i], back = abutment(ground, net.xy[i], ahead, T[i], ramp=over if w.get("hw") in CAR_HW else None)
                    # Not over a car street that crosses it: the street's last metres
                    # lifted over another street wall it off (Ohrobecké údolí, a step of
                    # 6.7 m across it). The end is on the ground there, as before.
                    if back and streets:
                        d = ahead / (np.hypot(*ahead) or 1)
                        pad = LineString([net.xy[i], net.xy[i] + d * (back + 0.5)]).buffer(w["w"] / 2 + 1.0, cap_style="flat")
                        if crossed(pad, d, streets):
                            fixed[i], back = T[i], 0.0
                    if (landing_scan and w.get("hw") in CAR_HW | {"footway", "pedestrian"}
                            and len(underpasses.query(shapely.Point(net.xy[i]), predicate="dwithin", distance=w["w"] / 2 + 1.0))):
                        # Require both surveys to agree on a nearly level street
                        # and the terrain to recover to it within the approach.
                        h = scan_end(landing_scan, net.xy[i], ahead)
                        if h is not None and SUNK_END < h - T[i] < 5:
                            d = ahead / (np.hypot(*ahead) or 1)
                            far = net.xy[i] + d * np.arange(6, 9)[:, None]
                            if np.all(np.abs(ground(*far.T) - h) < .8):
                                fixed[i], back = h, max(back, 6.)
                                w.setdefault("survey_landings", {})[0 if k == 0 else -1] = h
                    if scan is not None and not back and w.get("hw") in CAR_HW:
                        h = scan_end(scan, net.xy[i], ahead)
                        if h is not None and abs(h - fixed[i]) > SUNK_END:
                            w.setdefault("scan_ends", {})[0 if k == 0 else -1] = (round(fixed[i], 2), round(h, 2))
                            fixed[i] = h
                    if back:
                        w.setdefault("raised", {})[0 if k == 0 else -1] = (back + 0.5, fixed[i])
                elif on_floor is not None and on_floor.contains(shapely.Point(net.xy[i])):
                    fixed[i] = floor_portal(ground, *net.xy[i])
                else:
                    fixed[i] = portal(ground, *net.xy[i])
                    # In front of a resolved face the approach is open. Match
                    # its carriageway, not the lowest verge in a 10 m circle.
                    if faces and w.get("hw") in CAR_HW and 0 < T[i] - fixed[i] < .6:
                        face = face_at(w, 0 if k == 0 else -1, faces)
                        if face is not None and 0 < face <= 4:
                            q = net.xy[i] + ahead / (np.linalg.norm(ahead) or 1) * 2
                            if abs(ground(q[:1], q[1:])[0] - T[i]) < .2:
                                fixed[i] = T[i]
    # The map cuts a bridge's ways into scraps a few metres long at its ends (a turning
    # lane, the last of a pavement), and where a scrap meets the long way some path down
    # to the quay often joins too: that node counts as on the ground, 8 m below the
    # street the scrap's other end is on. A scrap running on from a much longer bridge way
    # is level, at the higher of its two ends, which lifts the long way's end with it.
    length = {w["id"]: LineString(w["pts"]).length for w in ways}
    at_node = defaultdict(list)
    for w in ways:
        if w["kind"] == "bridge":
            at_node[w["nodes"][0]].append(w)
            at_node[w["nodes"][-1]].append(w)
    level = set()  # the scraps settled so far: the next ones run on from them
    for _ in range(3):
        for w in ways:
            if w["kind"] != "bridge" or length[w["id"]] >= SCRAP:
                continue
            ends = [net.key[("n", w["nodes"][0])], net.key[("n", w["nodes"][-1])]]
            if not any(o is not w and (o["id"] in level or length[o["id"]] >= 4 * length[w["id"]])
                       for n in (w["nodes"][0], w["nodes"][-1]) for o in at_node[n]):
                continue
            known = [fixed[i] for i in ends if i in fixed]
            if known:
                for i in ends:
                    if i in fixed:
                        fixed[i] = max(known)
                level.add(w["id"])
    ramp_nodes = set()
    open_lips = set()
    for w, end, node in portal_approaches(ways):
        i = net.key[("n", w["nodes"][end])]
        portal_node = net.key[("n", node)]
        h = fixed.get(portal_node, np.nan)
        if not abs(T[i] - h) < 1:
            continue
        target = surveyed_deck_end(w, end, h, decks, surface)
        if target is not None:
            covered, exposed = elevated_entrance(net, portal_node, T, target, fixed)
            if covered:
                fixed[portal_node] = h = target
                if exposed is not None:
                    open_lips.add(exposed)
                # The far abutment may be on the very same lower street.
                # Require the survey again, looking back from that end.
                other = -1 if end == 0 else 0
                j = net.key[("n", w["nodes"][other])]
                if j in fixed:
                    opposite = surveyed_deck_end(w, other, fixed[j], decks, surface)
                    if opposite is not None:
                        fixed[j] = opposite
                        w.get("raised", {}).pop(other, None)
        fixed[i] = h
        w.get("raised", {}).pop(end, None)
        w["portal_approach"] = True
        # The deck over the mouth can pull a descending ramp back uphill.
        # Interpolate to the next junction or abutment across way splits.
        prev = None
        distance = 0
        while distance < 150:
            onward = [(j, d) for j, d in net.adj[i] if j != prev]
            if len(onward) != 1:
                break
            ramp_nodes.add(i)
            prev = i
            i, d = onward[0]
            distance += d
            if i in fixed or net.kind[i] != "bridge":
                break
    moved_to_ipr = []
    # No bridge that cars or people use drops a storey in a few metres. Where a short
    # bridge way's two ends on the ground are that far apart in height (a service way off
    # Hlávkův most whose far end the map ties to the landing by the water, 10 m down in
    # 40 m), the lower end isn't where the map says: the way is level.
    for w in ways:
        if w["kind"] != "bridge" or w["hw"] == "steps" or length[w["id"]] >= STEEP_LENGTH:
            continue
        ends = [net.key[("n", w["nodes"][0])], net.key[("n", w["nodes"][-1])]]
        if w.get("portal_approach"):
            continue
        # (A way for people on foot can be that steep: stairs the map calls a footway.)
        if all(i in fixed for i in ends) and w["hw"] in ON_FOOT and abs(fixed[ends[0]] - fixed[ends[1]]) <= STAIRS_MAX * max(length[w["id"]], 1):
            continue
        if all(i in fixed for i in ends) and abs(fixed[ends[0]] - fixed[ends[1]]) > STEEP * max(length[w["id"]], 1):
            # Where IPR measured the deck, it says which end is wrong: a ramp's end on the
            # slope under it (the slip road off Jižní spojka over Vrbova, 5 m under its
            # deck), or on the top of an abutment wall the terrain model kept (Strakonická
            # by Barrandovský most, 3 m over it). Each end on IPR's deck, and the street's
            # last metres brought to it.
            on_ipr = ipr_ends(w, decks, ground, [fixed[i] for i in ends], streets)
            if on_ipr:
                for end, i, (h, far) in zip((0, -1), ends, on_ipr):
                    fixed[i] = h
                    w.setdefault("raised", {}).pop(end, None)
                    if far:
                        w["raised"][end] = (far, h)
                continue
            fixed[ends[0]] = fixed[ends[1]] = max(fixed[ends[0]], fixed[ends[1]])
            w.pop("raised", None)
        elif all(i in fixed for i in ends) and w["hw"] not in ON_FOOT:
            # Not steep enough to be a mistake on its own, but an end WRONG_GROUND or more off
            # IPR's deck is still on the wrong ground: a trunk link at Zlíchov along the
            # top of Dobříšská's cutting, whose south end the terrain model puts on the road
            # 6 m below (it has no wall there), ran down 14 % to it with IPR's deck level.
            # (Not less: a metre or so is what the ground brought to a bridge's ends takes up,
            # and lifting one end that much split Železničářů's carriageway from its twin and
            # put a trough in the slip road under Jižní spojka's short bridges.)
            on_ipr = ipr_ends(w, decks, ground, [fixed[i] for i in ends], streets)
            if on_ipr and any(abs(h - fixed[i]) >= WRONG_GROUND for i, (h, _) in zip(ends, on_ipr)):
                for end, i, (h, far) in zip((0, -1), ends, on_ipr):
                    fixed[i] = h
                    w.setdefault("raised", {}).pop(end, None)
                    if far:
                        w["raised"][end] = (far, h)
                moved_to_ipr.append(w["id"])
    if moved_to_ipr:
        print(f"structures: {len(moved_to_ipr)} short bridge ways with an end moved onto IPR's deck")
    # (What's kept for the street's last metres before each end, see pads, at the height it has now.)
    for w in ways:
        for end, (far, _) in list(w.get("raised", {}).items()):
            w["raised"][end] = (far, fixed[net.key[("n", w["nodes"][end])]])
    if foot:
        for w, path in zip(ways, net.paths):
            if w["id"] in foot:
                fixed.update(dict.fromkeys(path, foot[w["id"]]))
    # A bridge or tunnel that meets the ground nowhere: its loose ends are on it.
    comp = components(net)
    anchored = {comp[i] for i in fixed}
    for i, nb in enumerate(net.adj):
        if comp[i] not in anchored and len(nb) <= 1:
            fixed[i] = T[i]
    base = dict(fixed)
    near = net.spread(fixed)
    room = np.minimum(WATER_CLEAR, net.rise(base))  # over open water: what a boat is left

    # Bridges: IPR's deck where it has one. (Over open water away from the banks, not a
    # face that leaves a boat no room: that's a pier's footing or its cap.)
    kind = np.array(net.kind)
    snapped = 0
    # (Not along stairs: IPR's flat faces there are the deck they leave or a landing,
    # and a flight pinned to one of them drags everything it joins.)
    on_stairs = {i for i, nb in enumerate(net.adj) if nb and all((i, j) in net.soft for j, _ in nb)}
    for i in np.nonzero(kind == "bridge")[0]:
        if i in fixed or np.isnan(net.h[i]) or i in on_stairs or i in ramp_nodes:
            continue
        z = deck_at(decks, *net.xy[i], net.h[i] + 2.0, below=6.0, above=4.0)
        if not np.isnan(z) and not (wet[i] and z < T[i] + room[i] - 0.5):
            fixed[i] = z
            snapped += 1
    if snapped:
        near = net.spread(fixed)

    # Bridges over open water clear it, as tunnels go under their cover: IPR has no deck
    # for a bridge built since its model, or for a footbridge slung under a road bridge,
    # and one that runs evenly between two low banks skims the river (Dvorecký most 3 m
    # over the Vltava, the footway under Barrandovský most: no boat got under them).
    # Not where IPR measured the deck, and not near the banks: a short bridge stays low.
    over_water = wet & (kind == "bridge")
    lifted = set()
    for _ in range(3 if over_water.any() else 0):
        low = over_water & (net.h < T + room - 0.05) & (near > 0)
        low[[i for i in fixed if i not in lifted]] = False
        if not low.any():
            break
        for i in np.nonzero(low)[0]:
            fixed[int(i)] = T[i] + room[i]
            lifted.add(int(i))
        net.spread(fixed)

    # Tunnels: under the ground, deeper away from their portals.
    tunnel = kind == "tunnel"
    for _ in range(3):
        cover = np.minimum(COVER, near * COVER_SLOPE)
        over = tunnel & (net.h > T - cover + 0.05) & (near > 0)
        if open_lips:
            over[list(open_lips)] = False
        if not over.any():
            break
        for i in np.nonzero(over)[0]:
            fixed[int(i)] = T[i] - cover[i]
        net.spread(fixed)

    # Crossings between layers: the upper one a storey above the lower.
    profiles = paths_profiles(net)
    cleared = set()
    for _ in range(2):
        moved = clear_crossings(ways, net, profiles, fixed, base)
        cleared |= moved
        if not moved:
            break
        net.spread(fixed)
        profiles = paths_profiles(net)
    # Smooth out the kinks where one rule hands over to another (a tunnel levelling
    # out under its cover, a bridge joining IPR's deck), over a few tens of metres;
    # the ends on the ground and the crossings stay where they are.
    keep = set(base) | cleared | lifted
    for _ in range(25):
        h = net.h.copy()
        for i, nb in enumerate(net.adj):
            if i in keep or not nb:
                continue
            # (Across a link along stairs only a little: the kink at their top is real.)
            wt = [SOFT if (i, j) in net.soft else 1.0 for j, _ in nb]
            h[i] = 0.5 * net.h[i] + 0.5 * np.average([net.h[j] for j, _ in nb], weights=wt)
        net.h = h
    # Restore headroom only where smoothing would discard an isolated
    # underpass. Leave deeper networks and all shared heights alone.
    if streets:
        for w, path in zip(ways, net.paths):
            if len(path) < 3 or not pedestrian_underpass(w, streets, underpasses):
                continue
            if any(i in keep or len(net.adj[i]) != 2 for i in path[1:-1]):
                continue
            depth = T[path] - net.h[path]
            if not np.all(np.isfinite(depth)) or max(depth) >= SHALLOW:
                continue
            # The ground must rise above both approaches. A level passage
            # through a building should not acquire a ditch at each end.
            if max(T[path]) - max(net.h[path[0]], net.h[path[-1]]) < 1:
                continue
            # A surveyed node can lie centimetres inside a portal. Limit
            # the descent from both ends by distance, not by node count.
            s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(net.xy[path], axis=0), axis=1))]
            limit = np.maximum(net.h[path[0]] - STAIRS_SLOPE * s,
                               net.h[path[-1]] - STAIRS_SLOPE * (s[-1] - s))
            floor = np.minimum(net.h[path], np.maximum(limit, T[path] - FOOT_COVER))
            if max(T[path] - floor) >= FOOT_COVER - .01:
                w["underpass"] = True
                net.h[path[1:-1]] = floor[1:-1]
    profiles = paths_profiles(net)
    print(f"  {len(ways)} bridge and tunnel ways: {len(base)} ends on the ground, {snapped} points on IPR's decks")
    return net, profiles


# ---- Short underpasses in an open cutting ----------------------------------------------

CUT_LONGEST = 80.0  # m: a tunnel longer than this is a tunnel, whatever the terrain over it
CUT_DIP = 2.0  # m the terrain model dips under a street crossing a tunnel: an open cutting there
CUT_LOOK = 30.0  # m either side of the crossing that the street's own height is judged from
CUT_GRADE = 0.06  # the steepest the street over it can run from one side to the other
CUT_END = 6.0  # m past the end of a street's bridge over a cutting out to which its end's height is read


def cuttings(ways, streets, ground, deck_survey=None, rails=()):
    """A short underpass whose street the terrain model shows in an open cutting: the
    model leaves the deck over it out, as it does a bridge's, and runs down the street
    inside (Kongresová under 5. května at Pankrác: a trench 20 m wide and 6 m deep under
    a tunnel 45 m long). As a tunnel it stood its walls up out of the cutting, and the
    street on top lay down in it. So it's turned round, as the terrain model has it: the
    underpass is on the ground, in its cutting, and each street over it is on a short
    bridge from where the ground is at its height on one side to the other.

    `ways`: structure_ways; `streets`: the car streets on the ground, {id: edge} (with
    pts, width, hw); `ground(xs, ys)`: the bare terrain. Returns the ids of the tunnel
    ways that are on the ground after all, and the bridge ways (marked `cut`). An
    optional `deck_survey` can add a missing carriageway on an already-found deck.

    `rails`: the tram tracks on the ground, as lines. An underpass they cross stays a
    tunnel: a street with trams is wider than its car lanes, and the tracks and the
    paving between and beside the lanes are no way of their own to put on a bridge.
    Národní over Divadelní (November 2026) got two decks 3 m wide, one for each car
    lane, lying askew over a pit with the tracks in the air between them."""
    tunnels = [w for w in ways if w["kind"] == "tunnel" and len(w["pts"]) > 1 and w["hw"] not in ON_FOOT | STATION_FOOT | {"cycleway", "bridleway"}]
    edges = [e for e in streets.values() if len(e["pts"]) > 1 and not e.get("tunnel")]
    if not tunnels or not edges:
        tunnels = []
    lines = [LineString(e["pts"]) for e in edges]
    tree = STRtree(lines)
    ends = defaultdict(list)
    for k, ln in enumerate(lines):
        for p in (ln.coords[0], ln.coords[-1]):
            ends[_node_key(p)].append(k)
    rails = list(rails)
    rail_tree = STRtree(rails) if rails else None
    dropped, out = set(), []
    serial = iter(range(-1, -10**9, -1))  # (ids of their own for the new ways and their points: OSM's are positive)
    survey_serial = iter(range(-10**9, -2 * 10**9, -1))  # companions never renumber an existing cutting

    def cut_way(edge, span, survey_sources=None):
        pts = [[round(v, 2) for v in p] for p in shapely.get_coordinates(span)]
        ends = [i in (0, len(pts) - 1) for i in range(len(pts))]
        ids = survey_serial if survey_sources else serial
        return {
            "id": next(ids), "kind": "bridge", "layer": 1, "mapped_layer": None, "cut": True,
            "hw": edge.get("hw", "primary"), "w": round(float(edge["width"]), 1), "pts": pts,
            "nodes": [next(ids) for _ in pts], "grade": ends, "on_ground": ends.copy(),
            **({"survey_sources": survey_sources} if survey_sources else {}),
        }

    for w in tunnels:
        line = LineString(w["pts"])
        if line.length > CUT_LONGEST:
            continue
        if rail_tree is not None:
            # (Crossing over it, not meeting it at a portal.)
            over = shapely.get_coordinates([rails[k].intersection(line) for k in rail_tree.query(line, predicate="intersects")])
            along = shapely.line_locate_point(line, shapely.points(over)) if len(over) else []
            if any(min(d, line.length - d) >= w["w"] / 2 for d in along):
                print(f"    under tram tracks: {w['hw']} way {w['id']} at ({over[0][0]:.0f}, {over[0][1]:.0f}) stays a tunnel")
                continue
        near = [lines[k] for k in tree.query(line.buffer(CUT_LOOK + w["w"]))]
        merged = shapely.ops.linemerge(near)
        chains = list(getattr(merged, "geoms", [merged])) if not merged.is_empty else []
        found, candidates = [], []
        for k in tree.query(line, predicate="intersects"):
            edge, crossing = edges[k], lines[k]
            at = crossing.intersection(line)
            at = at if at.geom_type == "Point" else at.centroid
            if deck_survey is not None:
                # A companion may fork at an abutment. Extend along the whole street
                # where it is one unbranched chain, otherwise use that edge alone.
                linked = next((c for c in chains if c.covers(crossing)), crossing)
                candidates.append((edge, crossing, linked))
            if min(line.project(at), line.length - line.project(at)) < w["w"] / 2:
                continue  # meeting it at a portal, not crossing over it
            # The street with the ways it runs on into, so its sides reach past the cutting.
            chain = next((c for c in chains if c.distance(at) < 0.01 and c.length >= crossing.length - 0.01), crossing)
            sc = chain.project(at)
            if sc < CUT_LOOK or chain.length - sc < CUT_LOOK:
                chain = _run_on(int(k), lines, ends, CUT_LOOK + w["w"])
                sc = chain.project(at)
            if sc < CUT_LOOK or chain.length - sc < CUT_LOOK:
                continue
            sides = _cut_sides(chain, sc, ground)
            if sides is None:
                continue
            (h0, d0, low0), (h1, d1, low1) = sides
            span = d0 + d1
            a, b = sc - d0, sc + d1
            span_line = shapely.ops.substring(chain, a, b)
            if any(LineString(f["pts"]).hausdorff_distance(span_line) < 2.0 for f in found):
                continue  # (the other way of a two-way street: one edge each way along the same line)
            print(f"    cutting: {w['hw']} way {w['id']} under {edge.get('name') or edge.get('hw')} at "
                  f"({at.x:.0f}, {at.y:.0f}): {min(h0, h1) - min(low0, low1):.1f} m down, {span:.0f} m across, sides {h0:.1f}/{h1:.1f}")
            found.append(cut_way(edge, span_line))
        if found and deck_survey is not None:
            known = [LineString(f["pts"]) for f in found]
            for edge, span, sources in deck_survey.companions(line, known, candidates, ground, CUT_DIP, CUT_GRADE):
                if any(LineString(f["pts"]).hausdorff_distance(span) < 2.0 for f in found):
                    continue  # two directions of the same edge
                found.append(cut_way(edge, span, sources))
                print(f"    survey companion: {edge['id']} on bridge {sources['bridge']['ID']}, "
                      f"carriageway {sources['road']['ID']}, {span.length:.1f} m")
        if found:
            dropped.add(w["id"])
            out += found
    if rails:
        tram_dropped, tram_decks = _tram_cuttings(ways, rails, ground, serial)
        dropped |= tram_dropped
        out += tram_decks
    return dropped, out


def _cut_sides(chain, sc, ground, measured=False):
    """Either side of the point `sc` m along a street or a track (`chain`) over an
    underpass: (its height there, metres out to where the ground is back at it, the lowest
    ground on the way), or None when the ground doesn't dip CUT_DIP under it in between or
    the two sides are more than CUT_GRADE apart (a slope, not a cutting): over the span
    between where the ground is back, or with `measured`, between where each side's height
    was read (a track on an embankment climbing 2 %: 1.1 m between its sides, read 50 m
    apart, over a span of 13 m)."""
    ds = np.arange(0.0, CUT_LOOK + 0.5, 1.0)
    sides = []
    for sign in (-1, 1):
        pts = [chain.interpolate(sc + sign * d).coords[0] for d in ds]
        h = ground(np.array([p[0] for p in pts]), np.array([p[1] for p in pts]))
        if np.isnan(h).any():
            return None
        level = float(np.median(h[ds >= CUT_LOOK - 10]))
        reached = np.nonzero(h >= level - 0.5)[0]
        sides.append((level, float(ds[reached[0]]) + 2.0, float(h.min())))
    (h0, d0, low0), (h1, d1, low1) = sides
    over = 2 * (CUT_LOOK - 5) if measured else d0 + d1
    if min(h0, h1) - min(low0, low1) < CUT_DIP or abs(h1 - h0) > CUT_GRADE * over:
        return None
    return sides


IPR_ABOVE = 2.5  # m IPR's deck stands over the terrain model for a street on the ground to be on it
IPR_MEET = 1.0  # m: the street's ground on past each end of the stretch this near the deck's height there
IPR_LOOK = (4.0, 15.0)  # m on past each end where that ground is read
IPR_SHORTEST = 6.0  # m of street on the deck
IPR_LONGEST = 250.0
IPR_GAP = 3  # samples (1 m) without a face that a stretch carries on over (IPR's faces have seams)
IPR_STEEP = 0.15  # the steepest a deck runs along the street, metre to metre (a steeper face is another structure's)
IPR_REACH = 8.0  # m the stretch's ends move out to where the ground comes within IPR_JOIN of the deck
IPR_JOIN = 0.5  # m
IPR_SIDE = 10.0  # m: the widest the deck reaches past the street's own width, read off IPR's faces


def ipr_bridges(ways, streets, ground, decks, rails=(), paths=(), scan=None):
    """A car street the map has on the ground that runs over one of IPR's bridges: on a
    bridge of its own over that stretch, as cuttings() puts a street over an underpass.
    Sekaninova over Na Slupi (December 2026): no bridge in OSM, the terrain model and the
    LiDAR 5 m down at Na Slupi, IPR's deck at the street. On the ground, the street sank
    into a pit; lifted to the deck by the road ribbons, its sides stayed down, a cliff at
    each kerb.

    A stretch counts where IPR's flat faces stand IPR_ABOVE or more over the terrain model
    under the street, run on smoothly along it, and the street's own ground on past both
    ends is within IPR_MEET of the deck's height there. The last condition keeps the
    street underneath on the ground: IPR's deck over Na Slupi is 5 m over Na Slupi's
    approaches too. The scans alone can't tell a deck the map lost from a street under
    another (docs/road-model.md); IPR's bridges can.

    `ways`: structure_ways (a street already on one of them is left alone); `streets`:
    the car streets on the ground, {id: edge}; `ground(xs, ys)`: the terrain model;
    `decks`: ipr_decks; `rails`: the tram tracks on the ground, as lines (those along the
    stretch get deck ways of their own, hw "tram"); `paths`: the footways on the ground
    (network edges), put on a deck found with the junction's other streets; `scan`: the
    LiDAR's bare earth, `ground`'s signature, for where each end meets the ground (else
    `ground`). Returns bridge ways marked `cut`
    (their ends take the street's height on past them) and `ipr`."""
    edges = [e for e in streets.values() if len(e["pts"]) > 1 and not e.get("tunnel") and e.get("hw") in CAR_HW]
    if not edges or not decks:
        return []
    lines = [LineString(e["pts"]) for e in edges]
    ends = defaultdict(list)
    for k, ln in enumerate(lines):
        for p in (ln.coords[0], ln.coords[-1]):
            ends[_node_key(p)].append(k)
    known = [LineString(w["pts"]) for w in ways if w["kind"] == "bridge" and len(w["pts"]) > 1]
    known_tree = STRtree(known) if known else None
    # The map's own underpasses (see below).
    under = [LineString(w["pts"]) for w in ways if w["kind"] == "tunnel" and len(w["pts"]) > 1]
    under_tree = STRtree(under) if under else None
    rails = list(rails)
    rail_tree = STRtree(rails) if rails else None
    serial = iter(range(-2 * 10**9 - 1, -3 * 10**9, -1))  # (own ids, apart from cuttings')
    out, found, footprints, used = [], [], [], set()

    def meet(xs, ys):
        h = ground(xs, ys)
        if scan is None:
            return h
        b = np.asarray(scan(np.asarray(xs, float), np.asarray(ys, float)), float)
        return np.where(np.isfinite(b), b, h)

    def faces(x, y):
        hs = decks.get((int(round(x)), int(round(y))))
        return hs if hs is not None else ()

    for k, (edge, line) in enumerate(zip(edges, lines)):
        n = int(line.length)
        if n < IPR_SHORTEST:
            continue
        ss = np.arange(0.0, line.length, 1.0)
        xy = shapely.get_coordinates(shapely.line_interpolate_point(line, ss))
        T = ground(xy[:, 0], xy[:, 1])
        if not any(len(faces(x, y)) for x, y in xy):
            continue
        # The deck under each metre: the face over the ground nearest the last metre's.
        z = np.full(len(ss), np.nan)
        for i, ((x, y), t) in enumerate(zip(xy, T)):
            hs = [h for h in faces(x, y) if np.isfinite(t) and t + IPR_ABOVE <= h <= t + 25.0]
            if not hs:
                continue
            prev = next((z[j] for j in range(i - 1, max(-1, i - IPR_GAP - 2), -1) if np.isfinite(z[j])), None)
            z[i] = min(hs, key=lambda h: abs(h - prev)) if prev is not None else max(hs)
        # Stretches: metres on a deck, over gaps of up to IPR_GAP, the deck smooth along them.
        on = np.flatnonzero(np.isfinite(z))
        runs, start = [], None
        for a, b in zip(on, list(on[1:]) + [None]):
            start = a if start is None else start
            if b is None or b - a > IPR_GAP + 1 or abs(z[b] - z[a]) > IPR_STEEP * (b - a) + 0.3:
                runs.append((start, a))
                start = None
        chain = None
        for a, b in runs:
            if ss[b] - ss[a] < IPR_SHORTEST or ss[b] - ss[a] > IPR_LONGEST:
                continue
            idx = np.arange(a, b + 1)
            ok = np.isfinite(z[idx])
            zz = np.interp(idx, idx[ok], z[idx][ok])
            if chain is None:
                chain = _run_on(k, lines, ends, IPR_LOOK[1] + IPR_REACH)
                c0 = chain.project(Point(line.coords[0]))
            # The street's own ground on past each end, against the deck's height there.
            meets, reach, end_h = [], [], []
            for s_end, h_end, sign in ((ss[a], zz[0], -1), (ss[b], zz[-1], 1)):
                d = np.arange(IPR_LOOK[0], IPR_LOOK[1] + 0.5, 1.0)
                at = c0 + s_end + sign * d
                inside = (at >= 0) & (at <= chain.length)
                if inside.sum() < 4:
                    meets.append(None)
                    break
                p = shapely.get_coordinates(shapely.line_interpolate_point(chain, at[inside]))
                h = ground(p[:, 0], p[:, 1])
                if not np.isfinite(h).any():
                    meets.append(None)
                    break
                meets.append(float(np.nanmedian(h)) - h_end)
                # Out to where the ground comes within IPR_JOIN of the deck.
                d2 = np.arange(0.0, IPR_REACH + 0.5, 0.5)
                at2 = np.clip(c0 + s_end + sign * d2, 0, chain.length)
                p2 = shapely.get_coordinates(shapely.line_interpolate_point(chain, at2))
                # (The bare-earth LiDAR where there is one: the terrain model may already
                # have the street at the deck's height past where the deck really ends,
                # and the ribbons fitted to the LiDAR dipped 2 m there, Strakonická.)
                h2 = meet(p2[:, 0], p2[:, 1])
                # (And the terrain model there too, which the ground's mesh is made from:
                # where it was still on its way up out of the hollow, the street dipped 0.7 m
                # in the metre past Poděbradská's deck, and the deck's end showed as a step
                # across Počernická.)
                g2 = ground(p2[:, 0], p2[:, 1])
                back = np.flatnonzero((h2 >= h_end - IPR_JOIN) & ~(g2 < h_end - IPR_JOIN))
                reach.append(float(d2[back[0]]) if len(back) else 0.0)
                # (Over the 2 m from there: the first metre clear of the deck is often a
                # cell half on its edge's drop, Strakonická's north end 0.7 m under the street.)
                end_h.append(float(np.nanmedian(h2[back[0]:back[0] + 5])) if len(back) else float(h_end))
            if len(meets) < 2 or any(m is None or abs(m) > IPR_MEET for m in meets):
                if meets and all(m is not None for m in meets):
                    print(f"    not on IPR's bridge: {edge.get('name') or edge.get('hw')} {ss[b] - ss[a]:.0f} m at ({xy[a][0]:.0f}, {xy[a][1]:.0f}), "
                          f"its ground on past the ends {meets[0]:+.1f}/{meets[1]:+.1f} m off the deck")
                continue
            lo, hi = c0 + ss[a] - reach[0], c0 + ss[b] + reach[1]
            span = shapely.ops.substring(chain, max(0.0, lo), min(chain.length, hi))
            if span.length < IPR_SHORTEST:
                continue
            if known_tree is not None and any(span.buffer(2.0).intersection(known[j]).length > 0.3 * span.length
                                              for j in known_tree.query(span.buffer(2.0))):
                continue  # already on one of the map's bridges
            # Not over one of the map's tunnels: the hollow under IPR's deck is the
            # underpass the map already has, and the street stays on the ground over it, as
            # the tunnel's levels draw it. A deck there covered the underpass's stairwells
            # with paving at Řeporyjská and stood Štěrboholská spojka on a slab 20 m wide
            # over a footway's tunnel (December 2026).
            if under_tree is not None and any(span.intersects(under[j]) for j in under_tree.query(span)):
                print(f"    over the map's underpass, on the ground: {edge.get('name') or edge.get('hw')} {span.length:.0f} m at ({xy[a][0]:.0f}, {xy[a][1]:.0f})")
                continue
            half = edge["width"] / 2
            if any(f.hausdorff_distance(span) < 2.0 for f in found):
                continue  # (the other way of a two-way street)
            # The deck's width off IPR's faces across the street, the middle value along it.
            widths = []
            for i in idx[len(idx) // 4: max(len(idx) // 4 + 1, 3 * len(idx) // 4): 2]:
                (x, y), h = xy[i], z[i] if np.isfinite(z[i]) else zz[i - a]
                tx, ty = (xy[min(i + 1, len(xy) - 1)] - xy[max(i - 1, 0)])
                nn = math.hypot(tx, ty) or 1.0
                nx, ny = -ty / nn, tx / nn
                both = []
                for sign in (1, -1):
                    o = 0.0
                    while o < half + IPR_SIDE and any(abs(f - h) < 0.7 for f in faces(x + sign * nx * (o + 0.5), y + sign * ny * (o + 0.5))):
                        o += 0.5
                    both.append(o)
                widths.append(sum(both))
            width = float(np.clip(np.median(widths) if widths else edge["width"], edge["width"], edge["width"] + IPR_SIDE))
            found.append(span)
            used.add(edge["id"])
            footprints.append((span.buffer(width / 2, cap_style="flat"), float(np.nanmedian(zz))))
            pts = [[round(v, 2) for v in p] for p in shapely.get_coordinates(span)]
            flags = [i in (0, len(pts) - 1) for i in range(len(pts))]
            out.append({"id": next(serial), "kind": "bridge", "layer": 1, "mapped_layer": None, "cut": True, "ipr": True,
                        "hw": edge.get("hw", "primary"), "w": round(width, 1), "pts": pts,
                        "nodes": [next(serial) for _ in pts], "grade": flags, "on_ground": flags.copy(),
                        # Each end at the street's height where it meets the deck (the LiDAR
                        # there), or the deck's own: solve() would take the ground on past the
                        # end, and under IPR's deck that is the hollow the deck spans
                        # (Strakonická's north end came down 1.4 m on one side).
                        "ends_h": [round(h, 2) for h in end_h]})
            # Trams along it go up with it, each track on a deck way of its own over the same
            # stretch (OnLevels.rails puts a track OSM doesn't tag as on a bridge only on such
            # a way, tram_cut). Sekaninova's trams run over Na Slupi on IPR's deck. (Unlike a
            # cutting's narrow decks, this deck is as wide as IPR's, tracks and all.)
            # A track further out than the street's own half is on the deck where IPR's
            # faces under it are at the street's height: Poděbradská's trams run between
            # its two carriageways, 7–9 m from each one's middle, and lay in the hollow
            # under the deck (December 2026).
            look = max(half, width / 2) + 2.0
            need = min(5.0, 0.5 * span.length)
            for j in (rail_tree.query(span.buffer(look)) if rail_tree is not None else ()):
                rail = rails[j]
                if _along(span, [rail], half) < need and (_along(span, [rail], look) < need or not _on_faces(rail, span, line, ss[idx], zz, faces)):
                    continue
                ra, rb = sorted((rail.project(Point(span.coords[0])), rail.project(Point(span.coords[-1]))))
                track = shapely.ops.substring(rail, ra, rb)
                if track.length < IPR_SHORTEST or any(f.hausdorff_distance(track) < 1.0 for f in found):
                    continue
                found.append(track)
                tp = [[round(v, 2) for v in q] for q in shapely.get_coordinates(track)]
                tf = [i in (0, len(tp) - 1) for i in range(len(tp))]
                out.append({"id": next(serial), "kind": "bridge", "layer": 1, "mapped_layer": None, "cut": True, "ipr": True,
                            "hw": "tram", "w": TRAM_DECK, "pts": tp, "nodes": [next(serial) for _ in tp], "grade": tf, "on_ground": tf.copy()})
                print(f"    on IPR's bridge with it: a tram track, {track.length:.0f} m")
            print(f"    on IPR's bridge: {edge.get('name') or edge.get('hw')} ({edge['id']}) at ({xy[a][0]:.0f}, {xy[a][1]:.0f}), {span.length:.0f} m, "
                  f"{float(np.nanmax(zz - T[idx])):.1f} m over the ground, {width:.0f} m wide")
    # The rest of the junction on the deck: every other car street, and every path, over
    # a deck found above where IPR's faces there are at its height, however short its
    # stretch (the link roads and crossings at Sekaninova's junction lay in the hollow under
    # the deck's edge, and a car drove into it). Each end on the deck takes IPR's height
    # there; an end off it, the ground's, out to where it meets the deck's height.
    if footprints:
        zone = unary_union([f for f, _ in footprints])
        ztree = STRtree([f for f, _ in footprints])
        others = [e for e in edges if e["id"] not in used]
        others += [e for e in paths if len(e["pts"]) > 1 and not e.get("bridge") and not e.get("tunnel")]
        every = [LineString(e["pts"]) for e in edges] + [LineString(e["pts"]) for e in paths if len(e["pts"]) > 1]
        network = (STRtree(every), every)
        for e in others:
            line = LineString(e["pts"])
            if not line.intersects(zone):
                continue
            # (Its part on the deck already along a stretch found: the street's other
            # direction, which the network has as an edge of its own.)
            part = line.intersection(zone)
            if part.length > 0 and part.intersection(unary_union(found).buffer(1.0)).length > 0.7 * part.length:
                continue
            ss = np.arange(0.0, line.length + 0.25, 0.5)
            xy = shapely.get_coordinates(shapely.line_interpolate_point(line, ss))
            zs = np.full(len(ss), np.nan)
            for i, (x, y) in enumerate(xy):
                p = Point(x, y)
                for k in ztree.query(p, predicate="intersects"):
                    near = [h for h in faces(x, y) if abs(h - footprints[k][1]) < 1.5]
                    if near:
                        zs[i] = max(near)
                        break
            on = np.flatnonzero(np.isfinite(zs))
            if len(on) < 2:
                continue
            a, b = int(on[0]), int(on[-1])
            # A path with an end on the deck that carries on down off it, by the paths it
            # meets there, is under it: Počernická's underpass, which the map doesn't call
            # a tunnel, ran between its stairwells under the deck and went up onto it, a
            # slab over the stairwell in the middle of the street (December 2026).
            if any(_runs_down(Point(xy[i]), zs[i], line, network, zone, meet) for i in (a, b) if i in (0, len(ss) - 1)):
                print(f"    under IPR's bridge, not on it (carries on down): {e.get('name') or e.get('hw')} ({e['id']})")
                continue
            # Out from each end that leaves the deck to where the ground is back at its height
            # (the LiDAR's, and the terrain model's: see the stretches' ends above).
            T = meet(xy[:, 0], xy[:, 1])
            low = np.fmin(T, np.asarray(ground(xy[:, 0], xy[:, 1]), float))
            while a > 0 and not (np.isfinite(low[a - 1]) and low[a - 1] >= zs[on[0]] - IPR_JOIN) and ss[on[0]] - ss[a - 1] <= IPR_REACH:
                a -= 1
            while b < len(ss) - 1 and not (np.isfinite(low[b + 1]) and low[b + 1] >= zs[on[-1]] - IPR_JOIN) and ss[b + 1] - ss[on[-1]] <= IPR_REACH:
                b += 1
            # (An end that leaves the deck and never meets its height is a way under it: the
            # path down in the hollow, or the street underneath.)
            if any(not np.isfinite(zs[i]) and not (np.isfinite(T[i]) and T[i] >= zs[j] - IPR_MEET) for i, j in ((a, on[0]), (b, on[-1]))):
                print(f"    under IPR's bridge, not on it: {e.get('name') or e.get('hw')} ({e['id']})")
                continue
            span = shapely.ops.substring(line, ss[a], ss[b])
            if span.length < 1.0:
                continue
            ends_h = [float(zs[a]) if np.isfinite(zs[a]) else float(T[a]), float(zs[b]) if np.isfinite(zs[b]) else float(T[b])]
            if not all(np.isfinite(ends_h)):
                continue
            found.append(span)
            pts = [[round(v, 2) for v in q] for q in shapely.get_coordinates(span)]
            flags = [i in (0, len(pts) - 1) for i in range(len(pts))]
            hw = e.get("hw", "footway")
            out.append({"id": next(serial), "kind": "bridge", "layer": 1, "mapped_layer": None, "cut": True, "ipr": True,
                        "hw": hw, "w": round(float(e.get("width") or 2.0), 1), "pts": pts, "ends_h": [round(h, 2) for h in ends_h],
                        "nodes": [next(serial) for _ in pts], "grade": flags, "on_ground": flags.copy()})
            print(f"    on IPR's bridge at its junction: {e.get('name') or hw} ({e['id']}), {span.length:.0f} m")
    return out


IPR_ON_FACES = 0.6  # of a track's metres alongside a deck, the share on IPR's faces at the deck's height


def _on_faces(rail, span, line, s_deck, z_deck, faces):
    """Whether IPR's faces carry the stretch of `rail` alongside `span` at the deck's
    height: on at least IPR_ON_FACES of its metres a face within 0.7 m of the deck's height
    on `line` there (`z_deck` at `s_deck` metres along it)."""
    ra, rb = sorted((rail.project(Point(span.coords[0])), rail.project(Point(span.coords[-1]))))
    if rb - ra < 1.0:
        return False
    ps = shapely.get_coordinates(shapely.line_interpolate_point(rail, np.arange(ra + 0.5, rb, 1.0)))
    hs = np.interp([line.project(Point(p)) for p in ps], s_deck, z_deck)
    on = sum(any(abs(f - h) < 0.7 for f in faces(x, y)) for (x, y), h in zip(ps, hs))
    return on >= IPR_ON_FACES * len(ps)


IPR_DOWN = (1.5, 4.0)  # m along the paths meeting a path's end where _runs_down reads their ground


def _runs_down(p, h, own, network, zone, meet):
    """Whether the ways meeting `own` at its end `p` (on IPR's deck, at height `h`) all
    carry on off the deck (`zone`) down at least IPR_MEET under it, IPR_DOWN m along them:
    `own` is then a way under the deck, between the stairwells of an underpass the map
    doesn't call one. `network`: (STRtree, lines) of the streets and paths."""
    tree, lines = network
    got = []
    for j in tree.query(p.buffer(0.05)):
        o = lines[j]
        if o.equals(own) or o.distance(p) > 0.05:
            continue
        s = o.project(p)
        for sign in (1, -1):
            d = s + sign * np.array(IPR_DOWN)
            if d.min() < 0 or d.max() > o.length:
                continue
            q = shapely.get_coordinates(shapely.line_interpolate_point(o, d))
            if zone.contains(Point(q[-1])):
                return False  # (on along the deck: a pavement, a crossing on top)
            g = np.asarray(meet(q[:, 0], q[:, 1]), float)
            got.append(bool(np.isfinite(g).any() and np.nanmax(g) < h - IPR_MEET))
    return bool(got) and all(got)


DECK_ROADS = ("road", "sett")
DECK_PAVEMENTS = ("pavement", "pavement_asphalt")
DECK_BALLAST = (("roads", "trambed"), ("areas", "ballast"))  # a tram's own bed
# The grass between and beside the carriageways (Poděbradská's verges and the strip its
# trams run in were stone paving on the deck, December 2026).
DECK_GRASS = ("verge", "park", "lawn", "meadow", "garden", "ipr_lawn", "ipr_meadow", "ipr_grove",
              "dtm_green", "dtm_garden", "cover_grass")


def ipr_deck_surfaces(structures, roads, ways, areas=None):
    """The street's own surfaces on the decks of ipr_bridges in a tile: its carriageways,
    pavements, track bed and grass (the tile's `roads` and `areas` polygons, [outer,
    *holes]) cut to the deck, as the tile structure's `deckSurface` (the game paints them
    on the deck, src/ground.ts deckLayers, and stands railings along its sides where they
    reach them). Without them the deck over Sekaninova's junction was a bare slab, and its
    pavements, island and crossing lay under it on the ground. `ways`: the terrain build's
    way levels (those marked `ipr` count). Changes `structures` in place; returns where
    the surfaces were taken from, {level: shapely geometry} (empty with none), for
    ipr_clear_under."""
    decks = defaultdict(list)
    for w in ways:
        if w.get("ipr") and w.get("level") is not None and len(w["pts"]) > 1:
            # (Square at its ends, out to IPR's outline: it reaches a few metres past where
            # the street comes back to the ground, and that strip was bare paving across
            # Poděbradská's carriageways.)
            decks[w["level"]].append(LineString(w["pts"]).buffer(w["w"] / 2 + 1.0, cap_style="square"))
    if not decks:
        return {}
    layers = {"roads": roads or {}, "areas": areas or {}}
    shape = lambda pairs: unary_union([Polygon(r[0], r[1:]).buffer(0) for g, k in pairs for r in layers[g].get(k, [])])  # noqa: E731
    rings = _rings_of
    kinds = None
    taken = defaultdict(list)
    for st in structures:
        if st.get("kind") != "bridge" or st["level"] not in decks:
            continue
        own = unary_union([Polygon(r[0], r[1:]).buffer(0) for r in st["polys"]])
        deck = own.intersection(unary_union(decks[st["level"]]))
        if deck.is_empty or deck.area < 1.0:
            continue
        if kinds is None:
            kinds = {"road": shape([("roads", k) for k in DECK_ROADS]), "pavement": shape([("roads", k) for k in DECK_PAVEMENTS]),
                     "ballast": shape(DECK_BALLAST), "grass": shape([("areas", k) for k in DECK_GRASS])}
        road = kinds["road"].intersection(deck)
        ballast = kinds["ballast"].intersection(deck).difference(road)
        pavement = kinds["pavement"].intersection(deck).difference(road)
        grass = kinds["grass"].intersection(deck).difference(unary_union([road, ballast, pavement]))
        # What's left of the deck's outline takes the surface it borders most: a strip along
        # Poděbradská's north edge, past its verge, had none, and showed the deck's plain
        # paving among the grass.
        got = {"road": road, "pavement": pavement, "ballast": ballast, "grass": grass}
        rest = own.difference(unary_union(list(got.values())))
        extra = defaultdict(list)
        for piece in getattr(rest, "geoms", [rest]):
            if piece.geom_type != "Polygon" or piece.area < 0.01:
                continue
            edge = piece.exterior.buffer(0.05)
            name = max(got, key=lambda k: edge.intersection(got[k]).area)
            if edge.intersection(got[name]).area > 0:
                extra[name].append(piece)
        for name, pieces in extra.items():
            got[name] = unary_union([got[name], *pieces])
        road, pavement, ballast, grass = got["road"], got["pavement"], got["ballast"], got["grass"]
        had = st.get("deckSurface") or {}
        st["deckSurface"] = {"road": had.get("road", []) + rings(road), "pavement": had.get("pavement", []) + rings(pavement)}
        for name, g in (("ballast", ballast), ("grass", grass)):
            if had.get(name) or not g.is_empty:
                st["deckSurface"][name] = had.get(name, []) + rings(g)
        taken[st["level"]].append(deck)
    return {lv: unary_union(gs) for lv, gs in taken.items()}


IPR_UNDER_KEEP = 0.5  # m past a street's or path's half width, and a track's own, kept under a deck
IPR_CLEAR_DROP = 1.0  # m: the ground this far under the deck is the hollow, cleared
IPR_CLEAR_SMOOTH = 0.8  # m: how far the cleared outline's edge may move to run straight


def ipr_clear_under(t, taken, deck_over=None):
    """The ground under the decks ipr_deck_surfaces surfaced (`taken`), in tile `t`, with
    the street's own surfaces taken off: its carriageways, pavements and track bed lay
    draped down the hollow under Poděbradská's deck, the bank of the Rokytka (December
    2026). The streets, paths and tracks that pass under the deck on the ground keep
    theirs. What is taken off is bare earth there (areas' `cover_dirt`). `deck_over(level,
    x, y)`: how high the deck stands over the ground there (NaN where unknown); only where
    that is IPR_CLEAR_DROP or more is the ground cleared: in the first metres under each end
    of Poděbradská's deck the ground is still at its height, and the earth there showed
    through the deck's road. Call it once the tile's streets have their levels and its
    trams their decks (`deckRails`)."""
    if deck_over is not None:
        low = []
        for level, g in (taken or {}).items():
            x0, y0, x1, y1 = g.bounds
            xs, ys = np.meshgrid(np.arange(math.floor(x0) + 0.5, x1, 1.0), np.arange(math.floor(y0) + 0.5, y1, 1.0))
            xs, ys = xs.ravel(), ys.ravel()
            inside = shapely.contains_xy(g, xs, ys)
            cells = [shapely.box(x - 0.5, y - 0.5, x + 0.5, y + 0.5) for x, y in zip(xs[inside], ys[inside])
                     if deck_over(level, x, y) >= IPR_CLEAR_DROP]
            if cells:
                # (Its edge straightened: the metre cells' steps showed as a ragged end to
                # the road at the deck's end.)
                low.append(unary_union(cells).simplify(IPR_CLEAR_SMOOTH).buffer(0).intersection(g))
        taken = unary_union(low) if low else Polygon()
    else:
        taken = unary_union(list((taken or {}).values())) if taken else Polygon()
    if taken.is_empty:
        return 0.0
    keep, deck_paths = [], []
    for e in t.get("drive", []) + t.get("walk", []):
        if len(e["pts"]) < 2 or e.get("bridge") or e.get("tunnel"):
            continue
        line = LineString(e["pts"])
        if not line.intersects(taken):
            continue
        half = float(e.get("width") or 2.0) / 2 + IPR_UNDER_KEEP
        stretches = e.get("levels") or [[0.0, e.get("level") or 0]]
        for k, (s, level) in enumerate(stretches):
            end = stretches[k + 1][0] if k + 1 < len(stretches) else line.length
            piece = shapely.ops.substring(line, s, end)
            if level:
                # A path follows the outer edge of the deck. The metre cells miss
                # part of its width, leaving a strip of mosaic down the riverbank.
                if level > 0 and e.get("hw") in ("path", "footway", "cycleway") and piece.intersects(taken):
                    deck_paths.append(piece.buffer(half, cap_style="flat"))
                continue
            if piece.length > 0 and piece.intersects(taken):
                # (Flat at its ends: a round end reached 5 m on under the deck where the
                # street's stretch on the ground meets it.)
                keep.append(piece.buffer(half, cap_style="flat"))
    raised = [LineString(r["pts"]) for r in t.get("deckRails") or [] if len(r["pts"]) > 1]
    for r in t.get("rails", []):
        if len(r["pts"]) < 2:
            continue
        line = LineString(r["pts"])
        if not line.intersects(taken):
            continue
        down = line.difference(unary_union([g.buffer(0.5) for g in raised])) if raised else line
        if not down.is_empty:
            keep.append(down.buffer(1.5 + IPR_UNDER_KEEP))
    kept = unary_union(keep)
    cut = taken.difference(kept) if keep else taken
    if cut.is_empty:
        return 0.0
    # Remove only the elevated runs. Keep other paths on the ground, including
    # crossings underneath, and let the existing bank cover show through.
    path_cut = unary_union(deck_paths).intersection(taken.buffer(3)).difference(kept) if deck_paths else Polygon()
    paths = t.get("roads", {}).get("path")
    if paths and not path_cut.is_empty:
        path = unary_union([Polygon(r[0], r[1:]).buffer(0) for r in paths])
        # Otherwise the tile's default asphalt shows through the gap. A strip
        # of grass also covers the margin between the path and the riverbank.
        if path.intersects(path_cut):
            t["roads"] = {**t["roads"], "path": _rings_of(path.difference(path_cut))}
            areas = t.get("areas", {})
            bank = path_cut.buffer(1.0, join_style="mitre")
            if t.get("box"):
                bank = bank.intersection(shapely.box(*t["box"]))
            cover = _rings_of(bank)
            t["areas"] = {**areas, "verge": [*areas.get("verge", []), *cover],
                          "no_trees": [*areas.get("no_trees", []), *cover]}
    removed = []
    for group, names in (("roads", DECK_ROADS + DECK_PAVEMENTS + ("trambed",)), ("areas", ("ballast",))):
        layer = t[group] = dict(t.get(group) or {})  # (a tile's layers may be shared with others)
        for name in names:
            if not layer.get(name):
                continue
            g = unary_union([Polygon(r[0], r[1:]).buffer(0) for r in layer[name]])
            gone = g.intersection(cut)
            if gone.area < 0.05:
                continue
            removed.append(gone)
            layer[name] = _rings_of(g.difference(cut))
    if not removed:
        return 0.0
    gone = unary_union(removed)
    t["areas"] = {**t.get("areas", {}), "cover_dirt": t.get("areas", {}).get("cover_dirt", []) + _rings_of(gone)}
    return float(gone.area)


def plaza_surfaces(levels, plazas, box):
    """Pave the recovered terrace, with a narrow planted margin. Inset the
    whole footprint before clipping, so no strips run across tile seams."""
    for p in plazas:
        if not p.shape.intersects(box):
            continue
        for st in levels:
            if st["level"] == p.level:
                surface = st.setdefault("deckSurface", {"road": [], "pavement": []})
                paved = p.shape.buffer(-2)
                surface["pavement"].extend(_rings_of(paved.intersection(box)))
                surface.setdefault("grass", []).extend(_rings_of(p.shape.difference(paved).intersection(box)))


def _rings_of(g):
    """A shapely (multi)polygon as a tile's polygons: [[outer, *holes], …], rounded to cm."""
    out = []
    for p in getattr(g, "geoms", [g]):
        if p.geom_type == "Polygon" and p.area > 0.05:
            out.append([[[round(x, 2), round(y, 2)] for x, y in r.coords[:-1]] for r in (p.exterior, *p.interiors)])
    return out


def _along(line, others, half, cos=0.87):
    """The metres of `others` within `half` of `line` that run along it (within 30°), not
    across it: the tracks of Na Slupi under Sekaninova's deck cross it."""
    zone, got = line.buffer(half), 0.0
    for o in others:
        part = o.intersection(zone)
        for g in getattr(part, "geoms", [part]):
            c = shapely.get_coordinates(g)
            for (x0, y0), (x1, y1) in zip(c[:-1], c[1:]):
                seg = math.hypot(x1 - x0, y1 - y0)
                if seg < 1e-6:
                    continue
                # (Against the line's own direction where it's nearest, a metre at a time: a
                # track running on past the line's end is still along it.)
                ux, uy = (x1 - x0) / seg, (y1 - y0) / seg
                for f in np.arange(0.5, seg, 1.0):
                    s = line.project(Point(x0 + ux * f, y0 + uy * f))
                    p, q = line.interpolate(max(0.0, min(s, line.length - 1.0))), line.interpolate(max(1.0, min(s + 1.0, line.length)))
                    d = math.hypot(q.x - p.x, q.y - p.y)
                    if d > 1e-6 and abs(ux * (q.x - p.x) + uy * (q.y - p.y)) / d >= cos:
                        got += min(1.0, seg - f + 0.5)
    return got


FOOT_CUT_LONGEST = 40.0  # m: a footway's underpass longer than this under tram tracks is a subway
TRAM_DECK = 3.5  # m: the width of the deck a tram track gets over a footway's cutting


def _tram_cuttings(ways, rails, ground, serial):
    """A footway's or a cycleway's short underpass through a tram embankment that the
    terrain model shows open (the footway under the tracks by Mezi Vodami: the scan has its
    floor 6 m under the tracks, and the embankment cut through, the tracks in the air): on
    the ground, in its cutting, as cuttings() does a street's, and each track over it on a
    short deck of its own (`cut`, hw "tram"), from where the ground is back at the track's
    height on one side to the other. A subway under a street with trams in it stays: the
    terrain model has the street over it, no dip. Returns the ids of the underpasses on the
    ground and the decks."""
    merged = shapely.ops.linemerge(rails)
    chains = [g for g in getattr(merged, "geoms", [merged]) if not g.is_empty and g.geom_type == "LineString"]
    if not chains:
        return set(), []
    tree = STRtree(chains)
    dropped, out = set(), []
    for w in ways:
        if w["kind"] != "tunnel" or len(w["pts"]) < 2 or w["hw"] not in ON_FOOT | {"cycleway", "bridleway"}:
            continue
        line = LineString(w["pts"])
        if line.length > FOOT_CUT_LONGEST:
            continue
        found = []
        for k in tree.query(line, predicate="intersects"):
            chain = chains[k]
            for at in shapely.get_parts(chain.intersection(line)):
                at = at if at.geom_type == "Point" else at.centroid
                if min(line.project(at), line.length - line.project(at)) < w["w"] / 2:
                    continue  # (meeting it at a portal, not crossing under it)
                sc = chain.project(at)
                if sc < CUT_LOOK or chain.length - sc < CUT_LOOK:
                    continue
                sides = _cut_sides(chain, sc, ground, measured=True)
                if sides is None:
                    continue
                (h0, d0, low0), (h1, d1, low1) = sides
                span = shapely.ops.substring(chain, sc - d0, sc + d1)
                # Its ends at the track's height on past them, in the terrain model (the
                # scan's, here; the survey's streets and walls round the underpass had the
                # track 1.2 m over it south of the footway, and the deck took that).
                past = np.arange(0.0, CUT_END - 1.0, 1.0)
                ends_h = []
                for at_s in (sc - d0 - past, sc + d1 + past):
                    q = shapely.get_coordinates(shapely.line_interpolate_point(chain, np.clip(at_s, 0, chain.length)))
                    ends_h.append(round(float(np.nanmedian(ground(q[:, 0], q[:, 1]))), 2))
                print(f"    cutting: {w['hw']} way {w['id']} under a tram track at ({at.x:.0f}, {at.y:.0f}): "
                      f"{min(h0, h1) - min(low0, low1):.1f} m down, {d0 + d1:.0f} m across, sides {h0:.1f}/{h1:.1f}")
                pts = [[round(v, 2) for v in p] for p in shapely.get_coordinates(span)]
                ends = [i in (0, len(pts) - 1) for i in range(len(pts))]
                found.append({"id": next(serial), "kind": "bridge", "layer": 1, "mapped_layer": None, "cut": True,
                              "hw": "tram", "w": TRAM_DECK, "pts": pts, "nodes": [next(serial) for _ in pts],
                              "grade": ends, "on_ground": ends.copy(), "ends_h": ends_h})
        if found:
            dropped.add(w["id"])
            out += found
    return dropped, out


RUN_ON = 0.87  # cos of the sharpest turn a street carries on through at a junction (about 30°)


def _node_key(p):
    return (round(p[0], 2), round(p[1], 2))


def _run_on(k, lines, ends, reach):
    """Street edge k carried on through the junctions at its ends, at each the straightest
    edge on (turning less than RUN_ON), out to `reach` m past it each way or until none
    goes on. linemerge stops at every junction: 5. května's southbound carriageway ends
    17 m past Kongresová's cutting, where a slip road leaves it, so it was judged too
    short to cross it and was laid down in the cutting beside the other carriageway's
    bridge (December 2026)."""
    coords, used = list(lines[k].coords), {k}
    for at_start in (False, True):
        got = 0.0
        while got < reach:
            p, q = (coords[0], coords[1]) if at_start else (coords[-1], coords[-2])
            out = (p[0] - q[0], p[1] - q[1])
            best = None
            for o in ends.get(_node_key(p), ()):
                if o in used:
                    continue
                c = list(lines[o].coords)
                if _node_key(c[0]) != _node_key(p):
                    c = c[::-1]
                v = (c[1][0] - c[0][0], c[1][1] - c[0][1])
                norm = math.hypot(*out) * math.hypot(*v)
                cos = (out[0] * v[0] + out[1] * v[1]) / norm if norm > 0 else -1.0
                if cos > RUN_ON and (best is None or cos > best[0]):
                    best = (cos, o, c)
            if best is None:
                break
            _, o, c = best
            used.add(o)
            coords = c[::-1][:-1] + coords if at_start else coords + c[1:]
            got += lines[o].length
    return LineString(coords)


def companion_profile(way, ground):
    """The measured span reaches both approaches, which supply its end heights."""
    pts = np.asarray(way["pts"], dtype=float)
    s = np.r_[0.0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    return s, np.interp(s, s[[0, -1]], ground(*pts[[0, -1]].T))


def drop_shallow(ways, net, profiles, ground, shallow=None):
    """Without the tunnels that never go under the ground: a short way tagged as a tunnel
    (an underpass, say) has both ends on the ground, so it dips only a metre or so. As a
    level it would sit at the street's own height and swallow whoever walked past it.
    A tunnel is judged with the ways joined to it, so a real tunnel's ends stay.
    `shallow`: the ids of the tunnel ways to leave on the ground, decided by another
    build (a trial's ground mustn't add or take away a tunnel: council #16), or None to
    judge them here."""
    if shallow is not None:
        keep = [w["kind"] != "tunnel" or w["id"] not in shallow for w in ways]
        if not all(keep):
            print(f"  {len(keep) - sum(keep)} tunnel ways left on the ground, as the given build decided")
        return [w for w, k in zip(ways, keep) if k], [p for p, k in zip(profiles, keep) if k]
    depth = ground(net.xy[:, 0], net.xy[:, 1]) - net.h
    comp = components(net)
    deepest = defaultdict(float)
    for i, c in enumerate(comp):
        if net.kind[i] == "tunnel" and not np.isnan(depth[i]):
            deepest[c] = max(deepest[c], float(depth[i]))
    keep = [w["kind"] != "tunnel" or deepest[comp[net.key[("n", w["nodes"][0])]]] >= SHALLOW for w in ways]
    if not all(keep):
        print(f"  {len(keep) - sum(keep)} tunnel ways never go {SHALLOW} m under the ground: left on it")
    return [w for w, k in zip(ways, keep) if k], [p for p, k in zip(profiles, keep) if k]


def portal(ground, x, y):
    """The height of a tunnel's portal: the lowest ground round it, which is the road
    cut into the slope (the terrain model rises up the face above the portal)."""
    a = np.linspace(0, 2 * np.pi, 12, endpoint=False)
    xs = np.concatenate([[x], x + 5 * np.cos(a), x + 10 * np.cos(a)])
    ys = np.concatenate([[y], y + 5 * np.sin(a), y + 10 * np.sin(a)])
    try:
        return float(np.nanmin(ground(xs, ys, dry=True)))  # (not the water's level, where there's a river beside it)
    except TypeError:
        return float(np.nanmin(ground(xs, ys)))


def floor_reach(w, end, h, ground):
    """How far a tunnel reaches out of end `end` onto a listed floor, its floor at `h`
    there: FLOOR_PORTAL, or less where the floor climbs away from it (FLOOR_LEVEL)."""
    pts = w["pts"] if end == 0 else w["pts"][::-1]
    a, b = np.asarray(pts[0], float), np.asarray(pts[1], float)
    u = (a - b) / (np.linalg.norm(a - b) or 1)
    ds = np.arange(0.5, FLOOR_PORTAL + 0.25, 0.5)
    on = a[None, :] + u[None, :] * ds[:, None]
    try:
        hs = ground(on[:, 0], on[:, 1], low=True)
    except TypeError:
        hs = ground(on[:, 0], on[:, 1])
    off = np.nonzero(~(np.abs(hs - h) <= FLOOR_LEVEL))[0]
    return FLOOR_PORTAL if not len(off) else max(FACE_PAST, float(ds[off[0]]) - 0.5)


def floor_portal(ground, x, y):
    """The height of a tunnel's portal on a listed floor (terrain_floors.json): the floor's,
    the lowest corner in the cells round it. A floor narrower than a cell (Žižkovský
    tunel's ramp to Tachovské náměstí) has few lattice points, and portal's ground read
    the plain ground's corners round them, the slope over the walls: the tunnel came out
    6 m over its floor."""
    a = np.linspace(0, 2 * np.pi, 8, endpoint=False)
    xs = np.concatenate([[x], x + 2 * np.cos(a)])
    ys = np.concatenate([[y], y + 2 * np.sin(a)])
    try:
        return float(np.nanmin(ground(xs, ys, low=True)))
    except TypeError:
        return portal(ground, x, y)


STEP = 1.0  # m: a rise of this much within 2 m, somewhere in ABUTMENT on from a bridge's end, is the wall of the street it comes off
ABUTMENT = 8.0
# A car street's bridge drawn short of an abutment the terrain model has as a ramp (abutment, `ramp`).
RAMP_REACH = 24.0  # m on from the bridge's end that the ramp is looked for
RAMP_SPAN, RAMP_RISE = 10.0, 2.5  # the ground rising this much within this many metres is no street (25 %)
RAMP_TOP = 0.08  # the grade under which the ground past the ramp is the street again
RAMP_DECK = 1.5  # m: IPR's deck at the bridge's end is within this of the ramp's top


def abutment_ramp(ground, at, d, here, deck):
    """abutment's answer where the wall a car street's bridge comes off is a ramp in the
    ground and not a step, or None. Where no wall is surveyed, the terrain model's points 10 m
    apart make one a ramp of 10 to 15 m, which the 2 m of a step don't see: Spojovací's
    flyover over Čuprova (50.1042, 14.4817) is drawn 15 m short of its south abutment, the
    ground on along the street climbs from 199.2 m to 205.4 m in 14 m and is level from
    there, and the southbound deck ran down 6 m to its last node over its last 60 m (the
    northbound one's end had a step, and stayed up). The ground rising RAMP_RISE within
    RAMP_SPAN, somewhere in RAMP_REACH: the street's height is where it stops climbing.
    Only where IPR's deck over the bridge's end is at that height (`here` is then the
    ground under the deck): a small bridge on a street that climbs 30 % out of a stream's
    valley has the same ground, and five of them stood 2 to 7 m over their streets."""
    far = np.arange(0.0, RAMP_REACH + RAMP_SPAN + 0.01, 1.0)
    on = np.asarray(at)[None, :] + d[None, :] * far[:, None]
    hs = np.asarray(ground(on[:, 0], on[:, 1]), float)
    hs[0] = here
    if np.isnan(hs).any():
        return None
    span = int(RAMP_SPAN)
    rise = hs[span:] - hs[:-span]
    steep = np.nonzero((rise >= RAMP_RISE) & (far[:-span] <= RAMP_REACH - RAMP_SPAN))[0]
    if not len(steep):
        return None
    # (From the ramp's steepest metres on, the first two metres no steeper than a street.)
    k = int(steep[np.argmax(rise[steep])]) + span // 2
    while k + 2 < len(hs) and hs[k + 2] - hs[k] > RAMP_TOP * 2:
        k += 1
    if k + 2 >= len(hs) or hs[k] - here < RAMP_RISE or not deck(float(hs[k])):
        return None
    return float(hs[k]), float(far[k])


def abutment(ground, at, ahead, here, ramp=None):
    """The height of a bridge's end and how far on the street it comes off begins: the
    ground there and 0, unless the map draws the bridge from a little past the edge of
    the wall it leaves (a quay, a retaining wall, which are steps in the ground since
    dtm_heights.py): then the street's height, on along the way (`ahead`) within
    ABUTMENT, and the distance to the wall's edge. `ramp`: a car street's, where that
    wall is a ramp in the ground (abutment_ramp), whether IPR's deck over the bridge's
    end is at a height, or None."""
    d = np.asarray(ahead, float) / (np.hypot(*ahead) or 1)
    far = np.linspace(0, ABUTMENT, 9)
    on = np.asarray(at)[None, :] + d[None, :] * far[:, None]
    hs = ground(on[:, 0], on[:, 1])
    hs[0] = here
    if np.isnan(hs).any():
        return here, 0.0
    # A step, not a slope: the rise comes within 2 m (the lattice is 4 m: a step in it is
    # a ramp across one cell at most).
    rise = hs[2:] - hs[:-2]
    if rise.max() <= STEP:
        return (abutment_ramp(ground, at, d, here, ramp) if ramp else None) or (here, 0.0)
    # (The terrain's ramp may run on past the step: the street's height is the highest
    # out to half as far again.)
    beyond = np.linspace(ABUTMENT, 1.5 * ABUTMENT, 5)
    more = np.asarray(at)[None, :] + d[None, :] * beyond[:, None]
    profile = np.r_[hs, ground(more[:, 0], more[:, 1])]
    height = float(np.nanmax(profile))
    # Out to where the ground comes within STEP of it, not just past the steepest rise:
    # the D0's north-east end at Řepy comes off its bridge 6 m over a slope that reaches
    # its height 9 m on, and the steepest 2 m were the first, so the street dipped 3 m
    # into the slope 3 to 7 m past the deck's end.
    up = np.nonzero(profile >= height - STEP)[0]
    reach = float(np.r_[far, beyond][up[0]]) if len(up) else 1.5 * ABUTMENT
    return height, max(float(far[int(np.argmax(rise)) + 2]), reach)


def ipr_ends(w, decks, ground, at_ends, streets=None):
    """A short bridge way's two ends on IPR's deck, [(height, how far on the street
    the ground comes to it)] for its first and last end, or None: where IPR has no deck
    along most of it, none within IPR_END of an end, one as steep as the map's ends, one
    the street reaches within IPR_END of neither end and neither end is on already (it's
    to say which end is wrong, not overrule both), no ground within PAD_MAX on along the
    street within MEET of it, or
    a car street on the ground (`streets`: (STRtree, lines)) across the ground that
    would come up. That's a bridge the map draws too short, its ends on the street it
    crosses (Jižní spojka over Ryšavého): raising the ground walls that street off."""
    line = LineString(w["pts"])
    lo, hi = min(at_ends), max(at_ends)
    s = np.arange(0, line.length + 0.01, 1.0)
    z = np.array([deck_at(decks, p.x, p.y, hi, below=hi - lo + 3.0) for p in (line.interpolate(d) for d in s)])
    if np.isnan(z).mean() > 0.4:
        return None
    out, agree = [], False
    for end, (a, b) in ((0, (w["pts"][1], w["pts"][0])), (-1, (w["pts"][-2], w["pts"][-1]))):
        near = (z if end == 0 else z[::-1])[s <= IPR_END]
        near = near[~np.isnan(near)]
        if not len(near):
            return None
        h = float(near[0])
        d = np.subtract(b, a) / (math.dist(a, b) or 1)
        far = np.arange(0, PAD_MAX + 0.01, 1.0)
        on = np.asarray(b)[None, :] + d[None, :] * far[:, None]
        # (Where the street first comes within half of MEET of the deck, or nearest it: the
        # end at the street's height there, so the ground brought to it meets the street.)
        g = ground(on[:, 0], on[:, 1])
        off = np.where(np.isnan(g), np.inf, np.abs(g - h))
        close = np.nonzero(off <= MEET / 2)[0]
        k = int(close[0]) if len(close) else int(np.argmin(off))
        # (An end the street already meets on IPR's deck, as one the abutment rule lifted
        # onto the street past its wall, says the same: the other end is the wrong one.)
        agree = agree or far[k] <= IPR_END or abs(at_ends[end] - h) <= MEET
        if off[k] > MEET or (k and streets and crossed(LineString([b, on[k]]).buffer(w["w"] / 2 + 1.0, cap_style="flat"), d, streets)):
            return None
        out.append((float(g[k]), float(far[k]) + 0.5 if k else 0.0))
    if not agree or abs(out[0][0] - out[1][0]) > STEEP * max(line.length, 1):
        return None
    return out


def crossed(pad, d, streets):
    """Whether a street in `streets` ((STRtree, lines)) crosses `pad`, more than 30°
    off its direction `d` (not the street it lies on, running on from the bridge)."""
    tree, lines = streets
    for k in tree.query(pad, predicate="intersects"):
        for part in shapely.get_parts(lines[k].intersection(pad)):
            if part.geom_type == "LineString" and part.length >= 1:
                (x0, y0), (x1, y1) = part.coords[0], part.coords[-1]
                if abs((x1 - x0) * d[0] + (y1 - y0) * d[1]) < math.cos(math.pi / 6) * math.hypot(x1 - x0, y1 - y0):
                    return True
    return False


def components(net):
    comp = [-1] * len(net.adj)
    for s in range(len(net.adj)):
        if comp[s] >= 0:
            continue
        stack = [s]
        comp[s] = s
        while stack:
            i = stack.pop()
            for j, _ in net.adj[i]:
                if comp[j] < 0:
                    comp[j] = s
                    stack.append(j)
    return comp


def paths_profiles(net):
    out = []
    for path in net.paths:
        xy = net.xy[path]
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
        out.append((s, net.h[path].copy()))
    return out


def clear_crossings(ways, net, profiles, fixed, base):
    """Where two ways on different OSM layers cross closer than CLEAR in height, fix
    the one that should give way (the upper bridge up, the lower tunnel down) at the
    crossing. Returns the points it moved."""
    lines = [LineString(w["pts"]) for w in ways]
    tree = STRtree(lines)
    moved = set()
    for a, b in zip(*tree.query(lines, predicate="crosses")):
        if a >= b or ways[a]["layer"] == ways[b]["layer"] or set(ways[a]["nodes"]) & set(ways[b]["nodes"]):
            continue
        hit = lines[a].intersection(lines[b])
        for p in getattr(hit, "geoms", [hit]):
            if p.geom_type != "Point":
                continue
            ha = np.interp(lines[a].project(p), *profiles[a])
            hb = np.interp(lines[b].project(p), *profiles[b])
            up, lo = (a, b) if ways[a]["layer"] > ways[b]["layer"] else (b, a)
            hu, hl = (ha, hb) if up == a else (hb, ha)
            if hu - hl >= CLEAR:
                continue
            # A tunnel goes down under whatever crosses it (a bridge over an underpass is
            # the street at the ground's level: lifting it puts a hump in the junction);
            # between two bridges the upper one goes up.
            who, h = (lo, hu - CLEAR) if ways[lo]["kind"] == "tunnel" else (up, hl + CLEAR)
            path = net.paths[who]
            i = path[int(np.argmin(np.hypot(*(net.xy[path] - [p.x, p.y]).T)))]
            if i not in base:
                fixed[i] = h
                moved.add(i)
    return moved


def height_along(line, profile, xs, ys):
    """Heights of points taken straight across to a way (its profile at the nearest
    point on it)."""
    s = shapely.line_locate_point(line, shapely.points(xs, ys))
    return np.interp(s, *profile)


# ---- Pieces and levels ----------------------------------------------------------------

class Piece:
    """One bridge or tunnel as the game gets it: its outline and a height anywhere
    in or near it."""

    def __init__(self, kind, shape, height, members=(), mapped_layer=None, nodes=()):
        self.kind, self.shape, self.height = kind, shape, height
        self.members = list(members)
        self.level = 0
        self.plaza_lanes = None  # for a raised plaza, the service lanes under it
        self.mapped_layer = mapped_layer
        self.nodes = frozenset(nodes)
        # A way too steep for the lattice (stairs): its own profile, {w, pts: [[x, y, h]]}
        # (see ramps), kept out of the level's lattice.
        self.ramp = None
        # A railway bridge's stretches of track along it (LineStrings): the rails there
        # are on its level (OnLevels.rails).
        self.tracks = []


def pieces(ways, profiles, outlines, ground, decks, road_tree, floors=(), faces=(), tracks=None, trams=None, tops=None, track_scan=None, bores=(), deck_tracks=None):
    """The pieces: every way on its own (its width wide), and every man_made=bridge
    outline (`outlines`), at the height of the ways on it or, with none, from its ends.
    Returns pieces and groups (lists of pieces that must share a level: an outline and
    the ways on it). `floors`: the streets' floors at underpasses' mouths
    (terrain_floors.json), where a tunnel reaches only FLOOR_PORTAL out of its end;
    `faces`: the walls across the tunnels' mouths (dtm_heights.FACE_RISE), as lines, where
    a tunnel coming out under one starts FACE_PAST in front of it; `tops`: the walls'
    terraces, (polygons, STRtree), that an outline's end is carried on to (to_wall). `bores`: the railway's
    tunnels, as their ways' lines: the ground over one isn't a deck's embankment (a tunnel
    carried out along its track, rail_tunnels.extend, has the open track's line in it, and
    the bridge 5 m out of Libeň's north mouth read the hill over the bore, 0.6 m up)."""
    out = []
    lines = [LineString(w["pts"]) for w in ways]
    bore = shapely.union_all([b.buffer(BORE_OVER) for b in bores]) if len(bores) else None
    every_floor = shapely.union_all(list(floors)) if floors else None
    on_floor = every_floor.buffer(1.0) if every_floor is not None else None

    def portal_reach(w, prof, end, half):
        """How far the outline reaches out of end `end`, and what to cut it back to there
        (a polygon to take away, or None)."""
        if not w["grade"][end]:
            return 0, None
        if on_floor is not None and on_floor.contains(shapely.Point(w["pts"][end])):
            return floor_reach(w, end, float(prof[1][end]), ground), None
        hit = face_hit(w, end, faces)
        if hit is not None:
            # To FACE_PAST in front of the face, along it: the way meets the face at an
            # angle, and a square end FACE_PAST out along the way stopped short of it on
            # one side (1.7 m at Žižkovský tunel's north portal, with the sky in the gap).
            s, face = hit
            return FACE_PAST - s + half, _past_face(w, end, face, FACE_PAST, half, reach=max(s, 0.0) + 2 * half)
        return open_reach(w, end, float(prof[1][end]), PORTAL, ground, prof), None

    for w, line, prof in zip(ways, lines, profiles):
        half = w["w"] / 2 + (TUNNEL_WALKWAY if w["kind"] == "tunnel" and not own_width(w) else 0)
        cuts = []
        if w["kind"] == "tunnel":
            def by(end, w=w, prof=prof, half=half):
                r, cut = portal_reach(w, prof, end, half)
                if cut is not None and not cut.is_empty:
                    cuts.append(cut)
                return r
            drawn = reach(w, by)
            if w.get("underpass") and drawn.length > line.length:
                # The landing is now outside the mapped mouth. Start the
                # descent there, otherwise the level approach runs into the
                # lintel before the floor starts dropping under the road.
                s, h = prof
                stations = drawn.project(line.interpolate(s))
                stations[0], stations[-1] = 0, drawn.length
                line, prof = drawn, (stations, h)
        else:
            drawn = line
        # A tunnel has a walkway either side of the road; a bridge's pavements are
        # mostly mapped (or its man_made=bridge outline has them).
        shape = drawn.buffer(half, cap_style="flat", join_style="round")
        for cut in cuts:
            shape = shape.difference(cut)
        out.append(Piece(w["kind"], shape, (lambda xs, ys, line=line, prof=prof: height_along(line, prof, xs, ys)),
                         [w["id"]], w.get("mapped_layer"), w["nodes"]))
    groups = [[p] for p in out]
    # A surveyed companion already has its own span and profile. It cannot supply
    # the height of a separate mapped outline or borrow another way's profile.
    bridges = [k for k, w in enumerate(ways) if w["kind"] == "bridge" and not w.get("survey_sources")]
    tree = STRtree([out[k].shape for k in bridges]) if bridges else None
    group_of = {id(p): g for g in groups for p in g}

    def join(g, old):
        if old is not g:
            g.extend(old)
            for p in old:
                group_of[id(p)] = g
            old.clear()

    # The map cuts a bridge's ways into scraps a few metres long at its ends (a turning
    # lane, the last of a pavement), each tied to the ground under its own ends, which may
    # be the quay below. A scrap lying on a much longer way of the same layer is part of
    # that bridge: its height, and its level.
    for k in sorted(bridges, key=lambda k: -lines[k].length):
        if lines[k].length >= SCRAP:
            continue
        m = lines[k].interpolate(0.5, normalized=True)
        hosts = [j for j in (bridges[i] for i in tree.query(m, predicate="intersects"))
                 if j != k and lines[j].length >= 4 * lines[k].length and ways[j]["layer"] == ways[k]["layer"]]
        if hosts:
            j = max(hosts, key=lambda j: lines[j].length)
            out[k].height = out[j].height
            join(group_of[id(out[j])], group_of[id(out[k])])
            ways[k]["scrap"] = True
    ramps(ways, lines, profiles, out)

    kept = [poly for poly in outlines if poly.area >= 30]
    kept_tree = STRtree(kept) if kept else None

    def elsewhere(pts, poly):
        """Which of `pts` lie on a bridge outline other than `poly` (track_ends)."""
        hit = np.zeros(len(pts), bool)
        for k in kept_tree.query(shapely.multipoints(pts).envelope, predicate="intersects"):
            if kept[k] is not poly:
                hit |= shapely.contains_xy(kept[k], pts[:, 0], pts[:, 1])
        if bore is not None:
            hit |= shapely.contains_xy(bore, pts[:, 0], pts[:, 1])
        return hit

    for poly in outlines:
        if poly.area < 30:
            continue
        on = []
        if tree is not None:
            hits = [bridges[k] for k in tree.query(poly, predicate="intersects")]
            # The ways on this bridge: those at the height of the one that covers most of
            # it (not a flyover crossing it higher up, or a street passing under). Most of
            # it by area, not length: on Barrandovský most a cycleway runs the whole
            # outline and down a ramp off it, longer than any of the carriageways.
            share = {k: lines[k].intersection(poly).length for k in hits}
            if share and max(share.values()) > 5:
                ref = max(share, key=lambda k: share[k] * ways[k]["w"])
                c = lines[ref].intersection(poly).interpolate(0.5, normalized=True)
                href = out[ref].height(np.array([c.x]), np.array([c.y]))[0]
                later = []  # ways off href only because the deck climbs (see below)
                for k in hits:
                    inside = lines[k].intersection(poly)
                    if inside.length < 1:
                        continue
                    m = inside.interpolate(0.5, normalized=True)
                    distinct = (ways[k].get("mapped_layer") is not None and ways[ref].get("mapped_layer") is not None
                                and ways[k]["mapped_layer"] != ways[ref]["mapped_layer"]
                                and not set(ways[k]["nodes"]) & set(ways[ref]["nodes"]))
                    if distinct:
                        continue
                    if abs(out[k].height(np.array([m.x]), np.array([m.y]))[0] - href) >= SAME:
                        if not out[k].ramp and OUTLINE_ALONG:
                            later.append((k, inside))
                        continue
                    # (Stairs are on the bridge only if they stay at its height from end to end.)
                    if out[k].ramp:
                        q = [inside.interpolate(f, normalized=True) for f in (0.05, 0.95)]
                        if np.abs(out[k].height(np.array([p.x for p in q]), np.array([p.y for p in q])) - href).max() >= STAIRS_SAME:
                            continue
                    on.append(k)
                # A long outline's deck climbs: a way far along it from the reference way is
                # on it if, wherever it runs beside the deck's ways (or on into one), it is at
                # their height there, not at the reference way's middle. Wilsonova's viaduct
                # falls 10 m from Hlavní nádraží to Bulhar: its carriageways at Bulhar were
                # left out, and the outline was a blank slab a level of its own over them, with
                # the trams passing under it laid on it (players' report of 16 November 2026).
                # A flyover crossing the deck, a street under it, or a ramp down beside it
                # (Barrandovský most's cycleway) is off by more than SAME somewhere beside it.
                # A slip road leaving the deck at its height joins, and the outline follows it
                # down where it is the nearest way (Barrandovský most's links: the outline over
                # a street 688 m² → 416 m² in a window, 18 November 2026).
                def beside_deck(k, inside):
                    # A descending branch entirely inside the outline can
                    # diverge from its neighbour by a storey before the mouth.
                    # Keep the outline on the connected road all the way down.
                    if (ways[k].get("portal_approach") and poly.covers(lines[k])
                            and any(set(ways[k]["nodes"]) & set(ways[j]["nodes"]) for j in on)):
                        return True
                    near = False
                    for f in np.linspace(0, 1, max(2, int(inside.length / 5) + 1)):
                        p = inside.interpolate(f, normalized=True)
                        best = min(((lines[j].distance(p), j) for j in on if not out[j].ramp), default=None)
                        if best is None or best[0] > DECK_BESIDE:
                            continue
                        q = lines[best[1]].interpolate(lines[best[1]].project(p))
                        if abs(out[k].height(np.array([p.x]), np.array([p.y]))[0]
                               - out[best[1]].height(np.array([q.x]), np.array([q.y]))[0]) >= SAME:
                            return False
                        near = True
                    return near

                grown = True
                while grown and later:
                    grown = False
                    for item in list(later):
                        if beside_deck(*item):
                            on.append(item[0])
                            later.remove(item)
                            grown = True
                            print(f"    outline along: {ways[item[0]]['hw']} way {ways[item[0]]['id']} on the deck of "
                                  f"{ways[ref].get('name') or ways[ref]['hw']} ({ways[ref]['id']}), "
                                  f"{abs(out[item[0]].height(np.array([item[1].centroid.x]), np.array([item[1].centroid.y]))[0] - href):.1f} m off its height")
        # A railway viaduct: its deck is at the track's height, from the embankments at
        # its ends. A way under it whose stretch lies within the outline in plan (a
        # footbridge over the stream under the Semmering's lower viaduct in Hlubočepy) is
        # not its deck, and stays a bridge of its own: taken for the deck, it put the
        # viaduct at the valley's floor, 22 m under the track at either end. One that runs
        # along the track the outline's length is on the deck, whatever its own profile
        # says (the footway on Branický most, at its ends' height 5 m over the Vltava, put
        # the railway bridge there): it stays with the outline, which is at the track's height.
        axis, c = _deck_axis(poly, deck_tracks)  # (`deck_tracks`: the tracks OSM tags as on a bridge)
        on_track = []
        is_rail = track_ends(poly, axis, c, ground, tracks, on_track) is not None
        rail = own_profile(poly, ground, decks, road_tree, tracks, elsewhere=elsewhere, scan=track_scan, deck_tracks=deck_tracks) if is_rail and on else None
        off = []
        if rail is not None:
            span = _span_along(poly, axis)

            def at_track(k):
                m = lines[k].intersection(poly).interpolate(0.5, normalized=True)
                x, y = np.array([m.x]), np.array([m.y])
                return abs(out[k].height(x, y)[0] - rail(x, y)[0]) < SAME

            def along_track(k):
                inside = lines[k].intersection(poly)
                run = sum(abs((g.coords[-1][0] - g.coords[0][0]) * axis[0] + (g.coords[-1][1] - g.coords[0][1]) * axis[1])
                          for g in getattr(inside, "geoms", [inside]) if g.geom_type == "LineString" and len(g.coords) > 1)
                return run >= TRACK_SPAN * span
            off = [k for k in on if not at_track(k)]
            under = [k for k in off if not along_track(k)]
            if under:
                print(f"    railway bridge: {', '.join(str(ways[k]['id']) for k in under)} off the track's height, not its deck")
                on = [k for k in on if k not in under]
            off = [k for k in off if k not in under]
            if off:
                print(f"    railway bridge: {', '.join(str(ways[k]['id']) for k in off)} along its track, on its deck at the track's height")
        if on:
            # (Its height from the ways that are its deck, not from stairs down off it.)
            deck = [k for k in on if not out[k].ramp] or on
            ls = [lines[k] for k in deck]
            hs = [out[k].height for k in deck]

            def height(xs, ys, ls=ls, hs=hs):
                pts = shapely.points(xs, ys)
                d = np.array([shapely.distance(line, pts) for line in ls])
                h = np.array([f(xs, ys) for f in hs])
                return h[np.argmin(d, axis=0), np.arange(len(xs))]
            if off:
                height = rail
            declared = {ways[k]["mapped_layer"] for k in on if ways[k].get("mapped_layer") is not None}
            piece = Piece("bridge", poly, height, mapped_layer=next(iter(declared)) if len(declared) == 1 else None)
            piece.tracks = on_track if is_rail else []
            out.append(piece)
            # One group: the outline and every way on it.
            g = [piece]
            for k in on:
                join(g, group_of[id(out[k])])
            groups.append(g)
            for p in g:
                group_of[id(p)] = g
        elif is_rail and (split := track_decks(poly, on_track, decks)):
            print(f"    railway bridge: one outline, tracks at {', '.join(f'{h(*np.array(sub.representative_point().coords).T)[0]:.1f}' for sub, _, h in split)} m on IPR's decks")
            for sub, parts, h in split:
                piece = Piece("bridge", sub, h)
                piece.tracks = parts
                out.append(piece)
                groups.append([piece])
                group_of[id(piece)] = groups[-1]
        else:
            height = own_profile(poly, ground, decks, road_tree, tracks, trams, elsewhere, track_scan, deck_tracks)
            if not is_rail:  # (a railway's deck is carried on along its tracks instead: own_profile, track_ends)
                poly = to_wall(poly, height, ground, axis, tops, track_scan)
            piece = Piece("bridge", poly, height)
            piece.tracks = on_track if is_rail else []
            out.append(piece)
            groups.append([piece])
            group_of[id(piece)] = groups[-1]
    return out, [g for g in groups if g]


RAMP = 0.2  # a bridge way this steep from end to end is stairs, whatever the map calls it
FLIGHT = 1.5  # m: and climbs at least this much
LANDING = 8.0  # m: a bridge way shorter than this that runs on from stairs is their landing


def stairs(ways, profiles):
    """Which bridge ways are stairs (their indices): those the map tags so, those as steep
    from end to end whatever it calls them, and the landings between flights (a short way
    running on from stairs)."""
    at_node = defaultdict(list)
    for k, w in enumerate(ways):
        if w["kind"] == "bridge":
            at_node[w["nodes"][0]].append(k)
            at_node[w["nodes"][-1]].append(k)
    steep = []
    for k, (w, (s, h)) in enumerate(zip(ways, profiles)):
        if w["kind"] != "bridge" or len(s) < 2 or np.isnan(h).any():
            continue
        # (A real flight: a scrap a metre long at a bridge's end, half a metre off the
        # ground it's tied to, is steep too, and is nothing.)
        if w["hw"] == "steps" or (abs(h[-1] - h[0]) > RAMP * max(s[-1], 1.0) and abs(h[-1] - h[0]) >= FLIGHT):
            steep.append(k)
    is_steep = set(steep)
    for k, (w, (s, h)) in enumerate(zip(ways, profiles)):
        if (w["kind"] == "bridge" and k not in is_steep and len(s) >= 2 and s[-1] < LANDING and not np.isnan(h).any()
                and any(j in is_steep for end in (0, -1) for j in at_node[w["nodes"][end]])):
            steep.append(k)
    return steep


def ramps(ways, lines, profiles, out):
    """Stairs on a bridge (and ways as steep, and their landings) get their own profile (Piece.ramp)
    and stay out of their level's lattice. The lattice has a point every 4 m and one
    height per point: stairs folded back beside the deck they come down from put their
    heights into the deck's last points (Železniční most at Výtoň: 1.8 m down), and on a
    level of their own two flights 4 m apart mix with each other. Where the stairs' first
    metres lie on the deck they leave (the map draws them from the middle of the
    footway), they are at the deck's height: the descent begins at its edge."""
    at_node = defaultdict(list)
    for k, w in enumerate(ways):
        if w["kind"] == "bridge":
            at_node[w["nodes"][0]].append(k)
            at_node[w["nodes"][-1]].append(k)
    steep = [k for k in stairs(ways, profiles) if not ways[k].get("scrap")]  # (a scrap is part of its deck)
    is_steep = set(steep)
    for k in steep:
        w, line, (s, h) = ways[k], lines[k], profiles[k]
        s, h = np.array(s, float), np.array(h, float)
        for end in (0, -1):
            hosts = [j for j in at_node[w["nodes"][end]] if j != k and j not in is_steep]
            if not hosts:
                continue
            # How far the way runs on the deck it leaves, from this end.
            far, host = -1.0, None
            for j in hosts:
                d = 0.0
                while d + 0.25 <= min(line.length, 12.0):
                    q = line.interpolate(d + 0.25 if end == 0 else line.length - d - 0.25)
                    if not out[j].shape.contains(q):
                        break
                    d += 0.25
                if d > far:
                    far, host = d, j
            if host is None or far >= line.length - 0.5:
                continue
            far = max(far, 0.0)  # (leaving the deck at once: still from its height)
            at = far if end == 0 else line.length - far
            q = line.interpolate(at)
            top = float(out[host].height(np.array([q.x]), np.array([q.y]))[0])
            if np.isnan(top):
                continue
            on = s <= at if end == 0 else s >= at
            pts = [line.interpolate(v) for v in s[on]]
            h[on] = out[host].height(np.array([p.x for p in pts]), np.array([p.y for p in pts]))
            if not np.any(np.abs(s - at) < 0.05):
                i = int(np.searchsorted(s, at))
                s, h = np.insert(s, i, at), np.insert(h, i, top)
        xy = [line.interpolate(v) for v in s]
        out[k].ramp = {"w": w["w"], "pts": [[round(p.x, 2), round(p.y, 2), round(float(z), 2)] for p, z in zip(xy, h)]}
        out[k].height = (lambda xs, ys, line=line, prof=(s, h): height_along(line, prof, xs, ys))


STEEP, STEEP_LENGTH = 0.15, 80.0  # a bridge way shorter than this many metres, steeper than this: not a ramp, a mistake in the map
IPR_END, PAD_MAX, MEET = 4.0, 20.0, 1.0  # m (ipr_ends): IPR's deck this near a short bridge's end is the end's; the ground this far on, within this of it, meets it
WRONG_GROUND = 2.0  # m: a short bridge's end this far off IPR's deck is on the wrong ground, however gentle the way (see solve)
SCRAP = 25.0  # m: a bridge way shorter than this, lying on a much longer one, is a scrap of that bridge
PORTAL = 12.0  # m a tunnel reaches out of its portal, at the portal's height
# m it reaches out of an end on a street's floor (terrain_floors.json), which has the
# street's own height up to the mouth: the 12 m ran flat over Divadelní's floor as it
# rose to the open street, and ended in a step of 0.26 m across the road. Only while the
# floor stays within FLOOR_LEVEL of the portal's height, and FACE_PAST at least (enough to
# open the wall across the mouth): 4 m, flat, over the ramp out of Žižkovský tunel, which
# climbs 7 %, ended in a step of 0.5 m, its riser open to the sky from inside; and the
# pavements out of Divadelní beside its floor need the 4 m.
FLOOR_PORTAL = 4.0
FLOOR_LEVEL = 0.1  # m


PAD_INTO = 2.0  # m under a bridge's first metres that the street's pad before it reaches (see pads)
PAD_CLEAR = 4.0  # m that reach keeps off the other streets' kerbs: a lattice cell
PAD_UNDER = 2.5  # m below a bridge's end that a street passes under it (see pads)
# Two carriageways' pads at one end of a bridge this close and about this level take
# the ground between them in too, at their mean height (see twin_pads). At 0.5 m a slip
# road beside Patočkova came off its bridge 0.24 m low; at Řepy they are 0.05 m apart.
TWIN_GAP, TWIN_LEVEL, TWIN_PARALLEL = 8.0, 0.25, 0.9
TWIN_PIT = 1.0  # m the ground between them lies under them at the deepest, for them to join
TWIN_UNDER = 2.0  # m the join reaches under the decks past the shortest of their lips
FAR = 1000.0  # m: as good as a half-plane (twin_pads)


def pad_streets(streets, edges, pieces):
    """Streets where a raised landing would block traffic. The part inside
    a built road tunnel already has a separate floor. Keep open approaches
    and ways left at grade by drop_shallow protected."""
    bores = [p.shape for p in pieces if p.kind == "tunnel" and not p.tracks]
    if not bores:
        return list(streets.values())
    tree = STRtree(bores)
    out = []
    for key, (line, half) in streets.items():
        if not edges[key].get("tunnel"):
            out.append((line, half))
            continue
        for i in tree.query(line, predicate="intersects"):
            line = line.difference(bores[i])
        out.extend((part, half) for part in shapely.get_parts(line) if part.length > 0)
    return out


def pads(ways, streets=(), clear=None, ground=None):
    """Where the ground has to come up to a bridge's end: [(polygon, height)], the
    street's last metres between the edge of the wall the bridge comes off and where the
    map has the bridge begin (see abutment). They'd hang down to the quay below. And on
    PAD_INTO under the bridge's first metres: OSM begins a bridge a little short of its
    abutment's edge, and from where it begins the ground ramped down to the low side over
    a lattice cell, a torn band under the deck's front edge (5. května over Hvězdova);
    now its step is cut under the deck. Not on a car street on the ground passing under
    the bridge's end, `streets` [(line, half width)] (Hořejší nábřeží under Palackého
    most), which keeps its own height there, nor within `clear` of its kerbs (a lattice
    corner raised beside it would lift its edge): under the deck, wherever such a street
    comes that near, and on the street's last metres only where one's carriageway reaches
    into them at least PAD_UNDER below the bridge's end, by `ground` (Ryšavého under the
    D1). A street running on from a bridge's end
    at about this height (its own, or the one beside it, as 5. května's link road) isn't
    passing under."""
    clear = PAD_CLEAR if clear is None else clear
    tree = STRtree([line for line, _ in streets]) if len(streets) else None
    ends = []
    for w in ways:
        if w.get("scrap") or w.get("cut"):  # (its ends' heights aren't the bridge's: see pieces; a cut's are the street's)
            continue
        for end, (far, height) in w.get("raised", {}).items():
            a, b = (w["pts"][1], w["pts"][0]) if end == 0 else (w["pts"][-2], w["pts"][-1])
            d = math.dist(a, b) or 1
            ends.append((w, end, b, d, (b[0] - a[0]) / d, (b[1] - a[1]) / d, far, height))
    # The streets each end runs on into: through the end and on along the bridge.
    runs_on = defaultdict(list)
    for w, end, b, d, ux, uy, far, height in ends if tree is not None else ():
        at, ahead = shapely.points(*b), shapely.points(b[0] + ux * 1.5, b[1] + uy * 1.5)
        for k in tree.query(at.buffer(1.0)):
            if streets[k][0].distance(at) < 1.0 and streets[k][0].distance(ahead) < 1.0:
                runs_on[k].append(height)
    out = []
    for w, end, b, d, ux, uy, far, height in ends:
        on = (b[0] + ux * far, b[1] + uy * far)
        pad = LineString([b, on]).buffer(w["w"] / 2 + 1.0, cap_style="flat") if far > 0 else None
        into = min(PAD_INTO, d / 2)
        lip = LineString([(b[0] - ux * into, b[1] - uy * into), b]).buffer(w["w"] / 2 + 1.0, cap_style="flat") if into > 0 else None
        if tree is not None:
            passing = lambda area: [k for k in tree.query(area.buffer(clear))  # noqa: E731
                                    if not any(abs(h - height) < 1.0 for h in runs_on.get(k, ()))]
            clear_of = lambda ks: unary_union([streets[k][0].buffer(streets[k][1] + clear) for k in ks])  # noqa: E731
            if lip is not None and (under := passing(lip)):
                lip = lip.difference(clear_of(under))
            # The street's last metres give way only to a street passing well under them with
            # its carriageway reaching in: with Ryšavého on the LiDAR, the pad stood 6 m up
            # across it under the D1. By a street at about the bridge's level (Hořejší
            # nábřeží at Palackého most's end, Záběhlická) or one that only comes within
            # `clear` (by a slip road in Nusle) they stay whole, as their outline is the
            # step between the two: cut away, the lattice leant Hořejší nábřeží 70 % up
            # towards the bridge and the slip road 47 % down to the street beside it.
            if pad is not None and ground is not None:
                through = []
                for k in passing(pad):
                    line, half = streets[k]
                    if line.buffer(half).intersects(pad):
                        p = shapely.get_coordinates(shapely.shortest_line(line, pad))[0]
                        h = ground([p[0]], [p[1]])[0]
                        if np.isfinite(h) and height - h >= PAD_UNDER:
                            through.append(k)
                if through:
                    # A footway on a narrow retaining wall can run parallel to a
                    # lower street for the entire landing. Where the scans agree
                    # on its level, protect the lower carriageway and its kerb,
                    # without reserving an extra lattice cell across the path.
                    if w.get("hw") in ON_FOOT and w.get("survey_landings", {}).get(end) == height:
                        pad = pad.difference(unary_union([streets[k][0].buffer(streets[k][1] + .75) for k in through]))
                    else:
                        pad = pad.difference(clear_of(through))
        parts = [p for p in (pad, lip) if p is not None and not p.is_empty]
        if parts:
            tip = (b[0] - ux * into, b[1] - uy * into)  # the lip's end under the deck
            out.append((unary_union(parts), height, (ux, uy), pad if pad is not None and not pad.is_empty else None, on, tip))
    keep_off = None
    if tree is not None:
        keep_off = lambda area, height: unary_union([  # noqa: E731
            streets[k][0].buffer(streets[k][1] + clear) for k in tree.query(area.buffer(clear))
            if not any(abs(h - height) < 1.0 for h in runs_on.get(k, ()))])
    # The carriageways running on from the ends, as wide as they are (not `clear` beyond)
    runs = None if tree is None else lambda area, height: unary_union([  # noqa: E731
        streets[k][0].buffer(streets[k][1]) for k in tree.query(area)
        if any(abs(h - height) < 1.0 for h in runs_on.get(k, ()))])
    return twin_pads(out, keep_off, runs, ground)


PASS_ANGLE = 30.0  # degrees between a car street and a track off a deck's end that make it one passing under (see _passes_under)
PAD_LEVEL = 0.3  # m between two track pads' heights that overlap and are joined into one (see joined_pads)
PAD_GAP = 2.0  # m (half a lattice cell) between two pads at about one height that are joined into one, the gap closed (see joined_pads)
PAD_BAY = 2.0  # m: a joined pad's bays narrower than a lattice cell (the widest circle in them under this radius) are filled (see joined_pads)
TRACK_PAD = 1.6  # m either side of a track that its pad reaches
TRACK_NOTCH = 16.0  # m: the longest notch in the ground past a deck's end a track's pad fills
TRACK_LOOK = 20.0  # m on past the deck's end where the ground is read for it


def _onward(lines, tree, line, s0, way, length, step=0.5, forks=None):
    """Points along a track from `s0` on `line`, `way` (+1 on along it, -1 back), every
    `step` m out to `length`: on past the line's end onto the track that runs on from it
    straightest (lines join up only between junctions: past a switch it's another line).
    `forks`: a list that gets, at each switch passed, (how many points in, the line taken
    off it and whether from its start) for each other track leaving it."""
    out, s, d = [], s0, 0.0
    while d < length:
        d += step
        s += way * step
        if 0 <= s <= line.length:
            out.append(line.interpolate(s).coords[0])
            continue
        tip = shapely.Point(line.coords[-1] if s > line.length else line.coords[0])
        heading = np.subtract(tip.coords[0], line.interpolate(line.length - 1 if s > line.length else 1).coords[0])
        heading = heading / (np.hypot(*heading) or 1)
        on = []
        for k in tree.query(tip.buffer(0.05)):
            other = lines[k]
            if other is line:
                continue
            for at_start in (True, False):
                end = shapely.Point(other.coords[0] if at_start else other.coords[-1])
                if end.distance(tip) > 0.05:
                    continue
                q = other.interpolate(1 if at_start else other.length - 1).coords[0]
                go = np.subtract(q, tip.coords[0])
                on.append((float(go @ heading) / (np.hypot(*go) or 1), other, at_start))
        on.sort(key=lambda o: -o[0])
        if not on or on[0][0] < 0.7:
            break
        if forks is not None:
            forks += [(len(out), other, at_start) for cos, other, at_start in on[1:] if cos > 0]
        _, line, at_start = on[0]
        way, s = (1, 0.0) if at_start else (-1, line.length)
        d -= step
    return np.array(out).reshape(-1, 2)


def _to_deck(lines, tree, line, s0, way, h, ground, budget, start=None):
    """The track from `s0` on `line` (`way` on) out to where the ground along it meets the
    deck's height `h` and stays with it 2 m on, within `budget` m, as points (from `start`,
    if given), with those of each branch leaving it before there that meets the deck too
    (a list of paths), or None where the ground doesn't meet it."""
    forks = []
    pts = _onward(lines, tree, line, s0, way, budget + 2.0, forks=forks)
    if len(pts) < 4:
        return None
    hs = np.asarray(ground(pts[:, 0], pts[:, 1]), float)
    if np.isnan(hs).any():
        return None
    near = np.abs(hs - h) <= STEP
    met = [i for i in range(len(near) - 3) if near[i:i + 4].all() and 0.5 * (i + 1) <= budget]
    if not met:
        return None
    paths = [[*([start] if start is not None else []), *pts[:met[0] + 2]]]
    # (Each branch off a switch on the way: at Letná one leaves the track a few metres off
    # the deck, and where it left the pad it dropped 2.5 m to the ground beside.)
    for n, other, at_start in forks:
        if n > met[0]:
            continue
        branch = _to_deck(lines, tree, other, 0.0 if at_start else other.length, 1 if at_start else -1, h, ground,
                          budget - 0.5 * n, start=pts[n - 1] if n else start)
        if branch:
            paths += branch
    return paths


def track_pads(pieces, lines, ground, streets=(), tops=None, on_bridge=None, scan=None):
    """Where a tram track runs off a bridge's deck onto ground that's off the
    deck's height for a few metres only (a notch: the bridge drawn short of its abutment,
    the terrain model's slope down into the cutting it crosses running on past it): the
    ground along the track brought to the deck, [(polygon, height)], as pads() does for a
    street. At Malešice only one of the two tram tracks over the railway cutting is a bridge
    in the map; the other comes off the deck over the cutting's floor, 6 m down, and runs
    8 m on it before the ground rises to the deck. Elsewhere the ground at a deck's end is
    low for a metre (Výtoň, Letná, Smíchov), and a tram running off it took the drop.

    `lines`: the tracks; `ground(xs, ys)`; `streets`: the car streets on the ground, (line,
    half width): a tram in one takes the street's carriageway with it, as wide as it is (a
    strip under the tracks alone stood 4 m over the rest of the road at Letná, where the
    tram comes off its bridge a few degrees off the link road's line and its pad). Only where the
    ground past the end comes back within STEP of the deck within TRACK_NOTCH: a track
    that runs on under the deck, or down off a viaduct onto lower ground, has no notch.
    The railway gets none (ipr_terrain): its ground mostly ramps up to the deck already,
    and a pad there put a step at each of the pad's ends. Nor an end on a wall's top at the
    deck's height (`tops`, as to_wall has them): the lattice reads that top low by its
    edge, and a pad at the tram's ramp by Mezi Vodami cut across the ramp's end wall and
    the ground under the deck, with no walls of its own (29 cracks up to 6.9 m); `scan`: as
    terrace_top, for that top. Nor over a
    car street passing under the deck's end (_passes_under), which keeps PAD_CLEAR clear as
    pads() keeps it. Overlapping pads at about one height are joined into one (joined_pads),
    and ipr_terrain cuts the streets' own pads out of them (off_streets). With `on_bridge`
    (the tracks OSM tags as on a bridge), only a deck a tagged track runs along: at Nádraží
    Hostivař the trams pass under Průmyslová's bridge on the ground, and a pad at its
    deck's height lifted them 6 m into a walled trough."""
    decks = [p for p in pieces if p.kind == "bridge" and p.level > 0]
    if not decks or not lines:
        return []
    tree, lines_tree = STRtree([p.shape for p in decks]), STRtree(lines)
    street_tree = STRtree([line for line, _ in streets]) if len(streets) else None
    out = []
    for line in lines:
        for k in tree.query(line, predicate="intersects"):
            deck = decks[k]
            inside = line.intersection(deck.shape)
            for part in shapely.get_parts(inside):
                if part.geom_type != "LineString" or part.length < 2:
                    continue
                if on_bridge is not None and part.difference(on_bridge.buffer(1.0)).length > 0.5 * part.length:
                    continue  # (a track under the deck, not on it)
                for end in (shapely.Point(part.coords[0]), shapely.Point(part.coords[-1])):
                    if deck.shape.exterior.distance(end) > 0.5:
                        continue  # (the track ends on the deck)
                    s0 = line.project(end)
                    way = 1 if line.project(part.interpolate(0.5, normalized=True)) < s0 else -1
                    back = line.interpolate(s0 - way * 1.0)
                    h = float(deck.height(np.array([back.x]), np.array([back.y]))[0])
                    if not np.isfinite(h):
                        continue
                    first = _onward(lines, lines_tree, line, s0, way, 0.5)
                    if not len(first) or abs(float(ground(first[:, 0], first[:, 1])[0]) - h) <= STEP:
                        continue
                    if on_wall_top(first[0], h, tops, ground, scan):
                        continue
                    # (Out to where the ground meets the deck and stays with it 2 m on: not a
                    # sliver of the other track's pad, with the cutting's floor carrying on past
                    # it. On past a switch, and along the branches leaving it.)
                    paths = _to_deck(lines, lines_tree, line, s0, way, h, ground, TRACK_NOTCH, start=end.coords[0])
                    if not paths:
                        continue
                    # (And PAD_INTO back under the deck.)
                    under = _onward(lines, lines_tree, line, s0, -way, PAD_INTO)
                    paths[0] = [*under[::-1], *paths[0]]
                    ribbons = [LineString(p) for p in paths if len(p) >= 2]
                    strip = unary_union([r.buffer(TRACK_PAD, cap_style="flat") for r in ribbons])
                    if street_tree is not None:
                        # (Those passing under within PAD_CLEAR of their kerbs, as pads() has
                        # them: Hořejší nábřeží's line under Palackého most stops short of the
                        # strip, its carriageway doesn't.)
                        under = [n for n in street_tree.query(strip.buffer(PAD_CLEAR))
                                 if streets[n][0].buffer(streets[n][1] + PAD_CLEAR).intersects(strip)
                                 and _passes_under(streets[n][0], line, s0, end, h, ground)]
                        for n in street_tree.query(strip, predicate="intersects"):
                            line_n, half = streets[n]
                            if n not in under and line_n.buffer(half).intersects(strip):
                                strip = unary_union([strip, *(r.buffer(half + 1.0, cap_style="flat") for r in ribbons)])
                        if under:
                            strip = strip.difference(unary_union([streets[n][0].buffer(streets[n][1] + PAD_CLEAR) for n in under]))
                    if not strip.is_empty and strip.area > 1:
                        out.append((strip, h))
    return joined_pads(out)


def _passes_under(street, track, s0, end, h, ground):
    """Whether the car street `street` crosses the track `track` (at `s0` along it, the deck's
    `end`) at PASS_ANGLE or more and lies PAD_UNDER or more under the deck's height `h`, by
    `ground`: a street passing under the deck's end, as Hořejší nábřeží under Palackého
    most, 6.5 m down, which a track's pad buried (and was made wider for)."""
    p = shapely.get_coordinates(shapely.shortest_line(street, end))[0]
    s = street.project(shapely.Point(p))
    a, b = street.interpolate(max(0.0, s - 1.0)), street.interpolate(min(street.length, s + 1.0))
    t0, t1 = track.interpolate(max(0.0, s0 - 1.0)), track.interpolate(min(track.length, s0 + 1.0))
    turn = abs(math.degrees(math.atan2(b.y - a.y, b.x - a.x) - math.atan2(t1.y - t0.y, t1.x - t0.x))) % 180
    if min(turn, 180 - turn) < PASS_ANGLE:
        return False
    # (Its lowest within 6 m along it: the lattice under a deck's end runs up to the deck.)
    at = [street.interpolate(min(street.length, max(0.0, s + d))) for d in np.arange(-6.0, 6.01, 1.5)]
    g = np.asarray(ground(np.array([q.x for q in at]), np.array([q.y for q in at])), float)
    return bool(np.isfinite(g).any() and h - np.nanmin(g) >= PAD_UNDER)


def off_streets(track, street):
    """The track pads `track` [(polygon, height)] less the streets' own pads `street` (pads()),
    which have the last word on the lattice anyway: where the two lay over each other at
    Palackého most's end, the mesh had both outlines to keep, a few centimetres apart in
    height, and 30 cracks more (up to 6 m) round them."""
    if not street:
        return list(track)
    theirs = unary_union([poly for poly, *_ in street])
    out = []
    for poly, h in track:
        rest = poly.difference(theirs)
        if not rest.is_empty and rest.area > 1:
            out.append((rest, h))
    return out


def joined_pads(pads, level=PAD_LEVEL, gap=0.0, streets=(), ground=None):
    """[(polygon, height)] with the pads that overlap and lie within `level` of each other's
    height joined into one, at their mean height weighted by area: the tracks off a deck's
    end past a switch each had their own, and five strips over each other at Palackého
    most's end left their edges over the drop under the deck without walls (82 cracks,
    up to 6.5 m). With `gap`, those up to `gap` m apart too, the gap between them closed:
    ipr_terrain joins the streets' pads and the tracks' this way (PAD_GAP). At Palackého
    most's west end, four of them side by side over the 6 m drop to the embankment road
    under the deck, 0.14 m apart in height and one pair 1.4 m apart, left slits where their
    edges met (41 cracks, up to 6.4 m) and a notch by the tracks 4 m deep. And then the
    bays in its outline narrower than a lattice cell (PAD_BAY) filled: the lattice can't
    hold them, and a cell across the drop smeared it into the street beside the pad (the
    notch, 2.5 m across between the street's pad and the tracks'). (One height for them all
    leaves the deck up to 0.1 m over the ground at one end of it; the deck's edge hangs down
    where it meets the ground, src/ground.ts deckSlab, so nothing shows through. Each pad at
    its own height, its share of the gaps filled, left a hole in the face down to the
    embankment road instead.) `streets`, (line, half width), and `ground(xs, ys)`: no gap
    closed and no bay filled over a car street on the ground that lies PAD_UNDER or more
    under the pads (_buries): by the main station a slip road 5 m down ran through a gap
    4 m wide between two pads at a deck's end, and the joined pad buried it."""
    pads = list(pads)
    joined = True
    while joined and len(pads) > 1:
        joined = False
        for a in range(len(pads)):
            for b in range(a + 1, len(pads)):
                (pa, ha), (pb, hb) = pads[a], pads[b]
                if abs(ha - hb) <= level and (pa.intersects(pb) or (gap > 0 and pa.distance(pb) <= gap)):
                    h = (ha * pa.area + hb * pb.area) / (pa.area + pb.area)
                    both = unary_union([pa, pb])
                    if gap > 0:  # (closed: grown and shrunk back, square-cornered)
                        closed = both.union(both.buffer(gap / 2, join_style="mitre").buffer(-gap / 2, join_style="mitre"))
                        if not pa.intersects(pb) and _buries(closed.difference(both), h, streets, ground):
                            continue
                        both = closed
                    pads[a] = (both, h)
                    del pads[b]
                    joined = True
                    break
            if joined:
                break
    if gap > 0:
        pads = [(filled_bays(poly, keep=lambda g, h=h: not _buries(g, h, streets, ground)), h) for poly, h in pads]
    return pads


def filled_bays(poly, radius=PAD_BAY, keep=None):
    """`poly` with the bays in its outline (what its convex hull has more) filled where the
    widest circle in one has a radius under `radius` (and `keep(bay)`, if given, says so)."""
    bays = [g for g in shapely.get_parts(poly.convex_hull.difference(poly))
            if g.geom_type == "Polygon" and g.area > 0.01 and shapely.maximum_inscribed_circle(g).length < radius
            and (keep is None or keep(g))]
    return unary_union([poly, *bays]) if bays else poly


def _buries(region, h, streets, ground):
    """Whether `region` (what joining pads at height `h` would add) lies over a car street
    on the ground PAD_UNDER or more under `h`: its lowest by `ground` within 6 m of the
    region, along it (the lattice under a deck's end runs up to the deck)."""
    if region.is_empty or not streets or ground is None:
        return False
    for line, half in streets:
        if not line.buffer(half).intersects(region):
            continue
        near = line.intersection(region.buffer(6.0))
        if near.is_empty:
            continue
        q = shapely.get_coordinates(shapely.line_interpolate_point(near, np.arange(0.0, near.length + 0.01, 1.0))) \
            if near.geom_type == "LineString" else np.vstack([shapely.get_coordinates(shapely.line_interpolate_point(g, np.arange(0.0, g.length + 0.01, 1.0)))
                                                               for g in shapely.get_parts(near) if g.geom_type == "LineString"] or [np.zeros((0, 2))])
        if not len(q):
            continue
        g = np.asarray(ground(q[:, 0], q[:, 1]), float)
        if np.isfinite(g).any() and h - np.nanmin(g) >= PAD_UNDER:
            return True
    return False


def pit(area, height, ground, step=2.0):
    """Whether the ground in `area` lies TWIN_PIT or more under `height` anywhere, on a
    `step` m grid (or at a point inside it, if it's too small for one)."""
    if area.is_empty:
        return False
    x0, y0, x1, y1 = area.bounds
    xs, ys = np.meshgrid(np.arange(x0, x1, step) + step / 2, np.arange(y0, y1, step) + step / 2)
    xs, ys = xs.ravel(), ys.ravel()
    inside = shapely.contains_xy(area, xs, ys)
    xs, ys = (xs[inside], ys[inside]) if inside.any() else ([area.representative_point().x], [area.representative_point().y])
    h = np.asarray(ground(list(xs), list(ys)), float)
    return bool(np.any(height - h[np.isfinite(h)] >= TWIN_PIT))


def twin_pads(pads, keep_off=None, runs=None, ground=None):
    """[(polygon, height)] from pads() [(polygon, height, direction out of the bridge, part
    on the ground, where that part ends, where its lip under the deck ends)], with the
    pads of two carriageways at one end of a bridge joined over the ground between them,
    at their mean height: pads within TWIN_GAP of each other, within TWIN_LEVEL in height
    and running alongside. Between them the ground kept its own height, and in front of
    the D0's twin bridges at Řepy it sank into a pit with the pads' walls round it. Each
    pad keeping its own height and taking the half nearer to it left a seam of walls a
    few centimetres high down the middle, see-through in places.
    Under the decks no further than TWIN_UNDER past the shortest lip: along a skewed
    abutment (Jižní spojka at 50.0377, 14.4581) the space between the lips is under the
    decks, and the join stood 5 m over the valley below. Without the lips at all, a
    lattice point under the deck's edge at Řepy stayed down between them, and the wall
    round it broke into see-through shards. Not on a pad's own carriageway (`runs(area,
    height)`, the streets running on from the ends) beyond its outer end, where it lay
    over the shorter pad's carriageway, a 0.35 m step across it. Nor over the streets
    `keep_off(area, height)` gives, those passing under the end. And only where the
    ground between them, by `ground(xs, ys)`, lies TWIN_PIT or more under them somewhere:
    elsewhere joining only moved small pads a few centimetres and tilted the street
    beside them (Hořejší nábřeží at Palackého most leant 12 → 15 %)."""
    joined = list(range(len(pads)))  # each pad's group, by its lowest member
    find = lambda k: k if joined[k] == k else find(joined[k])  # noqa: E731
    tree = STRtree([p[0] for p in pads]) if pads else None
    for i, (a, ha, ua, *_) in enumerate(pads):
        for j in tree.query(a.buffer(TWIN_GAP)):
            b, hb, ub, *_ = pads[j]
            if j <= i or abs(ha - hb) > TWIN_LEVEL or abs(ua[0] * ub[0] + ua[1] * ub[1]) < TWIN_PARALLEL:
                continue
            if a.distance(b) <= TWIN_GAP:
                joined[max(find(i), find(j))] = min(find(i), find(j))
    groups = defaultdict(list)
    for k in range(len(pads)):
        groups[find(k)].append(k)
    out = []
    for members in groups.values():
        polys, heights = [pads[k][0] for k in members], [pads[k][1] for k in members]
        if len(members) == 1:
            out.append((polys[0], heights[0]))
            continue
        height = float(np.mean(heights))
        grounds = [k for k in members if pads[k][3] is not None]
        if len(grounds) < 2:
            out.extend(zip(polys, heights))
            continue
        between = unary_union(polys).convex_hull
        for k in members:  # no further under the decks than the shortest lip, and TWIN_UNDER on
            (ux, uy), (tx, ty) = pads[k][2], pads[k][5]
            tx, ty = tx - ux * TWIN_UNDER, ty - uy * TWIN_UNDER
            between = between.intersection(Polygon([
                (tx - uy * FAR, ty + ux * FAR), (tx + uy * FAR, ty - ux * FAR),
                (tx + uy * FAR + ux * FAR, ty - ux * FAR + uy * FAR), (tx - uy * FAR + ux * FAR, ty + ux * FAR + uy * FAR)]))
        for k in grounds if runs is not None else ():
            # The carriageway through the pad's outer end, on the side away from the bridge
            (ux, uy), (ox, oy) = pads[k][2], pads[k][4]
            road = runs(shapely.points(ox, oy).buffer(1.0), height)
            if not road.is_empty:
                between = between.difference(road.intersection(Polygon([
                    (ox - uy * FAR, oy + ux * FAR), (ox + uy * FAR, oy - ux * FAR),
                    (ox + uy * FAR + ux * FAR, oy - ux * FAR + uy * FAR), (ox - uy * FAR + ux * FAR, oy + ux * FAR + uy * FAR)])))
        if keep_off is not None:
            between = between.difference(keep_off(between, height))
        if ground is not None and not pit(between.difference(unary_union(polys)), height, ground):
            out.extend(zip(polys, heights))
            continue
        out.append((unary_union([*polys, between]), height))
    return out


BORE_OVER = 3.0  # m either side of a railway tunnel's way: the ground there is over its bore (pieces' `bores`)
FACE_PAST = 1.5  # m a tunnel's outline reaches in front of the wall across its mouth, so the game opens the wall over its floor
FACE_LOOK = 12.0  # m out of OSM's portal that a face may stand


TUNNEL_WALKWAY = 1.5  # m either side of a tunnel's road: a walkway


def own_width(w):
    """Whether a tunnel's outline is the way's own width, with no walkways beside it: a way
    for walking or cycling with its width mapped. Žižkovský tunel (width 4.5) was 7.5 m
    wide, its lining wider than the portal's headwall, with gaps either side of the mouth."""
    from osm_area import ROAD_WIDTH
    hw = w.get("hw")
    # (The ways come from the street tiles' build, without their tags: a width other than
    # the class's is a mapped one.)
    return hw in ON_FOOT | {"cycleway", "bridleway", "corridor"} and abs(w["w"] - ROAD_WIDTH.get(hw, 6)) > 0.05


def face_at(w, end, faces):
    """How far into tunnel way `w` from its end (0 or -1) the wall across its mouth
    stands (negative: out in front of OSM's portal), or None without one."""
    hit = face_hit(w, end, faces)
    return None if hit is None else hit[0]


def _end_frame(w, end):
    """A tunnel way's end (0 or -1): its point and the unit direction out of it."""
    pts = w["pts"] if end == 0 else w["pts"][::-1]
    a, b = np.asarray(pts[0], float), np.asarray(pts[1], float)
    return a, (a - b) / (np.linalg.norm(a - b) or 1)


def _past_face(w, end, face, past, half, reach=None):
    """The ground more than `past` m in front of the face (a line) over a tunnel's end,
    near it: what the tunnel's outline is cut back to there. Not the way's own course past
    `reach` m in from this end (with its width round it): Simbirská's tunnel turns 90°
    3 m inside its mouth and runs on just behind the face, and the cut took the half of
    its outline in front, 46 m of it, so its street lay on the plaza 6 m over its floor
    (December 2026)."""
    a, u = _end_frame(w, end)
    c = shapely.get_coordinates(face)
    d = c[-1] - c[0]
    d = d / (np.linalg.norm(d) or 1)
    n = np.array([-d[1], d[0]])
    if np.dot(n, u) < 0:
        n = -n  # (out of the tunnel)
    foot = np.asarray(shapely.get_coordinates(face.interpolate(face.project(shapely.Point(a))))[0])
    far = 4 * half + 30.0
    cut = shapely.Polygon([foot + n * past - d * far, foot + n * past + d * far, foot + n * far + d * far, foot + n * far - d * far])
    if reach is not None:
        line = LineString(w["pts"] if end == 0 else w["pts"][::-1])
        if line.length > reach:
            cut = cut.difference(shapely.ops.substring(line, reach, line.length).buffer(half + 0.5, cap_style="flat"))
    return cut


def face_hit(w, end, faces):
    """face_at's distance and the face (a line), or None. A face is this end's only in the
    way's half on its side: in a short tunnel the wall across the other mouth was taken for
    this one's, 30 m in, and the outline cut back to it from both ends, so Prvomájová's
    34 m underpass and the footway beside it kept slivers and their streets ran over the
    railway's embankment on the ground (December 2026)."""
    pts = w["pts"] if end == 0 else w["pts"][::-1]
    a, b = np.asarray(pts[0], float), np.asarray(pts[1], float)
    u = (a - b) / (np.linalg.norm(a - b) or 1)
    line = LineString([tuple(a + u * FACE_LOOK), *map(tuple, pts)])
    half = (line.length - FACE_LOOK) / 2
    best = None
    which = None
    for face in faces:
        if not face.intersects(line):
            continue
        for p in shapely.get_parts(face.intersection(line)):
            if p.geom_type != "Point":
                continue
            s = line.project(p) - FACE_LOOK
            if s <= half and (best is None or s < best):
                best, which = s, face
    return None if best is None else (best, which)


OPEN_ABOVE = 2.5  # m over a portal's road that the ground must stand for a tunnel to reach out under it


OPEN_BACK = 15.0  # m at most that a tunnel's outline starts back inside an OSM portal in the open
# The ground within this of a portal's road is open (the street running on at its height): the
# outline starts back inside only over that. With OPEN_ABOVE instead, the 4 m lattice's slope
# up a mouth's face counted as open for 13 m at Rohanské nábřeží's underpass, and its street,
# still in the tunnel, was put on the ground there, up to 2.4 m over its floor (December 2026).
OPEN_LEVEL = 0.5  # m


def open_reach(w, end, h, far, ground, prof=None):
    """How far of `far` metres out of a portal (end 0 or -1 of tunnel way `w`, its road at
    `h`) the ground stands OPEN_ABOVE over the road: the terrain model's face running on
    past OSM's portal. Where the ground is already open there (a cutting, a street at
    the portal's height) the tunnel reaches no further, and with the way's profile
    `prof` the outline starts back inside, where the ground first stands over it (up to
    OPEN_BACK: a negative reach). The fixed 12 m lay over Blanka's open ramp by Trojský
    most as the tunnel's floor, a dark slab across the lanes, and OSM's Žižkovský tunel
    starts 10 m out in Thámova, in front of the embankment (December 2026)."""
    pts = w["pts"]
    a, b = (pts[1], pts[0]) if end == 0 else (pts[-2], pts[-1])
    d = math.dist(a, b) or 1
    ux, uy = (b[0] - a[0]) / d, (b[1] - a[1]) / d
    ds = np.arange(0.0, far + 0.5, 1.0)
    above = ground(b[0] + ux * ds, b[1] + uy * ds) - h
    # A pedestrian needs to step onto the floor before the embankment
    # rises out of reach. Extend to the first sample at approach height.
    if w.get("underpass"):
        level = np.flatnonzero(above < OPEN_LEVEL)
        return float(ds[level[0]]) if len(level) else far
    open_ = np.nonzero(~(above >= OPEN_ABOVE) & ~np.isnan(above))[0]
    if not len(open_):
        return far
    if open_[0] > 0 or prof is None:
        return float(ds[open_[0]] - 1.0) if open_[0] > 0 else 0.0
    # Open at OSM's portal itself: back along the way to where the ground covers it.
    line = LineString(pts)
    s = np.arange(1.0, min(OPEN_BACK, line.length / 3) + 0.5, 1.0)
    along = s if end == 0 else line.length - s
    xy = shapely.get_coordinates(line.interpolate(along))
    covered = np.nonzero(ground(xy[:, 0], xy[:, 1]) - np.interp(along, *prof) > OPEN_LEVEL)[0]
    return -float(s[covered[0]]) if len(covered) else 0.0


def reach(w, by):
    """A way reaching `by(end)` metres out of each end (0 its first, -1 its last), along
    the road into it, at the end's height: a tunnel out of each portal (an end on the
    ground). The terrain model rises up the face above a portal a few metres before OSM's
    tunnel starts, so the way in starts a little before it. A negative reach starts it
    that far back inside the way instead (open_reach)."""
    pts = [tuple(p) for p in w["pts"]]
    fars = {end: by(end) for end in (0, -1)}
    for end, (a, b) in ((0, (pts[1], pts[0])), (-1, (pts[-2], pts[-1]))):
        far = fars[end]
        if not far or far < 0:
            continue
        d = math.dist(a, b) or 1
        out = (b[0] + (b[0] - a[0]) / d * far, b[1] + (b[1] - a[1]) / d * far)
        if end == 0:
            pts.insert(0, out)
        else:
            pts.append(out)
    line = LineString(pts)
    back0, back1 = max(0.0, -fars[0]), max(0.0, -fars[-1])
    if back0 or back1:
        line = shapely.ops.substring(line, back0, line.length - back1)
    return line


def terrace_polygons(terraces):
    """The terraces dtm_heights.apply gives per tile ({(i, j): [{label, polys}]}), as polygons:
    to_wall's `tops`."""
    return [Polygon(r[0], r[1:]).buffer(0) for listed in terraces.values() for t in listed for r in t["polys"] if len(r[0]) >= 3]


def terrace_tree(terraces):
    """terrace_polygons as (polygons, STRtree), as to_wall and track_pads take them."""
    polys = terrace_polygons(terraces)
    return (polys, STRtree(polys)) if polys else None


WALL_REACH = 8.0  # m past the end of a bridge outline with no street on it, along it, where the wall it comes off is looked for
WALL_MEET = 1.0  # m: that wall's top this near the deck's height (the 4 m lattice reads it 0.5–0.8 m low at Mezi Vodami)
WALL_SCAN = 10  # points (1 m apart) of a terrace's top the scans must read for terrace_top to take theirs
WALL_TOP = 8.0  # m round where an end meets a terrace: its top's height there (the lattice smears its edge over a cell)


def terrace_top(poly, at, ground, scan=None):
    """A terrace's top near `at`: the upper quartile of its ground within WALL_TOP m (the
    lattice smears its edge over a cell, so the points by the edge read low). `scan(xs,
    ys)`: the ground where the LiDAR and the surface model agree, else NaN; where it reads
    WALL_SCAN of the points, theirs. (The lattice put the top of the tram's ramp by Mezi
    Vodami at 195.8 m there, the scans at 200.7 m.)"""
    area = poly.intersection(shapely.Point(at).buffer(WALL_TOP))
    if area.is_empty:
        return np.nan
    x0, y0, x1, y1 = area.bounds
    gx, gy = np.meshgrid(np.arange(x0, x1 + 0.01, 1.0), np.arange(y0, y1 + 0.01, 1.0))
    ok = shapely.contains_xy(area, gx, gy)
    if scan is not None and ok.any():
        seen = np.asarray(scan(gx[ok], gy[ok]), float)
        if np.isfinite(seen).sum() >= WALL_SCAN:
            return float(np.nanpercentile(seen, 75))
    hs = ground(gx[ok], gy[ok]) if ok.any() else np.array([np.nan])
    return float(np.nanpercentile(hs, 75)) if np.isfinite(hs).any() else np.nan


def on_wall_top(at, h, tops, ground, scan=None):
    """Whether the point `at` lies on a terrace of `tops` ((polygons, STRtree)) whose top is
    no more than WALL_MEET under `h`: a deck's end on the wall it comes off, however low the
    lattice reads that wall's top by its edge. (Or over it: the lattice put the top of the
    ramp at the deck's north end by Mezi Vodami 1.1 m over the deck, and a pad at the deck's
    height cut into it.) `scan`: as terrace_top."""
    if not tops or tops[1] is None:
        return False
    p = shapely.Point(at)
    return any(tops[0][k].distance(p) < 0.3 and terrace_top(tops[0][k], at, ground, scan) >= h - WALL_MEET
               for k in tops[1].query(p.buffer(0.3)))


def to_wall(poly, height, ground, axis, tops, scan=None):
    """A bridge outline with no street or railway on it (`height` its deck's), carried on
    along its long axis to the wall it comes off, where the map ends it short of that: the
    tram's bridge by Mezi Vodami ended 1.5–3.6 m in front of its ramp's end, with the street
    6.5 m down between them, and its trams ran down into the gap (December 2026). `tops`:
    (polygons, STRtree), the terraces at the walls (dtm_heights), whose edges are exact where
    the 4 m lattice smears them. At each end, across its width: from where the ground under
    the end lies STEP or more below the deck, on to the first terrace within WALL_REACH whose
    top (round where the end meets it) is within WALL_MEET of the deck. (A railway's deck is
    carried on along its tracks instead: own_profile and track_ends.) `scan`: as terrace_top."""
    if not tops or tops[1] is None:
        return poly
    polys, tree = tops
    c = np.array(poly.centroid.coords[0])
    across = np.array([-axis[1], axis[0]])
    ring = shapely.get_coordinates(poly.exterior)
    t, s = (ring - c) @ axis, (ring - c) @ across
    if s.max() - s.min() < 1.0:
        return poly
    offs = np.linspace(s.min() + 0.05, s.max() - 0.05, 7)
    out, level = [poly], {}

    def top_of(k, at):
        if (k, round(at[0]), round(at[1])) not in level:
            level[(k, round(at[0]), round(at[1]))] = terrace_top(polys[k], at, ground, scan)
        return level[(k, round(at[0]), round(at[1]))]

    for sgn in (1.0, -1.0):
        tips, reach = [], []
        for o in offs:
            base = c + across * o
            pts = shapely.get_coordinates(LineString([base - axis * (t.max() - t.min() + 10), base + axis * (t.max() - t.min() + 10)]).intersection(poly))
            if not len(pts):
                continue
            tip = pts[np.argmax(sgn * ((pts - c) @ axis))]
            h = float(height(np.array([tip[0]]), np.array([tip[1]]))[0])
            g0 = float(ground(np.array([tip[0]]), np.array([tip[1]]))[0])
            r = None
            if np.isfinite(h) and np.isfinite(g0) and h - g0 >= STEP:
                ray = LineString([tip, tip + sgn * axis * WALL_REACH])
                for k in tree.query(ray, predicate="intersects"):
                    if polys[k].contains(shapely.Point(tip)):
                        continue
                    d = min(ray.project(shapely.Point(q)) for q in shapely.get_coordinates(ray.intersection(polys[k])))
                    if abs(top_of(k, tip + sgn * axis * d) - h) <= WALL_MEET and (r is None or d < r):
                        r = float(d)
            tips.append(tip)
            reach.append(r)
        # (Only where two or more of its width find the wall: the rest of the end stays.)
        if sum(r is not None for r in reach) < 2:
            continue
        ends = [tip + sgn * axis * ((r + 0.25) if r is not None else 0.0) for tip, r in zip(tips, reach)]  # (a little onto the wall's top)
        out.append(shapely.Polygon([*map(tuple, tips), *map(tuple, ends[::-1])]).buffer(0))
    if len(out) == 1:
        return poly
    # (Without the slivers of holes the union leaves where the new end meets a notched one.)
    joined = shapely.union_all(out)
    holes = [shapely.Polygon(r) for r in poly.interiors]
    return shapely.union_all([shapely.Polygon(q.exterior) for q in shapely.get_parts(joined) if q.geom_type == "Polygon"]).difference(
        shapely.union_all(holes)) if holes else shapely.union_all([shapely.Polygon(q.exterior) for q in shapely.get_parts(joined) if q.geom_type == "Polygon"])


TRACK_ALONG = 0.9  # |cos| between a track and a bridge outline's long axis for it to run along it
TRACK_SPAN = 0.6  # of the outline's length a track must run over for it to be the bridge's
TRACK_SCAN = 3  # points of a track's embankment the scans must read for track_ends to take theirs
TRACK_OUT = (3.0, 12.0)  # m beyond the outline along a track where its embankment's ground is read
# of the outline's length at either end where a track comes off it through that end; one
# leaving through its side further in (a branch) comes off down the bridge's middle
TRACK_END = 0.2
# m IPR's deck over both ends a track along an outline gives it for the track to run under it
TRACK_UNDER = 3.0


# A railway's deck ends past a dip the map has no bridge for (track_ends, past_dip), read as
# the game carries a track over one (src/ground.ts, carriedRails: RAIL_GRADE, RAIL_REACH,
# RAIL_LIFT, RAIL_EASE).
DIP_LOOK = 100.0  # m along the track past the outline that the embankment is looked for
DIP_GRADE = 0.035  # the steepest a railway climbs
DIP_REACH = 60.0  # m either way that the ground holds a track up at that grade
DIP_LIFT = 1.2  # m the track would be over the ground by the outline for that ground to be a dip
DIP_EASE = 0.15  # m: where the track is within this of the ground, it has come down onto it
DIP_RUN = 9.0  # m of the embankment from there that give its height


def past_dip(line, s0, way, poly, ground, elsewhere, near):
    """Where the ground under a railway by a bridge outline's end (`near`: its height, m)
    is a dip the track is carried over, the height of the embankment the track comes down
    onto past it, else None. `line`, `s0`, `way`: the track, where it leaves the outline,
    and which way along it. The map's outline of a bridge often stops short of the real
    one: by Holešovice's station the yard's bridge over the street is drawn 23 m long, the
    bare earth stays at the street's 187 m for 12 m past its south end and 56 m past its
    north one (under the station), and its deck lay 6 m under the tracks either side,
    which stand on embankments at 193.7 m."""
    ds = np.arange(TRACK_OUT[0], DIP_LOOK + 0.1, 2.0)
    ds = ds[(s0 + way * ds >= 0) & (s0 + way * ds <= line.length)]
    if len(ds) < 2:
        return None
    pts = np.array([line.interpolate(s0 + way * d).coords[0] for d in ds])
    z = np.asarray(ground(pts[:, 0], pts[:, 1]), float).copy()
    z[shapely.contains_xy(poly, pts[:, 0], pts[:, 1])] = np.nan
    if elsewhere is not None:
        z[elsewhere(pts, poly)] = np.nan  # (on another bridge: not this one's embankment)
    if not np.isfinite(z).any():
        return None
    gap = np.abs(ds[:, None] - ds[None, :])
    with np.errstate(invalid="ignore"):
        top = np.nanmax(np.where((gap <= DIP_REACH) & np.isfinite(z)[None, :], z[None, :] - DIP_GRADE * gap, -np.inf), axis=1)
    by = ds <= TRACK_OUT[1]
    if not top[by].max() - near > DIP_LIFT:
        return None
    down = np.isfinite(z) & (top - z <= DIP_EASE) & ~by
    if not down.any():
        return None
    first = ds[np.argmax(down)]
    run = np.isfinite(z) & (ds >= first) & (ds <= first + DIP_RUN)
    return float(np.median(z[run]))


def track_ends(poly, axis, c, ground, tracks, parts=None, elsewhere=None, scan=None, dips=False):
    """Where a railway runs along a bridge outline (`tracks`: (lines, tree)), the heights
    of its embankments at the outline's two ends: (along the axis from `c`, height) at
    each, or None. The ground under the track TRACK_OUT beyond the outline, where the
    track comes off the bridge onto the embankment. (A track may be in pieces along the
    outline: lines join up only between junctions, and on the Semmering's lower viaduct
    another track meets it half way along.) `parts`: a list that gets the stretches of
    track along the outline. `elsewhere(pts, poly)`: which of the points are on another
    bridge's outline: there the track runs on onto that bridge, and the ground under it
    isn't its embankment (at Florenc a railway bridge's end read the street under the
    viaduct it runs on onto, 188 m, 7.8 m under IPR's deck and the track's other end).
    `scan(xs, ys)`: the ground where the LiDAR and the surface model agree, else NaN (a
    deck, a car, a tree: ipr_terrain.agreed_scans); where it reads TRACK_SCAN points or
    more of the embankment, its heights alone. The lattice's 4 m smear a narrow walled
    ramp's top down to the street beside it, and where the map draws the bridge short of
    the ramp the track crosses the street under the deck's end first: the tram's bridge by
    Mezi Vodami came off the ramp at 195.7 m, its top 200.7 m, and its trams sank 4.6 m
    into the deck. `dips`: a railway's end over a dip takes the embankment past it (past_dip)."""
    if not tracks or tracks[1] is None:
        return None
    lines, tree = tracks
    span = _span_along(poly, np.asarray(axis))
    edge = poly.exterior
    along = (np.asarray(edge.coords) - c) @ axis
    first, last = along.min(), along.max()
    covered, sides = [], {-1: [], 1: []}
    for k in tree.query(poly, predicate="intersects"):
        line = lines[k]
        inside = line.intersection(poly)
        for part in [g for g in getattr(inside, "geoms", [inside]) if g.geom_type == "LineString" and g.length >= 1]:
            (ax, ay), (bx, by) = part.coords[0], part.coords[-1]
            d = math.hypot(bx - ax, by - ay)
            if d < 1 or abs((bx - ax) * axis[0] + (by - ay) * axis[1]) / d < TRACK_ALONG:
                continue
            covered.append(sorted(((ax - c[0]) * axis[0] + (ay - c[1]) * axis[1], (bx - c[0]) * axis[0] + (by - c[1]) * axis[1])))
            if parts is not None:
                parts.append(part)
            # Where this piece leaves the outline, on along its line onto the embankment.
            for end in (shapely.Point(ax, ay), shapely.Point(bx, by)):
                if edge.distance(end) > 1.5:
                    continue
                s0 = line.project(end)
                way = 1 if line.project(part.interpolate(0.5, normalized=True)) < s0 else -1
                at = [s0 + way * o for o in np.arange(TRACK_OUT[0], TRACK_OUT[1] + 0.1, 1.0) if 0 <= s0 + way * o <= line.length]
                pts = np.array([line.interpolate(v).coords[0] for v in at]).reshape(-1, 2)
                pts = pts[~shapely.contains_xy(poly, pts[:, 0], pts[:, 1])] if len(pts) else pts
                if elsewhere is not None and len(pts):
                    pts = pts[~elsewhere(pts, poly)]
                hs = ground(pts[:, 0], pts[:, 1]) if len(pts) else np.array([])
                if len(pts) and scan is not None:
                    seen = np.asarray(scan(pts[:, 0], pts[:, 1]), float)
                    if np.isfinite(seen).sum() >= TRACK_SCAN:
                        hs = seen
                ok = ~np.isnan(hs)
                # (Only through the outline's ends: at Vysočany branches leave the bridge's
                # side over the valley, 206 m, and outvoted the main tracks' embankment at its
                # end, 213.6 m. The deck lay 7.5 m under the track coming onto it.)
                at = float(((end.x - c[0]) * axis[0] + (end.y - c[1]) * axis[1]))
                if first + TRACK_END * (last - first) < at < last - TRACK_END * (last - first):
                    continue
                if ok.sum():
                    t = float(np.mean((pts[ok] - c) @ axis))
                    h = float(np.median(hs[ok]))
                    past = past_dip(line, s0, way, poly, ground, elsewhere, h) if dips else None
                    sides[1 if t > 0 else -1].append((t, h if past is None else max(h, past)))
    # How much of the outline's length the tracks along it cover, together.
    run, reach = 0.0, -math.inf
    for a, b in sorted(covered):
        run += max(0.0, b - max(a, reach))
        reach = max(reach, b)
    if run < TRACK_SPAN * span or not sides[-1] or not sides[1]:
        return None
    ends = [(np.mean([t for t, _ in sides[k]]), np.median([h for _, h in sides[k]])) for k in (-1, 1)]
    return np.array([e[0] for e in ends]), np.array([e[1] for e in ends])


TRACK_IPR = 0.6  # of a track's metres on an outline that IPR's faces must cover for them to give its deck


def track_decks(poly, parts, decks):
    """One railway bridge outline over tracks at heights more than SAME apart on IPR's
    deck: [(the part of the outline, its tracks, a height there)], one per height, or None.
    Each point of the outline goes with its nearest track. (At Vysočany one outline holds
    the main line on IPR's deck at 213.5 m and branches crossing under it at 206 m. As one
    piece its height was a slope between the tracks' ends, IPR's faces only where they were
    within a few metres of it: the branches went from 206 m to the slope and back, steps of
    up to 4 m, and the main line's end sank 5 m under its deck.)"""
    if len(parts) < 2:
        return None
    tops = []
    for part in parts:
        at = [part.interpolate(d) for d in np.arange(0.5, part.length, 2.0)]
        hs = [decks.get((int(round(q.x)), int(round(q.y)))) for q in at]
        got = [float(h.max()) for h in hs if h is not None]
        if len(got) < TRACK_IPR * len(at):
            return None
        tops.append(float(np.median(got)))
    order = np.argsort(tops)
    clusters, last = [], None
    for k in order:
        if last is None or tops[k] - last > SAME:
            clusters.append([])
        clusters[-1].append(k)
        last = tops[k]
    if len(clusters) < 2:
        return None
    pts, label = [], []
    for n, members in enumerate(clusters):
        for k in members:
            for d in np.arange(0.0, parts[k].length + 0.1, 2.0):
                q = parts[k].interpolate(d)
                pts.append((round(q.x, 2), round(q.y, 2)))
                label.append(n)
    seen = {}
    for p, n in zip(pts, label):
        seen.setdefault(p, n)
    pts, label = list(seen), list(seen.values())
    cells = shapely.get_parts(shapely.voronoi_polygons(shapely.MultiPoint(pts), extend_to=poly.buffer(10), ordered=True))
    out = []
    for n, members in enumerate(clusters):
        sub = unary_union([cells[i] for i in range(len(pts)) if label[i] == n]).intersection(poly)
        sub = unary_union([g for g in getattr(sub, "geoms", [sub]) if g.geom_type == "Polygon" and g.area >= 20])
        if sub.is_empty:
            return None
        lines = [parts[k] for k in members]
        out.append((sub, lines, deck_profile(sub, lines, decks)))
    return out


def deck_profile(poly, lines, decks):
    """A height over `poly` from IPR's faces along the tracks `lines` on it: a slope along
    its long axis between the faces' heights near either end, and the face itself point by
    point where IPR has one within a few metres of that."""
    axis, c = _long_axis(poly)
    xy = np.array([line.interpolate(d).coords[0] for line in lines for d in np.arange(0.5, line.length, 2.0)])
    hs = np.array([float(h.max()) if (h := decks.get((int(round(x)), int(round(y))))) is not None else np.nan for x, y in xy])
    ok = ~np.isnan(hs)
    t, h = (xy[ok] - c) @ axis, hs[ok]
    lo, hi = t <= np.percentile(t, 25), t >= np.percentile(t, 75)
    if t[hi].mean() - t[lo].mean() > 5:
        ends_t = np.array([np.median(t[lo]), np.median(t[hi])])
        ends_h = np.array([np.median(h[lo]), np.median(h[hi])])
    else:
        ends_t, ends_h = np.array([0.0, 1.0]), np.array([np.median(h)] * 2)

    def height(xs, ys):
        tt = (xs - c[0]) * axis[0] + (ys - c[1]) * axis[1]
        f = np.clip((tt - ends_t[0]) / (ends_t[1] - ends_t[0]), 0, 1)
        g = ends_h[0] + (ends_h[1] - ends_h[0]) * f
        ipr = np.array([deck_at(decks, x, y, v, below=1.5, above=1.5) for x, y, v in zip(xs, ys, g)])
        return np.where(np.isnan(ipr), g, ipr)
    return height


AXIS_BED = 3.0  # m either side of a track on a bridge that its bed takes of the outline (_deck_axis)
AXIS_COVER = 0.5  # of an outline under the beds of the tracks across it for their direction to be its axis


def _span_along(poly, axis):
    """The length of a polygon's bounding rectangle along `axis`: that of its side nearer that direction."""
    rect = list(poly.minimum_rotated_rectangle.exterior.coords)
    sides = [np.subtract(rect[k + 1], rect[k]) for k in range(2)]
    lengths = [float(np.hypot(*e)) for e in sides]
    k = max(range(2), key=lambda n: abs(sides[n] @ axis) / (lengths[n] or 1))
    return lengths[k]


def _deck_axis(poly, on_bridge=None):
    """A bridge outline's axis (a unit vector) and its centroid: its long axis, unless the
    tracks the map has on a bridge there (`on_bridge`: (lines, tree), the railway's and the
    trams' that OSM tags so) run across that, more metres of them than along it: then
    their direction. A bridge that carries a yard's five tracks over a street is wider
    than long (Hostivice, 12 m by 25: osm_area.track_decks joins the beds of tracks side
    by side into one outline), its ends were looked for across the tracks, none was found,
    and the deck took the height of the street under it, 3.8 m under every track at both
    ends. Only the tracks tagged as on a bridge: those passing under a road bridge cross
    its long axis too."""
    axis, c = _long_axis(poly)
    across = np.array([-axis[1], axis[0]])
    runs = [0.0, 0.0]
    if not on_bridge or on_bridge[1] is None:
        return axis, c
    lines, tree = on_bridge
    beds = []  # (the beds of those running across)
    for k in tree.query(poly, predicate="intersects"):
        inside = lines[k].intersection(poly)
        for part in getattr(inside, "geoms", [inside]):
            if part.geom_type != "LineString" or part.length < 1:
                continue
            d = np.subtract(part.coords[-1], part.coords[0])
            n = np.hypot(*d)
            if n < 1:
                continue
            for o, v in enumerate((axis, across)):
                if abs(d @ v) / n >= TRACK_ALONG:
                    runs[o] += part.length
                    if o:
                        beds.append(part.buffer(AXIS_BED))
    # (And their beds cover most of it: one tagged track crossing a long outline, another
    # bridge's under or over this one, isn't what the outline carries.)
    if runs[1] > runs[0] and unary_union(beds).intersection(poly).area >= AXIS_COVER * poly.area:
        return across, c
    return axis, c


def _long_axis(poly):
    """A polygon's long axis (a unit vector) and its centroid."""
    rect = list(poly.minimum_rotated_rectangle.exterior.coords)
    e1, e2 = np.subtract(rect[1], rect[0]), np.subtract(rect[2], rect[1])
    axis = e1 if np.hypot(*e1) >= np.hypot(*e2) else e2
    return axis / (np.hypot(*axis) or 1), np.array(poly.centroid.coords[0])


FACE_BIN = 8.0  # m along a deck: IPR's faces' height over the ends' line, a middle value per stretch this long


def own_profile(poly, ground, decks, road_tree, tracks=None, trams=None, elsewhere=None, scan=None, deck_tracks=None):
    """A bridge outline with no street on it (a railway bridge, say): level between
    the heights of its two ends (where it meets streets and paths, or where a railway
    or tram tracks along it come off it onto the ground), along its long axis, and on
    IPR's deck where IPR has one. `trams`: the tram lines, as `tracks`; `elsewhere`: as
    track_ends, as `scan`; `deck_tracks`: as _deck_axis's `on_bridge`."""
    axis, c = _deck_axis(poly, deck_tracks)
    ring = poly.exterior.buffer(3).exterior
    pts = np.array([ring.interpolate(d).coords[0] for d in np.arange(0, ring.length, 2.0)])
    hs = ground(pts[:, 0], pts[:, 1])
    on_road = np.zeros(len(pts), bool)
    if road_tree is not None:
        on_road = np.array([len(road_tree.query(shapely.points(x, y).buffer(2), predicate="intersects")) > 0 for x, y in pts])
    along = (pts - c) @ axis
    span = along.max() - along.min()
    outer = (along < along.min() + 0.2 * span) | (along > along.max() - 0.2 * span)
    ok = on_road & outer & ~np.isnan(hs)
    ends_t, ends_h = np.array([0.0]), np.array([np.nanpercentile(hs, 90)])
    if ok.sum() >= 2:
        t, h = (pts[ok] - c) @ axis, hs[ok]
        lo, hi = t < np.median(t), t >= np.median(t)
        if lo.any() and hi.any() and t[hi].mean() - t[lo].mean() > 5:
            ends_t = np.array([np.median(t[lo]), np.median(t[hi])])
            ends_h = np.array([np.median(h[lo]), np.median(h[hi])])
        else:
            ends_h = np.array([np.median(h)])
    # A railway along it: its ends are where the track comes off it, not where streets
    # pass near (those may run under it: the Semmering's lower viaduct over Hlubočepy
    # was laid at the valley's floor, 22 m under the track at either end).
    on_track = track_ends(poly, axis, c, ground, tracks, elsewhere=elsewhere, scan=scan, dips=True)
    if on_track is not None:
        ends_t, ends_h = on_track
    # A tram's bridge the same: where its tracks come off it onto the street. And with
    # either, not IPR's top over all of it, which is one height for the whole deck (the
    # railway bridge at Vysočany, falling 7 m, lay at its lower end's height): the tram viaduct over
    # Krejcárek, 240 m long and climbing, came out flat at 223.5 m (IPR's faces there take
    # in the road bridge crossing over it), 10-25 m over the streets the tracks run on into
    # at either end. IPR's faces still give its height point by point, near the line
    # between its ends.
    by_trams = on_track is None and (on_tram := track_ends(poly, axis, c, ground, trams, elsewhere=elsewhere, scan=scan)) is not None
    if by_trams:
        ends_t, ends_h = on_tram

    # Where IPR has the bridge itself (a face over most of the outline), its height is
    # IPR's top, whatever the ends say: a railway bridge's ends are embankments, not
    # streets, and the streets found near them are the ones passing under it (the bridge
    # at Holešovice came out 9 m low, on the water).
    x0, y0, x1, y1 = poly.bounds
    gx, gy = np.meshgrid(np.arange(math.ceil(x0), x1, 2.0), np.arange(math.ceil(y0), y1, 2.0))
    inside = shapely.contains_xy(poly, gx, gy)
    tops = [decks.get((int(round(x)), int(round(y)))) for x, y in zip(gx[inside], gy[inside])]
    have = [float(t.max()) for t in tops if t is not None]
    ipr_has = len(have) >= 10 and len(have) > 0.5 * len(tops)
    # (Tracks along the outline under IPR's deck, TRACK_UNDER over both their ends, run
    # under the bridge, not on it: the railway bridge over Argentinská at Holešovice took a
    # tram's ends in the street below, 184 m, under IPR's 191.8 m, and a road bridge at
    # Karlín the railway's under it, 7 m down.)
    if ipr_has and (on_track is not None or by_trams) and np.median(have) > ends_h.max() + TRACK_UNDER:
        on_track, by_trams = None, False
    if ipr_has and on_track is None and not by_trams:
        ends_t, ends_h = np.array([0.0]), np.array([float(np.median(have))])

    def line(xs, ys):
        if len(ends_t) == 1:
            return np.full(len(xs), ends_h[0])
        tt = (xs - c[0]) * axis[0] + (ys - c[1]) * axis[1]
        f = np.clip((tt - ends_t[0]) / (ends_t[1] - ends_t[0]), 0, 1)
        return ends_h[0] + (ends_h[1] - ends_h[0]) * f

    # Where IPR has a face the deck is on it, and where it has none (past its footprint's
    # edge, which the level's heights reach PAD beyond, and its last metres) the deck carries
    # on from the faces at that place along it, not back on the line between the ends: the
    # viaduct at Libeň (50.0923, 14.4650) is 213.3 m on IPR's faces (and in the scans), its
    # ends' line 211.1 m, and the lattice's points beside the outline and at its east end
    # took the line: the deck's edges sagged 2 m in the lattice's zigzag, walls along both.
    # Only where IPR has the bridge itself: faces over less of the outline are something
    # else's as often as the deck's (a railway bridge at Hostivař, 50.0615, 14.5165, has
    # faces 2.2 m under its track over half of it, and a tram bridge at Modřany, 50.0021,
    # 14.4071, faces up to 2.8 m over its tracks along a third: carried on, they took the
    # rest of each deck off the scans by as much, and its ends off their tracks).
    ix, iy = gx[inside], gy[inside]
    base = line(ix, iy)
    off = np.array([deck_at(decks, x, y, g) for x, y, g in zip(ix, iy, base)]) - base
    seen = np.isfinite(off)
    over_t, over = np.array([0.0]), np.array([0.0])
    if ipr_has and seen.sum() >= 10:
        t = (ix[seen] - c[0]) * axis[0] + (iy[seen] - c[1]) * axis[1]
        bins = np.floor(t / FACE_BIN).astype(int)
        keys = np.unique(bins)
        over_t = (keys + 0.5) * FACE_BIN
        over = np.array([np.median(off[seen][bins == k]) for k in keys])

    def height(xs, ys):
        h = line(xs, ys)
        ipr = np.array([deck_at(decks, x, y, g) for x, y, g in zip(xs, ys, h)])
        on = h + np.interp((xs - c[0]) * axis[0] + (ys - c[1]) * axis[1], over_t, over)
        return np.where(np.isnan(ipr), on, ipr)
    return height


def assign_levels(groups, companions=frozenset()):
    """Levels for the groups: bridges 1, 2, … from the lowest up and tunnels -1, -2, …
    from the highest down, so that no two groups overlapping at heights more than
    SAME apart share one. Survey companions take an available level after the
    existing groups have their levels, without renumbering structures elsewhere."""
    info, regular, deferred = [], [], []
    for k, g in enumerate(groups):
        shape = unary_union([p.shape for p in g])
        c = shape.representative_point()
        h = float(np.nanmean(g[0].height(np.array([c.x]), np.array([c.y]))))
        declared = {p.mapped_layer for p in g if p.mapped_layer is not None}
        nodes = frozenset(n for p in g for n in p.nodes)
        info.append((g, shape, h, g[0].kind, declared, nodes, any(p.ramp for p in g)))
        members = {i for p in g for i in p.members} if companions else set()
        (deferred if members and members <= companions else regular).append(k)
    tree = STRtree([q[1] for q in info])
    def priority(k):
        return info[k][2] if info[k][3] == "bridge" else -info[k][2]

    order = sorted(regular, key=priority) + sorted(deferred, key=priority)
    level = {}
    for k in order:
        g, shape, _, kind, declared, nodes, stairs = info[k]
        taken = set()
        companion = k in deferred
        minimum, maximum = 1, math.inf
        for o in tree.query(shape, predicate="dwithin", distance=BESIDE):
            if o == k or o not in level or info[o][3] != kind:
                continue
            # Explicitly separate decks can be fully nested, with no nearby
            # exterior edge to sample. Their mapped layers remain distinct.
            mapped_apart = bool(declared and info[o][4] and declared.isdisjoint(info[o][4]) and nodes.isdisjoint(info[o][5]))
            if mapped_apart:
                taken.add(level[o])
                if not companion:
                    continue
            # Over each other or side by side: a level's heights are on the terrain's lattice
            # and reach PAD past each piece, so steps going down beside a bridge's deck, or
            # a jetty at the water's level, would pull the deck's edge down with them. Where
            # the two are close, are they anywhere more than SAME apart?
            near = shape.exterior if shape.geom_type == "Polygon" else shape.boundary
            near = near.intersection(info[o][1].buffer(BESIDE))
            overlap = shape.intersection(info[o][1]) if companion else None
            common = overlap is not None and overlap.area > 0
            if common:
                # One deck may sit inside the other. Drop point or line contacts
                # alongside the common area before sampling its whole perimeter.
                near = overlap.buffer(0).boundary
            if not common and (near.is_empty or near.length < 0.5):
                continue
            lines = shapely.get_parts(near) if common else (near,)
            ps = [line.interpolate(d) for line in lines for d in np.arange(0, line.length, 3.0)]
            if common:
                ps.append(overlap.representative_point())
            xs, ys = np.array([q.x for q in ps]), np.array([q.y for q in ps])
            with np.errstate(invalid="ignore"):
                difference = piece_height(g, xs, ys) - piece_height(info[o][0], xs, ys)
            if common and not np.isfinite(difference).all():
                raise ValueError("survey companion overlaps a bridge whose height is unknown")
            # (Stairs lie over or under the deck they leave in plan, a metre or two off its
            # height: they share its level only where they're at its height.)
            # A separate tunnel floor can win a lattice corner at a nearby
            # portal. A 3 m difference there becomes a ramp over a single
            # cell. Preserve the shared floor at actual tunnel junctions.
            separate_bores = kind == "tunnel" and nodes.isdisjoint(info[o][5])
            same = STAIRS_SAME if stairs or info[o][6] else TUNNEL_SAME if separate_bores else SAME
            if np.nanmax(np.abs(difference), initial=0) > same:
                taken.add(level[o])
                if companion:
                    if np.nanmax(difference, initial=0) > same:
                        minimum = max(minimum, level[o] + 1)
                    if np.nanmin(difference, initial=0) < -same:
                        maximum = min(maximum, level[o] - 1)
        step = 1 if kind == "bridge" else -1
        lv = minimum if companion else step
        while lv in taken:
            lv += step
        if companion and lv > maximum:
            at = shape.representative_point()
            raise ValueError(f"survey companion near ({at.x:.0f}, {at.y:.0f}) cannot fit between the existing bridge levels")
        level[k] = lv
        for p in g:
            p.level = lv
    return max((abs(v) for v in level.values()), default=0)


def piece_height(group, xs, ys):
    """A group's height at points: that of the piece nearest to each."""
    pts = shapely.points(xs, ys)
    d = np.array([shapely.distance(p.shape, pts) for p in group])
    h = np.array([p.height(xs, ys) for p in group])
    return h[np.argmin(d, axis=0), np.arange(len(xs))]


def rasterise(all_pieces, tiles, N, T, step, gx0, gy0):
    """Per tile: {level: heights on the terrain's lattice (NaN away from that level's
    pieces)}, each point from the nearest piece of the level."""
    out = {}
    near = {}
    for p in all_pieces:
        minx, miny, maxx, maxy = p.shape.bounds
        grown = p.shape.buffer(PAD)
        for i in range(math.floor((minx - PAD - gx0) / T), math.floor((maxx + PAD - gx0) / T) + 1):
            for j in range(math.floor((miny - PAD - gy0) / T), math.floor((maxy + PAD - gy0) / T) + 1):
                if (i, j) not in tiles:
                    continue
                tx0, ty0 = gx0 + i * T, gy0 + j * T
                xs, ys = np.meshgrid(tx0 + np.arange(N + 1) * step, ty0 + np.arange(N + 1) * step)
                inside = shapely.contains_xy(grown, xs, ys)
                if not inside.any():
                    continue
                arr = out.setdefault((i, j), {}).setdefault(p.level, np.full((N + 1, N + 1), np.nan, dtype=np.float32))
                if p.ramp:  # (its heights are its own profile: the level is here, the lattice has nothing of it)
                    continue
                dist = near.setdefault((i, j, p.level), np.full((N + 1, N + 1), np.inf, dtype=np.float32))
                d = np.full(xs.shape, np.inf, dtype=np.float32)
                d[inside] = shapely.distance(p.shape, shapely.points(xs[inside], ys[inside]))
                mine = inside & (d < dist)
                if mine.any():
                    arr[mine] = p.height(xs[mine], ys[mine])
                    dist[mine] = d[mine]
                # Where two pieces of a level lie over each other, the higher one is what's
                # on top: the bridge, not the steps down from it or the road beneath that
                # got the same level.
                both = inside & (d == 0) & (dist == 0) & ~mine
                if both.any():
                    arr[both] = np.fmax(arr[both], p.height(xs[both], ys[both]))
    return out


def outlines_per_tile(all_pieces, tile_boxes):
    """Per tile: {level: polygons (as rings) of that level's pieces inside the tile}."""
    from osm_area import _polys, _rings
    by_level = defaultdict(list)
    for p in all_pieces:
        by_level[p.level].append(p.shape)
    out = defaultdict(dict)
    for level, shapes in by_level.items():
        merged = unary_union(shapes)
        tree = STRtree(list(tile_boxes.values()))
        keys = list(tile_boxes)
        for k in tree.query(merged, predicate="intersects"):
            polys = [_rings(q) for q in _polys(merged.intersection(tile_boxes[keys[k]])) if q.area > 0.5]
            if polys:
                out[keys[k]][level] = polys
    return out


def merge_ways(ways):
    """Combine duplicate ways, then identify loose ends on the complete structure graph.

    Legacy caches retain their old flags. Mixing legacy and observed-contact
    records in one connected component is ambiguous: refresh its streets chunks.
    Keep the chosen original dict so solve/pieces can leave raised/scrap evidence
    for the caller's pads(), as before.
    """
    records = defaultdict(list)
    for w in ways:
        records[w["id"]].append(w)
    merged, mode = {}, {}
    for ident, rows in records.items():
        w = max(rows, key=lambda r: (len(r["nodes"]), tuple(r["nodes"])))
        versions = {"on_ground" in row for row in rows}
        if len(versions) != 1:
            raise ValueError(f"bridge way {ident} combines old and new streets cache formats; rebuild its streets chunks")
        current = versions.pop()
        field = "on_ground" if current else "grade"
        if any(len(row[field]) != len(row["nodes"]) for row in rows):
            raise ValueError(f"bridge way {ident} has incomplete ground-contact data; rebuild its streets chunks")
        observed = {n for row in rows for n, yes in zip(row["nodes"], row[field]) if yes}
        w[field] = [n in observed for n in w["nodes"]]
        merged[ident], mode[ident] = w, current

    by_node = defaultdict(set)
    uses = defaultdict(int)
    for ident, w in merged.items():
        for n in w["nodes"]:
            by_node[n].add(ident)
            uses[n] += 1
    # Disjoint old/new components can coexist during a selective regional refresh;
    # connected ones cannot silently combine two meanings of a true grade flag.
    unseen = set(merged)
    while unseen:
        start = unseen.pop()
        pending = [start]
        while pending:
            ident = pending.pop()
            for n in merged[ident]["nodes"]:
                for other in by_node[n]:
                    if mode[other] != mode[start]:
                        raise ValueError(f"bridge sources at OSM node {n} combine old and new streets cache formats; rebuild its streets chunks")
                    if other in unseen:
                        unseen.remove(other)
                        pending.append(other)
    on_ground = {n for ident, w in merged.items() if mode[ident]
                 for n, yes in zip(w["nodes"], w["on_ground"]) if yes}
    # A tunnel's dead end is no portal where its tunnels meet the ground somewhere else:
    # the shelter's passages beside Žižkovský tunel end inside Vítkov, and taken for
    # portals on the hillside 30–60 m over the tunnel they pulled its floor up 56 % from
    # Thámova (and the face over its mouth stayed shut: dtm_heights.FACE_RISE). Tunnels
    # that meet the ground nowhere keep their dead ends for portals, as bridges do.
    grounded = set()
    seen = set()
    for start in (k for k in merged if merged[k]["kind"] == "tunnel"):
        if start in seen:
            continue
        group, pending = [], [start]
        seen.add(start)
        while pending:
            ident = pending.pop()
            group.append(ident)
            for n in merged[ident]["nodes"]:
                for other in by_node[n]:
                    if other not in seen and merged[other]["kind"] == "tunnel":
                        seen.add(other)
                        pending.append(other)
        if any(n in on_ground for ident in group for n in merged[ident]["nodes"]):
            grounded.update(group)
    for ident, w in merged.items():
        if mode[ident]:
            ends = {w["nodes"][0], w["nodes"][-1]}
            loose = ident not in grounded
            w["on_ground"] = [n in on_ground for n in w["nodes"]]
            w["grade"] = [n in on_ground or (loose and n in ends and uses[n] == 1) for n in w["nodes"]]
    return [merged[k] for k in sorted(merged)]


# ---- Which level a street or a tram track is on ------------------------------------------

ON_WAY = 0.3  # m: a street's edge this close to a structure way is that way (they're the same line in the map; another way may run a metre beside it, under it or over it)
ALONG = 0.5  # a track at more than 60° to a bridge's ways isn't on that bridge: it crosses under or over it
OUTLINE = 60.0  # m: as far as a bridge's outline reaches from its ways
CAR_ROADS = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street",
             "service", "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link"}
ON_TRACK = 1.0  # m: a railway this close to a railway bridge's track is that track
TAGGED_ON = 0.3  # m: a railway this close to a track OSM tags as on a bridge is that track
BY_WAY = 12.0  # m: a tram track this close to a bridge's way runs along it, or crosses it
# m: a track is in a street on the ground (and so under a deck over it, not on it) where it
# runs inside the street this far on end; a path on the ground that only crosses under the
# deck covers a few metres of it (the tram ramp up to Barrandov: each footway and track
# passing under it put 4–7 m of both its tracks on the ground, 20–29 m down).
IN_STREET = 15.0


class OnLevels:
    """Which level each street and each stretch of tram track is on, from the levels the
    ways got (`ways`: [{kind, level, pts}], kept with the terrain layer) and each tile's
    level outlines. Where two bridges cross, the game can't tell from the outlines alone
    which deck a street's paint or a tram's tracks belong to."""

    def __init__(self, ways, tiles, tracks=()):
        self.ways = ways
        self.stair_levels = {k: w["level"] for w in ways for k in w.get("stair_edges", ())}
        self.lines = [LineString(w["pts"]) for w in ways]
        self.tree = STRtree(self.lines) if ways else None
        # The railway bridges' own tracks, {level, pts} (structures.build's tracks_out); a
        # railway tunnel's (level below 0) and one's track on the ground (0) apart.
        self.tracks = [t for t in tracks if t["level"] > 0]
        self.tunnel_tracks = [t for t in tracks if t["level"] <= 0]
        self.track_lines = [LineString(t["pts"]) for t in self.tracks]
        self.track_tree = STRtree(self.track_lines) if self.tracks else None
        self.tiles = tiles
        self._shapes = {}

    def edge(self, e):
        """The level of a street on a bridge or in a tunnel (a network edge with `pts`),
        or None: that of the structure ways most of it runs along."""
        if e.get("hw") == "steps" and e.get("id") in self.stair_levels:
            return self.stair_levels[e["id"]]
        kind = "bridge" if e.get("bridge") else "tunnel" if e.get("tunnel") else None
        if not kind or self.tree is None or len(e["pts"]) < 2:
            return None
        line = LineString(e["pts"])
        n = max(3, int(line.length / 3))
        pts = shapely.points([line.interpolate((k + 0.5) / n, normalized=True).coords[0] for k in range(n)])
        # Each point votes for the way of its kind nearest to it (a ramp down beside a
        # bridge runs within a metre of the bridge's own way in plan).
        best = {}
        hit, near = self.tree.query(pts, predicate="dwithin", distance=ON_WAY)
        for k, o in zip(hit, near):
            if self.ways[o]["kind"] == kind:
                d = self.lines[o].distance(pts[k])
                if k not in best or d < best[k][0]:
                    best[k] = (d, self.ways[o]["level"])
        votes = defaultdict(int)
        for _, lv in best.values():
            votes[lv] += 1
        return max(votes, key=lambda lv: (votes[lv], -abs(lv))) if votes else None

    def stretches(self, e):
        """Where an edge made of several ways changes level along itself: [[metres from
        its start, level], …] from 0 on, or None when it's on one level throughout (see
        edge). A slip road off a bridge is one edge of two ways, the second on a level of
        its own once it has parted from the deck."""
        kind = "bridge" if e.get("bridge") else "tunnel" if e.get("tunnel") else None
        if not kind or self.tree is None or len(e["pts"]) < 2:
            return None
        line = LineString(e["pts"])
        n = max(3, int(line.length / 3))
        pts = shapely.points([line.interpolate((k + 0.5) / n, normalized=True).coords[0] for k in range(n)])
        best = {}
        hit, near = self.tree.query(pts, predicate="dwithin", distance=ON_WAY)
        for k, o in zip(hit, near):
            if self.ways[o]["kind"] == kind:
                d = self.lines[o].distance(pts[k])
                if k not in best or d < best[k][0]:
                    best[k] = (d, self.ways[o]["level"])
        out = []
        for k in range(n):
            if k in best and (not out or out[-1][1] != best[k][1]):
                out.append([round(k / n * line.length, 1) if out else 0.0, best[k][1]])
        return out if len(out) > 1 else None

    def _cut_along(self, line, pts):
        """(index of each of `pts` on `line`, the cut way it runs along there)."""
        hit, near = self.tree.query(pts, predicate="dwithin", distance=ON_WAY)
        for k, o in zip(hit, near):
            if not self.ways[o].get("cut"):
                continue
            # Along it, not across it (the underpass's own street, under the bridge).
            s, t = line.project(pts[k]), self.lines[o].project(pts[k])
            a, b = line.interpolate(s - 1), line.interpolate(s + 1)
            c, d = self.lines[o].interpolate(t - 1), self.lines[o].interpolate(t + 1)
            u, v = (b.x - a.x, b.y - a.y), (d.x - c.x, d.y - c.y)
            if abs(u[0] * v[0] + u[1] * v[1]) > 0.9 * math.hypot(*u) * math.hypot(*v):
                yield int(k), o

    def over_ipr(self, e):
        """Whether a street over_cutting puts on a deck runs onto one of IPR's
        (ipr_bridges) rather than a cutting's: its deck ends meet the street as any
        bridge's do (tin_tiles holds their landings), not at the terrain's own height."""
        if self.tree is None or len(e["pts"]) < 2:
            return False
        line = LineString(e["pts"])
        n = max(3, int(line.length / 1.5))
        pts = shapely.points([line.interpolate((k + 0.5) / n, normalized=True).coords[0] for k in range(n)])
        return any(self.ways[o].get("ipr") for _, o in self._cut_along(line, pts))

    def over_cutting(self, e):
        """Where a street on the ground crosses an underpass's cutting on a bridge of
        cuttings' (the ways marked `cut`): [[metres from its start, level], …] from 0 on
        (level 0 the ground), or None."""
        if e.get("bridge") or e.get("tunnel") or self.tree is None or len(e["pts"]) < 2:
            return None
        line = LineString(e["pts"])
        n = max(3, int(line.length / 1.5))
        pts = shapely.points([line.interpolate((k + 0.5) / n, normalized=True).coords[0] for k in range(n)])
        on = {k: self.ways[o]["level"] for k, o in self._cut_along(line, pts)}
        if not on:
            return None
        out = []
        for k in range(n):
            lv = on.get(k, 0)
            if not out or out[-1][1] != lv:
                out.append([round(k / n * line.length, 1) if out else 0.0, lv])
        return out if len(out) > 1 or out[0][1] else None

    def shapes(self, key):
        """A tile's bridge levels as (level, prepared shape)."""
        if key not in self._shapes:
            out = []
            for lv in self.tiles.get(key, []):
                if lv["kind"] == "bridge":
                    shape = unary_union([Polygon(p[0], p[1:]).buffer(0) for p in lv["polys"]])
                    shapely.prepare(shape)
                    out.append((lv["level"], shape))
            self._shapes[key] = out
        return self._shapes[key]

    def along(self, level, p, d):
        """How nearly a track at `p` heading `d` (a unit vector) runs along a bridge way
        of `level`: 1 along it, 0 across it. Of the ways within BY_WAY the one it follows
        best; with none that close, the longest within OUTLINE (a wide bridge's outline
        reaches well past its ways); 0.6 with none at all (a bridge of the tram's own,
        drawn as an outline alone)."""
        def score(o):
            s = self.lines[o].project(p)
            a, b = self.lines[o].interpolate(max(0, s - 10)), self.lines[o].interpolate(s + 10)
            length = math.hypot(b.x - a.x, b.y - a.y)
            return abs((b.x - a.x) * d[0] + (b.y - a.y) * d[1]) / length if length > 1e-6 else 0.0
        if self.tree is None:
            return 0.6
        mine = lambda reach: [o for o in self.tree.query(p, predicate="dwithin", distance=reach)  # noqa: E731
                              if self.ways[o]["kind"] == "bridge" and self.ways[o]["level"] == level]
        close = mine(BY_WAY)
        if close:
            return max(score(o) for o in close)
        far = mine(OUTLINE)
        return score(max(far, key=lambda o: self.lines[o].length)) if far else 0.6

    def tram_cut(self, levels, p):
        """Of `levels`, those of a deck cuttings() gave a tram track (a way marked `cut`,
        hw "tram") within ON_TRACK of `p`: the track there is on it, tagged or not."""
        if self.tree is None:
            return []
        return sorted({self.ways[o]["level"] for o in self.tree.query(p, predicate="dwithin", distance=ON_TRACK)
                       if self.ways[o].get("cut") and self.ways[o].get("hw") == "tram" and self.ways[o]["level"] in levels})

    def car_deck(self, level, p):
        """Whether a bridge of `level` carries a car road within OUTLINE of `p`."""
        return self.tree is not None and any(
            self.ways[o]["kind"] == "bridge" and self.ways[o]["level"] == level and self.ways[o].get("hw") in CAR_ROADS
            for o in self.tree.query(p, predicate="dwithin", distance=OUTLINE))

    def own_track(self, levels, p, d):
        """Of `levels`, those with a railway bridge whose own track runs within ON_TRACK of
        `p` along `d` (a unit vector), and those with one within BY_WAY that doesn't (a
        railway crossing under or over it)."""
        if self.track_tree is None:
            return [], []
        own, near = set(), set()
        for o in self.track_tree.query(p, predicate="dwithin", distance=BY_WAY):
            line, level = self.track_lines[o], self.tracks[o]["level"]
            near.add(level)
            if line.distance(p) > ON_TRACK:
                continue
            s = line.project(p)
            a, b = line.interpolate(max(0, s - 2)), line.interpolate(s + 2)
            length = math.hypot(b.x - a.x, b.y - a.y)
            if length > 1e-6 and abs((b.x - a.x) * d[0] + (b.y - a.y) * d[1]) / length >= TRACK_ALONG:
                own.add(level)
        return sorted(own & set(levels)), sorted((near - own) & set(levels))

    def rails(self, key, rails, roads=None, kind="tram", heights=None):
        """The stretches of a tile's tracks of `kind` on a bridge: [{level, pts}].
        A stretch over two decks at once (one bridge crossing another) is on the one it
        runs along, and one that only crosses a bridge's outline, or lies in a street on
        the ground, is under it. With `heights` (tile_heights.TileHeights), the tracks are
        then settled where that left a step in them (settle_levels). With heights that know
        the whole railway (rail_reach.RailReach: `lines`, `tree`), the railway is settled
        with SETTLE_BEYOND of it past the tile's edges, on the decks there, and only the
        tile's own part kept: settled a tile at a time, a run out to the edge was a loose end,
        and two tiles laid one track differently. At Malešice a track on a deck 12 m over
        the ground ran 48 m to the edge in one tile and stayed up, and 11 m on in the next,
        which brought it down: a step of 9.5 m at the seam."""
        shapes = self.shapes(key)
        out = []
        if not shapes:
            return out
        own_box = None
        if heights is not None and kind == "rail" and getattr(heights, "tree", None) is not None:
            own_box = box(*heights.box(key))
            wide = box(*own_box.buffer(SETTLE_BEYOND, join_style="mitre").bounds)
            rails = [{"kind": "rail", "pts": list(g.coords)} for o in heights.tree.query(wide)
                     for g in shapely.get_parts(heights.lines[o].intersection(wide))
                     if g.geom_type == "LineString" and len(g.coords) > 1]
            x0, y0, x1, y1 = wide.bounds
            keys = {heights.key(x, y) for x in np.arange(x0, x1 + 1, 50.0) for y in np.arange(y0, y1 + 1, 50.0)}
            by_level = defaultdict(list)
            for k in keys:
                for lv, shape in self.shapes(k):
                    by_level[lv].append(shape)
            shapes = []
            for lv, parts in by_level.items():
                shape = unary_union(parts)
                shapely.prepare(shape)
                shapes.append((lv, shape))
        # A track in a street on the ground is on the ground, whatever is over it (it may
        # run along under a viaduct). `roads`: the tile's street polygons by kind.
        on_street = on_bridge = None
        if roads:
            polys = lambda kinds: unary_union([Polygon(r[0], r[1:]).buffer(0) for k in kinds for r in roads.get(k, [])])  # noqa: E731
            on_street, on_bridge = polys([k for k in roads if k != "bridge"]), polys(["bridge"])
        # The railway OSM tags as on a bridge, where the map says (a map from before it did:
        # None, and every track may be a bridge's own).
        tagged = getattr(heights, "bridged", None) if kind == "rail" else None
        if tagged is None and kind == "rail" and own_box is None:
            lines = [LineString(r["pts"]) for r in rails if r["kind"] == kind and r.get("bridge") and len(r["pts"]) > 1]
            tagged = STRtree(lines) if lines else None
        tracks = []  # [(pieces, the level of each)]
        for r in rails:
            if r["kind"] != kind or len(r["pts"]) < 2:
                continue
            ps = [r["pts"][0]]
            for a, b in zip(r["pts"], r["pts"][1:]):
                n = max(1, math.ceil(math.dist(a, b) / 4))
                ps += [[a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n] for k in range(1, n + 1)]
            pieces = [(a, b, shapely.Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)) for a, b in zip(ps, ps[1:]) if math.dist(a, b) > 1e-6]
            # (Not one OSM tags as on a bridge: the tram over Mezi Vodami lies over the street
            # and the footways under it, which took its whole span to the ground.)
            in_street = [on_street is not None and not r.get("bridge") and on_street.contains(m) and not on_bridge.contains(m)
                         for _, _, m in pieces]
            # (Only a run of IN_STREET or more: a path crossing under the deck isn't the street it
            # lies in. A run that reaches the track's end here goes on in the next tile.)
            k = 0
            while k < len(pieces):
                if not in_street[k]:
                    k += 1
                    continue
                end = k
                while end < len(pieces) and in_street[end]:
                    end += 1
                if 0 < k and end < len(pieces) and sum(math.dist(pieces[n][0], pieces[n][1]) for n in range(k, end)) < IN_STREET:
                    in_street[k:end] = [False] * (end - k)
                k = end
            # (A tram OSM doesn't tag as on a bridge is on the ground: at Nádraží Hostivař the
            # trams pass under Průmyslová's bridge, along its outline, and were laid on its deck.)
            untagged_tram = kind == "tram" and not r.get("bridge")
            chosen = []
            for (a, b, m), street in zip(pieces, in_street):
                length = math.dist(a, b)
                on = [lv for lv, shape in shapes if shape.contains(m)]
                level = 0
                if on and (street or untagged_tram):
                    # (But the deck cuttings() put the track itself on, over a footway's cutting,
                    # in its bed: the map's trambed counts as a street.)
                    on = self.tram_cut(on, m) if untagged_tram else []
                # A railway on a railway bridge's own track is on that bridge, whatever
                # else runs along under it: a footbridge parallel to the Semmering's lower
                # viaduct in the valley under it took a stretch of its track 23 m down.
                d = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
                own, crossed = self.own_track(on, m, d) if on and kind == "rail" else ([], [])
                # One near a railway bridge's track and not along it crosses under (or over)
                # it: the line in the valley under the Semmering's lower viaduct, at an angle,
                # was laid on the deck (an outline with no ways on it took every track).
                on = [lv for lv in on if lv not in crossed or lv in own]
                # One OSM doesn't tag as on a bridge, by a track it does: it passes under that
                # one's bridge, however nearly along it. By Libeň (50.0923, 14.4650) the tracks
                # on the ground run under the viaduct within a metre of its own for 95 m, were
                # laid on its deck 12 m up, and the tracks either side were carried up to it.
                if on and tagged is not None and len(tagged.query(m, predicate="dwithin", distance=TAGGED_ON)) == 0 \
                        and len(tagged.query(m, predicate="dwithin", distance=BY_WAY)):
                    on, own = [], []
                # A railway isn't on a car road's deck, only on a railway bridge's own track or
                # along a deck's footway: it ran along under the Štěrboholská radiála's flyover
                # over the yard at Malešice, and was laid on it, 12 m up.
                if kind == "rail" and not own:
                    on = [lv for lv in on if not self.car_deck(lv, m)]
                if own:
                    level = max(own)
                elif on:
                    # On the deck it runs along; not on one it only passes under (the
                    # trams on the embankment under Železniční most were laid on the
                    # railway bridge's footways, 4 m up).
                    score = {lv: round(self.along(lv, m, d), 2) for lv in on}
                    best = max(on, key=lambda lv: (score[lv], -lv))
                    if score[best] >= ALONG:
                        level = best
                chosen.append(level)
            tracks.append((pieces, chosen))
        if heights is not None and tracks:
            # (A deck's heights reach a few metres past its outline: only inside it, within
            # 0.4 m, as the game lays a track on a level.)
            outline = {lv: shape.buffer(0.4) for lv, shape in shapes}
            for shape in outline.values():
                shapely.prepare(shape)

            def height(level, x, y):
                if level == 0:
                    return heights.ground(x, y)
                if level not in outline or not outline[level].contains(shapely.Point(x, y)):
                    return math.nan
                h = heights.level_height(key if own_box is None else heights.key(x, y), level, x, y)
                return math.nan if h is None else h
            settle_tracks(tracks, height)
        for (pieces, chosen), r in zip(tracks, [r for r in rails if r["kind"] == kind and len(r["pts"]) >= 2]):
            # (A tram OSM doesn't tag as on a bridge is on a deck only of cuttings()'
            # over a footway: marked, for tram_ribbons, whose bed runs up to its ends.)
            cut = {"cut": True} if kind == "tram" and not r.get("bridge") else {}
            cur, cur_level = None, 0
            for (a, b, _), level in zip(pieces, chosen):
                if level != cur_level:
                    if cur and cur_level:
                        out.append({"level": cur_level, "pts": cur, **cut})
                    cur, cur_level = [[round(a[0], 2), round(a[1], 2)]], level
                if cur is not None:
                    cur.append([round(b[0], 2), round(b[1], 2)])
            if cur and cur_level:
                out.append({"level": cur_level, "pts": cur, **cut})
        if own_box is not None:  # (only the tile's own part of the railway settled beyond it)
            mine = []
            for s in out:
                for g in shapely.get_parts(LineString(s["pts"]).intersection(own_box)):
                    if g.geom_type == "LineString" and g.length > 0.01:
                        mine.append({"level": s["level"], "pts": [[round(x, 2), round(y, 2)] for x, y in g.coords]})
            out = mine
        return out


# m: where a track's runs on two levels (a deck, the ground) meet, they may differ in height
# this much; more is a step no tram climbs.
SETTLE_STEP = 1.0
# m: the longest run that may take its neighbours' level for it, and one out to a loose end.
SETTLE_RUN = 80.0
SETTLE_LOOSE = 30.0
SETTLE_BEYOND = 150.0  # m of the railway past a tile's edges it is settled with (OnLevels.rails)
SETTLE_GRADE = 0.1  # and a run is no steeper than this on its new level, between two samples


def settle_tracks(tracks, height, rounds=4):
    """settle_levels for a tile's tracks [(pieces, levels)], in place, each track's ends held
    by the levels of the tracks that meet it there (at a junction, at a switch partway along
    another, where the map's next way begins): settled alone, a track ran on onto a deck up
    to where it met one on the ground, and the step was only moved there."""
    def key(p):
        return (round(p[0], 1), round(p[1], 1))
    at = defaultdict(list)  # a point: the pieces of tracks that start or end there
    for n, (pieces, _) in enumerate(tracks):
        for i, (a, b, *_) in enumerate(pieces):
            at[key(a)].append((n, i))
            at[key(b)].append((n, i))
    for _ in range(rounds):
        moved = False
        for n, (pieces, levels) in enumerate(tracks):
            if not pieces:
                continue
            def meet(p, n=n):
                return sorted({tracks[m][1][i] for m, i in at[key(p)] if m != n}) or None
            new = settle_levels([(a, b) for a, b, *_ in pieces], levels, height, meet(pieces[0][0]), meet(pieces[-1][1]))
            if new != levels:
                levels[:] = new
                moved = True
        if not moved:
            return


def settle_levels(pieces, levels, height, before=None, after=None):
    """A track's levels (one a piece, `pieces` [(a, b)] end to end, 0 the ground) without
    steps where they change: where a run on one level makes a step of more than SETTLE_STEP
    with the runs either side, it takes their level, if that level is there all along it,
    joins them within SETTLE_STEP and runs on without a step of its own.
    `height(level, x, y)` in m, NaN where the level isn't. `before`, `after`: the levels of
    the tracks the first piece's start and the last one's end meet, or None (the tile's edge,
    a track's end).

    Which level a stretch of track is on comes from the map's outlines, the ways on them and
    the streets round it, and in places they say what can't be. A tram crossing under a
    flyover at an angle was laid on it for its few metres there (Těšnov, 7 m up), and one
    running in a street on a deck was put under it, on the ground 7 m down (on Štvanice,
    where the street on Hlávkův most is paved as a street). Heights settle it: a track runs
    on, so the shorter run is wrong. Shortest first, until nothing changes."""
    levels = list(levels)
    n = len(levels)
    if n < 2:
        return levels
    lengths = [math.dist(a, b) for a, b in pieces]

    def at(level, i, back):
        """The height of `level` where piece i starts (i == n: where the last ends), or, where
        the level's outline stops just short of it, a piece back (`back`) or on."""
        p = pieces[i][0] if i < n else pieces[-1][1]
        h = height(level, *p)
        if math.isnan(h):
            q = (pieces[i - 1][0] if back else pieces[i][1]) if (0 < i if back else i < n) else None
            h = height(level, *q) if q is not None else h
        return h

    def gap(h0, h1):
        return abs(h0 - h1) if not (math.isnan(h0) or math.isnan(h1)) else 0.0

    def step(i, l0, l1):  # at the start of piece i (i == n: the end of the last)
        if 0 < i < n:
            return gap(at(l0, i, True), at(l1, i, False))
        # (Against the tracks met there: the nearest of them.)
        if i == 0:
            return min(gap(at(m, 0, True), at(l1, 0, False)) for m in before) if before else 0.0
        return min(gap(at(l0, n, True), at(m, n, False)) for m in after) if after else 0.0

    def fits(s, e, level):
        pts = [pieces[s][0]] + [b for _, b in pieces[s:e]]
        hs = [height(level, x, y) for x, y in pts]
        if any(math.isnan(h) for h in hs):
            return False
        return all(abs(hs[k + 1] - hs[k]) <= SETTLE_STEP + SETTLE_GRADE * lengths[s + k] for k in range(len(hs) - 1))

    while True:
        runs, s = [], 0
        for i in range(1, n + 1):
            if i == n or levels[i] != levels[s]:
                runs.append((s, i))
                s = i
        # (And decks of two levels end to end, which can go down onto the ground only as one:
        # under Barrandovský most's ramps a tram had a piece on one and 60 m on the other.)
        decks, k = [], 0
        while k < len(runs):
            m = k
            while m + 1 < len(runs) and levels[runs[k][0]] and levels[runs[m + 1][0]]:
                m += 1
            if m > k:
                decks.append((runs[k][0], runs[m][1]))
            k = m + 1
        best = None
        for s, e in runs + decks:
            run = sum(lengths[s:e])
            # (A run out to a loose end, the tile's edge most often, goes on beyond, and how far
            # isn't known here: only a short one, and only once the runs inside are settled. At
            # the foot of the tram ramp up to Barrandov a deck run of 53 m out to the edge was
            # the shorter, and went down onto the ground; a tram crossing under a flyover at
            # Strašnice, on the edge, stayed on it.)
            loose = (s == 0 and not before) or (e == n and not after)
            rank = (loose, run)
            if run > (SETTLE_LOOSE if loose else SETTLE_RUN) or (best and rank >= best[0]):
                continue
            prev, nxt = levels[s - 1] if s else None, levels[e] if e < n else None
            now = step(s, prev, levels[s]) + step(e, levels[e - 1], nxt)
            if now <= SETTLE_STEP:
                continue
            options = {prev, nxt} | set(before or [] if s == 0 else []) | set(after or [] if e == n else [])
            for level in options - {None} - set(levels[s:e]):
                ends = [step(s, prev, level), step(e, level, nxt)]
                if max(ends) <= SETTLE_STEP and sum(ends) < now and fits(s, e, level):
                    best = (rank, s, e, level)
        if best is None:
            return levels
        _, s, e, level = best
        levels[s:e] = [level] * (e - s)


def extend_stair_landings(ways, pieces, ground_edges, ground):
    """A short deck landing may end directly at steps mapped without bridge=yes.
    Pin the landing to its deck and carry the descent along the unbranched
    flights to the first ground path, instead of dropping to earth at the top."""
    steps = defaultdict(list)
    paths = set()
    # Tunnel tags can outlive a shallow bore dropped by drop_shallow.
    underground = {str(n) for w in ways if w["kind"] == "tunnel" and w["hw"] == "steps" for n in w["nodes"]}
    for e in ground_edges:
        if e.get("bridge") or (e.get("tunnel") and (e.get("hw") != "steps" or
                any(str(e.get(k)) in underground for k in ("u", "v")))):
            continue
        for key in ("u", "v"):
            node = str(e.get(key))
            if e.get("hw") == "steps":
                steps[node].append(e)
            else:
                paths.add(node)
    for w, piece in zip(ways, pieces):
        if not piece.ramp or w.get("hw") != "footway":
            continue
        pts = piece.ramp["pts"]
        if LineString(w["pts"]).length >= LANDING:
            continue
        end = 0 if pts[0][2] < pts[-1][2] else -1
        high = pts[-1 if end == 0 else 0][2]
        if high - pts[end][2] < 2 or not w["grade"][end] or w["grade"][-1 if end == 0 else 0]:
            continue
        node = str(w["nodes"][end])
        flight = [pts[end][:2]]
        ids = []
        while node not in paths:
            choices = [e for e in steps.get(node, ()) if e["id"] not in ids]
            if len(choices) != 1 or len(ids) >= 8:
                break
            e = choices[0]
            forward = str(e["u"]) == node
            segment = e["pts"] if forward else e["pts"][::-1]
            if math.dist(segment[0], flight[-1]) > .1:
                break
            flight.extend(segment[1:])
            ids.append(e["id"])
            node = str(e["v"] if forward else e["u"])
        if not ids or node not in paths:
            continue
        line = LineString(flight)
        bottom = ground(*np.array(flight[-1], float)[:, None])[0]
        if not (1 < high - bottom <= .85 * line.length and line.length <= 40):
            continue
        landing = pts[::-1] if end == 0 else pts
        profile = [[x, y, high] for x, y, _ in landing]
        s = np.cumsum(np.linalg.norm(np.diff(flight, axis=0), axis=1))
        profile.extend([x, y, round(float(high + (bottom - high) * d / line.length), 2)]
                       for (x, y), d in zip(flight[1:], s))
        # Extend only the sampler beyond the square ends. Rounding the
        # polygon can otherwise put the last row of vertices off the ramp.
        for first in (True, False):
            a, b = (profile[0], profile[1]) if first else (profile[-1], profile[-2])
            d = np.subtract(a[:2], b[:2])
            q = np.round(a[:2] + d * (.3 / (np.linalg.norm(d) or 1)), 2)
            profile.insert(0 if first else len(profile), [*q.tolist(), a[2]])
        piece.ramp["pts"] = profile
        piece.shape = piece.shape.union(line.buffer(piece.ramp["w"] / 2, cap_style="flat"))
        w["stair_edges"] = ids
        w["stair_foot"] = flight[-1]


def settle_stair_landings(ways, all_pieces, heights, T, step, gx0, gy0):
    # The final deck lattice can be a little higher than the graph
    # height at a junction. Match the top landing to the shared deck.
    from scipy.ndimage import map_coordinates
    by_node = {n: set() for w in ways if w.get("stair_edges") for n in w["nodes"]}
    if not by_node:
        return
    for w, piece in zip(ways, all_pieces):
        if piece.kind == "bridge" and not piece.ramp:
            for node in w.get("nodes", ()):
                if node in by_node:
                    by_node[node].add(piece.level)
    for w, piece in zip(ways, all_pieces):
        if not w.get("stair_edges"):
            continue
        profile = piece.ramp["pts"]
        x, y, top = profile[1]
        node = w["nodes"][0 if math.dist((x, y), w["pts"][0]) < .1 else -1]
        i, j = math.floor((x - gx0) / T), math.floor((y - gy0) / T)
        for level in sorted(by_node[node]):
            grid = heights.get((i, j), {}).get(level)
            if grid is None:
                continue
            z = map_coordinates(grid, [[(y - gy0 - j * T) / step], [(x - gx0 - i * T) / step]], order=1)[0]
            if abs(z - top) < .75:
                bottom = profile[-1][2]
                for q in profile:
                    q[2] = round(float(bottom + (q[2] - bottom) * (z - bottom) / (top - bottom)), 2)
                break


def cut_ramps(all_pieces):
    """Each stairs' profile without the stretches that lie on a deck way of its own level
    (once the levels are known): there the deck's lattice is what counts, for the stairs
    and for whatever else crosses them. [(piece, {w, pts})], a piece once per stretch left."""
    with_ramp = [p for p in all_pieces if p.ramp]
    decks = [p for p in all_pieces if not p.ramp and p.kind == "bridge" and p.members]
    tree = STRtree([p.shape for p in decks]) if decks else None
    out = []
    for p in with_ramp:
        pts = np.array(p.ramp["pts"])
        line = LineString(pts[:, :2])
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pts[:, :2], axis=0).T))])
        over = [decks[k].shape for k in (tree.query(line, predicate="intersects") if tree is not None else []) if decks[k].level == p.level]
        left = line.difference(unary_union(over)) if over else line
        for part in shapely.get_parts(left):
            if part.geom_type != "LineString" or part.length < 0.5:
                continue
            a, b = sorted((line.project(shapely.Point(part.coords[0])), line.project(shapely.Point(part.coords[-1]))))
            at = np.unique(np.concatenate([[a], s[(s > a) & (s < b)], [b]]))
            xy = [line.interpolate(v) for v in at]
            out.append((p, {"w": p.ramp["w"], "pts": [[round(q.x, 2), round(q.y, 2), round(float(z), 2)] for q, z in zip(xy, np.interp(at, s, pts[:, 2]))]}))
    return out


def ramps_per_tile(all_pieces, tile_boxes):
    """Per tile: {level: the profiles of that level's stairs that reach into the tile}."""
    out = defaultdict(lambda: defaultdict(list))
    cut = cut_ramps(all_pieces)
    if cut:
        keys = list(tile_boxes)
        tree = STRtree(list(tile_boxes.values()))
        for p, ramp in cut:
            reach = LineString([q[:2] for q in ramp["pts"]]).buffer(ramp["w"] / 2 + 0.1)
            for k in tree.query(reach, predicate="intersects"):
                out[keys[k]][p.level].append(ramp)
    return out


RAIL_DECK_OUT = 8.0  # m at most a railway deck's end is carried on along its tracks to where its ground meets it
RAIL_DECK_MEET = 0.3  # m: the ground this near the deck's height meets it
RAIL_DECK_HALF = 2.5  # m either side of a track that the deck carried on reaches (tracks 4.5 m apart: one deck)


def rail_deck_ends(all_pieces, ground, tracks):
    """Carry a railway bridge's deck on along its tracks past where its outline ends, out
    to where the ground along them meets the deck's height (RAIL_DECK_MEET) and stays with it
    2 m on, within RAIL_DECK_OUT: the outline, and its own stretches of track, in place;
    the number of ends carried on.
    OSM ends a bridge's outline short of its abutment, and the lattice point under its
    last metres is at the street under it: the ground between that and the embankment's
    next point sagged past the deck's end. West of Balabenka the yard's deck ends at 27.9 m
    over a ground 0.9 m lower 2 m on, back at the deck's height 6 m on: a step in every
    track, and the deck's parapet stood across them. Every bridge the railway runs off,
    not only those with tracks of their own (that yard's outline has none: OnLevels puts
    its rails on it). A track that only passes under a bridge never meets its deck in
    reach, nor does one running down off a viaduct. Not onto another bridge (the track
    runs on onto that). `tracks`: the railway lines, (lines, tree)."""
    lines, tree = tracks
    if tree is None:
        return 0
    bridges = [p for p in all_pieces if p.kind == "bridge"]
    shapes = [p.shape for p in bridges]
    shape_tree = STRtree(shapes) if shapes else None
    carried = 0
    for p in bridges:
        edge, grown = p.shape.boundary, []  # (a piece may be a MultiPolygon)
        own = list(p.tracks)
        # (The tracks crossing its outline, on along their lines, where it has none of its own.)
        crossing = own or [g for k in tree.query(p.shape, predicate="intersects")
                           for g in shapely.get_parts(lines[k].intersection(p.shape))
                           if g.geom_type == "LineString" and g.length >= 3]
        parts = []
        for part in crossing:
            coords = list(part.coords)
            for at_start in (True, False):
                end = shapely.Point(coords[0] if at_start else coords[-1])
                if edge.distance(end) > 1.5:
                    continue
                k = min(tree.query(end.buffer(1.0)), key=lambda k: lines[k].distance(end), default=None)
                if k is None or lines[k].distance(end) > 1.0:
                    continue
                line = lines[k]
                s0 = line.project(end)
                inner = line.project(shapely.Point(coords[1] if at_start else coords[-2]))
                way = 1 if inner < s0 else -1
                back = line.interpolate(s0 - way * 1.0)
                h = float(p.height(np.array([back.x]), np.array([back.y]))[0])
                pts = _onward(lines, tree, line, s0, way, RAIL_DECK_OUT + 2.0)
                if not np.isfinite(h) or len(pts) < 5:
                    continue
                off = np.abs(np.asarray(ground(pts[:, 0], pts[:, 1]), float) - h)
                if not np.isfinite(off[0]) or off[0] <= RAIL_DECK_MEET:
                    continue  # (meets it at its end already)
                # (Out to the first point from which the ground stays with the deck 2 m on.)
                meet = next((n for n in range(len(pts) - 4) if np.all(off[n:n + 5] <= RAIL_DECK_MEET)), None)
                if meet is None or (meet + 1) * 0.5 > RAIL_DECK_OUT:
                    continue
                run = [tuple(q) for q in pts[:meet + 2]]  # (a metre onto the ground that meets it)
                if any(shapes[o] is not p.shape and shapes[o].contains(shapely.Point(*q))
                       for q in run for o in shape_tree.query(shapely.Point(*q))):
                    continue
                coords = [*run[::-1], *coords] if at_start else [*coords, *run]
                grown.append(LineString([end.coords[0], *run]).buffer(RAIL_DECK_HALF, cap_style="flat"))
            parts.append(LineString(coords))
        if grown:
            # (One end, not a tongue per track: each end's tongues as their hull. Between
            # tongues the slope under the end still fell away, and the deck's sides along
            # each tongue stood parapets across the yard.)
            clusters = shapely.get_parts(unary_union([g.buffer(RAIL_DECK_HALF) for g in grown]))
            ends = [unary_union([g for g in grown if g.intersects(c)]).convex_hull for c in clusters]
            shape = unary_union([p.shape, *ends])
            if shape.geom_type == "Polygon" or shape.geom_type == p.shape.geom_type:
                p.shape = shape
                if own:
                    p.tracks = parts
                carried += len(grown)
    return carried


RAIL_KEEP = 0.1  # m: a railway tunnel's track shorter than this past its outline is nothing


def rail_tunnel_pieces(rail_ways, bridges, ground, floors=(), faces=(), tracks=None, streets=(), scan=None):
    """The railway's tunnels as pieces (rail_tunnels.py has the rule): (pieces, groups,
    stretches of track on the ground), each piece with its stretches of track (`tracks`:
    the tunnel's own, and the open track's from its portal out to where its outline ends).
    `rail_ways`: rail_tunnels.load's; `bridges`: the bridge pieces so far, whose decks a
    portal's track may run onto (those with tracks); `tracks`: the railway's lines joined
    up, with their STRtree (build's `joined`). `streets`: ground car streets, checked
    against the agreed survey (`scan`) or the terrain on both sides of the bore.
    A tunnel never SHALLOW under the ground or an intersecting street is
    track on the ground (a short way under a road bridge, mapped as a tunnel). A railway
    tunnel's outline covers its whole way (not back inside a portal, open_reach)."""
    import rail_tunnels
    if not rail_ways:
        return [], [], []
    lines, tree = tracks if tracks is not None else ([], None)
    on = [(LineString(t).buffer(rail_tunnels.ON_DECK), p) for p in bridges if p.kind == "bridge" for t in p.tracks]
    on_tree = STRtree([z for z, _ in on]) if on else None

    def deck_at(xs, ys):
        out = np.full(len(xs), np.nan)
        if on_tree is None:
            return out
        pts = shapely.points(xs, ys)
        for k, o in zip(*on_tree.query(pts, predicate="within")):
            if np.isnan(out[k]):
                out[k] = on[o][1].height(np.array([xs[k]]), np.array([ys[k]]))[0]
        return out

    fixed, ext, how, at = {}, {}, defaultdict(int), {}
    for w in rail_ways:
        for end in (0, -1):
            if not w["grade"][end]:
                continue
            x, y = w["pts"][end]
            at[w["nodes"][end]] = (x, y)
            # (The open track on out of the portal: rail_tunnels.extend found it, carrying the
            # tunnel out over the slope in front.)
            if "out" in w:
                track = LineString(w["out"][end]) if len(w["out"].get(end, [])) > 1 else None
            else:
                track = rail_tunnels.outward(lines, tree, x, y)
            h, got = rail_tunnels.end_height(track, ground, deck_at)
            if h is not None:
                fixed[w["nodes"][end]] = (h, got)
                how[got] += 1
            if track is not None:
                ext[(w["id"], end)] = track
    fixed = rail_tunnels.one_mouth(fixed, at)
    profs = rail_tunnels.profiles(rail_ways, fixed)
    kept = [(w, p) for w, p in zip(rail_ways, profs) if p is not None]
    if len(kept) < len(rail_ways):
        print(f"  {len(rail_ways) - len(kept)} railway tunnel ways with no portal's height: left out")
    # The tunnels that never go SHALLOW under the ground, judged with the tunnel ways they meet.
    parent = {}

    def find(a):
        while parent.setdefault(a, a) != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for w, _ in kept:
        for n in w["nodes"][1:]:
            parent[find(n)] = find(w["nodes"][0])
    deepest = defaultdict(lambda: -math.inf)
    crossings = STRtree(streets) if streets else None
    for w, (s, h) in kept:
        line = LineString(w["pts"])
        d = np.arange(0.0, line.length + 0.1, DENSE)
        xy = shapely.get_coordinates(shapely.line_interpolate_point(line, d))
        depth = np.asarray(ground(xy[:, 0], xy[:, 1]), dtype=float) - np.interp(d, s, h)
        c = find(w["nodes"][0])
        if np.isfinite(depth).any():
            deepest[c] = max(deepest[c], float(np.nanmax(depth)))
        # Bare earth can follow the trench straight through a short
        # underpass. Check both approaches of a crossing ground street.
        if crossings is not None and deepest[c] < SHALLOW:
            for i in crossings.query(line, predicate="crosses"):
                street = streets[i]
                for point in shapely.get_parts(street.intersection(line)):
                    if point.geom_type != "Point":
                        continue
                    along = street.project(point)
                    # A junction can split the road at the crossing.
                    # Sample along its local tangent beyond the bore.
                    a, b = shapely.get_coordinates(shapely.line_interpolate_point(
                        street, np.clip(along + np.array([-3., 3.]), 0, street.length)))
                    if np.linalg.norm(b - a) < 1:
                        continue
                    probes = np.array(point.coords[0]) + np.array([[-8.], [8.]]) * (b - a) / np.linalg.norm(b - a)
                    road = np.asarray(ground(*probes.T), float)
                    if scan is not None:
                        measured = scan(*probes.T)
                        road = np.where(np.isfinite(measured), measured, road)
                    deepest[c] = max(deepest[c], float(road.min() - np.interp(line.project(point), s, h)))
    on_ground = [LineString(w["pts"]) for w, _ in kept if deepest[find(w["nodes"][0])] < SHALLOW]
    kept = [(w, p) for w, p in kept if deepest[find(w["nodes"][0])] >= SHALLOW]
    if not kept:
        return [], [], on_ground
    ways = [w for w, _ in kept]
    # (A bore is rail_tunnels.WIDTH wide: pieces gives a tunnel a walkway either side, so its
    # way goes in that much narrower. Not a rule in pieces: the streets layer's code key
    # reaches it, and a change there would rebuild every chunk's streets.)
    narrow = [{**w, "w": max(0.5, w["w"] - 2 * TUNNEL_WALKWAY)} for w in ways]
    out, groups = pieces(narrow, [p for _, p in kept], [], ground, None, None, floors, faces)
    # Each railway tunnel (its ways joined end to end, and the tracks out of one mouth) on a
    # level of its own wherever it runs near another tunnel, whatever their heights: the
    # Vítkov tunnels' two bores come within a few metres of each other 2 m apart in height,
    # less than SAME, and on one level the 4 m lattice laid each track in a saw-tooth between
    # them (assign_levels keeps pieces of distinct mapped layers apart).
    bore = {w["id"]: w["id"] for w in ways}

    def root(a):
        while bore[a] != a:
            bore[a] = bore[bore[a]]
            a = bore[a]
        return a
    by_node, mouths = {}, []
    for w in ways:
        for n in w["nodes"]:
            if n in by_node:
                bore[root(w["id"])] = root(by_node[n])
            by_node.setdefault(n, w["id"])
        mouths += [(w["id"], w["pts"][end]) for end in (0, -1) if w["grade"][end]]
    for i, (a, pa) in enumerate(mouths):
        for b, pb in mouths[i + 1:]:
            if math.dist(pa, pb) <= rail_tunnels.MOUTH:
                bore[root(a)] = root(b)
    for w, piece in zip(ways, out):
        piece.mapped_layer = f"rail {root(w['id'])}"
    for w, piece in zip(ways, out):
        line = LineString(w["pts"])
        # (The whole way, whatever open_reach says: where the ground at a portal is already open
        # the outline started back inside it, and the track's last metres there lay on the
        # ground up the slope over the mouth; the open track beyond was carried up to them, at
        # Hlavní nádraží 11 m over the station's tracks.)
        piece.shape = piece.shape.union(line.buffer(w["w"] / 2, cap_style="flat"))
        coords = list(line.coords)
        for end in (0, -1):
            track = ext.get((w["id"], end))
            if track is None:
                continue
            far = shapely.ops.substring(track, 0.0, min(track.length, FACE_LOOK + FACE_PAST + w["w"]))
            if end == 0:
                coords = list(far.coords)[::-1][:-1] + coords
            else:
                coords = coords + list(far.coords)[1:]
        full = LineString(coords)
        inside = full.intersection(piece.shape.buffer(0.3))
        piece.tracks = [g for g in shapely.get_parts(shapely.line_merge(inside) if inside.geom_type == "MultiLineString" else inside)
                        if g.geom_type == "LineString" and g.length > RAIL_KEEP]
    named = sorted({w["name"] for w in ways if w.get("name")})
    print(f"  {len(out)} railway tunnel ways, {sum(LineString(w['pts']).length for w in ways):.0f} m "
          f"({', '.join(f'{v} portals on the {k}' for k, v in sorted(how.items()))}); {len(on_ground)} stretches of their track on the ground"
          + (f"; {', '.join(named[:8])}{' …' if len(named) > 8 else ''}" if named else ""))
    return out, groups, on_ground


def build(ways, outlines, roads, ground, local, tiles, N, T, step, gx0, gy0, tile_boxes, source_manifest=None, way_levels=None, ramps_out=None, streets=(), floors=(), faces=(), tracks=(), tracks_out=None, scan=None,
          shallow=None, shallow_out=None, trams=(), pieces_out=None, tops=(), track_scan=None, rail_tunnels=(), deck_tracks=(), scans=None, tram_tunnels=(), tram_tracks_out=None, ground_edges=()):
    """Everything for the game: per tile, a list of (level, kind, heights, polygons).
    `ways`: structure_ways from every chunk; `outlines`: the man_made=bridge polygons;
    `roads`: the street polygons (for the ends of bridges with no street on them).
    `source_manifest`: optional dictionary collecting the IPR bridge inputs for
    strict assembly's freshness check. `way_levels`: an optional list that gets each
    way's level, {kind, level, pts} (for OnLevels). `ramps_out`: an optional dictionary
    that gets, per tile and level, the profiles of the ways too steep for the lattice.
    `streets`: the car streets on the ground, as lines (see ipr_ends). `floors`: the
    streets' floors at underpasses' mouths, `faces` the walls across tunnels' mouths (see pieces).
    `tracks`: the railway lines (see own_profile). `tracks_out`: an optional list that
    gets the stretches of them along railway bridges, {level, pts} (for OnLevels.rails).
    `scan`: where the LiDAR and the surface model agree, for car streets' sunk deck ends
    (SUNK_END), or None. `shallow`: the tunnel ways to leave on the ground, by id, as
    another build decided them (drop_shallow), or None; `shallow_out`: an optional list
    that gets the ids of those this build leaves there. `tops`: the terraces at the walls
    (dtm_heights), as polygons, that a bridge outline's end is carried on to (to_wall).
    `trams`: the tram lines (own_profile: the ends of a bridge of their own).
    `pieces_out`: an optional list that gets the pieces, with their levels (see track_pads).
    `track_scan(xs, ys)`: the ground where the LiDAR and the surface model agree (else NaN),
    for the embankments at a railway's or a tram's bridge's ends (track_ends).
    `rail_tunnels`: the railway's tunnels (rail_tunnels.load), which get pieces of their own
    (rail_tunnel_pieces).
    """
    ways = merge_ways(ways)
    companions = [w for w in ways if w.get("survey_sources")]
    if companions:
        ways = [w for w in ways if not w.get("survey_sources")]
    decks = ipr_decks(local, source_manifest)
    roofs, covered, foot = [], set(), {}
    if scans is not None:
        foot = elevated.foot_heights(ways, streets, decks, *scans)
        candidates = ways if shallow is None else [w for w in ways if w["id"] in shallow]
        roofs, covered = elevated.covered_streets(candidates, *scans, outlines)
        if covered:
            ways = [w for w in ways if w["id"] not in covered]
    surface = scans[1] if scans is not None else None
    net, profiles = solve(ways, ground, decks, streets=streets, floors=floors, scan=scan, foot=foot, faces=faces,
                          landing_scan=track_scan, surface=surface)
    # Again with the stairs known (the first run's profiles say which ways are stairs).
    soft = frozenset(ways[k]["id"] for k in stairs(ways, profiles))
    if soft:
        net, profiles = solve(ways, ground, decks, soft, streets, floors, scan, foot, faces,
                              landing_scan=track_scan, surface=surface)
    tunnels = covered | {w["id"] for w in ways if w["kind"] == "tunnel"}
    ways, profiles = drop_shallow(ways, net, profiles, ground, shallow)
    if shallow_out is not None:
        shallow_out.extend(sorted(tunnels - {w["id"] for w in ways}, key=str))
    # These spans already have ground contacts at both ends. Keep their profiles
    # out of the graph for existing bridges and tunnels.
    ways += companions
    profiles += [companion_profile(w, ground) for w in companions]
    road_tree = STRtree(roads) if roads else None
    # (Each tile has its own piece of a track: joined up, so its embankment past a tile's edge counts.)
    def joined(parts):
        merged = shapely.line_merge(unary_union(list(parts))) if len(parts) else None
        lines = [g for g in getattr(merged, "geoms", [merged]) if g is not None and g.geom_type == "LineString"] if merged is not None else []
        return lines, STRtree(lines) if lines else None
    rail_lines = joined(tracks)
    all_pieces, groups = pieces(ways, profiles, outlines, ground, decks, road_tree, floors, faces, rail_lines, joined(trams),
                                (list(tops), STRtree(list(tops))) if tops else None, track_scan,
                                bores=[LineString(w["pts"]) for w in rail_tunnels if len(w["pts"]) > 1], deck_tracks=joined(deck_tracks))
    if scans is not None:
        for line, z in elevated.rail_spans(all_pieces, rail_lines[0], *scans, decks):
            span = Piece("bridge", line.buffer(RAIL_DECK_HALF, cap_style="flat"),
                         lambda x, y, line=line, z=z: height_along(line, ([0, line.length], z), x, y))
            span.tracks = [line]
            all_pieces.append(span)
            groups.append([span])
    for shape, h, lanes in roofs:
        slab = Piece("bridge", shape, lambda xs, ys, h=h: np.full_like(xs, h, dtype=float))
        slab.plaza_lanes = lanes
        all_pieces.append(slab)
        groups.append([slab])
    # The railway's tunnels, with their portals on the decks just worked out (rail_tunnels.py).
    rail_pieces, rail_groups, rail_ground = rail_tunnel_pieces(list(rail_tunnels), all_pieces, ground, floors, faces, rail_lines, streets, track_scan)
    all_pieces += rail_pieces
    groups += rail_groups
    # (And the railway's decks on to where their embankments meet them.)
    carried = rail_deck_ends(all_pieces, ground, rail_lines)
    if carried:
        print(f"  {carried} railway decks' ends carried on along their tracks to their embankments")
    survey_ids = {w["id"] for w in companions}
    import rail_tunnels as tunnels_module
    passages = tunnels_module.tram_passages(tram_tunnels, all_pieces, ground)
    extend_stair_landings(ways, all_pieces, ground_edges, ground)
    deepest = assign_levels(groups, survey_ids)
    if tram_tracks_out is not None:
        tram_tracks_out.extend({"level": p.level if p else 0, "pts": w["pts"]} for w, p in passages)
    if way_levels is not None:  # (the pieces start with one per way, in the ways' order)
        way_levels.extend({"id": w["id"], "kind": w["kind"], "level": p.level, "pts": w["pts"], "hw": w.get("hw"),
                           **{k: w[k] for k in ("cut", "ipr", "survey_sources", "stair_edges", "stair_foot") if w.get(k)},
                           **({"w": w["w"]} if w.get("ipr") else {})} for w, p in zip(ways, all_pieces))
    if tracks_out is not None:
        # (A tunnel's track on its level below the ground, and a railway tunnel's track on the
        # ground at level 0: the tiles have neither in their rails, osm_area.py.)
        tracks_out.extend({"level": p.level, "pts": [[round(x, 2), round(y, 2)] for x, y in line.coords]}
                          for p in all_pieces if p.level != 0 for line in p.tracks)
        tracks_out.extend({"level": 0, "pts": [[round(x, 2), round(y, 2)] for x, y in line.coords]} for line in rail_ground)
    print(f"  {len(all_pieces)} bridge and tunnel pieces on up to {deepest} levels either way")
    if pieces_out is not None:
        pieces_out.extend(all_pieces)
    heights = rasterise(all_pieces, tiles, N, T, step, gx0, gy0)
    settle_stair_landings(ways, all_pieces, heights, T, step, gx0, gy0)
    if companions:
        # A whole-level union can change ring ordering and simplification far
        # from the added spans. Keep the regular outline pass for other tiles.
        extra = {p for p in all_pieces if survey_ids.intersection(p.members)}
        polys = outlines_per_tile([p for p in all_pieces if p not in extra], tile_boxes)
        keys = list(tile_boxes)
        tree = STRtree(list(tile_boxes.values()))
        touched = {keys[i] for p in extra for i in tree.query(p.shape.buffer(PAD), predicate="intersects")}
        polys.update(outlines_per_tile(all_pieces, {k: tile_boxes[k] for k in sorted(touched)}))
    else:
        polys = outlines_per_tile(all_pieces, tile_boxes)
    if ramps_out is not None:
        ramps_out.update({k: dict(v) for k, v in ramps_per_tile(all_pieces, tile_boxes).items()})
    out = {}
    for k in tiles:
        levels = sorted(set(heights.get(k, {})) & set(polys.get(k, {})))
        if levels:
            out[k] = [(lv, "bridge" if lv > 0 else "tunnel", heights[k][lv], polys[k][lv]) for lv in levels]
    return out

