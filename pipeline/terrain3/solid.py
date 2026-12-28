"""From solved heights to surfaces: the open space over each patch of plan, and its boundary.

The plan is cut into cells along every surveyed outline. Each cell has a stack of open
spaces, each from a floor to a ceiling (or the sky): over the land or the street; under a
deck; in a covered route. Everything else is solid. So a floor, a soffit, a retaining
wall, an abutment, a headwall over a portal and the wall beside an opening are not things
to generate and then reconcile: each is where open meets solid. An opening can't be walled
up, and a wall can't stand in it, because both would be the same boundary.
"""
from collections import defaultdict

import numpy as np
import shapely

from .corridors import APART, MODES, SAME
from .fit import basis

LANES = 4.0     # m from a street's line: up to here the paving is that street's, whatever LiDAR has
GRID = 2.5      # m: the most a surface runs without a vertex
SNAP = 0.01     # m: the plan's precision
WELD = 0.02     # m: a cell narrower than this is a sliver: two lines meant as one, that the plan's precision left apart
HAIR = 0.3      # m: heights this far short of the room a street needs are taken for enough, and made so
CRUST = 0.5     # m: the least earth or slab over a covered route that carries nothing
KERB = 0.35     # m: a step on no surveyed line is drawn as a kerb below this rise, a wall from it

EPS = 1e-6      # m: a line is read where a lower bound of its distance is this near the bound it is held to (rounding)


def gaps(bounds, lo, hi=None):
    """[n, m]: how far each of n boxes (corners `lo` and `hi` [n, 2]; points where `hi` is
    None) lies from each of m lines' bounding boxes (`bounds` [m, 4]). Never more than the
    distance from anything in the box to the line, and so never more than `Corridor.locate`'s:
    a lower bound to prune by."""
    b = np.asarray(bounds, float).reshape(-1, 4)
    lo = np.asarray(lo, float).reshape(-1, 2)
    hi = lo if hi is None else np.asarray(hi, float).reshape(-1, 2)
    return np.hypot(np.maximum(0, np.maximum(b[None, :, 0] - hi[:, None, 0], lo[:, None, 0] - b[None, :, 2])),
                    np.maximum(0, np.maximum(b[None, :, 1] - hi[:, None, 1], lo[:, None, 1] - b[None, :, 3])))


def bounds_of(lines):
    """[m, 4]: the lines' bounding boxes."""
    return np.array([g.bounds for g in lines], float).reshape(-1, 4)


class Profile:
    """A solved corridor: heights anywhere beside its axis."""

    def __init__(self, corridor, strip, z):
        self.c, self.bed, self.need = corridor, corridor.need["bed"], corridor.need
        self.h = z[strip.base:strip.base + strip.n]
        self.f = z[strip.base + strip.n:strip.base + strip.n + strip.m]
        self.step, self.cross = strip.step, strip.cross
        self.shift, self.cshift = strip.shift, strip.cshift  # (0 but where knots are on global stations)

    @staticmethod
    def _spline(coef, step, s):
        # (s / step and t ** 3 taken once: the same arithmetic, operation for operation.)
        u = s / step
        k = np.minimum(np.maximum(np.floor(u).astype(int), 0), len(coef) - 4)
        t = u - k
        t3 = t ** 3
        return (coef[k] * (1 - t) ** 3 + coef[k + 1] * (3 * t3 - 6 * t * t + 4) + coef[k + 2] * (-3 * t3 + 3 * t * t + 3 * t + 1) + coef[k + 3] * t3) / 6

    def running(self, s, t=0.0):
        """The running line's height at stations, t to the left."""
        s = np.asarray(s, float)
        z = self._spline(self.h, self.step, s + self.shift)
        if len(self.f):
            z = z + self._spline(self.f, self.cross, s + self.cshift) * np.clip(t, -self.need["sheet"], self.need["sheet"])
        return z


# m: up to the first, heights side by side are one surface; from the second on, two.
ALIKE, APART_AT = 0.3, 0.8


TINY = 1e-300  # (what a corridor counts for a hair inside its reach can be under 1e-30: still all there is)


def blend(d, reach):
    """How much a corridor's height counts at a distance: all but alone on its own bed."""
    return np.where(d < reach, (1 - np.minimum(d / reach, 1) ** 2) ** 2, 0) / (d * d + 0.1) ** 2


class Surface:
    """One continuous level: the surfaces of `members` (Profiles) blended side by side.

    `on_side` and `at` read a member only where it can count: where it is within its reach
    (`blend` is exactly 0 beyond it) or can be the nearest. `Corridor.locate`'s distance is
    never less than the plain distance to the line, nor that less than the distance to the
    line's bounds, so those bound it from below. A member left out adds exactly 0, so the sums
    are the same, in the same order, bit for bit; but 0 x NaN is not 0, so a surface with a
    member whose heights are not all finite is read whole (`pruned`).

    A surface is made of final Profiles: `solve_window` builds surfaces only once the fit has
    set every member's heights, bed and line, and nothing changes them, or the members, after.
    `pruned` and the heights `at` keeps rely on that."""

    def __init__(self, name, members, level, kind, extra=0.0):
        self.name, self.members, self.level, self.kind, self.extra = name, members, level, kind, extra
        self.depth = max(m.need["depth"] for m in members)
        self.room = max(m.need["room"] for m in members)
        self._z = {}
        self._pruned = None

    @property
    def pruned(self):
        """Whether members may be left out where they can't count: every member's heights,
        cross fall, bed and line bounds finite. Found once, the first time it is asked, from the
        members as they are then (final: see the class). (The line bounds are a fail-safe, kept
        on purpose: the survey's and the map's lines have finite vertices, and `locate` raises on
        a NaN one; read whole, a line with an infinite vertex never rests on how GEOS measures to
        it.)"""
        if getattr(self, "_pruned", None) is None:
            self._pruned = all(np.isfinite(m.h).all() and np.isfinite(m.f).all() and np.isfinite(m.bed) and np.isfinite(m.c.line.bounds).all() for m in self.members)
        return self._pruned

    def high(self, xy):
        """What must be free over it: as posted on the nearest street of it."""
        near, high = np.full(len(xy), np.inf), np.zeros(len(xy))
        for m in self.members:
            s, _, d = m.c.locate(xy)
            high = np.where(d < near, [m.c.free(v) for v in s] if m.c.signs else m.need["high"], high)
            near = np.minimum(near, d)
        return high

    def reached(self, centre, paved, most):
        """The member a point's cell is of where that is not the nearest: the nearest is over SAME
        above or below, and the street's own ground doesn't go on to it from there
        (`paved(point)`), as it does to this one: a ramp that turns back beside itself, a storey
        down. Only one nearer than `most`: further off a street's height says nothing. None: the
        nearest, as everywhere else (where it is reached, or none is)."""
        d, z, foot, reach, _ = self._nearest_to(centre)
        reach = np.minimum(reach, most)
        on = lambda i: paved(self.members[i].c.at(foot[i])[0])
        k = int(np.argmin(d))
        if d[k] <= self.members[k].need["beside"] or not (np.abs(z[d < reach] - z[k]) > SAME).any() or on(k):
            return None
        i = next((int(i) for i in np.argsort(d, kind="stable") if d[i] < reach[i] and on(i)), k)
        return i if abs(z[i] - z[k]) > SAME else None

    def on_side(self, xy, centre, seen=np.nan, here=None, first=None):
        """`at`, but all of a cell on the level of one street: the nearest to its middle, or
        beside the streets the one that is as high as the ground is `seen` there. Between two
        streets a storey apart there is a wall, and it runs along the cells' edges.
        `here(point)`: whether no wall is between; a lane ends at one. `first`: the member to
        take for the nearest (`reached`)."""
        prune = self.pruned
        if prune:
            d, z, foot, reach, lines = self._nearest_to(centre)
        else:
            d, z, foot = [], [], []
            for m in self.members:
                s, t, far = m.c.locate(np.asarray(centre, float)[None])
                d.append(far[0]), z.append(m.running(s, t)[0] - m.bed), foot.append(s)
            d, z = np.array(d), np.array(z)
        k = int(np.argmin(d)) if first is None else first
        # (Nor is a lane on a roof that is over it, with room for it there.)
        if np.isfinite(seen) and (d[k] > LANES or seen - z[k] > self.members[k].c.free(float(foot[k][0])) + CRUST - HAIR or here and d[k] > self.members[k].need["beside"] and not here(self.members[k].c.at(foot[k])[0])):
            can = np.flatnonzero(d < np.array([m.need["sheet"] for m in self.members]) + self.extra)
            if len(can) and abs(z[k] - seen) > ALIKE:
                k = int(can[np.argmin(np.abs(z[can] - seen))])
        first = self.members[k]
        s, t, _ = first.c.locate(xy)
        near = first.running(s, t) - first.bed
        top, below = np.zeros(len(xy)), np.zeros(len(xy))
        # (A member whose line is at least its reach from every point weighs exactly 0 there.)
        for i in (self._within(xy, reach, lines) if prune else range(len(self.members))):
            m = self.members[i]
            s, t, d = m.c.locate(xy)
            z = m.running(s, t) - m.bed
            w = blend(d, m.need["sheet"] + self.extra) * np.clip((APART_AT - np.abs(z - near)) / (APART_AT - ALIKE), 0, 1)
            top, below = top + w * z, below + w
        return np.where(below > 0, top / np.maximum(below, TINY), near)

    def _nearest_to(self, centre):
        """on_side's per member (distance, height, station) at one point, read only for the
        members that can be the nearest or within their reach of it: a member whose plain
        distance is over the nearest found and over its reach is neither. Others: inf."""
        n = len(self.members)
        lines = [m.c.line for m in self.members]
        reach = np.array([m.need["sheet"] for m in self.members]) + self.extra
        c = np.asarray(centre, float)[None]
        low = shapely.distance(lines, shapely.points(c)[0])
        d, z, foot = np.full(n, np.inf), np.full(n, np.nan), [None] * n

        def read(i):
            m = self.members[i]
            s, t, far = m.c.locate(c)
            d[i], z[i], foot[i] = far[0], m.running(s, t)[0] - m.bed, s
        first = np.flatnonzero(~(low >= reach + EPS))  # (NaN: read)
        for i in first:
            read(i)
        best = d.min() if len(first) else np.inf
        for i in np.flatnonzero(~(low > best + EPS)):
            if not np.isfinite(d[i]):
                read(i)
        return d, z, foot, reach, lines

    def _within(self, xy, reach, lines):
        """Indexes of the members whose line comes nearer than its reach to any of the points."""
        if len(xy) == 0:
            return []
        gap = gaps(bounds_of(lines), xy.min(0), xy.max(0))[0]  # (from the points' box)
        maybe = np.flatnonzero(~(gap >= reach + EPS))
        if not len(maybe):
            return []
        low = shapely.distance(np.array(lines, dtype=object)[maybe], shapely.multipoints(xy))
        return maybe[~(low >= reach[maybe] + EPS)].tolist()

    def at(self, xy):
        xy = np.asarray(xy, float)
        keys = [tuple(p) for p in np.round(xy, 4)]
        new = [i for i, k in enumerate(keys) if k not in self._z]
        if new:
            p = xy[new]
            if self.pruned:
                # (In blocks, to keep the [points, members] bounds small: each point on its own.)
                z = np.concatenate([self._blended(p[i:i + 4096]) for i in range(0, len(p), 4096)])
            else:
                z = self._blended_full(p)
            for i, v in zip(new, z):
                self._z[keys[i]] = float(v)
        return np.array([self._z[k] for k in keys])

    def _blended_full(self, p):
        """`at`'s blend at points `p`, every member read at every point."""
        top, below = np.zeros(len(p)), np.zeros(len(p))
        far, near = np.full(len(p), np.inf), np.zeros(len(p))
        found = []
        for m in self.members:
            s, t, d = m.c.locate(p)
            z = m.running(s, t) - m.bed
            found.append((z, blend(d, m.need["sheet"] + self.extra)))
            near = np.where(d < far, z, near)
            far = np.minimum(d, far)
        for z, w in found:
            # (Two carriageways of a street that lie apart in height, with a bank or a wall
            # between them, are one surface only where they come together.)
            w = w * np.clip((APART_AT - np.abs(z - near)) / (APART_AT - ALIKE), 0, 1)
            top, below = top + w * z, below + w
        return np.where(below > 0, top / np.maximum(below, TINY), near)

    def _blended(self, p):
        """`_blended_full`, each member read only at the points it can weigh at (nearer than its
        reach) or be the nearest at; a point where a member left out could still be the
        nearest is read again whole."""
        n = len(p)
        far, near = np.full(n, np.inf), np.zeros(n)
        found = []
        reach = np.array([m.need["sheet"] for m in self.members]) + self.extra
        gap = gaps(bounds_of([m.c.line for m in self.members]), p)  # [points, members]
        read = ~(gap >= reach[None] + EPS)
        for i, m in enumerate(self.members):
            k = np.flatnonzero(read[:, i])
            if not len(k):
                continue
            s, t, d = m.c.locate(p[k])
            z = m.running(s, t) - m.bed
            found.append((k, z, blend(d, m.need["sheet"] + self.extra)))
            near[k] = np.where(d < far[k], z, near[k])
            far[k] = np.minimum(d, far[k])
        left = np.where(read, np.inf, gap).min(1)
        doubt = np.flatnonzero(~(far < left - EPS))
        top, below = np.zeros(n), np.zeros(n)
        for k, z, w in found:
            w = w * np.clip((APART_AT - np.abs(z - near[k])) / (APART_AT - ALIKE), 0, 1)
            top[k], below[k] = top[k] + w * z, below[k] + w
        out = np.where(below > 0, top / np.maximum(below, TINY), near)
        if len(doubt):
            out[doubt] = self._blended_full(p[doubt])
        return out


def welded(cells_, weld=WELD, whose=None):
    """The cells with every sliver (a cell nowhere as wide as `weld`) made part of the cell it has
    the longest border with, of those in the same surfaces if there are any (`whose`: what each
    of some points lies in: a track's last centimetre is not given to the land a metre below it);
    and beside them the same cells without what they took in, for what is decided of a cell by
    its middle: a centimetre more is no reason to be another street's. Slivers side by side go
    together. Every other corner stays, so cells beside each other still share their corners. (A
    step on one side of a sliver stands on its other side then, under `weld` m away. A sliver
    with no neighbour stays.)"""
    a = np.array(cells_, object)
    thin = np.flatnonzero(shapely.area(a) <= weld / 2 * shapely.length(a))  # (true of every sliver; of few others)
    thin = thin[shapely.is_empty(shapely.buffer(a[thin], -weld / 2))]
    if not len(thin):
        return cells_, cells_
    slim = set(thin.tolist())
    sides = lambda g: [(min(a, b), max(a, b)) for r in (g.exterior, *g.interiors) for q in [list(map(tuple, np.round(shapely.get_coordinates(r), 4).tolist()))] for a, b in zip(q[:-1], q[1:]) if a != b]
    near = shapely.STRtree(cells_)
    at = defaultdict(set)
    for k in sorted({int(k) for i in thin for k in near.query(cells_[i], predicate="intersects")}):
        for e in sides(cells_[k]):
            at[e].add(k)
    beside = {i: defaultdict(float) for i in slim}
    for (a, b), who in at.items():
        for i in who & slim:
            for k in who - {i}:
                beside[i][k] += float(np.hypot(b[0] - a[0], b[1] - a[1]))
    kin = {}
    if whose is not None:
        ks = sorted({*beside, *(k for to in beside.values() for k in to)})
        kin = dict(zip(ks, whose([cells_[k].representative_point() for k in ks])))
    root = {}

    def find(k):
        while root.get(k, k) != k:
            k = root[k]
        return k
    # (Its own surfaces' first, then the longest border; a group is joined to one cell that is no sliver, never to two.)
    whole = lambda k: k not in slim
    for _, _, i, k in sorted((kin.get(i) != kin.get(k), -m, i, k) for i, to in beside.items() for k, m in to.items()):
        a, b = find(i), find(k)
        if a != b and not (whole(a) and whole(b)):
            root[a if whole(b) else b] = b if whole(b) else a
    groups = defaultdict(list)
    for k in sorted({*root, *map(find, root)}):
        groups[find(k)].append(k)
    out, gone = list(cells_), set()
    for keep, ks in groups.items():
        g = shapely.coverage_union_all([cells_[k] for k in ks])
        if g.geom_type == "Polygon":
            out[keep] = g
            gone |= set(ks) - {keep}
    left = [k for k in range(len(out)) if k not in gone]
    return [out[k] for k in left], [cells_[k] for k in left]


def cells(lines, window):
    """The plan cut along lines and a grid: [polygon]."""
    x0, y0, x1, y1 = window.bounds
    grid = [shapely.LineString([(x, y0), (x, y1)]) for x in np.arange(np.ceil(x0 / GRID) * GRID, x1, GRID)]
    grid += [shapely.LineString([(x0, y), (x1, y)]) for y in np.arange(np.ceil(y0 / GRID) * GRID, y1, GRID)]
    net = shapely.union_all([*lines, *grid, window.boundary], grid_size=SNAP)
    out = [g for g in shapely.get_parts(shapely.polygonize([net])) if g.area > 1e-6]
    inside = shapely.contains_xy(window.buffer(1e-6), *shapely.get_coordinates([g.representative_point() for g in out]).T)
    return [g for g, ok in zip(out, inside) if ok]


class Build:
    """Triangles with owners. `level`: the level each can be stood on at, or None. `ground`:
    whether a floor on a level over 0 is the ground there too (solid up to it, and no floor
    of level 0 in its cell: an embankment's top is the deck's own floor)."""

    def __init__(self):
        self.t, self.owner, self.kind, self.level, self.ground = [], [], [], [], []
        self.steps = []  # per step: ("wall" or "kerb" line it stands on, or None; kind drawn; m; rise; middle)

    def add(self, tri, owner, kind, level=None, ground=False):
        self.t.append(tri), self.owner.append(owner), self.kind.append(kind), self.level.append(level), self.ground.append(ground)


def minus(piece, voids):
    """Parts of an open space (heights at both ends of an edge) that meet solid."""
    out = [piece]
    for lo, hi in voids:
        new = []
        for a, b in out:
            low, high = (a, np.maximum(np.minimum(b, lo), a)), (np.minimum(np.maximum(a, hi), b), b)
            new += [p for p in (low, high) if np.isfinite(p[1]).all() and (p[1] - p[0]).max() > 1e-4 or not np.isfinite(p[1]).all() and np.isfinite(p[0]).all() and (p[0] < p[1]).any()]
        out = new
    return [p for p in out if np.isfinite(p[1]).all()]


def compile_(cells_, stack, crest=None):
    """Every boundary between open and solid. `stack(cell, ring)`: [(floor heights, floor
    (owner, kind, level), ceiling heights or None, ceiling owner)] from below, at the
    ring's vertices. `crest(a, b, foot, top)`: (the surveyed line a step from a to b stands
    on, "wall" or "kerb", and what it is drawn as), or None where it stands on none."""
    out = Build()
    edges = defaultdict(list)
    for k, g in enumerate(cells_):
        ring = shapely.get_coordinates(g)
        xy, back = np.unique(np.round(ring, 4), axis=0, return_inverse=True)
        back = back.ravel()
        spaces = stack(k, xy)
        at = {tuple(p): i for i, p in enumerate(xy)}
        for tri in shapely.get_parts(shapely.constrained_delaunay_triangles(g)):
            c = np.round(shapely.get_coordinates(tri)[:3], 4)
            if (c[1, 0] - c[0, 0]) * (c[2, 1] - c[0, 1]) < (c[1, 1] - c[0, 1]) * (c[2, 0] - c[0, 0]):
                c = c[::-1]
            i = [at[tuple(p)] for p in c]
            kept = [n for n, (lo, _, hi, _) in enumerate(spaces) if hi is None or (hi[i] - lo[i]).max() > 1e-4]
            # (Where no floor of the triangle is on the ground's level, the lowest floor over it
            # is the ground: a deck solid down to the land, an embankment, or an abutment's
            # end of a cell that is open at its other. Owner, 23 December: E1.)
            first = None if any(spaces[n][1][2] == 0 for n in kept) else next((n for n in kept if spaces[n][1][2] is not None and spaces[n][1][2] > 0), None)
            for n in kept:
                lo, floor, hi, ceiling = spaces[n]
                out.add(np.column_stack([c, lo[i]]), *floor, ground=n == first)
                if hi is not None:
                    out.add(np.column_stack([c, hi[i]])[::-1], ceiling, "soffit")
        parts = [shapely.get_coordinates(r) for r in (g.exterior, *g.interiors)]
        for r in parts:
            r = np.round(r, 4)
            for a, b in zip(r[:-1], r[1:]):
                a, b = tuple(a), tuple(b)
                if a != b:
                    edges[min(a, b), max(a, b)].append([(np.array([lo[at[min(a, b)]], lo[at[max(a, b)]]]), floor,
                                                         np.full(2, np.inf) if hi is None else np.array([hi[at[min(a, b)]], hi[at[max(a, b)]]]), ceiling)
                                                        for lo, floor, hi, ceiling in spaces])
    for (a, b), sides in edges.items():
        if len(sides) != 2:
            continue  # the window's edge
        for mine, other in (sides, sides[::-1]):
            solid = [(np.minimum(o[0], o[2]), np.maximum(o[2], o[0])) for o in other if (o[2] - o[0]).max() > 1e-4]
            for lo, floor, hi, ceiling in mine:
                if (hi - lo).max() <= 1e-4:
                    continue
                for z0, z1 in minus((lo, np.maximum(hi, lo)), solid):
                    if (z1 - z0).max() <= 1e-4:
                        continue
                    # What the wall holds up: the floor beyond that its top meets.
                    held = min(other, key=lambda o: abs(o[0] - z1).sum())
                    rise = (z1 - z0).max()
                    # Wall or kerb by the surveyed line the step stands on, not by its rise
                    # (the rise only for a step on no line, which is told: `out.steps`).
                    line, look = (crest(a, b, z0, z1) if crest else None) or (None, "kerb" if rise < KERB else "wall")
                    kind = "lining" if look == "wall" and hi[0] < np.inf and ceiling.startswith("roof") else look
                    out.steps.append((line, kind, float(np.hypot(b[0] - a[0], b[1] - a[1])), float(rise), ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)))
                    owner = f"{kind}/{held[1][0]}"
                    p = [np.array([*a, z0[0]]), np.array([*b, z0[1]]), np.array([*b, z1[1]]), np.array([*a, z1[0]])]
                    if z1[0] - z0[0] > 1e-5:
                        out.add(np.array([p[0], p[2], p[3]]), owner, kind)
                    if z1[1] - z0[1] > 1e-5:
                        out.add(np.array([p[0], p[1], p[2]]), owner, kind)
    return out
