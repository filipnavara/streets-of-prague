"""The road model (`tin_tiles.py --road-model`): car streets' carriageways solved as one
smooth surface fitted to what the scans say the road is, instead of the city pass held or
let go patch by patch (docs/road-model.md; the AI council's topics 5 and 6).

Per tile, over the tile and its margin, on a grid of CELL m:

1. Which cells are road: the car streets' carriageways on the ground, kerb to kerb
   (`tin_tiles.held_ground`'s "carriage"), and the paved ground within PAVEMENT m of them.
   Not on water, not within WALL_GAP m of a surveyed wall or a step in the map, and not
   where both the LiDAR and IPR's surface model rise by STEEP within a metre (a wall the
   survey hasn't): those split the road into sheets that are solved apart, so a smooth
   surface never runs across a real wall.
2. A first surface from the cells where the road is plainly seen: the bare-earth LiDAR
   and the surface model (DSM, the top surface, decks and cars and trees included) within
   SEEN m of each other. The smoothing carries it across everything else.
3. Each cell's measurement, decided against that surface (`associate`): the LiDAR if it
   lies within MATCH m of it; else the surface model if that does (a deck the map has as
   ground: the LiDAR is the ground under it, 5 m down at Sekaninova; or a road over an
   underpass, Sokolská); else none, and the cell is the surface's.
4. The surface fitted to those measurements, robustly and lopsided: a measurement above
   the surface (a parked car, a hedge) counts for less the further above it is, one below
   it less only past HOLE m. Bending is penalised by the thin-plate energy, which leaves
   planes alone (a street may climb and lean) and costs a pit, a crest or a twist.
   Where a bridge's way lands on the street (`landings`) the city pass holds it, so the
   street meets the deck.
5. The change is carried onto the ground beside the road, fading over CARRY m, so a road
   lifted onto its deck doesn't leave a cliff at its kerb.

Cells nobody saw and the scans don't agree on get no measurement and follow the surface:
a hole in the scan, under trees, is smoothed over from the road round it."""
from __future__ import annotations

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.ndimage import distance_transform_edt, label, maximum_filter, minimum_filter, zoom

CELL = 2          # samples of the 0.5 m target per cell: the solve's grid is 1 m
PAVEMENT = 5.0    # m past the carriageway that paved ground is solved with it
WALL_GAP = 1.0    # m round a wall's line kept out of the solve
STEEP = 1.0       # m within a metre in both scans: a wall the survey hasn't
SEEN = 0.25       # m: the LiDAR and the surface model this close, the road is plainly seen
MATCH = 0.6       # m: a measurement this close to the first surface is the road's
HOLE = 0.5        # m: a measurement this far under the surface starts to count for less
ABOVE = 0.12      # m: one above it does already from this (a car's roof is 1.5 m up)
PLATE = 40.0      # the bending's weight against a measurement's (per cell): about 2.5 m of smoothing
PRIOR = 0.002     # the city pass's weight where nothing was measured: only to keep the solve defined
LAND = 20.0       # a landing's weight on the city pass
CARRY = 4.0       # m over which the change fades on the ground beside the road
ITER = 4
SHEET = 100       # cells (m²): a piece of road cut off smaller than this keeps the rules' surface
DOWN = 2.0        # m: the most the road is lowered (more is a road under a roof: Vyšehrad's gates)
BIG = 2.0         # m: moves this large are listed in the stats, to look at


def _plate(mask):
    """The thin-plate operator over the cells in `mask`: rows of second differences along
    x, along y, and the cross term, each only where all its cells are in the mask. Returns
    (D, index) with index[r, c] the unknown's number, -1 outside."""
    ny, nx = mask.shape
    index = np.full(mask.shape, -1, np.int64)
    index[mask] = np.arange(mask.sum())
    rows, cols, vals = [], [], []
    n = 0

    def add(cells, weights):
        nonlocal n
        ok = np.ones(cells[0][0].shape, bool)
        for (r, c) in cells:
            ok &= mask[r, c]
        m = ok.sum()
        if not m:
            return
        for (r, c), w in zip(cells, weights):
            rows.append(np.arange(n, n + m))
            cols.append(index[r[ok], c[ok]])
            vals.append(np.full(m, w))
        n += m

    R, C = np.mgrid[0:ny, 0:nx]
    # Along x: (r, c-1), (r, c), (r, c+1).
    sel = (C > 0) & (C < nx - 1)
    r, c = R[sel], C[sel]
    add([(r, c - 1), (r, c), (r, c + 1)], [1, -2, 1])
    sel = (R > 0) & (R < ny - 1)
    r, c = R[sel], C[sel]
    add([(r - 1, c), (r, c), (r + 1, c)], [1, -2, 1])
    # The cross term, twice (the thin-plate energy has 2 z_xy²): a twist costs.
    sel = (R < ny - 1) & (C < nx - 1)
    r, c = R[sel], C[sel]
    add([(r, c), (r, c + 1), (r + 1, c), (r + 1, c + 1)], [np.sqrt(2), -np.sqrt(2), -np.sqrt(2), np.sqrt(2)])
    if not rows:
        return sp.csr_matrix((0, mask.sum())), index
    D = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, int(mask.sum())))
    return D, index


def _solve(D, obs, w, prior, wp):
    """Minimise Σ w (z - obs)² + wp (z - prior)² + PLATE |D z|²."""
    W = sp.diags(w + wp)
    A = (W + PLATE * (D.T @ D)).tocsc()
    b = w * np.nan_to_num(obs) + wp * prior
    return spla.spsolve(A, b)


def associate(first, lidar, dsm, under=None):
    """Each cell's measurement against the first surface: the LiDAR if it lies within
    MATCH of it, else the surface model if that does (not `under` one of the map's
    decks: there it sees the deck), else NaN. And which it was (0 none, 1 LiDAR,
    2 surface model)."""
    with np.errstate(invalid="ignore"):
        use_l = np.abs(lidar - first) <= MATCH
        use_d = ~use_l & (np.abs(dsm - first) <= MATCH)
    if under is not None:
        use_d &= ~under
    obs = np.where(use_l, lidar, np.where(use_d, dsm, np.nan))
    which = np.where(use_l, 1, np.where(use_d, 2, 0)).astype(np.uint8)
    return obs, which


def fit(road, lidar, dsm, city, land, cut, under=None):
    """The road's surface on one grid (all arrays the same shape, CELL apart):
    `road` the cells to solve, `lidar`/`dsm`/`city` the heights (NaN where none), `land`
    the cells held to the city pass, `cut` the cells kept out (walls), `under` the cells
    under one of the map's decks. Returns (z, which):
    z NaN off the road and where the rules' surface stays; which as `associate`'s, 3 for a
    landing, 4 where the rules' surface stays (a blind or small sheet)."""
    road = road & ~cut & np.isfinite(city)
    z = np.full(road.shape, np.nan)
    which = np.zeros(road.shape, np.uint8)
    if road.sum() < 8:
        return z, which
    sheets, n = label(road)
    D, index = _plate(road)
    m = int(road.sum())
    L, S, P = lidar[road], dsm[road], city[road]
    U = under[road] if under is not None else np.zeros(m, bool)
    with np.errstate(invalid="ignore"):
        seen = np.isfinite(L) & np.isfinite(S) & (np.abs(L - S) <= SEEN) & ~U
        # A landing holds the city pass only where a scan bears it out: a deck the bridge
        # pass left hanging 14 m over its street (the Mozartova ramps) mustn't pull the
        # street up to it, or lean it.
        hold = land[road] & ((np.abs(P - L) <= MATCH) | (np.abs(P - S) <= MATCH))
    # The first surface: the plainly seen road, the landings on the city pass.
    w = np.where(seen, 1.0, 0.0) + np.where(hold, LAND, 0.0)
    obs = np.where(hold, P, np.where(seen, L, 0.0))
    # A sheet with nothing seen keeps the city pass (nothing to say it's wrong), and so does
    # a small one: a gateway under Vyšehrad's walls, cut off by the wall's faces, has only
    # the wall's top seen in it (both scans), 14 m up.
    sid = sheets[road]
    seen_in = np.bincount(sid, weights=seen | hold, minlength=n + 1)
    size = np.bincount(sid, minlength=n + 1)
    blind = (seen_in[sid] < 3) | (size[sid] < SHEET)
    wp = np.where(blind, 1.0, PRIOR)
    first = _solve(D, obs, w, P, wp)
    meas, how = associate(first, L, S, U)
    have = np.isfinite(meas)
    zz = first
    for _ in range(ITER):
        r = np.where(have, meas - zz, 0.0)
        # Lopsided: above the surface (a car) counts for less from ABOVE, below from HOLE.
        scale = np.where(r > 0, ABOVE, HOLE)
        wr = np.where(have, 1.0 / (1.0 + (r / scale) ** 2), 0.0)
        w = wr + np.where(hold, LAND, 0.0)
        obs = np.where(hold, P, np.where(have, meas, 0.0))
        zz = _solve(D, obs, w, P, wp)
    z[road] = np.where(blind, np.nan, zz)
    which[road] = np.where(blind, 4, np.where(hold, 3, how))
    return z, which


def apply(street, h_p, sp_lidar, dsm_at, PX, PY, carriage, paved, water, walls_mask, land, g, under=None):
    """The road model over a padded tile (`tin_tiles.surface`): `street` the surface the
    rules made, `h_p` the city pass, `sp_lidar` the LiDAR, `dsm_at(xs, ys)` the surface
    model, all on the padded 0.5 m grid. Returns the new surface and a stats dict."""
    road = carriage & ~water
    if not road.any():
        return street, dict(road_cells=0)
    reach = int(round(PAVEMENT / g))
    near_road = distance_transform_edt(~road) * g <= PAVEMENT if reach else road
    solve = (road | (paved & near_road)) & ~water
    s = (slice(0, None, CELL), slice(0, None, CELL))
    cx, cy = PX[s], PY[s]
    lidar = sp_lidar[s]
    dsm = np.asarray(dsm_at(cx.ravel(), cy.ravel()), float).reshape(cx.shape)
    city = h_p[s]
    # Both scans rising by STEEP within a metre: a wall. (On the 1 m grid, 3 × 3 cells.)
    def rise(a):
        ok = np.isfinite(a)
        return maximum_filter(np.where(ok, a, -np.inf), size=3) - minimum_filter(np.where(ok, a, np.inf), size=3)
    with np.errstate(invalid="ignore"):
        faces = (rise(lidar) > STEEP) & (rise(dsm) > STEEP)
    cut = walls_mask[s] | faces
    z, which = fit(solve[s], lidar, dsm, city, land[s], cut, None if under is None else under[s])
    have = np.isfinite(z)
    kept = which == 4
    if not have.any():
        return street, dict(road_cells=0, kept=int(kept.sum()))
    # Back to the 0.5 m grid: the change from the rules' surface (none where it stays),
    # spread a cell past the solved cells (so the upsampling has values at the road's
    # edge) and interpolated.
    delta = np.where(have, z - street[s], np.where(kept, 0.0, np.nan))
    # Lowered by more than DOWN, the road is under something the scans see as its top and
    # the map has no room for (the passage through Vyšehrad's walls, 14 m down): only DOWN.
    with np.errstate(invalid="ignore"):
        deep = delta < -DOWN
    delta = np.where(deep, -DOWN, delta)
    have = have | kept
    idx = distance_transform_edt(~have, return_distances=False, return_indices=True)
    filled = delta[idx[0], idx[1]]
    up = zoom(filled, CELL, order=1, grid_mode=False)[: street.shape[0], : street.shape[1]]
    if up.shape != street.shape:
        pad = [(0, street.shape[0] - up.shape[0]), (0, street.shape[1] - up.shape[1])]
        up = np.pad(up, pad, mode="edge")
    solved_fine = zoom(have.astype(float), CELL, order=0)[: street.shape[0], : street.shape[1]] > 0.5
    if solved_fine.shape != street.shape:
        solved_fine = np.pad(solved_fine, [(0, street.shape[0] - solved_fine.shape[0]), (0, street.shape[1] - solved_fine.shape[1])])
    inside = solved_fine & solve
    # Beside the road: the nearest solved change, fading over CARRY m.
    d, (iy, ix) = distance_transform_edt(~inside, return_indices=True)
    d = d * g
    carry = up[iy, ix] * np.clip(1 - d / CARRY, 0, 1)
    change = np.where(inside, up, np.where(water | walls_mask, 0.0, carry))
    out = street + np.nan_to_num(change)
    stats = dict(road_cells=int(have.sum()), from_lidar=int((which == 1).sum()), from_dsm=int((which == 2).sum()),
                 unmeasured=int(((which == 0) & have).sum()), landings=int((which == 3).sum()), kept=int(kept.sum()), deep=int(deep.sum()),
                 moved=float(np.nanmedian(np.abs(delta[have]))), moved_max=float(np.nanmax(np.abs(delta[have]))))
    # Where it moved by more than BIG (local x, y, the largest change, cells), to look at.
    big, nb = label(have & (np.abs(np.nan_to_num(delta)) > BIG), structure=np.ones((3, 3)))
    stats["big"] = []
    for b in range(1, nb + 1):
        m = big == b
        at = np.argmax(np.where(m, np.abs(np.nan_to_num(delta)), -1))
        stats["big"].append([round(float(cx.flat[at]), 1), round(float(cy.flat[at]), 1), round(float(delta.flat[at]), 2), int(m.sum())])
    return out, stats
