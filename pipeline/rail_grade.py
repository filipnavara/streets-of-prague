"""The railway's formation: the ground under a track follows the track.

A track took the lattice's height under it, a point at a time. The lattice there is the
terrain model's and the survey's mix: a drain beside the line, the next track's ballast
shoulder, a platform's edge, a retaining wall's ramp. Round Libeň 9 % of the railway's
metres were more than 0.15 m off the straight line through the track 12 m either side
(a wave a train couldn't run over), and tracks side by side in a yard stood 0.3–0.7 m
apart in height.

A railway is graded: along a track the ground is one smooth line. So each track between
two junctions gets a profile, a smooth line through what the ground says along it,
fitted to the absolute error (a pit or a hump is an outlier, not a target) with a penalty
on its bend; and the lattice within HALF of the track takes the profile's height there,
less and less out to HALF + SHOULDER. Where tracks run side by side at one height their
bands overlap and share it.

Not along a stretch whose ground is more than LIMIT off the line: there the track isn't
on this ground (a culvert's dip, an embankment's gap), and what carries it is another
rule's to say (the game's carriedRails, a deck). Not on a bridge or
in a tunnel (`skip`), where the ground is the street's below or the hill's above; the
line is fitted across them from the ground at either end. Not on a car street (a level
crossing is the street's), on the water, on a terrace (a wall's strip has its own
height) or over a tunnel's bore."""
import warnings

import numpy as np
import shapely
from scipy import ndimage, sparse
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree
from shapely.ops import unary_union

SPACING = 1.0  # m between a track's samples
SMOOTH = 2e5  # the bend's weight in the fit (m⁴): a railway's vertical curves are kilometres in radius
ROUNDS = 30
HALF, SHOULDER = 3.0, 3.0  # m: the formation's half width, and the blend beyond it
LIMIT = 1.2  # m: ground further than this from the line isn't the track's
BESIDE = 0.6  # m: tracks side by side within this of each other in height are one formation
SHORT = 12.0  # m: a shorter stretch of track is left alone


def profile(h, weight=None, smooth=SMOOTH, rounds=ROUNDS):
    """A smooth line through the heights `h` a SPACING apart: least absolute deviation
    (iteratively reweighted), second differences penalised. `weight`: 0 where a sample
    says nothing (a bridge, a tunnel, no ground), and the line runs straight on there."""
    h = np.asarray(h, dtype=float)
    n = len(h)
    known = np.isfinite(h) if weight is None else np.isfinite(h) & (np.asarray(weight) > 0)
    if known.sum() < 2:
        return np.full(n, np.nan)
    if n < 3:
        return np.where(known, h, np.nanmean(h[known]))
    filled = np.where(known, h, 0.0)
    d = sparse.diags([1.0, -2.0, 1.0], [0, 1, 2], shape=(n - 2, n))
    penalty = (smooth / SPACING ** 4) * (d.T @ d)
    w, z = known.astype(float), filled
    for _ in range(rounds):
        z = spsolve((sparse.diags(w) + penalty).tocsc(), w * filled)
        w = known / np.maximum(np.abs(filled - z), 0.05)
    return z


def _bilinear(grid, a, b, free=None):
    """The lattice's height at (a, b) in lattice steps, between the corners that count
    (`free`, as the game reads a cell a step crosses: the plain ground's corners, not a
    wall's terrace beside the track); NaN with none."""
    ia = np.clip(np.floor(a).astype(int), 0, grid.shape[1] - 2)
    ib = np.clip(np.floor(b).astype(int), 0, grid.shape[0] - 2)
    fa, fb = a - ia, b - ib
    total, weight = np.zeros(len(a)), np.zeros(len(a))
    for da, db, w in ((0, 0, (1 - fa) * (1 - fb)), (1, 0, fa * (1 - fb)), (0, 1, (1 - fa) * fb), (1, 1, fa * fb)):
        h = grid[ib + db, ia + da].astype(float)
        ok = np.isfinite(h) if free is None else np.isfinite(h) & free[ib + db, ia + da]
        total += np.where(ok, w * h, 0.0)
        weight += np.where(ok, w, 0.0)
    out = np.where(weight > 1e-6, total / np.maximum(weight, 1e-6), np.nan)
    # Where a step in the lattice crosses the cell (a cutting's side, a wall the survey
    # didn't make a terrace of), the track is on the side it is nearer: its nearest corner.
    corners = np.stack([np.where(np.isfinite(grid[ib + db, ia + da]) & (True if free is None else free[ib + db, ia + da]), grid[ib + db, ia + da], np.nan)
                        for da, db in ((0, 0), (1, 0), (0, 1), (1, 1))]).astype(float)
    near = np.stack([np.hypot(fa - da, fb - db) for da, db in ((0, 0), (1, 0), (0, 1), (1, 1))])
    near[~np.isfinite(corners)] = np.inf
    with np.errstate(invalid="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        stepped = np.nanmax(corners, axis=0) - np.nanmin(corners, axis=0) > LIMIT
    k = np.argmin(near, axis=0)
    out = np.where(stepped & np.isfinite(out), corners[k, np.arange(len(a))], out)
    out[(a < 0) | (b < 0) | (a > grid.shape[1] - 1) | (b > grid.shape[0] - 1)] = np.nan
    return out


def grade_grid(grid, x0, y0, step, tracks, free=None, skip=None, ground=None):
    """Grade the lattice `grid` (rows north, `x0`, `y0`: its first point, `step` apart)
    under the `tracks` (LineStrings), in place. `free`: the points that may move (all, if
    None); `skip`: a geometry the tracks aren't on the ground in; `ground`: the points
    a track's height is read from (the plain ground's, not a terrace's). Returns (points moved,
    their mean move, metres of track graded, metres left alone as off the line)."""
    lines = []
    if tracks:
        merged = shapely.line_merge(unary_union(list(tracks)))
        lines = [g for g in shapely.get_parts(merged) if g.geom_type == "LineString" and g.length >= SHORT]
    if not lines:
        return 0, 0.0, 0.0, 0.0
    if skip is not None and not skip.is_empty:
        shapely.prepare(skip)
    total = np.zeros(grid.shape, dtype=np.float64)
    weight = np.zeros(grid.shape, dtype=np.float64)
    most = np.zeros(grid.shape, dtype=np.float32)
    reach = HALF + SHOULDER
    span = int(np.ceil(reach / step)) + 1
    graded = left = 0.0
    bands = []
    for line in lines:
        s = np.linspace(0.0, line.length, int(round(line.length / SPACING)) + 1)
        p = shapely.get_coordinates(shapely.line_interpolate_point(line, s))
        h = _bilinear(grid, (p[:, 0] - x0) / step, (p[:, 1] - y0) / step, ground)
        on = np.isfinite(h)
        if skip is not None and not skip.is_empty:
            on &= ~shapely.contains_xy(skip, p[:, 0], p[:, 1])
        if on.sum() < SHORT:
            continue
        z = profile(h, on)
        if not np.isfinite(z).all():
            continue
        # The track's own ground: within LIMIT of the line.
        ours = on & (np.abs(h - z) <= LIMIT)
        graded += float(ours.sum()) * SPACING
        left += float((on & ~ours).sum()) * SPACING
        if not ours.any():
            continue
        tree = cKDTree(p)
        ia = max(0, int(np.floor((p[:, 0].min() - reach - x0) / step)))
        ib = min(grid.shape[1] - 1, int(np.ceil((p[:, 0].max() + reach - x0) / step)))
        ja = max(0, int(np.floor((p[:, 1].min() - reach - y0) / step)))
        jb = min(grid.shape[0] - 1, int(np.ceil((p[:, 1].max() + reach - y0) / step)))
        if ia > ib or ja > jb:
            continue
        # Only the lattice points near the line (a long line's box is mostly far from it).
        near = np.zeros((jb - ja + 1, ib - ia + 1), dtype=bool)
        ci = np.clip(np.round((p[:, 0] - x0) / step).astype(int) - ia, 0, ib - ia)
        cj = np.clip(np.round((p[:, 1] - y0) / step).astype(int) - ja, 0, jb - ja)
        near[cj, ci] = True
        near = ndimage.binary_dilation(near, iterations=span)
        gj, gi = np.nonzero(near)
        gj, gi = gj + ja, gi + ia
        xy = np.column_stack([x0 + gi * step, y0 + gj * step])
        dist, k = tree.query(xy, distance_upper_bound=reach)
        ok = np.isfinite(dist)
        gj, gi, dist, k = gj[ok], gi[ok], dist[ok], k[ok]
        # Beside the track, not past its end (a tunnel's face, a buffer stop's bank), and
        # beside a stretch that is on this ground.
        ok = ours[k] & ((k > 0) & (k < len(s) - 1) | (dist < 0.5))
        gj, gi, dist, k = gj[ok], gi[ok], dist[ok], k[ok]
        bands.append((gj, gi, dist, z[k], False))
        # The corners of every cell the track runs through are the formation's, however
        # far from the line (up to a cell's diagonal): the track's height is read between
        # them. A cutting one lattice column wide had its side's slope as two of them.
        fa, fb = (p[ours, 0] - x0) / step, (p[ours, 1] - y0) / step
        ca, cb = np.floor(fa).astype(int), np.floor(fb).astype(int)
        inside = (ca >= 0) & (cb >= 0) & (ca < grid.shape[1] - 1) & (cb < grid.shape[0] - 1)
        zs, fa, fb, ca, cb = z[ours][inside], fa[inside], fb[inside], ca[inside], cb[inside]
        for da in (0, 1):
            for db in (0, 1):
                bands.append((cb + db, ca + da, np.hypot(ca + da - fa, cb + db - fb) * step, zs, True))
    # Each point's nearest track says which formation it is on: a track beside it at
    # another height (a ramp up beside the main line, 3 m over it north of Libeň) is
    # another formation, and its line isn't mixed into this one.
    nearest = np.full(grid.shape, np.inf)
    own = np.full(grid.shape, np.nan)
    forced = np.zeros(grid.shape, dtype=bool)
    for gj, gi, dist, zk, _ in bands:
        # (One at a time: a point comes up many times in a band.)
        order = np.argsort(-dist)
        gj, gi, dist, zk = gj[order], gi[order], dist[order], zk[order]
        closer = dist < nearest[gj, gi]
        nearest[gj[closer], gi[closer]] = dist[closer]
        own[gj[closer], gi[closer]] = zk[closer]
    for gj, gi, dist, zk, corner in bands:
        same = np.abs(zk - own[gj, gi]) <= BESIDE
        gj, gi, dist, zk = gj[same], gi[same], dist[same], zk[same]
        if corner:
            forced[gj, gi] = True
        w = np.ones(len(dist)) if corner else np.clip((reach - dist) / SHOULDER, 0.0, 1.0)
        np.add.at(total, (gj, gi), w * zk)
        np.add.at(weight, (gj, gi), w)
        np.maximum.at(most, (gj, gi), w.astype(np.float32))
    move = weight > 0
    if free is not None:
        move &= free
    move &= np.isfinite(grid)
    if not move.any():
        return 0, 0.0, graded, left
    target = total[move] / weight[move]
    was = grid[move].astype(np.float64)
    # (A point of the shoulder the line is further than LIMIT from is a cutting's side or
    # a bank's foot. Within HALF it's the formation whatever it has: the terrain model's
    # slope down a cutting's side reaches under the track, and the track in front of
    # Libeň's north mouth rode 1 m up it.)
    mine = (np.abs(target - was) <= LIMIT) | (nearest[move] <= HALF) | forced[move]
    now = np.where(mine, was + (target - was) * most[move], was)
    grid[move] = now.astype(grid.dtype)
    moved = np.abs(now - was) > 0.02
    return int(moved.sum()), float(np.abs(now - was)[moved].mean()) if moved.any() else 0.0, graded, left


def grade(tiles, N, step, gx0, gy0, tracks, labels=None, skip=(), streets=(), fixed=()):
    """grade_grid over the build's tiles (ipr_terrain's: (i, j) → an (N + 1)² lattice,
    neighbours sharing their edge points), written back. `labels`: dtm_heights' per tile
    (0: plain ground, the only points that move); `skip`: geometries the tracks aren't on
    the ground in (the bridges, the tunnels); `streets`: (line, half width) of the car
    streets, whose points stay. Returns a summary for the build's log."""
    if not tiles or not tracks:
        return {"points": 0}
    i0, j0 = min(k[0] for k in tiles) * N, min(k[1] for k in tiles) * N
    i1, j1 = max(k[0] for k in tiles) * N + N, max(k[1] for k in tiles) * N + N
    grid = np.full((j1 - j0 + 1, i1 - i0 + 1), np.nan, dtype=np.float32)
    free = np.ones(grid.shape, dtype=bool)
    plain = np.ones(grid.shape, dtype=bool)
    for (i, j), arr in tiles.items():
        rows, cols = slice(j * N - j0, j * N - j0 + N + 1), slice(i * N - i0, i * N - i0 + N + 1)
        grid[rows, cols] = arr
        lab = (labels or {}).get((i, j))
        if lab is not None:
            free[rows, cols] &= np.asarray(lab) == 0
            plain[rows, cols] &= np.asarray(lab) == 0
    x0, y0 = gx0 + i0 * step, gy0 + j0 * step
    for line, half in streets:
        if half <= 0:
            continue
        bx0, by0, bx1, by1 = line.bounds
        ia, ib = max(0, int(np.floor((bx0 - half - x0) / step))), min(grid.shape[1] - 1, int(np.ceil((bx1 + half - x0) / step)))
        ja, jb = max(0, int(np.floor((by0 - half - y0) / step))), min(grid.shape[0] - 1, int(np.ceil((by1 + half - y0) / step)))
        if ia > ib or ja > jb:
            continue
        gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
        pts = shapely.points(x0 + gi * step, y0 + gj * step)
        free[ja:jb + 1, ia:ib + 1] &= shapely.distance(line, pts) > half
    # (`fixed`: geometries whose points stay: the ground over a tunnel's bore.)
    for g in fixed:
        bx0, by0, bx1, by1 = g.bounds
        ia, ib = max(0, int(np.floor((bx0 - x0) / step))), min(grid.shape[1] - 1, int(np.ceil((bx1 - x0) / step)))
        ja, jb = max(0, int(np.floor((by0 - y0) / step))), min(grid.shape[0] - 1, int(np.ceil((by1 - y0) / step)))
        if ia > ib or ja > jb:
            continue
        gi, gj = np.meshgrid(np.arange(ia, ib + 1), np.arange(ja, jb + 1))
        free[ja:jb + 1, ia:ib + 1] &= ~shapely.contains_xy(g, x0 + gi * step, y0 + gj * step)
    skip = [g for g in skip if g is not None and not g.is_empty]
    points, mean, graded, left = grade_grid(grid, x0, y0, step, tracks, free, unary_union(skip) if skip else None, plain)
    if points:
        for (i, j), arr in tiles.items():
            arr[:] = grid[j * N - j0:j * N - j0 + N + 1, i * N - i0:i * N - i0 + N + 1]
    return {"points": points, "mean_move": round(mean, 3), "graded_m": round(graded), "off_the_line_m": round(left)}


def formation(tiles, N, step, gx0, gy0, tracks, labels, rail_bridges=(), outlines=(), rail_ways=(), streets=()):
    """grade for the build (ipr_terrain, the terrain-steps skill's window.py): off the
    railway's bridges (`rail_bridges`: their ways' lines), the map's bridge outlines and
    the railway's tunnels (`rail_ways`)."""
    import rail_tunnels
    skip = [b.buffer(rail_tunnels.ON_DECK) for b in rail_bridges if not b.is_empty] + list(outlines)
    # A track along a tunnel's way is in it (the tracks are cut at OSM's portal, and a
    # tunnel carried out to its cutting's floor has them over it for those metres, on the
    # hill); the open track beside Libeň's longer bore, 4.5 m from its middle, isn't.
    skip += [shapely.LineString(w["pts"]).buffer(rail_tunnels.ON_DECK) for w in rail_ways if len(w["pts"]) > 1]
    bores = [shapely.LineString(w["pts"]).buffer(w["w"] / 2) for w in rail_ways if len(w["pts"]) > 1]
    return grade(tiles, N, step, gx0, gy0, tracks, labels, skip, streets, bores)
