"""A window from its survey records to solved surfaces: `solve_window`, `Result`."""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import shapely
import shapely.ops

from . import afoot as F, corridors as C
from .corridors import APART, MODES, SAME, Unresolved
from .trace import trace
from .faces import CLEAR, LINES as FACE_LINES, STEP, Faces
from .fit import Infeasible, Row, Strip, add, place, solve
from .ground import STEEP, Land
from .solid import EPS, HAIR, LANES, ALIKE, CRUST, Profile, Surface, blend, bounds_of, cells, compile_, gaps
from .sources import NO_EDGE, OUT, SITES, load
from .verdict import BLOCK, GROSSED, SPIKE

BESIDE = 6.0   # m: decks this near each other are told apart by level
JOINT = 0.75   # m: half the widest slot between a deck and its own approach that is only a joint
CLIFF = 1.0     # m: a cell that spans more than this is across a wall
LEAN = 0.1      # the most a street falls to one side
SPARE = 0.1     # m left over between streets on two levels: a lorry is wide, and streets lean
REACH = 6.0      # m to each side of a wall a path may climb it in
STAIRS = 0.6     # the steepest of a path: as stairs are
STOREY = 3.5     # m
STAIR = 0.3      # m: a step this high in a path is a flight of steps
FLIGHT = 1.2     # m: half its width
LANE = 2.5      # m: half the width given to a ramp or a tunnel the survey has no outline of
OUT_OF_LANE = (LANES, 7.0)  # m from a street's line: up to the first its own height counts, from the second on the ground's
MARGIN = 20.0  # m round what is built, in which corridors side by side count as one surface
BED = MODES["rail"]["sheet"] / 2  # m: railway land carries its track this far to each side of it; past that it is land
GRADE = {"rail": 0.04, "tram": 0.09, "road": 0.16, "walk": C.RAMP}  # the steepest allowed: the city's own extremes, not a wish (a footbridge with steps: `Corridor.grade`)
# (knots, crossfall knots, change of gradient a knot is allowed for free)
SHAPE = {"rail": (10.0, 0.0, 0.003), "tram": (8.0, 20.0, 0.008), "road": (8.0, 20.0, 0.012), "walk": (4.0, 0.0, 0.02)}


def restrict(data, box):
    """The records as if only a box of them had been read."""
    x0, y0, x1, y1 = box
    window = shapely.box(*box)

    def runs(p):
        ok = (p[:, 0] >= x0) & (p[:, 0] <= x1) & (p[:, 1] >= y0) & (p[:, 1] <= y1)
        cut = np.flatnonzero(np.diff(np.r_[False, ok, False].astype(int)))
        return [p[a:b] for a, b in zip(cut[::2], cut[1::2]) if b - a > 1]

    def known(p):
        """The run's ends at the height the whole line has there: a track cut between two of
        its surveyed points is no track without a height."""
        s, ok = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))], np.isfinite(p[:, 2])
        parts = runs(np.column_stack([p, np.interp(s, s[ok], p[ok, 2]) if ok.any() else p[:, 2]]))
        for q in parts:
            q[[0, -1], 2] = q[[0, -1], 3]
        return [q[:, :3] for q in parts]
    out = {"manifest": data["manifest"]}
    # (An outline is one or it is none.)
    whole = [w for w in data["ways"] if w["tags"].get("railway") == "platform"]
    for k, items in (("rails", data["rails"]), ("ways", [w for w in data["ways"] if w["tags"].get("railway") != "platform"])):
        out[k] = [{**r, "id": r["id"] if n == 0 else f"{r['id']}~{n}", "pts": p} for r in items for n, p in enumerate((known if k == "rails" and r["mode"] == "rail" else runs)(dense(r["pts"])))]
    out["ways"] += [w for w in whole if len(w["pts"]) > 1 and shapely.LineString(w["pts"][:, :2]).intersects(window)]
    out["rooms"] = [w for w in data.get("rooms", ()) if len(w["pts"]) > 1 and shapely.LineString(w["pts"][:, :2]).intersects(window)]
    if "tall" in data:
        out["tall"] = {w["id"]: data["tall"][w["id"].split("~")[0]] for w in out["ways"] if w["id"].split("~")[0] in data["tall"]}
    out["lines"] = [l for l in data["lines"] if shapely.LineString(l["pts"][:, :2]).intersects(window)]
    out["areas"] = [a for a in data["areas"] if shapely.Polygon(a["rings"][0]).intersects(window)]
    d = data["lidar"]
    i, j = int(x0 - d["x0"]), int(y0 - d["y0"])
    out["lidar"] = {"x0": x0, "y0": y0, "z": d["z"][j:j + int(y1 - y0) + 1, i:i + int(x1 - x0) + 1]}
    if "verdict" in data:
        # (The survey verdict, an input product: the lines kept with their stretches.)
        from .verdict import cut
        out["verdict"] = cut(data["verdict"], out, box)
    return out


def dense(p, step=5.0):
    """A line with a point at least every `step` m; the added ones have no height."""
    out = [p[0]]
    for a, b in zip(p[:-1], p[1:]):
        n = int(np.hypot(*(b - a)[:2]) // step)
        for k in range(1, n + 1):
            q = a + (b - a) * k / (n + 1)
            if len(q) > 2:
                q[2] = np.nan
            out.append(q)
        out.append(b)
    return np.array(out)


def nearest_of(cs, xy):
    """For each point, (the first of corridors `cs` that is nearest it by `locate`'s distance,
    its station there, that distance), as reading every corridor at every point and keeping
    the first strictly nearer one gives; each corridor read only where it can be the nearest
    (`solid.gaps` bounds its distance from below). Every corridor at every point where any
    bound is not finite."""
    xy = np.asarray(xy, float)
    n, m = len(xy), len(cs)
    who, st, best = np.full(n, -1), np.zeros(n), np.full(n, np.inf)
    if not n or not m:
        return who, st, best
    gap = gaps(bounds_of([c.line for c in cs]), xy)
    # (A fail-safe, kept on purpose: a gap is not finite only for a line with a vertex that is
    # not, which neither the survey nor the map makes, and where one is, `locate` raises on a NaN
    # vertex. Reading every corridor there keeps the answer from resting on how GEOS measures to
    # an infinite vertex.)
    if np.isfinite(gap).all():
        ub = np.full(n, np.inf)
        first = np.argmin(gap, 1)
        for i in np.unique(first):
            k = np.flatnonzero(first == i)
            ub[k] = cs[i].locate(xy[k])[2]
        read = ~(gap > ub[:, None] + EPS)  # (NaN: read)
    else:
        read = np.ones((n, m), bool)
    for i, c in enumerate(cs):
        k = np.flatnonzero(read[:, i])
        if not len(k):
            continue
        s, _, d = c.locate(xy[k])
        take = d < best[k]
        who[k[take]], st[k[take]] = i, s[take]
        best[k] = np.minimum(best[k], d)
    return who, st, best


def nearer_seen(cs, xy, seen, z):
    """`z` (a group's height before the fit at points `xy`), but where one of corridors `cs`
    (not a railway) is nearer than its sheet and its own height before the fit is nearer what
    the ground is `seen` at, that one's: the corridors in turn, each where it is nearer `seen`
    than all before. Each read only where it can be nearer than its sheet."""
    xy = np.asarray(xy, float)
    z = np.array(z, float)
    off = np.abs(seen - z)
    for c in cs:
        if c.mode == "rail":
            continue
        # (Read only where it is nearer than its sheet: `better` is false elsewhere.)
        k = np.flatnonzero(~(gaps(bounds_of([c.line]), xy)[:, 0] >= c.need["sheet"] + EPS))
        if not len(k):
            continue
        s, _, d = c.locate(xy[k])
        v = np.interp(s, c.s, c.rough)
        better = (d < c.need["sheet"]) & (np.abs(seen[k] - v) < off[k])
        z[k], off[k] = np.where(better, v, z[k]), np.where(better, np.abs(seen[k] - v), off[k])
    return z


def group_rough(found, here, group, g, xy):
    """`solve_window`'s `rough`: group `g`'s height before the fit at points `xy`, its nearest
    corridor's (`nearest_of` over the corridors of `found` with an index in `here` and that
    group, in that order; 0 where none is nearer than infinity)."""
    z = np.zeros(len(xy))
    mine = [i for i in here if group[i] == g]
    who, st, _ = nearest_of([found[i] for i in mine], xy)
    for n_, i in enumerate(mine):
        k = who == n_
        if k.any():
            z[k] = np.interp(st[k], found[i].s, found[i].rough)
    return z


def group_nearest(found, here, group, g, xy, seen):
    """`solve_window`'s `nearest`: `group_rough`, but beside the streets of a group that is on
    two levels, of the one as high as the ground is `seen` (`nearer_seen` over the group's
    corridors)."""
    return nearer_seen([found[i] for i in here if group[i] == g], xy, seen, group_rough(found, here, group, g, xy))


# The survey verdict's reasons (terrain3/verdict.py, from the survey and the map only) for which
# the land does not read a stretch of a line: far off most survey lines round it, off its own
# axis and those beside it, or in a group joined to the rest only by jumps. A mislevelled line;
# nothing of it is the ground's. (A line set aside for any other reason, a contradiction with
# its neighbours, a step, a wall, a deck's edge, a carriageway's two edges disagreeing, still
# tells the land of a step or a slope's foot, and is read as before.)
ADRIFT = (GROSSED, SPIKE, BLOCK)


def adrift(data, lines):
    """`lines` without the stretches the verdict `data` carries sets aside as ADRIFT: each line's
    vertices outside them, in runs of two or more, each a line of its own. (Records with no
    verdict, a test's: the lines as they are.)"""
    v = data.get("verdict")
    if v is None:
        return lines
    out = []
    for l in lines:
        e, p = v["lines"].get(l["id"]), l["pts"]
        st = [(s0, s1) for s0, s1, c in e["st"] if c in ADRIFT] if e is not None else []
        if not st:
            out.append(l)
            continue
        at = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
        keep = np.ones(len(p), bool)
        for s0, s1 in st:
            keep &= ~((at > s0 + 1e-3) & (at < s1 - 1e-3))
            # (A stretch from the line's very end takes that end with it.)
            if s0 <= 1e-3 and s1 > 1e-3:
                keep[0] = False
            if s1 >= at[-1] - 1e-3 and s0 < at[-1] - 1e-3:
                keep[-1] = False
        k = np.flatnonzero(keep)
        for run in np.split(k, np.flatnonzero(np.diff(k) > 1) + 1) if len(k) else ():
            if len(run) > 1:
                out.append({**l, "pts": p[run]})
    return out


class Result:
    pass


def groups(found, touch, near):
    """{corridor: group} from the touches inside `near`."""
    parent = list(range(len(found)))

    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i
    shapely.prepare(near)
    for i, si, j, sj, _ in touch:
        # (Cut in two, a street's deck or tunnel belongs with the other decks and tunnels.)
        kind = [c.support[np.clip(np.round(s / c.line.length * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1)] if not c.part else
                np.full(len(s), max(("ground", "deck", "covered"), key=lambda k: (c.support == k).sum()), object) for c, s in ((found[i], si), (found[j], sj))]
        if (shapely.contains_xy(near, *found[i].at(si).T) & (not (found[i].part or found[j].part) or kind[0] == kind[1])).any():
            parent[root(j)] = root(i)
    return [root(i) for i in range(len(found))]


def rows_of(found, touch, strips):
    out = []
    for c, st in zip(found, strips):
        out += [Row(st.row(s, t), z, sigma, True, src) for s, t, z, sigma, src in c.seen]
    for i, si, j, sj, d in touch:
        a, b = found[i], found[j]
        for k in range(0, len(si), 2):
            # Half way between the two axes both surfaces are the same place. On shared
            # sleepers (a turnout) or shared paving that is exact; side by side, nearly.
            p = (a.at(si[k]) + b.at(sj[k])) / 2
            _, ta, _ = a.locate(p[None] if p.ndim == 1 else p)
            _, tb, _ = b.locate(p[None] if p.ndim == 1 else p)
            tight = d[k] < 1.6
            guess = all(c.traced is not None and c.traced[m] and not (c.on is not None and len(c.on) == len(c.s) and c.on[m])
                        for c, m in ((a, min(int(round(si[k] / a.line.length * (len(a.s) - 1))), len(a.s) - 1)), (b, min(int(round(sj[k] / b.line.length * (len(b.s) - 1))), len(b.s) - 1))))
            if not tight and not guess and abs(np.interp(si[k], a.s, a.rough) - np.interp(sj[k], b.s, b.rough)) > ALIKE:
                continue  # Beside each other and not at one height: a bank or a wall is between them.
            if not tight and a.mode == b.mode == "rail":
                continue  # Two tracks side by side each have heights of their own.
            sigma = 0.01 if tight else 0.05 + 0.02 * d[k]
            out.append(Row(add(strips[i].row(si[k], float(ta[0])), strips[j].row(sj[k], float(tb[0]))), 0.0, sigma, not tight, "shared surface"))
    return out


def grounded(c, s):
    """Whether a corridor is on the ground at station `s` (not on a deck, nor under cover)."""
    if c.support is None or len(c.support) != len(c.s):
        return False
    return c.support[int(np.clip(np.round(s / c.line.length * (len(c.s) - 1)), 0, len(c.s) - 1))] == "ground"


def limits_of(found, strips, group, shapes, seen=None, fallback=None, cover=None):
    """[(weights, least, about)]: gradients, and the space each route needs under another.
    `seen(xy)`: how high the ground is from above, or NaN. `fallback(corridor, why)`: a route
    under another that is neither on its level nor a storey under it gets no room limit and
    is told so; without it, the window is refused. `cover` (`Cover`): under a route's cover
    what is seen from above tells nothing of it; the map does (the nearest street over it)."""
    out = []
    for c, st in zip(found, strips):
        g = c.grade or GRADE[c.mode]
        for s in np.arange(-st.shift % (st.step / 2), c.line.length, st.step / 2):  # (on the knots' own phase)
            r = st.row(s, slope=True)
            about = {"what": f"steepest gradient {g:.0%}", "route": c.id, "station": round(float(s), 1)}
            out += [(r, -g, about), ({k: -v for k, v in r.items()}, -g, about)]
        if st.cross:
            for s in np.arange(-st.cshift % (st.cross / 2), c.line.length + st.cross, st.cross / 2):
                s = min(float(s), c.line.length)
                r = add(st.row(s, 1.0), st.row(s, 0.0))
                about = {"what": f"steepest crossfall {LEAN:.0%}", "route": c.id, "station": round(s, 1)}
                out += [(r, -LEAN, about), ({k: -v for k, v in r.items()}, -LEAN, about)]
    crossings = {}
    over = {}
    for g, p in shapes:
        over[g] = shapely.union_all([over[g], p]) if g in over else p
    for p in over.values():
        shapely.prepare(p)
    for i, low in enumerate(found):
        s = np.arange(-strips[i].shift % 0.5, low.line.length, 0.5)
        axis = low.at(s)
        for side in (-low.need["half"], 0.0, low.need["half"]):
            a, b = low.at(np.maximum(s - 0.25, 0)), low.at(np.minimum(s + 0.25, low.line.length))
            u = (b - a) / np.maximum(np.hypot(*(b - a).T), 1e-9)[:, None]
            p = axis + side * np.column_stack([-u[:, 1], u[:, 0]])
            zl = np.interp(s, low.s, low.rough)
            roof = seen(p) if seen else np.full(len(p), np.nan)
            if cover is not None:
                roof[cover.at(low, p)] = np.nan
            by = {}
            for j, up in enumerate(found):
                if j == i or group[j] == group[i] or group[j] not in over or up.line.distance(low.line) > up.need["sheet"] + 4:
                    continue
                sj, tj, d = up.locate(p)
                zu = np.interp(sj, up.s, up.rough)
                hit = shapely.contains_xy(over[group[j]], *p.T) & (d < up.need["sheet"] + 4)
                for k in np.flatnonzero(hit):
                    by.setdefault((group[j], k), []).append((j, sj[k], tj[k], d[k], zu[k]))
            for (g, k), ups in by.items():
                # The surface is as high there as the nearest street on it (as Surface.at has it).
                near = min(ups, key=lambda u: u[3])
                if roof[k] - zl[k] > APART and near[3] > LANES:
                    # (Of streets on two levels beside it, the one whose paving is over it.)
                    near = min((u for u in ups if u[3] < found[u[0]].need["sheet"]), key=lambda u: abs(u[4] - roof[k]), default=near)
                rise = near[4] - zl[k]
                # (A footbridge is over whatever it passes over between its ends, as the map has
                # it, however high the two are before the fit; not over a route it comes down onto.)
                over_it = found[near[0]].mode == "walk" and not passes(found[near[0]], low)
                if rise <= SAME and not over_it:
                    continue
                if rise < APART and not over_it and grounded(low, s[k]) and grounded(found[near[0]], near[1]):
                    # (Two routes on the ground are beside each other there, one on a bank
                    # over the other, never one under the other: no room limit is asked.)
                    continue
                if rise < APART and not over_it:
                    why = f"{found[near[0]].id} is {rise:.1f} m over {low.id} at ({p[k][0]:.1f}, {p[k][1]:.1f}): neither one level nor two"
                    if fallback is None:
                        raise Unresolved(why)
                    fallback(low, why.split(" at (")[0] + ": neither one level nor two, so no room limit under it")
                    continue
                ups = [u[:4] for u in ups if abs(u[4] - near[4]) < SAME]
                w = np.array([blend(np.array(u[3]), found[u[0]].need["sheet"] + 4) for u in ups], float)
                w = w / w.sum() if w.sum() > 0 else np.full(len(ups), 1 / len(ups))
                row, need = {}, 0.0
                for v, (j, sj, tj, _) in zip(w, ups):
                    row = add(row, strips[j].row(sj, tj), v)
                    need += v * found[j].need["bed"]
                depth = max(found[u[0]].need["depth"] for u in ups)
                top = max(ups, key=lambda u: -u[3])[0]
                about = {"what": f"{low.mode} under {found[top].mode}: {low.free(s[k])} m free and {depth} m of structure", "route": low.id, "over": found[top].id,
                         "station": round(float(s[k]), 1), "at": np.round(p[k], 2).tolist()}
                out.append((add(row, strips[i].row(s[k], side)), low.free(s[k]) + depth + need + (SPARE if low.mode == found[top].mode == "road" else 0), about))
                crossings.setdefault((i, g), []).append(len(out) - 1)
    return out, crossings


def passes(walk, c):
    """Whether a footbridge comes down onto corridor `c` (one of its ends within `c`'s sheet of
    it) rather than passing over it."""
    return any(c.line.distance(shapely.Point(p)) < c.need["sheet"] for p in walk.at(np.array([0.0, walk.line.length])))


def voronoi(polygon, parts):
    """A polygon shared out between lines, each point to the nearest: {name: polygon}."""
    points, names = [], []
    for name, line in parts:
        for g in shapely.get_parts(line):
            c = shapely.get_coordinates(shapely.line_interpolate_point(g, np.arange(0, g.length + 1, 1.5)))
            points += list(c)
            names += [name] * len(c)
    if len({*names}) == 1:
        return {names[0]: polygon}
    points = np.array(points)
    _, keep = np.unique(np.round(points, 2), axis=0, return_index=True)
    points, names = points[keep], [names[k] for k in keep]
    tiles = shapely.get_parts(shapely.voronoi_polygons(shapely.multipoints(points), extend_to=polygon.envelope))
    # (GEOS can give a cell that crosses itself where points lie nearly on one circle, and a
    # union with it throws: such a cell is repaired to the polygons it outlines.)
    bad = ~shapely.is_valid(tiles)
    if bad.any():
        tiles[bad] = shapely.make_valid(tiles[bad], method="structure", keep_collapsed=False)
    tree = shapely.STRtree(shapely.points(points))
    out = {}
    for t in tiles:
        k = tree.query(t, predicate="contains")
        if len(k):
            out.setdefault(names[k[0]], []).append(t)
    return {n: shapely.union_all(v).intersection(polygon) for n, v in out.items()}


def spans(c, want, past=0.5):
    """The parts of a corridor's axis with a kind of support, as lines, and a bit past."""
    ok = np.isin(c.support, want)
    cut = np.flatnonzero(np.diff(np.r_[False, ok, False].astype(int)))
    s = c.s
    return [shapely.ops.substring(c.line, max(s[a] - past, 0), min(s[b - 1] + past, c.line.length)) for a, b in zip(cut[::2], cut[1::2])]


def off_level(c, seats):
    """The stretches of a corridor more than APART above or below the nearest of `seats`
    ([(corridor, line)]), as lines."""
    xy = c.at(c.s)
    best, z = np.full(len(xy), np.inf), np.zeros(len(xy))
    for o, line in seats:
        d = shapely.distance(line, shapely.points(xy))
        z = np.where(d < best, np.interp(o.locate(xy)[0], o.s, o.rough), z)
        best = np.minimum(best, d)
    off = np.abs(c.rough - z) > APART
    cut = np.flatnonzero(np.diff(np.r_[False, off, False].astype(int)))
    return [shapely.ops.substring(c.line, c.s[a], c.s[b - 1]) for a, b in zip(cut[::2], cut[1::2]) if b - a > 1]


def names_mode(found, group, g):
    return next(c.mode for c, k in zip(found, group) if k == g)


def columns(data, deck):
    """The surveyed columns under decks: small round or square outlines, one each."""
    out = []
    for l in data["lines"]:
        if l["kind"] in NO_EDGE:
            continue
        p = l["pts"][:, :2]
        if len(p) < 5 or np.hypot(*(p[0] - p[-1])) > 0.05:
            continue
        g = shapely.Polygon(p)
        if g.is_valid and 0.2 < g.area < 12 and 4 * np.pi * g.area / g.length ** 2 > 0.7 and shapely.intersects(deck, g) and not any(g.intersection(o).area > 0.5 * g.area for o in out):
            out.append(g)
    return out


WALL_LINES = ("wall", "building edge")  # surveyed line kinds a step on which is a wall
KERB_LINES = ("transport edge",)         # ... and a kerb: the edge of a road, a pavement, a bed, ...
ON_LINE = 0.25  # m: a step this near a surveyed line, along most of it, stands on it
BY_HEIGHT = 0.5  # m: and the line's height is within this of the step's foot to its top


def crest(lines):
    """`compile_`'s crest: the surveyed line a step stands on, by its kind, and so what the
    step is: on a wall line (a wall's or a building's edge) a wall, whatever its rise; on a
    transport edge a kerb, however low or high a kerb it is, up to a wall's rise (Faces'
    STEP: the survey has no kerb class of its own, a transport edge is only the edge of a
    road, pavement or bed, and where one runs along the top or foot of a bank or a wall the
    reader has no line of, 030202 or 016804, the step there is that wall); a wall where both
    run. A line stands on a step if, at 2 of 3 points along it, it runs within ON_LINE in
    plan and its surveyed height (where it has one) lies between the step's foot and top,
    BY_HEIGHT either way: a deck's edge over a step below it is not the step's line. Returns
    (line, drawn as) or None. No LiDAR."""
    trees = {}
    for look, kinds in (("wall", WALL_LINES), ("kerb", KERB_LINES)):
        seg = [(p[k], p[k + 1]) for l in lines if l["kind"] in kinds and l["kind"] not in NO_EDGE
               for p in [l["pts"]] for k in range(len(p) - 1) if np.hypot(*(p[k + 1, :2] - p[k, :2])) > 1e-6]
        if seg:
            ends = np.array(seg, float)
            trees[look] = (shapely.STRtree(shapely.linestrings(ends[:, :, :2])), ends)

    def on(a, b, z0, z1):
        if not trees:
            return None
        a, b = np.asarray(a, float), np.asarray(b, float)
        q = a + np.array([0.25, 0.5, 0.75])[:, None] * (b - a)
        lo, hi = float(np.min(z0)) - BY_HEIGHT, float(np.max(z1)) + BY_HEIGHT
        for line in ("wall", "kerb"):
            if line not in trees:
                continue
            tree, ends = trees[line]
            i, k = tree.query(shapely.points(q), predicate="dwithin", distance=ON_LINE)
            if len(np.unique(i)) < 2:
                continue
            p0, p1 = ends[k, 0], ends[k, 1]
            d = p1[:, :2] - p0[:, :2]
            t = np.clip(((q[i] - p0[:, :2]) * d).sum(1) / (d * d).sum(1), 0, 1)
            z = p0[:, 2] + t * (p1[:, 2] - p0[:, 2])
            ok = ~np.isfinite(z) | ((z >= lo) & (z <= hi))
            if len(np.unique(i[ok])) >= 2:
                return line, "kerb" if line == "kerb" and float(np.max(np.asarray(z1) - np.asarray(z0))) < STEP else "wall"
        return None
    return on


def crests(r, out):
    """The steps `compile_` made in `out` (metres), by the surveyed line they stand on: a
    wall line; a kerb line, drawn a kerb, and drawn a wall (a wall's rise on a transport
    edge); and none (drawn by their rise: the plan's "unsupported step"), all of them and
    those rising 0.2-0.7 m, with the place of the largest of those."""
    told = {"wall m": 0.0, "kerb m": 0.0, "kerb line wall m": 0.0, "none m": 0.0, "none 0.2-0.7 m": 0.0, "none at": None}
    worst = 0.0
    for line, kind, m, rise, mid in getattr(r.mesh, "steps", ()):
        if not out.contains(shapely.Point(mid)):
            continue
        if line == "wall":
            told["wall m"] += m
        elif line == "kerb":
            told["kerb m" if kind == "kerb" else "kerb line wall m"] += m
        else:
            told["none m"] += m
            if 0.2 <= rise <= 0.7:
                told["none 0.2-0.7 m"] += m
                if m * rise > worst:
                    worst, told["none at"] = m * rise, [round(float(mid[0]), 1), round(float(mid[1]), 1)]
    return {k: round(v, 1) if isinstance(v, float) else v for k, v in told.items()}


UNDER = 30.0  # degrees: the least a mapped way turns from a route it crosses to be crossing it, not running along it


def clear_of(c, line, crossing, match=None):
    """The stretch `line` of a route on a mapped deck, less where a mapped way crosses under it
    (as `beneath` has what is below a deck: not a bridge itself, at a lower layer than the
    deck, not one of the route's own ways), as wide as that way and CLEARANCE beside it: there
    the deck is a structure, whatever the survey has round it. The pieces left that reach
    either end of the stretch, 3 m or longer."""
    tree, ways = crossing
    axes = (match or {}).get("axes", {})
    own = set(c.sources) | {w for a in c.sources for w in axes.get(a, {})}
    tags = {w["id"]: w["tags"] for w in ways}
    top = max([1] + [C.layer(tags[w]) for w in own if w in tags and (tags[w].get("bridge", "no") != "no" or C.layer(tags[w]) > 0)])
    cut = []
    for k in tree.query(line, predicate="crosses"):
        w = ways[k]
        t = w["tags"]
        if w["id"] in own or t.get("bridge", "no") != "no" or C.layer(t) >= top:
            continue
        g = tree.geometries[k]
        for p in shapely.get_parts(g.intersection(line)):
            if p.geom_type != "Point":
                continue
            a, b = (shapely.get_coordinates(shapely.line_interpolate_point(q, [max(shapely.line_locate_point(q, p) - 0.5, 0), min(shapely.line_locate_point(q, p) + 0.5, q.length)])) for q in (line, g))
            u, v = np.diff(a, axis=0)[0], np.diff(b, axis=0)[0]
            if abs(u @ v) < np.cos(np.radians(UNDER)) * np.hypot(*u) * np.hypot(*v):
                cut.append(g.buffer(C.deck_half(t) + CLEARANCE))
    if not cut:
        return [line]
    ends = shapely.MultiPoint(shapely.get_coordinates(line)[[0, -1]])
    rest = line.difference(shapely.union_all(cut))
    return [q for q in shapely.get_parts(shapely.line_merge(rest) if rest.geom_type == "MultiLineString" else rest)
            if q.geom_type == "LineString" and q.length >= 3 and q.distance(ends) < 0.01]


def polygons_of(g):
    return [p for p in shapely.get_parts(g) if p.geom_type == "Polygon" and p.area > 1e-4]


CLEARANCE = 0.5  # m beside what is under a deck that is open with it
ALONG = 30.0     # m along a way under a deck, past the deck, in which its ends and joins give its height


def below_deck(w, poly, s, profiles, lines, ground=None):
    """The height of a mapped way with no profile of its own under deck `s` (outline `poly`),
    from the survey and the map, never LiDAR (owner, 23 December): the routes it runs on or
    joins (their running surface where it is on their carriageway, on the ground), and the survey's surveyed
    level-0 edges along it past the deck (`lines`: [n, 3]), within ALONG; and only where
    neither has anything, the open ground it lies on past the deck (`ground(xy)`: NaN in a building, under
    cover or another deck, where none is read; for a way below the ground, a bore, that is
    the open ground over it, which is what is under the deck). No LiDAR is read under the
    deck. Under the deck only what is lower than its underside counts. Between them it is
    straight, past them level. A function of points, or None where nothing gives one."""
    g = shapely.LineString(w["pts"][:, :2])
    st = np.r_[np.arange(0, g.length, 1.0), g.length]
    xy = shapely.get_coordinates(shapely.line_interpolate_point(g, st))
    inside = shapely.intersects_xy(poly, *xy.T)
    if not inside.any():
        return None
    near = (st >= st[inside].min() - ALONG) & (st <= st[inside].max() + ALONG)
    st, xy, inside = st[near], xy[near], inside[near]
    z = np.full(len(xy), np.nan)
    open_ = ground(xy) if ground is not None else np.full(len(xy), np.nan)
    for p in profiles:
        if any(p is m for m in s.members) or p.c.line.distance(shapely.MultiPoint(xy)) > p.need["half"]:
            continue
        sp, tp, d = p.c.locate(xy)
        on = (d <= p.need["half"]) & np.isnan(z)
        if p.c.support is not None and len(p.c.support):
            # (On it where it is on the ground: not a deck that crosses over it.)
            on &= np.asarray(p.c.support, object)[np.clip(np.searchsorted(p.c.s, sp), 0, len(p.c.s) - 1)] == "ground"
        z[on] = p.running(sp[on], tp[on]) - p.bed
    if len(lines):
        from scipy.spatial import cKDTree
        d, k = cKDTree(lines[:, :2]).query(xy, distance_upper_bound=1.5)
        # (Past the deck, in the open: under it, or under another deck or a roof, an edge may
        # be an abutment's, a ramp's, or anything's.)
        ok = np.isfinite(d) & np.isnan(z) & ~inside & np.isfinite(open_)
        z[ok] = lines[k[ok], 2]
    # (Only where neither has anything: the open ground past the deck, its ends there, or over
    # a bore. Owner, 23 December.)
    if not (np.isfinite(z) & (z < s.at(xy) - s.depth - 0.5)).any():
        z[~inside] = open_[~inside]
    # (Only what is lower than the deck's underside: not the top of an abutment, nor the deck's own.)
    z[~(z < s.at(xy) - s.depth - 0.5)] = np.nan
    known = np.isfinite(z)
    if not known.any():
        return None
    at, h = st[known], z[known]
    return lambda q, g=g, at=at, h=h: np.interp(shapely.line_locate_point(g, shapely.points(np.asarray(q, float).reshape(-1, 2))), at, h)


def joined(w, walks):
    """Whether mapped way `w` meets a footbridge (`walks`) only where it ends: it goes on through
    its end (the footbridge branches off it there), and crosses none between its ends."""
    g = shapely.LineString(w["pts"][:, :2])
    met = False
    for c in walks:
        if g.distance(c.line) >= C.JOIN:
            continue
        x = shapely.get_coordinates(g.intersection(c.line))
        s = shapely.line_locate_point(c.line, shapely.points(x)) if len(x) else np.zeros(0)
        if ((s > C.END) & (s < c.line.length - C.END)).any():
            return False
        met = met or min(g.distance(shapely.Point(p)) for p in c.at(np.array([0.0, c.line.length]))) < C.JOIN
    return met


def beneath(data, decks, profiles, out, match=None, ground=None, surfaces=None):
    """The under-deck rule (owner, 23 December: E1). Under a deck (a survey surface over the
    ground, or a mapped bridge) the ground stays at the deck, solid, unless the survey or the
    map puts something below it at that place: a route its solved heights put lower than the
    deck by APART or more; another surface (`surfaces`: [(surface, outline)]) under its underside; a mapped way of any other kind (a path, steps) under
    cover, below the ground, or at a lower layer than the deck and not a bridge itself; a
    surface the survey has for traffic on the ground under one of its upper surfaces; or, for
    water, which the records do not have, the survey's own bridge outline (its structure: a
    river or a valley is under it, not an embankment). Only there is the deck open, as wide as
    what is below and CLEARANCE beside it. Neither LiDAR
    nor anything read from it is used. The route on the deck is not changed: only what is under
    it. A route's own ways are its sources and the mapped track `match` (`corridors.matched`)
    puts on its survey axes: a deck's own track, by any id, is never what is below it.
    A mapped way below with no profile of its own has its height there from the survey and the
    map (`below_deck`); where nothing gives one, the deck stays solid over it, and that is told,
    never dropped. A route the map puts below a deck (a lower layer, under cover, below the
    ground) that its solved heights put within APART of it is told too.
    Returns [(surface, solid, open)] for each deck; what of each deck's routes in `out` is over
    open space (a bridge) and over solid ground (an embankment), in metres; [(footprint,
    height(xy))] of the ways below with their heights; and what is told: [{way, deck, m, at,
    why}]."""
    axes = (match or {}).get("axes", {})
    own = lambda c: set(c.sources) | {w for a in c.sources for w in axes.get(a, {})}
    # (The records' ways are streets, paths and tracks: no waterways, which they do not have.)
    ways = [w for w in data["ways"] if len(w["pts"]) > 1 and (w["tags"].get("highway") or w["tags"].get("railway"))]
    routed = {w for p in profiles for w in own(p.c)}
    survey = data["aloft"] if "aloft" in data else C.aloft(data)
    lower = shapely.union_all([C.polygon(a) for a in data["areas"] if a["level"] == 0 and a["kind"] in C.UNDER_DECK])
    lower = lower.intersection(survey).buffer(-0.5).buffer(0.5) if not lower.is_empty and not survey.is_empty else shapely.Polygon()
    structures = shapely.union_all([C.polygon(a) for a in data["areas"] if a["level"] > 0 and a["kind"] == "bridge"])
    lower = shapely.union_all([lower, structures])
    bridge = lambda t: t.get("bridge", "no") != "no"
    # (Each mapped way that is not a route, as wide as it is and CLEARANCE beside it.)
    feet = []
    for w in ways:
        if w["id"] not in routed:
            g = C.shape(w)
            feet.append((w, g.buffer(CLEARANCE) if g is not None else shapely.LineString(w["pts"][:, :2]).buffer(C.deck_half(w["tags"]) + CLEARANCE)))
    tree = shapely.STRtree([f for _, f in feet]) if feet else None
    told, made, floors, unknown = [], [], [], []
    seen = [l["pts"] for l in data["lines"] if l["level"] == 0 and l["kind"] == "transport edge" and len(l["pts"])]
    seen = np.vstack(seen) if seen else np.empty((0, 3))
    seen = seen[np.isfinite(seen[:, 2])]
    lowered = lambda t: C.roofed(t) or C.below(t)
    tags = {w["id"]: w["tags"] for w in ways}
    for s, poly in decks:
        mine = {w for m in s.members for w in own(m.c)}
        # (A deck is at least a storey up: the layer of the highest bridge or raised way on it.)
        top = max([1] + [C.layer(w["tags"]) for w in ways if w["id"] in mine and (bridge(w["tags"]) or C.layer(w["tags"]) > 0)])
        parts = [(lower.intersection(poly), None)] if not lower.is_empty else []
        # (Another surface under this one, a deck or on the ground, under its underside: a
        # track field under a road bridge. The build stacks the two there.)
        for s2, poly2 in (surfaces if surfaces is not None else decks):
            if s2 is s or not poly2.intersects(poly):
                continue
            both = poly2.intersection(poly)
            if both.area < 1.0:
                continue
            x0, y0, x1, y1 = both.bounds
            gx, gy = np.meshgrid(np.arange(x0 + 0.5, x1, 1.0), np.arange(y0 + 0.5, y1, 1.0))
            pts = np.column_stack([gx.ravel(), gy.ravel()])
            pts = pts[shapely.contains_xy(both, *pts.T)] if len(pts) else pts
            if len(pts):
                low = s.at(pts) - s.depth - s2.at(pts) > 0.05
                if low.any():
                    parts.append((shapely.MultiPoint(pts[low]).buffer(0.75, cap_style="square").intersection(both), None))
        wide = {}
        for p in profiles:
            reach = max(p.need["sheet"] / 2, p.need["half"]) + CLEARANCE
            if any(p is m for m in s.members) or p.c.line.distance(poly) > reach:
                continue
            if reach not in wide:
                wide[reach] = poly.buffer(reach)
            piece = p.c.line.intersection(wide[reach])
            pts = np.vstack([shapely.get_coordinates(shapely.line_interpolate_point(q, np.arange(0, q.length + 0.5, 1.0))) for q in shapely.get_parts(piece) if q.geom_type == "LineString"] or [np.empty((0, 2))])
            if not len(pts):
                continue
            sp, tp, _ = p.c.locate(pts)
            low = s.at(pts) - p.running(sp, tp) > APART
            if low.any():
                parts.append((shapely.MultiPoint(pts[low]).buffer(reach), p))
            # (One the map puts below, solved as high as the deck: told, the deck kept solid.)
            under = [w for w in own(p.c) if w in tags and (lowered(tags[w]) or C.layer(tags[w]) < top and not bridge(tags[w]))]
            # (Not one solved over the deck by APART or more: that is over it, not under it.)
            on = shapely.contains_xy(poly, *pts.T) & ~low & (p.running(sp, tp) - s.at(pts) <= APART)
            if under and on.sum() >= 2 and not set(own(p.c)) & mine:
                unknown.append({"way": p.c.id, "deck": s.name, "m": float(on.sum()), "at": np.round(pts[on].mean(0), 1).tolist(),
                                "why": f"the map puts it under {s.name}, but it is solved within {APART} m of the deck: kept solid"})
        # (A way that goes on from a footbridge, from its end or from its side (steps down off
        # it), is joined to it, where it comes down: not below it.)
        walks = shapely.union_all([m.c.line for m in s.members if m.c.mode == "walk"])
        for k in (tree.query(poly, predicate="intersects") if tree is not None else ()):
            w, foot = feet[k]
            t = w["tags"]
            if w["id"] in mine:
                continue
            if not walks.is_empty and (shapely.distance(walks, shapely.points(w["pts"][[0, -1], :2])).min() < C.JOIN or joined(w, [m.c for m in s.members if m.c.mode == "walk"])):
                continue
            if C.roofed(t) or C.below(t) or (C.layer(t) < top and not bridge(t)):
                f = below_deck(w, poly, s, profiles, seen, ground)
                if f is None:
                    # (Nothing says how high it is: solid, and told.)
                    piece = shapely.LineString(w["pts"][:, :2]).intersection(poly)
                    if piece.length > 0:
                        unknown.append({"way": w["id"], "deck": s.name, "m": round(piece.length, 1), "at": np.round(shapely.get_coordinates(piece.centroid)[0], 1).tolist(),
                                        "why": f"under {s.name} with nothing in the survey or the map to give its height: kept solid"})
                    continue
                parts.append((foot, None))
                floors.append((foot.intersection(poly), f))
        made += [(g.intersection(poly), p) for g, p in parts if not g.is_empty]
    out_ = []
    for s, poly in decks:
        mine = {w for m in s.members for w in own(m.c)}
        # (What is below one deck is below any other over it too, but the deck's own routes.)
        hollow = shapely.union_all([g for g, p in made if p is None or not any(p is m for m in s.members)]).intersection(poly) if made else shapely.Polygon()
        out_.append((s, poly.difference(hollow), hollow))
        # (What of its routes is carried over which, inside the output.)
        bridge_m = embankment_m = 0.0
        for m in s.members:
            c = m.c
            xy = c.at(c.s)
            ds = np.gradient(c.s) if len(c.s) > 1 else np.zeros(len(c.s))
            here = shapely.contains_xy(poly, *xy.T) & shapely.contains_xy(out, *xy.T)
            open_ = shapely.contains_xy(hollow, *xy.T) if not hollow.is_empty else np.zeros(len(xy), bool)
            bridge_m += float(ds[here & open_].sum())
            embankment_m += float(ds[here & ~open_].sum())
        if bridge_m + embankment_m > 0:
            told.append({"deck": s.name, "routes": sorted(mine), "bridge m": round(bridge_m, 1), "embankment m": round(embankment_m, 1),
                         "surveyed": bool(poly.intersection(survey).area > 1.0) if not survey.is_empty else False})
    # (One way under two decks over each other is told once.)
    once = {}
    for u in unknown:
        once.setdefault(u["way"], u)
    return out_, told, [(g, f) for g, f in floors if not g.is_empty], list(once.values())


def solid_gap(beneath, ground, out, step=1.0):
    """Over every deck's solid area (`beneath`: [(surface, solid, open)]) in `out`, on a grid
    `step` apart: the highest ground one stands on (`ground`: triangles [n, 3, 3]) against the
    deck's own height there (what the land is pinned to): its square metres, those more than
    0.05 m off and with no ground at all, the largest and 95th percentile |ground - deck|,
    and where the largest is."""
    told = {"solid m2": 0.0, "solid off m2": 0.0, "solid missing m2": 0.0, "solid max": 0.0, "solid p95": 0.0, "solid at": None}
    t = np.asarray(ground, float).reshape(-1, 3, 3)
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    n = np.cross(b - a, c - a)
    det = n[:, 2]
    up = np.abs(det) / np.maximum(np.linalg.norm(n, axis=1), 1e-12) >= 0.5
    t, a, b, c, det = t[up], a[up], b[up], c[up], det[up]
    tree = shapely.STRtree(shapely.polygons(t[:, :, :2])) if len(t) else None
    gap, where, missing = [], [], 0
    for s, solid, _ in beneath:
        q = solid.intersection(out) if not solid.is_empty else solid
        if q.is_empty:
            continue
        x0, y0, x1, y1 = q.bounds
        gx, gy = np.meshgrid(np.arange(np.floor(x0 / step) * step + step / 2, x1, step), np.arange(np.floor(y0 / step) * step + step / 2, y1, step))
        xy = np.column_stack([gx.ravel(), gy.ravel()])
        xy = xy[shapely.contains_xy(q, *xy.T)] if len(xy) else xy
        if not len(xy):
            continue
        deck = s.at(xy)
        k = np.isfinite(deck)
        xy, deck = xy[k], deck[k]
        top = np.full(len(xy), -np.inf)
        if tree is not None:
            i, j = tree.query(shapely.points(xy), predicate="intersects")
            x, y = xy[i, 0], xy[i, 1]
            u = ((x - a[j, 0]) * (c[j, 1] - a[j, 1]) - (c[j, 0] - a[j, 0]) * (y - a[j, 1])) / det[j]
            v = ((b[j, 0] - a[j, 0]) * (y - a[j, 1]) - (x - a[j, 0]) * (b[j, 1] - a[j, 1])) / det[j]
            np.maximum.at(top, i, a[j, 2] + u * (b[j, 2] - a[j, 2]) + v * (c[j, 2] - a[j, 2]))
        seen = np.isfinite(top)
        missing += int((~seen).sum())
        gap.append(top[seen] - deck[seen])
        where.append(xy[seen])
    gap = np.concatenate(gap) if gap else np.zeros(0)
    area = step * step
    told.update({"solid m2": round((len(gap) + missing) * area, 1), "solid missing m2": round(missing * area, 1),
                 "solid off m2": round(float((np.abs(gap) > 0.05).sum()) * area, 1)})
    if len(gap):
        k = int(np.argmax(np.abs(gap)))
        told.update({"solid max": round(float(np.abs(gap[k])), 3), "solid p95": round(float(np.percentile(np.abs(gap), 95)), 3),
                     "solid at": np.round(np.concatenate(where)[k], 1).tolist()})
    return told


def embanked(r, out, step=1.0):
    """On each deck's embankment (where `beneath` has it solid), the ground one stands on (the
    payload's level 0: `payload.ground_floor`) against the deck's own floor, at the stations of
    the deck's routes in `out` (1 m apart): {"stations", "missing" (no ground at all: the game
    would take another's), "max" |ground - deck|, "p95", "above" (the most the ground stands
    over the deck)}; they must coincide (owner, 23 December). And by the mesh, not the rule, of
    all the deck's stations: "bridge m" (the ground more than 0.05 m under the deck) and
    "embankment m" (at it). And over the whole of each deck's solid area in `out`, not only
    under its routes (`solid_gap`): "solid m2", "solid off m2" (the ground more than 0.05 m
    from the deck), "solid missing m2" (no ground), "solid max", "solid p95", "solid at"."""
    from .oracle import Mesh
    from .payload import ground_floor
    told = {"stations": 0, "missing": 0, "max": 0.0, "p95": 0.0, "above": 0.0, "bridge m": 0.0, "embankment m": 0.0}
    floors = [k for k, l in enumerate(r.mesh.level) if l is not None and l > 0]
    if not floors or not getattr(r, "beneath", None):
        return told
    ground = ground_floor(r.mesh)
    told.update(solid_gap(r.beneath, ground, out, step))
    g, d = Mesh(ground, [0] * len(ground)), Mesh(np.asarray(r.mesh.t, float)[floors], [0] * len(floors))
    gap, missing, open_, shut = [], 0, 0.0, 0.0
    for s, solid, hollow in r.beneath:
        for m in s.members:
            c = m.c
            xy = c.at(np.arange(0, c.line.length, step))
            k = shapely.contains_xy(out, *xy.T) & shapely.contains_xy(shapely.union_all([solid, hollow]), *xy.T)
            on = (shapely.contains_xy(solid, *xy.T) & ~shapely.intersects_xy(hollow.buffer(0.5), *xy.T)) if not solid.is_empty else np.zeros(len(xy), bool)
            for (x, y), h, rule in zip(xy[k], s.at(xy[k]) if k.any() else [], on[k]):
                top = [v for v, _ in d.heights(x, y)]
                if not top:
                    continue
                deck = min(top, key=lambda v: abs(v - h))
                low = [v for v, _ in g.heights(x, y)]
                z = max(low) - deck if low else None
                if z is not None and abs(z) <= 0.05:
                    shut += step
                else:
                    open_ += step
                if rule:
                    if z is None:
                        missing += 1
                    else:
                        gap.append(z)
    gap = np.array(gap)
    told.update({"stations": int(len(gap)) + missing, "missing": missing, "bridge m": round(open_, 1), "embankment m": round(shut, 1)})
    if len(gap):
        told.update({"max": round(float(np.abs(gap).max()), 3), "p95": round(float(np.percentile(np.abs(gap), 95)), 3), "above": round(float(max(gap.max(), 0)), 3)})
    return told


# A line of the survey's over the ground (a deck's edge or outline) whose vertices lie on one
# straight grade for GRADED_RUN m or more, to within GRADED_TOL (the survey's rounding, a
# centimetre each way), has had its heights filled in between two that were measured (the deck
# of Palackého most: 109 vertices on one grade from abutment to abutment, 0.4-1.6 m under the
# deck). It is told by a surveyed axis's own heights on the deck: a vertex of one nearer than
# GRADED_NEAR to the run, off its grade by more than GRADED_OFF and less than SAME (further off,
# it is on another level). Then the run's inner vertices are no heights. A deck with no axis on
# it, or one that agrees with its grade, keeps every height its lines have. (Vertices less than
# GRADED_JOIN apart, a jog at a pier, are one place. From the survey only; never LiDAR.)
GRADED_TOL, GRADED_RUN, GRADED_JOIN = 0.02, 100.0, 3.0
GRADED_NEAR, GRADED_OFF = 8.0, 0.15


def contradicted(run, axes):
    """Whether a surveyed axis's own heights (`axes`: DI vertices, [n, 3]) beside the inside of
    `run` (a line's vertices on one grade) lie off its grade (GRADED_OFF to SAME)."""
    if axes is None or not len(axes):
        return False
    line = shapely.LineString(run[:, :2])
    pts = shapely.points(axes[:, :2])
    near = shapely.distance(line, pts) < GRADED_NEAR
    if not near.any():
        return False
    s = shapely.line_locate_point(line, pts[near])
    inside = (s > 1.0) & (s < line.length - 1.0)
    if not inside.any():
        return False
    at = np.r_[0, np.cumsum(np.hypot(*np.diff(run[:, :2], axis=0).T))]
    grade = np.interp(s[inside], at, run[:, 2])
    off = np.abs(axes[near][inside, 2] - grade)
    return bool(((off > GRADED_OFF) & (off < SAME)).any())


def ungraded(p, axes=None):
    """A line's vertices [n, 3] with the inner ones of each run graded in (above) as no height."""
    p = np.array(p, float)
    ok = np.flatnonzero(np.isfinite(p[:, 2]))
    if len(ok) < 4:
        return p
    q = p[ok]
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(q[:, :2], axis=0).T))]
    g = [0]
    for k in range(1, len(q)):
        if s[k] - s[g[-1]] >= GRADED_JOIN:
            g.append(k)
    i = 0
    while i < len(g) - 2:
        j = i + 2
        best = None
        while j < len(g):
            a, b = g[i], g[j]
            mid = np.arange(a + 1, b)
            line = np.interp(s[mid], [s[a], s[b]], [q[a, 2], q[b, 2]])
            if len(mid) and np.abs(q[mid, 2] - line).max() > GRADED_TOL:
                break
            best = j
            j += 1
        if best is not None and s[g[best]] - s[g[i]] >= GRADED_RUN and best - i >= 3 and contradicted(q[g[i]:g[best] + 1], axes):
            p[ok[g[i] + 1:g[best]], 2] = np.nan
            i = best
        else:
            i += 1
    return p


def solve_window(data, output, log=print, transport_only=False, fixed=None):
    """`fixed`: transport decided by tiles solved before (terrain3/spikes/pinned.py): its
    `shifts(corridor, SHAPE)` puts each strip's knots on global stations and its
    `values(found, strips)` gives {unknown: value} that `fit.solve` eliminates."""
    r = Result()
    t0 = time.perf_counter()
    r.ms = {}

    def lap(name):
        nonlocal t0
        t = time.perf_counter()
        r.ms[name] = round(1000 * (t - t0))
        t0 = t
    # (A deck's line graded in between two measured heights, told by a surveyed axis on it:
    # `ungraded`.)
    data = dict(data)
    axes = np.concatenate([q["pts"][np.isfinite(q["pts"][:, 2])] for q in data["rails"] if len(q["pts"])] or [np.empty((0, 3))])
    data["lines"] = [{**l, "pts": ungraded(l["pts"], axes)} if l["level"] > 0 else l for l in data["lines"]]
    out = shapely.union_all([shapely.box(*b) for b in output])
    near = out.buffer(MARGIN)
    # (No LiDAR is read on or under a deck, in a survey building, on or under a survey surface
    # over the ground, or under ground-level cover, as a height or to tell anything by, nor
    # from beside them: E1, and the O2 roof streets' own.)
    hide = C.unread(data)
    lidar, areas = C.Lidar(data["lidar"], hide=hide), C.Areas(data)
    data, r.roofed = C.grounded(dict(data), lidar)
    areas = C.Areas(data)
    r.misread = C.misread(data, lidar)
    found, r.ledger = C.routes(data)
    match = C.matched(data)  # (which mapped track is on which surveyed axis, one to one)
    # Where LiDAR has a roof over a corridor: never read there, as a height or to tell by.
    cover = C.Cover(data, areas, match, lidar)
    r.roofs = C.classify(found, data, lidar, areas, cover)
    # Every surface the survey has over the ground (but a building) is a deck: LiDAR has what
    # is under it, never it, and is not read there, nor to tell anything by. (The roofs
    # `grounded` has put on the ground's level are in survey buildings: `cover.houses`.)
    over = shapely.union_all([areas.union("aloft", 1), *(g for (kind, level), gs in areas.by.items() if kind == "rail" and level > 0 for g in gs)]).buffer(1.5)
    # (And every mapped deck, whole, whatever the survey has of it: a bridge, a way over a
    # covered way. Owner, 23 December: E1, E3.)
    aloft = shapely.union_all([over, C.aloft(data), C.under_decks(data)])
    # (And under a roof at the ground's level: a covered way, a building passage.)
    roofs = C.floored(data)
    blind_ = shapely.union_all([aloft, cover.houses, roofs])
    shapely.prepare(blind_)
    by_deck = over.buffer(4)
    shapely.prepare(over), shapely.prepare(by_deck)
    C.hidden(found, lidar, over, cover)
    r.traced = trace(found, data, lidar, over, areas.union("aloft", 1), areas.union("road", 0), cover)
    blind = C.observe(found, data, lidar, areas, match, cover)
    # The mapped tracks no surveyed axis is on: service track, and running track off its axis.
    more, ledger, r.absent, lost = C.unsurveyed(found, data, lidar, over, areas, match, cover)
    found += more
    blind += lost
    r.ledger.update(ledger)
    # (From here on, what tells routes and levels apart never reads LiDAR under a roof.)
    C.settle(found, cover)
    r.touch = C.touching(found)
    lap("evidence")
    for c in blind:
        said = f"not drawn: {c.why}" if c.status == "not drawn" else f"UNRESOLVED: {c.unknown or 'too few heights on it'}"
        for w in c.sources:
            r.ledger[w] = said
        on_axis(c, r.ledger, said.replace(": ", f": on {c.id}, ", 1), match)
    # A blind route, track or street, that no fallback could solve, is refused on its own:
    # told (`status`, "blind", with its metres; a fault), not drawn, and the window solved
    # without it. Nothing is dropped without a word.
    r.blind = C.told([c for c in blind if c.status != "not drawn"], out)
    # What each group of corridors on a level covers in plan. Settled before the heights:
    # it says where one route is under another.
    here = [i for i, c in enumerate(found) if c.line.intersects(near)]
    group, ties = groups(found, r.touch, near), []
    whole, which = found, C.tangled(found, group, near)
    while which:
        found, ties = C.cut(whole, which)
        r.touch = C.touching(found)
        group = groups(found, r.touch, near)
        # Two levels can still be one surface by way of a street that is on both.
        more = {i for i, c in enumerate(whole) if (c.support != "ground").any() and c.mode != "rail"} - which
        if not more or not C.tangled(found, group, near, gaps=False):
            break
        which |= more
    if which:
        here = [i for i, c in enumerate(found) if c.line.intersects(near)]
    names = sorted({group[i] for i in here})

    def rough(g, xy):
        """A group's height before the fit: its nearest corridor's (`group_rough`)."""
        return group_rough(found, here, group, g, xy)
    def nearest(g, xy, seen):
        """`rough`, but beside the streets of a group that is on two levels, of the one as
        high as the ground is seen (`group_nearest`)."""
        return group_nearest(found, here, group, g, xy, seen)
    ground, decks, assumed = [], [], []

    def level_with(g, piece):
        """`piece` of open paving less what lies at another height than the street nearest to
        it: a terrace beside a ramp, or what is on a tunnel's roof. That is land."""
        out = []
        for _, part in faces.cut(piece):
            out += polygons_of(level_in(g, part))
        return shapely.union_all(out, grid_size=0.01)

    def level_in(g, piece):
        x0, y0, x1, y1 = piece.bounds
        x, y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        p = np.column_stack([x.ravel(), y.ravel()])
        # (Beside a deck LiDAR is on its way down from it.)
        p = p[shapely.contains_xy(piece, *p.T) & ~shapely.contains_xy(by_deck, *p.T)]
        # (Nor under a roof over any of its streets: LiDAR has the roof there.)
        for i in here if len(p) else ():
            if group[i] == g:
                p = p[~cover.at(found[i], p)]
        clear = shapely.distance(faces.walls, shapely.points(p)) > CLEAR if len(p) else np.zeros(0, bool)
        p = p[clear] if clear.any() else p
        all_ = len(p)
        p = p[np.abs(lidar.at(p) - nearest(g, p, lidar.at(p))) > SAME] if len(p) else p
        # (Between two walls it is on one level or the other, as a whole.)
        if len(p) > 0.8 * all_ > 0:
            return shapely.Polygon()
        if len(p) < 4 or len(p) < 0.1 * all_:
            return piece
        off = shapely.union_all(shapely.box(p[:, 0] - 0.5, p[:, 1] - 0.5, p[:, 0] + 0.5, p[:, 1] + 0.5))
        off = off.buffer(-0.45).buffer(0.5, join_style="mitre")
        off = shapely.union_all([q for q in shapely.get_parts(off) if q.area > 3]).simplify(0.8)
        return piece.difference(off)
    window = near.buffer(-MARGIN + 6)  # a little past the output, for its edges
    # (Nor does it see the ground in a slot between two decks.)
    dark = shapely.union_all([over.buffer(C.SLOT / 2).buffer(-C.SLOT / 2), aloft])
    faces = Faces(data, lidar, window, shapely.union_all([dark, roofs]))
    r.faces = faces  # (read only: the patches and walls, for terrain3/spikes/reach.py)

    def share(kinds, level, support, family, whole):
        """Each surveyed surface to the group whose traffic is on it."""
        used = {g: [] for g in names}
        for kind in kinds:
            # (Street polygons are cut wherever a deck's edge passes over them. A formation's
            # edge is where one level ends and another begins, so those stay apart.)
            pieces = areas.of(kind, level) if family == "rail" or level else polygons_of(shapely.union_all(areas.of(kind, level), grid_size=0.01))
            for area in pieces:
                area = area.intersection(window)
                if area.is_empty or area.area < 0.01:
                    continue
                parts, longer, seats = [], [], []
                for i in here:
                    c = found[i]
                    # (Track the survey has no axis for is given the bed it needs, not its formation.)
                    if (c.mode == "rail") != (family == "rail") or c.status == "unsurveyed":
                        continue
                    # Each stretch on its own: a bridge is over one part of a street and
                    # comes down onto another.
                    for line in shapely.get_parts(shapely.line_merge(c.line.intersection(area.buffer(0.01)))):
                        if line.geom_type != "LineString" or line.length < (3 if level == 0 else 0.5):
                            continue
                        mid = shapely.get_coordinates(shapely.line_interpolate_point(line, np.linspace(0.02, 0.98, 15), normalized=True))
                        s = c.locate(mid)[0]
                        on = c.support[np.clip(np.round(s / max(c.line.length, 1e-9) * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1)]
                        if np.isin(on, support).mean() >= 0.5:
                            parts.append((group[i], line))
                            seats.append((c, line))
                        elif level == 0 and family != "rail" and (on == "deck").mean() >= 0.5 and not shapely.intersects_xy(top, *mid.T).any():
                            longer += [(i, q) for q in clear_of(c, line, crossing, match)]
                if not parts:
                    continue
                if family == "rail" and level == 0:
                    # Railway land is a running surface only on its tracks' beds: a yard's
                    # polygon goes on over banks, roads and buildings at other heights.
                    # (Over a route that passes under it, it is that route's roof, as it was.)
                    under = [q.buffer(found[i].need["sheet"] / 2) for i in here for q in spans(found[i], ("covered",)) if q.intersects(area)]
                    bed = area.intersection(shapely.union_all([l.buffer(BED) for _, l in parts]))
                    # (Nor what is nearer a track the survey has no axis for where that track is
                    # on another level: that is its own bed.)
                    spurs = [("", q) for i in here if found[i].mode == "rail" and found[i].status == "unsurveyed" and found[i].line.distance(bed) < BED
                             for q in off_level(found[i], seats)]
                    if spurs and not bed.is_empty:
                        bed = bed.difference(voronoi(bed, parts + spurs).get("", shapely.Polygon()))
                    area = area.intersection(shapely.union_all([bed, *under]))
                    if area.is_empty or area.area < 0.01:
                        continue
                # A mapped bridge longer than the structure: where the map has a route on a
                # deck but the survey has its street on the ground, with nothing of the deck
                # over it, and as high as the street another route has there, the route is on
                # that ground, the survey's, and has its share of it (a deck's end is where
                # the survey's ground ends, not where the map's bridge does).
                ends = []
                for i, line in longer:
                    mid = shapely.get_coordinates(shapely.line_interpolate_point(line, np.linspace(0.02, 0.98, 15), normalized=True))
                    z = np.interp(found[i].locate(mid)[0], found[i].s, found[i].rough)
                    if any((np.abs(rough(o, mid) - z) < APART).all() for o in {g for g, l in parts if l.distance(line) < MODES["road"]["sheet"]} - {group[i]}):
                        ends.append((group[i], line))
                wider = area
                if not whole:
                    # Paving goes on to where no street is near; from there it is land.
                    reach = shapely.union_all([l.buffer(MODES["road"]["sheet"]) for _, l in parts])
                    wider = area.intersection(shapely.union_all([reach, *(l.buffer(MODES["road"]["sheet"], cap_style="flat") for _, l in ends)]))
                    area = area.intersection(reach)
                shares = voronoi(area, parts)
                if ends:
                    # (Each takes its share beside its own stretch and no further along it:
                    # what is past it, over a way below, stays as it was. The rest as it was.)
                    more = voronoi(wider, parts + ends)
                    gain = {}
                    for g in {g for g, _ in ends}:
                        lane = shapely.union_all([l.buffer(MODES["road"]["sheet"], cap_style="flat") for o, l in ends if o == g])
                        gain[g] = more.get(g, shapely.Polygon()).difference(shares.get(g, shapely.Polygon())).intersection(lane)
                        if not whole:
                            # (Only what of it is at the route's own height: the rest stays its neighbour's.)
                            gain[g] = shapely.union_all([r for q in polygons_of(gain[g]) for r in polygons_of(level_with(g, q))], grid_size=0.01)
                    for g in {*shares, *gain}:
                        others = shapely.union_all([v for o, v in gain.items() if o != g])
                        shares[g] = shapely.union_all([shares.get(g, shapely.Polygon()), gain.get(g, shapely.Polygon())]).difference(others)
                for g, p in shares.items():
                    used[g] += polygons_of(p) if whole else [r for q in polygons_of(p) for r in polygons_of(level_with(g, q))]
        return used
    top = areas.union("aloft", 1)  # (what the survey has over the ground: a deck's own surface, so not a longer bridge's)
    shapely.prepare(top)
    crossing = [w for w in data["ways"] if len(w["pts"]) > 1 and (w["tags"].get("highway") or w["tags"].get("railway"))]
    crossing = (shapely.STRtree([shapely.LineString(w["pts"][:, :2]) for w in crossing]), crossing)
    rail0 = share(["rail"], 0, ("ground",), "rail", True)
    road0 = share(["road", "tram"], 0, ("ground",), "road", False)
    rail1 = share(["rail"], 1, ("deck",), "rail", True)
    # (A deck is drawn as a bridge, as the carriageway on it, or as both.)
    road1 = share(["deck"], 1, ("deck",), "road", True)
    flat = {g: shapely.union_all([*rail0[g], *road0[g]], grid_size=0.01) for g in names}
    high = {g: shapely.union_all([*rail1[g], *road1[g]], grid_size=0.01) for g in names}
    # The surveyed surfaces have the last word on what carries a route: LiDAR smears an
    # abutment over ten metres.
    for i in here:
        c = found[i]
        xy = c.at(c.s)
        # (Not of track the survey has no axis for: on another's formation it is on open ground, as fitted.)
        for g in names if c.status != "unsurveyed" else ():
            if g != group[i] and not flat[g].is_empty and (names_mode(found, group, g) == "rail") == (c.mode == "rail"):
                k = shapely.contains_xy(flat[g], *xy.T) & ~shapely.contains_xy(flat[group[i]], *xy.T)
                if k.any():
                    k[k] = rough(g, xy[k]) - c.rough[k] > APART
                    c.support[k] = "covered"
        c.support[shapely.contains_xy(high[group[i]], *xy.T)] = "deck"
        c.support[shapely.contains_xy(flat[group[i]], *xy.T)] = "ground"
    drawn = {g: [s for s in (flat[g], high[g]) if not s.is_empty] for g in names}
    for g in names:
        # Where the survey draws no surface under a route, one as wide as it needs.
        have = shapely.union_all([flat[g], high[g]]).buffer(0.05)
        for i in here:
            for kind, into in (("ground", flat), ("deck", high)) if group[i] == g else ():
                for part in spans(found[i], (kind,)):
                    bare = part.intersection(window).difference(have)
                    bare = shapely.union_all([p for p in shapely.get_parts(bare) if p.length > 0.2])
                    if not bare.is_empty:
                        # (A footbridge's deck the survey has no outline of: as wide as the map has it.)
                        half_ = C.deck_half(found[i].tags) if found[i].mode == "walk" else found[i].need["beside"] if found[i].part != "structure" else LANE
                        more = bare.buffer(half_, cap_style="flat").intersection(window)
                        for o in names if found[i].mode != "rail" else ():
                            # (Nor is a footbridge's deck cut back over what it passes over: that is below it.)
                            if found[i].mode == "walk" and any(group[q] == o and found[q].line.intersects(found[i].line) and not passes(found[i], found[q]) for q in here):
                                continue
                            for s in drawn[o] if o != g and names_mode(found, group, o) != "rail" else ():
                                # (But not over what is drawn for a neighbour about as high.)
                                both = more.intersection(s)
                                if both.area > 0.05:
                                    p = np.array(both.representative_point().coords)
                                    if abs(rough(g, p)[0] - rough(o, p)[0]) < APART:
                                        more = more.difference(s)
                        into[g] = shapely.union_all([into[g], more], grid_size=0.01)
                        assumed.append({"route": found[i].id, "support": kind, "metres": round(bare.intersection(out).length, 1)})
        if not flat[g].is_empty and not high[g].is_empty:
            # A deck and the ground it comes down onto are two outlines, and seldom quite
            # meet. No route has a slot across it there.
            both = shapely.union_all([flat[g], high[g]], grid_size=0.01)
            joint = both.buffer(JOINT, join_style="mitre").buffer(-JOINT, join_style="mitre").difference(both)
            joint = [p for p in polygons_of(joint) if p.distance(high[g]) < 0.02]
            high[g] = shapely.union_all([high[g], *joint], grid_size=0.01)
        for into, shapes in ((ground, flat), (decks, high)):
            if not shapes[g].is_empty:
                into.append((g, shapes[g]))
    r.assumed = [a for a in assumed if a["metres"] > 0]
    # Two routes' ground can't be one patch of ground: the higher is carried over the lower.
    for k, (g, shape) in enumerate(ground):
        for q, (o, other) in enumerate(ground):
            if q <= k or not shape.intersects(other):
                continue
            both = shape.intersection(other)
            if both.area < 0.05:
                continue
            p = np.array(both.representative_point().coords)
            zk, zq = rough(g, p)[0], rough(o, p)[0]
            up, low = (k, q) if zk >= zq else (q, k)
            if abs(zk - zq) > APART:
                decks.append((ground[up][0], both))
            else:
                # Side by side on one level (a street along the edge of a railway's yard):
                # each has what is nearer to it.
                near_ = [(n, l) for n in (k, q) for i in here if group[i] == ground[n][0]
                         for l in shapely.get_parts(found[i].line.intersection(both.buffer(MODES["road"]["sheet"]))) if l.geom_type == "LineString" and l.length > 0.5]
                if len({n for n, _ in near_}) == 2:
                    halves = voronoi(both, near_)
                    for n, m in ((k, q), (q, k)):
                        ground[n] = (ground[n][0], ground[n][1].difference(halves.get(m, shapely.Polygon())))
                    shape = ground[k][1]
                    continue
            ground[up] = (ground[up][0], ground[up][1].difference(both))
            shape = ground[k][1]
    covered, beside, own = [], [], []
    for g in names:
        for kind, into in (("covered", covered), ("ground", beside), ("ground", own)):
            rails = [i for i in here if group[i] == g]
            # (A bore runs on until it is out in the open: the portals and decks it meets
            # are seldom square to the track.)
            bands = [part.intersection(window).buffer(LANE if (kind == "covered" or into is own) and found[i].mode != "rail" else found[i].need["beside"], cap_style="flat") for i in rails for part in spans(found[i], (kind,), 0.5 if kind == "ground" else 4.0 if found[i].mode == "rail" else 1.0)]
            bands = [b for b in bands if not b.is_empty]
            if bands:
                into.append((g, shapely.union_all(bands).buffer(0.75, join_style="mitre").buffer(-0.75, join_style="mitre")))
    lap("plan")
    strips = [Strip(c.id, c.line.length, *SHAPE[c.mode], **(fixed.shifts(c, SHAPE[c.mode]) if fixed else {})) for c in found]
    place(strips)
    rows = rows_of(found, r.touch, strips)
    for i, s, j, q in ties:
        # Cut in two, a street still goes on as one: as high, as steep and as banked.
        for t in (-1.5, 0.0, 1.5):
            rows.append(Row(add(strips[i].row(s, t), strips[j].row(q, t)), 0.0, 0.005, False, "goes on"))
        rows.append(Row(add(strips[i].row(s, slope=True), strips[j].row(q, slope=True)), 0.0, 0.002, False, "goes on"))
    def from_above(xy):
        z, (a, b) = np.full(len(xy), np.nan), shapely.STRtree(faces.shapes).query(shapely.points(xy), predicate="intersects")
        for f in np.unique(b):
            z[a[b == f]] = faces.height(int(f), xy[a[b == f]])
        return z
    limits, crossings = limits_of(found, strips, group, ground + decks, from_above, C.fall, cover)
    dropped, hit = set(), set()
    key = lambda a: (a["route"], a.get("over") or a["what"].split(" ")[1])  # (gradient, crossfall, or room under a route)
    while True:
        try:
            z, r.fit = solve(strips, rows, [(w, -np.inf if k in dropped else least, a) for k, (w, least, a) in enumerate(limits)], fixed=fixed.values(found, strips) if fixed else None)
            break
        except Infeasible as e:
            # The routes whose limits contradict each other are solved again without that
            # class of limit, and fall back.
            new = {key(a) for a in e.witnesses} - hit
            if not new:
                raise
            hit |= new
            dropped |= {k for k, (_, _, a) in enumerate(limits) if key(a) in new}
            for route, what in new:
                C.fall(next(c for c in found if c.id == route), f"no heights meet its limits: {what} limit dropped")
    r.z, r.strips, r.found, r.rows, r.group = z, strips, found, rows, group
    r.crossings = []
    for (i, g), ks in crossings.items():
        # (The slack left over what is asked for, and where it is least.)
        ks = [k for k in ks if k not in dropped]
        if not ks:
            continue
        slack = [sum(v * z[q] for q, v in limits[k][0].items()) - limits[k][1] for k in ks]
        k = int(np.argmin(slack))
        r.crossings.append({**limits[ks[k]][2], "spare": round(float(slack[k]), 3)})
    r.profiles = [Profile(c, s, z) for c, s in zip(found, strips)]
    lap("transport")
    if transport_only:
        r.status = status(found, blind, r.absent, out)
        return r
    r.surfaces = {}
    for g in names:
        who = [r.profiles[i] for i in here if group[i] == g]
        for a in who:
            for b in who:
                # One surface can't be on two levels at one place.
                if a is not b and a.c.line.distance(b.c.line) < 1:
                    s = a.c.s[shapely.contains_xy(near, *a.c.at(a.c.s).T)]
                    sb, tb, d = b.c.locate(a.c.at(s)) if len(s) else (s, s, s)
                    k = d < 1
                    if k.any() and np.abs(a.running(s[k]) - b.running(sb[k], tb[k])).max() > SAME:
                        for c in (a.c, b.c):
                            C.fall(c, f"{a.c.id} and {b.c.id} are one surface at two heights")
        first = max(who, key=lambda p: p.c.line.intersection(near).length)
        deck = any(p.c.bridges for p in who)
        name = f"{first.c.mode}/{first.c.sources[0].split('/')[1]}" + (f"@{first.c.id.split('@')[1]}" if "@" in first.c.id else "")
        r.surfaces[g] = Surface(name, who, 0, "rail" if first.c.mode == "rail" else "street", 4.0 if deck else 0.0)
    ground, decks, covered, beside, own = ([(r.surfaces[g], p) for g, p in items] for items in (ground, decks, covered, beside, own))
    # Nor is there a slot where a deck comes to the edge of other ground as high as it is, as
    # to a roof with streets on it.
    ends = shapely.STRtree(faces.shapes)
    for n, (s, shape) in enumerate(decks):
        level = []
        for f in ends.query(shape, predicate="dwithin", distance=2 * JOINT):
            q = shapely.get_coordinates(shapely.shortest_line(faces.shapes[f], shape))
            if len(q) and abs(faces.height(int(f), q[:1])[0] - s.at(q[-1:])[0]) < SAME:
                level.append(faces.shapes[f].difference(shape))
        if level:
            level = shapely.union_all(level, grid_size=0.01)
            both = shapely.union_all([shape, level], grid_size=0.01)
            joint = both.buffer(JOINT, join_style="mitre").buffer(-JOINT, join_style="mitre").difference(both)
            joint = [p for p in polygons_of(joint) if p.distance(shape) < 0.02 and p.distance(level) < 0.02]
            decks[n] = (s, shapely.union_all([shape, *joint], grid_size=0.01).intersection(window))
    r.platforms, r.unwalked = F.platforms(data, r.profiles, lidar, window, blind_)
    raised = shapely.STRtree([p.shape for p in r.platforms])

    def on_platform(xy):
        """The platform at each point, or -1."""
        out_ = np.full(len(xy), -1)
        a, b = raised.query(shapely.points(xy), predicate="intersects")
        out_[a] = b
        return out_
    outside = {}
    vague = shapely.union_all([p for i in here for p in spans(found[i], ("covered", "deck"))]).buffer(MODES["road"]["sheet"])
    shapely.prepare(vague)
    # (Whether a surface is on more than one level near any of it.)
    two = {id(s): any(a.c.line.distance(b.c.line) < 2 * MODES["road"]["sheet"] and abs(np.median(a.running(a.c.s)) - np.median(b.running(b.c.s))) > 0.5 for a in s.members for b in s.members) for s in r.surfaces.values()}

    def ahead(s, xy, face):
        """For `lie`: how far points are from the street's line, and the ground there. Asked
        for many at once."""
        known = outside.setdefault((id(s), face), {})
        keys = [tuple(p) for p in np.round(xy, 4)]
        new = [i for i, k in enumerate(keys) if k not in known]
        if new:
            p = xy[new]
            far = nearest_of([m.c for m in s.members], p)[2]
            seen = np.full(len(p), np.nan)
            out_ = far > OUT_OF_LANE[0]
            seen[out_] = faces.height(face, p[out_])
            known.update({keys[i]: v for i, v in zip(new, zip(far, seen))})
        return np.array([known[k] for k in keys]).T

    def lie(s, xy, face):
        """A street's surface in a patch. Its own height and lean hold for its lanes; paving
        further out lies as the ground there does."""
        z = s.at(xy)
        if s.kind == "rail" or face < 0:
            return z
        middle = xy.mean(0)
        far, there = ahead(s, xy, face)
        seen = np.nan
        if two[id(s)] or np.ptp(z) > CLIFF:
            seen = faces.height(face, middle[None])[0]
        if np.ptp(z) > CLIFF or abs(np.median(z) - seen) > SAME:
            z = s.on_side(xy, middle, seen, lambda p: shapely.intersects_xy(faces.shapes[face].buffer(0.05), *p))
        w = np.clip((far - OUT_OF_LANE[0]) / (OUT_OF_LANE[1] - OUT_OF_LANE[0]), 0, 1)
        if (w > 0).any():
            away = there - z
            # (Beside a tunnel or a bridge what is seen may be the other level.)
            can = np.isfinite(away) & ((np.abs(away) < SAME) | ~shapely.contains_xy(vague, *xy.T))
            z = z + np.where(can, w * away, 0)
        return z
    taken = shapely.union_all([p for _, p in ground], grid_size=0.01)
    # (Land goes on across a surveyed line only where the ground does.)
    rest = window.difference(taken)
    pieces = [] if rest.is_empty else faces.cut(rest)  # (none where transport takes the whole box)
    # Under a deck the ground is at the deck, solid, but where something is below it (E1): a
    # piece of land of its own, so that its side is a wall, not a slope into the land beside.
    # (The open ground: as Land reads it, not within 1.5 m of what is not read, nor a wall's smear.)
    shy = hide.buffer(1.5)
    shapely.prepare(shy)
    underneath, r.underdeck, below_, r.unheighted = beneath(data, decks, r.profiles, out, match, surfaces=decks + ground, ground=
                                                            lambda xy: np.where(shapely.intersects_xy(shy, *xy.T) | (lidar.at(xy, lidar.range) >= STEEP), np.nan, lidar.at(xy)))
    r.beneath = underneath
    for u in r.unheighted:
        for w in u["way"].split("@")[0].split("+"):
            r.ledger[w] = f"{r.ledger[w]}; UNRESOLVED: {u['why']}" if w in r.ledger and r.ledger[w] != "lies on the land; no profile of its own" else f"UNRESOLVED: {u['why']}"
    solid_ = shapely.union_all([q for _, q, _ in underneath if not q.is_empty]) if underneath else shapely.Polygon()
    if not solid_.is_empty:
        pieces = [(f, q) for f, g in pieces for part in (g.intersection(solid_), g.difference(solid_)) for q in polygons_of(part) if q.area > 0.05]
    whose, regions = (list(x) for x in zip(*pieces)) if pieces else ([], [])
    edge, height = [np.empty((0, 2))], [np.empty(0)]
    for s, shape in ground:
        rim = shapely.union_all([p.boundary for p in polygons_of(shape)])
        if rim.is_empty:
            continue
        p = shapely.get_coordinates(shapely.line_interpolate_point(rim, np.arange(0, rim.length, 1.0))) if rim.geom_type == "LineString" else \
            np.vstack([shapely.get_coordinates(shapely.line_interpolate_point(q, np.arange(0, q.length, 1.0))) for q in shapely.get_parts(rim)])
        within = np.full(len(p), -1)
        a, b = shapely.STRtree(faces.shapes).query(shapely.points(p), predicate="intersects")
        for q, f in zip(a, b):  # (on a wall: as the street has it, not what is beyond)
            within[q] = f if within[q] < 0 else within[q]
        s.at(p)
        for f in {*within.tolist()}:
            ahead(s, p[within == f], f)
        h, up = np.concatenate([lie(s, p[q:q + 1], int(within[q])) for q in range(len(p))]), on_platform(p)
        for f in {*up.tolist()} - {-1}:
            h[up == f] = r.platforms[f].at(p[up == f])
        edge.append(p), height.append(h)
    over = shapely.union_all([shapely.union_all([p for _, p in decks]).buffer(1.5), aloft])  # (all of them, drawn or not)
    houses_ = shapely.union_all([cover.houses, roofs])
    pins_ = [(g, f, False) for g, f in below_] + [(solid, s.at) for s, solid, _ in underneath if not solid.is_empty]
    # Where the land's LiDAR that steep can be a wall's smear (`ground.smeared`): beside a line the
    # survey drew on the ground's level, and the outlines of buildings and of what is over the
    # ground (`over`: every deck, 1.5 m out, so what is solid up to one, inside it, needs no outline
    # of its own); and the mapped paths, as benches (`Land`). Not a transport surface's outline, nor
    # a wall between patches, where no line the survey drew runs along it: a face may come down to
    # the very edge of a rail bed (48_87). (The records carry no OSM walls.)
    sheer_ = shapely.union_all([*(shapely.LineString(l["pts"][:, :2]) for l in data["lines"] if l["level"] == 0 and l["kind"] in FACE_LINES and len(l["pts"]) > 1),
                                shapely.boundary(over), shapely.boundary(houses_)])
    land = Land(regions, lidar, adrift(data, [l for l in data["lines"] if l["level"] == 0 and (l["kind"] in ("transport edge", "wall") or l["kind"] == "building edge" and shapely.LineString(l["pts"][:, :2]).intersects(over))]),
                over, (np.vstack(edge), np.concatenate(height)), [(p, lambda xy, s=s: s.at(xy) - s.depth) for s, p in decks], faces.walls, dark, [lambda xy, f=f: faces.height(f, xy) for f in whose],
                shapely.union_all([p for i in here for p in spans(found[i], ("covered",))]).buffer(2 * LANES), houses_, pins=pins_, sheer=sheer_,
                benches=shapely.union_all([shapely.LineString(w["pts"][:, :2]) for w in data["ways"] if w["tags"].get("highway") in C.WALKED and len(w["pts"]) > 1]))
    # A mapped path goes on over a wall: there are steps.
    apart, levels_, parts_ = shapely.STRtree(faces.shapes), shapely.STRtree([p for _, p in ground]), shapely.STRtree(regions)

    def floor_at(xy):
        q, z = shapely.points(xy), np.full(len(xy), np.nan)
        a, b = parts_.query(q, predicate="intersects")
        for f in np.unique(b):
            z[a[b == f]] = land.at(int(f), xy[a[b == f]])
        face = np.full(len(xy), -1)
        a, b = apart.query(q, predicate="intersects")
        face[a] = b
        for n, g in dict(zip(*levels_.query(q, predicate="intersects"))).items():
            z[n] = lie(ground[g][0], xy[n:n + 1], int(face[n]))[0]
        up = on_platform(xy)
        for f in {*up.tolist()} - {-1}:
            z[up == f] = r.platforms[f].at(xy[up == f])
        return z

    def open_floor(xy):
        """The floor in the open, further out than what is built too: a subway may come out there.
        (Not LiDAR in a survey building, on or under a deck, or under a roof of any class: it
        has the roof there. None is known.)"""
        z = floor_at(xy)
        away = ~shapely.contains_xy(window, *xy.T) & (on_platform(xy) < 0)
        z[away] = np.where(shapely.intersects_xy(blind_, *xy[away].T), np.nan, lidar.at(xy[away]))
        return z
    r.walks, left = F.subways(data, [p for p in r.profiles if p.c.mode == "rail"], open_floor, window, lidar, blind_)
    r.unwalked += left
    down = {w.id for p in r.walks for w in ([p] if p.steps else p.parts)}
    drawn_ = {w for c in found for w in c.sources}
    for w, why in r.unwalked:
        # (A note on a drawn route is told with it, never in its place.)
        if w in drawn_ and w in r.ledger:
            r.ledger[w] = f"{r.ledger[w]}; UNRESOLVED: {why}"
        elif w in r.ledger:
            r.ledger[w] = f"UNRESOLVED: {why}"
    r.ledger.update({w: "solved, a storey down" for w in down})
    lanes_ = shapely.union_all([c.line for c in found]).buffer(LANES / 2)
    sheer = shapely.union_all([faces.walls, *(p.boundary for _, p in ground)])
    flights = []
    for w in data["ways"]:
        t = w["tags"]
        if t.get("highway") not in C.WALKED or w["id"] in down or len(w["pts"]) < 2 or C.layer(t) or any(t.get(k, "no") != "no" for k in ("bridge", "tunnel", "covered", "indoor")) or t.get("level", "0") != "0":
            continue
        path = shapely.LineString(w["pts"][:, :2])
        near_ = path.intersection(sheer)
        if near_.is_empty:
            continue
        s = np.arange(0, path.length, 0.5)
        xy = shapely.get_coordinates(shapely.line_interpolate_point(path, s))
        ok = (shapely.distance(near_, shapely.points(xy)) < 2 * REACH) & shapely.contains_xy(window, *xy.T) & ~shapely.contains_xy(over, *xy.T)
        for a, b in zip(*(np.flatnonzero(np.diff(np.r_[False, ok, False].astype(int)))[n::2] for n in (0, 1))):
            v, z = s[a:b], floor_at(xy[a:b])
            if b - a < 3 or not np.isfinite(z).all():
                continue
            # (The nearest to the ground that nowhere is steeper than stairs.)
            far = STAIRS * np.abs(v[:, None] - v[None])
            even = ((z + far).min(1) + (z - far).max(1)) / 2
            # (A street is not cut up for it.)
            for q in np.flatnonzero(shapely.contains_xy(lanes_, *xy[a:b].T)):
                even = np.clip(even, z[q] - far[q], z[q] + far[q])
            off = np.abs(even - z) > 0.05
            for c, e in zip(*(np.flatnonzero(np.diff(np.r_[False, off, False].astype(int)))[n::2] for n in (0, 1))):
                c, e = max(c - 3, 0), min(e + 3, len(v))
                rise = np.abs(np.diff(z[c:e])).max() if e - c > 1 else 0
                # (A whole storey is more likely two levels than one path.)
                if rise < STAIR or rise > STOREY and t["highway"] != "steps":
                    continue
                line = shapely.ops.substring(path, v[c], v[e - 1])
                shape = line.buffer(FLIGHT, cap_style="flat").difference(shapely.union_all([lanes_, *(f[0] for f in flights)]))
                if shape.area > 0.5:
                    flights.append((shape, line, v[c:e] - v[c], even[c:e]))
    r.flights = [(np.round(l.centroid.coords[0], 1).tolist(), round(float(z[-1] - z[0]), 2)) for _, l, _, z in flights]
    lap("land")
    looks = {k: areas.union(k, 0).intersection(window) for k in ("road", "pavement", "cycleway", "median", "rail", "green")}
    top_road = areas.union("carriageway", 1)
    top_paving = shapely.union_all([areas.union("pavement", k) for k in (1, 2, 3)]).difference(top_road)
    outlines = [p.boundary for _, p in ground + decks + covered + beside + own] + [g.boundary for g in looks.values() if not g.is_empty] + [top_road.intersection(window).boundary, top_paving.intersection(window).boundary] + [p.boundary for p in regions] + [f[0].boundary for f in flights]
    wells = F.wells(data).intersection(window)
    outlines += [p.shape.boundary for p in r.platforms + r.walks] + ([wells.boundary] if not wells.is_empty else [])
    outlines += [l for p in r.walks for l in F.brinks(p, lambda xy: floor_at(xy) - CRUST)]
    piers = columns(data, shapely.union_all([p for _, p in decks]))
    # (None stands in a street: the map and the survey differ by a metre there.)
    lanes = shapely.union_all([part for i in here if found[i].mode != "rail" for part in spans(found[i], ("ground", "covered"), 0)]).buffer(1.5)
    r.dropped_piers = [np.round(p.centroid.coords[0], 1).tolist() for p in piers if p.intersects(lanes)]
    piers = [p for p in piers if not p.intersects(lanes)]
    outlines += [p.boundary for p in piers]
    # (Where a deck is open over what is below it and where it is solid: E1.)
    outlines += [h.intersection(window).boundary for _, _, h in underneath if not h.intersection(window).is_empty]
    made = cells(outlines, out)
    tree = lambda items: (shapely.STRtree([p for _, p in items]), items)
    centre = [g.representative_point() for g in made]

    def owners(items):
        """Each cell's [(surface)] of those it lies in."""
        hit = [[] for _ in made]
        if items:
            t, _ = tree(items)
            for a, b in t.query(centre, predicate="within").T:
                hit[a].append(items[b][0])
        return hit
    on_ground, on_deck, in_cover, by_track, in_lane = owners(ground), owners(decks), owners(covered), owners(beside), owners(own)
    t = shapely.STRtree(regions)
    region = np.full(len(made), -1)
    a, b = t.query(centre, predicate="within")
    region[a] = b
    lost = np.flatnonzero((region < 0) & np.array([not g for g in on_ground]))
    if len(lost) and len(regions):  # (slivers that rounding left between two)
        region[lost] = t.nearest([centre[k] for k in lost])
    steps = np.full(len(made), -1)
    if flights:
        a, b = shapely.STRtree([f[0] for f in flights]).query(centre, predicate="within")
        steps[a] = b
    patch = np.full(len(made), -1)
    a, b = shapely.STRtree(faces.shapes).query(centre, predicate="within")
    patch[a] = b
    lost = np.flatnonzero(patch < 0)
    if len(lost):
        patch[lost] = shapely.STRtree(faces.shapes).nearest([centre[k] for k in lost])
    platform, walk, well = np.full(len(made), -1), np.full(len(made), -1), np.zeros(len(made), bool)
    for into, items in ((platform, r.platforms), (walk, r.walks)):
        if items:
            a, b = shapely.STRtree([p.shape for p in items]).query(centre, predicate="within")
            into[a] = b
    if not wells.is_empty:
        shapely.prepare(wells)
        well = shapely.contains(wells, centre)
    paths_ = shapely.contains(lanes, centre) if not lanes.is_empty else np.zeros(len(made), bool)
    look = {}
    for name in ("green", "median", "cycleway", "pavement", "rail", "road"):
        shapely.prepare(looks[name])
        look[name] = shapely.contains(looks[name], centre)
    shapely.prepare(top_paving)
    slabs = shapely.contains(top_paving, centre)
    shaft = np.zeros(len(made), bool)
    if piers:
        shaft[shapely.STRtree(piers).query(centre, predicate="within")[0]] = True
    r.piers = piers
    levels = {**{s.name: 1 for s in r.surfaces.values()}, **layers(decks)}
    r.levels = levels  # (read only, as r.faces)
    r.conflicts, r.short = [], []

    def top_of(k, xy):
        """The highest the ground is seen in a cell, on its own side of any wall. (Not LiDAR's
        own in a survey building or under a deck: it has the roof there. Then nothing.)"""
        z = faces.height(int(patch[k]), xy) if patch[k] >= 0 else np.full(len(xy), np.nan)
        if np.isfinite(z).all():
            return z.max()
        sky = ~shapely.intersects_xy(blind_, *xy.T) & ~shapely.contains_xy(dark, *xy.T)
        return lidar.at(xy[sky]).max() if sky.any() else -np.inf

    trains = shapely.union_all([p.c.line for p in r.profiles if p.c.mode == "rail"])
    shapely.prepare(trains)

    def clear_of_trains(k):
        return trains.is_empty or shapely.distance(trains, made[k]) > F.OFF_TRACK

    def dig(k, xy, spaces, base, crust, floor, s):
        """A subway under what is there already, or its stairs cut into it."""
        w = r.walks[walk[k]]
        z, roof, level, head = w.at(xy), base - crust, -1, F.HEAD + F.SLOPE * w.steps
        middle = shapely.get_coordinates(centre[k])[0]
        sky = well[k] or w.seen(middle)
        for bed, _, hi, _ in spaces:
            level = -2
            if (bed - CRUST - z).min() >= head:
                roof = np.minimum(roof, bed - CRUST)
            elif (z - hi).min() < CRUST:
                return base, floor  # (It opens into it.)
        if (roof - z).min() >= head - 0.01 and not sky:
            spaces.append((z, (w.name, "stairs" if w.steps else "paving", level), np.minimum(roof, z + F.ROOM + F.SLOPE * w.steps), f"roof/{floor[0]}"))
        elif (base - z).max() <= 0.02:
            pass  # (It is out.)
        elif level == -1 and (sky or w.comes_out(middle)) and not (s and (s.kind == "rail" and platform[k] < 0 and not clear_of_trains(k) or paths_[k])):
            return np.minimum(base, z), (w.name, "stairs" if w.steps else "paving", 0)
        else:
            r.short.append({"route": w.name, "under": floor[0], "at": np.round(xy.mean(0), 1).tolist(), "free": round(float((roof - z).min()), 2)})
        return base, floor

    def stack(k, xy):
        if on_ground[k]:
            s = on_ground[k][0]
            # (Ballast far from any track carries none.)
            base, crust = lie(s, xy, int(patch[k])), CRUST if s.kind == "rail" and walk[k] >= 0 and clear_of_trains(k) else s.depth
            floor = (s.name, "ballast" if s.kind == "rail" else "asphalt", 0)
        else:
            s = None
            base, crust = land.kept(region[k], xy) if region[k] >= 0 else np.full(len(xy), np.nan), CRUST  # (no land left in the box)
            kind = next((v for n, v in (("road", "asphalt"), ("rail", "ballast"), ("pavement", "paving"), ("cycleway", "asphalt"), ("median", "paving"), ("green", "grass")) if look[n][k]), "earth")
            floor = (f"land/{region[k]}", kind, 0)
            if np.isnan(base).any():
                # A sliver of land no source says the height of: as high as what it lies beside.
                n = min(ground, key=lambda g: g[1].distance(centre[k]))
                base = n[0].at(xy)
        if platform[k] >= 0:  # (A lane mapped along a platform is on it.)
            p = r.platforms[platform[k]]
            base, crust, floor = p.at(xy), CRUST, (p.name, "paving", 0)
        if steps[k] >= 0:
            _, l, v, z = flights[steps[k]]
            at = shapely.line_locate_point(l, shapely.points(xy))
            # (Its ends run out into the ground across their whole width.)
            on = np.clip(np.minimum(at, l.length - at), 0, 1)
            base = on * np.interp(at, v, z) + (1 - on) * base
            floor = (floor[0], "paving", 0)
        spaces = []
        for t in by_track[k]:
            # Land beside an open track is cut back to its bed; another route's surface
            # there, a storey up, hangs over it.
            if s is None and t not in in_cover[k] and platform[k] < 0:
                base = np.minimum(base, t.at(xy))
        for t in {id(t): t for t in in_cover[k] + (by_track[k] + [t for t in in_lane[k] if t is s] if s else [])}.values():
            if t in on_deck[k]:
                continue
            bed = t.at(xy)
            if t is s:
                # (Its paving is the roof here, and its own lane still goes on below.)
                bed = t.on_side(xy, shapely.get_coordinates(centre[k])[0]) if t.kind != "rail" else base
                if np.median(base - bed) < APART or (base - CRUST - bed.max() < t.high(xy) - HAIR).any():
                    continue
            if s is not None and np.median(base - bed) < APART:
                continue
            # (A lorry is level across a street that leans.)
            least = (bed if t.kind == "rail" else bed.max()) + t.members[0].bed + t.high(xy)
            if s is None:
                base = np.maximum(base, least + CRUST + (0 if t.kind == "rail" else SPARE))
            elif (base - crust < least).any() and t is s or (base - crust < least).any() and max(base.max(), top_of(k, xy)) > (least + CRUST).min() - 0.05:
                # Partly on the street over the tunnel and partly on the one that comes out of
                # it: it is roof, and what is lower meets it at a wall. (Or short by a hair.)
                base, crust = np.maximum(base, least + CRUST + (0 if t.kind == "rail" else SPARE)), CRUST
            hi = np.minimum(base - crust, bed + t.members[0].bed + t.room)
            if (hi < least - 0.01).any():
                r.conflicts.append({"route": t.name, "under": floor[0], "at": np.round(xy.mean(0), 2).tolist(), "short": round(float((least - hi).max()), 3)})
            spaces.append((bed, (t.name, "ballast" if t.kind == "rail" else "asphalt", -1), hi, f"roof/{floor[0]}"))
        if walk[k] >= 0:
            base, floor = dig(k, xy, spaces, base, crust, floor, s)
        above = sorted(((d, d.at(xy)) for d in on_deck[k] if d is not s), key=lambda q: q[1].mean())
        lo, tag = base, floor
        for d, top in above:
            under = top - d.depth
            # (An abutment: the land comes up to the deck and stops at its underside.)
            lo = np.minimum(lo, top)
            # (Solid up to it, nothing under it (E1): an embankment, no slab over a void.)
            if not shaft[k] and (np.maximum(under, lo) - lo).max() > 0.05:
                spaces.append((lo, tag, np.maximum(under, lo), f"deck/{d.name}"))
            name = "ballast" if d.kind == "rail" else "paving" if slabs[k] else "asphalt"
            lo, tag = top, (d.name, name, levels[d.name])
        spaces.append((lo, tag, None, ""))
        return spaces
    # Every height at once: one at a time takes ten times as long.
    use, on_land = {}, {}
    for k, g in enumerate(made):
        xy = np.round(shapely.get_coordinates(g), 4)
        for s in {id(s): s for s in on_ground[k][:1] + on_deck[k] + in_cover[k] + by_track[k]}.values():
            use.setdefault(id(s), (s, []))[1].append(xy)
        if not on_ground[k] and region[k] >= 0:
            on_land.setdefault(region[k], []).append(xy)
    for s, xy in use.values():
        s.at(np.unique(np.vstack(xy), axis=0))
    batch = {}
    for k, g in enumerate(made):
        if on_ground[k] and on_ground[k][0].kind != "rail" and patch[k] >= 0:
            batch.setdefault((id(on_ground[k][0]), int(patch[k])), (on_ground[k][0], []))[1].append(np.round(shapely.get_coordinates(g), 4))
    for (_, f), (s, xy) in batch.items():
        ahead(s, np.unique(np.vstack(xy), axis=0), f)
    for g, xy in on_land.items():
        land.keep(g, np.unique(np.vstack(xy), axis=0))
    land.meet()
    r.mesh = compile_(made, stack, crest(data["lines"]))
    r.land, r.regions, r.cells = land, regions, made
    r.ground, r.decks, r.covered = ground, decks, covered
    # Too little room over a route: drawn as it is, the room squeezed, and told.
    for name in {c["route"] for c in r.conflicts}:
        worst = max((c for c in r.conflicts if c["route"] == name), key=lambda c: c["short"])
        for s in r.surfaces.values():
            if s.name == name:
                for m in s.members:
                    C.fall(m.c, f"no room under {worst['under']}: {worst['short']} m short at {worst['at']}")
    r.status = status(found, blind, r.absent, out)
    for rid, v in r.status.items():
        for w in v["sources"] if v["status"] == "fallback" else ():
            if not r.ledger.get(w, "").startswith(("UNRESOLVED", "FALLBACK")):
                r.ledger[w] = f"FALLBACK: {v['why']}"
    for c in found:
        if c.status == "fallback" and c.mode != "road":
            on_axis(c, r.ledger, f"FALLBACK: on {c.id.split('@')[0]}, {c.why}", match)
    # (However many routes fall back, each is refused or falls back on its own, a fault told
    # with it, and the window is solved without what they lack: owner, 23 December, E5.)
    lap("surfaces")
    log(f"{len(found)} routes, {r.fit['unknowns']} unknowns, {r.fit['observations']} observations, {len(limits)} limits ({len(r.fit['active'])} binding), {len(made)} cells, {len(r.mesh.t)} triangles", r.ms)
    return r


def on_axis(c, ledger, text, match):
    """The ledger of the mapped tracks `matched` puts on a track corridor's axes, that were told
    solved: `text`."""
    for a in c.sources:
        for w in match["axes"].get(a, {}):
            if ledger.get(w, "").startswith("solved"):
                ledger[w] = text


WORST = ("blind", "fallback", "unsurveyed", "not drawn")  # what a route cut in two is told as: the worst of its pieces


def status(found, blind, absent, out):
    """{route: {status, mode, kind, why, sources, length, inside, at}} of every route not
    solved as surveyed: "fallback" (drawn, a fault of its kind), "unsurveyed" (service track,
    drawn, no fault), "blind" (not drawn) and "not drawn" (service track in a tunnel, covered
    or in a building). A route cut in two is told once, as the worst of its pieces (WORST): a
    fallback on any of them is a fallback. `absent`: {way: (why, what of it is not drawn)}."""
    out_ = {}
    drawn = {c.id.split("@")[0] for c in found}
    for c in [*found, *blind]:
        state = c.status if c.status == "not drawn" else "blind" if any(c is b for b in blind) else c.status
        if not state:
            continue
        rid, why = c.id.split("@")[0], c.why if state != "blind" else c.unknown or "too few heights on it"
        if state == "not drawn" and rid in drawn:
            # (Partly drawn: what is not drawn is told on its own, with where it is, so that
            # only that is not judged.)
            rid = f"{rid} (not drawn)"
        v = out_.setdefault(rid, {"status": state, "mode": c.mode, "kind": "street" if c.mode == "road" else "footpath" if c.mode == "walk" else "track", "why": why,
                                  "sources": list(c.sources), "length": 0.0, "inside": 0.0, "at": [round(v, 1) for v in c.line.interpolate(0.5, normalized=True).coords[0][:2]]})
        if rid.endswith(" (not drawn)"):
            v.setdefault("pieces", []).append(np.round(shapely.get_coordinates(c.line), 2).tolist())
        if WORST.index(state) < WORST.index(v["status"]):
            v["status"] = state
        v["length"] = round(v["length"] + c.line.length, 1)
        v["inside"] = round(v["inside"] + c.line.intersection(out).length, 1)
        if why and why not in v["why"]:
            v["why"] += f"; {why}"
    for v in out_.values():
        if len(v.get("pieces", ())) > 1:
            # (Not drawn in pieces: the metres of them all, not of the first.)
            import re
            head = re.sub(r", [0-9.]+ m( \(.*\))?$", "", v["why"].split("; ")[0])
            v["why"] = f"{head}, {v['length']} m in {len(v['pieces'])} pieces"
    for w, (why, gone) in absent.items():
        key = w
        if w in out_:
            # (Drawn but for that: told there, and what is not drawn counted on its own.)
            out_[w]["why"] += f"; {why}"
            key = f"{w} (not drawn)"
        longest = max(shapely.get_parts(gone), key=lambda g: g.length, default=None)
        at = longest.interpolate(0.5, normalized=True) if longest is not None and longest.length else None
        out_[key] = {"status": "not drawn", "mode": None, "kind": "track", "why": why, "sources": [w], "length": round(gone.length, 1),
                     "inside": round(gone.intersection(out).length, 1), "at": [round(at.x, 1), round(at.y, 1)] if at else None}
    return out_


def layers(decks):
    """{surface's name: level}: 1 for a deck with none under it nearby, one more for each
    storey of decks below. (The map's own layers can be alike for decks over one another.)"""
    known = {}
    probe = lambda d, p: float(np.median(d.at(shapely.get_coordinates(shapely.line_interpolate_point(p.boundary, np.linspace(0, 1, 40), normalized=True)))))
    items = sorted(((probe(d, p), d, p) for d, p in decks), key=lambda q: q[0])
    for k, (z, d, p) in enumerate(items):
        under = [known[o.name] for w, o, q in items[:k] if o is not d and p.distance(q) < BESIDE and z - w > APART]
        known[d.name] = max(known.get(d.name, 1), 1 + max(under, default=0))
    return known


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", default="prague")
    ap.add_argument("--window", default="solve")
    ap.add_argument("--map", type=Path, help="write the tiles, and an index that lists them, over this built map ...")
    ap.add_argument("--data", type=Path, help="... into this folder, for scripts/scene.mjs --map")
    a = ap.parse_args()
    site = json.loads(SITES.read_text(encoding="utf-8"))[a.site]
    data = restrict(load(OUT / f"{site.get('records', a.site)}.json.gz"), site[a.window])
    r = solve_window(data, site["output"])
    import pickle
    if a.data:
        from .payload import write
        index = json.loads((a.map / "index.json").read_text(encoding="utf-8"))
        folder = a.data / a.map.name
        size, (r.mesh.t, r.mesh.owner, r.mesh.kind) = write(folder, r, data, site["output"], index["tile"], index)
        r.mesh.t, r.mesh.owner, r.mesh.kind = list(r.mesh.t), list(r.mesh.owner), list(r.mesh.kind)
        r.mesh.level += [None] * (len(r.mesh.t) - len(r.mesh.level))
        index["solved"] = sorted(size)
        (folder / "index.json").write_text(json.dumps(index, separators=(",", ":")), encoding="utf-8")
        print("wrote", size, "bytes to", folder)
    (OUT / f"{a.site}.{a.window}.pkl").write_bytes(pickle.dumps({
        "t": np.array(r.mesh.t), "owner": r.mesh.owner, "kind": r.mesh.kind, "level": r.mesh.level,
        "routes": [(p.c.id, p.c.mode, p.c.at(p.c.s), p.running(p.c.s)) for p in r.profiles],
        "walks": [(p.id, p.s, p.z) for w in r.walks for p in ([w] if w.steps else w.parts)], "platforms": [(p.name, p.told, round(p.over, 3)) for p in r.platforms], "unwalked": r.unwalked, "short": r.short, "crossings": r.crossings, "roofs": r.roofs, "ledger": r.ledger, "assumed": r.assumed, "ms": r.ms,
        "active": r.fit["active"]}))
    for c in sorted(r.crossings, key=lambda c: c["spare"]):
        print(c)
    print("assumed widths", r.assumed)


if __name__ == "__main__":
    main()
