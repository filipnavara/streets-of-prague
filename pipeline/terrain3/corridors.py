"""Routes, what carries each along the way, and how they pass each other.

Evidence only: the surveyed axes and areas, bare-earth LiDAR and OSM's network. Support is
settled before any height is solved, because it says which observations are about the route
(LiDAR over a covered track is about its roof). Nothing here knows a place.
"""
from dataclasses import dataclass, field

import numpy as np
import shapely
import shapely.ops
from scipy.ndimage import map_coordinates
from shapely import STRtree

from .sources import tallest

DRIVEN = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service",
          "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link"}
WALKED = {"footway", "path", "cycleway", "pedestrian", "steps", "track"}
# What each kind of traffic needs. `half`: half its width with a margin each side; `low`: up
# to here is support; `high`: what must be free over the running line; `room`: what a
# structure is given where there is room (an overhead line's); `bed`: the surface under
# the running line; `depth`: from that surface to the underside of what carries it.
MODES = {
    "rail": dict(half=1.85, low=0.35, high=4.75, room=5.8, bed=0.2, depth=0.9, sheet=9.0, beside=2.5, gauge=0.75,
                 source="UIC GC vehicle outline 3.15 x 4.65 m, 0.275 m to each side, 0.10 m over; assumed 0.9 m from ballast top to soffit"),
    "tram": dict(half=1.5, low=0.2, high=3.8, room=5.6, bed=0.0, depth=1.2, sheet=6.0, beside=1.6, gauge=0.75,
                 source="tram 2.5 x 3.6 m, 0.25 m to each side, 0.20 m over; the wire is not in it"),
    "road": dict(half=1.5, low=0.2, high=4.2, room=4.8, bed=0.0, depth=1.2, sheet=10.0, beside=1.6, gauge=0.9,
                 source="lorry 2.5 x 4.0 m, 0.25 m to each side, 0.20 m over; assumed 1.2 m from paving to soffit"),
    "walk": dict(half=0.45, low=0.25, high=2.2, room=2.5, bed=0.0, depth=0.8, sheet=2.0, beside=1.0, gauge=0.0, source="walker 0.9 x 2.2 m"),
}
JOIN = 0.6       # m: axes' ends this close are one point (districts' files are cut 0.2 m apart)
SMEARED = 0.8               # m within a metre: bare earth at a wall, on neither level
STEEPEST = 3                # of them a metre: 15 %
RISE = 0.05                 # m: how finely heights are told apart
CLOSE = 0.3                 # m: evidence this near the way taken is on it
SLIM = 0.6                  # m of structure under a ramp the survey draws no deck for
SLOT = 8                    # m between two decks: too little for LiDAR to be level in
THROUGH = 12.0   # degrees: the most a route turns where two axes meet
APART = 2.5      # m: heights further apart than this are different levels
SAME = 1.2       # m: and closer than this one level; between the two it can't be said
VERTEX = 10.0    # m from a surveyed vertex that a line's height is known: a 20 m chord sags 0.1 m on a 4 % change of grade


class Unresolved(Exception):
    """The evidence doesn't say how things are arranged. Never guessed at."""


@dataclass
class Corridor:
    id: str
    mode: str
    line: shapely.LineString
    sources: list
    tags: dict = field(default_factory=dict)
    seen: list = field(default_factory=list)      # observations [(station, left, height, sigma, source)]
    rough: np.ndarray = None                      # the height before the fit, per metre
    support: np.ndarray = None                    # "ground", "covered" or "deck", per metre
    unknown: str = ""                             # why it can't be solved, if it can't
    gaps: list = field(default_factory=list)      # stretches only their ends tell of [(from, to, "deck" or "covered")]
    signs: list = field(default_factory=list)     # posted heights [(from, to, m)]
    traced: np.ndarray = None                     # where `rough` is from trace.py, per metre
    blank: np.ndarray = None                      # where LiDAR can't see it: under a deck
    on: np.ndarray = None                         # ... and evidence lies on it
    cuts: tuple = ()                              # its ends that were one street with the next part
    part: str = ""                                # "ground" or "structure", once cut in two
    bridges: list = field(default_factory=list)   # mapped bridges [(from, to, layer)]

    @property
    def need(self):
        # (A ramp one lane wide is a slab half as thick as a road bridge.)
        slim = any(kind == "deck" for *_, kind in self.gaps)
        return {**MODES[self.mode], "depth": SLIM} if slim else MODES[self.mode]

    def free(self, s):
        """What must be free over it at a station: what is posted, where that is less."""
        return min([self.need["high"], *(m for a, b, m in self.signs if a - 1 <= s <= b + 1)])

    @property
    def s(self):
        return np.linspace(0, self.line.length, int(np.ceil(self.line.length)) + 1)

    def at(self, s):
        return shapely.get_coordinates(shapely.line_interpolate_point(self.line, s))

    def locate(self, xy):
        """(station, how far left, distance) of points."""
        p = shapely.points(xy)
        s = shapely.line_locate_point(self.line, p)
        a, b = self.at(np.maximum(s - 0.25, 0)), self.at(np.minimum(s + 0.25, self.line.length))
        u = b - a
        u /= np.maximum(np.hypot(*u.T), 1e-9)[:, None]
        d = np.asarray(xy) - self.at(s)
        far = shapely.distance(self.line, p)
        for end, way in ((0.0, -1), (self.line.length, 1)):
            if end in self.cuts:
                # Past the mouth of a tunnel the street is down in it, not on the ground here.
                far = far + 3 * np.where(np.abs(s - end) < 1e-6, np.maximum(way * (u * d).sum(1), 0), 0)
        return s, u[:, 0] * d[:, 1] - u[:, 1] * d[:, 0], far


class Lidar:
    def __init__(self, d):
        self.x0, self.y0, self.z = d["x0"], d["y0"], d["z"]
        z = np.where(np.isfinite(self.z), self.z, np.nanmedian(self.z))
        pad = np.pad(z, 1, mode="edge")
        around = np.stack([pad[1 + i:pad.shape[0] - 1 + i, 1 + j:pad.shape[1] - 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)])
        self.filled, self.range = z, around.max(0) - around.min(0)

    def at(self, xy, of=None):
        xy = np.asarray(xy, float)
        return map_coordinates(self.filled if of is None else of, [xy[:, 1] - self.y0, xy[:, 0] - self.x0], order=1, mode="nearest")


def chains(parts):
    """Axes put end to end into through routes: [(coordinates, [part ids])], and where the
    others branch off them [(route, end, route)]. `parts`: [(id, coordinates)]."""
    if not parts:
        return []
    ends = [(k, e, np.asarray(c)[0 if e == 0 else -1, :2]) for k, (_, c) in enumerate(parts) for e in (0, 1)]
    xy = np.array([p for *_, p in ends])
    near = STRtree(shapely.points(xy)).query(shapely.points(xy), predicate="dwithin", distance=JOIN).T

    def away(k, e):
        """The direction out of a part at its end, over its last 5 m."""
        line = shapely.LineString(np.asarray(parts[k][1])[:, :2])
        a, b = (0, min(5, line.length)) if e == 0 else (line.length, max(line.length - 5, 0))
        a, b = shapely.get_coordinates(line.interpolate(a))[0], shapely.get_coordinates(line.interpolate(b))[0]
        return (a - b) / max(np.hypot(*(a - b)), 1e-9)

    pairs = []
    for i, j in near:
        if i < j and ends[i][0] != ends[j][0]:
            turn = np.degrees(np.arccos(np.clip(-(away(*ends[i][:2]) @ away(*ends[j][:2])), -1, 1)))
            if turn < THROUGH:
                pairs.append((turn, i, j))
    mate = {}
    for _, i, j in sorted(pairs):
        if i not in mate and j not in mate:
            mate[i], mate[j] = j, i
    out, done = [], set()
    # From each free end (then whatever is left: a ring).
    for start in sorted(range(len(ends)), key=lambda i: i in mate):
        if ends[start][0] in done:
            continue
        coords, ids, i = [], [], start
        while ends[i][0] not in done:
            k, e, _ = ends[i]
            done.add(k)
            c = np.asarray(parts[k][1])
            c = c if e == 0 else c[::-1]
            if coords and np.hypot(*(c[0, :2] - coords[-1][:2])) < JOIN:
                coords[-1] = np.where(np.isfinite(coords[-1]), coords[-1], c[0])
                c = c[1:]
            coords += list(c)
            ids.append(parts[k][0])
            i = mate.get(i ^ 1)
            if i is None:
                break
        out.append((np.array(coords), ids))
    return out


def layer(tags):
    try:
        return int(float(tags.get("layer", 0)))
    except ValueError:
        return 0


def routes(data):
    """Every corridor of a window, and a ledger saying what became of each mapped way."""
    found, ledger = [], {}
    tall = data["tall"] if "tall" in data else tallest(data["ways"])
    # (The survey's tracks do not say where they are in a tunnel; the map does.)
    bores = [w["pts"] for w in data["ways"] if w["tags"].get("railway") == "tram" and w["tags"].get("tunnel") == "yes" and len(w["pts"]) > 1]
    for mode in ("rail", "tram"):
        parts = [(r["id"], r["pts"]) for r in data["rails"] if r["mode"] == mode]
        for pts, ids in chains(parts) if parts else ():
            line = shapely.LineString(pts[:, :2])
            c = Corridor("+".join(ids), mode, line, ids)
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(pts[:, :2], axis=0).T))]
            c.seen = [(float(a), 0.0, float(z), 0.05, ids[0]) for a, z in zip(s, pts[:, 2]) if np.isfinite(z)]
            for w in bores if mode == "tram" else ():
                q, _, d = c.locate(shapely.get_coordinates(shapely.line_interpolate_point(shapely.LineString(w), np.linspace(0, 1, 20), normalized=True)))
                if np.median(d) < 2 and np.ptp(q[d < 2]) > 3:
                    c.gaps.append((float(q[d < 2].min()), float(q[d < 2].max()), "covered"))
            found.append(c)
    driven = []
    for w in data["ways"]:
        t = w["tags"]
        kind = t.get("highway") or t.get("railway")
        if kind in DRIVEN and t.get("area") != "yes" and len(w["pts"]) > 1:
            driven.append(w)
            ledger[w["id"]] = "solved"
        elif kind in WALKED:
            ledger[w["id"]] = "lies on the land; no profile of its own"
        elif t.get("railway") in ("rail", "tram"):
            ledger[w["id"]] = "solved on its surveyed axis"
        elif t.get("tunnel") == "yes" and layer(t) <= -2:
            ledger[w["id"]] = f"out of scope: a tunnel at layer {layer(t)}"
        else:
            ledger[w["id"]] = f"no traffic of its own here ({kind})"
    by = {w["id"]: w for w in driven}
    for pts, ids in chains([(w["id"], w["pts"]) for w in driven]):
        c = Corridor("+".join(ids), "road", shapely.LineString(pts), ids, by[ids[0]]["tags"])
        # The same street runs on through a bridge: only what carries it changes.
        for i in ids:
            if by[i]["tags"].get("bridge") not in (None, "no"):
                s = c.locate(by[i]["pts"])[0]
                c.bridges.append((float(s.min()), float(s.max()), layer(by[i]["tags"])))
            s = c.locate(by[i]["pts"])[0]
            if by[i]["tags"].get("tunnel") == "yes":
                c.gaps.append((float(s.min()), float(s.max()), "covered"))
            if i in tall:
                c.signs.append((float(s.min()), float(s.max()), tall[i]))
        found.append(c)
    return found, ledger


def misread(data, lidar, far=1.0, reach=14.0, least=4):
    """Track heights the survey has wrong: out by more than `far` from the bare earth and from
    the tracks beside them, which agree with each other, where no tunnel is mapped. In `data`
    they get the height beside them; returned: [{track, at, height, beside}]."""
    rails = [r for r in data["rails"] if r["mode"] == "rail"]
    if not rails:
        return []
    p = np.vstack([r["pts"] for r in rails])
    who = np.repeat(np.arange(len(rails)), [len(r["pts"]) for r in rails])
    known = np.isfinite(p[:, 2])
    bore = [shapely.LineString(w["pts"]) for w in data["ways"] if w["tags"].get("railway") == "rail" and len(w["pts"]) > 1
            and (w["tags"].get("tunnel", "no") != "no" or w["tags"].get("covered", "no") != "no")]
    odd = known & (np.abs(p[:, 2] - lidar.at(p[:, :2])) > far) & (shapely.distance(shapely.union_all(bore), shapely.points(p[:, :2])) > 4 if bore else True)
    out = []
    for k in np.flatnonzero(odd):
        near = known & (who != who[k]) & (np.hypot(*(p[:, :2] - p[k, :2]).T) < reach)
        if near.sum() < least:
            continue
        z = np.median(p[near, 2])
        if abs(p[k, 2] - z) > far and abs(z - lidar.at(p[k:k + 1, :2])[0]) < far:
            out.append((k, {"track": rails[who[k]]["id"], "at": np.round(p[k, :2], 2).tolist(), "height": round(float(p[k, 2]), 2), "beside": round(float(z), 2)}))
    if out:
        p[[k for k, _ in out], 2] = [o["beside"] for _, o in out]
        data["rails"] = [r for r in data["rails"] if r["mode"] != "rail"] + [{**r, "pts": q} for r, q in zip(rails, np.split(p, np.cumsum([len(r["pts"]) for r in rails])[:-1]))]
    return [o for _, o in out]


class Areas:
    """The survey's surfaces by kind and level."""

    def __init__(self, data):
        self.by = {}
        for a in data["areas"]:
            g = shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:]))
            self.by.setdefault((a["kind"], a["level"]), []).append(g)
        # What carries streets over others, however many storeys the survey counts there.
        for name, kinds in (("deck", ("bridge", "road")), ("carriageway", ("road",))):
            parts = [g for (kind, level), gs in self.by.items() if kind in kinds and level > 0 for g in gs]
            if parts:
                self.by[name, 1] = [g for g in shapely.get_parts(shapely.union_all(parts, grid_size=0.01)) if g.geom_type == "Polygon"]

    def of(self, kind, level):
        return self.by.get((kind, level), [])

    def union(self, kind, level):
        return shapely.union_all(self.of(kind, level)) if self.of(kind, level) else shapely.Polygon()


def grounded(data, lidar):
    """`data` with the roofs that are ground put on the ground's level: as much of the survey's
    upper surfaces as bare-earth LiDAR lies on too, at the height of their own edges. A street
    on an embankment, or on the roof of a hall, is like any other for what is built on it. (Over
    a street LiDAR lies on what the bridge is over.) And how many m2, by kind."""
    # (Tracks have heights of their own to tell by.)
    upper = [k for k, a in enumerate(data["areas"]) if a["level"] > 0 and a["kind"] not in ("building", "rail", "bridge")]
    edges = [l["pts"][np.isfinite(l["pts"][:, 2])] for l in data["lines"] if l["level"] > 0 and l["kind"] in ("transport edge", "building edge")]
    p = np.vstack([np.empty((0, 3)), *edges])
    if not upper or not len(p):
        return data, {}
    tree, areas, roofs, count = STRtree(shapely.points(p[:, :2])), list(data["areas"]), [], {}
    cuts = STRtree([shapely.LineString(l["pts"][:, :2]) for l in data["lines"] if len(l["pts"]) > 1 and l["level"] >= 0 and l["kind"] != "railing"])
    for k in upper:
        a = data["areas"][k]
        g = shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:]))
        near = tree.query(g, predicate="dwithin", distance=0.3)
        x0, y0, x1, y1 = g.bounds
        x, y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        inside = shapely.contains_xy(g, x, y)
        q = np.column_stack([x[inside], y[inside]])
        if len(near) < 4 or len(q) < 5:
            continue
        off = np.empty(len(q))
        for n in range(0, len(q), 500):
            d = np.hypot(q[n:n + 500, 0, None] - p[near, 0], q[n:n + 500, 1, None] - p[near, 1])
            # (The third best of the eight nearest: a deck's outline has the foot of its wall too.)
            off[n:n + 500] = np.sort(np.abs(p[near][np.argsort(d, 1)[:, :8], 2] - lidar.at(q[n:n + 500])[:, None]), 1)[:, min(2, len(near) - 1)]
        if (off < 0.5).mean() < 0.3:
            continue
        # What LiDAR falls through, but for what is less than 2 m wide, and to where it is
        # level again beside it.
        hole = shapely.union_all([shapely.box(u - 0.5, v - 0.5, u + 0.5, v + 0.5) for u, v in q[off > SAME]])
        hole = hole.buffer(0.1).buffer(-1.1).buffer(2.5, join_style="mitre")
        # Between two surveyed lines it is one or the other.
        inner = cuts.query(g, predicate="intersects")
        if not hole.is_empty and len(inner):
            net = shapely.union_all([g.boundary, *shapely.intersection(cuts.geometries[inner], g)], grid_size=0.01)
            parts = [v for v in shapely.get_parts(shapely.polygonize([net])) if g.contains(v.representative_point())]
            made = []
            for v in parts:
                m = shapely.contains_xy(v.buffer(-0.7), *q.T)
                m = m if m.sum() >= 3 else shapely.contains_xy(v, *q.T)
                share = (off[m] > SAME).mean() if m.any() else hole.intersection(v).area / v.area
                made.append(v if share > 0.8 else shapely.Polygon() if share < 0.05 else hole.intersection(v))
            hole = shapely.union_all(made, grid_size=0.01)
        solid, rest = (shapely.union_all([r for r in shapely.get_parts(v) if r.geom_type == "Polygon" and r.area > 4]) for v in (g.difference(hole), g.intersection(hole)))
        if solid.is_empty:
            continue
        areas[k] = None
        for level, part in ((0, solid), (a["level"], rest)):
            for n, r in enumerate(shapely.get_parts(part)):
                areas.append({**a, "id": f"{a['id']}^{level}.{n}", "level": level, "rings": [shapely.get_coordinates(v) for v in (r.exterior, *r.interiors)]})
        roofs.append(solid)
        count[a["kind"]] = round(count.get(a["kind"], 0) + solid.area)
    if not roofs:
        return data, {}
    # (A bridge's own outline has no edges: it is up where the street on it is.)
    near = shapely.union_all(roofs).buffer(0.3)
    for k, a in list(enumerate(areas)):
        if a and a["kind"] == "bridge" and a["level"] > 0:
            g = shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:]))
            if g.intersects(near):
                areas[k] = None
                rest = g.difference(near).buffer(-0.5).buffer(0.5)
                areas += [{**a, "id": f"{a['id']}^{n}", "rings": [shapely.get_coordinates(v) for v in (r.exterior, *r.interiors)]}
                          for n, r in enumerate(shapely.get_parts(rest)) if r.geom_type == "Polygon" and r.area > 4]
    shapely.prepare(near)
    lines = list(data["lines"])
    for l in data["lines"]:
        if l["level"] > 0:
            q = l["pts"]
            ok = shapely.contains_xy(near, *q[:, :2].T) & (np.abs(q[:, 2] - lidar.at(q[:, :2])) < 0.5)
            cut = np.flatnonzero(np.diff(np.r_[False, ok, False].astype(int)))
            lines += [{**l, "id": f"{l['id']}^{n}", "level": 0, "pts": q[a:b]} for n, (a, b) in enumerate(zip(cut[::2], cut[1::2])) if b - a > 1]
    return {**data, "areas": [a for a in areas if a], "lines": lines}, count


def classify(found, data, lidar, areas):
    """What carries each corridor along its way, from how its height lies to the bare earth."""
    decks = {m: areas.union(k, 1) for m, k in (("rail", "rail"), ("road", "deck"), ("tram", "deck"))}
    notes = []
    for c in found:
        xy = c.at(c.s)
        ground = lidar.at(xy)
        if c.mode == "rail":
            if len(c.seen) < 2:
                raise Unresolved(f"{c.id}: a railway without surveyed heights")
            # (The middle of three: one wrong vertex must not make a tunnel.)
            z = np.array([o[2] for o in c.seen])
            if len(z) > 2:
                m = np.r_[np.median(z[:3]), np.median(np.stack([z[:-2], z[1:-1], z[2:]]), 0), np.median(z[-3:])]
                z = np.where(np.abs(z - m) > SAME, m, z)
            c.rough = np.interp(c.s, [o[0] for o in c.seen], z)
            on = shapely.contains_xy(decks["rail"], *xy.T)
            gap = ground - c.rough
            c.support = np.where(gap > APART, "covered", np.where(on | (gap < -APART), "deck", "ground")).astype(object)
            # A mapped tunnel is a second witness of where the roof ends.
            for w in data["ways"]:
                if w["tags"].get("railway") != "rail" or w["tags"].get("tunnel") != "yes" or len(w["pts"]) < 2:
                    continue
                s, _, d = c.locate(w["pts"])
                if d.max() > 2 or np.ptp(s) < 3:
                    continue
                roof = c.s[c.support == "covered"]
                roof = roof[(roof > s.min() - 25) & (roof < s.max() + 25)]
                notes.append({"route": c.id, "tunnel": w["id"], "mapped": [round(float(s.min()), 1), round(float(s.max()), 1)],
                              "measured": [round(float(roof.min()), 1), round(float(roof.max()), 1)] if len(roof) else None})
        else:
            c.support = np.full(len(xy), "ground", object)
            c.rough = ground.copy()
            if c.bridges:
                on = shapely.contains_xy(decks["road"], *xy.T)
                mapped = np.zeros(len(xy), bool)
                for a, b, _ in c.bridges:
                    k = (c.s >= a) & (c.s <= b)
                    if on[k].mean() < 0.5:
                        c.gaps.append((a, b, "deck"))
                        continue
                    mapped |= k
                # (The surveyed deck reaches past the mapped one, to its abutments.)
                run = np.cumsum(np.r_[0, np.diff((on | mapped).astype(int)) != 0])
                c.support[(on | mapped) & np.isin(run, run[mapped])] = "deck"
    return notes


def way(evidence, count):
    """The best heights at `count` stations a metre apart. `evidence`: [(station, height,
    weight)]; weights over 1 are for what the way has to pass."""
    s = np.array([e[0] for e in evidence], int)
    h, w = (np.array([e[k] for e in evidence], float) for k in (1, 2))
    low = np.floor(h.min() / RISE) * RISE - 1
    grid = np.arange(low, h.max() + 1, RISE)
    gain = np.zeros((count, len(grid)))
    for k, z, v in zip(s, h, w):
        gain[k] = np.maximum(gain[k], v * np.exp(-((grid - z) / (CLOSE / 2)) ** 2))
    best, back = gain[0].copy(), np.zeros((count, len(grid)), int)
    moves = range(-STEEPEST, STEEPEST + 1)
    for k in range(1, count):
        options = np.full((len(moves), len(grid)), -np.inf)
        for n, m in enumerate(moves):
            a, b = max(m, 0), len(grid) + min(m, 0)
            options[n, a:b] = best[a - m:b - m] - 0.02 * m * m
        pick = options.argmax(0)
        best = options[pick, np.arange(len(grid))] + gain[k]
        back[k] = pick - STEEPEST
    out = np.zeros(count, int)
    out[-1] = best.argmax()
    for k in range(count - 1, 0, -1):
        out[k - 1] = out[k] - back[k, out[k]]
    z = grid[out]
    # (Straight where nothing lies on it: in steps of RISE it could be so in many ways.)
    held = np.unique(np.r_[0, s[np.abs(h - z[s]) < CLOSE], count - 1])
    return np.interp(np.arange(count), held, z[held])


def hidden(found, lidar, over):
    """Adds the stretches of streets and tramways that lie under a deck to their `gaps`. LiDAR
    has the deck's top there, the ground, or something between, and does not say which."""
    for c in found:
        if c.mode == "rail":
            continue
        xy = c.at(c.s)
        # (Beside its abutments LiDAR is already on its way down.)
        falls = (lidar.at(xy, lidar.range) > SMEARED) & (shapely.distance(over, shapely.points(xy)) < SLOT)
        under = (shapely.contains_xy(over, *xy.T) | falls) & (c.support != "deck")
        # (Nor does it in a slot between two decks.)
        cuts = np.flatnonzero(np.diff(np.r_[False, under, False].astype(int)))
        for a, b in zip(cuts[1:-1:2], cuts[2::2]):
            under[a:b] |= b - a < SLOT and (c.support[a:b] != "deck").all()
        for a, b, _ in c.gaps:
            under &= (c.s < a) | (c.s > b)
        cuts = np.flatnonzero(np.diff(np.r_[False, under, False].astype(int)))
        c.gaps += [(float(c.s[a]), float(c.s[b - 1]), "under") for a, b in zip(cuts[::2], cuts[1::2]) if b - a > 1]


def observe(found, data, lidar, areas):
    """The corridors with too little to go on, taken out of `found`. Heights for the corridors whose axis has none: from the surveyed edges of the surface
    they run on, at their own level, and from LiDAR where nothing is overhead."""
    blind = []
    over = shapely.union_all([g for (kind, level), gs in areas.by.items() if level > 0 and kind in ("bridge", "rail", "road") for g in gs]).buffer(1.5)
    shapely.prepare(over)
    some = [c for c in found if c.mode in ("road", "tram")]
    lift = {}
    rim = shapely.boundary(areas.union("carriageway", 1))
    for l, p in ((l, p) for l in data["lines"] for p in gentle(l["pts"], 0.3)):
        deck = l["level"] > 0
        if l["level"] < 0 or (l["kind"] not in ("transport edge", "building edge") if deck else l["kind"] != "transport edge" or l["sort"] not in ("1", "4")):
            continue
        line, q = shapely.LineString(p), measured(p, 2.0)
        if deck:
            # On a deck the lines are its parapets and edges alike: those on the
            # carriageway's own outline are the ones that say how high it is.
            q = q[shapely.distance(rim, shapely.points(q[:, :2])) < 0.3]
        # (A deck's two carriageways lie side by side, and its edges are the outer ones.)
        reach = MODES["road"]["sheet"] + (4 if deck else 0)
        near = [c for c in some if c.line.distance(line) < reach]
        if not len(q) or not near:
            continue
        where = [c.locate(q[:, :2]) for c in near]
        far = np.stack([np.where((c.support[np.clip(np.round(w[0] / c.line.length * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1)] == "deck") == deck, w[2], np.inf) + untold(c, w[0])
                        for c, w in zip(near, where)])
        for k, i in enumerate(far.argmin(0)):
            s, t, _ = (v[k] for v in where[i])
            if far[i, k] < reach and 0 < s < near[i].line.length:
                near[i].seen.append((float(s), float(t), float(q[k, 2]), 0.05, l["id"]))
                if deck:
                    lift.setdefault(id(near[i]), []).append((float(s), float(q[k, 2])))
    for c in some:
        up = (c.support == "deck") & ~(c.traced if c.traced is not None else np.zeros(len(c.s), bool))
        if id(c) in lift and up.any():
            # Decks lie side by side and over one another here: of all their edges, those
            # that lie on one way from end to end, as a street climbs.
            at = lambda s: np.clip(np.round(np.asarray(s) / c.line.length * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1)
            o = np.array(lift[id(c)])
            xy = c.at(c.s)
            told = np.zeros(len(c.s), bool) if c.blank is None else c.blank | c.traced
            firm = ~up & (told | ~shapely.contains_xy(over, *xy.T) & (lidar.at(xy, lidar.range) < SMEARED))
            z = way([(k, h, 1.0) for k, h in zip(at(o[:, 0]), o[:, 1])] + [(k, c.rough[k], 2.0) for k in np.flatnonzero(firm)], len(c.s))
            c.seen = [v for v in c.seen if not up[at(v[0])] or abs(v[2] - z[at(v[0])]) < SAME]
            lift[id(c)] = [v for v in lift[id(c)] if abs(v[1] - z[at(v[0])]) < SAME]
            if not lift[id(c)]:
                del lift[id(c)]
    for c in some:
        if c.gaps and c.traced is not None:
            on = c.on if c.on is not None else np.zeros(len(c.s), bool)
            c.seen = [o for o in c.seen if not c.traced[min(int(round(o[0] / c.line.length * (len(c.s) - 1))), len(c.s) - 1)]]
            # (To both sides alike: nothing here tells of a lean.)
            c.seen += [(float(c.s[k]), t, float(c.rough[k]), 0.1 if on[k] else 0.3, "traced") for k in np.flatnonzero(c.traced)[::2] for t in (-1.5, 1.5)]
    for c in some:
        c.traced = c.traced if c.traced is not None else np.zeros(len(c.s), bool)
        c.blank = c.blank if c.blank is not None else np.zeros(len(c.s), bool)
        # The top of a wall beside a street is filed as the street's edge too. In the open the
        # bare earth on the street's own axis tells: no street leans as much as that.
        s = np.array([o[0] for o in c.seen])
        if len(s):
            xy = c.at(s)
            k = np.clip(np.round(s / c.line.length * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1)
            open_ = ~shapely.contains_xy(over, *xy.T) & (c.support[k] == "ground") & ~c.traced[k] & ~c.blank[k]
            off = np.abs(np.array([o[2] for o in c.seen]) - lidar.at(xy)) - 0.12 * np.abs([o[1] for o in c.seen])
            # (Under a deck, the way between the street's known ends.)
            astray = np.abs(np.array([o[2] for o in c.seen]) - c.rough[k]) > SAME
            c.seen = [o for o, bad in zip(c.seen, open_ & (off > 0.4) | c.blank[k] & astray) if not bad]
        told = np.array([o[0] for o in c.seen])
        for k in np.flatnonzero(c.blank)[::2]:
            if not len(told) or np.abs(told - c.s[k]).min() > 4:
                c.seen.append((float(c.s[k]), 0.0, float(c.rough[k]), 0.3, "traced"))
        xy, up = c.at(c.s), c.support == "deck"
        free = ~shapely.contains_xy(over, *xy.T) & (lidar.at(xy, lidar.range) < 0.8) & (c.support == "ground") & ~c.traced & ~c.blank
        c.seen += [(float(s), 0.0, float(z), 0.1, "ipr_lidar") for s, z, ok in zip(c.s, lidar.at(xy), free) if ok][::2]
        few = min(4, 1 + c.line.length / 5)
        up = up & ~c.traced
        if c.unknown or len(c.seen) < few or up.any() and id(c) not in lift:
            blind.append(c)
        elif up.any():
            o = sorted(lift[id(c)])
            c.rough[up] = np.interp(c.s[up], [v[0] for v in o], [v[1] for v in o])
    for c in blind:
        found.remove(c)
    return blind


def told(blind, out):
    """What `observe` took out, for the reports: [(id, mode, metres, metres in `out`, why, x, y)].
    A blind road in `out` refuses its window; a blind track is left out without a word."""
    return [(c.id, c.mode, round(c.line.length, 1), round(c.line.intersection(out).length, 1), c.unknown or "too few heights on it",
             *(round(v, 1) for v in c.line.interpolate(0.5, normalized=True).coords[0][:2])) for c in blind]


def untold(c, s):
    """Infinity where a corridor's height is from trace.py, which has read the edges itself."""
    if c.traced is None:
        return 0.0
    k = np.clip(np.round(s / c.line.length * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1)
    return np.where(c.traced[k], np.inf, 0.0)


def cut(found, which):
    """Streets cut in two where a bridge or a tunnel begins, so that what is over them can be
    a surface of its own though they join it round a corner: (corridors, [(corridor, its
    station, corridor, its station)] that go on into each other)."""
    out, ties = [], []
    for i, c in enumerate(found):
        up = c.support != "ground" if i in which else np.zeros(1, bool)
        at = np.flatnonzero(np.diff(up.astype(int)))
        stops = [0.0]
        for s in (c.s[k] + 0.5 for k in at) if len(at) else ():
            if s - stops[-1] > 3 and c.line.length - s > 3:
                stops.append(float(s))
        if len(stops) == 1:
            c.part = "" if i not in which else "structure" if up.mean() > 0.5 else "ground"
            out.append(c)
            continue
        stops.append(c.line.length)
        for n, (a, b) in enumerate(zip(stops[:-1], stops[1:])):
            p = Corridor(f"{c.id}@{n}", c.mode, shapely.ops.substring(c.line, a, b), c.sources, c.tags, unknown=c.unknown)
            last = n == len(stops) - 2
            p.cuts = (*([0.0] if n else []), *([p.line.length] if not last else []))
            p.seen = [(o[0] - a, *o[1:]) for o in c.seen if a <= o[0] < b or last and o[0] == b]
            k = np.clip(np.round((p.s + a) / c.line.length * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1)
            p.on = c.on[k].copy() if c.on is not None else None
            p.rough, p.support, p.traced, p.blank = np.interp(p.s + a, c.s, c.rough), c.support[k].copy(), c.traced[k].copy(), c.blank[k].copy()
            for name in ("bridges", "gaps", "signs"):
                setattr(p, name, [(max(u - a, 0.0), min(v - a, b - a), w) for u, v, w in getattr(c, name) if v > a and u < b])
            p.part = "structure" if (p.support != "ground").mean() > 0.5 else "ground"
            if n:
                ties.append((len(out) - 1, out[-1].line.length, len(out), 0.0))
            out.append(p)
    return out, ties


def tangled(found, group, near, gaps=True):
    """The streets that are to be cut: those with a stretch only their ends tell of, those
    that pass over themselves, and those that pass over another of their own group."""
    out = set()
    for i, a in enumerate(found):
        if a.mode == "rail" or not a.line.intersects(near):
            continue
        if gaps and any(kind != "under" for *_, kind in a.gaps):
            out.add(i)
        if not (a.support != "ground").any():
            continue
        if not a.line.is_simple:
            out.add(i)
        for j, b in enumerate(found):
            if i != j and group[i] == group[j] and a.line.distance(b.line) < 3:
                s, _, d = b.locate(a.at(a.s))
                if (np.abs(a.rough - np.interp(s, b.s, b.rough))[d < 3] > APART).any():
                    out |= {i, j}
    return out


def measured(p, step):
    """Points along a surveyed line, `step` m apart, where its height is known: within
    VERTEX m of one of its own vertices. Between two vertices far apart the survey says
    nothing of the height: a straight chord over a crest is under the street."""
    line = shapely.LineString(p)
    at = shapely.line_locate_point(line, shapely.points(p[:, :2]))
    s = np.minimum(np.arange(0, line.length + 1, step), line.length)
    near = np.abs(s[:, None] - at[None]).min(1) <= VERTEX
    return shapely.get_coordinates(shapely.line_interpolate_point(line, s[near]), include_z=True)


def gentle(p, steepest):
    """The runs of a surveyed line that lie on the ground: a line that goes on up a wall or
    an abutment has vertices at its foot and its top, and nothing at all in between."""
    p = p[np.isfinite(p[:, 2])]
    if len(p) < 2:
        return []
    d = np.diff(p, axis=0)
    ok = np.abs(d[:, 2]) <= steepest * np.hypot(d[:, 0], d[:, 1]) + 0.05
    cut = np.flatnonzero(np.diff(np.r_[False, ok, False].astype(int)))
    return [p[a:b + 1] for a, b in zip(cut[::2], cut[1::2])]


def touching(found):
    """Where corridors run side by side on one level: [(corridor, its stations, corridor,
    its stations, distance apart)]."""
    touch = []
    for i, a in enumerate(found):
        for j in range(i + 1, len(found)):
            b = found[j]
            if (a.mode == "rail") != (b.mode == "rail"):
                continue
            wide = min(a.need["sheet"], b.need["sheet"])
            if a.line.distance(b.line) > wide:
                continue
            sa = a.s
            sb, _, d = b.locate(a.at(sa))
            near = (d < wide) & (sb > 0) & (sb < b.line.length)
            if not near.any():
                # (End to end, or one ending on the other.)
                near = d < 1.0
                if not near.any():
                    continue
            za, zb = a.rough[near], np.interp(sb[near], b.s, b.rough)
            level = np.abs(za - zb) < SAME
            if level.any():
                touch.append((i, sa[near][level], j, sb[near][level], d[near][level]))
    return touch
