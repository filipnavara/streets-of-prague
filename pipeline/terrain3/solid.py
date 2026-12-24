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
HAIR = 0.3      # m: heights this far short of the room a street needs are taken for enough, and made so
CRUST = 0.5     # m: the least earth or slab over a covered route that carries nothing
KERB = 0.35     # m: a step on no surveyed line is drawn as a kerb below this rise, a wall from it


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
        k = np.clip(np.floor(s / step).astype(int), 0, len(coef) - 4)
        t = s / step - k
        return (coef[k] * (1 - t) ** 3 + coef[k + 1] * (3 * t ** 3 - 6 * t * t + 4) + coef[k + 2] * (-3 * t ** 3 + 3 * t * t + 3 * t + 1) + coef[k + 3] * t ** 3) / 6

    def running(self, s, t=0.0):
        """The running line's height at stations, t to the left."""
        s = np.asarray(s, float)
        z = self._spline(self.h, self.step, s + self.shift)
        if len(self.f):
            z = z + self._spline(self.f, self.cross, s + self.cshift) * np.clip(t, -self.need["sheet"], self.need["sheet"])
        return z


# m: up to the first, heights side by side are one surface; from the second on, two.
ALIKE, APART_AT = 0.3, 0.8


def blend(d, reach):
    """How much a corridor's height counts at a distance: all but alone on its own bed."""
    return np.where(d < reach, (1 - np.minimum(d / reach, 1) ** 2) ** 2, 0) / (d * d + 0.1) ** 2


class Surface:
    """One continuous level: the surfaces of `members` (Profiles) blended side by side."""

    def __init__(self, name, members, level, kind, extra=0.0):
        self.name, self.members, self.level, self.kind, self.extra = name, members, level, kind, extra
        self.depth = max(m.need["depth"] for m in members)
        self.room = max(m.need["room"] for m in members)
        self._z = {}

    def high(self, xy):
        """What must be free over it: as posted on the nearest street of it."""
        near, high = np.full(len(xy), np.inf), np.zeros(len(xy))
        for m in self.members:
            s, _, d = m.c.locate(xy)
            high = np.where(d < near, [m.c.free(v) for v in s] if m.c.signs else m.need["high"], high)
            near = np.minimum(near, d)
        return high

    def on_side(self, xy, centre, seen=np.nan, here=None):
        """`at`, but all of a cell on the level of one street: the nearest to its middle, or
        beside the streets the one that is as high as the ground is `seen` there. Between two
        streets a storey apart there is a wall, and it runs along the cells' edges.
        `here(point)`: whether no wall is between; a lane ends at one."""
        d, z, foot = [], [], []
        for m in self.members:
            s, t, far = m.c.locate(np.asarray(centre, float)[None])
            d.append(far[0]), z.append(m.running(s, t)[0] - m.bed), foot.append(s)
        d, z = np.array(d), np.array(z)
        k = int(np.argmin(d))
        # (Nor is a lane on a roof that is over it, with room for it there.)
        if np.isfinite(seen) and (d[k] > LANES or seen - z[k] > self.members[k].c.free(float(foot[k][0])) + CRUST - HAIR or here and d[k] > self.members[k].need["beside"] and not here(self.members[k].c.at(foot[k])[0])):
            can = np.flatnonzero(d < np.array([m.need["sheet"] for m in self.members]) + self.extra)
            if len(can) and abs(z[k] - seen) > ALIKE:
                k = int(can[np.argmin(np.abs(z[can] - seen))])
        first = self.members[k]
        s, t, _ = first.c.locate(xy)
        near = first.running(s, t) - first.bed
        top, below = np.zeros(len(xy)), np.zeros(len(xy))
        for m in self.members:
            s, t, d = m.c.locate(xy)
            z = m.running(s, t) - m.bed
            w = blend(d, m.need["sheet"] + self.extra) * np.clip((APART_AT - np.abs(z - near)) / (APART_AT - ALIKE), 0, 1)
            top, below = top + w * z, below + w
        return np.where(below > 0, top / np.maximum(below, 1e-30), near)

    def at(self, xy):
        xy = np.asarray(xy, float)
        keys = [tuple(p) for p in np.round(xy, 4)]
        new = [i for i, k in enumerate(keys) if k not in self._z]
        if new:
            p = xy[new]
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
            z = np.where(below > 0, top / np.maximum(below, 1e-30), near)
            for i, v in zip(new, z):
                self._z[keys[i]] = float(v)
        return np.array([self._z[k] for k in keys])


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
