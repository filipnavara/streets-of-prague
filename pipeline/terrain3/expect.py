"""What the evidence says must be there, for oracle.check. Imports nothing from the solver:
only the decoded records and the finished triangles.

Each surveyed track and mapped way in the built area is ridden over the finished floor the
way a wheel would be: from the evidence's height at its start, on to whatever floor is
nearest the last. So a gap, a step, a swapped level or a route put on another's deck all
show, whatever heights the solver thought it had made.
"""
import numpy as np
import shapely

from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

from .oracle import Expect, Mesh, Problem, Route, check
from .sources import NO_EDGE

STEP = 0.5
EDGE = 0.1    # m inside the output a route is judged from
HIDDEN = 1.2  # m: how far a floor may be from a height only the street's known ends give
JUMP = 0.35   # m: the most a floor may change between two points half a metre apart
RAMPED = 14.0  # m from where a street comes up to a platform's end: it may be lower
PLATFORM = (0.55, 0.4)  # m over the rail, and how far a platform may be from it (they are built 0.2 to 0.55 high)
VEHICLE = {   # half width, low, high, wheels, running line over the floor, how far from the evidence
    # (Neighbouring rail axes in the survey disagree with each other by up to 0.3 m.)
    "rail": (1.85, 0.35, 4.75, 0.72, 0.2, 0.35, "UIC GC outline 3.15 x 4.65 m + 0.275 m to each side + 0.10 m"),
    "tram": (1.5, 0.2, 3.8, 0.72, 0.0, 0.3, "tram 2.5 x 3.6 m + 0.25 m to each side + 0.20 m; no overhead wire"),
    "road": (1.5, 0.25, 4.2, 0.9, 0.0, 0.35, "lorry 2.5 x 4.0 m + 0.25 m to each side + 0.20 m"),
    "walk": (0.45, 0.4, 2.2, 0.0, 0.0, 0.6, "walker 0.9 x 2.2 m"),
    "platform": (0.45, 0.4, 2.2, 0.0, 0.0, PLATFORM[1], "walker 0.9 x 2.2 m"),
}
ROADS = {"primary", "secondary", "tertiary", "residential", "unclassified", "service", "living_street", "primary_link", "secondary_link", "tertiary_link"}
WALKS = {"footway", "path", "cycleway", "pedestrian", "corridor", "steps"}
WAIST = (1.17, 1.6)  # m: a train is no wider than twice the second up to the first (GC, over the rail)
EDGE_WALK = 1.2      # m from a platform's edge that it is walked along
STEP_RISE, STAIR_SLOPE = 0.16, 0.5  # m a step; a flight's rise over its length where its steps are not counted


def layer(t):
    if t.get("bridge") not in (None, "no") or t.get("tunnel") == "yes":
        v = int(float(t.get("layer", 1 if t.get("tunnel") != "yes" else -1)))
        return v
    return 0


def floors(t):
    """The lowest and highest floor a mapped way is on."""
    try:
        v = [float(k) for k in t["level"].split(";")]
        return min(v), max(v)
    except (KeyError, ValueError):
        return (min(layer(t), 0),) * 2


def climb(w):
    """How much higher a flight's end is than its start, by its steps; None if not said."""
    t = w["tags"]
    if t["highway"] != "steps" or t.get("incline") not in ("up", "down") or "~" in w["id"]:
        return None
    up = int(t["step_count"]) * STEP_RISE if t.get("step_count", "").isdigit() else shapely.LineString(w["pts"][:, :2]).length * STAIR_SLOPE
    return up if t["incline"] == "up" else -up


def beside_track(data):
    """{id: (outline, the surveyed rail heights along it)} of the railway's platforms."""
    out = {}
    rails = [r["pts"][np.isfinite(r["pts"][:, 2])] for r in data["rails"] if r["mode"] == "rail"]
    rails = [r for r in rails if len(r) > 1]
    for w in data["ways"]:
        p = w["pts"][:, :2]
        if w["tags"].get("railway") != "platform" or w["tags"].get("tram") == "yes" or len(p) < 4 or np.hypot(*(p[0] - p[-1])) > 0.05 or floors(w["tags"])[0] < 0:
            continue
        g = shapely.make_valid(shapely.Polygon(p))
        near = [along_line(r, 5.0) for r in rails if shapely.LineString(r[:, :2]).distance(g) < 3]
        if near:
            out[w["id"]] = g, np.vstack(near)
    return out


def points(line):
    n = max(int(np.ceil(line.length / STEP)), 1)
    return shapely.get_coordinates(shapely.line_interpolate_point(line, np.linspace(0, line.length, n + 1)))


def flat(p):
    """A line's vertices that some near-level stretch of it reaches: one that runs up a wall
    says how high the wall is, not the street."""
    p = p[np.isfinite(p[:, 2])]
    if len(p) < 2:
        return p[:0]
    ok = np.abs(np.diff(p[:, 2])) < 0.05 + 0.25 * np.hypot(*np.diff(p[:, :2], axis=0).T)
    return p[np.r_[ok, False] | np.r_[False, ok]]


def along_line(pts, step=2.0):
    """A surveyed line's points, and between them where they are far apart."""
    pts = pts[np.isfinite(pts[:, 2])]
    if len(pts) < 2:
        return pts.reshape(-1, 3)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(pts[:, :2], axis=0).T))]
    at = np.unique(np.r_[s, np.arange(0, s[-1], step)])
    return np.column_stack([np.interp(at, s, pts[:, k]) for k in range(3)])


def heights(data):
    """Surveyed street heights, on the ground and on decks: kerbs and carriageway edges."""
    out = {0: [np.empty((0, 3))], 1: [np.empty((0, 3))]}
    for l in data["lines"]:
        if l["level"] == 0 and l["kind"] == "transport edge" and l["sort"] in ("1", "4"):
            out[0].append(flat(l["pts"]))
        elif l["level"] == 1 and l["kind"] == "transport edge":
            out[1].append(flat(l["pts"]))
    return {k: np.vstack(v) for k, v in out.items()}


def evidence(data, out):
    """[(id, mode, line, height at a point, layer)]"""
    survey = heights(data)
    lidar = data["lidar"]

    def seen(xy, reach=0, most=np.max):
        """The highest LiDAR ground within `reach` cells."""
        i, j = np.round(xy[:, 1] - lidar["y0"]).astype(int), np.round(xy[:, 0] - lidar["x0"]).astype(int)
        z = lidar["z"]
        return most([z[np.clip(i + a, 0, z.shape[0] - 1), np.clip(j + b, 0, z.shape[1] - 1)] for a in range(-reach, reach + 1) for b in range(-reach, reach + 1)], axis=0)
    # Some deck edges are recorded on the ground's level. LiDAR ground has no decks in it.
    survey[0] = survey[0][survey[0][:, 2] - seen(survey[0], 2) < 1.5]
    rail = np.vstack([np.empty((0, 3))] + [r["pts"][np.isfinite(r["pts"][:, 2])] for r in data["rails"] if r["mode"] == "rail"])
    area = lambda kind, level: shapely.union_all([shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:])) for a in data["areas"] if a["kind"] == kind and a["level"] == level])
    paved = area("road", 1).boundary

    bores = np.array([shapely.LineString(w["pts"][:, :2]) for w in data["ways"] if w["tags"].get("railway") == "rail" and len(w["pts"]) > 1
                      and (w["tags"].get("tunnel") or w["tags"].get("covered"))], object)

    def of_rail(own):
        """Between the track's own vertices, but for any its neighbours outvote."""
        own = own[np.isfinite(own[:, 2])]
        if len(own) < 2:
            # (A track the survey has no heights on: nothing says how high it is. The build
            # refuses it on its own, blind: owner, 23 December.)
            return lambda p: (np.nan, 0.0)
        line = shapely.LineString(own[:, :2])
        keep = []
        for k, p in enumerate(own):
            # A height the bare earth and the tracks around both deny, with no tunnel mapped
            # there, is the survey's mistake.
            if abs(p[2] - seen(p[None, :2])[0]) > 1 and not (len(bores) and shapely.distance(bores, shapely.points(p[:2])).min() < 4):
                beside = rail[(np.hypot(*(rail[:, :2] - p[:2]).T) < 14) & (np.hypot(*(rail[:, :2] - p[:2]).T) > 1.5), 2]
                if len(beside) > 3 and abs(np.median(beside) - seen(p[None, :2])[0]) < 1 < abs(p[2] - np.median(beside)):
                    keep.append(False)
                    continue
            around = own[np.argsort(np.hypot(*(own[:, :2] - p[:2]).T))[:5], 2]
            d = np.hypot(*(rail[:, :2] - p[:2]).T)
            near = rail[(d < 14) & (np.abs(rail[:, 2] - np.median(around)) < 1.2), 2]
            keep.append(len(near) < 4 or abs(p[2] - np.median(near)) < 0.35)
        if not any(keep):
            return lambda p: (np.nan, 0.0)
        s = shapely.line_locate_point(line, shapely.points(own[keep][:, :2]))
        h = own[keep][:, 2]
        return lambda p: (float(np.interp(line.project(shapely.Point(p)), s, h)), 0.0)

    near0 = cKDTree(survey[0][:, :2]) if len(survey[0]) else None
    deck_edges = survey[1][shapely.distance(paved, shapely.points(survey[1][:, :2])) < 0.3] if len(survey[1]) else survey[1]
    if len(deck_edges):
        # (The foot of a wall below a deck's edge is drawn on the same outline.)
        pairs = cKDTree(deck_edges[:, :2]).query_ball_point(deck_edges[:, :2], 1.0)
        deck_edges = deck_edges[[deck_edges[k, 2].max() - z < 0.4 for k, z in zip(pairs, deck_edges[:, 2])]]
    near1 = cKDTree(deck_edges[:, :2]) if len(deck_edges) else None
    upper = np.vstack([np.empty((0, 3)), *(along_line(l["pts"]) for l in data["lines"] if l["level"] == 1 and l["kind"] not in NO_EDGE)])
    above1 = cKDTree(upper[:, :2]) if len(upper) else None

    def by_edges(tree, q, p, middle):
        """(height, distance to the nearest) by the six nearest surveyed points."""
        if tree is None:
            return np.zeros(len(p)), np.full(len(p), np.inf)
        n = min(6, len(q))
        d, k = (v.reshape(len(p), n) for v in tree.query(p, k=n))
        w, z = 1 / (d + 0.5), q[k, 2]
        if not middle:  # (between a deck's two edges)
            return (w * z).sum(1) / w.sum(1), d[:, 0]
        o = np.argsort(z, 1)
        run = np.cumsum(np.take_along_axis(w, o, 1), 1)
        at = (run >= run[:, -1:] / 2).argmax(1)
        return np.take_along_axis(z, o, 1)[np.arange(len(p)), at], d[:, 0]
    # LiDAR ground says how high a street is only in the open. Under a deck it has the deck,
    # the ground or something between; over a tunnel the roof; under a bridge what it crosses.
    polygon = lambda a: shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:]))
    deck = area("road", 1)
    overhead = shapely.union_all([polygon(a) for a in data["areas"] if a["level"] > 0 and a["kind"] in ("road", "rail", "bridge")]).buffer(1.5)
    shapely.prepare(deck), shapely.prepare(overhead)
    streets = [w for w in data["ways"] if len(w["pts"]) > 1 and (w["tags"].get("highway") in ROADS or w["tags"].get("highway") in WALKS)]
    spans = shapely.union_all([shapely.LineString(w["pts"][:, :2]) for w in streets if w["tags"].get("bridge") not in (None, "no")])
    trams = [shapely.LineString(w["pts"][:, :2]) for w in data["ways"] if w["tags"].get("railway") == "tram" and w["tags"].get("tunnel") == "yes" and len(w["pts"]) > 1]
    bridged = {tuple(np.round(w["pts"][k][:2], 1)) for w in streets if w["tags"]["highway"] in ROADS and layer(w["tags"]) > 0 for k in (0, -1)}

    beside = beside_track(data)
    # (Where a street comes up to a platform's end the platform is a ramp.)
    ramps = shapely.union_all([shapely.Point(w["pts"][k][:2]).buffer(RAMPED) for w in data["ways"] if len(w["pts"]) > 1 and w["tags"].get("highway") in ROADS
                               for k in (0, -1) if any(g.distance(shapely.Point(w["pts"][k][:2])) < 1.5 for g, _ in beside.values())])
    stands = [(g, cKDTree(q[:, :2]), q[:, 2]) for g, q in beside.values()]

    # A landing between two flights below is below, though the map may not say so.
    feet = {tuple(np.round(w["pts"][k][:2], 1)) for w in streets if w["tags"]["highway"] == "steps" and floors(w["tags"])[0] < 0 for k in (0, -1)}
    landings = {id(w["tags"]) for w in streets if "level" not in w["tags"] and shapely.LineString(w["pts"][:, :2]).length < 8 and all(tuple(np.round(w["pts"][k][:2], 1)) in feet for k in (0, -1))}

    def on_platform(p):
        """The height of the platform at each point, by the track beside it; NaN elsewhere."""
        z = np.full(len(p), np.nan)
        for g, tree, h in stands:
            k = shapely.intersects_xy(g, *p.T)
            if k.any():
                d, n = tree.query(p[k], k=min(4, len(h)))
                z[k] = np.median(h[n].reshape(k.sum(), -1), 1) + PLATFORM[0] * np.where(shapely.intersects_xy(ramps, *p[k].T), 0.5, 1)
        return z
    below = {tuple(p) for w in streets if w["tags"]["highway"] in WALKS and floors(w["tags"])[0] < 0 for p in np.round(w["pts"][:, :2], 1)}
    # (Stairs that nothing is said of, up from a floor below: LiDAR has their top.)
    landings |= {id(w["tags"]) for w in streets if w["tags"]["highway"] == "steps" and "level" not in w["tags"] and any(tuple(np.round(w["pts"][k][:2], 1)) in below for k in (0, -1))}

    def known(tags, mode, p, touches):
        """(height, whether it is this street's, surveyed ground edges, how near they are)"""
        low, off = by_edges(near0, survey[0], p, True)
        bare = seen(p)
        level = layer(tags)
        q = shapely.points(p)
        if mode == "tram":
            inside = shapely.distance(shapely.union_all(trams), q) < 2.5 if trams else np.zeros(len(p), bool)
        else:
            inside = np.full(len(p), tags.get("tunnel", "no") != "no" or level < 0 or str(tags.get("level", "")).startswith("-") or id(tags) in landings)
        high, side = by_edges(near1, deck_edges, p, False)
        if near1 is not None:
            # (Where decks lie over one another, their edges do not say whose they are.)
            z = deck_edges[near1.query(p, k=min(6, len(deck_edges)))[1].reshape(len(p), -1), 2]
            mixed = np.ptp(z, 1) > 1
            side = np.where(mixed, np.inf, side)
            # (But the topmost street's are the topmost.)
            above = shapely.union_all([g for g, w in ((shapely.LineString(w["pts"][:, :2]), w) for w in streets) if layer(w["tags"]) > level])
            for i in np.flatnonzero(mixed & (level > 0) & (above.is_empty | (shapely.distance(above, q) > 15))):
                k = near1.query_ball_point(p[i], 11)
                if len(k) > 3:
                    z = deck_edges[k, 2]
                    high[i], side[i] = np.median(z[z > z.max() - 0.6]), 0.0
        if level > 0 and near1 is not None:
            # (Nor are they its own where anything else surveyed up there, right beside it,
            # is a storey higher: they are a lower deck's, seen past its side.)
            for i in np.flatnonzero(side < 12):
                k = above1.query_ball_point(p[i], 6)
                if k and upper[k, 2].max() - high[i] > 2.5:
                    side[i] = np.inf
        if level > 0:
            return high, (shapely.distance(deck, q) < 1.5) & (side < 12), low, np.full(len(p), np.inf)
        steady = seen(p, 1) + seen(p, 1, np.min) * -1 < 0.8
        open_ = ~shapely.contains_xy(overhead, *p.T)
        # A street on an embankment or a hall's roof: the survey calls it upper, and LiDAR
        # lies on it at its edges' height. (Not where a bridge crosses: that is overhead.)
        terrace = ~open_ & steady & (side < 12) & (np.abs(bare - high) < 0.4) & (shapely.distance(spans, q) > 8)
        # (An edge beside it that LiDAR denies is a wall's top. Where LiDAR is on its way from
        # one level to another neither will do alone.)
        z = np.where((off <= 2) & (np.abs(low - bare) < 1), low, bare)
        sure = ~inside & steady & (open_ | terrace)
        z = np.where(terrace, bare, z)
        if touches:
            # On the deck from the abutment on, which is before the map's bridge begins.
            up = (shapely.distance(deck, q) < 3) & (side < 12)
            z, sure = np.where(up, high, z), sure | up & (shapely.distance(deck, q) < 0.5)
        stand = on_platform(p) if mode == "way" and tags.get("highway") in WALKS else np.full(len(p), np.nan)
        up = np.isfinite(stand) & ~inside
        return np.where(up, stand, z), sure | up, low, np.where(inside | up, np.inf, off)

    def through():
        """Every street's heights along it: what is known, and between that evenly along the
        network. {id: (line, stations, heights, how far a floor may be from them)}"""
        area_ = out.buffer(150)
        lines = [(w["id"], w["tags"], "way", w["pts"][:, :2]) for w in streets] + [(r["id"], {}, "tram", r["pts"][:, :2]) for r in data["rails"] if r["mode"] == "tram"]
        lines = [l for l in lines if shapely.LineString(l[3]).intersects(area_)]
        node, sure, height, links, kept, tips, tips_of, at_point = {}, [], [], [], [], [], {}, {}
        # (Two floors that share a point are joined by a lift there, not by a slope.)
        def story(t, end):
            """The floor a way's point is on. (`end` 0 or 1: stairs are on a floor at their ends only.)"""
            if "level" not in t or t.get("highway") not in WALKS:
                return None
            low, high = floors(t)
            if t["highway"] != "steps":
                return low if low == high else None
            if low == high or end is None or t.get("incline") not in ("up", "down"):
                return None
            return high if (t["incline"] == "up") == (end == 1) else low
        apart = lambda a, b: a[-1] is not None and b[-1] is not None and a[-1] != b[-1]
        for rid, tags, mode, pts in lines:
            g = shapely.LineString(pts)
            corner = shapely.line_locate_point(g, shapely.points(pts))
            s = np.unique(np.round(np.r_[corner, np.arange(0, g.length, 1.0)], 3))
            p = shapely.get_coordinates(shapely.line_interpolate_point(g, s))
            touches = mode == "way" and layer(tags) == 0 and any(tuple(np.round(pts[k], 1)) in bridged for k in (0, -1))
            found = known(tags, mode, p, touches)
            ids = []
            corners = set(np.round(corner, 3))
            for k in range(len(s)):
                key = (mode, *np.round(p[k], 1), layer(tags), story(tags, 0 if k == 0 else 1 if k == len(s) - 1 else None)) if s[k] in corners else (rid, k)
                if s[k] in corners and k in (0, len(s) - 1):
                    # (Streets on two levels meet at one's end, not where they cross.)
                    tips_of.setdefault(key[:3], set()).add(key)
                if s[k] in corners:
                    at_point.setdefault(key[:3], set()).add(key)
                if key not in node:
                    node[key] = len(node)
                    sure.append(False), height.append(0.0)
                n = node[key]
                if found[1][k] and not sure[n]:
                    sure[n], height[n] = True, float(found[0][k])
                ids.append(n)
            # (Stairs climb by their steps, and a floor mapped on one level is level: only
            # what is left over is shared out along the way.)
            up = climb({"id": rid, "tags": tags, "pts": pts}) if mode == "way" else None
            stiff = 0.1 if up is not None else 0.05 if mode == "way" and tags.get("highway") in WALKS and "level" in tags and floors(tags)[0] == floors(tags)[1] < 0 else 1.0
            links += [(a, b, max(d * stiff, 0.02), (up or 0.0) * d / g.length) for a, b, d in zip(ids[:-1], ids[1:], np.diff(s)) if a != b]
            if mode == "tram":
                tips += [(ids[0], p[0]), (ids[-1], p[-1])]
            kept.append((rid, g, s, np.array(ids), found))
        for point, ends in tips_of.items():
            links += [(node[a], node[b], 0.05, 0.0) for a in ends for b in at_point[point] if a != b and not apart(a, b)]
        for keys in at_point.values():
            links += [(node[a], node[b], 0.05, 0.0) for a in keys for b in keys if a[3] == b[3] and a[-1] is None and b[-1] is not None]
        for i, (a, p) in enumerate(tips):
            links += [(a, b, 0.5, 0.0) for b, q in tips[i + 1:] if a != b and np.hypot(*(p - q)) < 0.7]
        sure, height, n = np.array(sure, bool), np.array(height), len(node)
        if not n:
            return {}
        a, b, d, up = (np.array(v) for v in zip(*links))
        net = sparse.coo_matrix((np.r_[1 / d, 1 / d], (np.r_[a, b], np.r_[b, a])), (n, n)).tocsr()
        parts = connected_components(net, False)[1]
        told = np.isin(parts, np.unique(parts[sure]))
        free = told & ~sure
        if free.any():
            lap = sparse.diags(np.asarray(net.sum(1)).ravel()) - net
            pull = np.zeros(n)
            np.add.at(pull, b, up / d), np.add.at(pull, a, -up / d)
            height[free] = spsolve(lap[free][:, free].tocsc(), pull[free] - lap[free][:, sure] @ height[sure])
        height[~told] = np.nan
        result = {}
        for rid, g, s, ids, (z, ok, low, off) in kept:
            h = np.where(ok, z, height[ids])
            # (A surveyed edge beside a hidden street, at the height it must have there.)
            own = ~ok & (off <= 2) & (np.abs(low - h) < 1.0)
            result[rid] = (g, s, np.where(own, low, h), np.where(ok | own, 0.0, HIDDEN))
        return result
    along = through()

    def of_way(rid):
        g, s, h, slack = along[rid]
        def z(p):
            at = g.project(shapely.Point(p))
            return float(np.interp(at, s, h)), float(slack[np.abs(s - at).argmin()])
        return z
    # Up to the edge of what was built. (A wheel over the edge needs no floor there: judge.)
    inner = shapely.buffer(out, -EDGE, join_style="mitre")
    routes = []

    def add(rid, mode, pts, z, level):
        g = shapely.LineString(np.asarray(pts)[:, :2]).intersection(inner)
        for n, part in enumerate(p for p in shapely.get_parts(g) if p.length > 3):
            routes.append((f"{rid}#{n}" if n else rid, mode, part, z, level))
    for r in data["rails"]:
        if r["mode"] == "rail":
            add(r["id"], "rail", r["pts"], of_rail(r["pts"]), None)
        elif r["id"] in along:
            add(r["id"], r["mode"], r["pts"], of_way(r["id"]), None)
    # (The outer edge of a platform's outline is the train's, if the map has it too near.)
    trains = shapely.union_all([g.intersection(shapely.union_all([shapely.LineString(r["pts"][:, :2]).buffer(WAIST[1] + 0.4) for r in data["rails"] if r["mode"] == "rail" and shapely.LineString(r["pts"][:, :2]).distance(g) < 3])) for g, _ in beside.values()])
    for w in data["ways"]:
        kind = w["tags"].get("highway")
        if len(w["pts"]) > 1 and (kind in ROADS or kind in WALKS):
            if w["id"] in along and kind in WALKS and floors(w["tags"])[0] == 0 and not trains.is_empty:
                for n, q in enumerate(q for q in shapely.get_parts(shapely.LineString(w["pts"][:, :2]).difference(trains)) if q.length > 1):
                    add(f"{w['id']}#{n}" if n else w["id"], "walk", shapely.get_coordinates(q), of_way(w["id"]), layer(w["tags"]))
            elif w["id"] in along:
                add(w["id"], "road" if kind in ROADS else "walk", w["pts"], of_way(w["id"]), layer(w["tags"]))
    # And each platform along its own edges, whether or not a path is mapped on it.
    for rid, (g, q) in beside.items():
        for n, part in enumerate(p for p in shapely.get_parts(g.buffer(-EDGE_WALK)) if p.geom_type == "Polygon" and p.area > 5):
            tree = cKDTree(q[:, :2])
            add(f"{rid}/edge{n}", "platform", shapely.get_coordinates(part.exterior), lambda p, t=tree, h=q[:, 2]: (float(np.median(h[t.query(p, k=min(4, len(h)))[1]])) + PLATFORM[0] * (0.5 if ramps.intersects(shapely.Point(p)) else 1), 0.0), None)
    return routes


def order(data, routes, out):
    """(upper, lower) pairs by the map's layers, at each crossing in plan."""
    tracks = [(w, shapely.LineString(w["pts"])) for w in data["ways"] if len(w["pts"]) > 1 and ("highway" in w["tags"] or w["tags"].get("railway") in ("rail", "tram"))
              and not (w["tags"].get("railway") == "subway")]
    tracks = [(w, g) for w, g in tracks if g.intersects(out)]

    def route(w, p):
        """The route that stands for a mapped way at a point."""
        if "highway" in w["tags"]:
            return next((r for r in routes if r[0].split("#")[0] == w["id"] and r[2].distance(p) < 0.5), None)
        near = [(r[2].distance(p), i) for i, r in enumerate(routes) if r[1] == w["tags"]["railway"]]
        d, i = min(near, default=(9, 0))
        return routes[i] if d < 1.5 else None
    found = set()
    for i, (a, ga) in enumerate(tracks):
        for b, gb in tracks[i + 1:]:
            la, lb = layer(a["tags"]), layer(b["tags"])
            # (Two on one floor are on one level, whichever of them is mapped as a tunnel.)
            if la == lb or a["tags"].get("level", "") == b["tags"].get("level", " ") or not ga.intersects(gb):
                continue
            for p in shapely.get_parts(ga.intersection(gb)):
                if p.geom_type != "Point" or not out.contains(p):
                    continue
                ra, rb = route(a, p), route(b, p)
                if ra and rb and shapely.crosses(ra[2], rb[2]):
                    found.add((ra[0], rb[0]) if la > lb else (rb[0], ra[0]))
    return sorted(found)


UNTOLD = "nothing says how high it is"


def ride(mesh, line, z_at, over, reach, parts=True):
    """A route's points on the floor, [problem], and how far it lies from the evidence."""
    p = points(line)
    out, problems, last, away, hidden = [], [], None, [], 0
    for xy in p:
        want, slack = z_at(xy)
        want -= over
        hidden += slack > 0
        if not np.isfinite(want):
            problems.append(("evidence", xy, 0.0, UNTOLD))
            return np.column_stack([p, np.zeros(len(p))]), problems, away, hidden
        found = [h for h, k in mesh.heights(*xy) if not mesh.under[k]]
        if not found:
            problems.append(("support", xy, want, "no floor at all"))
            out.append((*xy, want if last is None else last))
            continue
        # The first floor by the evidence, each next by the last; and where two can be gone on
        # to (a ramp leaves the ground it stands on), by the evidence again. (Not a track: it
        # would go from ballast to sleeper and back.)
        on = [h for h in found if parts and last is not None and abs(h - last) <= JUMP]
        h = min(on, key=lambda h: abs(h - want)) if on else min(found, key=lambda h: abs(h - (want if last is None else last)))
        if last is not None and abs(h - last) > JUMP:
            problems.append(("step", xy, h, f"{h - last:+.2f} m in {STEP} m"))
        if not slack:
            away.append(h - want)
        if abs(h - want) > reach + slack:
            problems.append(("evidence", xy, h, f"{h - want:+.2f} m from the {'height between its ends' if slack else 'surveyed height'}"))
        last = h
        out.append((*xy, h))
    return np.array(out) + [0, 0, over], problems, away, hidden


def judge(data, output, render, collision):
    """oracle.check over every route of the evidence in the output boxes."""
    out = shapely.union_all([shapely.box(*b) for b in output])
    routes = evidence(data, out)
    made, problems, notes, unknown = [], [], {}, set()
    # (Nothing taller than the signs on the only way there gets to a street.)
    signs = data["tall"] if "tall" in data else {}
    for rid, mode, line, z, _ in routes:
        half, low, high, wheel, over, reach, source = VEHICLE[mode]
        high = min(high, signs.get(rid.split("#")[0], high))
        pts, bad, away, hidden = ride(collision, line, z, over, reach, mode != "rail")
        problems += [Problem(c, rid, (*xy, h), t, mesh="collision") for c, xy, h, t in bad]
        notes[rid] = {"mode": mode, "length": round(line.length, 1), "metres judged by its ends": round(hidden * STEP, 1), "from evidence": [round(float(v), 3) for v in np.percentile(away, [0, 50, 100])] if away else None}
        if any(c == "evidence" and t == UNTOLD for c, xy, h, t in bad):
            # (Nothing says how high it is: that is its fault, told once. It is not ridden at
            # nought, where every floor would be one more.)
            unknown.add(rid)
            continue
        made.append(Route(rid, mode, pts, half, low, high, source, (over + 0.25, 0.05) if mode == "rail" else (0.3, 0.3), (wheel,) if wheel else (0.0,), WAIST if mode == "rail" else (0.0, 0.0)))
    expect = Expect({r[0]: r[2].length for r in routes if r[0] not in unknown}, order(data, routes, out))
    # Tracks that share an end share its height.
    rails = [(r[0], r[2]) for r in routes if r[1] == "rail" and r[0] not in unknown]
    for i, (a, ga) in enumerate(rails):
        for b, gb in rails[i + 1:]:
            for ea in (0, -1):
                for eb in (0, -1):
                    if np.hypot(*(np.subtract(ga.coords[ea], gb.coords[eb]))) < 0.2:
                        expect.joins.append((a, ea, b, eb))
    built = shapely.buffer(out, -0.05, join_style="mitre")
    shapely.prepare(built)
    result = check(made, expect, render, collision, lambda x, y: shapely.contains_xy(built, x, y))
    result["problems"] = problems + result["problems"]
    for rid, n in notes.items():
        result["routes"][rid] = result["routes"].get(rid, {}) | n
    result["order"], result["joins"] = expect.order, expect.joins
    return result


# Service track the survey never draws (the build's status "unsurveyed": spurs, yards and
# sidings fitted to open-ground LiDAR, their ends pinned to the axes they leave). Not a fault
# (owner), so it is judged apart: what is found of it is told beside the faults, never with them.
SERVICE_GRADE = {"rail": 0.04, "tram": 0.09}  # the steepest a track may climb: the city's own extremes
CHORD = 10.0        # m over which a grade is measured (one rail's length: a wheel can't feel less)
GRADE_SLACK = 0.005  # what a measured grade may be over its limit (a triangle's facets)
KINK = 0.02         # the most a grade may change from one chord to the next (a vertical curve of 500 m)
MEET = 6.0          # m from a surveyed axis of its mode that a track's end is where it leaves it
JOIN = 0.6          # m: ends this near are one point
LEVEL_CROSSING = {"road": 5.0, "walk": 2.5}  # m from a mapped street or path across a track at its level: its floor is the street's, at the rail's head


def lidar_open(data):
    """Where open-ground LiDAR may be read for a track: not on or under a deck, a roof, a
    surveyed building or anything surveyed off the ground, nor in or over a tunnel, a covered
    way or a mapped bridge (the whole of one mapped as an area: a closed way tagged an area, or
    a platform's outline, not only its rim). A prepared geometry of where it may NOT be."""
    polygon = lambda a: shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:]))
    shut = [polygon(a).buffer(1.5) for a in data["areas"] if a["level"] != 0 or a["kind"] == "building"]
    for w in data["ways"]:
        t, p = w["tags"], w["pts"][:, :2]
        if len(p) > 1 and (t.get("tunnel", "no") != "no" or t.get("covered", "no") != "no" or t.get("bridge", "no") != "no" or t.get("building") or t.get("building:part")):
            shut.append(shapely.LineString(p).buffer(4.0))
            if len(p) > 3 and np.hypot(*(p[0] - p[-1])) < 0.05 and (t.get("area") == "yes" or t.get("railway") == "platform" or t.get("public_transport") == "platform"):
                shut.append(shapely.make_valid(shapely.Polygon(p)).buffer(1.5))
    g = shapely.union_all(shut) if shut else shapely.Polygon()
    shapely.prepare(g)
    return g


def unsurveyed(data, output, collision, tracks):
    """Each unsurveyed service track ridden over the finished floor, judged apart from the faults
    (`judge`): {"findings": [Problem], "routes": {id: {...}}}. `tracks`: {id: (mode, [[x, y],
    ...])}, the plan of each as it was drawn (the map's line; its heights are the floor's).
    - "grade": steeper over a CHORD than its mode's limit;
    - "kink": a grade that changes by more than KINK from one chord to the next, and "step":
      a floor that jumps more than JUMP in STEP;
    - "end": an end where it leaves a surveyed axis of its mode, away from that axis's height;
    - "clearance" and "support": anything in its envelope (a track under the ground), and a
      wheel with no floor, as `oracle.check` has them.
    Its height is taken first where nothing else can be wrong about it: an end on a surveyed
    axis; else open-ground LiDAR (`lidar_open`; never on or under a deck, a roof, a building,
    nor in a tunnel); else the highest floor at its first point, and said so."""
    from .oracle import Route, supported, sweep
    out = shapely.union_all([shapely.box(*b) for b in output])
    inner = shapely.buffer(out, -EDGE, join_style="mitre")
    built = shapely.buffer(out, -0.05, join_style="mitre")
    shapely.prepare(built)
    lidar = data["lidar"]
    shut = lidar_open(data)
    axes = {m: [(r["id"], shapely.LineString(r["pts"][:, :2]), r["pts"]) for r in data["rails"] if r["mode"] == m and len(r["pts"]) > 1] for m in SERVICE_GRADE}
    mapped = {m: [shapely.LineString(w["pts"][:, :2]) for w in data["ways"] if w["tags"].get("railway") == m and len(w["pts"]) > 1] for m in SERVICE_GRADE}
    findings, routes = [], {}
    # (At a level crossing the floor is the street's, as high as the rail's head, not the bed's:
    # a track's grade is measured past it. Its envelope and wheels are judged there all the same.)
    level = shapely.union_all([shapely.LineString(w["pts"][:, :2]).buffer(LEVEL_CROSSING["road" if w["tags"]["highway"] in ROADS else "walk"])
                               for w in data["ways"] if len(w["pts"]) > 1 and w["tags"].get("highway") in ROADS | WALKS and layer(w["tags"]) == 0
                               and w["tags"].get("level", "0") in ("0", "")])
    shapely.prepare(level)

    def ground(xy):
        i, j = int(round(xy[1] - lidar["y0"])), int(round(xy[0] - lidar["x0"]))
        if shapely.intersects_xy(shut, *xy) or not (0 <= i < lidar["z"].shape[0] and 0 <= j < lidar["z"].shape[1]):
            return np.nan
        return float(lidar["z"][i, j])

    def leaves(mode, line, end):
        """(axis id, its running height there) where the track's end leaves a surveyed axis of
        its mode: the map's track goes on past the end, and the axis is within MEET; or None."""
        e = shapely.Point(end)
        own = line.buffer(0.05)
        if not any(g.distance(e) < JOIN and not g.difference(own).is_empty and g.difference(own).distance(e) < JOIN for g in mapped[mode]):
            return None
        near = [(g.distance(e), rid, g, pts) for rid, g, pts in axes[mode] if g.distance(e) < MEET]
        if not near:
            return None
        _, rid, g, pts = min(near, key=lambda v: v[0])
        z = pts[np.isfinite(pts[:, 2])]
        if len(z) < 2:
            return None
        s = shapely.line_locate_point(g, shapely.points(z[:, :2]))
        o = np.argsort(s)
        return rid, float(np.interp(g.project(e), s[o], z[o, 2]))
    for rid, (mode, plan) in sorted(tracks.items()):
        half, low, high, wheel, over, reach, source = VEHICLE[mode]
        whole = shapely.LineString(np.asarray(plan)[:, :2])
        tips = [np.asarray(whole.coords[0]), np.asarray(whole.coords[-1])]
        met = [leaves(mode, whole, t) for t in tips]
        parts = [p for p in shapely.get_parts(whole.intersection(inner)) if p.geom_type == "LineString" and p.length > 3]
        for n, part in enumerate(parts):
            name = f"{rid}#{n}" if n else rid
            p = points(part)
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
            floors = [[h for h, k in collision.heights(*xy) if not collision.under[k]] for xy in p]
            # Where its height is first known, and what.
            start, want, by = None, None, None
            for k, end in ((0, 0), (len(p) - 1, 1)):
                if met[end] is not None and np.hypot(*(p[k] - tips[end][:2])) < 0.01:
                    start, want, by = k, met[end][1] - over, f"pinned to {met[end][0]}"
                    break
            if start is None:
                for k, xy in enumerate(p):
                    g = ground(xy)
                    if np.isfinite(g) and floors[k]:
                        start, want, by = k, g, "open-ground LiDAR"
                        break
            if start is None:
                k = next((k for k, f in enumerate(floors) if f), None)
                if k is None:
                    findings.append(Problem("support", name, (*p[0], np.nan), "no floor at all", mesh="collision"))
                    routes[name] = {"mode": mode, "length": round(part.length, 1), "height from": None}
                    continue
                start, want, by = k, max(floors[k]), "nothing: the highest floor"
            z = np.full(len(p), np.nan)
            # Ridden from there both ways, each floor the nearest the last.
            for order in (range(start, len(p)), range(start, -1, -1)):
                last = want
                for k in order:
                    if not floors[k]:
                        if k != start:
                            findings.append(Problem("support", name, (*p[k], last), "no floor at all", station=float(s[k]), mesh="collision"))
                        continue
                    h = min(floors[k], key=lambda h: abs(h - last))
                    if k != start and abs(h - last) > JUMP:
                        findings.append(Problem("step", name, (*p[k], h), f"{h - last:+.2f} m in {STEP} m", station=float(s[k]), mesh="collision"))
                    z[k], last = h, h
            ok = np.isfinite(z)
            if ok.sum() < 2:
                routes[name] = {"mode": mode, "length": round(part.length, 1), "height from": by}
                continue
            z = np.interp(s, s[ok], z[ok])
            bed = ~shapely.intersects_xy(level, *p.T) if not level.is_empty else np.ones(len(p), bool)
            graded = np.interp(s, s[bed], z[bed]) if bed.sum() >= 2 else z
            # Grades over a chord, and how they change from one chord to the next.
            n_ = max(int(round(CHORD / STEP)), 1)
            limit = SERVICE_GRADE[mode]
            if len(s) > n_:
                g = (graded[n_:] - graded[:-n_]) / np.maximum(s[n_:] - s[:-n_], 1e-9)
                for k in np.flatnonzero(np.abs(g) > limit + GRADE_SLACK):
                    m = k + n_ // 2
                    findings.append(Problem("grade", name, (*p[m], z[m]), f"{g[k]:+.1%} over {CHORD:.0f} m, {limit:.0%} the most", station=float(s[m]), mesh="collision"))
                if len(g) > n_:
                    d = g[n_:] - g[:-n_]
                    for k in np.flatnonzero(np.abs(d) > KINK):
                        m = k + n_
                        findings.append(Problem("kink", name, (*p[m], z[m]), f"{d[k]:+.1%} change of grade from one {CHORD:.0f} m to the next", station=float(s[m]), mesh="collision"))
            # Its ends meet the surveyed lines they leave.
            for k, end in ((0, 0), (len(p) - 1, 1)):
                if met[end] is not None and np.hypot(*(p[k] - tips[end][:2])) < 0.01:
                    off = z[k] + over - met[end][1]
                    if abs(off) > reach:
                        findings.append(Problem("end", name, (*p[k], z[k]), f"{off:+.2f} m from {met[end][0]}, which it leaves here", station=float(s[k]), mesh="collision"))
            route = Route(name, mode, np.column_stack([p, z + over]), half, low, high, source, (over + 0.25, 0.05) if mode == "rail" else (0.3, 0.3), (wheel,) if wheel else (0.0,))
            room, _ = sweep(route, collision, "collision")
            floor, offs = supported(route, collision, "collision", lambda x, y: shapely.contains_xy(built, x, y))
            findings += room + floor
            routes[name] = {"mode": mode, "length": round(part.length, 1), "height from": by,
                            "grade": round(float(np.abs(g).max()), 4) if len(s) > n_ else None, "ends met": [met[e][0] for e in (0, 1) if met[e] is not None]}
    return {"findings": findings, "routes": routes}
