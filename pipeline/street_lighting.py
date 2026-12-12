"""Which streets are lit at night, for the lamps the game adds where the survey has none
(build_lamps.py writes the answer to lit.bin.gz, src/lamps.ts reads it).

A street tagged in OSM as lit or dark is what its tag says. An untagged street is lit:

- where a lamp stands near it (the survey's or OSM's, within LAMP_NEAR);
- where buildings stand along it (one of at least MIN_BUILDING m² within BUILT of it);
- on the way from a lit stretch to the nearest other lit stretch along the streets, if
  that way is no longer than LINK, so a lit stretch isn't an island in the dark.

Everything else stays dark: a road between fields, a street tagged dark. Streets are
judged piece by piece (PIECE long at most, cut at junctions too), so a long road is lit
past the houses along it and dark beyond them.

LINK is 300 m: about ten lamps of the game's own at their spacing of 30 m. It joins a
row of houses to the village it belongs to and two halves of a built-up street across
a park or a field's corner, and leaves a lone farm half a kilometre out by itself.
"""

import heapq
from collections import Counter, defaultdict

import numpy as np
import shapely
import shapely.ops
from shapely import STRtree
from shapely.geometry import LineString

# What a stretch of street is lit by (lit.bin.gz's flag; 0 is a street tagged dark).
DARK, TAGGED, BY_LAMP, BY_BUILDINGS, BY_LINK = 0, 1, 2, 3, 4
REASONS = {TAGGED: "tagged lit", BY_LAMP: "a lamp nearby", BY_BUILDINGS: "buildings along it", BY_LINK: "the way to the next lit street", DARK: "tagged dark"}
LAMP_NEAR = 45.0   # m
BUILT = 25.0       # m, from the street's centre line
MIN_BUILDING = 40.0  # m²: not a garden shed or a garage
LINK = 300.0       # m
PIECE = 25.0       # m
LAMPED = 15.0      # m: a path with a lamp this near needs none of the game's (src/lamps.ts adds one only 40 m from the next)
# The streets and paths the rules for untagged ones apply to: those the game puts lamps on, without
# the trunk roads (lit, where they are, by lamps the survey has).
# The footpaths (PATHS) are judged like the streets: an estate's paths run among its blocks.
PATHS = {"footway", "path", "steps", "cycleway"}
INFERRED = {"primary", "primary_link", "secondary", "secondary_link", "tertiary", "tertiary_link", "residential",
            "unclassified", "living_street", "pedestrian", "busway", *PATHS}


def _key(p):
    return (round(p[0], 2), round(p[1], 2))


def pieces(ways):
    """The ways cut into pieces at the points they share and every PIECE metres:
    [(way index, [(x, y), …])]."""
    uses = Counter(k for _, _, pts in ways for k in {_key(p) for p in pts})
    out = []
    for w, (_, _, pts) in enumerate(ways):
        run, length = [pts[0]], 0.0
        for a, b in zip(pts, pts[1:]):
            seg = float(np.hypot(b[0] - a[0], b[1] - a[1]))
            n = max(1, int(np.ceil(seg / PIECE)))
            for i in range(1, n + 1):
                p = b if i == n else (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
                run.append(p)
                length += seg / n
                if length >= PIECE or (i == n and uses[_key(b)] > 1):
                    out.append((w, run))
                    run, length = [p], 0.0
        if len(run) > 1:
            out.append((w, run))
    return out


def lighting(ways, buildings, lamps):
    """`ways`: [(1 lit / 0 dark / None untagged, highway class, [(x, y), …])] in metres
    (a way in a tunnel: leave it out); `buildings`: shapely polygons; `lamps`: [(x, y)].
    Returns the lit and the tagged-dark stretches as [(flag, [(x, y), …])] (without the
    paths that have their lamps or are tagged dark: the game has no use for those), and the
    metres of street by flag, with None for what is left dark untagged (and under
    (flag, "paths") how much of that is footpaths)."""
    cut = pieces(ways)
    lines = [LineString(pts) for _, pts in cut]
    length = np.array([l.length for l in lines])
    flag = [ways[w][0] for w, _ in cut]
    lamped = set()
    open_ = np.array([f is None and ways[w][1] in INFERRED for f, (w, _) in zip(flag, cut)], dtype=bool)
    if lines:
        tree = STRtree(lines)
        big = [b for b in buildings if b.area >= MIN_BUILDING]
        by_building = set(tree.query(big, predicate="dwithin", distance=BUILT)[1].tolist()) if big else set()
        points = shapely.points(np.asarray(lamps, dtype=float).reshape(-1, 2))
        by_lamp = set(tree.query(points, predicate="dwithin", distance=LAMP_NEAR)[1].tolist()) if len(lamps) else set()
        lamped = set(tree.query(points, predicate="dwithin", distance=LAMPED)[1].tolist()) if len(lamps) else set()
        for i in np.flatnonzero(open_):
            if i in by_lamp:
                flag[i] = BY_LAMP
            elif i in by_building:
                flag[i] = BY_BUILDINGS

    # The lit stretches as they hang together, and the dark streets between them as a graph.
    ends = [(_key(pts[0]), _key(pts[-1])) for _, pts in cut]
    group = {}

    def find(k):
        while group.setdefault(k, k) != k:
            group[k] = group[group[k]]
            k = group[k]
        return k
    for (a, b), f in zip(ends, flag):
        if f:
            group[find(a)] = find(b)
    lit_nodes = {}
    for k in list(group):
        lit_nodes.setdefault(find(k), []).append(k)
    ways_out = {}
    for i, ((a, b), f) in enumerate(zip(ends, flag)):
        if f is None and open_[i]:
            ways_out.setdefault(a, []).append((b, i))
            ways_out.setdefault(b, []).append((a, i))
    linked = set()
    for own, nodes in sorted(lit_nodes.items()):
        best = {k: 0.0 for k in nodes}
        came = {}
        heap = [(0.0, k) for k in sorted(nodes) if k in ways_out]
        heapq.heapify(heap)
        while heap:
            d, k = heapq.heappop(heap)
            if d > best.get(k, np.inf):
                continue
            if d > 0 and k in group and find(k) != own:
                while k in came:
                    k, i = came[k]
                    linked.add(i)
                break
            for other, i in ways_out.get(k, ()):
                nd = d + float(length[i])
                if nd <= LINK and nd < best.get(other, np.inf):
                    best[other] = nd
                    came[other] = (k, i)
                    heapq.heappush(heap, (nd, other))
    for i in linked:
        flag[i] = BY_LINK

    metres = Counter()
    for i, f in enumerate(flag):
        if f is not None or open_[i]:
            metres[f] += float(length[i])
            if ways[cut[i][0]][1] in PATHS:
                metres[(f, "paths")] += float(length[i])
    # Neighbouring pieces of a way with the same flag, as one line again.
    # Not the paths the game has nothing to ask about: one tagged dark (dark is what a
    # path not in the file is anyway), or with a lamp standing right by it.
    runs = []
    for i, ((w, pts), f) in enumerate(zip(cut, flag)):
        if f is None or (ways[w][1] in PATHS and (f == DARK or i in lamped)):
            continue
        if runs and runs[-1][0] == (w, f) and runs[-1][1][-1] == pts[0]:
            runs[-1][1].extend(pts[1:])
        else:
            runs.append(((w, f), list(pts)))
    return [(f, pts) for (_, f), pts in runs], dict(metres)


# ---- Lamps that the map puts in the roadway ---------------------------------------
#
# Both of IPR's layers mark some lamps "on a pole" that stand, by their coordinates,
# in a carriageway: the lamps hung on cables over the narrow streets of the old
# districts (Mělnická, Petřínská: one every 25–30 m down the middle), lamps on a kerb
# that the map's roadway is drawn a little too wide for, and lamps on islands the
# roadway doesn't have. A post there stops cars. So no lamp on a post stays in one:

POLES = (0, 2, 3)   # the kinds that stand on a post (build_lamps.KINDS: pole, gas, festive)
HUNG = 7            # hung over the street on cables (the game's own kind; it draws the cables)
IN_ROAD = 0.3       # m: further than this inside a carriageway's edge is in it
KERB = 1.5          # m: one no deeper than this is a kerb's lamp, moved out to the pavement
ONTO = 0.5          # m: how far past the edge it is put
HOUSES = 20.0       # m: with a building this near, a lamp deep in the roadway hangs between the houses
CENTRE = 4.0        # m: how far a hung lamp may be moved across its street to hang over the middle


def infer_suspended_lamps(xy, kinds, surveyed, streets, eligible, buildings, surfaces, excluded=()):
    """Recover recurring rows of cable lamps on narrow streets with façades on both sides."""
    reach, max_span, kerb_clearance = 3.0, 18.0, 2.0
    if not streets or not buildings or not surfaces:
        return 0
    # Merge named street fragments so a split at an OSM junction does not break a row.
    groups = defaultdict(list)
    for name, hw, line in streets:
        key = (name, hw) if name else (None, hw, len(groups))
        groups[key].append(line)
    lines, classes = [], []
    for key, parts in groups.items():
        joined = parts if len(parts) == 1 else shapely.get_parts(shapely.line_merge(shapely.MultiLineString(parts)))
        for line in joined:
            lines.append(line)
            classes.append(key[1])

    candidates = [i for i in range(surveyed) if kinds[i] == 0 and i not in excluded]
    if not candidates:
        return 0
    points = shapely.points([xy[i] for i in candidates])
    nearest = STRtree(lines).query_nearest(points, max_distance=reach, all_matches=False)
    houses = STRtree(buildings)
    paving = STRtree(surfaces)
    rows = defaultdict(list)
    for point_id, street_id in zip(*nearest):
        if classes[street_id] not in eligible:
            continue
        point, street = points[point_id], lines[street_id]
        along = street.project(point)
        if not 0 < along < street.length:
            continue
        centre = street.interpolate(along)
        # Use the mapped asphalt and setts here. The lane widths can omit parking
        # lanes and put a surveyed fixture outside the narrower driving polygon.
        footprint = point.buffer(kerb_clearance)
        surface_ids = paving.query(footprint, predicate="intersects")
        if not len(surface_ids) or not shapely.union_all(paving.geometries[surface_ids]).covers(footprint):
            continue
        before, after = street.interpolate(max(0, along - 1)), street.interpolate(along + 1)
        dx, dy = after.x - before.x, after.y - before.y
        length = np.hypot(dx, dy)
        if length < 0.01:
            continue
        nx, ny = -dy / length, dx / length
        distances = []
        for side in (-1, 1):
            ray = LineString([centre, (centre.x + side * nx * max_span, centre.y + side * ny * max_span)])
            hits = houses.query(ray, predicate="intersects")
            if not len(hits):
                break
            walls = shapely.intersection(ray, houses.geometries[hits])
            distances.append(float(shapely.distance(centre, walls).min()))
        between_facades = len(distances) == 2 and min(distances) >= 4 and sum(distances) <= max_span
        rows[street_id].append((along, candidates[point_id], (centre.x, centre.y), between_facades))

    changed = 0
    for row in rows.values():
        row.sort()
        # Allow a gap of up to 55 m where a junction fixture belongs to a crossing
        # street. A lone fixture or a pair supplies too little evidence.
        run_start = 0
        for end in range(1, len(row) + 1):
            if end < len(row) and 12 <= row[end][0] - row[end - 1][0] <= 55:
                continue
            supported = [j for j in range(run_start, end) if row[j][3]]
            if len(supported) >= 3 and all(b - a <= 2 for a, b in zip(supported, supported[1:])):
                # Carry a proven row through a short gap in the façades, such as
                # a side-street opening. Its endpoints still need two façades.
                for _, i, centre, _ in row[supported[0]:supported[-1] + 1]:
                    xy[i], kinds[i] = centre, HUNG
                    changed += 1
            run_start = end
    return changed


def off_the_road(xy, kinds, roads, buildings):
    """`xy`: [(x, y)] and `kinds` of the lamps; `roads`: the carriageways as polygons;
    `buildings`: polygons. Returns the lamps' new (xy, kinds) and how many were
    (moved to the kerb, hung, moved from deep in the roadway)."""
    xy, kinds = [tuple(p) for p in xy], list(kinds)
    posts = [i for i, k in enumerate(kinds) if k in POLES]
    if not posts or not len(roads):
        return xy, kinds, (0, 0, 0)
    roads = np.asarray(roads, dtype=object)
    tree, edges = STRtree(roads), shapely.boundary(roads)
    houses = STRtree(buildings) if len(buildings) else None

    def deepest(points):
        """How far inside a carriageway each point is (0: not in one), and in which."""
        depth, which = np.zeros(len(points)), np.full(len(points), -1)
        i, j = tree.query(points, predicate="within")
        d = shapely.distance(edges[j], points[i])
        for a, b, c in zip(i, j, d):
            if c > depth[a]:
                depth[a], which[a] = c, b
        return depth, which
    points = shapely.points(np.asarray([xy[i] for i in posts], dtype=float))
    depth, which = deepest(points)
    moved = hung = far = 0
    for n, i in enumerate(posts):
        if depth[n] <= IN_ROAD:
            continue
        among = houses is not None and len(houses.query(points[n], predicate="dwithin", distance=HOUSES))
        if depth[n] > KERB and among:
            middle = over_the_middle(points[n], roads, tree)
            if middle is not None:
                kinds[i] = HUNG
                xy[i] = middle
                hung += 1
                continue
        # Out past the nearest edge, if that isn't in another roadway; hung all the same if it is.
        edge = shapely.ops.nearest_points(edges[which[n]], points[n])[0]
        dx, dy = edge.x - points[n].x, edge.y - points[n].y
        size = float(np.hypot(dx, dy)) or 1.0
        out = (edge.x + dx / size * ONTO, edge.y + dy / size * ONTO)
        if deepest(shapely.points([out]))[0][0] > IN_ROAD:
            kinds[i] = HUNG
            hung += 1
        else:
            xy[i] = out
            moved += depth[n] <= KERB
            far += depth[n] > KERB
    return xy, kinds, (moved, hung, far)


def over_the_middle(point, roads, tree):
    """Where a lamp inside a carriageway hangs over its middle: halfway between
    the nearest kerb and the one across from it (the survey gives its post a little to one
    side, Sokolská). Tiles cut the carriageways, so those round it are joined first. Left
    where it is if the middle is more than CENTRE away or the other kerb isn't found.
    Returns None for a post to put on the verge."""
    near = shapely.union_all(roads[tree.query(point, predicate="dwithin", distance=40)]).buffer(0.01)
    edge = shapely.ops.nearest_points(near.boundary, point)[0]
    dx, dy = point.x - edge.x, point.y - edge.y
    size = float(np.hypot(dx, dy))
    if size < 0.5:
        return (point.x, point.y)
    dx, dy = dx / size, dy / size
    across = shapely.intersection(LineString([(point.x, point.y), (point.x + dx * 40, point.y + dy * 40)]), near.boundary)
    hits = [float(np.hypot(g.x - point.x, g.y - point.y)) for g in getattr(across, "geoms", [across]) if g.geom_type == "Point"]
    if not hits:
        return (point.x, point.y)
    # Within one lane and in the outer third, prefer the verge even near houses.
    # Measure after joining tiles: a tile seam can look like the nearest kerb.
    if size <= 3.5 and min(hits) >= 2 * size:
        return None
    shift = (min(hits) - size) / 2
    return (point.x + dx * shift, point.y + dy * shift) if abs(shift) <= CENTRE else (point.x, point.y)


def posts_in_road(xy, kinds, roads):
    """The indices of the lamps on posts that stand in a carriageway (none, after off_the_road)."""
    posts = [i for i, k in enumerate(kinds) if k in POLES]
    if not posts or not len(roads):
        return []
    roads = np.asarray(roads, dtype=object)
    points = shapely.points(np.asarray([xy[i] for i in posts], dtype=float))
    i, j = STRtree(roads).query(points, predicate="within")
    return sorted({posts[a] for a, d in zip(i, shapely.distance(shapely.boundary(roads[j]), points[i])) if d > IN_ROAD})
