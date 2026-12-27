"""Do solved tiles meet? A check of a region's meshes along every interior tile edge.

It takes each tile's triangles as `solid.compile_` made them (floors, soffits, walls, with their
owners) in tile metres, where tile (i, j) is exactly [250 i, 250 i + 250] x [250 j, 250 j + 250],
and imports nothing from the solver. The metrics are those of docs/terrain-v3-city.md, "Seam
and locality checks":

  (a) each tile's floors and ceilings, piece by piece, against the
      edge record                                                     needs `records`
  (b) floors every 0.25 m and between vertices, from both sides: counts, |dz|, the open gap
  (c) slits (1 mm edges that nothing meets), degenerate and doubled faces, components
  (d) deck ends against the solved profile                           not here: needs the profiles
      ("seam stress", the heights before rounding, is the solver's to log: no mesh has it)
  (e) land: how sharply its slope changes near an edge               (own against fixed: `records`)
  (f) extras: rails, bed, paint, flights, normals                    needs `extras`
  (g) walls along a tile edge: surveyed, artificial, stray, or not in the one-go shell
  and `steps`: walls on no surveyed line, along tile edges and along the other lines of the
      solver's 2.5 m grid, counted alike                              told, not judged

What (b) calls a fault. Each side has a stack of open spaces, each from a floor to a soffit or
the sky. The floors of both are paired from below, none passing another. A pair at one height is one
floor. A pair at two heights is a level change if walls on the edge close all that is open on one
side and solid on the other; else it is a mismatch. A floor with no partner is one-sided. So a
deck over a street and a wall along the edge both pass here, and (g) asks whether that wall has a
surveyed line or a structure to stand on.

The one-go shell (`shell`): the same block's mesh, made in one piece from the same heights and cut
into the same tiles. A floor really can end on a tile edge, and the solver stands small steps along
its grid, of which a tile edge is a line. So what the shell has too is not the seam's doing:
  (b) a one-sided floor passes if walls close all it opens and the shell has the same floors
      and ceilings there, on both sides, to a millimetre;
  (g) fails on a wall the shell lacks, surveyed or not, and on nothing else.
Without a shell a one-sided floor always fails (b), and an artificial or a stray wall fails (g).

    python -m terrain3_compare.seams MESHES [--tiles 60_62,61_62] [--shell BLOCK.pkl]
                                            [--records RECORDS.pkl] [--out report.json]

MESHES: a folder of i_j.pkl (see `load`). BLOCK.pkl: the one-go shell, kept the same way.
RECORDS.pkl: {edge name: EdgeRecord}.
"""
import argparse
import json
import pickle
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

TILE = 250
ORIGIN = (17313.84, 13069.33)  # tile metres = the map's metres + this (index.json's "origin")
MAP_PHASE = tuple(round(v % 2.5, 6) for v in ORIGIN)  # where the solver's grid lies in tile metres, solved in the map's
STEP = 0.25      # m: along an edge, the most between two places it is looked at
EXACT = 0.001    # m: the most two sides may differ
ON = 0.0005      # m: a corner this near a tile's edge is on it (half the 1 mm grid)
THIN = 0.003     # m
NEAR = 2.0       # m: floors farther apart than this are two floors, unless a wall joins them (less than headroom)
OVER = (0.001, 0.01, 0.05, 0.3)  # m: lengths are told over each
ALONG = 1.0      # m: a wall this near a surveyed line or a structure's outline stands on it
TURN = 45.0      # degrees: and that line runs along the wall, not across it
GRID = 2.5       # m: the solver's grid (solid.GRID), along whose lines it may stand a step
# Land (e). Frozen on 26 December 2026, before any block was solved as tiles: 0.10 m per m over 10 m.
# (Set on the block edges of joint solves, checked on others. Never to be moved to let a result through.)
CONTROL = 20     # m from an edge, either side: what the same land does by itself
BESIDE = 5       # m from an edge: how sharply it turns there is told, and not judged
RUN = 10.0       # m along the edge: a change of slope is told as its median over this
CREASE = 0.10    # m per m: the least such change that is told as a crease,
TIMES = 2.0      # that is this many times the most from BESIDE to CONTROL, and over 1 / this of the most within BESIDE


@dataclass
class TileMesh:
    """One tile's triangles in tile metres. `level`: of a floor, else None."""
    i: int
    j: int
    t: np.ndarray
    owner: list
    kind: list
    level: list

    def __post_init__(self):
        self.t = np.asarray(self.t, float).reshape(-1, 3, 3)
        if not len(self.t) == len(self.owner) == len(self.kind) == len(self.level):
            raise ValueError("each triangle needs an owner, a kind and a level")
        if not np.isfinite(self.t).all():
            raise ValueError(f"tile {self.key}: a corner that is not a number")
        self.owner, self.kind = np.asarray(self.owner, object), np.asarray(self.kind, object)
        self.floor = np.array([l is not None for l in self.level], bool)
        self.soffit = self.kind == "soffit"
        self.wall = ~self.floor & ~self.soffit
        self.level = np.array([0 if l is None else l for l in self.level], int)

    @property
    def key(self):
        return f"{self.i}_{self.j}"


@dataclass
class EdgeRecord:
    """What the earlier tile writes for an edge, for (a), the first half of (e), and (f).
    `vertices`: int mm along the edge, in order. `segments`: for each piece between two vertices
    side by side, its open spaces from below: [(floor, (owner, level, kind), ceiling, owner of the
    ceiling)], floor and ceiling as heights (z at the piece's start, z at its end) in int mm, and
    None and "" for the sky. By piece, not by vertex: one surface can have two real heights at a vertex,
    and only the pieces either side of it say which is whose. `writer`: the earlier tile, "i_j"
    (None: both tiles are held to every height). `land`: {(X, Y): z} of the owned land nodes.
    `record_of` makes one from a mesh."""
    vertices: list
    segments: list
    writer: str = None
    land: dict = field(default_factory=dict)
    extras: dict = field(default_factory=dict)


@dataclass
class Survey:
    """What a wall may stand on, in tile metres: `lines` (surveyed lines and area edges) and
    `structures` (an atlas structure's outlines) as LineStrings, `ends` (n x 2) of chains."""
    lines: list = field(default_factory=list)
    structures: list = field(default_factory=list)
    ends: np.ndarray = field(default_factory=lambda: np.empty((0, 2)))

    def __post_init__(self):
        self._trees = {}
        for name, lines in (("surveyed", self.lines), ("structure", self.structures)):
            seg = [s for l in lines for c in [shapely.get_coordinates(l)] for s in np.stack([c[:-1], c[1:]], 1)]
            seg = np.array(seg).reshape(-1, 2, 2)
            seg = seg[np.hypot(*(seg[:, 1] - seg[:, 0]).T) > 1e-6]
            self._trees[name] = shapely.STRtree(shapely.linestrings(seg)) if len(seg) else None, seg

    def stands(self, xy, axis):
        """Per point of an edge that runs along `axis` (0: x, 1: y): "surveyed", "structure" or
        "". (A kerb that crosses the edge is within a metre of it too: it excuses nothing.)"""
        out = np.full(len(xy), "", object)
        if not len(xy):
            return out
        for name in ("structure", "surveyed"):
            tree, seg = self._trees[name]
            if tree is None:
                continue
            p, k = tree.query(shapely.points(xy), predicate="dwithin", distance=ALONG)
            d = np.abs(seg[k, 1] - seg[k, 0])
            out[p[d[:, axis] >= np.cos(np.radians(TURN)) * np.hypot(*d.T)]] = name
        if len(self.ends):
            p, _ = shapely.STRtree(shapely.points(self.ends)).query(shapely.points(xy), predicate="dwithin", distance=ALONG)
            out[p[out[p] == ""]] = "structure"
        return out


@dataclass(frozen=True)
class Edge:
    """`a` lies to the west or south, `b` to the east or north. The edge runs along `axis`."""
    a: tuple
    b: tuple

    @property
    def axis(self):
        return 1 if self.a[0] != self.b[0] else 0

    @property
    def at(self):
        return float(TILE * self.b[1 - self.axis])

    @property
    def start(self):
        return float(TILE * self.a[self.axis])

    @property
    def name(self):
        return "%d_%d|%d_%d" % (*self.a, *self.b)

    def xy(self, s, off=0.0):
        """Points at `s` m along the edge, `off` m to b's side."""
        s = np.asarray(s, float)
        p = np.empty((len(s), 2))
        p[:, self.axis], p[:, 1 - self.axis] = self.start + s, self.at + off
        return p


def interior(tiles):
    """The edges that two of the tiles share."""
    return [Edge(k, n) for k in sorted(tiles) for n in ((k[0] + 1, k[1]), (k[0], k[1] + 1)) if n in tiles]


# ---------------------------------------------------------------- one side of an edge
def samples():
    return np.arange(STEP / 2, TILE, STEP)


def stations(meshes, edge):
    """Where an edge is looked at, and how much of it each stands for: the middle of every
    piece between the 0.25 m marks and all the meshes' vertices, so nothing is short enough to miss."""
    v = np.concatenate([m.t.reshape(-1, 3) for m in meshes])
    v = v[np.abs(v[:, 1 - edge.axis] - edge.at) <= ON, edge.axis] - edge.start
    cuts = np.unique(np.round(np.r_[np.arange(0, TILE + STEP / 2, STEP), v[(v > 0) & (v < TILE)]], 3))
    return (cuts[1:] + cuts[:-1]) / 2, np.diff(cuts)


def _spans(t, edge):
    """Triangles with an edge on the tile's edge: (which, s0, s1, z0, z1) of it, s0 < s1."""
    s, p = t[:, :, edge.axis] - edge.start, np.abs(t[:, :, 1 - edge.axis] - edge.at) <= ON
    k = np.flatnonzero(p.sum(1) == 2)
    if not len(k):
        return np.empty(0, int), *np.empty((4, 0))
    c = np.argsort(~p[k], axis=1, kind="stable")[:, :2]
    s, z = np.take_along_axis(s[k], c, 1), np.take_along_axis(t[k, :, 2], c, 1)
    o = np.argsort(s, axis=1)
    s, z = np.take_along_axis(s, o, 1), np.take_along_axis(z, o, 1)
    return k, s[:, 0], s[:, 1], z[:, 0], z[:, 1]


def stacks(mesh, edge, at):
    """What one tile has at each sample of its edge, taken on the edge itself (the limit from
    its side): [[(z, "floor" or "soffit", owner, level, kind)]] from below."""
    out = [[] for _ in at]
    flat = np.flatnonzero(~mesh.wall)
    k, s0, s1, z0, z1 = _spans(mesh.t[flat], edge)
    for n, a, b, za, zb in zip(flat[k], s0, s1, z0, z1):
        for q in range(*np.searchsorted(at, (a, b))):
            z = za + (zb - za) * (at[q] - a) / (b - a)
            out[q].append((float(z), "floor" if mesh.floor[n] else "soffit", mesh.owner[n], int(mesh.level[n]), mesh.kind[n]))
    return [sorted(v, key=lambda q: q[0]) for v in out]


def walls_on(meshes, edge, at):
    """The walls standing in the edge's plane, of either tile: [[(foot, top, owner, kind)]]."""
    out = [[] for _ in at]
    for m in meshes:
        w = np.flatnonzero(m.wall & (np.abs(m.t[:, :, 1 - edge.axis] - edge.at) <= ON).all(1))
        for n in w:
            c = m.t[n][:, [edge.axis, 2]] - [edge.start, 0]
            for q in range(*np.searchsorted(at, (c[:, 0].min(), c[:, 0].max()))):
                z = []
                for a, b in ((0, 1), (1, 2), (2, 0)):
                    (sa, za), (sb, zb) = c[a], c[b]
                    if min(sa, sb) <= at[q] <= max(sa, sb) and sa != sb:
                        z.append(za + (zb - za) * (at[q] - sa) / (sb - sa))
                if len(z) > 1 and max(z) - min(z) > 1e-6:
                    out[q].append((min(z), max(z), m.owner[n], m.kind[n]))
    return out


def spaces(stack):
    """The open spaces of a stack: [(floor, soffit or inf)]."""
    out, lo = [], None
    for z, what, *_ in stack:
        if lo is not None:
            out.append((lo, z))
        lo = z if what == "floor" else None
    return out + ([(lo, np.inf)] if lo is not None else [])


def union(v):
    out = []
    for lo, hi in sorted(v):
        if out and lo <= out[-1][1] + 1e-6:
            out[-1][1] = max(out[-1][1], hi)
        else:
            out.append([lo, hi])
    return out


def unlike(a, b):
    """Where one of two sets of spaces is open and the other is not."""
    cuts = sorted({z for v in (*a, *b) for z in v})
    has = lambda v, z: any(lo <= z < hi for lo, hi in v)
    return union([(lo, hi) for lo, hi in zip(cuts, cuts[1:]) if has(a, lo) != has(b, lo)])


def less(v, cover):
    """`v` without what `cover` has; both from `union`."""
    out = []
    for lo, hi in v:
        for a, b in cover:
            if b <= lo or a >= hi:
                continue
            if a > lo:
                out.append((lo, a))
            lo = max(lo, b)
        if lo < hi:
            out.append((lo, hi))
    return out


size = lambda v: float(sum(hi - lo for lo, hi in v))


def pairs(a, b, walled):
    """Floors (heights, from below) of two sides paired without crossing: ([(i, j)], [i alone],
    [j alone]). A pair is within NEAR, or `walled(za, zb)`."""
    n, m = len(a), len(b)
    best = {(n, m): (0.0, None)}
    for i in range(n, -1, -1):
        for j in range(m, -1, -1):
            can = []
            if i < n and j < m and (abs(a[i] - b[j]) <= NEAR or walled(a[i], b[j])):
                can.append((min(abs(a[i] - b[j]), NEAR) + best[i + 1, j + 1][0], 0))
            if i < n:
                can.append((NEAR + best[i + 1, j][0], 1))
            if j < m:
                can.append((NEAR + best[i, j + 1][0], 2))
            if can:
                best[i, j] = min(can)
    i = j = 0
    both, left, right = [], [], []
    while (i, j) != (n, m):
        how = best[i, j][1]
        if how == 0:
            both.append((i, j))
        elif how == 1:
            left.append(i)
        else:
            right.append(j)
        i, j = i + (how != 2), j + (how != 1)
    return both, left, right


def runs(at, width, rows):
    """Samples side by side with the same `what`, as one: the full list, kept short."""
    out = []
    for q, row in rows:
        last = out[-1] if out else None
        if last and last["what"] == row["what"] and q == last["_q"] + 1:
            last["_q"], last["to"] = q, round(float(at[q] + width[q] / 2), 3)
            if row["size"] > last["size"]:
                last.update(row)
        else:
            out.append({"from": round(float(at[q] - width[q] / 2), 3), "to": round(float(at[q] + width[q] / 2), 3), "_q": q, **row})
    return [{k: v for k, v in r.items() if k != "_q"} for r in out]


def alike(a, b):
    """Whether two stacks are one, to a millimetre: the same floors (owner, level) and soffits."""
    return len(a) == len(b) and all(p[1] == q[1] and abs(p[0] - q[0]) <= EXACT + 1e-9 and (p[1] != "floor" or p[2:4] == q[2:4]) for p, q in zip(a, b))


def floors_and_walls(a, b, edge, survey=None, shell=None):
    """(b) and (g) of one edge. `shell`: the one-go shell's (a, b)."""
    at, width = stations((a, b, *(shell or ())), edge)
    A, B, W = stacks(a, edge, at), stacks(b, edge, at), walls_on((a, b), edge, at)
    if shell:
        SA, SB, SW = stacks(shell[0], edge, at), stacks(shell[1], edge, at), walls_on(shell, edge, at)
    stands = survey.stands(edge.xy(at), edge.axis) if survey else np.full(len(at), "", object)
    n = len(at)
    dz, gap, count, alone = np.zeros(n), np.zeros(n), np.zeros(n, bool), np.zeros(n, int)
    change, level, look, hole = np.zeros(n), np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, bool)
    same, own, lost = np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, bool)
    faults, walls = [], []
    kinds = {k: 0 for k in ("surveyed", "structure", "artificial")}
    stray = 0
    for q in range(n):
        fa, fb = ([f for f in v[q] if f[1] == "floor"] for v in (A, B))
        cover = union([w[:2] for w in W[q]])
        apart = unlike(spaces(A[q]), spaces(B[q]))
        left = less(apart, cover)
        # (No floor on either side is as open as none on one: both tiles stop short of their edge.)
        hole[q] = bool(left) and np.isinf(left[-1][1]) or not fa and not fb
        gap[q] = size([v for v in left if np.isfinite(v[1])])
        closed = lambda x, y: size(less(union([(min(x, y), max(x, y))]), cover)) <= EXACT
        both, one, two = pairs([f[0] for f in fa], [f[0] for f in fb], closed)
        count[q], alone[q] = len(fa) != len(fb), len(one) + len(two)
        for i, j in both:
            d = abs(fa[i][0] - fb[j][0])
            level[q] |= fa[i][3] != fb[j][3]
            look[q] |= fa[i][4] != fb[j][4]
            if d <= EXACT + 1e-9:
                continue
            if closed(fa[i][0], fb[j][0]):
                change[q] = max(change[q], d)
            elif d > dz[q]:
                dz[q] = d
        told = {"a": [[round(f[0], 3), f[2], f[3]] for f in fa], "b": [[round(f[0], 3), f[2], f[3]] for f in fb], "gap": round(gap[q], 3), "stands": stands[q]}
        same[q] = bool(alone[q] and shell and not dz[q] and gap[q] <= EXACT + 1e-9 and not hole[q] and alike(A[q], SA[q]) and alike(B[q], SB[q]))
        if alone[q] and not same[q]:
            faults.append((q, {"what": "one-sided", "size": round(gap[q], 4), **told}))
        elif dz[q]:
            faults.append((q, {"what": "mismatch", "size": round(dz[q], 4), **told}))
        elif gap[q] > EXACT + 1e-9 or hole[q]:  # (the floors agree and the soffits don't, or there is no floor)
            faults.append((q, {"what": "open", "size": round(gap[q], 4), **told}))
        if shell:
            has = union([w[:2] for w in SW[q]])
            wide = lambda v: union([(lo - EXACT, hi + EXACT) for lo, hi in v])
            own[q], lost[q] = size(less(cover, wide(has))) > EXACT, size(less(has, wide(cover))) > EXACT
        if size(cover) > EXACT:
            what = stands[q] or "artificial"
            kinds[what] += width[q]
            extra = size(less(cover, apart))
            stray += width[q] * (extra > EXACT)
            walls.append((q, {"what": what + (", stray" if extra > EXACT else "") + (", not in the shell" if own[q] else ""), "size": round(size(cover), 4), "owner": W[q][0][2], "kind": W[q][0][3]}))
    m = lambda mask: round(float(width[np.asarray(mask, bool)].sum()), 2)
    bad = (dz > 0) | ((alone > 0) & ~same) | (gap > EXACT + 1e-9) | hole
    return {"b": {"counts differ m": m(count), "one-sided m": m(alone > 0), "one-sided, as the shell m": m(same), "mismatch m": m(dz > 0), "max dz": round(float(dz.max()), 4),
                  "dz over m": {f"{v:g}": m(dz > v + 1e-9) for v in OVER}, "p50 dz": round(float(np.median(np.repeat(dz, np.round(width * 1000).astype(int)))), 4),
                  "max gap": round(float(gap.max()), 4), "gap over m": {f"{v:g}": m(gap > v + 1e-9) for v in OVER}, "gap m2": round(float((gap * width).sum()), 3),
                  "gap over 0.3 beside a line m": m((gap > 0.3) & (stands != "")),
                  "no floor m": m(hole), "level changes, walled m": m(change > 0), "levels differ m": m(level), "looks differ m": m(look),
                  "ok": not bad.any(), "faults": runs(at, width, faults)},
            "g": {"walls m": m([bool(k) for k in map(len, W)]), **{f"{k} m": round(float(v), 2) for k, v in kinds.items()}, "stray m": round(float(stray), 2),
                  "against the shell": bool(shell), "not in the shell m": m(own), "only in the shell m": m(lost),
                  "ok": not own.any() if shell else not kinds["artificial"] and not stray, "walls": runs(at, width, walls)}}


def grid_steps(tiles, survey=None, phase=(0.0, 0.0)):
    """Walls on no surveyed line or structure that stand along the solver's grid: on the tiles'
    shared edges, and on every other grid line inside them, by one rule. {"tile edges" and
    "other grid lines": {"line m", "steps m", "over 0.3 m", "per 1000 m", "over 0.3 m per 1000 m"}}.
    More to the 1,000 m on tile edges than elsewhere is the seam's, though the one-go shell has it
    too. `phase`: where in tile metres the grid starts (a solve in the map's metres: `MAP_PHASE`)."""
    on = defaultdict(list)
    shared = {(1 - x.axis, x.at, x.start) for x in interior(tiles)}
    rim = {(ax, TILE * (k[ax] + s), TILE * k[1 - ax]) for k in tiles for ax in (0, 1) for s in (0, 1)} - shared
    length = {"tile edges": TILE * len(shared), "other grid lines": 0.0}
    for k, m in tiles.items():
        t = m.t[m.wall]
        for ax in (0, 1):
            lines = phase[ax] + GRID * np.arange(np.ceil((TILE * k[ax] - phase[ax]) / GRID - 1e-9), np.floor((TILE * (k[ax] + 1) - phase[ax]) / GRID + 1e-9) + 1)
            length["other grid lines"] += TILE * int(((np.abs(lines - TILE * k[ax]) > ON) & (np.abs(lines - TILE * (k[ax] + 1)) > ON)).sum())
            v = t[:, :, ax]
            edge = np.round(v[:, 0] / TILE) * TILE
            line = np.where(np.abs(v[:, 0] - edge) <= ON, edge, phase[ax] + GRID * np.round((v[:, 0] - phase[ax]) / GRID))
            for w in np.flatnonzero((np.abs(v - line[:, None]) <= ON).all(1)):
                at = (ax, float(line[w]), TILE * k[1 - ax])
                if at not in rim:
                    on[at].append(t[w][:, [1 - ax, 2]])
    told = {k: np.zeros(2) for k in length}
    for (ax, line, start), tris in on.items():
        c = np.array(tris)
        cuts = np.unique(np.round(c[:, :, 0], 3))
        if len(cuts) < 2:
            continue
        at, width = (cuts[1:] + cuts[:-1]) / 2, np.diff(cuts)
        # (Each wall's foot and top at the middle of each piece it spans.)
        rise = [[] for _ in at]
        for v in c:
            for q in range(*np.searchsorted(at, (v[:, 0].min(), v[:, 0].max()))):
                z = [za + (zb - za) * (at[q] - sa) / (sb - sa) for (sa, za), (sb, zb) in zip(v, np.roll(v, -1, 0)) if sa != sb and min(sa, sb) <= at[q] <= max(sa, sb)]
                if len(z) > 1:
                    rise[q].append((min(z), max(z)))
        high = np.array([size(union(r)) for r in rise])
        xy = np.empty((len(at), 2))
        xy[:, ax], xy[:, 1 - ax] = line, at
        free = survey.stands(xy, 1 - ax) == "" if survey else np.ones(len(at), bool)
        told["tile edges" if (ax, line, start) in shared else "other grid lines"] += [width[free & (high > h)].sum() for h in (EXACT, 0.3)]
    per = lambda v, l: round(float(1000 * v / l), 2) if l else None
    return {k: {"line m": round(float(length[k]), 1), "steps m": round(float(v[0]), 2), "over 0.3 m": round(float(v[1]), 2), "per 1000 m": per(v[0], length[k]), "over 0.3 m per 1000 m": per(v[1], length[k])}
            for k, v in told.items()}


# ---------------------------------------------------------------- (c) the merged mesh
def grid(t):
    return np.round(np.asarray(t) * 1000).astype(np.int64)


def closed_up(vertical, column, z):
    """Vertical edges are matched by what they cover, not end to end: a wall in two pieces
    beside a wall in one is whole. The pieces an odd number of them cover: [(edge, lo, hi)]."""
    by = defaultdict(list)
    for k, c in zip(vertical, column):
        by[c].append(k)
    out = []
    for ks in by.values():
        cuts = np.unique(z[ks])
        lo, hi = z[ks].min(1), z[ks].max(1)
        for a, b in zip(cuts[:-1], cuts[1:]):
            on = (lo <= a) & (hi >= b)
            if on.sum() % 2:
                out.append((ks[int(np.argmax(on))], a, b))
    return out


def whole(tiles, openings=None):
    """(c) of the tiles together: {"edges": {edge name: ...}, "inside": {tile: ...}, "components"}.
    An edge of a triangle, by its corners on a 1 mm grid, is met if an even number of triangles
    have it. "parted": floors of one tag on both sides that are not one floor across the edge. It is
    told only: what lies between them is a slit, or a wall that (g) judges. `openings`: a polygon (tile metres) within which an open edge is meant."""
    order = sorted(tiles)
    v = np.concatenate([grid(tiles[k].t) for k in order])
    tile = np.concatenate([np.full(len(tiles[k].t), n) for n, k in enumerate(order)])
    corner = np.array([[TILE * i, TILE * j] for i, j in order], np.int64) * 1000
    _, vid = np.unique(v.reshape(-1, 3), axis=0, return_inverse=True)
    vid = vid.reshape(-1, 3)
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    flat = (n == 0).all(1)
    same = np.unique(np.sort(vid, 1), axis=0, return_inverse=True, return_counts=True)
    # (A face less than THIN high is two walls of a millimetre that the grid makes one, not a face twice.)
    longest = np.linalg.norm(v - np.roll(v, 1, 1), axis=2).max(1)
    double = (same[2][same[1].ravel()] > 1) & (np.linalg.norm(n.astype(float), axis=1) > THIN * 1000 * longest)
    # Every triangle's three edges.
    e = np.sort(np.concatenate([vid[:, [0, 1]], vid[:, [1, 2]], vid[:, [2, 0]]]), 1)
    tri = np.tile(np.arange(len(v)), 3)
    p = np.concatenate([v[:, [0, 1]], v[:, [1, 2]], v[:, [2, 0]]])
    real = e[:, 0] != e[:, 1]
    e, tri, p = e[real], tri[real], p[real]
    _, first, back, uses = np.unique(e, axis=0, return_index=True, return_inverse=True, return_counts=True)
    back = back.ravel()
    plumb = (p[first, 0, :2] == p[first, 1, :2]).all(1)
    open_ = [(k, None, None) for k in np.flatnonzero((uses % 2 == 1) & ~plumb)]
    up = np.repeat(np.flatnonzero(plumb), uses[plumb] % 2 + 2 * (uses[plumb] // 2 > 0))  # (each as often as counts)
    if len(up):
        q = p[first[up]]
        _, col = np.unique(q[:, 0, :2], axis=0, return_inverse=True)
        open_ += [(up[k], a, b) for k, a, b in closed_up(range(len(up)), col.ravel(), q[:, :, 2])]
    edges = {x.name: x for x in interior(tiles)}
    sides = {}
    for x in edges.values():
        sides[order.index(x.a), 1 - x.axis, 1] = x.name
        sides[order.index(x.b), 1 - x.axis, 0] = x.name
    blank = lambda: {"slits": [], "level m": 0.0, "upright m": 0.0, "degenerate": 0, "doubled": 0, "parted": []}
    out = {name: blank() for name in edges}
    inside = {tiles[k].key: blank() for k in order}
    rim = 0.0

    def places(q, w):
        """The tile's sides both corners lie on: [(axis, which)]."""
        r = q[:, :2] - corner[w]
        return [(ax, s) for ax in (0, 1) for s in (0, 1) if (r[:, ax] == s * TILE * 1000).all()]
    for k, lo, hi in open_:
        q = p[first[k]].copy()
        if lo is not None:
            q[:, 2] = lo, hi
        w = tile[tri[first[k]]]
        if openings is not None and openings.covers(shapely.Point(q[:, :2].mean(0) / 1000)):
            continue
        length = float(np.linalg.norm(q[1] - q[0])) / 1000
        on = places(q, w)
        if any((w, *s) not in sides for s in on):
            rim += length
            continue
        into = out[sides[(w, *on[0])]] if on else inside[tiles[order[w]].key]
        into["slits"].append([*(np.round(q / 1000, 3).tolist()), round(length, 3), tiles[order[w]].key])
        into["level m" if lo is None else "upright m"] += length
    for name, mask in (("degenerate", flat), ("doubled", double)):
        for k in np.flatnonzero(mask):
            on = [sides.get((tile[k], *s)) for s in {s for a, b in ((0, 1), (1, 2), (2, 0)) for s in places(v[k][[a, b]], tile[k])}]
            on = [s for s in on if s]
            (out[on[0]] if on else inside[tiles[order[tile[k]]].key])[name] += 1
    # Components of each floor, by its tag (owner, level).
    floor = np.concatenate([tiles[k].floor for k in order])
    tag = np.array([f"{o}@{l}" for k in order for o, l in zip(tiles[k].owner, tiles[k].level)], object)
    _, tid = np.unique(tag.astype(str), return_inverse=True)
    keep = floor[tri]
    ends = np.stack([back[keep] * (tid.max() + 1) + tid[tri[keep]], tri[keep]], 1)
    _, eid = np.unique(ends[:, 0], return_inverse=True)
    inc = coo_matrix((np.ones(len(ends)), (ends[:, 1], eid.ravel())), (len(v), eid.max() + 1 if len(eid) else 1)).tocsr()
    _, comp = connected_components(inc @ inc.T, directed=False)
    area = np.abs(n[:, 2]) / 2e6
    parts = defaultdict(set)
    for k in np.flatnonzero(floor):
        parts[tag[k]].add(comp[k])
    for x in edges.values():
        touch = []
        for key in (x.a, x.b):
            w = order.index(key)
            t = np.flatnonzero((tile == w) & floor)
            k, s0, s1, *_ = _spans(v[t] / 1000, x)
            reach = defaultdict(list)
            for m, a, b in zip(t[k], s0, s1):
                reach[tag[m]].append((a, b, comp[m]))
            touch.append(reach)
        for g in sorted(set(touch[0]) & set(touch[1])):
            meet = [size(union(list(set((a, b) for a, b, _ in t[g])))) for t in touch]
            gone = less(union([(a, b) for a, b, _ in touch[0][g]]), union([(a, b) for a, b, _ in touch[1][g]]))
            if meet[0] - size(gone) > EXACT and not {c for *_, c in touch[0][g]} & {c for *_, c in touch[1][g]}:
                out[x.name]["parted"].append(g)
    for part in (*out.values(), *inside.values()):
        part["slits"].sort(key=lambda s: -s[2])
        part["level m"], part["upright m"] = round(part["level m"], 3), round(part["upright m"], 3)
        part["ok"] = not (part["slits"] or part["degenerate"] or part["doubled"])
    sizes = np.bincount(comp[floor], area[floor])
    return {"edges": out, "inside": inside, "rim m": round(rim, 2),
            "components": {"floors": len(parts), "parts": sum(map(len, parts.values())), "under 0.1 m2": int(((sizes > 0) & (sizes < 0.1)).sum()),
                           "by floor": {g: len(c) for g, c in sorted(parts.items()) if len(c) > 1}}}


# ---------------------------------------------------------------- (e) land
is_land = lambda owner: str(owner).startswith("land")


def land_heights(mesh, xy):
    k = np.flatnonzero(mesh.floor & np.array([is_land(o) for o in mesh.owner], bool))
    out = np.full(len(xy), np.nan)
    if not len(k):
        return out
    lo, hi = xy.min(0) - 1, xy.max(0) + 1
    t = mesh.t[k]
    t = t[(t[:, :, :2].max(1) >= lo).all(1) & (t[:, :, :2].min(1) <= hi).all(1)]
    if not len(t):
        return out
    ring = shapely.polygons(t[:, [0, 1, 2, 0], :2])
    p, g = shapely.STRtree(ring).query(shapely.points(xy), predicate="intersects")
    a, b, c = t[g, 0], t[g, 1], t[g, 2]
    u, w, d = b[:, :2] - a[:, :2], c[:, :2] - a[:, :2], xy[p] - a[:, :2]
    det = u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]
    ok = np.abs(det) > 1e-9
    r, s = (d[ok, 0] * w[ok, 1] - d[ok, 1] * w[ok, 0]) / det[ok], (u[ok, 0] * d[ok, 1] - u[ok, 1] * d[ok, 0]) / det[ok]
    out[p[ok]] = a[ok, 2] + r * (b[ok, 2] - a[ok, 2]) + s * (c[ok, 2] - a[ok, 2])
    return out


def land(a, b, edge):
    """(e): along lines across the edge every STEP, the land's slope over each metre, and how
    much it changes from one metre to the next. A metre with a wall in it, or not all land, is left
    out. At the edge each side's own slope is taken, so a difference in height there, which is
    (b)'s, is no change of slope. A crease is judged only on the edge itself: a tile's edge is no
    line in the ground, so land that turns there, and more than anywhere beside it, was turned by
    the seam. Within BESIDE it is told only: banks and walls have creases of their own (a joint
    solve of the same tiles tells which)."""
    at = samples()
    deep = CONTROL + 1
    z, cut = {}, {}
    for side, mesh in ((-1, a), (1, b)):
        off = np.r_[0.002, np.arange(1, deep + 1)] * side
        xy = np.vstack([edge.xy(at, o) for o in off])
        z[side] = land_heights(mesh, xy).reshape(len(off), len(at))
        w = mesh.t[mesh.wall][:, :, :2]
        near = np.abs(w[:, :, 1 - edge.axis] - edge.at)
        w = w[(near.min(1) <= deep + 1) & (near.max(1) > ON)]
        cut[side] = np.zeros((deep, len(at)), bool)
        if len(w):
            # (A wall is upright: in plan it is the longest of its triangle's edges.)
            side_ = np.stack([w, np.roll(w, -1, 1)], 2)
            seg = side_[np.arange(len(w)), np.hypot(*np.moveaxis(side_[:, :, 1] - side_[:, :, 0], -1, 0)).argmax(1)]
            tree = shapely.STRtree(shapely.linestrings(seg))
            P = xy.reshape(len(off), len(at), 2)
            hit, _ = tree.query(shapely.linestrings(np.stack([P[:-1], P[1:]], 2).reshape(-1, 2, 2)), predicate="intersects")
            cut[side].reshape(-1)[hit] = True
    slope = {s: np.where(cut[s], np.nan, np.diff(z[s], axis=0) / np.array([0.998] + [1.0] * (deep - 1))[:, None]) for s in z}
    # (All as one goes from a to b.)
    change = {0: slope[1][0] + slope[-1][0]}
    for s in z:
        for d in range(1, deep):
            change[s * d] = (slope[s][d] - slope[s][d - 1])
    width = max(int(round(RUN / STEP)), 1)

    def middle(v):
        """Per run of RUN metres that is at least half land: the size of the median change. (A
        median: one steep facet or a spike is not a crease along the edge.)"""
        w = np.lib.stride_tricks.sliding_window_view(v, width)
        ok, m = np.isfinite(w).sum(1) >= width / 2, np.zeros(len(w))
        if ok.any():
            m[ok] = np.abs(np.nanmedian(w[ok], axis=1))
        return m
    where = lambda n: round(float(at[n] + (RUN - STEP) / 2), 2)
    m = {d: middle(v) for d, v in change.items()}
    # What the land beside that stretch does by itself, on either side. (A ramp down to the edge
    # turns as sharply again at its far end, so what is near excuses only much less than itself.)
    near, band = ([d for d in sorted(m) if d and (abs(d) <= BESIDE) == x] for x in (True, False))
    control = np.max([m[d] for d in band], axis=0)
    limit = np.maximum(np.maximum(CREASE, TIMES * control), np.max([m[d] for d in near], axis=0) / TIMES)
    over = np.flatnonzero(m[0] > limit)
    found = [[where(int(g[m[0][g].argmax()])), round(float(m[0][g].max()), 4), round(float(limit[g[m[0][g].argmax()]]), 4)]
             for g in np.split(over, np.flatnonzero(np.diff(over) > 1) + 1)] if len(over) else []
    worst = max(near, key=lambda d: m[d].max())
    each = lambda ds: np.abs(np.concatenate([change[k] for k in ds]))
    top = lambda v, p: round(float(np.nanpercentile(v, p)), 4) if np.isfinite(v).any() else None
    return {"land m": round(float(np.isfinite(change[0]).sum() * STEP), 2), "crease at the edge": round(float(m[0].max()), 4), "there": where(int(m[0].argmax())),
            "limit there": round(float(limit[m[0].argmax()]), 4), "crease near": round(float(m[worst].max()), 4), "near at": [where(int(m[worst].argmax())), worst],
            "max": top(each([0]), 100), "p95": top(each([0]), 95), "max near": top(each(near), 100), "p95 near": top(each(near), 95), "p95 control": top(each(band), 95),
            "ok": not found, "creases": found}


# ---------------------------------------------------------------- what needs records and extras
def edge_vertices(mesh, edge):
    """A tile's vertices on an edge as (a) compares them: sorted [(s, z)] in int mm."""
    v = grid(mesh.t.reshape(-1, 3))
    v = v[v[:, 1 - edge.axis] == int(edge.at) * 1000]
    return [tuple(x) for x in np.unique(np.column_stack([v[:, edge.axis] - int(edge.start) * 1000, v[:, 2]]), axis=0).tolist()]


def open_along(mesh, edge, vertices):
    """A tile's open spaces along each piece of its edge, as `EdgeRecord.segments` has them."""
    cuts = np.asarray(vertices, float) / 1000
    flat = np.flatnonzero(~mesh.wall)
    k, s0, s1, z0, z1 = _spans(mesh.t[flat], edge)
    out = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        stack = []
        for n in np.flatnonzero((s0 <= (a + b) / 2) & (s1 >= (a + b) / 2) & (s1 > s0)):
            z = tuple(int(round((z0[n] + (z1[n] - z0[n]) * (s - s0[n]) / (s1[n] - s0[n])) * 1000)) for s in (a, b))
            stack.append((z, flat[k[n]]))
        found, low = [], None
        for z, n in sorted(stack, key=lambda v: sum(v[0])):
            if low is not None:
                found.append((*low, *((None, "") if mesh.floor[n] else (z, mesh.owner[n]))))
            low = (z, (mesh.owner[n], int(mesh.level[n]), mesh.kind[n])) if mesh.floor[n] else None
        out.append(found + ([(*low, None, "")] if low is not None else []))
    return out


def record_of(mesh, edge, writer=None):
    """The record a tile's own mesh would write of its edge (see `EdgeRecord`)."""
    v = sorted({s for s, _ in edge_vertices(mesh, edge)})
    return EdgeRecord(v, open_along(mesh, edge, v), writer)


def against_record(a, b, edge, record):
    """(a): both tiles' vertices on the edge are the record's, and on every piece between two of
    them, at both its ends:
    - the tile that wrote the record has its spaces to the millimetre, owners and all;
    - the later tile has each floor of the record's tag (owner, level) that is within a millimetre
      of the record's, and each such ceiling, at the record's height exactly; and wherever else it is
      open and the record solid, or the other way round, a wall on the edge closes it: a step, told."""
    if record is None:
        return {"ok": None, "why": "no edge record"}
    v = [int(s) for s in record.vertices]
    if len(record.segments) != max(len(v) - 1, 0):
        raise ValueError(f"{edge.name}: {len(record.segments)} pieces in the record between {len(v)} vertices")
    if record.writer not in (None, a.key, b.key):
        raise ValueError(f"{edge.name}: its record was written by {record.writer}")
    # (At both ends of a piece, a hair inside it: a floor can cross the record's in the middle.)
    walls = [walls_on((a, b), edge, np.array([(p + (q - p) * f) / 1000 for p, q in zip(v, v[1:])])) for f in (1e-4, 1 - 1e-4)]
    want = [[(tuple(map(int, lo)), tuple(tag), None if hi is None else tuple(map(int, hi)), over) for lo, tag, hi, over in s] for s in record.segments]
    ends = lambda spaces_: [[(lo[e] / 1000, np.inf if hi is None else hi[e] / 1000) for lo, _, hi, _ in spaces_] for e in (0, 1)]
    out = {}
    for name, m in (("a", a), ("b", b)):
        faults, steps = [], 0.0
        for q, (w, h) in enumerate(zip(want, open_along(m, edge, v))):
            if w == h:
                continue
            what = None
            if record.writer in (None, m.key):
                what = "not as recorded"
            else:
                off = lambda p, r: p != r and max(abs(x - y) for x, y in zip(p, r)) <= 1
                floor = any(x[1][:2] == y[1][:2] and off(x[0], y[0]) for x in w for y in h)
                ceiling = any(x[2] and y[2] and x[3] == y[3] and off(x[2], y[2]) for x in w for y in h)
                left = [x for e in (0, 1) for x in less(unlike(ends(w)[e], ends(h)[e]), union([c[:2] for c in walls[e][q]]))]
                if floor or ceiling:
                    what = "a millimetre off the record"
                elif any(hi - lo > EXACT + 1e-9 for lo, hi in left):
                    what = "open against the record"
            if what is None:
                steps += (v[q + 1] - v[q]) / 1000
            else:
                faults.append({"from": v[q], "to": v[q + 1], "what": what, "record": w, "tile": h})
        out[name] = {"stations": sorted({s for s, _ in edge_vertices(m, edge)} ^ set(v)), "faults": faults, "steps, walled m": round(steps, 3)}
    return {"ok": not any(side["stations"] or side["faults"] for side in out.values()), **out}


def extras(a, b, edge, record, drawn):
    """(f): ribbons end within 1 mm of the edge's station on both sides, one tread phase per
    flight, no rim risers on the edge, normals within 1 degree. `drawn`: {tile: what payload.py
    draws beside the mesh}. Neither it nor `record.extras` exists yet."""
    if record is None or drawn is None:
        return {"ok": None, "why": "no edge record or no extras"}
    raise NotImplementedError("(f) waits for the payload's extras cut at tile edges (format 2)")


# ---------------------------------------------------------------- a region
def check(tiles, survey=None, records=None, drawn=None, openings=None, shell=None, phase=(0.0, 0.0)):
    """Every interior edge of {(i, j): TileMesh}. "ok" is None where a metric was not run, and
    an edge passes only on those that were: "not run" lists the rest. `shell`: the one-go shell, cut
    into the same tiles, or a TileMesh to cut. `phase`: the solver's grid (`grid_steps`)."""
    c = whole(tiles, openings)
    if isinstance(shell, TileMesh):
        shell = cut(shell, list(tiles))
    if shell is not None and set(tiles) - set(shell):
        raise ValueError(f"the one-go shell has no tile {sorted(set(tiles) - set(shell))}")
    out = {}
    if not interior(tiles):
        raise ValueError("no two of the tiles share an edge: nothing to check")
    if records and {x.name for x in interior(tiles)} - set(records):
        raise ValueError(f"no record of {sorted({x.name for x in interior(tiles)} - set(records))}")
    for x in interior(tiles):
        a, b, rec = tiles[x.a], tiles[x.b], (records or {}).get(x.name)
        r = {"a": against_record(a, b, x, rec), **floors_and_walls(a, b, x, survey, shell and (shell[x.a], shell[x.b])), "c": c["edges"][x.name],
             "d": {"ok": None, "why": "needs the solved profiles"}, "e": land(a, b, x), "f": extras(a, b, x, rec, drawn)}
        r = {k: r[k] for k in "abcdefg"}
        r["not run"] = [k for k in "abcdefg" if r[k]["ok"] is None]
        r["failed"] = [k for k in "abcdefg" if r[k]["ok"] is False]
        out[x.name] = r
    return {"edges": out, "inside": c["inside"], "components": c["components"], "rim m": c["rim m"], "steps on no line": grid_steps(tiles, survey, phase), "ok": not any(r["failed"] for r in out.values())}


def cut(mesh, tiles):
    """One solve's triangles (a TileMesh of any size) cut along the tiles' edges: {(i, j):
    TileMesh}. Each side of a cut has the same corners: what seam-exact tiles look like."""
    pieces = [(np.asarray(t), k) for k, t in enumerate(mesh.t)]
    for ax in (0, 1):
        for line in sorted({TILE * (k[ax] + s) for k in tiles for s in (0, 1)}):
            new = []
            for t, k in pieces:
                d = t[:, ax] - line
                if (d >= -1e-9).all() or (d <= 1e-9).all():
                    new.append((t, k))
                    continue
                for sign in (-1, 1):
                    poly = []
                    for n in range(3):
                        p, q, dp, dq = t[n], t[(n + 1) % 3], d[n], d[(n + 1) % 3]
                        if sign * dp >= 0:
                            poly.append(p)
                        if dp * dq < 0:
                            # (From the same end whichever way round, so both triangles of an edge cut it alike.)
                            (p, dp), (q, dq) = sorted(((p, dp), (q, dq)), key=lambda v: tuple(v[0]))
                            c = p + (q - p) * dp / (dp - dq)
                            c[ax] = line
                            poly.append(c)
                    new += [(np.array([poly[0], poly[n], poly[n + 1]]), k) for n in range(1, len(poly) - 1)]
            pieces = new
    by = defaultdict(list)
    for t, k in pieces:
        v = grid(t)
        if len(np.unique(v, axis=0)) < 3:
            continue  # (a crumb of the cut: two corners in one millimetre)
        by[tuple(int(x) for x in np.floor(t[:, :2].mean(0) / TILE))].append((t, k))
    level = [None if not f else int(l) for f, l in zip(mesh.floor, mesh.level)]
    return {key: TileMesh(*key, np.array([t for t, _ in by[key]]), [mesh.owner[k] for _, k in by[key]], [mesh.kind[k] for _, k in by[key]], [level[k] for _, k in by[key]]) for key in tiles}


# ---------------------------------------------------------------- files
def load(path, key=None):
    """(TileMesh, Survey or None) of a kept solve: {"t", "owner", "kind", "level", "survey",
    "structures"} in the map's metres, or {"r": solve_window's result}."""
    d = pickle.loads(Path(path).read_bytes())
    if "error" in d:
        raise ValueError(f"{path}: {d['error']}")
    m = d["r"].mesh if "r" in d else None
    t, owner, kind, level = (m.t, m.owner, m.kind, m.level) if m else (d["t"], d["owner"], d["kind"], d["level"])
    i, j = map(int, (key or Path(path).stem).split("_"))
    mesh = TileMesh(i, j, np.asarray(t, float) + [*ORIGIN, 0], owner, kind, level)
    return mesh, survey_of(d) if "survey" in d else None


def survey_of(d):
    lines = [shapely.linestrings(p[:, :2] + ORIGIN) for _, _, p in d["survey"]["lines"] if len(p) > 1]
    lines += [shapely.linestrings(r[:, :2] + ORIGIN) for _, _, rings in d["survey"]["areas"] for r in rings if len(r) > 1]
    shapes = [g for w in d.get("structures", ()) for g in shapely.get_parts(shapely.from_wkb(w)) if g.geom_type == "Polygon"]
    outlines = [shapely.linestrings(shapely.get_coordinates(r) + ORIGIN) for g in shapes for r in (g.exterior, *g.interiors)]
    return Survey(lines, outlines, np.asarray(d["survey"]["ends"]).reshape(-1, 2) + ORIGIN)


def merged(surveys):
    s = [x for x in surveys if x is not None]
    return Survey([l for x in s for l in x.lines], [l for x in s for l in x.structures], np.vstack([np.empty((0, 2)), *(x.ends for x in s)])) if s else None


def line_of(name, r):
    b, c, e, g = r["b"], r["c"], r["e"], r["g"]
    return (f"{name}: failed {','.join(r['failed']) or '-'} | dz max {b['max dz']:.3f}, over 1 mm {b['dz over m']['0.001']:g} m, over 0.3 {b['dz over m']['0.3']:g} m; one-sided {b['one-sided m']:g} m; "
            f"gap max {b['max gap']:.2f}, over 0.3 {b['gap over m']['0.3']:g} m | slits {c['level m']:g}+{c['upright m']:g} m, degenerate {c['degenerate']}, doubled {c['doubled']}, parted {len(c['parted'])} | "
            f"crease at edge {e['crease at the edge']:.3f}, near {e['crease near']:.3f}, over limit {len(e['creases'])} | walls {g['walls m']:g} m, artificial {g['artificial m']:g}, stray {g['stray m']:g}" + (f", not in the shell {g['not in the shell m']:g}" if g["against the shell"] else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("meshes", type=Path)
    ap.add_argument("--tiles", help="i_j,...: all in the folder unless given")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--shell", type=Path, help="the block's one-go shell, kept as a tile is")
    ap.add_argument("--records", type=Path, help="a pickle of {edge name: EdgeRecord}")
    ap.add_argument("--map-frame", action="store_true", help="the meshes were solved in the map's metres: count grid steps along that grid")
    a = ap.parse_args()
    keys = a.tiles.split(",") if a.tiles else sorted(p.stem for p in a.meshes.glob("[0-9]*_*[0-9].pkl"))
    got = {tuple(map(int, k.split("_"))): load(a.meshes / f"{k}.pkl") for k in keys}
    rep = check({k: m for k, (m, _) in got.items()}, merged([s for _, s in got.values()]), records=pickle.loads(a.records.read_bytes()) if a.records else None,
                shell=load(a.shell, "0_0")[0] if a.shell else None, phase=MAP_PHASE if a.map_frame else (0.0, 0.0))
    for name, r in rep["edges"].items():
        print(line_of(name, r))
    for k, v in rep["steps on no line"].items():
        print(f"steps on no surveyed line, {k}: {v['steps m']:g} m of {v['line m']:g} ({v['per 1000 m']} to the 1,000 m), over 0.3 m {v['over 0.3 m']:g} ({v['over 0.3 m per 1000 m']})")
    print("not run:", ", ".join(sorted({k for r in rep["edges"].values() for k in r["not run"]})))
    if a.out:
        a.out.write_text(json.dumps(rep, indent=1, default=lambda v: v.item() if hasattr(v, "item") else str(v)), encoding="utf-8")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
