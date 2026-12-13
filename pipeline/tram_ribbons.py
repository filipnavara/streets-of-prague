"""Tram ribbons (a prototype, `tin_tiles.py --tram-ribbons`): a tram track on the ground
gets its bed from a smooth profile fitted along the track itself, instead of from whatever
the ground rules make of the place it runs through.

Each track the map has on the ground (its rails less the stretches on decks, `deckRails`,
and APPROACH m round them: the map draws bridges short, and the LiDAR there is the ground
under the deck's end) is sampled every STATION m along its line in the 2023 LiDAR, and a
profile is fitted to those readings: robustly (a reading more than HUBER m off the profile
counts for less the further off it is, so a pole's foot or a scan hole doesn't pull it)
and smoothly (BEND penalises the profile's curvature, a pit or a crest; a steady climb
costs nothing).

On the tile's surface the bed, HALF m either side of the line, takes the profile; round
it, as far as CORRIDOR m, the ground takes the LiDAR where that lies at about the bed's
height. That change ramps back to the ground round it at SLOPE at most (`ramped`): to the
ground just past the corridor, a car street's carriageway (the road model's, and the
tracks in it), water, and the ground out of the track's sight behind a wall. It stops at a
wall beside the track (a step line with a face in the LiDAR near it), whose foot comes
down to the new floor and whose top stays. A step line across the track, or with no face
in the LiDAR (the lattice's outline of its own bulge), is levelled to the new ground.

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
# m round a track's own deck over a footway's cutting (structures.cuttings) that gets no
# ribbon: that deck is drawn from where the ground is back at the track's height, which
# is the LiDAR's there, so the bed runs on up to it.
CUT_CLEAR = 0.5
APPROACH = 30.0   # m round a track's stretch on a deck that gets no ribbon: the map draws bridges short, and the LiDAR there is the ground under the deck's end
REACH = 80.0      # m round the tile that a track is fitted over (neighbours fit alike at their seam)
LEAST = 4.0       # m: shorter pieces on the ground are left as they are
CORRIDOR = 5.0    # m round a bed, short of any wall, where the ground the LiDAR has at the bed's height is taken
RIM = 1.0         # m past it, in sight of the track: ground the corridor ramps back to
ABOVE = 1.5       # m: a carriageway this far off the bed, over ground the LiDAR has at the bed's height, is no street the track is in
BARRIER = 0.5     # m round a wall's line: its own cells, which the change doesn't ramp across
SLOPE = 0.5       # m a metre: the steepest the corridor's change may be between neighbours
BED_AGREE = (0.5, 1.0)  # m between the LiDAR and the bed: wholly the LiDAR's up to the first, none from the second


def ground_tracks(tile_of, i, j):
    """The tram tracks on the ground round tile (i, j): LineStrings, merged across tiles."""
    rails, decks, cuts, tile = [], [], [], tile_of(f"{i}_{j}")
    if not tile:
        return []
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            t = tile_of(f"{i + a}_{j + b}")
            if not t:
                continue
            rails += [LineString(r["pts"]) for r in t.get("rails") or [] if r.get("kind") == "tram" and len(r["pts"]) > 1]
            decks += [LineString(r["pts"]) for r in t.get("deckRails") or [] if len(r["pts"]) > 1 and not r.get("cut")]
            cuts += [LineString(r["pts"]) for r in t.get("deckRails") or [] if len(r["pts"]) > 1 and r.get("cut")]
    if not rails:
        return []
    merged = shapely.line_merge(unary_union(rails))
    if decks:
        merged = merged.difference(unary_union(decks).buffer(APPROACH))
    if cuts:
        merged = merged.difference(unary_union(cuts).buffer(CUT_CLEAR))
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


FACE_OUT = (1.0, 2.0, 3.0)  # m either side of a wall's line where the LiDAR is read for its face


def faced(pts, step, lidar, X, Y):
    """Which of a step's points have a face in the LiDAR within FACE_OUT m of their line
    (half the step, at least): a wall. The rest are the lattice's outlines (the bulge
    under Průmyslová's bridge is ringed by 6 m "walls" on a floor the LiDAR has flat),
    which a bed doesn't stop at. Without the LiDAR, all."""
    if lidar is None or not len(pts):
        return np.ones(len(pts), bool)
    from scipy.ndimage import map_coordinates
    g, x0, y0 = X[0, 1] - X[0, 0], X[0, 0], Y[0, 0]
    t = tangents(pts)
    n = np.c_[-t[:, 1], t[:, 0]]
    lid = np.nan_to_num(lidar, nan=np.nanmedian(lidar) if np.isfinite(lidar).any() else 0.0)

    def at(q):
        return map_coordinates(lid, [(q[:, 1] - y0) / g, (q[:, 0] - x0) / g], order=1, mode="nearest")
    face = np.zeros(len(pts))
    for a in FACE_OUT:
        face = np.maximum(face, np.abs(at(pts + a * n) - at(pts - a * n)))
    return face >= np.maximum(0.5 * step, 0.3)


def ramped(want, bed, region, held, g, before=None, lidar=None):
    """The change each cell takes: `want` on the bed, nothing on `held`, and between them
    as near `want` as SLOPE allows (no step between neighbours steeper than that), so the
    corridor meets the ground round it in a bank rather than a cliff (at Mezi Vodami it
    lifted half a grass strip 7 m, to the embankment's height, beside the pavement).
    Against held ground a cell may also keep the step the surface `before` had there:
    under Průmyslová the floor beside a wall's top the survey has no line for rose in a
    bank of shards towards it. Two cells that both take the LiDAR keep its shape between
    them, in heights: a bump of the lattice's 1.3 m on the floor between two beds stayed
    when its change had to match theirs, none. Walls beside the track are neither: the
    change stops at them, and the wall's line keeps the step. (change, cells where bed
    and held ground are too near for SLOPE.)"""
    f = np.where(bed | region, want, 0.0)
    free = region & ~bed
    through = region | held
    steps = [(a, b, g * np.hypot(a, b)) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]

    def shifted(x, a, b, fill):
        p = np.pad(x, 1, constant_values=fill)
        return p[1 + a:p.shape[0] - 1 + a, 1 + b:p.shape[1] - 1 + b]
    # (By a held neighbour, in heights: the change that keeps within `allow` of it.)
    by_held = []
    for a, b, dist in steps:
        hn = shifted(held, a, b, False)
        d_b = shifted(before, a, b, np.nan) - before if before is not None else np.zeros(f.shape)
        d_b = np.where(hn, np.nan_to_num(d_b), 0.0)
        allow = np.maximum(SLOPE * dist, np.abs(d_b))
        by_held.append((hn, d_b - allow, d_b + allow))
    # (Two cells on the LiDAR: in heights, as steep as it is between them.)
    on = (bed | region) & (np.abs(before + want - lidar) < 0.3) if before is not None and lidar is not None else np.zeros(f.shape, bool)
    on &= np.isfinite(lidar) if lidar is not None else False
    by_scan = []
    for a, b, dist in steps:
        both = on & shifted(on, a, b, False)
        d_b = np.where(both, shifted(before, a, b, 0.0) - before, 0.0) if before is not None else np.zeros(f.shape)
        allow = np.where(both, np.maximum(SLOPE * dist, np.abs(np.nan_to_num(shifted(lidar, a, b, np.nan) - lidar))), 0.0) if lidar is not None else np.zeros(f.shape)
        by_scan.append((both, d_b, allow))
    n = int(2 * (CORRIDOR + RIM) / g) + 4
    lo = hi = None
    for _ in range(n):
        p = np.pad(np.where(through, f, np.nan), 1, constant_values=np.nan)
        hi = np.full(f.shape, np.inf)
        lo = np.full(f.shape, -np.inf)
        for (a, b, dist), (hn, lo_h, hi_h), (both, d_b, allow) in zip(steps, by_held, by_scan):
            nb = p[1 + a:p.shape[0] - 1 + a, 1 + b:p.shape[1] - 1 + b]
            ok = np.isfinite(nb) & ~hn
            up = np.where(both, nb + d_b + allow, nb + SLOPE * dist)
            down = np.where(both, nb + d_b - allow, nb - SLOPE * dist)
            hi = np.where(ok, np.minimum(hi, up), np.where(hn, np.minimum(hi, hi_h), hi))
            lo = np.where(ok, np.maximum(lo, down), np.where(hn, np.maximum(lo, lo_h), lo))
        with np.errstate(invalid="ignore"):
            clipped = np.where(lo <= hi, np.clip(f, lo, hi), 0.5 * (lo + hi))
        f2 = np.where(free, clipped, f)
        if np.allclose(f2, f, atol=1e-4):
            f = f2
            break
        f = f2
    torn = int((free & (lo > hi + 1e-6)).sum()) if lo is not None else 0
    # No cell goes past its own `want` or the other way: smoothing the change sank a cell
    # already on the floor 4 m under it, beside cells coming 6 m down off the lattice's
    # bulge (Hostivař, under Průmyslová); its height belongs to the ground, not the change.
    f = np.clip(f, np.minimum(want, 0.0), np.maximum(want, 0.0))
    return np.where(through, f, 0.0) * (bed | region), torn


def apply(new, lines, X, Y, ribbons_, carriage=None, water=None, walls=None, lidar=None, half=HALF, fade=FADE, corridor=CORRIDOR):
    """The beds on the surface `new` (on the grid X, Y) and the step lines across them;
    (new, lines, cells changed). With `lidar` (on the same grid), the corridor too: the
    ground round a bed, as far as CORRIDOR and short of the walls, takes the LiDAR where
    that lies at about the bed's height (under Průmyslová's bridge, beside the tracks,
    the ground rules kept the lattice's 2.5-5 m bulge towards the deck; an embankment's
    slopes, well off the bed's height, are left alone). `half`, `fade`, `corridor`: HALF,
    FADE and CORRIDOR for another kind of track (rail_ribbons.py)."""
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
    d, q = tree.query(np.c_[X.ravel(), Y.ravel()], distance_upper_bound=half + fade)
    d, q = d.reshape(X.shape), q.reshape(X.shape)
    hz = hs[np.where(np.isfinite(d), q, 0)].reshape(X.shape)
    w = np.clip((half + fade - d) / fade, 0, 1)
    w = np.where(np.isfinite(d), w, 0.0)
    # The ground a bed reaches (`region`): within CORRIDOR of it, in sight of its track
    # across no wall beside the track (a step across it is the bulge the bed replaces),
    # and not a car street's carriageway or water. (A flood fill went round a wall's end,
    # and the survey's walls stand up to 2 m inside the floor the LiDAR has: the floor
    # beyond one is left as it was, so the wall stands where the survey has it.) Just
    # past it, RIM m, in sight: ground that stays as it is.
    dc, qc = tree.query(np.c_[X.ravel(), Y.ravel()], distance_upper_bound=corridor + RIM)
    dc, qc = dc.reshape(X.shape), qc.reshape(X.shape)
    hc = hs[np.where(np.isfinite(dc), qc, 0)]
    reach = np.isfinite(dc)
    seen = reach.copy()
    barrier = np.zeros(X.shape, bool)
    if walls is not None and len(walls) > 1 and seen.any():
        wxy = walls[:, :2]
        beside = ~crossing(wxy, tree, tan, half + fade) & faced(wxy, np.abs(walls[:, 2] - walls[:, 3]), lidar, X, Y)
        seg = beside[:-1] & beside[1:] & (np.hypot(*(wxy[1:] - wxy[:-1]).T) < 0.6)
        if seg.any():
            wall_lines = shapely.linestrings(np.stack([wxy[:-1][seg], wxy[1:][seg]], 1))
            wt = shapely.STRtree(wall_lines)
            r, c = np.nonzero(seen)
            a = np.c_[X[r, c], Y[r, c]]
            sight = shapely.linestrings(np.stack([a, pts[qc[r, c]]], 1))
            hit = wt.query(sight, predicate="intersects")
            blocked = np.zeros(len(r), bool)
            blocked[np.unique(hit[0])] = True
            seen[r[blocked], c[blocked]] = False
            # (The walls' own cells: the change neither crosses nor ramps over them.)
            wb = wxy[beside]
            db = cKDTree(wb).query(np.c_[X.ravel(), Y.ravel()], distance_upper_bound=BARRIER)[0].reshape(X.shape)
            barrier = np.isfinite(db)
    before = new
    # What each cell would take: the bed's profile, fading to the LiDAR where that lies
    # at about the bed's height, or else to the surface as it is.
    wl = np.zeros(X.shape)
    if lidar is not None:
        off = np.abs(np.nan_to_num(lidar, nan=1e9) - hc)
        wl = np.clip((BED_AGREE[1] - off) / (BED_AGREE[1] - BED_AGREE[0]), 0, 1)
        # A carriageway the surface has far over the bed where the LiDAR has the ground at
        # the bed's height is a street on its way up to a deck, over the track (Průmyslová
        # over the trams at Nádraží Hostivař, its bridge drawn short in the map), not one
        # the track runs in.
        if carriage is not None:
            carriage = carriage & ~((wl > 0.5) & (np.abs(before - hc) > ABOVE))
    # Held (no change, and the corridor's change ramps back to them): just past its
    # reach, and out of sight of the track behind a wall (where a wall ends, the ground
    # out of its sight meets the ground in sight in a bank, not along a sight line).
    held = reach & ((dc > corridor) | ~seen) & ~barrier
    region = seen & ~held & ~barrier
    for m in (carriage, water):
        if m is not None:
            region &= ~m
            held |= m
    want = w * (hz - before) + (1 - w) * wl * (np.nan_to_num(lidar) - before if lidar is not None else 0.0)
    want = np.where(region, want, 0.0)
    bed = region & (d <= half)
    change, torn = ramped(want, bed, region, held, X[0, 1] - X[0, 0], before, lidar)
    if barrier.any():
        # A wall's own cells take the height of the nearest ground on their side (the
        # floor's at its foot, none at its top), so neither side keeps a strip of the old.
        from scipy.ndimage import distance_transform_edt
        _, (ri, ci) = distance_transform_edt(~(region | held), return_indices=True)
        # (Its height, not its change: a wall's cell had the wall's face, between the two.)
        near = barrier & reach
        change = np.where(near, (before + change)[ri, ci] - before, change)
    new = before + change
    changed = int((np.abs(change) > 0.05).sum())
    # A step across a bed (the lattice's bulge against the floor) is gone: both its sides
    # the ground there now. Each side of any other step beside what moved takes the
    # ground FOOT m out on that side: a wall's foot comes down to the floor, its top stays.
    if len(lines):
        lines = sides_to_ground(lines, before, new, X, Y)
        step = np.abs(lines[:, 2] - lines[:, 3])
        across = (crossing(lines[:, :2], tree, tan, half) | ~faced(lines[:, :2], step, lidar, X, Y)) & (step >= 0.3)
        # (Only where the corridor reaches: elsewhere the lattice's outline is the ground's own.)
        g_, x0_, y0_ = X[0, 1] - X[0, 0], X[0, 0], Y[0, 0]
        cc = np.clip(np.round((lines[:, 0] - x0_) / g_).astype(int), 0, X.shape[1] - 1)
        rr = np.clip(np.round((lines[:, 1] - y0_) / g_).astype(int), 0, X.shape[0] - 1)
        across &= (region | bed)[rr, cc] | (np.abs(change[rr, cc]) > 0.05)
        if across.any():
            from scipy.ndimage import map_coordinates
            g, x0, y0 = X[0, 1] - X[0, 0], X[0, 0], Y[0, 0]
            z = map_coordinates(new, [(lines[across, 1] - y0) / g, (lines[across, 0] - x0) / g], order=1, mode="nearest")
            lines[across, 2] = z
            lines[across, 3] = z
    return new, lines, changed
