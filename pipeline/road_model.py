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

Then, on the ground as the tile pass builds it (`accept`, from `tin_tiles.surface`): each
patch of change is kept only if no car street rides worse for it: at any place on its line
worse by more than WORSE of a limit in any of the road check's measures, charged to every
patch that measure reads there. Checked again after each round of putting patches back,
until no street is worse; and a patch that moves the ground at a car street's deck end
is put back (the deck's end stays where the tile pass pinned it). Each tile decides over
its square and margin; with `--road-refused`, a tile that kept a patch its neighbour put
back is built again with it put back, so a patch that runs over a seam is kept or put
back on both sides.

Not solved: the ground under the map's decks (`under`: bridge outlines and the ways on
decks, an edge's stretches on a deck included). Both scans can see the deck there (the
LiDAR keeps a short deck over a cutting as ground: 5. května over Kongresová), and the
solve took the road under it up to the deck. Nor is any change carried in under a deck.

Cells nobody saw and the scans don't agree on get no measurement and follow the surface:
a hole in the scan, under trees, is smoothed over from the road round it."""
from __future__ import annotations

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.ndimage import binary_dilation, distance_transform_edt, label, map_coordinates, maximum_filter, minimum_filter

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
PATCH = 0.15      # m: a change this large is a patch, judged by itself (`accept`)
EPS = 0.005       # m: a smaller change is none (`accept`); larger, outside a patch, is still judged
RESTORE = 3.0     # m over which a small change put back near a place (`accept`) fades in again
SEEN_NEAR = 5.0   # m from a measured cell that the change is whole (`apply`)...
SEEN_FADE = 15.0  # m ...and over which it then fades out: SEEN_NEAR + SEEN_FADE within the tiles' margin
BEND = 0.03       # /m: the change of grade over 3 m that a ride feels (the ride scenarios' limit)
WORSE = 0.25      # of a limit: a patch making a street this much worse is put back (the gate's)
INSET = 0.75      # m in from a kerb that the lean is taken (the road check's)
END = 4.0         # m from a street's ends left unmeasured (or its width: a junction)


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


# What the road check (scripts/check-road-flatness.mjs) measures along a car street, each
# with its limit there, and how far along the street (m either side) it reads the ground.
LIMITS = dict(bend=BEND, step=1.0, bump=0.5, lean=15.0, crown=1.0, twist=12.0, wave2=0.3, wave5=0.6, wave12=1.5)
JOIN = 1.0  # m: a step at a deck's end (the deck check's limit)
READS = dict(bend=3, step=2, bump=3, lean=2, crown=0, twist=6, wave2=2, wave5=5, wave12=12)


def _samples(lines, frame):
    """The car streets' lines sampled every metre, as the road check samples them: for each
    line, the (rows, cols) on the grid `frame` = (x0, y0, dx, dy) of lines a metre apart
    across it from edge to edge (its edges INSET in from the kerbs, or half the width; the
    middle is row `mid`), the width edge to edge and the left edge's distance from the
    middle, and which samples are clear of its ends (END m, or the width: at a junction the
    edges lie across the other street)."""
    x0, y0, dx, dy = frame
    out = []
    for pts, kl, kr, width in lines or []:
        pts = np.asarray(pts, float)[:, :2]
        seg = np.diff(pts, axis=0)
        ln = np.hypot(seg[:, 0], seg[:, 1])
        keep = ln > 1e-6
        if not keep.any():
            continue
        pts = np.vstack([pts[:1], pts[1:][keep]])
        seg, ln = seg[keep], ln[keep]
        cum = np.concatenate([[0], np.cumsum(ln)])
        if cum[-1] < 2 * max(END, width) + 3:
            continue
        t = np.arange(0, cum[-1], 1.0)
        k = np.clip(np.searchsorted(cum, t, side="right") - 1, 0, len(seg) - 1)
        f = (t - cum[k]) / ln[k]
        p = pts[k] + seg[k] * f[:, None]
        u = seg[k] / ln[k][:, None]
        n = np.c_[-u[:, 1], u[:, 0]]  # to the left
        half = max(1.0, width / 2)
        l, r = max(0.5, min(kl, half) - INSET), max(0.5, min(kr, half) - INSET)
        offs = np.unique(np.r_[-r, np.arange(-np.floor(r), np.floor(l) + 1), l])
        q = p[None, :, :] + offs[:, None, None] * n[None, :, :]
        rows, cols = (q[..., 1] - y0) / dy, (q[..., 0] - x0) / dx
        inner = (t >= max(END, width)) & (t <= cum[-1] - max(END, width))
        out.append(dict(rows=rows, cols=cols, mid=int(np.flatnonzero(offs == 0)[0]), width=l + r, left=l,
                        inner=inner, x=p[:, 0], y=p[:, 1]))
    return out


def _heights(z, sm):
    """Surface `z` at line `sm`'s points (one of `_samples`')."""
    return map_coordinates(z, [sm["rows"].ravel(), sm["cols"].ravel()], order=1, mode="constant", cval=np.nan).reshape(sm["rows"].shape)


def _scores(h, sm):
    """How line `sm` rides on heights `h` at its points (`_heights`): each of LIMITS'
    measures at each sample, over its limit (1 is at the limit; NaN where it isn't
    measured)."""
    inner = sm["inner"]
    n = h.shape[1]
    nan = lambda: np.full(n, np.nan)
    across = (h[-1] - h[0]) / sm["width"] * 100  # left edge minus right edge
    lean = nan()
    if n >= 5:
        lean[2:-2] = np.median(np.lib.stride_tricks.sliding_window_view(across, 5), axis=1)
    h = np.where(inner[None, :], h, np.nan)
    mid, L, R = h[sm["mid"]], h[-1], h[0]
    out = {}
    with np.errstate(invalid="ignore"):
        b = nan()
        b[3:-3] = np.abs(mid[6:] - 2 * mid[3:-3] + mid[:-6]) / 9
        out["bend"] = b
        st = nan()
        for x in (mid, L, R):
            d = np.abs(np.diff(x))  # d[k-1] = x[k] - x[k-1]
            beside = np.fmax(np.r_[np.nan, d[:-1]], np.r_[d[1:], np.nan])
            v = np.r_[np.nan, d - np.fmin(d, np.nan_to_num(beside))]
            st = np.fmax(st, v)
        out["step"] = st
        bu = nan()
        bu[3:-3] = np.abs(mid[3:-3] - (mid[:-6] + mid[6:]) / 2)
        out["bump"] = bu
        le = np.where(inner, lean, np.nan)
        out["lean"] = np.abs(le)
        out["crown"] = np.abs(mid - (L + (R - L) * sm["left"] / sm["width"]))
        tw = nan()
        tw[4:] = np.abs(le[4:] - le[:-4])
        out["twist"] = tw
        for w in (2, 5, 12):
            v = np.full(h.shape, np.nan)
            if n > 2 * w:
                v[:, w:-w] = np.abs(h[:, w:-w] - (h[:, :-2 * w] + h[:, 2 * w:]) / 2)
            out[f"wave{w}"] = np.fmax.reduce(v, axis=0)
    return {k: v / LIMITS[k] for k, v in out.items()}


def accept(before, after, lines, frame, forced=None, joins=None, info=None, forced_small=None):
    """`after` (the ground with the road model) with each patch of change put back to
    `before` (the ground without it) where a car street rides worse for it: any one place
    on its line worse by WORSE of a limit in any of the road check's measures (LIMITS).
    The place is charged to the patches it reads (READS m along, edge to edge across) that
    taking back would mend it (by half of how much worse it is, or WORSE), or to all of
    them if no one alone would. Measured on the ground as it is built, after the blends
    near walls and outlines (where a road lifted onto a deck the map doesn't have meets
    the ground the blend put back, in a cliff), and again after each round of putting
    back, until no street is worse for a patch still kept. A patch is the change over
    PATCH m and 2 m round it, put back whole, so it leaves no step. The smaller change
    outside the patches (over EPS) is judged too: where taking it back would mend a place
    (or no patch is near), it is put back there, READS m round the place and fading in
    again over RESTORE m (it is too small to leave a step). `forced`: cells put back anyway
    (a neighbouring tile's refused patches, so both sides of a seam agree): their patches
    whole, the small change there; `forced_small`: the small change put back there only (a
    neighbour's small change put back: no patch of this tile goes for it. Taken as all
    that was put back, the fade round it grew into a patch and back, round after round). `joins`: where a car street comes off a deck onto the ground,
    (x, y) or (x, y, [the heights of the map's levels there]): a patch that moves the
    ground there by more than WORSE of the deck join's limit (JOIN), or with the heights,
    further from the deck's end by that much, opens a step at it (the deck doesn't move),
    and is put back. `info`, a dict, is given "kept": the patches kept, "whole": the
    patches put back, "gone": the cells of small change put back (without the fade round
    them), and "rest_back": how many cells of small change were put back. `frame` = (x0, y0, dx, dy) of the grid. Returns
    (ground, refused, back): `refused` a row per patch put back (cells, how much worse in
    limits, where (x, y), the measure, its value before and after over its limit), `back`
    how much of `before` was put back (1 whole, 0 none)."""
    cell = abs(frame[2])
    change = np.nan_to_num(after - before)
    moved = np.abs(change) > PATCH
    none = (after, [], np.zeros(after.shape))
    if info is not None:
        info["kept"], info["whole"], info["gone"], info["rest_back"] = None, None, None, 0
    grow = max(1, int(round(2 / cell)))
    patches, n = label(binary_dilation(moved, iterations=grow), structure=np.ones((3, 3))) if moved.any() else (np.zeros(after.shape, int), 0)
    small = (np.abs(change) > EPS) & (patches == 0)
    if not moved.any() and not small.any():
        return none
    worst = np.zeros(n + 1)
    why = {}
    # The small change kept (1) or put back (0) round the places it harms.
    gone = np.zeros(after.shape, bool)
    if forced is not None and forced.any():
        for pid in np.unique(patches[forced & (patches > 0)]):
            worst[pid], why[pid] = np.inf, [None, None, "seam", None, None]
        gone |= forced & small
    if forced_small is not None:
        gone |= forced_small & small
    def keep_rest():
        if not gone.any():
            return np.ones(after.shape)
        return np.clip(distance_transform_edt(~gone) * cell / RESTORE, 0, 1)
    # A deck's end: the ground there mustn't move away from it (the deck doesn't move with
    # it). With the map's levels there, its height is the one nearest the ground before or
    # after; without, the ground as it was.
    x0, y0, dx, dy = frame
    for jx, jy, *hs in joins or []:
        hs = hs[0] if hs else []
        r, c = (jy - y0) / dy, (jx - x0) / dx
        k = int(round(1 / cell))
        r0, r1, c0, c1 = int(round(r)) - k, int(round(r)) + k + 1, int(round(c)) - k, int(round(c)) + k + 1
        if r1 <= 0 or c1 <= 0 or r0 >= after.shape[0] or c0 >= after.shape[1]:
            continue
        r0, c0 = max(r0, 0), max(c0, 0)
        hb, ha, lab = before[r0:r1, c0:c1], after[r0:r1, c0:c1], patches[r0:r1, c0:c1]
        if hs:
            b, a = float(np.nanmedian(hb)), float(np.nanmedian(ha))
            deck = min(hs, key=lambda h: min(abs(h - b), abs(h - a)))
            d = float(np.nanmax(np.abs(ha - deck) - np.abs(hb - deck))) / JOIN
        else:
            d = float(np.nanmax(np.abs(ha - hb))) / JOIN
        if d > WORSE:
            for pid in np.unique(lab[lab > 0]):
                if d > worst[pid]:
                    worst[pid], why[pid] = d, [round(float(jx), 1), round(float(jy), 1), "deckJoin", 0.0, round(d, 2)]
            gone[r0:r1, c0:c1] |= small[r0:r1, c0:c1]
    # Per line: the heights before, and each patch's own change at its points
    # (interpolation is linear, so any mix of patches and the small change adds up).
    lines_ = []
    for sm in _samples(lines, frame):
        r, c = sm["rows"], sm["cols"]
        if r.max() < -1 or c.max() < -1 or r.min() > after.shape[0] or c.min() > after.shape[1]:
            continue
        r0, r1 = max(int(np.floor(r.min())) - 1, 0), min(int(np.ceil(r.max())) + 2, after.shape[0])
        c0, c1 = max(int(np.floor(c.min())) - 1, 0), min(int(np.ceil(c.max())) + 2, after.shape[1])
        lab = patches[r0:r1, c0:c1]
        ids = np.unique(lab[lab > 0])
        if not len(ids) and not small[r0:r1, c0:c1].any():
            continue
        crop = dict(sm, rows=r - r0, cols=c - c0)
        ch = change[r0:r1, c0:c1]
        hb = _heights(before[r0:r1, c0:c1], crop)
        mine = {pid: np.nan_to_num(_heights(np.where(lab == pid, ch, 0.0), crop)) for pid in ids}
        cols = {pid: (np.abs(v) > 1e-6).any(axis=0) for pid, v in mine.items()}
        lines_.append(dict(sm=sm, hb=hb, sb=_scores(hb, sm), mine=mine, cols=cols, box=(r0, r1, c0, c1), crop=crop))
    kr = None
    for _ in range(8):
        done = worst > WORSE  # put back already
        kr = keep_rest()
        more = False
        for L in lines_:
            sm, hb, sb, mine, cols = L["sm"], L["hb"], L["sb"], L["mine"], L["cols"]
            r0, r1, c0, c1 = L["box"]
            rest = np.nan_to_num(_heights(np.where(patches[r0:r1, c0:c1] == 0, change[r0:r1, c0:c1] * kr[r0:r1, c0:c1], 0.0), L["crop"]))
            ho = hb + rest + sum(v for pid, v in mine.items() if not done[pid])
            sa = _scores(ho, sm)
            live = [pid for pid in mine if not done[pid]]
            without = {}
            no_rest = None
            for k in LIMITS:
                with np.errstate(invalid="ignore"):
                    d = sa[k] - sb[k]
                    bad = np.isfinite(d) & (d > WORSE)
                if not bad.any():
                    continue
                near = {pid: bad & (maximum_filter(cols[pid].astype(np.uint8), size=2 * READS[k] + 1).astype(bool) if READS[k] else cols[pid])
                        for pid in live}
                blamed = np.zeros(bad.shape, bool)
                mend = {}
                for pid in live:
                    if not near[pid].any():
                        continue
                    if pid not in without:
                        without[pid] = _scores(ho - mine[pid], sm)
                    with np.errstate(invalid="ignore"):
                        gain = sa[k] - without[pid][k]
                        m = near[pid] & ((gain >= np.fmin(d / 2, WORSE)))
                    mend[pid] = m
                    blamed |= m
                # The small change: put back where taking it back mends the place, or where
                # no patch reads it (nothing else can have made it worse).
                if np.abs(rest).max() > 1e-6:
                    if no_rest is None:
                        no_rest = _scores(ho - rest, sm)
                    with np.errstate(invalid="ignore"):
                        gain = sa[k] - no_rest[k]
                        mine_r = bad & (gain >= np.fmin(d / 2, WORSE))
                    anyone = np.zeros(bad.shape, bool)
                    for pid in live:
                        anyone |= near[pid]
                    hit_r = mine_r | (bad & ~anyone)
                    if hit_r.any():
                        blamed |= mine_r
                        reach = READS[k] + 1
                        for i in np.flatnonzero(hit_r):
                            lo, hi = max(i - reach, 0), min(i + reach + 1, sm["rows"].shape[1])
                            rr, cc = sm["rows"][:, lo:hi], sm["cols"][:, lo:hi]
                            a0, a1 = max(int(np.floor(rr.min())) - 1, 0), min(int(np.ceil(rr.max())) + 2, after.shape[0])
                            b0, b1 = max(int(np.floor(cc.min())) - 1, 0), min(int(np.ceil(cc.max())) + 2, after.shape[1])
                            m = small[a0:a1, b0:b1] & ~gone[a0:a1, b0:b1]
                            if m.any():
                                gone[a0:a1, b0:b1] |= m
                                more = True
                for pid in live:
                    if not near[pid].any():
                        continue
                    hit = mend.get(pid, np.zeros(bad.shape, bool)) | (near[pid] & ~blamed)
                    if hit.any():
                        i = int(np.argmax(np.where(hit, d, -np.inf)))
                        if d[i] > worst[pid]:
                            worst[pid] = float(d[i])
                            why[pid] = [round(float(sm["x"][i]), 1), round(float(sm["y"][i]), 1), k,
                                        round(float(sb[k][i]), 2), round(float(sa[k][i]), 2)]
        if not ((worst > WORSE) & ~done).any() and not more:
            break
    kr = keep_rest()
    ids = np.flatnonzero(worst > WORSE)
    whole = np.isin(patches, ids)
    back = np.where(whole, 1.0, np.where(patches == 0, 1.0 - kr, 0.0))
    back = np.where(np.abs(change) > 0, back, 0.0)
    if info is not None:
        info["kept"] = (patches > 0) & ~whole
        info["whole"], info["gone"] = whole & (np.abs(change) > 0), gone.copy()
        info["rest_back"] = int((small & (kr < 1)).sum())
    if not back.any():
        return none
    size = np.bincount(patches.ravel(), minlength=n + 1)
    refused = [[int(size[b]), round(float(min(worst[b], 99)), 2)] + why[b] for b in ids]
    return after * (1 - back) + before * back, refused, back


def fade(which):
    """How much of the change to keep at each cell of the 1 m grid, by its distance to the
    nearest cell something measured (`which` 1, 2 or 3): whole within SEEN_NEAR m, fading
    out over SEEN_FADE m. A stretch the scans don't see is held only by the bending, and
    a tile's solve there depends on what lies in its margin: faded, two tiles agree at
    their seam (the measurements within SEEN_NEAR + SEEN_FADE m of it are in both)."""
    seen = (which >= 1) & (which <= 3)
    if not seen.any():
        return np.zeros(which.shape)
    d = distance_transform_edt(~seen) * CELL * 0.5
    return np.clip(1 - (d - SEEN_NEAR) / SEEN_FADE, 0, 1)


def apply(street, h_p, sp_lidar, dsm_at, PX, PY, carriage, paved, water, walls_mask, land, g, under=None, core=None):
    """The road model over a padded tile (`tin_tiles.surface`): `street` the surface the
    rules made, `h_p` the city pass, `sp_lidar` the LiDAR, `dsm_at(xs, ys)` the surface
    model, all on the padded 0.5 m grid; `core` the tile's own square (x0, y0, x1, y1), for
    the stats. Returns the new surface and a stats dict."""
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
    if under is not None:
        cut = cut | under[s]
    z, which = fit(solve[s], lidar, dsm, city, land[s], cut, None if under is None else under[s])
    have = np.isfinite(z)
    kept = which == 4
    if not have.any():
        return street, dict(road_cells=0, kept=int(kept.sum()))
    # Back to the 0.5 m grid: the change from the rules' surface (none where it stays),
    # spread a cell past the solved cells (so the upsampling has values at the road's
    # edge) and interpolated.
    delta = np.where(have, (z - street[s]) * fade(which), np.where(kept, 0.0, np.nan))
    raw = delta.copy()
    # Lowered by more than DOWN, the road is under something the scans see as its top and
    # the map has no room for (the passage through Vyšehrad's walls, 14 m down): only DOWN.
    with np.errstate(invalid="ignore"):
        deep = delta < -DOWN
    delta = np.where(deep, -DOWN, delta)
    have = have | kept
    idx = distance_transform_edt(~have, return_distances=False, return_indices=True)
    filled = delta[idx[0], idx[1]]
    # The 1 m grid's cell (r, c) is the 0.5 m grid's (r * CELL, c * CELL): interpolated at
    # exactly that, so the change lies where it was solved (scipy's zoom stretched it by
    # up to half a metre, and two tiles' changes met at their seam in a step).
    fr, fc = np.mgrid[0: street.shape[0], 0: street.shape[1]] / CELL
    up = map_coordinates(filled, [fr, fc], order=1, mode="nearest")
    solved_fine = map_coordinates(have.astype(float), [fr, fc], order=0, mode="nearest") > 0.5
    under_fine = under if under is not None else np.zeros(street.shape, bool)
    inside = solved_fine & solve & ~under_fine
    # Beside the road: the nearest solved change, fading over CARRY m; none under a deck
    # (it lifted the street under 5. května up to the deck) or over water or a wall.
    d, (iy, ix) = distance_transform_edt(~inside, return_indices=True)
    d = d * g
    carry = up[iy, ix] * np.clip(1 - d / CARRY, 0, 1)
    change = np.where(inside, up, np.where(water | walls_mask | under_fine, 0.0, carry))
    out = street + np.nan_to_num(change)
    stats = dict(road_cells=int(have.sum()), from_lidar=int((which == 1).sum()), from_dsm=int((which == 2).sum()),
                 unmeasured=int(((which == 0) & have).sum()), landings=int((which == 3).sum()), kept=int(kept.sum()), deep=int(deep.sum()),
                 moved=float(np.nanmedian(np.abs(delta[have]))), moved_max=float(np.nanmax(np.abs(delta[have]))))
    # Where it would move by more than BIG, raised or lowered (before the DOWN limit), in
    # this tile's own square (local x, y, the largest change, cells), to look at.
    own = np.ones(cx.shape, bool) if core is None else (cx >= core[0]) & (cx < core[2]) & (cy >= core[1]) & (cy < core[3])
    rawz = np.nan_to_num(raw)
    big, nb = label(have & own & (np.abs(rawz) > BIG), structure=np.ones((3, 3)))
    stats["big"] = []
    for b in range(1, nb + 1):
        m = big == b
        at = np.argmax(np.where(m, np.abs(rawz), -1))
        stats["big"].append([round(float(cx.flat[at]), 1), round(float(cy.flat[at]), 1), round(float(rawz.flat[at]), 2), int(m.sum())])
    return out, stats
