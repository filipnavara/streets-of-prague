"""What the evidence says must be there, for oracle.check. Imports nothing from the solver:
only the decoded records and the finished triangles.

Each surveyed track and mapped way in the built area is ridden over the finished floor the
way a wheel would be: from the evidence's height at its start, on to whatever floor is
nearest the last. So a gap, a step, a swapped level or a route put on another's deck all
show, whatever heights the solver thought it had made.
"""
import collections
import re

import numpy as np
import shapely

from scipy import sparse
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

from . import by_photo
from . import verdict as VD
from .oracle import Expect, Mesh, Problem, Route, check
from .sources import NO_EDGE

STEP = 0.5
EDGE = 0.1    # m inside the output a route is judged from
HIDDEN = 1.2  # m: the most a floor may be from a height only the street's known ends give
# How far a walk below ground may be, by the way to the nearest known height: what its height may be wrong by, a
# metre of the way. (In the open what LiDAR does not see may be a bank or a wall, and the full HIDDEN stays.)
GRADE_DOUBT = 0.12   # a street or a path that may climb (no steeper than most of the city's do)
LEVEL_DOUBT = 0.01   # a floor mapped on one level below
STEPS_DOUBT = 0.15   # ... of its climb: a flight whose steps are counted (a step is 0.14 to 0.18 m)
FLIGHT_DOUBT = 0.4   # ... of its climb: one whose steps are not (as the solver has it)
CROSSED = 1.0  # m from where two ways cross that a fault of one of them is there
TRAM_LANE, SHUT = 2.0, {"no"}  # m from a tram's track that a street's middle is on it; and what a tag says where nobody may
MEETS = 2.0   # m along a way from where it meets another that a step in it is one between the two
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
ROOFED = 1.8         # m: a floor with another this far over it, or further, is under cover (a walk there, however low)
STEP_RISE, STAIR_SLOPE = 0.16, 0.5  # m a step; a flight's rise over its length where its steps are not counted
TREADS = (0.24, 0.6)  # m: how deep a step may be, landings shared out, for a count of steps to be believed
# The survey verdict as evidence (Terrain V3 step 5, part 2): on open level-0 ground the
# survey wins over LiDAR where an in-scope edge is attributed to the point by the area holding it.
ALONG = 1.5        # m along the street an edge may be from the point's cross-section
ACROSS_BOTH = 12.0  # m: the most two edges on either side may be apart, the point between them
ONE_SIDE = 2.0     # m: the farthest one edge alone speaks for the point (today's reach: a junction's mouth with no
                   # edge pair within reach keeps today's rule)
SPAN = 1.5        # m round a bridge's way (a deck the map has no area of) that is not open ground
WALK_REACH = 2.0   # m: the farthest a kerb speaks for a walk on the area it bounds
FLOOR_EDGES, FLOOR_REACH = ("2", "15"), 3.0  # sorts of a surveyed edge below the ground that are a floor's (a pavement's, a platform's), and m from a walk on that floor
DI_REACH = 10.0    # m along a tram's axis from its own in-scope DI vertex that it gives the height
OPEN_PICK = 2.0    # m: an edge this near an unattributed open point is still today's pick (reported)
VERTEX = 10.0      # m from one of its own vertices that a line's height is known: between two far apart its chord says nothing (as the solver's)
SLAB = 2.0  # m along a route: a cross-section the survey attributes speaks for the open points this near it
GAP = 4.0   # m along a route either way: between two cross-sections the survey attributes this near, the straight
            # line between them (a short gap in the edges; a longer one, or a junction's mouth, keeps today's rule)
# The edges that speak for a point must agree with each other, by the survey's own measure: across
# a carriageway its two edges within the verdict's LEAN (VD.LEAN[0] x their distance + VD.LEAN[1]),
# along a route two stations within its STEEP (VD.STEEP x the way + VD.SLACK). Where they do not,
# the point is two levels: nothing is attributed to it there (today's rule), and it is told.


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


def below(t):
    """Whether the map has a walk below the ground ("steps": a flight): in a tunnel, or on a floor
    below it as the build reads it (`storey`: a lower layer in the open is a walk under a bridge). (A passage
    through a house is on the ground, whatever tunnel there may be under the house.)"""
    under = t.get("highway") in WALKS and t.get("bridge", "no") == "no" and (t.get("tunnel", "no") not in ("no", "building_passage") or storey(t) < 0)
    return ("steps" if t["highway"] == "steps" else "flat") if under else None


def absent(t):
    """Whether a mapped walk is one the build draws nothing for: two storeys down or more (afoot.subways
    leaves it out). It is told once, with its metres (`judge`: "absent"; counted, but for `postponed`); it is not judged on
    whatever floor is there, however well that fits it, blames nothing that crosses it, and lends no other way
    its height. (But `reached`.)"""
    return t.get("highway") in WALKS and t.get("bridge", "no") == "no" and storey(t) <= -2


METRO = 12.0  # m: a platform below ground with no other railway's name on it is the metro's this near its track


def postponed(ways):
    """{way: "deep walk", "metro track" or "metro platform"} of the mapped ways that stay undrawn for now (owner,
    27 and 28 December): walks two storeys down or more, and the metro. They are listed with their metres as a
    class of their own, and are no faults. Everything else that is not drawn is one.

    THIS HAS TO LINE UP WITH THE PARALLEL WORK ON THE METRO STATIONS. When a station is built, its walks,
    tracks and platforms have to leave this list and be judged like any other, and its floors, entrances and
    clearances have to meet the solved ground and the underpasses. (`area.report` counts a walk of this list
    that the build has given a floor as a fault, so that it cannot stay here unseen.)

    A storey is what the map calls a level. A layer only says what is over what: a tunnel through a hill may be on layer
    -3 and open onto the street at both ends. The build draws none there either, and that stays a fault."""
    out, tracks = {}, [shapely.LineString(w["pts"][:, :2]) for w in ways if w["tags"].get("railway") == "subway" and len(w["pts"]) > 1]
    for w in ways:
        t = w["tags"]
        if len(w["pts"]) < 2:
            continue
        if t.get("railway") == "subway":
            out[w["id"]] = "metro track"
        elif absent(t):
            if storey({k: v for k, v in t.items() if k not in ("layer", "tunnel")}) <= -2:
                out[w["id"]] = "deep walk"
        elif t.get("highway") in (None, "platform") and "platform" in (t.get("railway"), t.get("public_transport")):
            others = any(t.get(k) == "yes" for k in ("train", "tram", "bus", "trolleybus", "light_rail"))
            under = t.get("tunnel", "no") != "no" or storey(t) < 0
            if t.get("subway") == "yes" or under and not others and any(shapely.LineString(w["pts"][:, :2]).distance(g) < METRO for g in tracks):
                out[w["id"]] = "metro platform"
    return out


def storey(t):
    """The lowest floor a walk is on, as the build reads it (afoot.levels): by its level, else by its layer
    if it is under something."""
    try:
        return min(float(k) for k in str(t["level"]).replace(",", ";").split(";"))
    except (KeyError, ValueError):
        pass
    n = int(float(t.get("layer", 0))) if re.fullmatch(r"-?[0-9.]+", str(t.get("layer", 0))) else 0
    if n < 0 and all(t.get(k, "no") == "no" for k in ("tunnel", "covered", "indoor")):
        n = 0  # (in the open, under a bridge)
    return min(n, -1) if t.get("tunnel") == "yes" or n < 0 else 0


def reached(data):
    """The walks two storeys down or more that a path in the open leads onto without a step: the map counts
    the floors from a street far above, and the ground itself may be their floor. They are not drawn
    either, and are told as `absent` all the same. But they lend the ways that join them that path's height, and
    `judge` says of each whether what is there fits it: where that changes, it is told anew."""
    at, todo, got = collections.defaultdict(list), [], set()
    for w in data["ways"]:
        t = w["tags"]
        if len(w["pts"]) < 2 or t.get("highway") not in WALKS - {"steps"} or t.get("bridge", "no") != "no":
            continue
        if absent(t):
            for p in {tuple(p) for p in np.round(w["pts"][:, :2], 1)}:
                at[p].append(w)
        elif floors(t) == (0, 0) and layer(t) == 0 and not any(t.get(k, "no") != "no" for k in ("tunnel", "covered", "indoor")):
            todo += [(tuple(np.round(w["pts"][k][:2], 1)), None) for k in (0, -1)]
    while todo:
        p, on = todo.pop()
        for w in at.get(p, ()):
            # (From one floor to another there is a lift, or a point that is only one in plan.)
            if w["id"] not in got and on in (None, floors(w["tags"])):
                got.add(w["id"])
                todo += [(tuple(q), floors(w["tags"])) for q in np.round(w["pts"][:, :2], 1)]
    return got


def counted(w):
    """How many steps a flight has, or None: not counted, or not believably (a tread outside TREADS: two
    flights counted as one; or a flight with long landings)."""
    n = w["tags"].get("step_count", "")
    return int(n) if n.isdigit() and int(n) and TREADS[0] <= shapely.LineString(w["pts"][:, :2]).length / int(n) <= TREADS[1] else None


def climb(w):
    """How much higher a flight's end is than its start, by its steps; None if not said."""
    t = w["tags"]
    if t["highway"] != "steps" or t.get("incline") not in ("up", "down") or "~" in w["id"]:
        return None
    # (A flight with few steps for its length has landings or a ramp, and climbs no more than they do, as a
    # guess; a count of too many steps says nothing.)
    n, slope = t.get("step_count", ""), shapely.LineString(w["pts"][:, :2]).length * STAIR_SLOPE
    up = counted(w) * STEP_RISE if counted(w) else min(slope, int(n) * STEP_RISE) if n.isdigit() and int(n) else slope
    return up if t["incline"] == "up" else -up


def beside_track(data, aside=frozenset()):
    """{id: (outline, the surveyed rail heights along it)} of the railway's platforms. (`aside`:
    the axis vertices the survey verdict sets aside, (id, x, y): never evidence.)"""
    out = {}
    rails = [r["pts"][np.isfinite(r["pts"][:, 2]) & kept_of(r, aside)] for r in data["rails"] if r["mode"] == "rail"]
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


def kept_of(r, aside):
    """Which of an axis's vertices the survey verdict does not set aside. (A run of an axis cut
    by the window, "id~n", is judged as its axis.)"""
    if not aside:
        return np.ones(len(r["pts"]), bool)
    return np.array([(r["id"].split("~")[0], round(float(x), 3), round(float(y), 3)) not in aside for x, y in r["pts"][:, :2]], bool)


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
    """Surveyed street heights on decks (level 1): every transport edge's flat points."""
    out = [np.empty((0, 3))] + [flat(l["pts"]) for l in data["lines"] if l["level"] == 1 and l["kind"] == "transport edge"]
    return np.vstack(out)


def verdict_of(data):
    """The survey verdict (terrain3/verdict.py) the records carry, or, for records that carry
    none (a test's), the verdict of the records themselves, in the same form."""
    if data.get("verdict") is not None:
        return data["verdict"]
    v = VD.judge(data)
    mode = {r["id"]: r["mode"] for r in data["rails"]}
    return {"lines": v["lines"], "points": [(rid, mode[rid], *p) for rid, ps in sorted(v["rails"].items()) for p in ps], "missing": []}


def _flat_mask(p):
    """`flat` as a mask over a line's vertices."""
    f = np.isfinite(p[:, 2])
    out = np.zeros(len(p), bool)
    idx = np.flatnonzero(f)
    if len(idx) < 2:
        return out
    q = p[idx]
    ok = np.abs(np.diff(q[:, 2])) < 0.05 + 0.25 * np.hypot(*np.diff(q[:, :2], axis=0).T)
    out[idx] = np.r_[ok, False] | np.r_[False, ok]
    return out


def surveyed(data, verdict):
    """The level-0 carriageway edges (sorts 1, 4) as evidence, by the survey verdict:
    {"pts": every point that is evidence (in stretches every SPACING m within VERTEX of one of
    the line's own vertices, covered stretches by their flat vertices, as before), "in": whether
    each is in scope, "on": [(point, area id)] of the in-scope points on a level-0 road or tram
    area's outline (V6), "vertices": the lines' flat vertices in stretches in scope or covered,
    what today's pick reads (as before, its six nearest)}. Aside stretches give nothing: they are
    never evidence. A line the product lacks is used as before (its flat vertices) and is not
    in scope."""
    pts, ins, on, vtx = [np.empty((0, 3))], [np.empty(0, bool)], [], [np.empty((0, 3))]
    n = 0
    for l in data["lines"]:
        if not (l["level"] == 0 and l["kind"] == "transport edge" and l["sort"] in VD.CARRIAGEWAY):
            continue
        p = l["pts"]
        e = verdict["lines"].get(l["id"]) if len(p) > 1 else None
        if e is None:
            q = flat(p)
            pts.append(q), ins.append(np.zeros(len(q), bool)), vtx.append(q)
            n += len(q)
            continue
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
        f = np.isfinite(p[:, 2])
        level = _flat_mask(p)
        # (Today's pick reads the line's own flat vertices, as before, but only those of its
        # stretches in scope or covered: never a set-aside one.)
        keep = np.zeros(len(p), bool)
        for s0, s1, c in e["st"]:
            if c <= VD.COVERED:
                keep |= (s >= s0 - 1e-3) & (s <= s1 + 1e-3)
        vtx.append(p[level & keep])
        for s0, s1, c in e["st"]:
            if c == VD.IN and f.sum() >= 2:
                # (And the ends of each stretch on an area's outline: a short one between two
                # of the points would speak for nothing. One that only touches it, no length
                # along it, is not on it.)
                ends = [x for a0, a1, _ in e.get("on", []) if a1 > a0 for x in (a0, a1) if s0 <= x <= s1]
                st = np.unique(np.round(np.r_[np.arange(s0, s1, VD.SPACING), s1, ends], 3))
                st = st[np.abs(st[:, None] - s[f][None, :]).min(1) <= VERTEX]
                q = np.column_stack([np.interp(st, s, p[:, 0]), np.interp(st, s, p[:, 1]), np.interp(st, s[f], p[f, 2])])
                for a0, a1, aid in e.get("on", []):
                    k = np.flatnonzero((st >= a0 - 1e-3) & (st <= a1 + 1e-3)) if a1 > a0 else []
                    on += [(n + int(x), aid) for x in k]
                pts.append(q), ins.append(np.ones(len(q), bool))
                n += len(q)
            elif c == VD.COVERED:
                k = np.flatnonzero(level & (s >= s0 - 1e-3) & (s <= s1 + 1e-3))
                pts.append(p[k]), ins.append(np.zeros(len(k), bool))
                n += len(k)
    pts, ins = np.vstack(pts), np.concatenate(ins)
    return {"pts": pts, "in": ins, "on": on, "vertices": np.vstack(vtx)}


def V_NAME(a):
    """An area's name as the survey verdict's V6 pairing gives it."""
    return a.get("id") or "@{:.1f},{:.1f}".format(*a["rings"][0][0][:2])


class Once:
    """Values made at their first use and kept, by key: what `evidence` would otherwise make
    again for every route (the union of the tram tunnels, and per layer the streets above it)."""

    def __init__(self):
        self.made = {}

    def __call__(self, key, make):
        if key not in self.made:
            self.made[key] = make()
        return self.made[key]


class Across:
    """Attribution by the survey's areas (rules 2 and 4 of step 5's checker): an in-scope
    carriageway edge speaks for a point only if it lies on the outline of the level-0 area that
    holds the point, and the way from the point to it stays inside that area."""

    def __init__(self, data, scope):
        self.areas = [a for a in data["areas"] if a["level"] == 0 and a["kind"] in ("road", "tram", "pavement")]
        self.kind = np.array([a["kind"] for a in self.areas], object)
        polys = [shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:])) for a in self.areas]
        self.tree = shapely.STRtree(polys) if polys else None
        self.room = np.array([g.buffer(VD.ON_RIM) for g in polys], object)
        shapely.prepare(self.room)
        name = {V_NAME(a): k for k, a in enumerate(self.areas)}
        pts, ins = scope["pts"], scope["in"]
        pairs = [(i, name[aid]) for i, aid in scope["on"] if aid in name]
        # (A pavement's outline is found here: V6 pairs road and tram areas only.)
        live = np.flatnonzero(ins)
        paved = [k for k, a in enumerate(self.areas) if a["kind"] == "pavement"]
        if paved and len(live):
            rims = shapely.STRtree([polys[k].boundary for k in paved])
            i, j = rims.query(shapely.points(pts[live, :2]), predicate="dwithin", distance=VD.ON_RIM)
            pairs += [(int(live[a]), paved[b]) for a, b in zip(i, j)]
        pairs = sorted(set(pairs))
        self.on_of = collections.defaultdict(set)
        for i, a in pairs:
            self.on_of[i].add(a)
        self.p = pts[[i for i, _ in pairs]] if pairs else np.empty((0, 3))
        self.a = np.array([a for _, a in pairs], int)
        self.near = cKDTree(self.p[:, :2]) if len(self.p) else None

    def _within(self, p, kinds):
        """[(point, area)] of each point inside a level-0 area of `kinds`."""
        if self.tree is None or not len(p):
            return np.empty(0, int), np.empty(0, int)
        i, a = self.tree.query(shapely.points(p), predicate="within")
        k = np.isin(self.kind[a], list(kinds))
        return i[k], a[k]

    def _pairs(self, p, kinds, reach):
        """(point, edge point) candidates: the edge on the outline of an area of `kinds` that
        holds the point, within `reach`, the way to it inside that area."""
        if self.near is None or not len(p):
            return np.empty(0, int), np.empty(0, int)
        pi, pa = self._within(p, kinds)
        if not len(pi):
            return np.empty(0, int), np.empty(0, int)
        holds = set((pi.astype(np.int64) * len(self.areas) + pa).tolist())
        sub = np.unique(pi)
        near = self.near.query_ball_point(p[sub, :2], reach)
        I = np.concatenate([np.full(len(j), i) for i, j in zip(sub, near)]) if len(sub) else np.empty(0, int)
        J = np.concatenate([np.asarray(j, int) for j in near]) if len(sub) else np.empty(0, int)
        if not len(I):
            return I, J
        keep = np.isin(I.astype(np.int64) * len(self.areas) + self.a[J], np.fromiter(holds, np.int64))
        I, J = I[keep], J[keep]
        if len(I):
            seg = shapely.linestrings(np.stack([p[I, :2], self.p[J, :2]], 1))
            keep = shapely.covers(self.room[self.a[J]], seg)  # (the prepared side first: the same answer, at prepared speed)
            I, J = I[keep], J[keep]
        return I, J

    def foreign(self, p, tree):
        """Whether the in-scope edge nearest each point (within OPEN_PICK, in `tree` over the
        scope's points) lies only on the outline of other areas than the ones that hold the
        point: across a wall or a kerb into another area, it does not speak for it."""
        out = np.zeros(len(p), bool)
        if tree is None or not len(p):
            return out
        d, j = tree.query(p, distance_upper_bound=OPEN_PICK)
        pi, pa = self._within(p, ("road", "tram", "pavement"))
        held = collections.defaultdict(set)
        for i, a in zip(pi, pa):
            held[int(i)].add(int(a))
        for i in np.flatnonzero(np.isfinite(d)):
            on = self.on_of.get(int(j[i]))
            out[i] = bool(on) and bool(held[i]) and not (on & held[i])
        return out

    def road(self, p, t):
        """Rule 2, for points of a street or tram with directions t: (height, whether known,
        whether its edges disagree). The edges within ALONG of the point's cross-section: both
        sides, ACROSS_BOTH apart or less, the straight line between them if they agree (within
        LEAN of their distance); else the nearer side's alone if ONE_SIDE or nearer, if every
        edge within ONE_SIDE of the point agrees with it. Edges that disagree speak for nothing:
        the point is two levels (no fallback to one side)."""
        z, ok, two = np.full(len(p), np.nan), np.zeros(len(p), bool), np.zeros(len(p), bool)
        I, J = self._pairs(p, ("road", "tram"), np.hypot(ACROSS_BOTH, ALONG))
        if not len(I):
            return z, ok, two
        d = self.p[J, :2] - p[I, :2]
        along = (d * t[I]).sum(1)
        lat = t[I, 0] * d[:, 1] - t[I, 1] * d[:, 0]
        k = np.abs(along) <= ALONG
        I, J, lat = I[k], J[k], lat[k]
        close = collections.defaultdict(list)  # (every edge within ONE_SIDE: they must agree)
        for i, j, w in zip(I, J, lat):
            if abs(w) <= ONE_SIDE:
                close[int(i)].append((float(w), float(self.p[j, 2])))
        side = {}
        for name, sel in (("left", lat > 0), ("right", lat <= 0)):
            i, j, w = I[sel], J[sel], np.abs(lat[sel])
            o = np.lexsort((w, i))
            o = o[np.r_[True, i[o][1:] != i[o][:-1]]] if len(o) else o
            side[name] = (i[o], self.p[j[o], 2], w[o])
        L = {i: (h, w) for i, h, w in zip(*side["left"])}
        R = {i: (h, w) for i, h, w in zip(*side["right"])}
        for i in set(L) | set(R):
            a, b = L.get(i), R.get(i)
            if a and b and a[1] + b[1] <= ACROSS_BOTH:
                if abs(a[0] - b[0]) <= VD.LEAN[0] * (a[1] + b[1]) + VD.LEAN[1]:
                    z[i], ok[i] = (a[0] * b[1] + b[0] * a[1]) / max(a[1] + b[1], 1e-9), True
                else:
                    two[i] = True
            else:
                c = min([x for x in (a, b) if x], key=lambda x: x[1])
                if c[1] <= ONE_SIDE:
                    w = np.array([x for x, _ in close[i]])
                    h = np.array([y for _, y in close[i]])
                    if (np.abs(h[:, None] - h[None, :]) <= VD.LEAN[0] * np.abs(w[:, None] - w[None, :]) + VD.LEAN[1]).all():
                        z[i], ok[i] = c[0], True
                    else:
                        two[i] = True
        return z, ok, two

    def walk(self, p):
        """Rule 4, for points of a walk: the nearest in-scope edge within WALK_REACH on the
        outline of the level-0 road or pavement area that holds the point, if every such edge
        within WALK_REACH agrees with it (within LEAN of the way between them); otherwise the
        point is two levels and nothing is attributed. (height, known, two levels)"""
        z, ok, two = np.full(len(p), np.nan), np.zeros(len(p), bool), np.zeros(len(p), bool)
        I, J = self._pairs(p, ("road", "pavement"), WALK_REACH)
        if not len(I):
            return z, ok, two
        w = np.hypot(*(self.p[J, :2] - p[I, :2]).T)
        o = np.lexsort((w, I))
        first = o[np.r_[True, I[o][1:] != I[o][:-1]]]
        z[I[first]], ok[I[first]] = self.p[J[first], 2], True
        nearest = dict(zip(I[first].tolist(), J[first].tolist()))
        for i, j in zip(I, J):
            n = nearest[int(i)]
            if abs(self.p[j, 2] - self.p[n, 2]) > VD.LEAN[0] * float(np.hypot(*(self.p[j, :2] - self.p[n, :2]))) + VD.LEAN[1]:
                two[i] = True
        z[two], ok[two] = np.nan, False
        return z, ok, two


def own_di(r, notin):
    """Rule 6: a tram's own in-scope DI heights, as a function of the station along its axis:
    the axis's vertices with heights that the verdict leaves in, between them along the axis,
    within DI_REACH of one. (stations, heights) or None."""
    p = r["pts"]
    f = np.isfinite(p[:, 2]) & kept_of(r, notin)
    if f.sum() < 1 or len(p) < 2:
        return None
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
    return s[f], p[f, 2]


def evidence(data, out):
    """[(id, mode, line, height at a point, layer)]"""
    verdict = verdict_of(data)
    scope = surveyed(data, verdict)
    survey = {0: scope["vertices"], 1: heights(data)}
    every = cKDTree(scope["pts"][:, :2]) if len(scope["pts"]) else None
    across = Across(data, scope)
    inscope = cKDTree(scope["pts"][scope["in"], :2]) if scope["in"].any() else None
    # (Where the survey verdict covers a level-0 line, on or under a structure, in a building or
    # under cover, the rule is as before: the survey does not win there.)
    shut = VD.mask(data)
    aside = {(p[0], round(float(p[3]), 3), round(float(p[4]), 3)) for p in verdict["points"] if p[6] > VD.COVERED}
    notin = {(p[0], round(float(p[3]), 3), round(float(p[4]), 3)) for p in verdict["points"] if p[6] != VD.IN}
    lidar = data["lidar"]

    def seen(xy, reach=0, most=np.max):
        """The highest LiDAR ground within `reach` cells."""
        i, j = np.round(xy[:, 1] - lidar["y0"]).astype(int), np.round(xy[:, 0] - lidar["x0"]).astype(int)
        z = lidar["z"]
        return most([z[np.clip(i + a, 0, z.shape[0] - 1), np.clip(j + b, 0, z.shape[1] - 1)] for a in range(-reach, reach + 1) for b in range(-reach, reach + 1)], axis=0)
    # (A deck's edge recorded at the ground's level is set aside by the survey verdict, from the
    # records: LiDAR does not decide it.)
    rail = np.vstack([np.empty((0, 3))] + [r["pts"][np.isfinite(r["pts"][:, 2]) & kept_of(r, aside)] for r in data["rails"] if r["mode"] == "rail"])
    area = lambda kind, level: shapely.union_all([shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:])) for a in data["areas"] if a["kind"] == kind and a["level"] == level])
    paved = area("road", 1).boundary

    def of_rail(r):
        """Between the track's own vertices, but for any the survey verdict sets aside (V7) or
        its neighbours outvote."""
        own = r["pts"][np.isfinite(r["pts"][:, 2]) & kept_of(r, aside)]
        if len(own) < 2:
            # (A track the survey has no heights on: nothing says how high it is. The build
            # refuses it on its own, blind: owner, 23 December.)
            return lambda p: (np.nan, 0.0)
        line = shapely.LineString(own[:, :2])
        keep = []
        for k, p in enumerate(own):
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
    level_ = reached(data)
    streets = [w for w in data["ways"] if len(w["pts"]) > 1 and (w["tags"].get("highway") in ROADS or w["tags"].get("highway") in WALKS) and (w["id"] in level_ or not absent(w["tags"]))]
    spans = shapely.union_all([shapely.LineString(w["pts"][:, :2]) for w in streets if w["tags"].get("bridge") not in (None, "no")])
    trams = [shapely.LineString(w["pts"][:, :2]) for w in data["ways"] if w["tags"].get("railway") == "tram" and w["tags"].get("tunnel") == "yes" and len(w["pts"]) > 1]
    bridged = {tuple(np.round(w["pts"][k][:2], 1)) for w in streets if w["tags"]["highway"] in ROADS and layer(w["tags"]) > 0 for k in (0, -1)}

    beside = beside_track(data, aside)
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
    # (A flight that joins a floor below, whatever floors are said of it, comes up through an opening:
    # LiDAR has what is round it, and at its foot the roof.)
    lower = {tuple(p) for w in streets if w["tags"]["highway"] in WALKS and below(w["tags"]) for p in np.round(w["pts"][:, :2], 1)}
    landings |= {id(w["tags"]) for w in streets if w["tags"]["highway"] == "steps" and any(tuple(np.round(w["pts"][k][:2], 1)) in lower for k in (0, -1))}

    def unseen(tags):
        """Whether LiDAR is not read on a way: it is below something, and LiDAR has what is over it."""
        return tags.get("tunnel", "no") != "no" or layer(tags) < 0 or str(tags.get("level", "")).startswith("-") or id(tags) in landings or below(tags) is not None

    trams_di = {r["id"]: own_di(r, notin) for r in data["rails"] if r["mode"] == "tram"}

    once = Once()  # (the unions of the lists above `known` reads: "tunnels", and ("above", layer))

    def known(tags, mode, p, touches, rid=None, t=None, s=None):
        """(height, whether it is this street's, surveyed ground edges, how near they are, how
        the height is known: HOW_* at each point)"""
        low, off = by_edges(near0, survey[0], p, True)
        bare = seen(p)
        level = layer(tags)
        q = shapely.points(p)
        if mode == "tram":
            inside = shapely.distance(once("tunnels", lambda: shapely.union_all(trams)), q) < 2.5 if trams else np.zeros(len(p), bool)
        else:
            inside = np.full(len(p), unseen(tags))
        # A floor below: a surveyed edge of a pavement on that floor beside the walk is as high as it is.
        deep, deepz = np.zeros(len(p), bool), np.zeros(len(p))
        if mode == "way" and tags.get("highway") in WALKS and tags["highway"] != "steps" and "level" in tags and floors(tags)[0] == floors(tags)[1] < 0 and not absent(tags):
            q_ = once(("floor", floors(tags)[0]), lambda: np.vstack([np.empty((0, 3)), *(l["pts"][np.isfinite(l["pts"][:, 2])] for l in data["lines"] if l["level"] == floors(tags)[0] and l["kind"] == "transport edge" and str(l.get("sort")) in FLOOR_EDGES)]))
            if len(q_):
                d_, k_ = cKDTree(q_[:, :2]).query(p)
                deep, deepz = d_ <= FLOOR_REACH, q_[k_, 2]
        high, side = by_edges(near1, deck_edges, p, False)
        if near1 is not None:
            # (Where decks lie over one another, their edges do not say whose they are.)
            z = deck_edges[near1.query(p, k=min(6, len(deck_edges)))[1].reshape(len(p), -1), 2]
            mixed = np.ptp(z, 1) > 1
            side = np.where(mixed, np.inf, side)
            # (But the topmost street's are the topmost.)
            above = once(("above", level), lambda: shapely.union_all([g for g, w in ((shapely.LineString(w["pts"][:, :2]), w) for w in streets) if layer(w["tags"]) > level]))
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
        how = np.zeros(len(p), np.int8)
        if level > 0:
            ok = (shapely.distance(deck, q) < 1.5) & (side < 12)
            return high, ok, low, np.full(len(p), np.inf), how, high, ok, np.ones(len(p), bool)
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
        # On open level-0 ground the survey wins where the area holding the point attributes an
        # in-scope edge to it (rules 2 and 4), whatever LiDAR's offset or steadiness there. A
        # tram first by its own in-scope DI heights (rule 6).
        before, z0 = sure.copy(), z.copy()
        # (Nor within SPAN of a bridge's way, past its ends too: the mask's band of a bridge stops
        # square at them, and a street that meets a bridge there is on its abutment.)
        ground = ~inside & open_ & ~shapely.contains_xy(shut, *p.T) & (spans.is_empty | (shapely.distance(spans, q) >= SPAN))
        if t is not None and ground.any():
            g = np.flatnonzero(ground)
            if mode == "tram" or tags.get("highway") in ROADS:
                za, ka, two = across.road(p[g], t[g])
            elif tags.get("highway") in WALKS:
                za, ka, two = across.walk(p[g])
            else:
                za, ka, two = np.full(len(g), np.nan), np.zeros(len(g), bool), np.zeros(len(g), bool)
            z[g[ka]], sure[g[ka]], how[g[ka]] = za[ka], True, HOW_SURVEY
            if inscope is not None:
                d, _ = inscope.query(p[g[~ka]], distance_upper_bound=OPEN_PICK)
                how[g[~ka][np.isfinite(d)]] = HOW_PICK
            # (Today's pick, but never of an edge that is another area's only.)
            off_ = g[~ka][across.foreign(p[g[~ka]], every)]
            z[off_], how[off_] = bare[off_], 0
            # (Where the edges that would speak disagree: two levels, today's rule, told.)
            how[g[two]] = HOW_DOUBT
        di = trams_di.get(rid) if mode == "tram" else None
        if di is not None and s is not None:
            near = (np.min(np.abs(s[:, None] - di[0][None, :]), 1) <= DI_REACH) & ground
            z[near], sure[near], how[near] = np.interp(s[near], *di), True, HOW_DI
        if touches:
            # On the deck from the abutment on, which is before the map's bridge begins.
            up = (shapely.distance(deck, q) < 3) & (side < 12)
            z, sure = np.where(up, high, z), np.where(up, before, sure) | up & (shapely.distance(deck, q) < 0.5)
            z0, before = np.where(up, high, z0), before | up & (shapely.distance(deck, q) < 0.5)
            how[up] = 0
        stand = on_platform(p) if mode == "way" and tags.get("highway") in WALKS else np.full(len(p), np.nan)
        up = np.isfinite(stand) & ~inside
        how[up] = 0
        z, z0, sure, before = np.where(deep, deepz, z), np.where(deep, deepz, z0), sure | deep, before | deep
        # (And what is known without the survey's attribution, for the heights between known
        # ends on or under a structure: there they are as before, `through`.)
        return np.where(up, stand, z), sure | up, low, np.where(inside | up, np.inf, off), how, np.where(up, stand, z0), before | up, ~ground

    def through():
        """Every street's heights along it: what is known, and between that evenly along the
        network. {id: (line, stations, heights, how far a floor may be from them)}"""
        area_ = out.buffer(150)
        lines = [(w["id"], w["tags"], "way", w["pts"][:, :2]) for w in streets] + [(r["id"], {}, "tram", r["pts"][:, :2]) for r in data["rails"] if r["mode"] == "tram"]
        lines = [l for l in lines if shapely.LineString(l[3]).intersects(area_)]
        node, sure, height, links, kept, tips, tips_of, at_point = {}, [], [], [], [], [], {}, {}
        sure0, height0, buried = [], [], set()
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
            fw = shapely.get_coordinates(shapely.line_interpolate_point(g, np.minimum(s + 0.5, g.length)))
            bw = shapely.get_coordinates(shapely.line_interpolate_point(g, np.maximum(s - 0.5, 0)))
            t = fw - bw
            t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]
            found = known(tags, mode, p, touches, rid, t, s)
            # A point on open ground that only LiDAR speaks for, with attributed cross-sections
            # of its own route within GAP along on both sides: the survey there wins, the straight
            # line between the nearest on each side; with one within SLAB only, that one.
            z_, ok_, how_, under_ = found[0], found[1], found[4], found[7]
            got = np.flatnonzero(how_ == HOW_SURVEY)
            doubt = s[how_ == HOW_DOUBT]
            if len(got):
                for i in np.flatnonzero(ok_ & (how_ == 0) & ~under_):
                    lo, hi = got[s[got] <= s[i]], got[s[got] >= s[i]]
                    lo = lo[-1] if len(lo) and s[i] - s[lo[-1]] <= GAP else None
                    hi = hi[0] if len(hi) and s[hi[0]] - s[i] <= GAP else None
                    # (Never across a station of two levels, nor between two that disagree.)
                    if lo is not None and ((doubt > s[lo]) & (doubt < s[i])).any():
                        lo = None
                    if hi is not None and ((doubt > s[i]) & (doubt < s[hi])).any():
                        hi = None
                    if lo is not None and hi is not None and abs(z_[hi] - z_[lo]) > VD.STEEP * (s[hi] - s[lo]) + VD.SLACK:
                        how_[i] = HOW_DOUBT
                        continue
                    if lo is not None and hi is not None and s[hi] > s[lo]:
                        z_[i] = np.interp(s[i], [s[lo], s[hi]], [z_[lo], z_[hi]])
                    elif lo is not None and hi is not None:
                        z_[i] = z_[lo]
                    elif lo is not None and s[i] - s[lo] > SLAB or hi is not None and s[hi] - s[i] > SLAB:
                        continue
                    elif lo is not None or hi is not None:
                        z_[i] = z_[lo if lo is not None else hi]
                    else:
                        continue
                    how_[i] = HOW_SURVEY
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
                    sure.append(False), height.append(0.0), sure0.append(False), height0.append(0.0)
                n = node[key]
                if found[1][k] and not sure[n]:
                    sure[n], height[n] = True, float(found[0][k])
                if found[6][k] and not sure0[n]:
                    sure0[n], height0[n] = True, float(found[5][k])
                ids.append(n)
            # (Stairs climb by their steps, and a floor mapped on one level is level: only
            # what is left over is shared out along the way.)
            up = climb({"id": rid, "tags": tags, "pts": pts}) if mode == "way" else None
            # (One whose steps are not counted gives way before one whose are.)
            told_ = mode == "way" and counted({"tags": tags, "pts": pts})
            stiff = (0.1 if told_ else 0.5) if up is not None else 0.05 if mode == "way" and tags.get("highway") in WALKS and "level" in tags and floors(tags)[0] == floors(tags)[1] < 0 else 1.0
            steps_ = mode == "way" and tags.get("highway") == "steps"
            doubt = (STEPS_DOUBT if told_ else FLIGHT_DOUBT) * abs(up) / g.length if up is not None else STAIR_SLOPE if steps_ else LEVEL_DOUBT if stiff == 0.05 else GRADE_DOUBT
            links += [(a, b, max(d * stiff, 0.02), (up or 0.0) * d / g.length, d * doubt) for a, b, d in zip(ids[:-1], ids[1:], np.diff(s)) if a != b]
            if mode == "tram":
                tips += [(ids[0], p[0]), (ids[-1], p[-1])]
            if mode == "way" and tags.get("highway") in WALKS and unseen(tags):
                buried.add(rid)
            kept.append((rid, g, s, np.array(ids), found))
        for point, ends in tips_of.items():
            links += [(node[a], node[b], 0.05, 0.0, 0.0) for a in ends for b in at_point[point] if a != b and not apart(a, b)]
        for keys in at_point.values():
            links += [(node[a], node[b], 0.05, 0.0, 0.0) for a in keys for b in keys if a[3] == b[3] and a[-1] is None and b[-1] is not None]
        for i, (a, p) in enumerate(tips):
            links += [(a, b, 0.5, 0.0, 0.0) for b, q in tips[i + 1:] if a != b and np.hypot(*(p - q)) < 0.7]
        # Which ways meet on one floor, and where: each at a point of the map, at the same node or at
        # one's end (as the heights are joined).
        users = collections.defaultdict(set)
        for (rid, _, mode, _), (_, g, s, ids, _) in zip(lines, kept):
            for n in ids.tolist() if mode == "way" else ():
                users[n].add(rid)
        for point, keys in at_point.items():
            ends = tips_of.get(point, ())
            for a in keys if point[0] == "way" else ():
                for b in keys:
                    if a == b or not apart(a, b) and (a in ends or b in ends):
                        for rid in users[node[a]]:
                            meets[rid] |= {(point[1:], o) for o in users[node[b]] if o != rid}
        n = len(node)
        if not n:
            return {}
        a, b, d, up, loose = (np.array(v) for v in zip(*links))
        net = sparse.coo_matrix((np.r_[1 / d, 1 / d], (np.r_[a, b], np.r_[b, a])), (n, n)).tocsr()
        parts = connected_components(net, False)[1]
        lap = sparse.diags(np.asarray(net.sum(1)).ravel()) - net
        pull = np.zeros(n)
        np.add.at(pull, b, up / d), np.add.at(pull, a, -up / d)

        def between(sure, height):
            sure, height = np.array(sure, bool), np.array(height)
            told = np.isin(parts, np.unique(parts[sure]))
            free = told & ~sure
            if free.any():
                height[free] = spsolve(lap[free][:, free].tocsc(), pull[free] - lap[free][:, sure] @ height[sure])
            height[~told] = np.nan
            return height
        # (How far each is from what is known, by what the way there may be wrong by.)
        known_ = np.flatnonzero(sure)
        doubt = dijkstra(sparse.coo_matrix((np.maximum(np.r_[loose, loose], 1e-9), (np.r_[a, b], np.r_[b, a])), (n, n)).tocsr(), False, known_, min_only=True) if len(known_) else np.full(n, np.inf)
        height = between(sure, height)
        # On or under a structure, in a building or under cover, the heights between known ends
        # lean on what was known before the survey's attribution (rules 2, 4 and 6 of step 5's
        # checker reach open ground only): the evidence there is as it was.
        height0 = between(sure0, height0)
        result = {}
        for rid, g, s, ids, (z, ok, low, off, how, _, _, under) in kept:
            h = np.where(ok, z, np.where(under & np.isfinite(height0[ids]), height0[ids], height[ids]))
            # (A surveyed edge beside a hidden street, at the height it must have there.)
            own = ~ok & (off <= 2) & (np.abs(low - h) < 1.0)
            result[rid] = (g, s, np.where(own, low, h), np.where(ok | own, 0.0, np.minimum(doubt[ids], HIDDEN) if rid in buried else HIDDEN), how)
        hid.update(buried)
        return result
    hid = set()   # the walks LiDAR is not read on: their heights are what their ends say
    meets = collections.defaultdict(set)  # {way: {(point, another way that meets it there on its floor)}}
    along = through()

    def of_way(rid):
        g, s, h, slack, how = along[rid]
        def z(p):
            at = g.project(shapely.Point(p))
            return float(np.interp(at, s, h)), float(slack[np.abs(s - at).argmin()])
        z.how = lambda p: int(how[np.abs(s - g.project(shapely.Point(p))).argmin()])
        z.meets, z.buried = sorted(meets[rid]), rid in hid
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
            add(r["id"], "rail", r["pts"], of_rail(r), None)
        elif r["id"] in along:
            add(r["id"], r["mode"], r["pts"], of_way(r["id"]), None)
    # (The outer edge of a platform's outline is the train's, if the map has it too near.)
    trains = shapely.union_all([g.intersection(shapely.union_all([shapely.LineString(r["pts"][:, :2]).buffer(WAIST[1] + 0.4) for r in data["rails"] if r["mode"] == "rail" and shapely.LineString(r["pts"][:, :2]).distance(g) < 3])) for g, _ in beside.values()])
    for w in data["ways"]:
        kind = w["tags"].get("highway")
        if len(w["pts"]) > 1 and (kind in ROADS or kind in WALKS) and (w["id"] in level_ or not absent(w["tags"])):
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
HOW_SURVEY, HOW_DI, HOW_PICK, HOW_DOUBT = 1, 2, 3, 4   # attributed in-scope survey; a tram's own DI; open ground where today's pick is left (an edge within OPEN_PICK); open ground where the edges that would speak disagree (two levels: today's rule)


def ride(mesh, line, z_at, over, reach, parts=True, below=None):
    """A route's points on the floor, [problem], and how far it lies from the evidence. `below`: the map has
    the way under something ("steps": a flight, which may come out of there): where there is a floor with
    another over it by ROOFED or more, it is on that one, not on the one LiDAR sees."""
    p = points(line)
    out, problems, last, away, hidden = [], [], None, [], 0
    under = mesh.heights_many(p)  # (`oracle.Mesh.heights` at each point, in one batch)
    for xy, at_xy in zip(p, under):
        want, slack = z_at(xy)
        want -= over
        hidden += slack > 0
        if not np.isfinite(want):
            problems.append(("evidence", xy, 0.0, UNTOLD))
            return np.column_stack([p, np.zeros(len(p))]), problems, away, hidden
        found = [h for h, k in at_xy if not mesh.under[k]]
        if not found:
            problems.append(("support", xy, want, "no floor at all"))
            out.append((*xy, want if last is None else last))
            continue
        if below:
            roofed = [h for h in found if h < at_xy[0][0] - ROOFED]
            if roofed and not (below == "steps" and last is not None and any(abs(h - last) <= JUMP for h in found)):
                found = roofed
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


def bare(mesh, pts):
    """[problem] where a walk in a tunnel lies on a street in the open for over MEETS: there is no floor of its
    own there, however near the street is to the height it should have. (Not at a mouth, and not beside a
    street in the street's own tunnel, which has something over it.)"""
    on = []
    for (x, y, z), found in zip(pts, mesh.heights_many(pts[:, :2])):
        h, k = found[0] if found else (np.inf, -1)
        on.append(str(mesh.owners[k]) if abs(h - z) < 0.01 and str(mesh.owners[k]).startswith("road/") else "")
    out, start = [], 0
    for i in range(1, len(on) + 1):
        if i == len(on) or bool(on[i]) != bool(on[start]):
            if on[start] and (i - 1 - start) * STEP > MEETS:
                out += [("support", pts[k, :2], pts[k, 2], "no floor of its own: it lies on the street, in the open") for k in range(start, i)]
            start = i
    return out


def joints(ridden, stairs=frozenset()):
    """[Problem] where a walk below ground that is judged by its ends meets another on its floor, and nobody could walk
    from one to the other: their floors are over JUMP apart there, or the other has a step that high
    within MEETS of it. What is known of a hidden floor may be further off than that floor is wrong;
    what it joins says it all the same. `ridden`: {route: (points on the floor, z_at, its problems)}.
    And a whole floor below ground, of one height from way to way, that most of its flights (`stairs`,
    the ways that are; two at least) end over or under: every way of it that is not told yet is told,
    whether or not a flight joins it."""
    out, parts = [], collections.defaultdict(list)
    for rid in ridden:
        parts[rid.split("#")[0]].append(rid)

    def at(rid, xy):
        """The floor a route has at a point of it, and how far along it is; or None."""
        p = ridden[rid][0]
        k = int(np.hypot(*(p[:, :2] - xy).T).argmin()) if len(p) else -1
        return (p[k, 2], k) if k >= 0 and np.hypot(*(p[k, :2] - xy)) <= STEP else None
    def astray(rid, xy):
        """Whether a route is off its own evidence, or has no floor, where it meets another."""
        return any(c in ("evidence", "support") and np.hypot(*(np.asarray(w)[:2] - xy)) <= 2 * STEP for c, w, _, _ in ridden[rid][2])

    def steps_out(rid, xy):
        """The greatest step in a route within MEETS of a point of it, going away from there."""
        p, _, bad = ridden[rid]
        index = lambda q: int(np.hypot(*(p[:, :2] - np.asarray(q)[:2]).T).argmin())
        return max((float(t.split()[0]) * (1 if index(w) > index(xy) else -1) for c, w, _, t in bad if c == "step" and np.hypot(*(np.asarray(w)[:2] - xy)) <= MEETS), key=abs, default=0.0)
    floor = {rid: rid for rid, (p, z_at, _) in ridden.items() if getattr(z_at, "buried", False) and rid.split("#")[0] not in stairs and len(p)}

    def whole(rid):
        while floor[rid] != rid:
            rid = floor[rid]
        return rid
    for i in floor:  # (the parts of one way are one floor, whatever cuts it at the tile's edge)
        floor[whole(i)] = whole(next(k for k in parts[i.split("#")[0]] if k in floor))
    ends = collections.defaultdict(dict)
    for rid, (p, z_at, _) in ridden.items():
        for xy, other in getattr(z_at, "meets", ()):
            here = at(rid, xy)
            if here is None:
                continue  # (not in this part of it)
            for o in parts[other] if getattr(z_at, "buried", False) else ():
                there = at(o, xy)
                if there is None or astray(o, xy) and not astray(rid, xy):
                    continue  # (the other is the one that is not where it should be: told of it already)
                off = here[0] - there[0]
                if rid in floor and o in floor and abs(off) <= JUMP:
                    floor[whole(o)] = whole(rid)
                if abs(off) <= JUMP:
                    off = -steps_out(o, xy)
                if rid in floor and other in stairs:
                    # (The step may be in the way itself, which starts on the flight's foot.)
                    ends[rid][other] = max(off, steps_out(rid, xy), key=abs)
                # (Where its height is known it is judged by that.)
                if abs(off) > JUMP and z_at(np.asarray(xy))[1]:
                    out.append(Problem("step", rid, (*xy, float(here[0])), f"{off:+.2f} m where {other} meets it", mesh="collision"))
    flights, told = collections.defaultdict(dict), {p.route for p in out}
    for rid, q in ends.items():
        flights[whole(rid)].update(q)
    for rid in floor.keys() - told:
        q = np.array(list(flights[whole(rid)].values()))
        for side in (q > JUMP, q < -JUMP):
            if len(q) > 1 and side.sum() > len(q) / 2:
                p = ridden[rid][0]
                out.append(Problem("step", rid, tuple(np.round(p[len(p) // 2], 2).tolist()), f"{np.median(q[side]):+.2f} m from {side.sum()} of the {len(q)} flights that join its floor", mesh="collision"))
    return out


def crossed(problems, ridden):
    """The "order" faults, each told of the way that is not where it should be. The checker rides a way with no
    floor of its own on what is there, often the very street over it, and then the two are not a storey apart:
    that is not the street's fault. Where the lower way is off its own evidence, or has no floor, at the crossing,
    and the upper one is on its own, it is the lower one's."""
    def off(rid, xy):
        return any(c in ("evidence", "support", "step") and np.hypot(*(np.asarray(w)[:2] - xy)) <= CROSSED for c, w, _, _ in ridden[rid][2]) if rid in ridden else False
    out = []
    for p in problems:
        low = p.detail.split(" from ")[1].split(",")[0] if p.check == "order" and len(p.at) == 3 and " from " in p.detail else None
        if low and off(low, np.asarray(p.at[:2])) and not off(p.route, np.asarray(p.at[:2])):
            p = Problem("order", low, p.at, f"{p.detail.split(' m from ')[0]} m from {p.route} over it, which is where it should be")
        out.append(p)
    return out


def trams_only(data):
    """The mapped streets that only trams run on: no vehicle may, and a tram's track lies along it. They are
    asked for a tram's room, not a lorry's."""
    tracks = [shapely.LineString(w["pts"][:, :2]) for w in data["ways"] if len(w["pts"]) > 1 and w["tags"].get("railway") == "tram"]
    tracks = shapely.union_all(tracks + [shapely.LineString(r["pts"][:, :2]) for r in data["rails"] if r["mode"] == "tram" and len(r["pts"]) > 1]).buffer(TRAM_LANE)
    out = set()
    for w in data["ways"]:
        t = w["tags"]
        if t.get("highway") in ROADS and len(w["pts"]) > 1 and SHUT & {t.get("motor_vehicle", t.get("vehicle", t.get("access")))} and not any(t.get(k, "no") not in SHUT for k in ("bus", "psv", "goods", "hgv", "delivery", "emergency")):
            g = shapely.LineString(w["pts"][:, :2])
            if g.intersection(tracks).length > 0.9 * g.length:
                out.add(w["id"])
    return out


def judge(data, output, render, collision):
    """oracle.check over every route of the evidence in the output boxes."""
    out = shapely.union_all([shapely.box(*b) for b in output])
    routes = evidence(data, out)
    made, problems, notes, unknown, ridden = [], [], {}, set(), {}
    # The walks that are not drawn, of which some are ridden (`reached`): {way: [what is wrong with the floor there]}
    deep, fits = {w["id"] for w in data["ways"] if absent(w["tags"])}, collections.defaultdict(list)
    covered, railed = {w["id"]: below(w["tags"]) for w in data["ways"]}, trams_only(data)
    tunnels = {i for i, k in covered.items() if k == "flat"} & {w["id"] for w in data["ways"] if w["tags"].get("tunnel", "no") not in ("no", "building_passage")}
    # (Nothing taller than the signs on the only way there gets to a street.)
    signs = data["tall"] if "tall" in data else {}
    routes, disputed = by_photo.settle(data, routes, points)  # (which height an open street is measured against)
    for rid, mode, line, z, _ in routes:
        half, low, high, wheel, over, reach, source = VEHICLE[mode]
        if mode == "road" and rid.split("#")[0] in railed:
            half, low, high, source = *VEHICLE["tram"][:3], VEHICLE["tram"][6]
        high = min(high, signs.get(rid.split("#")[0], high))
        pts, bad, away, hidden = ride(collision, line, z, over, reach, mode != "rail", covered.get(rid.split("#")[0]))
        bad = by_photo.ridden(rid, z, pts, bad, reach, disputed)
        if rid.split("#")[0] in tunnels and not any(t == UNTOLD for *_, t in bad):
            bad += bare(collision, pts)
        if rid.split("#")[0] in deep:
            if not any(t == UNTOLD for *_, t in bad):
                fits[rid.split("#")[0]] += [t for *_, t in bad]
            continue
        problems += [Problem(c, rid, (*xy, h), t, mesh="collision") for c, xy, h, t in bad]
        notes[rid] = {"mode": mode, "length": round(line.length, 1), "metres judged by its ends": round(hidden * STEP, 1), "from evidence": [round(float(v), 3) for v in np.percentile(away, [0, 50, 100])] if away else None}
        if hasattr(z, "how"):
            how = collections.Counter(z.how(xy) for xy in points(line))
            notes[rid] |= {"metres by attributed survey": round(how[HOW_SURVEY] * STEP, 1), "metres by its own DI": round(how[HOW_DI] * STEP, 1),
                           "metres by a remaining offset pick": round(how[HOW_PICK] * STEP, 1), "metres where its edges disagree (two levels)": round(how[HOW_DOUBT] * STEP, 1)}
        if any(c == "evidence" and t == UNTOLD for c, xy, h, t in bad):
            # (Nothing says how high it is: that is its fault, told once. It is not ridden at
            # nought, where every floor would be one more.)
            unknown.add(rid)
            continue
        ridden[rid] = pts, z, bad
        made.append(Route(rid, mode, pts, half, low, high, source, (over + 0.25, 0.05) if mode == "rail" else (0.3, 0.3), (wheel,) if wheel else (0.0,), WAIST if mode == "rail" else (0.0, 0.0)))
    routes = [q for q in routes if q[0].split("#")[0] not in deep]
    problems += joints(ridden, {w["id"] for w in data["ways"] if w["tags"].get("highway") == "steps"})
    expect = Expect({r[0]: r[2].length for r in routes if r[0] not in unknown}, order(data, routes, out))
    # Tracks that share an end share its height.
    rails = [(r[0], r[2]) for r in routes if r[1] == "rail" and r[0] not in unknown]
    for i, (a, ga) in enumerate(rails):
        for b, gb in rails[i + 1:]:
            for ea in (0, -1):
                for eb in (0, -1):
                    if np.hypot(*(np.subtract(ga.coords[ea], gb.coords[eb]))) < 0.2:
                        expect.joins.append((a, ea, b, eb))
    by_photo.tell(problems, notes, disputed, routes)
    built = shapely.buffer(out, -0.05, join_style="mitre")
    shapely.prepare(built)
    result = check(made, expect, render, collision, lambda x, y: shapely.contains_xy(built, x, y))
    result["problems"] = problems + crossed(result["problems"], ridden)
    for rid, n in notes.items():
        result["routes"][rid] = result["routes"].get(rid, {}) | n
    result["order"], result["joins"], result["disputed"] = expect.order, expect.joins, by_photo.listed(disputed)
    # What is mapped and not drawn at all: {way: (metres inside, where, why, "absent" or "on the ground",
    # its class if it is `postponed`)}: "on the ground" where what is there fits it all along, so that a change of
    # that floor is a change of what is told. (A way cut by the records' edge is one way. A platform whose edge is judged is not listed.)
    later, edges = postponed(data["ways"]), {r[0].split("/edge")[0] for r in routes if "/edge" in r[0]}
    gone = collections.defaultdict(list)
    for w in data["ways"]:
        if len(w["pts"]) > 1 and (w["id"] in deep or w["id"] in later and w["id"] not in edges):
            g = shapely.LineString(w["pts"][:, :2]).intersection(out)
            if g.length > 0:
                gone[w["id"].split("~")[0]].append((g, storey(w["tags"]), fits.get(w["id"]), later.get(w["id"])))
    result["absent"] = {}
    for i, parts in sorted(gone.items()):
        wrong = [t for _, _, bad, _ in parts for t in bad or ()]
        there = "on the ground" if all(bad == [] for _, _, bad, _ in parts) else "absent"
        late = parts[0][3]
        why = f"not drawn: a {late}" if late and late != "deep walk" else f"not drawn: {-min(k for _, k, *_ in parts):g} {'storeys' if late else 'layers'} down" + (f"; what is there is not its floor: {wrong[0]}" if wrong else "; what is there would fit it" if there != "absent" else "")
        result["absent"][i] = round(sum(g.length for g, *_ in parts), 1), np.round(max(parts, key=lambda q: q[0].length)[0].interpolate(0.5, normalized=True).coords[0][:2], 1).tolist(), why, there, late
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
