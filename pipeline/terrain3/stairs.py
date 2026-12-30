"""Stairs in the open: the height of every mapped flight along its own line.

A flight is narrower than the land can tell apart from what is beside it: next to a wall the land's
fit reads no LiDAR, and takes a flight for a piece of the ground above it or below it. But the flight is
mapped, and LiDAR has it all the way up. So the flights, and the first metres of the paths they
join, are one net of heights: what LiDAR says on their lines (the less the more it is spread there),
the surfaces they end on, and the steps the map counts, which only say what nothing else does. A
flight an end of which nothing says the height of is not drawn: `drawn` leaves it out.

LiDAR is never read under a deck, a roof or a cover: `seen` is NaN there.
"""
import heapq

import numpy as np
import shapely
import shapely.ops
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve

from .afoot import FLIGHT, TREAD, levels
from .corridors import DRIVEN, WALKED

EVERY = 0.5      # m between two heights of a line
ON = 12.0        # m of a path that a flight joins, from there on, that are solved with it
COUNTED = 0.15   # of a flight's climb, how far off it may be if its steps are counted ...
GUESSED = 0.4    # ... of its length by FLIGHT, if not (as `afoot.rise`)
GOES = 0.06      # m a path may rise or fall over EVERY
READ = 0.1       # m: LiDAR's own error, where it is even
EVEN = {True: 1.3, False: 1.0}  # m within 3 x 3 m: LiDAR this spread is a flight's own slope (True), a path's
SMEAR = 0.25     # m of error more, a metre it is spread more than that (and its square): a wall is beside it
STEEPEST = 0.62  # m a metre: what one goes up without a wall in the way
SURE = 0.5       # m: a flight with an end less sure than this is not drawn
BRIDGE = 4.0     # m: a path on a bridge the survey has is as high as a deck this near
FAR = 6.0        # m: from how far off LiDAR speaks for the land out of the window
BESIDE = 2.0     # m: how far the survey's lines speak for a path
BACKED = 0.3     # m: the land this near what is read on a path is right there
UNDER = 1.0      # m: and lower than stairs could be by this, what LiDAR has under a flight is not it
LIMIT, LOOSE = 0.03, 0.1  # m: how firmly STEEPEST holds, over EVERY; and the less where LiDAR itself has a wall
LADDER = 1.3     # m a metre: a flight that would be steeper has its ends on two sides of a wall, and is not drawn
SAME = 0.1       # m: the land this near the height it is to have is left as it is
TURN = 0.5       # m: two stretches of a flight nearer than this in height are one floor where it bends
RUNS_OUT = 0.35  # m: the ground this near its end in height is run out into
SHARP = 40.0     # degrees: a flight that bends more than this has a landing there, and its two arms are floors of their own
HALF, LEAST = 1.2, 0.5  # m: half its width if that is not mapped, and at least, between walls


def open_(t, kinds=WALKED):
    """Whether a mapped way is walked in the open: on no bridge, in nothing, and on no floor below."""
    return t.get("highway") in kinds and all(t.get(k, "no") == "no" for k in ("bridge", "tunnel", "covered", "indoor")) and t.get("location") not in ("indoor", "underground") \
        and levels(t)[0] >= 0 and t.get("conveying", "no") == "no" and t.get("area") != "yes"


def key(p):
    return tuple(np.round(p[:2], 1).tolist())


def climb(t, long_):
    """(how much higher a flight's end is than its start, by the map; how far off that may be)"""
    n = t.get("step_count", "")
    up = int(n) * TREAD if n.isdigit() and int(n) else 0.0
    # (A count that makes it steeper than stairs are, or hardly climb, is of something else.)
    told = 0.2 * long_ < up < 0.9 * long_
    up, off = (up, COUNTED * up) if told else (long_ * FLIGHT, GUESSED * long_ * FLIGHT)
    way = t.get("incline", "")
    return (up, off) if way == "up" else (-up, off) if way == "down" else (0.0, up + off)


class Piece:
    """A flight, or what of a path is near one (`steps` False), with a height at each of its stations. `on`: whether
    the way goes on past its two ends."""

    def __init__(self, way, line, steps, long_, on=(False, False)):
        self.id, self.tags, self.line, self.steps, self.long, self.on = way["id"], way["tags"], line, steps, long_, on
        at = shapely.line_locate_point(line, shapely.points(shapely.get_coordinates(line)))
        self.s = np.unique(np.round(np.r_[at, np.linspace(0, line.length, max(int(np.ceil(line.length / EVERY)), 1) + 1)], 3))
        self.xy = shapely.get_coordinates(shapely.line_interpolate_point(line, self.s))
        self.corner = np.isin(self.s, np.round(at, 3))
        self.z = self.sd = self.read = self.wide = self.kept = None


def pieces(ways, skip=(), more=()):
    """The open flights of `ways`, but `skip`, and of the paths and streets what is less than ON metres from the end
    of one, or from where a way joins one on its way up, on foot: from one way into the next. `more`: and from these points (`key`)."""
    ways = [w for w in ways if len(w["pts"]) > 1 and w["id"] not in skip and open_(w["tags"], WALKED | DRIVEN)]
    out = [Piece(w, g, True, g.length) for w in ways if w["tags"]["highway"] == "steps" for g in [shapely.LineString(w["pts"][:, :2])] if g.length > EVERY]
    paths = [w for w in ways if w["tags"]["highway"] != "steps"]
    along = [np.r_[0, np.cumsum(np.hypot(*np.diff(w["pts"][:, :2], axis=0).T))] for w in paths]
    names = [[key(p) for p in w["pts"]] for w in paths]
    to = {}
    for at, ks in zip(along, names):
        for a, b, l in zip(ks[:-1], ks[1:], np.diff(at)):
            to.setdefault(a, []).append((b, l)), to.setdefault(b, []).append((a, l))
    far = {key(p): 0.0 for q in out for p in q.xy[q.corner]} | dict.fromkeys(more, 0.0)
    heap = [(0.0, k) for k in far]
    while heap:
        d, k = heapq.heappop(heap)
        for m, l in to.get(k, ()) if d <= far[k] else ():
            if d + l < min(far.get(m, np.inf), ON):
                far[m] = d + l
                heapq.heappush(heap, (d + l, m))
    for w, at, ks in zip(paths, along, names):
        runs = []
        for a, b in sorted((max(x - ON + far[k], 0), min(x + ON - far[k], at[-1])) for x, k in zip(at, ks) if k in far):
            if runs and a <= runs[-1][1]:
                runs[-1][1] = max(b, runs[-1][1])
            else:
                runs.append([a, b])
        g = shapely.LineString(w["pts"][:, :2])
        out += [Piece(w, shapely.ops.substring(g, a, b), False, g.length, (a > 0 or far.get(ks[0], ON) > ON - EVERY, b < at[-1] or far.get(ks[-1], ON) > ON - EVERY)) for a, b in runs if b - a > EVERY]
    return out


def clear_of(q, z, decks):
    """Whether a flight stands clear of the ground LiDAR has there (`z`): it ends on a bridge's deck (`decks`: {`key`: height}),
    and beside that LiDAR is lower than stairs can have come down."""
    for k in (0, -1):
        h = decks.get(key(q.xy[k]))
        if h is not None and (z < h - STEEPEST * np.abs(q.s - q.s[k]) - UNDER)[np.isfinite(z)].any():
            return True
    return False


def backed(z, s, *said):
    """Where the land (`z`, at the stations `s`) is as high as something says it is (`said`: LiDAR, the survey), or
    between two that disagree; and where that is so over a metre of the line at least with no wall in it."""
    ok, out = (z > np.fmin.reduce(said) - BACKED) & (z < np.fmax.reduce(said) + BACKED), np.zeros(len(z), bool)
    part = np.cumsum(np.r_[0, np.abs(np.diff(z)) > STEEPEST * np.diff(s) + SAME])
    for p in range(part[-1] + 1):
        on = np.flatnonzero(part == p)
        cut = np.flatnonzero(np.diff(np.r_[False, ok[on], False].astype(int)))
        for a, b in zip(cut[::2], cut[1::2]):
            out[on[a:b]] = b - a > 2 or b - a == len(z)
    return ok, out


def solve(items, seen, spread, held, land, at_ends=None, decks=None, surveyed=None):
    """Sets each piece's `z` and `sd` (how unsure), what was `read` there (`wide`: how far that is spread), and where a
    path is `kept` as the land has it.
    `seen(xy)`: LiDAR, NaN where it is not read; `spread(xy)`: of the squares round a point; `held(xy)`:
    the height of the street or platform a point is on, else NaN; `land(xy)`: the solved land;
    `at_ends`: {`key` of a point: the height of the deck or the subway that ends there};
    `decks`: those of them that are bridges'; `surveyed(xy)`: the survey's height of the open ground at a
    point, NaN where it has none near.

    A path is no evidence of a flight's height but by the land it lies on: that was solved from the survey, the
    streets and LiDAR over far more than its line. So where the land agrees with what is read on the path (`backed`), it
    stays, and holds the flight that ends there as a street does. Only from a flight's end to there does a path go with the flight; there it
    takes the survey before LiDAR. (Not a flight: a kerb beside one is at its foot or its top.)"""
    at_ends, decks, node, ids = at_ends or {}, decks or {}, {}, []
    for k, q in enumerate(items):
        ids.append(np.array([node.setdefault(key(p) if c else (k, n), len(node)) for n, (p, c) in enumerate(zip(q.xy, q.corner))]))
    n = len(node)
    if not n:
        return
    rows = []  # ({node: weight}, value, sigma, whether it is a reading)
    pairs, fixed = [], np.zeros(n, bool)
    many = np.bincount(np.concatenate([i[[0, -1]] for i in ids]), minlength=n)
    uses = np.bincount(np.concatenate([np.unique(i) for i in ids]), minlength=n)
    given = {node[p] for p in at_ends if p in node}
    fixed[list(given)] = True
    for q, i in zip(items, ids):
        z, wide, on = seen(q.xy), spread(q.xy), held(q.xy)
        if q.steps:
            if clear_of(q, z, decks):
                z = np.full(len(z), np.nan)
            q.kept = np.zeros(len(z), bool)
        else:
            own, ground = surveyed(q.xy) if surveyed is not None else np.full(len(z), np.nan), land(q.xy)
            right, q.kept = backed(ground, q.s, z, own)
            q.kept &= ~np.isfinite(on) & ~np.isin(i, list(given))
            # (Where nothing is read, nothing says it is wrong, unless beside that it is.)
            blind = np.isfinite(ground) & ~np.isfinite(z) & ~np.isfinite(own) & ~np.isfinite(on)
            wrong = np.isfinite(ground) & ~blind & ~np.isfinite(on) & ~right
            told_ = np.array([at_ends.get(key(p), np.nan) if c else np.nan for p, c in zip(q.xy, q.corner)])
            blind &= ~np.isfinite(told_)
            wrong = np.where(np.isfinite(told_), ~(np.abs(told_ - ground) < BACKED), wrong)
            cut = np.flatnonzero(np.diff(np.r_[False, blind, False].astype(int)))
            for a, b in zip(cut[::2], cut[1::2]):
                q.kept[a:b] = not (a > 0 and wrong[a - 1] or b < len(z) and wrong[b])
            # (Nor does it move between two such stretches, where nothing joins it: it goes over a wall there, on steps or not (`afoot`).)
            cut = np.flatnonzero(np.diff(np.r_[False, ~q.kept, False].astype(int)))
            for a, b in zip(cut[::2], cut[1::2]):
                if a and b < len(z) and (uses[i[a:b]] < 2).all():
                    q.kept[a:b] = np.isfinite(ground[a:b]) & ~np.isfinite(on[a:b])
            for k in (0, -1):
                if not q.kept[k] and np.isfinite(ground[k]) and not np.isfinite(on[k]) and i[k] not in given:
                    if q.on[k]:
                        q.kept[k] = True
                    elif many[i[k]] < 2 and not blind[k]:
                        rows.append(({i[k]: 1.0}, ground[k], 0.3, True))
            rows += [({i[k]: 1.0}, ground[k], 0.05, False) for k in np.flatnonzero(q.kept)]
            fixed[i[q.kept]] = True
            z, wide = np.where(np.isfinite(own), own, z), np.where(np.isfinite(own), 0.0, wide)
        fixed[i[np.isfinite(on)]] = True
        q.read, q.wide = z, wide
        q.around = spread(q.xy)
        for k in range(len(i)):
            if np.isfinite(on[k]):
                rows.append(({i[k]: 1.0}, on[k], 0.03, False))
            elif np.isfinite(z[k]) and not q.kept[k]:
                # (Neighbouring readings are of the same squares: two of them say as much as one.)
                over = max(wide[k] - EVEN[q.steps], 0)
                rows.append(({i[k]: 1.0}, z[k], 1.4 * (READ + SMEAR * (over + over ** 2)), True))
    for q, i in zip(items, ids):
        up, off = climb(q.tags, q.long) if q.steps else (0.0, 0.0)
        over = np.fmax(np.maximum(q.around[:-1], q.around[1:]) - EVEN[q.steps], 0)
        for a, b, l, o in zip(i[:-1], i[1:], np.diff(q.s), over):
            # (The land goes on as it does, a wall in it and all.)
            if a != b and (q.steps or not (fixed[a] and fixed[b])):
                rows.append(({b: 1.0, a: -1.0}, up * l / q.long, off * np.sqrt(l / q.long) + 0.005 if q.steps else GOES * np.sqrt(l / EVERY), False))
                pairs.append((a, b, STEEPEST * l, LIMIT * (1 + LOOSE * o ** 2)))
    rows += [({node[p]: 1.0}, z, 0.05, False) for p, z in at_ends.items() if p in node]

    def system(rows):
        r = [k for k, (q, *_) in enumerate(rows) for _ in q]
        A = sparse.csr_matrix(([v for q, *_ in rows for v in q.values()], (r, [m for q, *_ in rows for m in q])), (len(rows), n))
        return A, np.array([v for _, v, *_ in rows]), np.array([s for *_, s, _ in rows]), np.array([o for *_, o in rows])

    def sure(A, weight, sigma):
        """How unsure each node is, net by net."""
        N, sd = (A.T @ sparse.diags(weight / sigma ** 2) @ A + 1e-8 * sparse.eye(n)).tocsc(), np.zeros(n)
        part = connected_components(N, directed=False)[1]
        for p in range(part.max() + 1):
            k = np.flatnonzero(part == p)
            sd[k] = np.sqrt(np.diag(np.linalg.inv(N[k][:, k].toarray())))
        return sd

    def ladder(z, sd=None):
        """The steepest of what is mapped as a flight and is none: its number, or None."""
        up = [abs(z[i[-1]] - z[i[0]]) / (LADDER * q.line.length) if q.steps and (sd is None or max(sd[i[0]], sd[i[-1]]) < SURE) else 0 for q, i in zip(items, ids)]
        return int(np.argmax(up)) if max(up) >= 1 else None
    steep, none = {}, None
    for turn in range(12):
        A, want, sigma, read = system(rows + [({b: 1.0, a: -1.0}, v, e, False) for (a, b), (v, e) in steep.items()])
        weight = np.ones(len(want))
        for _ in range(8):
            W = sparse.diags(weight / sigma ** 2)
            N = (A.T @ W @ A + 1e-8 * sparse.eye(n)).tocsc()
            z = np.atleast_1d(spsolve(N, A.T @ (W @ want)))
            weight = np.where(read, 1 / (1 + ((A @ z - want) / sigma / 2.5) ** 2), 1.0)
        # (Before any limit is set: what is beside it would give way to that.)
        if not turn and ladder(z) is not None and (none := ladder(z, sure(A, weight, sigma))) is not None:
            break
        more = {(a, b): (np.sign(z[b] - z[a]) * most, e) for a, b, most, e in pairs if (a, b) not in steep and abs(z[b] - z[a]) > most + 0.01}
        if not more:
            break
        steep |= more
    # (Of what is measured, not of the limits set since.)
    sd = sure(A[:len(rows)], weight[:len(rows)], sigma[:len(rows)])
    for q, i in zip(items, ids):
        q.z, q.sd = z[i], sd[i]
    # A ladder says nothing of the height of what it joins: the rest once more without the steepest.
    none = ladder(z) if none is None else none
    if none is not None:
        solve([q for k, q in enumerate(items) if k != none], seen, spread, held, land, at_ends, decks, surveyed)


def told(q):
    """Whether a flight's height is known: both its ends are sure, and one can climb from one to the other, with no wall on the way."""
    return max(q.sd[0], q.sd[-1]) < SURE and abs(q.z[-1] - q.z[0]) < LADDER * q.line.length and (np.abs(np.diff(q.z)) < LADDER * np.diff(q.s) + SAME).all()


def drawn(items, land, held):
    """What of the solved pieces is drawn: [(piece, first station, last station)]. A flight whole, where it is `told`
    and the land is not as it is anyway; of the paths that a drawn flight can be walked from, what is not as the land has it."""
    out, ends = [], set()
    for q in items:
        if q.steps and told(q):
            ends |= {key(p) for p in q.xy[[0, -1]]}
            on = held(q.xy)
            if (np.abs(np.where(np.isfinite(on), on, land(q.xy)) - q.z) > SAME).any():
                out.append((q, 0, len(q.s) - 1))
    # (From way to way: what a drawn flight can be walked from, in the net.)
    near, more = set(ends), True
    while more:
        more = {key(p) for q in items if not q.steps and near & (ks := {key(p) for p in q.xy[q.corner]}) for p in q.xy[q.corner]} - near
        near |= more
    for q in items:
        if not q.steps and near & {key(p) for p in q.xy[q.corner]}:
            off = ~(np.abs(land(q.xy) - q.z) <= SAME) & ~np.isfinite(held(q.xy)) & ~q.kept
            cut = np.flatnonzero(np.diff(np.r_[False, off, False].astype(int)))
            out += [(q, max(a - 1, 0), min(b, len(q.s) - 1)) for a, b in zip(cut[::2], cut[1::2])]
    return out


def turned(q, a, b, half):
    """The stations `a` to `b` of a piece, parted half way round where it comes back beside itself, less than its width
    away and on another height: [(first, last)]. (Each arm is a floor of its own, with a wall between.)"""
    d = np.hypot(*(q.xy[a:b + 1, None] - q.xy[None, a:b + 1]).transpose(2, 0, 1))
    s, z = q.s[a:b + 1], q.z[a:b + 1]
    # (Round a sharp bend it is parted anyway: `arms`.)
    bent = np.searchsorted(bends(q.line), s)
    i, j = np.nonzero(np.triu((s[None] - s[:, None] > 1.5 * d + 1) & (d < 2 * half) & (np.abs(z[None] - z[:, None]) > TURN) & (bent[None] == bent[:, None])))
    if not len(i):
        return [(a, b)]
    k = np.argmin(s[j] - s[i])
    m = a + int(np.argmin(np.abs(s - (s[i[k]] + s[j[k]]) / 2)))
    return [(a, b)] if m in (a, b) else turned(q, a, m, half) + turned(q, m, b, half)


def landings(line, s, z):
    """The heights `z` (at `s`) of a flight, level round each sharp bend: LEAST to both sides of it, less where the
    steps between two would be as steep as a ladder. What it climbs is climbed in between."""
    at = bends(line)
    if not len(at):
        return s, z
    ends = np.r_[0, at, line.length]
    flat = np.r_[0, np.full(len(at), LEAST), 0]
    for k, (a, b) in enumerate(zip(ends[:-1], ends[1:])):
        up = np.abs(np.diff(np.interp([a, b], s, z)))[0]
        room = max((b - a) - up / STEEPEST, 0) / max((flat[k] > 0) + (flat[k + 1] > 0), 1)
        flat[k], flat[k + 1] = min(flat[k], room), min(flat[k + 1], room)
    to, of = [], []  # (where on the line, and what station's height is there)
    for k, v in enumerate(ends):
        to += [v - flat[k], v + flat[k]]
        of += [v, v]
    to, of = np.array(to)[1:-1], np.array(of)[1:-1]
    v = np.unique(np.round(np.r_[s, to], 3))
    return v, np.interp(np.interp(v, to, of), s, z)


def bends(line):
    """The stations where a line turns sharply, from one arm into another (one no longer than a flight is wide between walls is no arm)."""
    p = shapely.get_coordinates(line)
    u = np.diff(p, axis=0)
    way = np.degrees(np.arctan2(u[:, 1], u[:, 0]))
    at = np.cumsum(np.hypot(*u.T))[:-1][np.abs((np.diff(way) + 180) % 360 - 180) > SHARP]
    long_ = np.diff(np.r_[0, at, line.length])
    return at[(long_[:-1] >= 2 * LEAST) & (long_[1:] >= 2 * LEAST)]


def arms(line, s, z, shape, half):
    """A flight parted where it bends sharply, along the line half way between its two arms: [(line, stations, heights,
    outline)]. (On the inner side of a bend a step is no slope: the two arms stand beside each other at their own heights.
    Two that lie in one another are parted by `shared`.)"""
    at = bends(line)
    if not len(at):
        return [(line, s, z, shape)]
    ends, beyond = np.r_[0, at, line.length], [[] for _ in range(len(at) + 1)]
    lines = [shapely.ops.substring(line, a, b) for a, b in zip(ends[:-1], ends[1:])]
    whole = [l.buffer(half, cap_style="flat", join_style="mitre", mitre_limit=2) for l in lines]
    for k, v in enumerate(at):
        c, a, b = (np.array(line.interpolate(w).coords[0]) for w in (v, v - 0.05, v + 0.05))
        a, b = (a - c) / np.hypot(*(a - c)), (b - c) / np.hypot(*(b - c))
        u = a + b if np.hypot(*(a + b)) > 1e-3 else np.array([-a[1], a[0]])
        u = 4 * half * u / np.hypot(*u)
        for arm, to in ((k, a), (k + 1, b)):
            # (To its own side of the bend, and round the corner as far as that.)
            side = np.array([-u[1], u[0]]) * (1 if np.dot([-u[1], u[0]], to) > 0 else -1)
            beyond[arm].append(shapely.Polygon([c - u, c + u, c + u - side, c - u - side]))
            whole[arm] = shapely.union(whole[arm], shapely.LineString([c + 0.05 * to, c - 2 * half * to]).buffer(half, cap_style="flat"))
    out = []
    for a, b, l, g, cut in zip(ends[:-1], ends[1:], lines, whole, beyond):
        # (What is over its own ends, square: the stub `outline` leaves there.)
        g = shapely.union(g, l.buffer(LEAST, cap_style="square"))
        g = solid(g.difference(shapely.union_all(cut)).intersection(shape, grid_size=0.001))
        v = np.unique(np.r_[a, s[(s > a) & (s < b)], b])
        if g.area > 0.01:
            out.append((l, v - a, np.interp(v, s, z), g))
    return out


def solid(shape):
    """What of a shape has an area: two outlines that touch meet in lines and points too."""
    return shapely.union_all([g for g in shapely.get_parts(shapely.get_parts(shape)) if g.geom_type == "Polygon"])


def outline(line, half, walls, least):
    """How wide it is: `half` to each side, but no further than a wall beside it; and `least` in any case, and
    past its ends, where one turns."""
    whole, lane = line.buffer(half, cap_style="flat", join_style="mitre", mitre_limit=2), line.buffer(least, cap_style="square", join_style="mitre", mitre_limit=2)
    # (Past its edge: a piece cut off at it would miss it by a rounding, and part nothing.)
    beside = walls.intersection(whole.buffer(0.1))
    if beside.is_empty:
        return shapely.union(whole, lane)
    # (A wall that crosses it is what the stairs climb, and is no side of theirs: from there on they are on its other side.)
    over = []
    for p in shapely.get_coordinates(line.intersection(beside)):
        t = line.project(shapely.Point(p))
        u = np.subtract(*(line.interpolate(np.clip(v, 0, line.length)).coords[0] for v in (t + 0.05, t - 0.05)))
        n = 2 * half * np.array([-u[1], u[0]]) / max(np.hypot(*u), 1e-9)
        over.append(shapely.LineString([p - n, p + n]))
    parts = shapely.get_parts(shapely.polygonize(shapely.get_parts(shapely.union_all([whole.boundary, beside, *over]))))
    return shapely.union_all([lane, *(solid(g.intersection(whole)) for g in parts if g.intersection(line).length > 0.05)], grid_size=0.01)


def shared(shapes, lines):
    """The outlines with what lies in two of them given to the one whose line is nearer."""
    out = list(shapes)
    if len(out) < 2:
        return out
    for i, j in shapely.STRtree(shapes).query(shapes, predicate="intersects").T:
        both = solid(out[i].intersection(out[j])) if i < j else shapely.Polygon()
        if both.area < 1e-4:
            continue
        p = [shapely.get_coordinates(shapely.line_interpolate_point(l, np.linspace(0, l.length, int(l.length / 0.2) + 2))) for l in (lines[i], lines[j])]
        # (Where they join, the point is of both: neither's.)
        d = [shapely.distance(shapely.points(p[0]), lines[j]), shapely.distance(shapely.points(p[1]), lines[i])]
        p = [q[v > 0.05] for q, v in zip(p, d)]
        if not len(p[0]) or not len(p[1]):
            out[j] = solid(out[j].difference(both))
            continue
        cells = shapely.get_parts(shapely.voronoi_polygons(shapely.multipoints(np.vstack(p)), extend_to=both))
        cells = np.where(shapely.is_valid(cells), cells, shapely.make_valid(cells))
        of = shapely.STRtree(shapely.points(p[0])).query(cells, predicate="intersects")[0]
        mine = solid(shapely.union_all(cells[np.unique(of)], grid_size=0.01).intersection(both))
        out[j], out[i] = solid(out[j].difference(mine, grid_size=0.01)), solid(out[i].difference(solid(both.difference(mine)), grid_size=0.01))
    return out


def across(line, s, z, xy):
    """The height at points `xy` of a flight along `line`, `z` at its stations `s`: of the nearest stretch of it, and
    round a bend, where two are as near, between theirs."""
    xy, p = np.asarray(xy, float), shapely.get_coordinates(line)
    u = np.diff(p, axis=0)
    long_ = np.maximum(np.hypot(*u.T), 1e-9)
    t = np.clip(((xy[:, None] - p[None, :-1]) * u[None]).sum(2) / long_ ** 2, 0, 1)
    d = np.hypot(*(xy[:, None] - p[None, :-1] - t[..., None] * u[None]).transpose(2, 0, 1))
    h = np.interp(np.r_[0, np.cumsum(long_)][None, :-1] + t * long_, s, z)
    near = h[np.arange(len(xy)), d.argmin(1)]
    w = 1 / (d ** 2 + 0.05) ** 2 * (np.abs(h - near[:, None]) < TURN)
    return (w * h).sum(1) / w.sum(1)
