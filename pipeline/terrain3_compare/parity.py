"""Do two tiles that were solved apart decide the same at the edge they share? Decisions first, then
heights; per edge, in metres.

seams.py asks whether finished meshes meet. This asks why they would not: it compares what each
solve decided beside the edge, so a difference is told even where the heights happen to agree.

  (a) walls       metres of surveyed line in a band round the edge on which one tile has a wall and
                  the other has none, or which one tile judged and the other did not
  (b) floors      metres of edge on which the two have another number of floors, or a floor that
                  is another's (owner), on another level, or of another surface
  (c) transport   metres of mapped way or surveyed axis within ROUTES of the edge that are in another
                  chain, cut, support class, group, level, name or status, or in one tile only
  (d) heights     metres of edge with floors over 5 mm, 1 cm and 5 cm apart, and the most

What is compared is plain data (`Side`), so walls found by another method can be given instead of
Faces' own. `side_of` makes a Side of a solve; only that reads the solver's objects.

    python -m terrain3_compare.parity SIDES [--edges 59_62/60_62,...] [--band M] [--least LINE,ROUTE] [--json OUT] [--markdown OUT]

SIDES: a folder of i_j.side.pkl, each a pickled Side. --band: how far either side of the edge walls are
compared, so 50 for the whole 100 m that two tiles decided to tile + 50 m share. What a tile did not
judge in the band is a difference: a band wider than its walls reach cannot read as exact. Nor can an edge on
which a tile has both verdicts for one line, or one where hardly anything was judged (--least: metres of
surveyed line, and of route, that both tiles must have looked at; 0,0 where there is none to look at).
"""
import argparse
import collections
import json
import pickle
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import shapely
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree

from terrain3_compare.seams import pairs

STEP = 0.25        # m between the places an edge, or a line of the survey, is looked at
FIRST = 0.127      # m from the edge's end: the first place floors are read (not at a round number, where corners are)
ASIDE = 0.001      # m into each tile that its floors are read
WALLS = 5.5        # m either side of the edge in which walls are compared, unless asked (Faces reaches 6 m past a tile)
ENDS = 0.5         # m at each end of the edge left out for walls: another tile's corner
SAME_PLACE = 0.02  # m: two tiles' lines, or places on a way, this near are one (each window's net is cut on a grid of 0.01)
ROUTES = 6.0       # m either side of the edge in which routes are compared
ALONG = 0.5        # m between the places a route is looked at
ON_ROUTE = 1.0     # m: a way's place this near a corridor made of it is on it
ONE_FLOOR = 0.002  # m: floors of one owner's kind and level this near are one floor, met at two triangles
OVER = (0.005, 0.01, 0.05)  # m
LEAST = (1.0, 0.0)  # m of surveyed line, and of route, that both tiles judged beside an edge, or it says nothing (some
                    # edges have no route: where there is one, ask for it)
NO_FLOOR = ("wall", "kerb", "lining", "soffit")
base = lambda i: i.split("~")[0]
kind_of = lambda owner: owner.split("/")[0]


@dataclass
class Side:
    """What one tile's solve decided. `box`: the tile, map metres. `t`, `kind`, `owner`, `level`:
    its mesh. `walls`: [(points [n, 2], wall there?, by which rule)] of every surveyed line it judged.
    `points`: {edge name: `route_points`}. `surfaces`: {surface name: the ways and axes it is made of}.
    `reach`: metres past the tile that its records were read, which a decision may hang on."""
    key: str
    box: list
    t: np.ndarray
    kind: list
    owner: list
    level: list
    walls: list = field(default_factory=list)
    points: dict = field(default_factory=dict)
    surfaces: dict = field(default_factory=dict)
    reach: float | None = None

    def __post_init__(self):
        self.t = np.asarray(self.t, float).reshape(-1, 3, 3)
        if not len(self.t) == len(self.kind) == len(self.owner) == len(self.level):
            raise ValueError(f"{self.key}: each triangle needs a kind, an owner and a level")


@dataclass(frozen=True)
class Edge:
    """The edge between tiles `a` and `b`: across axis 0 (b east of a) or 1 (b north of a), at
    `at`, from `lo` to `hi` along the other axis."""
    a: str
    b: str
    across: int
    at: float
    lo: float
    hi: float

    @property
    def name(self):
        return f"{self.a}/{self.b}"

    def zone(self, wide, ends=0.0):
        c = [[self.at - wide, self.at + wide], [self.lo + ends, self.hi - ends]]
        x, y = c if self.across == 0 else c[::-1]
        return shapely.box(x[0], y[0], x[1], y[1])

    def xy(self, s):
        return [self.at, s] if self.across == 0 else [s, self.at]


def edges_of(key, box):
    """The four edges of a tile, each named from the tile west or south of it."""
    i, j = map(int, key.split("_"))
    x0, y0, x1, y1 = box
    return [Edge(key, f"{i + 1}_{j}", 0, x1, y0, y1), Edge(f"{i - 1}_{j}", key, 0, x0, y0, y1),
            Edge(key, f"{i}_{j + 1}", 1, y1, x0, x1), Edge(f"{i}_{j - 1}", key, 1, y0, x0, x1)]


def between(a, b):
    e = next((e for e in edges_of(a.key, a.box) if e.a == a.key and e.b == b.key), None)
    if e is None:
        raise ValueError(f"{b.key} is neither east nor north of {a.key}")
    other = next(o for o in edges_of(b.key, b.box) if o.name == e.name)
    if abs(other.at - e.at) > 1e-6 or abs(other.lo - e.lo) > 1e-6 or abs(other.hi - e.hi) > 1e-6:
        raise ValueError(f"{e.name}: the two boxes do not share it")
    return e


def interior(sides):
    return [e for k in sorted(sides) for e in edges_of(k, sides[k].box) if e.a == k and e.b in sides]


def spans(at, step, bad):
    """Places side by side as [from, to]."""
    out = []
    for s in np.asarray(at)[bad]:
        if out and s - out[-1][1] <= step * 1.5:
            out[-1][1] = s
        else:
            out.append([s, s])
    return [[round(float(a - step / 2), 2), round(float(b + step / 2), 2)] for a, b in out]


# ---------------------------------------------------------------- (a) walls
def judged(side, zone):
    """{(wall?, rule): the lines so judged in a zone}."""
    by = collections.defaultdict(list)
    for pts, wall, how in side.walls:
        g = shapely.LineString(pts).intersection(zone)
        by[bool(wall), how] += [q for q in shapely.get_parts(g) if q.geom_type == "LineString" and q.length > 0]
    return {k: shapely.union_all(v) for k, v in by.items() if v}


def walls(a, b, edge, band=WALLS):
    """`verdict m`: line that both judged, otherwise. `in one tile only m`: line that one judged and the
    other did not (a line that lies elsewhere in the other tile is in both, so counts twice).
    `differ m`: the two together. By lengths of line, so a stretch of any length over 2 SAME_PLACE is told."""
    A, B = (judged(s, edge.zone(band, ENDS)) for s in (a, b))
    m = lambda g: round(float(shapely.length(g)), 2)
    near = lambda q, wall=None: shapely.union_all([g for (w, _), g in q.items() if wall in (None, w)]).buffer(SAME_PLACE)
    other, only = {}, {}
    for (wall, how), g in A.items():
        for (w, h), o in B.items():
            if w != wall:  # (less what is alike: where a wall ends, both verdicts are near)
                other[f"{how} / {h}"] = shapely.union(other.get(f"{how} / {h}", shapely.LineString()), g.intersection(o.buffer(SAME_PLACE)).difference(near(B, wall)))
    for one, two, name in ((A, B, "{} / not judged"), (B, A, "not judged / {}")):
        for (wall, how), g in one.items():
            only[name.format(f"{'wall' if wall else 'no wall'} ({how})")] = (wall, g.difference(near(two)))
    rest = {n: g for n, (_, g) in only.items()}
    told = {n: g for n, g in sorted({**other, **rest}.items(), key=lambda q: -shapely.length(q[1])) if m(g)}
    # (One line, both verdicts, in one tile: what it decided there nobody can say, and either tile agrees with it.)
    torn = []
    for q in (A, B):
        yes, no = (shapely.union_all([g for (w, _), g in q.items() if w == wall]) for wall in (True, False))
        torn.append([g for g in shapely.get_parts(yes.intersection(no.buffer(SAME_PLACE))) if g.geom_type == "LineString" and g.length > 2 * SAME_PLACE + 1e-6])
    longest = lambda g: max(shapely.get_parts(shapely.line_merge(g) if g.geom_type == "MultiLineString" else g), key=shapely.length)
    verdict, alone = sum(map(shapely.length, other.values())), sum(map(shapely.length, rest.values()))
    return {"band m": float(band), "line m": m(shapely.union_all(list(A.values()))), "least line m": min(m(shapely.union_all(list(q.values()))) for q in (A, B)),
            "both verdicts m": [round(float(sum(g.length for g in q)), 2) for q in torn],
            "both verdicts at": [[np.round(g.interpolate(0.5, normalized=True).coords[0], 1).tolist() for g in q] for q in torn], "wall m": [m(shapely.union_all([g for (w, _), g in q.items() if w])) for q in (A, B)],
            "differ m": round(float(verdict + alone), 2), "verdict m": round(float(verdict), 2), "in one tile only m": round(float(alone), 2),
            "in one tile only, wall m": round(float(sum(shapely.length(g) for w, g in only.values() if w)), 2), "rules": {n: m(g) for n, g in told.items()},
            "places": [[n, m(g), np.round(shapely.get_coordinates(shapely.line_interpolate_point(longest(g), 0.5, normalized=True))[0], 1).tolist()] for n, g in told.items()]}


# ---------------------------------------------------------------- (b) and (d) floors
def floors(side, edge, s, into):
    """Each place's floors from below, `into` metres across the edge: [[(z, level, owner, kind)]]."""
    x, u, v = edge.at + into, edge.across, 1 - edge.across
    t = side.t
    ok = (t[:, :, u].min(1) <= x) & (t[:, :, u].max(1) >= x) & np.array([k not in NO_FLOOR for k in side.kind], bool)
    out = [[] for _ in s]
    for f in np.flatnonzero(ok):
        a, b, c = t[f]
        det = (b[u] - a[u]) * (c[v] - a[v]) - (c[u] - a[u]) * (b[v] - a[v])
        if abs(det) < 1e-9:
            continue
        for k in range(*np.searchsorted(s, (t[f, :, v].min(), t[f, :, v].max() + 1e-9))):
            p = ((x - a[u]) * (c[v] - a[v]) - (c[u] - a[u]) * (s[k] - a[v])) / det
            q = ((b[u] - a[u]) * (s[k] - a[v]) - (x - a[u]) * (b[v] - a[v])) / det
            if p >= -1e-9 and q >= -1e-9 and p + q <= 1 + 1e-9:
                out[k].append((round(float(a[2] + p * (b[2] - a[2]) + q * (c[2] - a[2])), 4), side.level[f], side.owner[f], side.kind[f]))
    for k, st in enumerate(out):
        one = []
        for q in sorted(st, key=lambda q: (q[0], str(q[1]), kind_of(q[2]))):
            if not one or (q[1], kind_of(q[2])) != (one[-1][1], kind_of(one[-1][2])) or abs(q[0] - one[-1][0]) >= ONE_FLOOR:
                one.append(q)
        out[k] = one
    return out


def same_owner(a, b, x, y):
    """Whether two tiles' names mean one owner. A land patch is numbered and a street's surface is
    named by its longest way, each in its own window, so land is land, and a surface is another's
    only if the two share no way or axis. What has a name of its own (a platform) is told by it."""
    if kind_of(x) != kind_of(y):
        return False
    if x == y or kind_of(x) == "land":
        return True
    p, q = a.surfaces.get(x), b.surfaces.get(y)
    return bool(p and q and set(p) & set(q))


def compare_floors(a, b, edge):
    s = np.arange(edge.lo + FIRST, edge.hi, STEP)
    A, B = floors(a, edge, s, -ASIDE), floors(b, edge, s, ASIDE)
    n = len(s)
    bad = {k: np.zeros(n, bool) for k in ("count", "level", "owner", "surface", "none")}
    dz, what, unlike = np.zeros(n), [""] * n, collections.Counter()
    for k, (p, q) in enumerate(zip(A, B)):
        bad["none"][k] = not p or not q
        bad["count"][k] = len(p) != len(q)
        both = list(zip(range(len(p)), range(len(q)))) if len(p) == len(q) else pairs([f[0] for f in p], [f[0] for f in q], lambda x, y: False)[0]
        for i, j in both:
            f, g = p[i], q[j]
            bad["level"][k] |= f[1] != g[1]
            if not same_owner(a, b, f[2], g[2]):
                bad["owner"][k] = True
                unlike[f"owner {f[2]} / {g[2]}"] += STEP
            if f[1] != g[1] or f[3] != g[3]:
                bad["surface"][k] |= f[3] != g[3]
                unlike[f"level and surface {f[1]} {f[3]} / {g[1]} {g[3]}"] += STEP
            if abs(f[0] - g[0]) > dz[k]:
                dz[k], what[k] = abs(f[0] - g[0]), kind_of(f[2])
    m = lambda w: round(float(np.sum(w)) * STEP, 2)
    k = int(dz.argmax())
    by = {o: {"max": round(float(dz[w].max()), 4), **{f"{v:g}": m(w & (dz > v)) for v in OVER}} for o in sorted(set(what) - {""}) for w in [np.array([x == o for x in what])]}
    decided = np.any([bad[x] for x in ("count", "level", "owner", "surface")], 0)
    return ({"edge m": m(np.ones(n)), "floors": [int(sum(map(len, A))), int(sum(map(len, B)))], **{f"{x} m": m(v) for x, v in bad.items()}, "any m": m(decided),
             "unlike": dict(unlike.most_common(12)), "spans": {x: spans(s, STEP, v) for x, v in bad.items() if v.any()}},
            {**{f"over {v:g} m": m(dz > v) for v in OVER}, "max": round(float(dz.max()), 4), "at": np.round(edge.xy(float(s[k])), 2).tolist() if dz[k] else None, "of": what[k], "by owner": by,
             # (Where every floor is one floor, on both sides, and the heights still part.)
             "decisions alike, over 0.005 m": m(~decided & (dz > OVER[0])),
             "spans over 0.05 m": [[*v, round(float(dz[(s >= v[0]) & (s <= v[1])].max()), 3), max((w for w, x in zip(what, s) if v[0] <= x <= v[1]), key=what.count)] for v in spans(s, STEP, dz > 0.05)]})


# ---------------------------------------------------------------- (c) transport
def route_points(ways, corridors, zone):
    """Every ALONG metres of each way (or axis) in a zone: {(way, piece, n): what is decided there}.
    `ways`: {id: [points]}. `corridors`: [{"id", "line", "sources", "part", "support" (per metre), "group",
    "surface", "layer", "status", "fell" [(from, to)], "running" (stations -> heights)}]."""
    by = collections.defaultdict(list)
    for n, c in enumerate(corridors):
        for w in c["sources"]:
            by[base(w)].append(n)
    out = {}
    lines = collections.defaultdict(list)
    for w, pts in ways.items():
        if base(w) in by and len(pts) > 1:
            g = shapely.LineString(np.asarray(pts)[:, :2]).intersection(zone)
            lines[base(w)] += [q for q in shapely.get_parts(shapely.line_merge(g) if g.geom_type == "MultiLineString" else g) if q.geom_type == "LineString" and q.length > 0]
    for w in sorted(lines):
        for piece, g in enumerate(lines[w]):
            xy = shapely.get_coordinates(shapely.line_interpolate_point(g, np.arange(ALONG / 2, g.length, ALONG) if g.length > ALONG / 2 else [g.length / 2]))
            d = np.array([shapely.distance(corridors[n]["line"], shapely.points(xy)) for n in by[w]])
            best = d.argmin(0)
            for k, p in enumerate(xy):
                if d[best[k], k] >= ON_ROUTE:
                    out[w, piece, k] = {"xy": p.tolist(), "routed": False}
                    continue
                n = by[w][best[k]]
                c = corridors[n]
                s = float(shapely.line_locate_point(c["line"], shapely.Point(p)))
                on = c["support"][int(np.clip(round(s / max(c["line"].length, 1e-9) * (len(c["support"]) - 1)), 0, len(c["support"]) - 1))]
                fell = c["status"] == "fallback" and (not c["fell"] or any(u <= s <= v for u, v in c["fell"]))
                out[w, piece, k] = {"xy": p.tolist(), "routed": True, "corridor": n, "chain": sorted({base(x) for x in c["sources"]}), "id": c["id"], "part": c["part"], "support": str(on), "group": c["group"],
                                    "level": {"ground": 0, "covered": -1}.get(str(on), c["layer"]), "name": c["surface"], "status": ("fallback" if fell else "") if c["status"] in ("", "fallback") else c["status"],
                                    "z": float(np.ravel(c["running"](np.array([s])))[0])}
    # What of the chain and of the group is here: the rest of either may be cut by the records' edge.
    chain, group = collections.defaultdict(set), collections.defaultdict(set)
    for (w, _, _), v in out.items():
        if v["routed"]:
            chain[v["corridor"]].add(w), group[v["group"]].add(w)
    for (w, i, k), v in out.items():
        if v["routed"]:
            v["chain here"], v["group here"] = sorted(chain[v["corridor"]]), sorted(group[v["group"]])
            last = out.get((w, i, k - 1))
            v["cut"] = [v["part"] != "", bool(last and last["routed"] and last["corridor"] != v["corridor"])]
    for v in out.values():
        v.pop("corridor", None)  # (a window's own number, as "group" is: only which places share one can be compared)
    return out


DECIDED = (("chain", "chain here"), ("cut", "cut"), ("support", "support"), ("group", "group here"), ("level", "level"), ("status", "status"))
NAMED = (("chain, whole", "chain"), ("surface name", "name"), ("route id", "id"))


def regrouped(pairs):
    """Of [(group in one tile, group in the other)] at each place, which would have to change group for
    the two to be grouped alike: all but the most that one group of each, matched one to one, can keep."""
    if not pairs:
        return []
    one, two = (sorted({p[i] for p in pairs}, key=str) for i in (0, 1))
    n = np.zeros((len(one), len(two)))
    for p, q in pairs:
        n[one.index(p), two.index(q)] += 1
    keep = {(one[i], two[j]) for i, j in zip(*linear_sum_assignment(-n))}
    return [p not in keep for p in pairs]


def same_places(A, B):
    """{key in A: key in B} of the places on one way that lie together. Not by their keys: pieces of a way
    are numbered in each window, so a piece that one lacks gives its number to another."""
    of = [collections.defaultdict(list), collections.defaultdict(list)]
    for q, by in zip((A, B), of):
        for k in q:
            by[k[0]].append(k)
    twin = {}
    for w in set(of[0]) & set(of[1]):
        x, y = ([q[k]["xy"] for k in by[w]] for q, by in zip((A, B), of))
        d, j = cKDTree(y).query(x)
        twin.update({of[0][w][i]: of[1][w][j[i]] for i in np.flatnonzero(d < SAME_PLACE)})
    return twin


def routes(a, b, edge):
    """`differ m`: over the decisions that count beside the edge, and what only one tile has. `group m`
    marks every street of a group that is not the same in both; `group, least m` is the least length
    that would have to change group. `named otherwise m` is told apart:
    a chain's far end and a name that follows it are not seen at the edge, but a store of decisions
    keyed by them would not join."""
    A, B = a.points[edge.name], b.points[edge.name]
    twin = same_places(A, B)
    both = sorted(twin)
    alone = [k for k in A if k not in twin] + sorted(set(B) - set(twin.values()))
    bad, places, dz = collections.Counter(), collections.defaultdict(collections.Counter), []
    some = named = 0
    on = [k for k in both if A[k]["routed"] and B[twin[k]]["routed"]]
    moved = {k for k, m in zip(on, regrouped([(A[k]["group"], B[twin[k]]["group"]) for k in on])) if m}
    for k in alone:
        places["in one tile only"][k[0]] += 1
    for k in moved:
        places["group, least"][k[0]] += 1
    for k in both:
        p, q = A[k], B[twin[k]]
        if p["routed"] != q["routed"]:
            bad["routed on one side only"] += 1
            places["routed on one side only"][k[0]] += 1
            some += 1
            continue
        if not p["routed"]:
            continue
        hit = [n for n, f in DECIDED if p[f] != q[f] or n == "group" and k in moved]
        other = [n for n, f in NAMED if p[f] != q[f]]
        for n in hit + other:
            bad[n] += 1
            f = dict(DECIDED + NAMED)[n]
            places[n][k[0] + (f" {p[f]!r} / {q[f]!r}" if n in ("support", "level", "status") else "")] += 1
        some, named = some + bool(hit), named + bool(other)
        if np.isfinite(p["z"]) and np.isfinite(q["z"]):
            dz.append((abs(p["z"] - q["z"]), k[0], np.round(p["xy"], 1).tolist()))
    m = lambda n: round(n * ALONG, 2)
    top = max(dz, default=(0.0, None, None))
    return {"route m": m(len(both)), "routed in both m": m(len(on)), "routes": len({k[0] for k in both}), "in one tile only m": m(len(alone)), "differ m": m(some + len(alone)), "decided otherwise m": m(some), "named otherwise m": m(named), "group, least m": m(len(moved)),
            **{f"{n} m": m(bad[n]) for n in ("routed on one side only", *(n for n, _ in DECIDED + NAMED))},
            "height": {**{f"over {v:g} m": m(sum(d[0] > v for d in dz)) for v in OVER}, "max": round(float(top[0]), 6), "of": top[1], "at": top[2]},
            "places": {n: [[w, m(c)] for w, c in v.most_common(12)] for n, v in places.items()}}


# ---------------------------------------------------------------- a solve as plain data
def side_of(key, box, r, faces, group, ways, reach=None):
    """A Side of a solve. `r`: its Result. `faces`: {"pairs": [(atom, atom, line)], "of", "unsure", "blind",
    "join"}, Faces' own verdicts. `group`: of each corridor. `ways`: {id: points}. `reach`: of the records, m."""
    from terrain3.corridors import stretches
    unseen, dark, level = {q[:2] for q in faces["unsure"]}, {tuple(q) for q in faces["blind"]}, {(q[1], q[2]) for q in faces["join"]}
    w = []
    for a, b, line in faces["pairs"]:
        rule = "unseen" if (a, b) in unseen else "blind" if (a, b) in dark else "level" if (a, b) in level else "step"
        for q in shapely.get_parts(shapely.line_merge(line) if line.geom_type == "MultiLineString" else line):
            if q.geom_type == "LineString":
                w.append((shapely.get_coordinates(q), bool(faces["of"][a] != faces["of"][b]), rule))
    corridors = []
    for n, c in enumerate(r.found):
        s = r.surfaces.get(group[n])
        corridors.append({"id": c.id, "line": c.line, "sources": c.sources, "part": c.part, "support": c.support, "group": group[n], "surface": s.name if s else None, "layer": r.levels.get(s.name) if s else None,
                          "status": c.status, "fell": [q[:2] for q in stretches(c)] if c.status == "fallback" else [], "running": r.profiles[n].running})
    points = {e.name: route_points(ways, corridors, e.zone(ROUTES)) for e in edges_of(key, box)}
    return Side(key, list(box), np.asarray(r.mesh.t, float), list(r.mesh.kind), list(r.mesh.owner), list(r.mesh.level), w, points,
                {s.name: sorted({base(x) for m in s.members for x in m.c.sources}) for s in r.surfaces.values()}, reach)


def compare(a, b, band=WALLS):
    """`band`: metres either side of the edge in which walls are compared."""
    e = between(a, b)
    f, h = compare_floors(a, b, e)
    return {"edge": e.name, "at": e.at, "across": "xy"[e.across], "records m": [a.reach, b.reach], "walls": walls(a, b, e, band), "floors": f, "transport": routes(a, b, e), "heights": h}


def looked_at(r, least=LEAST):
    """Whether both tiles judged at least so much surveyed line and route beside the edge that their
    agreeing says something."""
    return r["walls"]["least line m"] >= least[0] and r["transport"]["routed in both m"] >= least[1]


def exact(r, least=LEAST):
    """Whether an edge has no difference in a decision, nothing that one tile alone decided, no line with
    both verdicts in one tile, and no height over 5 mm apart; and `looked_at` it."""
    return looked_at(r, least) and not any(r["walls"]["both verdicts m"]) and not (r["walls"]["differ m"] or r["floors"]["any m"] or r["floors"]["none m"] or r["transport"]["differ m"] or r["heights"][f"over {OVER[0]:g} m"])


def reach(r):
    m = [f"{v:g} m" if v is not None else "an unknown distance" for v in r["records m"]]
    return f"records read {' and '.join(dict.fromkeys(m))} past the tile"


def markdown(r):
    w, f, t, h = r["walls"], r["floors"], r["transport"], r["heights"]
    row = lambda *c: "| " + " | ".join(str(x) for x in c) + " |"
    g = lambda v: f"{v:g}"
    out = [f"### {r['edge']} ({r['across']} = {r['at']:.2f})", "", f"Walls within {w['band m']:g} m of the edge; {reach(r)}.", "", row("What", "Metres that differ", "Of", "Note"), row("---", "---", "---", "---"),
           *(row(f"(a) {n}", g(w[k]), f"{w['line m']:g} m of line", "; ".join(f"{x} {v:g}" for x, v in w["rules"].items() if ("not judged" in x) == lone) or "-")
             for n, k, lone in (("wall or no wall", "verdict m", False), ("line judged by one tile only", "in one tile only m", True))),
           row("(a) line with both verdicts in one tile", " and ".join(map(g, w["both verdicts m"])), f"{w['least line m']:g} m of line in the tile with less", "; ".join(str(q) for q in sum(w["both verdicts at"], [])[:3]) or "-")]
    for k in ("count", "level", "owner", "surface"):
        out.append(row(f"(b) floor {k}", g(f[f"{k} m"]), f"{f['edge m']:g} m of edge", "; ".join(f"{a:g} to {b:g}" for a, b in f["spans"].get(k, [])[:5]) or "-"))
    for k in ("in one tile only", "routed on one side only", *(n for n, _ in DECIDED), "group, least", *(n for n, _ in NAMED)):
        out.append(row(f"(c) {k}" + (" that would have to change" if k == "group, least" else ""), g(t[f"{k} m"]), f"{t['route m']:g} m of route", "; ".join(f"{a} {b:g}" for a, b in t["places"].get(k, [])[:3]) or "-"))
    for v in OVER:
        out.append(row(f"(d) heights over {v * 1000:g} mm", g(h[f"over {v:g} m"]), f"{f['edge m']:g} m of edge", "; ".join(f"{o} {x[f'{v:g}']:g}" for o, x in h["by owner"].items() if x[f"{v:g}"]) or "-"))
    out.append(row("(d) largest height difference", f"{h['max']:.3f} m", "-", f"{h['of']} at {h['at']}" if h["at"] else "-"))
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sides", type=Path)
    ap.add_argument("--edges")
    ap.add_argument("--band", type=float, default=WALLS, metavar="M", help="m either side of the edge in which walls are compared (%(default)s)")
    ap.add_argument("--least", default=LEAST, metavar="LINE,ROUTE", type=lambda v: tuple(float(x) for x in v.split(",")), help="m of surveyed line and of route that both tiles must have judged for an edge to read as exact (1,0: how much route was judged is printed)")
    ap.add_argument("--json", type=Path)
    ap.add_argument("--markdown", type=Path)
    a = ap.parse_args()
    want = a.edges.split(",") if a.edges else None
    keys = {k for e in want for k in e.split("/")} if want else {p.name.split(".")[0] for p in a.sides.glob("*.side.pkl")}
    sides = {k: pickle.loads((a.sides / f"{k}.side.pkl").read_bytes()) for k in sorted(keys)}
    out = {}
    for e in [between(*(sides[k] for k in n.split("/"))) for n in want] if want else interior(sides):
        r = out[e.name] = compare(sides[e.a], sides[e.b], a.band)
        w, f, t, h = r["walls"], r["floors"], r["transport"], r["heights"]
        print(f"{e.name}: {reach(r)} | walls within {w['band m']:g} m: {w['differ m']:g} m (verdict {w['verdict m']:g}, in one tile only {w['in one tile only m']:g}; both verdicts in one tile {' and '.join(f'{v:g}' for v in w['both verdicts m'])}) | floors: count {f['count m']:g}, level {f['level m']:g}, owner {f['owner m']:g}, surface {f['surface m']:g} | transport {t['differ m']:g} (in one tile only {t['in one tile only m']:g}, of {t['routed in both m']:g} m routed in both, group {t['group m']:g}, at least {t['group, least m']:g}), named otherwise {t['named otherwise m']:g} "
              f"| heights over 5 mm {h['over 0.005 m']:g}, 1 cm {h['over 0.01 m']:g}, 5 cm {h['over 0.05 m']:g} m, most {h['max']:.3f} m" + (" | exact" if exact(r, a.least) else f" | nothing differs, but too little was judged to say so: {w['least line m']:g} m of line, {t['routed in both m']:g} m of route" if exact(r, (0, 0)) else ""), flush=True)
    if a.json:
        a.json.write_text(json.dumps(out, indent=1), encoding="utf-8")
    if a.markdown:
        a.markdown.write_text("\n\n".join(map(markdown, out.values())) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
