"""Tram ribbons (a prototype, `tin_tiles.py --tram-ribbons`): a tram track on the ground
gets its bed from a smooth profile fitted along the track itself, instead of from whatever
the ground rules make of the place it runs through.

Each track the map has on the ground (its rails less the stretches on decks, `deckRails`)
is sampled every STATION m along its line in the 2023 LiDAR, and a profile is fitted to
those readings: robustly (a reading more than HUBER m off the profile counts for less the
further off it is, so a pole's foot or a scan hole doesn't pull it) and smoothly (BEND
penalises the profile's curvature, a pit or a crest; a steady climb costs nothing). Then on
the tile's surface the bed, HALF m either side of the line, is the profile's, fading back
to the surface over FADE m further out; not on a car street's carriageway (the road model
has it, and the tracks in it), on water, or across a wall beside the track. A step line
the bed crosses (a wall across the track, which a tram can't climb) is levelled to the bed.

At Nádraží Hostivař the trams pass under Průmyslová's bridge on flat ground (the LiDAR,
242.6 m), and the ground rules kept the ground the lattice has there, pulled up 2.5-5 m
towards the deck: a bump in the track bed between walls."""
from __future__ import annotations

import numpy as np
import shapely
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.spatial import cKDTree
from shapely.geometry import LineString, box
from shapely.ops import unary_union

STATION = 1.0     # m between the profile's stations
BEND = 50.0       # weight of the profile's curvature (second differences at STATION m)
HUBER = 0.15      # m: a reading further off the profile than this counts for less
ROUNDS = 6        # of reweighting
HALF = 1.4        # m either side of a track's line that is its bed
FADE = 1.0        # m further out over which the bed fades back to the surface
DECK_CLEAR = 0.6  # m round a track's stretch on a deck that is not its ground ribbon
REACH = 80.0      # m round the tile that a track is fitted over (neighbours fit alike at their seam)
LEAST = 4.0       # m: shorter pieces on the ground are left as they are
CORRIDOR = 8.0    # m round a bed, short of any wall, where the ground the LiDAR has at the bed's height is taken
BED_AGREE = (0.5, 1.0)  # m between the LiDAR and the bed: wholly the LiDAR's up to the first, none from the second


def ground_tracks(tile_of, i, j):
    """The tram tracks on the ground round tile (i, j): LineStrings, merged across tiles."""
    rails, decks, tile = [], [], tile_of(f"{i}_{j}")
    if not tile:
        return []
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            t = tile_of(f"{i + a}_{j + b}")
            if not t:
                continue
            rails += [LineString(r["pts"]) for r in t.get("rails") or [] if r.get("kind") == "tram" and len(r["pts"]) > 1]
            decks += [LineString(r["pts"]) for r in t.get("deckRails") or [] if len(r["pts"]) > 1]
    if not rails:
        return []
    merged = shapely.line_merge(unary_union(rails))
    if decks:
        merged = merged.difference(unary_union(decks).buffer(DECK_CLEAR, cap_style="flat"))
    near = box(*tile["box"]).buffer(REACH)
    out = []
    for g in shapely.get_parts(merged):
        g = g.intersection(near)
        for p in shapely.get_parts(shapely.line_merge(g) if g.geom_type == "MultiLineString" else g):
            if p.geom_type == "LineString" and p.length >= LEAST:
                out.append(p)
    return out


def fit(z):
    """A smooth profile through readings z (NaN: none) at STATION m apart."""
    n = len(z)
    have = np.isfinite(z)
    if have.sum() < 3:
        return None
    zz = np.where(have, z, 0.0)
    if n < 3:
        return np.full(n, np.nanmedian(z))
    D = sp.diags([np.ones(n - 2), -2 * np.ones(n - 2), np.ones(n - 2)], [0, 1, 2], shape=(n - 2, n))
    P = BEND * (D.T @ D)
    w = have.astype(float)
    h = np.interp(np.arange(n), np.nonzero(have)[0], z[have])
    for _ in range(ROUNDS):
        A = sp.diags(w) + P + sp.eye(n) * 1e-9
        h = spla.spsolve(A.tocsc(), w * zz)
        r = np.abs(h - zz)
        w = np.where(have, np.where(r <= HUBER, 1.0, HUBER / np.maximum(r, 1e-9)), 0.0)
    return h


def ribbons(tile_of, i, j, scan_at):
    """[(stations (n, 2), heights (n,))] for the tram tracks on the ground round tile (i, j)."""
    out = []
    for line in ground_tracks(tile_of, i, j):
        s = np.linspace(0, line.length, max(2, int(round(line.length / STATION)) + 1))
        pts = np.array([line.interpolate(v).coords[0] for v in s])
        z = np.asarray(scan_at(pts[:, 0], pts[:, 1]), float)
        h = fit(z)
        if h is not None:
            out.append((pts, h))
    return out


FOOT = 0.6  # m out from a wall's line that its foot's height is read
CROSS = 0.7  # |cos| between a step's line and the track under which the step crosses the track


def tangents(xy):
    """Unit directions of a run of points, each from its neighbours (an outline's points
    run on in the arrays; where one outline ends and the next begins it is a guess)."""
    d = np.zeros_like(xy)
    if len(xy) > 1:
        d[1:-1] = xy[2:] - xy[:-2]
        d[0], d[-1] = xy[1] - xy[0], xy[-1] - xy[-2]
    return d / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]


def crossing(xy, tree, tan, reach):
    """Which of the points `xy` (a step's line) lie within `reach` of a track and cross it
    rather than run beside it (a bulge's edge across the bed, not the cutting's wall)."""
    dt, qt = tree.query(xy, distance_upper_bound=reach)
    near = np.isfinite(dt)
    cos = np.abs((tangents(xy) * tan[np.where(near, qt, 0)]).sum(1))
    return near & (cos < CROSS)


def sides_to_ground(lines, before, new, X, Y):
    """The step lines with each side that moved between `before` and `new` (FOOT m out
    from the line) at the new ground's height there: the left of the line's run (as the
    city pass outlines it) its first height, the right its second."""
    from scipy.ndimage import map_coordinates
    lines = lines.copy()
    g, x0, y0 = X[0, 1] - X[0, 0], X[0, 0], Y[0, 0]
    xy = lines[:, :2]
    t = tangents(xy)
    n = np.c_[-t[:, 1], t[:, 0]]

    def at(grid, p):
        return map_coordinates(grid, [(p[:, 1] - y0) / g, (p[:, 0] - x0) / g], order=1, mode="nearest")
    for s_, col in ((1.0, 2), (-1.0, 3)):
        p = xy + s_ * FOOT * n
        b, a = at(before, p), at(new, p)
        moved = np.abs(a - b) > 0.1
        lines[moved, col] = a[moved]
    return lines


def apply(new, lines, X, Y, ribbons_, carriage=None, water=None, walls=None, lidar=None):
    """The beds on the surface `new` (on the grid X, Y) and the step lines across them;
    (new, lines, cells changed). With `lidar` (on the same grid), the corridor too: the
    ground round a bed, as far as CORRIDOR and short of the walls, takes the LiDAR where
    that lies at about the bed's height (under Průmyslová's bridge, beside the tracks,
    the ground rules kept the lattice's 2.5-5 m bulge towards the deck; an embankment's
    slopes, well off the bed's height, are left alone)."""
    if not ribbons_:
        return new, lines, 0
    # (Each line densified to a quarter metre, its height between stations interpolated.)
    pts, hs = [], []
    for p, h in ribbons_:
        seg = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        s = np.arange(0, seg[-1] + 1e-9, 0.25)
        pts.append(np.c_[np.interp(s, seg, p[:, 0]), np.interp(s, seg, p[:, 1])])
        hs.append(np.interp(s, seg, h))
    tan = np.concatenate([tangents(q) for q in pts])
    pts, hs = np.concatenate(pts), np.concatenate(hs)
    tree = cKDTree(pts)
    d, q = tree.query(np.c_[X.ravel(), Y.ravel()], distance_upper_bound=HALF + FADE)
    d, q = d.reshape(X.shape), q.reshape(X.shape)
    hz = hs[np.where(np.isfinite(d), q, 0)].reshape(X.shape)
    w = np.clip((HALF + FADE - d) / FADE, 0, 1)
    w = np.where(np.isfinite(d), w, 0.0)
    # The ground a bed reaches: within CORRIDOR of it, in sight of its track across no
    # wall beside the track (a step across it is the bulge the bed replaces), and not a
    # car street's carriageway or water. (A flood fill went round a wall's end, and the
    # survey's walls stand up to 2 m inside the floor the LiDAR has: the floor beyond one
    # is left as it was, so the wall stands where the survey has it.)
    dc, qc = tree.query(np.c_[X.ravel(), Y.ravel()], distance_upper_bound=CORRIDOR)
    dc, qc = dc.reshape(X.shape), qc.reshape(X.shape)
    hc = hs[np.where(np.isfinite(dc), qc, 0)]
    region = np.isfinite(dc)
    if walls is not None and len(walls) > 1 and region.any():
        wxy = walls[:, :2]
        beside = ~crossing(wxy, tree, tan, HALF + FADE)
        seg = beside[:-1] & beside[1:] & (np.hypot(*(wxy[1:] - wxy[:-1]).T) < 0.6)
        if seg.any():
            wall_lines = shapely.linestrings(np.stack([wxy[:-1][seg], wxy[1:][seg]], 1))
            wt = shapely.STRtree(wall_lines)
            r, c = np.nonzero(region)
            a = np.c_[X[r, c], Y[r, c]]
            sight = shapely.linestrings(np.stack([a, pts[qc[r, c]]], 1))
            hit = wt.query(sight, predicate="intersects")
            blocked = np.zeros(len(r), bool)
            blocked[np.unique(hit[0])] = True
            region[r[blocked], c[blocked]] = False
    for m in (carriage, water):
        if m is not None:
            region &= ~m
    w = np.where(region, w, 0.0)
    if carriage is not None:
        w = np.where(carriage, 0.0, w)
    if water is not None:
        w = np.where(water, 0.0, w)
    before = new
    new = new * (1 - w) + hz * w
    corridor = 0
    if lidar is not None:
        off = np.abs(np.nan_to_num(lidar, nan=1e9) - hc)
        wl = np.clip((BED_AGREE[1] - off) / (BED_AGREE[1] - BED_AGREE[0]), 0, 1) * region * (w < 1)
        new = np.where(wl > 0, new * (1 - wl) + np.nan_to_num(lidar) * wl, new)
        corridor = int((wl > 0).sum())
    # A step across a bed (the lattice's bulge against the floor) is gone: both its sides
    # the ground there now. Each side of any other step beside what moved takes the
    # ground FOOT m out on that side: a wall's foot comes down to the floor, its top stays.
    if len(lines):
        lines = sides_to_ground(lines, before, new, X, Y)
        across = crossing(lines[:, :2], tree, tan, HALF) & (np.abs(lines[:, 2] - lines[:, 3]) >= 0.3)
        if across.any():
            from scipy.ndimage import map_coordinates
            g, x0, y0 = X[0, 1] - X[0, 0], X[0, 0], Y[0, 0]
            z = map_coordinates(new, [(lines[across, 1] - y0) / g, (lines[across, 0] - x0) / g], order=1, mode="nearest")
            lines[across, 2] = z
            lines[across, 3] = z
    return new, lines, int((w > 0).sum()) + corridor
