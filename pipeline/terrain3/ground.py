"""The land left over once the transport is solved.

Each piece of land between the transport's surfaces is fitted on its own to the LiDAR and
the surveyed lines, so a height never leaks across a cutting or a wall. The transport's
edges are given to it; nothing goes back the other way.
"""
import numpy as np
import shapely
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve
from scipy.ndimage import distance_transform_edt, label
from scipy.spatial import cKDTree

from .corridors import gentle, place
from .faces import CLEAR, STEP

STEEP = 2.2   # m over 2 m: LiDAR this steep is a wall's smear where there can be a wall (REACH)
# How far from a step LiDAR's `range` (the spread of the 3 x 3 metre cells round a cell, read
# bilinearly from the four cells round a point) can still have both its sides: the window's
# half-width and the read's, 1 m each along both axes, so 2 m square, 2 sqrt 2 m across a step
# that runs diagonally to the grid. Farther from every wall the survey or the map has, LiDAR
# that steep is the ground's own slope (a rock face, a cutting), and is read as ground.
REACH = 2 * np.sqrt(2)


def deepest(reach, turns=91, shifts=10):
    """The deepest square (its distance to the nearest square outside, `distance_transform_edt`)
    of the squares nearer than `reach` to a straight line, over the line's every direction and
    offset to the grid: how deep a step's smear can be, since all of it is within REACH of the
    step. (Two squares for a line along the grid, sqrt 10 at about 20 degrees to it.)"""
    n = int(2 * np.ceil(reach) + 9)
    y, x = np.mgrid[0:n, 0:n] - n // 2
    out = 0.0
    for a in np.radians(np.linspace(0, 45, turns)):
        for s in np.linspace(0, 1, shifts, endpoint=False):
            e = distance_transform_edt(np.abs(x * np.cos(a) + y * np.sin(a) - s) < reach)
            out = max(out, float(e[n // 2 - 2:n // 2 + 3, n // 2 - 2:n // 2 + 3].max()))
    return out


# Steep ground with a square deeper than any step's smear can have (`deepest`) is no smear: a
# face (`faces_of`). (The census's steps that no line has were 2.8 and 3.2 deep: sqrt 8, sqrt 10.)
DEEP = deepest(REACH) + 1e-6
FLUSH = 0.7   # m: land this near a surface's edge in height meets it
BELOW = 1.5   # m: an island's lines this far under all of the street round it can be of what is below
MEET = 0.35   # m: two pieces of land that differ by less where they touch are one there
# Turns of the land's robust reweighting: NOT run to convergence (plan, Phase 0 step 4), still
# open. Run to its end (cap 1000, failing loudly), the redescending weights made four strata of
# the census worse (G2) with new land 0.4-0.6 m off clean LiDAR, and a convex loss made track
# and footpath worse; with the land as it was, the transport's (`fit.solve`) run to its end
# made four worse too. (The pins solid up to a deck are never weighed down: `firm`.)
LAND_TURNS = 8


def faces_of(lidar):
    """LiDAR's squares on a face: steep ground (`range` at least STEEP, joined square to square)
    with a square deeper than DEEP in it, wider than any one step's smear. Kept on `lidar`."""
    if getattr(lidar, "faces", None) is None:
        steep = lidar.range >= STEEP
        face = np.zeros(steep.shape, bool)
        if steep.any():
            part, n = label(steep, structure=np.ones((3, 3)))
            deep = np.unique(part[distance_transform_edt(steep) > DEEP])
            face = np.isin(part, deep[deep > 0])
        lidar.faces = face
    return lidar.faces


def smeared(xy, lidar, sheer=None):
    """Where LiDAR at points `xy` is the smear of a wall, not ground: steeper than STEEP, and
    within REACH of a line a wall can stand on (`sheer`: the survey's lines, the outlines of
    buildings and decks, the mapped paths) or not on a face (`faces_of`): narrow enough to be a
    step no line has. A face far from every line is the ground's own: a rock, a cutting. (`sheer`
    None: wherever it is that steep.)"""
    steep = lidar.at(xy, lidar.range) >= STEEP if len(xy) else np.zeros(0, bool)
    if sheer is None or not steep.any():
        return steep
    on = lidar.at(xy[steep], faces_of(lidar).astype(float)) > 0.5
    out = steep.copy()
    if not sheer.is_empty:
        on &= ~shapely.dwithin(sheer, shapely.points(xy[steep]), REACH)
    out[np.flatnonzero(steep)[on]] = False
    return out


class Land:
    def __init__(self, regions, lidar, lines, over, edges, under=(), walls=None, dark=None, patches=None, tubes=None, houses=None, pins=(), sheer=None, benches=None, tops=None, twofold=frozenset()):
        """`regions`: polygons; `lines`: surveyed level-zero lines; `over`: where a deck
        hides the ground from above (LiDAR there is invented); `edges`: (points [n, 2],
        heights) of the transport's surfaces; `under`: (deck polygon, underside(xy)): a line
        any higher there is the top of an abutment, not ground; `walls`: lines the ground
        steps at; `dark`: where LiDAR can't say which side of a wall a line is on;
        `patches`: for each region, how high the patch it is a piece of is at points;
        `tubes`: where a covered street has kerbs of its own below the land; `houses`: the
        survey's buildings, where LiDAR has the roof (a subway or a passage through one is
        under it): never read there, as under a deck. `pins`: [(polygon, height(xy))]: where
        the ground is solid up to a deck (`build.beneath`, owner, 23 December: E1), at the
        deck's own height, and parted from the land round it by the deck's side; or, with a
        third item False, (polygon, height(xy), False): where what is under a deck has its height
        from the survey and the map (`build.below_deck`), read there as LiDAR is in the open, and
        joined to the land round it. `sheer`: every line a wall can stand on that the survey or
        the map has (`smeared`); None: steep LiDAR is a smear everywhere, as before. `benches`:
        the mapped paths: one cut into a slope is a bench, with a step at its side, so LiDAR that
        steep within REACH of it is not read, and the land there is no face. `tops`: for each
        region, [(outline, height(xy), its own)] of the floors under cover it goes on into
        (`fill.lower_floors`): a line at the edge of one, higher than it by a wall's STEP, is at
        the top of the wall there: the ground before it is at its foot, the floor's. Of a floor
        whose height is not the survey's own, only between the points of `twofold`
        (`corridors.place`): the ones the survey files on two levels."""
        self.sheer = sheer if benches is None or sheer is None else shapely.union(sheer, benches)
        self.benches = benches
        if self.sheer is not None:
            shapely.prepare(self.sheer)
        self.pins = [(p[0], p[1], p[2] if len(p) > 2 else True) for p in pins if not p[0].is_empty]
        for g, *_ in self.pins:
            shapely.prepare(g)
        self.regions = regions
        self.tubes = tubes if tubes is not None else shapely.Polygon()
        shapely.prepare(self.tubes)
        self.dark = dark if dark is not None else over
        shapely.prepare(self.dark)
        self.pieces, self.known = [], {}
        shapely.prepare(over)
        self.houses = houses if houses is not None else shapely.Polygon()
        shapely.prepare(self.houses)
        seen = [p for l in lines for p in gentle(l["pts"], 1.2)]
        points, both = [np.empty((0, 3))], [np.zeros(0, bool)]
        for p in seen:
            at = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
            s = np.unique(np.r_[at, np.arange(0, at[-1], 1.0)])
            points.append(np.column_stack([np.interp(s, at, p[:, k]) for k in range(3)]))
            two = np.array([place(q) in twofold for q in p]) if twofold else np.zeros(len(p), bool)
            both.append(two[np.searchsorted(at, s, side="right") - 1] & two[np.searchsorted(at, s)])
        points, both = np.vstack(points), np.concatenate(both)
        for g, soffit in under:
            k = np.flatnonzero(shapely.contains_xy(g.buffer(1.0), *points[:, :2].T))
            k = k[points[k, 2] > soffit(points[k, :2]) - 0.5]
            points, both = np.delete(points, k, axis=0), np.delete(both, k)
        self.report, given = [], points
        for k, g in enumerate(regions):
            points = given
            for q, f, its in tops[k] if tops else ():
                i = np.flatnonzero(shapely.dwithin(q, shapely.points(given[:, :2]), 0.3) & (its | both))
                own, points = f(given[i, :2]), points.copy()
                points[i, 2] = np.where(given[i, 2] > own + STEP, own, points[i, 2])
            self.pieces.append(self._fit(g, lidar, points, over, edges, walls, patches[k] if patches else None))

    def _fit(self, g, lidar, points, over, edges, walls, patch=None):
        """One piece of land fitted to LiDAR, the surveyed lines, the pins and the transport's
        edges: smoothness rows between grid neighbours (none across a face), observation rows,
        then a robust reweighting and the edges joined where they meet it. The rows are built as
        arrays, in the order the point-by-point build made them, and the design matrix once per
        phase (test_terrain3_exact compares it with that build, bit for bit)."""
        x0, y0, x1, y1 = g.bounds
        gx, gy = np.meshgrid(np.arange(np.floor(x0), np.ceil(x1) + 1), np.arange(np.floor(y0), np.ceil(y1) + 1))
        xy = np.column_stack([gx.ravel(), gy.ravel()])
        shapely.prepare(g)
        xy = xy[shapely.contains_xy(g, *xy.T)]
        near = g.buffer(0.3)
        shapely.prepare(near)
        lines = points[shapely.contains_xy(near, *points[:, :2].T)] if len(points) else points
        if not len(xy):
            z = float(np.median(lines[:, 2])) if len(lines) else None
            # (An island too small for a square of LiDAR is as high as the survey's lines on it, but
            # not where they are far under all of the street round it and LiDAR has the street's
            # height there: then they are of what is below the street, whatever level the survey
            # gives them. (Lines over the street are a wall's top or a pier, too thin for LiDAR; a
            # low street at one side makes it the foot of a step.) LiDAR that has another height
            # than the street, a hole's bottom or a deck, says nothing against the lines.)
            rim = edges[1][shapely.dwithin(g, shapely.points(edges[0]), 0.1)] if z is not None and len(edges[0]) else []
            if len(rim):
                street, seen = float(np.median(rim)), float(np.median(lidar.at(lines[:, :2])))
                if rim.min() - z > BELOW and abs(seen - street) < FLUSH:
                    z = street
            return {"xy": None, "z": z}
        n = len(xy)
        index = {(int(a), int(b)): k for k, (a, b) in enumerate(xy)}
        # (Solid up to a deck: at its height, and nothing else is read there.)
        pinned, pz, soft = np.zeros(n, bool), np.full(n, np.nan), np.zeros(n, bool)
        for q, f, hard in self.pins:
            k = shapely.contains_xy(q, *xy.T) & ~pinned & ~soft
            if k.any():
                if hard:
                    pz[k], pinned[k] = f(xy[k]), True
                else:
                    pz[k], soft[k] = f(xy[k]), True
        pinned &= np.isfinite(pz)
        soft &= np.isfinite(pz)
        # Rows as blocks: (rows' entries [(col, val)] flattened with each row's length, values, sigmas, robust, firm)
        R_cols, R_vals, R_len, R_want, R_sig, R_rob, R_firm = [], [], [], [], [], [], []

        def rows_(cols, vals, length, want, sig, rob, firm):
            # (`rob`: a measurement, weighed against the others unless `firm`: never outweighed.)
            m = len(want)
            if not m:
                return
            R_cols.append(np.asarray(cols, np.int64)), R_vals.append(np.asarray(vals, np.int64)), R_len.append(np.broadcast_to(np.asarray(length, np.int64), (m,)))
            R_want.append(np.asarray(want, float)), R_sig.append(np.broadcast_to(np.asarray(sig, float), (m,))), R_rob.append(np.full(m, rob)), R_firm.append(np.full(m, firm))
        # The grid's neighbours one and two along x, then y, of each point, or -1.
        ix, iy = xy[:, 0].astype(np.int64), xy[:, 1].astype(np.int64)
        ox, oy = ix.min(), iy.min()
        grid = np.full((iy.max() - oy + 3, ix.max() - ox + 3), -1, np.int64)
        grid[iy - oy, ix - ox] = np.arange(n)
        nb1 = np.stack([grid[iy - oy, ix - ox + 1], grid[iy - oy + 1, ix - ox]], 1)   # [n, 2 directions]
        nb2 = np.stack([grid[iy - oy, ix - ox + 2], grid[iy - oy + 2, ix - ox]], 1)
        slot_a = np.repeat(np.arange(n), 2)  # the original's pairs, point by point, x then y
        slot_b, slot_c = nb1.ravel(), nb2.ravel()
        has = slot_b >= 0
        fa, fb = slot_a[has], slot_b[has]
        ok = np.zeros(0, bool)
        if len(fa):
            ok = shapely.covers(g, shapely.linestrings(np.stack([xy[fa], xy[fb]], 1)))
        J = np.zeros(2 * n, bool)
        J[np.flatnonzero(has)[ok & (pinned[fa] == pinned[fb])]] = True
        seen = ~shapely.contains_xy(over, *xy.T) & ~shapely.intersects_xy(self.houses, *xy.T) & ~pinned
        good = seen & ~smeared(xy, lidar, self.sheer)
        # (On a face, a rock or a cutting, the land is as steep as LiDAR has it, and does not
        # bend round its foot and its top as it does elsewhere: nor where a line's smear is
        # read on it as no ground.)
        face = np.zeros(n, bool)
        if self.sheer is not None and (good & (lidar.at(xy, lidar.range) >= STEEP)).any():
            face = seen & (lidar.at(xy, lidar.range) >= STEEP) & (lidar.at(xy, faces_of(lidar).astype(float)) > 0.5)
            if self.benches is not None and not self.benches.is_empty:
                face &= ~shapely.dwithin(self.benches, shapely.points(xy), REACH)
        dirs = np.tile([0, 1], n)
        bc = np.where(has, 2 * np.maximum(slot_b, 0) + dirs, 0)
        J2 = J & J[bc] & has
        cc = np.maximum(slot_c, 0)
        J2 &= slot_c >= 0
        J2 &= ~(face[slot_a] | face[np.maximum(slot_b, 0)] | face[cc])
        # Interleave: each slot's first difference, then its second.
        s1, s2 = np.flatnonzero(J), np.flatnonzero(J2)
        key = np.r_[2 * s1, 2 * s2 + 1]
        order = np.argsort(key, kind="stable")
        second = order >= len(s1)
        sl = np.r_[s1, s2][order]
        a_, b_, c_ = slot_a[sl], slot_b[sl], slot_c[sl]
        length = np.where(second, 3, 2)
        cols = np.full((len(sl), 3), -1, np.int64)
        vals = np.zeros((len(sl), 3), np.int64)
        cols[:, 0], cols[:, 1] = a_, b_
        vals[:, 0], vals[:, 1] = 1, np.where(second, -2, -1)
        cols[second, 2], vals[second, 2] = c_[second], 1
        keep = cols >= 0
        rows_(cols[keep], vals[keep], length, np.zeros(len(sl)), np.where(second, 0.08, 0.6), False, False)
        if walls is not None and not walls.is_empty:
            clear = good & (shapely.distance(walls, shapely.points(xy)) > CLEAR)
            if clear.any():
                good = clear
            if len(lines) and patch:
                # (A kerb in a tunnel under this land says nothing of it.)
                below = patch(lines[:, :2]) - lines[:, 2] > 1.5
                lines = lines[~(below & shapely.contains_xy(self.tubes, *lines[:, :2].T))]
            if len(lines) and good.any():
                # (A line along a wall is at its top or its foot: this land's is the one that
                # LiDAR has it near.)
                seen_ = cKDTree(xy[good])
                d, k = seen_.query(lines[:, :2], k=min(6, int(good.sum())))
                z = lidar.at(xy[good])[k.reshape(len(lines), -1)]
                wrong = (shapely.distance(walls, shapely.points(lines[:, :2])) < 0.3) & (d.reshape(len(lines), -1)[:, 0] < 6) & (np.abs(np.median(z, 1) - lines[:, 2]) > 1.0)
                lines = lines[~wrong | shapely.contains_xy(self.dark, *lines[:, :2].T)]
        if patch and walls is not None and not walls.is_empty and shapely.distance(walls, shapely.points(xy)).max() <= CLEAR:
            # (Too narrow for LiDAR to be on it alone: as high as the patch it is a piece of.)
            z = patch(xy)
            if np.isfinite(z).any():
                good = np.zeros(n, bool)
                k = np.flatnonzero(np.isfinite(z) & ~pinned)
                rows_(k, np.ones(len(k)), 1, z[k], 0.12, True, False)
                if len(lines):
                    v = patch(lines[:, :2])
                    lines = lines[~(np.abs(v - lines[:, 2]) > 0.5)]
        k = np.flatnonzero(good)
        rows_(k, np.ones(len(k)), 1, lidar.at(xy)[good], 0.12, True, False)
        # (Solid up to the deck by rule: what the land round it says never weighs it down.)
        k = np.flatnonzero(pinned)
        rows_(k, np.ones(len(k)), 1, pz[k], 0.02, True, True)
        k = np.flatnonzero(soft)
        rows_(k, np.ones(len(k)), 1, pz[k], 0.12, True, False)
        tree = cKDTree(xy)
        if len(lines):
            d, k = tree.query(lines[:, :2], distance_upper_bound=1.5)
            i = np.flatnonzero(np.isfinite(d))
            i = i[~pinned[k[i]]]
            rows_(k[i], np.ones(len(i)), 1, lines[i, 2], 0.08 + 0.1 * d[i], True, False)
        cat = lambda L, dt: np.concatenate(L) if L else np.zeros(0, dt)
        cols, vals, lens = cat(R_cols, np.int64), cat(R_vals, np.int64), cat(R_len, np.int64)
        want, sig, robust, firm = cat(R_want, float), cat(R_sig, float), cat(R_rob, bool), cat(R_firm, bool)
        rows = np.repeat(np.arange(len(want)), lens)
        if not robust.any():
            return {"xy": xy, "z": None, "tree": tree}
        # (What nothing was measured on, and nothing joins to what was, is as high as that.)
        a, b = slot_a[J], slot_b[J]
        o = np.lexsort((b, a))
        a, b = a[o], b[o]
        _, part = connected_components(sparse.coo_matrix((np.ones(len(a)), (a, b)), (n, n)), directed=False)
        told = np.zeros(n, bool)
        told[cols[robust[rows]]] = True
        sure = np.isin(part, part[told])

        def design(rows, cols, vals, m):
            return sparse.csr_matrix((vals, (rows, cols)), (m, n))
        A, S2 = design(rows, cols, vals, len(want)), sig ** 2
        weight = np.ones(len(want))

        def solve(weight):
            W = sparse.diags(weight / S2)
            M = (A.T @ W @ A + 1e-9 * sparse.eye(n)).tocsc()
            z = spsolve(M, A.T @ (W @ want))
            return np.atleast_1d(z), (A @ z - want) / sig
        # (A pin, solid up to a deck by rule, is never weighed down.)
        free = robust & ~firm
        for turn in range(LAND_TURNS):
            z, away = solve(weight)
            weight = np.where(free, 1 / (1 + (away / 2) ** 2) ** (0.5 if turn < 3 else 1.0), 1.0)
        # Then the transport's edges, where the land is seen to come up (or down) to them.
        p, h = edges
        d, k = tree.query(p, distance_upper_bound=1.5) if len(p) else (np.zeros(0), np.zeros(0, int))
        i = np.flatnonzero(np.isfinite(d))
        if len(i):
            i = i[(np.abs(z[k[i]] - h[i]) < FLUSH) & ~pinned[k[i]]]
        if len(i):
            m0 = len(want)
            rows = np.r_[rows, m0 + np.arange(len(i))]
            cols, vals = np.r_[cols, k[i]], np.r_[vals, np.ones(len(i), np.int64)]
            want, sig = np.r_[want, h[i]], np.r_[sig, 0.05 + 0.1 * d[i]]
            A, S2 = design(rows, cols, vals, len(want)), sig ** 2
        weight = np.r_[weight, np.ones(len(want) - len(weight))]
        z, away = solve(weight)
        # (Solid up to a deck is at the deck, exactly: where its height steps, the land's
        # bending does not round it off. Nothing else joins a pinned point.)
        z[pinned] = pz[pinned]
        if not sure.all():
            xy, z = xy[sure], z[sure]
            tree, index = cKDTree(xy), {(int(a), int(b)): k for k, (a, b) in enumerate(xy)}
        return {"xy": xy, "z": z, "tree": tree, "index": index}

    def keep(self, region, xy):
        self.known[region] = dict(zip(map(tuple, np.round(xy, 4)), self.at(region, xy)))

    def meet(self):
        """Where two pieces touch at nearly one height they do so exactly."""
        at = {}
        for r, known in self.known.items():
            for p, z in known.items():
                at.setdefault(p, []).append((r, z))
        for p, who in at.items():
            who = [q for q in who if np.isfinite(q[1])]  # (One that nothing says the height of takes none away.)
            z = [v for _, v in who]
            if len(who) > 1 and 0 < max(z) - min(z) < MEET:
                for r, _ in who:
                    self.known[r][p] = float(np.mean(z))

    def kept(self, region, xy):
        return np.array([self.known[region][tuple(p)] for p in np.round(xy, 4)])

    def at(self, region, xy):
        """Heights of a region's land at points on or in it."""
        p = self.pieces[region]
        xy = np.asarray(xy, float)
        if p["xy"] is None or p["z"] is None:
            return np.full(len(xy), np.nan if p["z"] is None else p["z"])
        f = np.floor(xy).astype(int)
        t = xy - f
        c = np.array([[p["index"].get((a + dx, b + dy), -1) for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1))] for a, b in f.tolist()]).reshape(-1, 4)
        u, v = t.T
        out = (np.column_stack([(1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v]) * p["z"][c]).sum(1)
        out[(c < 0).any(1)] = np.nan
        left = np.isnan(out)
        if left.any():
            n = min(4, len(p["xy"]))
            d, k = p["tree"].query(xy[left], k=n)
            d, k = d.reshape(-1, n), k.reshape(-1, n)
            w = 1 / (d ** 2 + 0.05)
            out[left] = (w * p["z"][k]).sum(1) / w.sum(1)
        return out
