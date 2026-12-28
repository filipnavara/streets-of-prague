"""The solver's code as it was before its faster paths (performance batch 1, HEAD 06de8ab48):
the reference test_terrain3_exact.py compares each faster path with, bit for bit. Test-only:
nothing in terrain3 imports it, and it is not part of the code stamp.

Each function is the old code as it stood, with `self` made an argument and the faster
paths' own helpers (`locate`, `running`) replaced by these old ones.

These are oracles for changes that keep every answer: a faster path must agree with them bit for
bit. When the solver's behaviour changes on purpose (a new rule, a fixed fault, other numbers),
an oracle here no longer says what the code should do. Then either make the same change in both,
the faster path and its oracle here, so that the test still compares two readings of one rule; or,
where the old reading is no longer worth keeping, retire that oracle and the tests that use it,
and say so in the change. Never loosen `same` or a test's tolerance to let a change through.
"""
import numpy as np
import shapely
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

from terrain3.ground import CLEAR, FLUSH, LAND_TURNS, REACH, STEEP, faces_of, smeared
from terrain3.solid import ALIKE, APART_AT, CRUST, HAIR, LANES, TINY, blend


def spline(coef, step, s):
    """`Profile._spline`."""
    k = np.clip(np.floor(s / step).astype(int), 0, len(coef) - 4)
    t = s / step - k
    return (coef[k] * (1 - t) ** 3 + coef[k + 1] * (3 * t ** 3 - 6 * t * t + 4) + coef[k + 2] * (-3 * t ** 3 + 3 * t * t + 3 * t + 1) + coef[k + 3] * t ** 3) / 6


def running(p, s, t=0.0):
    """`Profile.running`."""
    s = np.asarray(s, float)
    z = spline(p.h, p.step, s + p.shift)
    if len(p.f):
        z = z + spline(p.f, p.cross, s + p.cshift) * np.clip(t, -p.need["sheet"], p.need["sheet"])
    return z


def locate(c, xy):
    """`Corridor.locate`: (station, how far left, distance) of points."""
    p = shapely.points(xy)
    s = shapely.line_locate_point(c.line, p)
    a, b = c.at(np.maximum(s - 0.25, 0)), c.at(np.minimum(s + 0.25, c.line.length))
    u = b - a
    u /= np.maximum(np.hypot(*u.T), 1e-9)[:, None]
    d = np.asarray(xy) - c.at(s)
    far = shapely.distance(c.line, p)
    for end, way in ((0.0, -1), (c.line.length, 1)):
        if end in c.cuts:
            far = far + 3 * np.where(np.abs(s - end) < 1e-6, np.maximum(way * (u * d).sum(1), 0), 0)
    return s, u[:, 0] * d[:, 1] - u[:, 1] * d[:, 0], far


def on_side(surface, xy, centre, seen=np.nan, here=None, nearest=None):
    """`Surface.on_side`: every member read everywhere."""
    self = surface
    d, z, foot = [], [], []
    for m in self.members:
        s, t, far = locate(m.c, np.asarray(centre, float)[None])
        d.append(far[0]), z.append(running(m, s, t)[0] - m.bed), foot.append(s)
    d, z = np.array(d), np.array(z)
    k = int(np.argmin(d)) if nearest is None else nearest
    if np.isfinite(seen) and (d[k] > LANES or seen - z[k] > self.members[k].c.free(float(foot[k][0])) + CRUST - HAIR or here and d[k] > self.members[k].need["beside"] and not here(self.members[k].c.at(foot[k])[0])):
        can = np.flatnonzero(d < np.array([m.need["sheet"] for m in self.members]) + self.extra)
        if len(can) and abs(z[k] - seen) > ALIKE:
            k = int(can[np.argmin(np.abs(z[can] - seen))])
    first = self.members[k]
    s, t, _ = locate(first.c, xy)
    near = running(first, s, t) - first.bed
    top, below = np.zeros(len(xy)), np.zeros(len(xy))
    for m in self.members:
        s, t, d = locate(m.c, xy)
        z = running(m, s, t) - m.bed
        w = blend(d, m.need["sheet"] + self.extra) * np.clip((APART_AT - np.abs(z - near)) / (APART_AT - ALIKE), 0, 1)
        top, below = top + w * z, below + w
    return np.where(below > 0, top / np.maximum(below, TINY), near)


def at(surface, p):
    """`Surface.at`'s blend at points `p` (without its memo): every member read at every point."""
    self = surface
    p = np.asarray(p, float)
    top, below = np.zeros(len(p)), np.zeros(len(p))
    far, near = np.full(len(p), np.inf), np.zeros(len(p))
    found = []
    for m in self.members:
        s, t, d = locate(m.c, p)
        z = running(m, s, t) - m.bed
        found.append((z, blend(d, m.need["sheet"] + self.extra)))
        near = np.where(d < far, z, near)
        far = np.minimum(d, far)
    for z, w in found:
        w = w * np.clip((APART_AT - np.abs(z - near)) / (APART_AT - ALIKE), 0, 1)
        top, below = top + w * z, below + w
    return np.where(below > 0, top / np.maximum(below, TINY), near)


def nearest_of(cs, xy):
    """What `solve_window`'s `rough` and the surfaces' `far` read: each corridor at every point,
    the first strictly nearer kept. (who, station, distance)."""
    xy = np.asarray(xy, float)
    who, st, best = np.full(len(xy), -1), np.zeros(len(xy)), np.full(len(xy), np.inf)
    for i, c in enumerate(cs):
        s, _, d = locate(c, xy)
        take = d < best
        who, st = np.where(take, i, who), np.where(take, s, st)
        best = np.minimum(best, d)
    return who, st, best


def far(cs, xy):
    """The surfaces' `far` in `solve_window`: np.min of every member's distance."""
    return np.min([locate(c, np.asarray(xy, float))[2] for c in cs], axis=0)


def nearer_seen(cs, xy, seen, z):
    """`solve_window`'s `nearest` after `rough` (of a group's corridors, the railways left
    out): every corridor read at every point."""
    z = np.array(z, float)
    off = np.abs(seen - z)
    for c in cs:
        if c.mode == "rail":
            continue
        s, _, d = locate(c, xy)
        v = np.interp(s, c.s, c.rough)
        better = (d < c.need["sheet"]) & (np.abs(seen - v) < off)
        z, off = np.where(better, v, z), np.where(better, np.abs(seen - v), off)
    return z


def rough(found, here, group, g, xy):
    """`solve_window`'s `rough` (`build.group_rough`): a group's height before the fit, its
    nearest corridor's, every corridor of the group read at every point."""
    best, z = np.full(len(xy), np.inf), np.zeros(len(xy))
    for i in here:
        if group[i] == g:
            s, _, d = locate(found[i], xy)
            z = np.where(d < best, np.interp(s, found[i].s, found[i].rough), z)
            best = np.minimum(best, d)
    return z


def nearest(found, here, group, g, xy, seen):
    """`solve_window`'s `nearest` (`build.group_nearest`): `rough`, but beside the streets of a
    group that is on two levels, of the one as high as the ground is seen."""
    z = rough(found, here, group, g, xy)
    off = np.abs(seen - z)
    for i in here:
        if group[i] == g and found[i].mode != "rail":
            s, _, d = locate(found[i], xy)
            v = np.interp(s, found[i].s, found[i].rough)
            better = (d < found[i].need["sheet"]) & (np.abs(seen - v) < off)
            z, off = np.where(better, v, z), np.where(better, np.abs(seen - v), off)
    return z


def fit(land, g, lidar, points, over, edges, walls, patch=None):
    """`Land._fit`, row by row."""
    self = land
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
        return {"xy": None, "z": z}
    index = {(int(a), int(b)): k for k, (a, b) in enumerate(xy)}
    rows, cols, vals, want, sig, robust, firm = [], [], [], [], [], [], []
    pinned, pz, soft = np.zeros(len(xy), bool), np.full(len(xy), np.nan), np.zeros(len(xy), bool)
    for q, f, hard in self.pins:
        k = shapely.contains_xy(q, *xy.T) & ~pinned & ~soft
        if k.any():
            if hard:
                pz[k], pinned[k] = f(xy[k]), True
            else:
                pz[k], soft[k] = f(xy[k]), True
    pinned &= np.isfinite(pz)
    soft &= np.isfinite(pz)

    def row(entries, value, sigma, r, hard=False):
        for c, v in entries:
            rows.append(len(want)), cols.append(c), vals.append(v)
        want.append(value), sig.append(sigma), robust.append(r), firm.append(hard)
    pairs = [(k, index.get((int(a) + dx, int(b) + dy)), index.get((int(a) + 2 * dx, int(b) + 2 * dy)))
             for k, (a, b) in enumerate(xy) for dx, dy in ((1, 0), (0, 1))]
    first = [(a, b) for a, b, _ in pairs if b is not None]
    ok = np.zeros(0, bool)
    if first:
        ok = shapely.covers(g, shapely.linestrings(np.stack([xy[[a for a, _ in first]], xy[[b for _, b in first]]], 1)))
    joined = {p for p, o in zip(first, ok) if o and pinned[p[0]] == pinned[p[1]]}
    seen = ~shapely.contains_xy(over, *xy.T) & ~shapely.intersects_xy(self.houses, *xy.T) & ~pinned
    good = seen & ~smeared(xy, lidar, self.sheer)
    face = np.zeros(len(xy), bool)
    if self.sheer is not None and (good & (lidar.at(xy, lidar.range) >= STEEP)).any():
        face = seen & (lidar.at(xy, lidar.range) >= STEEP) & (lidar.at(xy, faces_of(lidar).astype(float)) > 0.5)
        if self.benches is not None and not self.benches.is_empty:
            face &= ~shapely.dwithin(self.benches, shapely.points(xy), REACH)
    for a, b, c in pairs:
        if (a, b) in joined:
            row([(a, 1), (b, -1)], 0, 0.6, False)
            if (b, c) in joined and not (face[a] or face[b] or face[c]):
                row([(a, 1), (b, -2), (c, 1)], 0, 0.08, False)
    if walls is not None and not walls.is_empty:
        clear = good & (shapely.distance(walls, shapely.points(xy)) > CLEAR)
        if clear.any():
            good = clear
        if len(lines) and patch:
            below = patch(lines[:, :2]) - lines[:, 2] > 1.5
            lines = lines[~(below & shapely.contains_xy(self.tubes, *lines[:, :2].T))]
        if len(lines) and good.any():
            seen_ = cKDTree(xy[good])
            d, k = seen_.query(lines[:, :2], k=min(6, int(good.sum())))
            z = lidar.at(xy[good])[k.reshape(len(lines), -1)]
            wrong = (shapely.distance(walls, shapely.points(lines[:, :2])) < 0.3) & (d.reshape(len(lines), -1)[:, 0] < 6) & (np.abs(np.median(z, 1) - lines[:, 2]) > 1.0)
            lines = lines[~wrong | shapely.contains_xy(self.dark, *lines[:, :2].T)]
    if patch and walls is not None and not walls.is_empty and shapely.distance(walls, shapely.points(xy)).max() <= CLEAR:
        z = patch(xy)
        if np.isfinite(z).any():
            good = np.zeros(len(xy), bool)
            for k in np.flatnonzero(np.isfinite(z) & ~pinned):
                row([(k, 1)], z[k], 0.12, True)
            if len(lines):
                v = patch(lines[:, :2])
                lines = lines[~(np.abs(v - lines[:, 2]) > 0.5)]
    for k, z in zip(np.flatnonzero(good), lidar.at(xy)[good]):
        row([(k, 1)], z, 0.12, True)
    for k in np.flatnonzero(pinned):
        row([(k, 1)], pz[k], 0.02, True, True)
    for k in np.flatnonzero(soft):
        row([(k, 1)], pz[k], 0.12, True)
    tree = cKDTree(xy)
    if len(lines):
        d, k = tree.query(lines[:, :2], distance_upper_bound=1.5)
        for i in np.flatnonzero(np.isfinite(d)):
            if not pinned[k[i]]:
                row([(k[i], 1)], lines[i, 2], 0.08 + 0.1 * d[i], True)
    if not any(robust):
        return {"xy": xy, "z": None, "tree": tree}
    a, b = np.array(sorted(joined), int).reshape(-1, 2).T
    _, part = connected_components(sparse.coo_matrix((np.ones(len(a)), (a, b)), (len(xy), len(xy))), directed=False)
    told = np.zeros(len(xy), bool)
    told[[c for c, w in zip(cols, rows) if robust[w]]] = True
    sure = np.isin(part, part[told])
    shape = (lambda: (len(want), len(xy)))
    weight = np.ones(len(want))

    def solve(weight):
        A = sparse.csr_matrix((vals, (rows, cols)), shape())
        W = sparse.diags(weight / np.array(sig) ** 2)
        z = spsolve((A.T @ W @ A + 1e-9 * sparse.eye(len(xy))).tocsc(), A.T @ (W @ np.array(want)))
        return np.atleast_1d(z), (A @ z - want) / np.array(sig)
    free = np.array(robust) & ~np.array(firm)
    for turn in range(LAND_TURNS):
        z, away = solve(weight)
        weight = np.where(free, 1 / (1 + (away / 2) ** 2) ** (0.5 if turn < 3 else 1.0), 1.0)
    p, h = edges
    d, k = tree.query(p, distance_upper_bound=1.5) if len(p) else (np.zeros(0), np.zeros(0, int))
    for i in np.flatnonzero(np.isfinite(d)):
        if abs(z[k[i]] - h[i]) < FLUSH and not pinned[k[i]]:
            row([(k[i], 1)], h[i], 0.05 + 0.1 * d[i], False)
    weight = np.r_[weight, np.ones(len(want) - len(weight))]
    z, away = solve(weight)
    z[pinned] = pz[pinned]
    if not sure.all():
        xy, z = xy[sure], z[sure]
        tree, index = cKDTree(xy), {(int(a), int(b)): k for k, (a, b) in enumerate(xy)}
    return {"xy": xy, "z": z, "tree": tree, "index": index}


# The checker (oracle.py).

def supported(route, mesh, name, inside=None):
    """`oracle.supported`: each wheel's floors read point by point (`Mesh.heights`)."""
    from terrain3.oracle import Problem, boxes
    problems, offs = [], []
    down, up = route.floor
    for s, mid, u, v, w, length in boxes(route):
        for side in route.wheels:
            for sign in ((1, -1) if side else (1,)):
                p = mid + v * side * sign
                if inside is not None and not inside(p[0], p[1]):
                    continue
                found = [(h - p[2], k) for h, k in mesh.heights(p[0], p[1])]
                ok = [(d, k) for d, k in found if -down <= d <= up]
                if ok:
                    offs.append(ok[0][0])
                    continue
                near = min(found, key=lambda f: abs(f[0]), default=None)
                problems.append(Problem("support", route.id, tuple(p), "no floor at all" if near is None else f"the nearest floor is {near[0]:+.2f} m from the running line",
                                        "" if near is None else str(mesh.owners[near[1]]), -1 if near is None else near[1], float(s), name))
    return problems, offs


def crossing(a, b):
    """`oracle.crossing`: segment pair by pair."""
    out = []
    for i in range(len(a.pts) - 1):
        for j in range(len(b.pts) - 1):
            p, r = a.pts[i], a.pts[i + 1] - a.pts[i]
            q, t = b.pts[j], b.pts[j + 1] - b.pts[j]
            det = r[0] * t[1] - r[1] * t[0]
            if abs(det) < 1e-12:
                continue
            d = q - p
            m, n = (d[0] * t[1] - d[1] * t[0]) / det, (d[0] * r[1] - d[1] * r[0]) / det
            if 0 <= m <= 1 and 0 <= n <= 1:
                x = p + r * m
                out.append((x[:2], float(x[2]), float(q[2] + t[2] * n)))
    return out


# The reading (sources.py).

def unread(rails, ways, window):
    """`sources.unread`: the 5 m band of the axes always made."""
    from terrain3.corridors import track_class
    from terrain3.sources import AXES
    out = {}
    for mode in AXES:
        tracks = [shapely.LineString(w["pts"]) for w in ways if w["tags"].get("railway") == mode and len(w["pts"]) > 1 and track_class(w["tags"]) == "running"]
        axes = shapely.union_all([shapely.LineString(r["pts"][:, :2]) for r in rails if r["mode"] == mode])
        out[mode] = [round(shapely.union_all(tracks).intersection(window).length, 1),
                     round(shapely.union_all(tracks).intersection(window).difference(axes.buffer(5)).length, 1)]
    return out
