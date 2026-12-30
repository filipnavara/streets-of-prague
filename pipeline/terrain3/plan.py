"""The plan stages of a window's solve: which routes are one surface and what each has in plan
(`plan`), their heights (`transport`), and the surfaces these make (`surfaces`)."""
import numpy as np
import shapely
import shapely.ops

from . import afoot as F, corridors as C
from .corridors import APART, MODES, SAME, Unresolved
from .faces import CLEAR, LINES, Faces
from .fit import Infeasible, Row, Strip, add, place, solve
from .solid import ALIKE, EPS, LANES, Profile, Surface, blend, bounds_of, gaps

JOINT = 0.75   # m: half the widest slot between a deck and its own approach that is only a joint
CLIFF = 1.0     # m: a cell that spans more than this is across a wall
LEAN = 0.1      # the most a street falls to one side
SPARE = 0.1     # m left over between streets on two levels: a lorry is wide, and streets lean
LANE = 2.5      # m: half the width given to a ramp or a tunnel the survey has no outline of
OUT_OF_LANE = (LANES, 7.0)  # m from a street's line: up to the first its own height counts, from the second on the ground's
EDGE = 0.05      # m: a slit no wider than two of this is no gap in a street's ground (a wall's own thickness is)
OFF_LINE = 1.5   # m: the most the map's line of a street is off the survey's outline of it
TIED = 0.15  # m: a street and a track this near in height where they cross are fitted as one; further apart, one of the two is misread, and a tie would bend both
MARGIN = 0.15  # m of a track's surface beside its vehicle, at the least
CLEARANCE = 0.5  # m beside what is under a deck that is open with it
BED = MODES["rail"]["sheet"] / 2  # m: railway land carries its track this far to each side of it; past that it is land
GRADE = {"rail": 0.04, "tram": 0.09, "road": 0.16, "walk": C.RAMP}  # the steepest allowed: the city's own extremes, not a wish (a footbridge with steps: `Corridor.grade`)
# (knots, crossfall knots, change of gradient a knot is allowed for free. A street's is what the survey has: the
# gradient of its carriageway edges changes by 0.019 over 8 m (root mean square, each counted as at most
# 0.1; 3807 places in 161 tiles).)
SHAPE = {"rail": (10.0, 0.0, 0.003), "tram": (8.0, 20.0, 0.008), "road": (8.0, 20.0, 0.02), "walk": (4.0, 0.0, 0.02)}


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


def rows_of(found, touch, strips, level=()):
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
    for i, s, j, q in level:
        # A street over the rails on their level is as high as they are.
        out.append(Row(add(strips[i].row(s), strips[j].row(q)), 0.0, 0.01, True, "level crossing"))
    return out


def grounded(c, s):
    """Whether a corridor is on the ground at station `s` (not on a deck, nor under cover)."""
    if c.support is None or len(c.support) != len(c.s):
        return False
    return c.support[int(np.clip(np.round(s / c.line.length * (len(c.s) - 1)), 0, len(c.s) - 1))] == "ground"


def limits_of(found, strips, group, shapes, seen=None, fallback=None, cover=None):
    """[(weights, least, about)]: gradients, and the space each route needs under another.
    `seen(xy)`: how high the ground is from above, or NaN. `fallback(corridor, why, stretches)`: a route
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
                    fallback(low, why.split(" at (")[0] + ": neither one level nor two, so no room limit under it", [(s[k] - 0.5, s[k] + 0.5, tuple(p[k].tolist()))])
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


def shared_floor(shape, band, lanes, ours, theirs, faces=None, seen=None):
    """What of a street's open ground (`shape`) lies in the covered part it goes on as (`band`), where
    both are on one level (`ours`, `theirs`: heights at points). The survey's outline runs on into the
    tunnel, and the open part's height says nothing past its end: that would be a second floor there.
    Not in the `lanes` of the open part's own streets: there it does say. Nor where the ground is
    seen a storey up, at the height of another street of the open part (`seen(points, height)`, asked
    patch by patch of `faces`): that is the street over the tunnel, up to the very portal.
    It stays open ground (what is over it is as it was), at the covered part's height."""
    both = shape.intersection(band).difference(lanes)
    if both.area < 0.05:
        return shapely.Polygon()
    both = shapely.union_all([p for side, p in over_under(both, ours, theirs) if side == 0])
    over = []
    for f, p in faces.cut(both) if faces else ():
        at = np.array(p.representative_point().coords)
        if seen(at, faces.height(f, at))[0] - theirs(at)[0] > APART:
            over.append(p)
    both = shapely.union_all([p for p in polygons_of(both.difference(shapely.union_all(over))) if p.area >= 0.05]) if over else both
    return both


def level_crossings(found, z, which=None, within=ALIKE):
    """Where a street and a railway cross on one level: [(street, its station, railway, its station)].
    By their axes, and their heights `z` before the fit (`Cover.rough`: never LiDAR's under a
    roof; where nobody has one there is no saying); not where one only runs along the other (UNDER),
    nor where a street ends on a track, as at a platform's end: it goes on past the vehicle's side."""
    out = []
    which = range(len(found)) if which is None else which
    for i in which:
        for j in which:
            a, b = found[i], found[j]
            if a.mode != "road" or b.mode != "rail" or not a.line.intersects(b.line):
                continue
            for p in shapely.get_parts(a.line.intersection(b.line)):
                if p.geom_type != "Point":
                    continue
                s, q = (float(shapely.line_locate_point(c.line, p)) for c in (a, b))
                if (s < b.need["half"] and 0.0 not in a.cuts) or (s > a.line.length - b.need["half"] and a.line.length not in a.cuts):
                    continue
                u, v = (shapely.get_coordinates(shapely.ops.substring(c.line, max(t - 1, 0), min(t + 1, c.line.length)))[[0, -1]] for c, t in ((a, s), (b, q)))
                u, v = u[1] - u[0], v[1] - v[0]
                if abs(u[0] * v[1] - u[1] * v[0]) < np.sin(np.radians(UNDER)) * np.hypot(*u) * np.hypot(*v):
                    continue
                on = [c.support is None or c.support[int(np.argmin(np.abs(c.s - t)))] == "ground" for c, t in ((a, s), (b, q))]
                if all(on) and abs(np.interp(s, a.s, z[i]) - np.interp(q, b.s, z[j])) < within:
                    out.append((i, s, j, q))
    return out


def beside_axis(c, part, got):
    """What a track's surface `got` leaves out of its vehicle's width along stretch `part` of its
    axis. The survey draws a viaduct in pieces, and `share` gives a track the pieces its axis runs
    in: one that ends beside the axis is another's, or nobody's, and a wheel has nothing under it.
    The axis is surveyed too, so a track lies there all the same."""
    if part.distance(got) > 0:
        return shapely.Polygon()
    band = part.buffer(c.need["half"] + MARGIN, cap_style="flat").difference(got)
    return shapely.union_all([p for p in polygons_of(band) if p.area > 0.01])


def joints(flat, high, strips=None):
    """The slots no wider than two of JOINT between a route's ground (`flat`) and its deck (`high`).
    Of a deck with no ground of its own in the window: those along `strips` of it."""
    if high.is_empty or (flat.is_empty and strips is None):
        return []
    both = shapely.union_all([flat, high], grid_size=0.01)
    shut = both.buffer(JOINT, join_style="mitre").buffer(-JOINT, join_style="mitre").difference(both)
    return [p for p in polygons_of(shut) if p.distance(high) < 0.02 and (not flat.is_empty or p.distance(strips) < 0.02)]


def bridges_of(c, ways, match=None):
    """Where the map has track `c` on a bridge: its own mapped ways that are one (`match` puts them
    on its survey axes), as far to each side as the track may lie off them."""
    axes = (match or {}).get("axes", {})
    own = set(c.sources) | {w for a in c.sources for w in axes.get(a, {})}
    return shapely.union_all([shapely.LineString(w["pts"][:, :2]).buffer(C.OFF + c.need["half"] + MARGIN, cap_style="flat")
                              for w in ways if w["id"] in own and w["tags"].get("bridge", "no") != "no" and len(w["pts"]) > 1])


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


def areal(g):
    """A shape's area without the lines and points that come with it where it only touches what it is
    cut by, as the window's edge: with one of those shapely gives it no boundary at all."""
    return shapely.union_all(polygons_of(g)) if g.geom_type == "GeometryCollection" else g


def over_under(both, ours, theirs):
    """What two routes' ground share (`both`), by which is over which there: [(side, shape)],
    side 1 where ours is over theirs by more than APART, -1 where theirs is over ours, 0 where
    they are on one level. `ours`, `theirs`: heights at points. Every piece is judged on its
    own (two routes can be side by side here and one over the other there); a piece too small
    to judge goes with the largest. Where all pieces agree, `both` comes back as it is."""
    def side(p):
        at = np.array(p.representative_point().coords)
        d = ours(at)[0] - theirs(at)[0]
        return 0 if abs(d) <= APART else 1 if d > 0 else -1
    pieces = polygons_of(both)
    judged = {n: side(p) for n, p in enumerate(pieces) if p.area >= 0.05}
    if len(set(judged.values())) < 2:
        return [(next(iter(judged.values())) if judged else side(both), both)]
    rest = judged[max(judged, key=lambda n: pieces[n].area)]
    said = [judged.get(n, rest) for n in range(len(pieces))]
    return [(s, shapely.union_all([p for p, q in zip(pieces, said) if q == s])) for s in (1, 0, -1) if s in said]


def assumed(bare, out):
    """`Result.assumed`: the metres in `out` of each route the survey draws no surface for
    (`bare`: [(route, support, lines)])."""
    told = [{"route": i, "support": kind, "metres": round(g.intersection(out).length, 1)} for i, kind, g in bare]
    return [a for a in told if a["metres"] > 0]


def plan(w):
    """The second stage: which corridors are one surface, and what each of these has in plan.
    Cuts w.found; sets here (the corridors near), group (of each corridor), ties, names (the
    groups), faces, dark, bare (what the survey has no surface for), and `owned`: the plan's
    ground, decks, covered, beside and own, each [(group, polygon)]; and `wider`: {group: what its
    tracks' decks have beside the survey's outlines, with the joints that makes}, and `shared`
    ({which of `ground`: (its outline before, [which of it a tunnel has a part of it as])})."""
    r, near, window = w.r, w.near, w.window
    data, found, match, cover = w.data, w.found, w.match, w.cover
    lidar, areas = w.lidar, w.areas
    over, by_deck, aloft, roofs = w.over, w.by_deck, w.aloft, w.roofs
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
    ground, decks, bare_ = [], [], []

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
        # (Nor under a roof over any of its streets: LiDAR has the roof there. Nor on one a street
        # of it is on: only that street reads it, `Cover.read`.)
        p = p[~shapely.intersects_xy(w.hide, *p.T)]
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
    # (Nor does it see the ground in a slot between two decks.)
    dark = shapely.union_all([C.shrunk(C.grown(over, C.SLOT / 2), C.SLOT / 2), aloft])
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
    crossing = [v for v in data["ways"] if len(v["pts"]) > 1 and (v["tags"].get("highway") or v["tags"].get("railway"))]
    crossing = (shapely.STRtree([shapely.LineString(v["pts"][:, :2]) for v in crossing]), crossing)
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
    wider, theirs = {}, shapely.union_all([areas.union("pavement", 0), areas.union("building", 0)])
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
                        bare_.append((found[i].id, kind, bare))
        # A deck and the ground it comes down onto are two outlines, and seldom quite meet. No
        # route has a slot across it there.
        slots = joints(flat[g], high[g])
        if slots:
            high[g] = shapely.union_all([high[g], *slots], grid_size=0.01)
        # A track's surface is as wide as what runs on it, also where the survey's outline is not.
        wheels = shapely.Polygon()
        # (A tunnel's band is as wide as that already, and has its roof: at a portal askew to the track
        # the strip takes none of it.)
        bored = shapely.union_all([p.intersection(window).buffer(found[i].need["beside"], cap_style="flat") for i in here if group[i] == g and found[i].mode in ("rail", "tram")
                                   for p in spans(found[i], ("covered",), 4.0 if found[i].mode == "rail" else 1.0)])
        for i in here:
            for kind in ("ground", "deck") if group[i] == g and found[i].mode in ("rail", "tram") else ():
                for part in spans(found[i], (kind,)):
                    more = beside_axis(found[i], part.intersection(window), shapely.union_all([flat[g], high[g], bored]))
                    for o in names if not more.is_empty else ():
                        for s in drawn[o] if o != g else ():
                            # (Not over a neighbour's on its level: that is as good to stand on.)
                            for side, both in over_under(more.intersection(s), lambda p: rough(g, p), lambda p: rough(o, p)) if more.intersection(s).area > 0.01 else ():
                                if not side:
                                    more = more.difference(both)
                    wheels = shapely.union_all([wheels, more])
                    # On a deck, or where the map has the track on a bridge, it is a deck, and
                    # open below (`beneath`): no survey outline says that anything is solid there.
                    up = more if kind == "deck" or more.is_empty else more.intersection(bridges_of(found[i], data["ways"], match))
                    if up.area > 0.01:
                        high[g] = shapely.union_all([high[g], up], grid_size=0.01)
                        wider[g] = shapely.union_all([wider.get(g, shapely.Polygon()), up], grid_size=0.01)
                        more = more.difference(up)
                    # On the ground it takes no more than what the survey leaves open: a pavement or
                    # a building beside the track has its own outline, and stays as it is. And a tram
                    # lies in the street's paving: what is beside it is as good to stand on.
                    more = more.difference(theirs) if found[i].mode == "rail" and not more.is_empty else shapely.Polygon()
                    if more.area > 0.01:
                        flat[g] = shapely.union_all([flat[g], more], grid_size=0.01)
        # (A slot only the strips for the wheels make so narrow is closed too, but as a deck, open
        # below as they are: nothing says that it is solid.)
        slots = [p for p in joints(flat[g], high[g], wheels) if p.area > 0.01] if not wheels.is_empty else ()
        if slots:
            wider[g] = shapely.union_all([wider.get(g, shapely.Polygon()), *slots], grid_size=0.01)
            high[g] = shapely.union_all([high[g], *slots], grid_size=0.01)
        for into, shapes in ((ground, flat), (decks, high)):
            if not shapes[g].is_empty:
                into.append((g, shapes[g]))
    r.assumed = assumed(bare_, w.out)
    level = level_crossings(found, [w.cover.rough(c) for c in found], here)
    # Two routes' ground can't be one patch of ground: the higher is carried over the lower.
    for k, (g, shape) in enumerate(ground):
        for q, (o, other) in enumerate(ground):
            if q <= k or not shape.intersects(other):
                continue
            both = shape.intersection(other)
            if both.area < 0.05:
                continue
            # (They can be on one level in one place and on two in another.)
            for side, both in over_under(both, lambda p: rough(g, p), lambda p: rough(o, p)):
                if side:
                    up = k if side > 0 else q
                    decks.append((ground[up][0], both))
                else:
                    p = np.array(both.representative_point().coords)
                    up = k if rough(g, p)[0] >= rough(o, p)[0] else q
                    # Side by side on one level (a street along the edge of a railway's yard):
                    # each has what is nearer to it.
                    near_ = [(n, l) for n in (k, q) for i in here if group[i] == ground[n][0]
                             for l in shapely.get_parts(found[i].line.intersection(both.buffer(MODES["road"]["sheet"]))) if l.geom_type == "LineString" and l.length > 0.5]
                    if len({n for n, _ in near_}) == 2:
                        halves = voronoi(both, near_)
                        # (But a street that crosses the tracks on their level goes on across them, its
                        # lane as wide as ever: shared by nearness alone it has a waist at every rail.)
                        for i, s, j, _ in level:
                            m, n = (next((x for x in (k, q) if ground[x][0] == group[y]), None) for y in (i, j))
                            if m is not None and n is not None:
                                lane_ = shapely.ops.substring(found[i].line, max(s - 2 * BED, 0), min(s + 2 * BED, found[i].line.length)).buffer(LANE, cap_style="flat").intersection(both)
                                halves[m] = shapely.union_all([halves.get(m, shapely.Polygon()), lane_], grid_size=0.01)
                                halves[n] = halves.get(n, shapely.Polygon()).difference(lane_)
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
    w.found, w.here, w.group, w.ties, w.names, w.faces, w.dark, w.bare = found, here, group, ties, names, faces, dark, bare_
    w.wider = wider
    w.shared = {}  # ({which of `ground`: (its outline before, [which of `ground` a part of it is now])})
    for i, _, j, _ in ties:
        for a, b in ((group[i], group[j]), (group[j], group[i])):
            lanes = shapely.union_all([p.buffer(LANES, cap_style="flat") for o in here if group[o] == a for p in spans(found[o], ("ground",), 0)])
            for band in [p for h, p in covered if h == b and a != b]:
                for n, (g, p) in enumerate(ground):
                    both = shared_floor(p, band, lanes, lambda q: rough(a, q), lambda q: rough(b, q), faces, lambda q, z: nearest(a, q, z)) if g == a else shapely.Polygon()
                    if not both.is_empty:
                        w.shared.setdefault(n, (p, []))[1].append(len(ground))
                        ground[n] = (g, p.difference(both))
                        ground.append((b, both))
    w.owned = {"ground": ground, "decks": decks, "covered": covered, "beside": beside, "own": own}
    w.lap("plan")


def transport(w):
    """The third stage: the heights of every route, in one fit. Sets w.limits, and on w.r the
    fit, the strips and the profiles."""
    r, found, group, ties, faces, cover, fixed = w.r, w.found, w.group, w.ties, w.faces, w.cover, w.fixed
    strips = [Strip(c.id, c.line.length, *SHAPE[c.mode], **(fixed.shifts(c, SHAPE[c.mode]) if fixed else {})) for c in found]
    place(strips)
    rows = rows_of(found, r.touch, strips, level_crossings(found, [cover.rough(c) for c in found], within=TIED))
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
    limits, crossings = limits_of(found, strips, group, w.owned["ground"] + w.owned["decks"], from_above, C.fall, cover)
    dropped, hit = set(), set()
    key = lambda a: (a["route"], a.get("over") or a["what"].split(" ")[1])  # (gradient, crossfall, or room under a route)
    while True:
        try:
            z, r.fit = solve(strips, rows, [(v, -np.inf if k in dropped else least, a) for k, (v, least, a) in enumerate(limits)], fixed=fixed.values(found, strips) if fixed else None)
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
    w.limits = limits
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
    w.lap("transport")


def edge_heights(lines, g, near=0.1):
    """[n, 3]: the survey's lines on the ground's level that run along or through `g`, where they
    enter and leave it and at their own points in it."""
    out, g = [np.empty((0, 3))], g.buffer(near)
    for l in lines:
        v = l["pts"][np.isfinite(l["pts"][:, 2])]
        if l["level"] or l["kind"] not in LINES or len(v) < 2:
            continue
        line = shapely.LineString(v[:, :2])
        if line.intersects(g):
            xy = shapely.get_coordinates(line.intersection(g))
            at = np.r_[0, np.cumsum(np.hypot(*np.diff(v[:, :2], axis=0).T))]
            out.append(np.column_stack([xy, np.interp(shapely.line_locate_point(line, shapely.points(xy)), at, v[:, 2])]))
    return np.vstack(out)


def surfaces(w):
    """The fourth stage: each group's surface at its solved heights, and the platforms. Sets
    ground, decks, covered, beside and own (`owned` with surfaces for groups), raised (the
    platforms, to look up), vague, two, paved and outside (for `lie`)."""
    r, near, window, found, here, group, names, faces = w.r, w.near, w.window, w.found, w.here, w.group, w.names, w.faces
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
                        k[k] = np.abs(a.running(s[k]) - b.running(sb[k], tb[k])) > SAME
                        for c, at in ((a.c, s[k]), (b.c, sb[k])):
                            C.fall(c, f"{a.c.id} and {b.c.id} are one surface at two heights", [(q - 1.0, q + 1.0, tuple(xy)) for q, xy in zip(at, a.c.at(s[k]).tolist())])
        first = max(who, key=lambda p: p.c.line.intersection(near).length)
        deck = any(p.c.bridges for p in who)
        name = f"{first.c.mode}/{first.c.sources[0].split('/')[1]}" + (f"@{first.c.id.split('@')[1]}" if "@" in first.c.id else "")
        r.surfaces[g] = Surface(name, who, 0, "rail" if first.c.mode == "rail" else "street", 4.0 if deck else 0.0)
    ground, decks, covered, beside, own = ([(r.surfaces[g], p) for g, p in w.owned[k]] for k in ("ground", "decks", "covered", "beside", "own"))
    # Nor is there a slot where a deck comes to the edge of other ground as high as it is, as
    # to a roof with streets on it.
    ends = shapely.STRtree(faces.shapes)
    for n, (s, shape) in enumerate(decks):
        level, high = [], []
        for f in ends.query(shape, predicate="dwithin", distance=2 * JOINT):
            q = shapely.get_coordinates(shapely.shortest_line(faces.shapes[f], shape))
            if len(q) and abs(faces.height(int(f), q[:1])[0] - s.at(q[-1:])[0]) < SAME:
                level.append(faces.shapes[f].difference(shape)), high.append(int(f))
        if level:
            level = shapely.union_all(level, grid_size=0.01)
            both = shapely.union_all([shape, level], grid_size=0.01)
            joint = both.buffer(JOINT, join_style="mitre").buffer(-JOINT, join_style="mitre").difference(both)
            joint = [p for p in polygons_of(joint) if p.distance(shape) < 0.02 and p.distance(level) < 0.02]
            # (As high there too: a patch is long, and the deck may be beside it further on. The
            # survey's lines on the ground say so before LiDAR, which at a brink has what is
            # below it.)
            for p in list(joint):
                q = np.array(p.representative_point().coords)
                z = [faces.height(f, q)[0] for f in high if faces.shapes[f].distance(p) < 0.02]
                if not any(np.isnan(z)) and min(np.abs(np.array(z) - s.at(q)[0]), default=0) >= SAME:
                    told = edge_heights(w.data["lines"], p)
                    if not len(told) or np.abs(told[:, 2] - s.at(told[:, :2])).max() >= SAME:
                        joint.remove(p)
            decks[n] = (s, areal(shapely.union_all([shape, *joint], grid_size=0.01).intersection(window)))
        joint = slots(*decks[n], ground)
        if joint:
            decks[n] = (s, areal(shapely.union_all([decks[n][1], *joint], grid_size=0.01).intersection(window)))
    r.platforms, r.unwalked = F.platforms(w.data, r.profiles, w.lidar, window, w.unseen)
    w.raised = shapely.STRtree([p.shape for p in r.platforms])
    # Nor is there a slot where a street comes to the end of a platform as high as it is: what is
    # drawn there is the track bed, too narrow for anything to stand on.
    tracks = shapely.union_all([p.c.line.buffer(p.c.need["half"] + MARGIN) for p in r.profiles if p.c.mode in ("rail", "tram")])
    for n, (s, shape) in enumerate(ground):
        slot = [q for p in r.platforms if s.kind != "rail" for q in onto_platform(s, shape, p, tracks)]
        if slot:
            slot = shapely.union_all(slot, grid_size=0.01)
            ground = [(o, g.difference(slot)) if o is not s and g.intersects(slot) else (o, g) for o, g in ground]
            ground[n] = (s, shapely.union_all([ground[n][1], slot], grid_size=0.01))
    w.vague = shapely.union_all([p for i in here for p in spans(found[i], ("covered", "deck"))]).buffer(MODES["road"]["sheet"])
    shapely.prepare(w.vague)
    # (Whether a surface is on more than one level near any of it.)
    w.two = {id(s): any(a.c.line.distance(b.c.line) < 2 * MODES["road"]["sheet"] and abs(np.median(a.running(a.c.s)) - np.median(b.running(b.c.s))) > 0.5 for a in s.members for b in s.members) for s in r.surfaces.values()}
    # (What each of those has on the ground, a hair more than its outlines.)
    w.paved = {id(s): shapely.union_all([p for o, p in ground if o is s]).buffer(EDGE) for s in r.surfaces.values() if w.two[id(s)]}
    for g in w.paved.values():
        shapely.prepare(g)
    w.outside = {}  # (what `ahead` has looked up)
    w.ground, w.decks, w.covered, w.beside, w.own = ground, decks, covered, beside, own


def slots(s, shape, ground):
    """The slots a joint wide (JOINT) between deck `s` (its outline `shape`) and a street on the
    ground (`ground`: [(surface, outline)]) that one route runs on, cut in two where it lands
    (`corridors.cut`): on that route's lanes, where both are at one height, and with paving all
    round it (the tip of a wider island is no slot). What is below is no place in the street.
    By the map's lines and the solved heights: no LiDAR."""
    whole = lambda c: c.id.split("@")[0]
    lines = {}
    for m in s.members:
        if "@" in m.c.id:
            lines.setdefault(whole(m.c), []).append(m.c.line)
    near = []
    for o, p in ground:
        on = [l for m in o.members if m.c.id not in {n.c.id for n in s.members} for l in [m.c.line, *lines.get(whole(m.c), ())] if whole(m.c) in lines]
        if on and p.distance(shape) < 2 * JOINT:
            near.append((o, p, shapely.union_all(on)))
    if not near:
        return []
    clip = shape.buffer(4 * JOINT)
    near = [(o, p.intersection(clip), l) for o, p, l in near]
    both = shapely.union_all([shape, *(p for _, p, _ in near)], grid_size=0.01)
    shut, out = both.buffer(JOINT, join_style="mitre").buffer(-JOINT, join_style="mitre"), []
    for q in polygons_of(shut.difference(both)):
        if q.buffer(0.02).difference(shut).area > 0.001:
            continue
        xy = shapely.get_coordinates(q)
        if q.distance(shape) < 0.02 and any(q.distance(p) < 0.02 and q.distance(l) < LANES and np.abs(o.at(xy) - s.at(xy)).max() < SAME for o, p, l in near):
            out.append(q)
    return out


def onto_platform(s, shape, platform, tracks):
    """The slots a joint wide (JOINT) between street `s` (its ground `shape`) and a platform, on
    the street's own line and where both are at one height (ALIKE), less what is in a train's way
    (`tracks`)."""
    if shape.distance(platform.shape) > 2 * JOINT:
        return []
    near = shape.intersection(platform.shape.buffer(4 * JOINT))
    both = shapely.union_all([platform.shape, near], grid_size=0.01)
    shut, out = both.buffer(JOINT, join_style="mitre").buffer(-JOINT, join_style="mitre").difference(both), []
    for q in polygons_of(shut):
        xy = shapely.get_coordinates(q)
        if max(q.distance(platform.shape), q.distance(near)) < 0.02 and min(m.c.line.distance(q) for m in s.members) < MODES["road"]["half"] and np.abs(s.at(xy) - platform.at(xy)).max() < ALIKE:
            out += polygons_of(q.difference(tracks))
    return out


def on_platform(w, xy):
    """The platform at each point, or -1."""
    out_ = np.full(len(xy), -1)
    a, b = w.raised.query(shapely.points(xy), predicate="intersects")
    out_[a] = b
    return out_


def ahead(w, s, xy, face):
    """For `lie`: how far points are from the street's line, and the ground there. Asked
    for many at once."""
    known = w.outside.setdefault((id(s), face), {})
    keys = [tuple(p) for p in np.round(xy, 4)]
    new = [i for i, k in enumerate(keys) if k not in known]
    if new:
        p = xy[new]
        far = nearest_of([m.c for m in s.members], p)[2]
        seen = np.full(len(p), np.nan)
        out_ = far > OUT_OF_LANE[0]
        seen[out_] = w.faces.height(face, p[out_])
        known.update({keys[i]: v for i, v in zip(new, zip(far, seen))})
    return np.array([known[k] for k in keys]).T


def goes_on(paved, a, b):
    """Whether a street's ground (`paved`) goes on straight from a point to one on its line. (The
    map's line may leave the survey's outline by OFF_LINE at its end: that is no gap.)"""
    line = shapely.LineString([a, b])
    if paved.covers(line):
        return True
    gaps_ = [g for g in shapely.get_parts(line.difference(paved)) if g.length > 0]
    return all(g.distance(shapely.Point(b)) < 0.01 and g.length < OFF_LINE for g in gaps_)


def lie(w, s, xy, face, middle=None):
    """A street's surface in a patch. Its own height and lean hold for its lanes; paving
    further out lies as the ground there does. `middle`: where the cell is, if not in the middle
    of the points."""
    z = s.at(xy)
    if s.kind == "rail" or face < 0:
        return z
    middle = xy.mean(0) if middle is None else middle
    far, there = ahead(w, s, xy, face)
    seen = np.nan
    if w.two[id(s)] or np.ptp(z) > CLIFF:
        seen = w.faces.height(face, middle[None])[0]
    # (Of a street on two levels, the one its own ground goes on to, not one over a wall or a bank.)
    first = s.reached(middle, lambda p: goes_on(w.paved[id(s)], middle, p), OUT_OF_LANE[1]) if w.two[id(s)] else None
    if np.ptp(z) > CLIFF or abs(np.median(z) - seen) > SAME or first is not None:
        z = s.on_side(xy, middle, seen, lambda p: shapely.intersects_xy(w.faces.shapes[face].buffer(0.05), *p), first)
    share = np.clip((far - OUT_OF_LANE[0]) / (OUT_OF_LANE[1] - OUT_OF_LANE[0]), 0, 1)
    if (share > 0).any():
        away = there - z
        # (Beside a tunnel or a bridge what is seen may be the other level.)
        can = np.isfinite(away) & ((np.abs(away) < SAME) | ~shapely.contains_xy(w.vague, *xy.T))
        z = z + np.where(can, share * away, 0)
    return z
