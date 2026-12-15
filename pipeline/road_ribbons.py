"""Road ribbons (`tin_tiles.py --road-ribbons`): each car street on the ground gets its
carriageway from a profile fitted along the street itself, and that is the last word on
the carriageway, after every rule of the ground pass (the road model's held patches and
the blends back to the city pass near walls and outlines included).

The street network round a tile (`network`): the map's car streets, their stretches on
decks and in tunnels left out, a two-way street's two edges taken once. Each stretch on
the ground is a piece, sampled every STATION m along its line and, at each station, at
ACROSS of its half width either side, kerb to kerb (the survey's kerbs where the map has
them).

The fit (`fit_network`), one sparse least-squares solve for all the pieces together:
each station has a height `z` on its line and a crossfall `c` (m a metre, to the left),
and a sample at `t` m to the left is z + c t.
- Measurements: the LiDAR, where it lies within MATCH of a first surface fitted to the
  samples both scans plainly see (the LiDAR and IPR's surface model within SEEN of each
  other, or the LiDAR alone under a deck); else the surface model, where that does (not under a deck, which it sees); else
  none. So a street over an underpass, whose floor the bare-earth LiDAR has (Jeremiášova,
  3 m under the street), takes the surface model there, and a hole is bridged. Robustly
  and lopsided, as the road model (road_model.py): a reading above the surface (a parked
  car) counts for less from ABOVE, one below from HOLE.
- Smooth: BEND weighs the profile's curvature (a pit, a crest), TWIST the crossfall's
  change along the street; LEAN pulls the crossfall a little towards level.
- Joined: where a station of one piece lies on another's carriageway, its height is the
  other's surface there (CROSSING): a junction is solved as one, and two pieces meeting
  at a node meet at one height.
- Pinned: a piece's end at a deck or a tunnel (a bridge's way, or the edge's own `levels`)
  takes that level's height there (`decks_at`, the nearest to the first surface), PIN.

On the tile's surface (`apply`): each carriageway cell takes the ribbons' height there,
z + c t of the nearest station of each ribbon it lies on, blended at junctions towards
the ribbon whose line is nearest. The ground beside it, CORRIDOR m out, short of the
walls beside the street and of water, takes the change with it, ramped back to the
ground at SLOPE at most (tram_ribbons.ramped), so a kerb stays a kerb. A step line on
the carriageway (the lattice's outline across a street) is levelled to the new ground;
a wall beside it keeps its top, and its foot comes to the street.

Not on decks or in tunnels (their levels are the bridge pass's), nor where no scan saw
the street (a piece with fewer than FEW stations seen keeps the ground as it is)."""
from __future__ import annotations

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
import shapely
from scipy.ndimage import distance_transform_edt, map_coordinates
from scipy.spatial import cKDTree
from shapely.geometry import LineString, box

STATION = 1.0     # m between stations along a street
ACROSS = (-0.8, -0.4, 0.0, 0.4, 0.8)  # of the half width (each side its own), where a station is read across
BEND = 400.0      # weight of the profile's curvature (second differences of z at STATION m)
TWIST = 300.0     # weight of the crossfall's change from one station to the next
LEAN = 1.0        # weight pulling the crossfall towards level
CROSSING = 20.0   # weight of a station on another piece's carriageway agreeing with its surface there
PIN = 200.0       # weight of a piece's end at a deck or a tunnel on that level's height
PIN_NEAR = 1.5    # m: only a level this near the street's own fit there (one further is another level: a bridge overhead)
PIN_OWN = 6.0     # m: the same where the street's own edge runs on onto the deck (a bridge over a cutting, one of IPR's
                  # the map has as ground): the bare-earth LiDAR under the deck's end pulled the fit 2.5 m down,
                  # past PIN_NEAR, and Strakonická dipped 2 m just past its deck
SEEN = 0.25       # m: the LiDAR and the surface model this close, the street is plainly seen
MATCH = 0.6       # m: a reading this close to the first surface is the street's
ABOVE = 0.15      # m: a reading above the surface counts for less from this (a parked car)
HOLE = 0.5        # m: one below it, from this
ROUNDS = 6        # of reweighting
FEW = 3           # stations seen: fewer, and the piece keeps the ground as it is
REACH = 80.0      # m round the tile that the streets are fitted over (neighbours fit alike at their seam)
LEAST = 3.0       # m: a shorter piece is left out
INSET = 0.3       # m in from a kerb that a ribbon's surface is trusted to (a kerb's own step lies there)
FADE = 0.75       # m past a kerb over which a ribbon's height still counts in a blend
CORRIDOR = 6.0    # m beside the carriageway that the change is carried, ramped back to the ground (2.5 m of change at SLOPE)
KEEP = 1.0        # m of it next to the kerb that take the whole change (the pavement's edge stays a kerb)
SLOPE = 0.5       # m a metre: the steepest that carried change may be between neighbours
BARRIER = 0.5     # m round a wall's line beside a street: its own cells, which the change doesn't cross
LANE = 3.0        # m either side of a street's line that is always road: cars drive the map's line (Žatecká's line lies on the bank 3 m from the road)
BANK = 2.0        # m: a strip of carriageway cells with both scans OFF off narrower than this is a wall's face blurred onto the road, not a bank
OFF = 1.0         # m: a carriageway cell whose scans both lie this far off its ribbon is something else (a terrace the survey's kerb reaches onto)
OVERHEAD = 1.5    # m past a bridge's kerbs (its deck's edge) that the surface model under it is not read (it sees the deck)
WALL_FACE = 0.5   # m: a step line with a face this high in the LiDAR beside it is a wall
PARAPET = 2.0     # m: over a tunnel, the surface model up to this over the street is still its roof (the mouth's parapet, its railing)
AGREE = 0.3       # m: ground beside the street takes the change only where it ends no further than this more off the LiDAR
WIDTH_STEP = 0.25  # m: each station's width is stepped out across the carriageway's outline this finely
WIDER = 4.0       # m: a station's width at most this past the map's kerb on that side: past it, a crossing street's carriageway or a car park beside it
NARROWEST = 1.0   # m: a side no narrower than this


def _key(e):
    """One key for a street's two directions (the drive graph has both, reversed)."""
    u, v = str(e.get("u")), str(e.get("v"))
    return (min(u, v), max(u, v), round(LineString(e["pts"]).length, 1))


def network(tile_of, i, j, reach=REACH):
    """The car streets on the ground round tile (i, j): a list of pieces, each a dict with
    `pts` (n, 2) its line, `kl`/`kr` its half widths left and right, and `ends`: for each
    end (first, last), True where it meets a deck or a tunnel (a level other than the
    ground's) and is pinned there."""
    from tin_tiles import level_parts
    tile = tile_of(f"{i}_{j}")
    if not tile:
        return []
    near = box(*tile["box"]).buffer(reach)
    edges, seen = [], set()
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            t = tile_of(f"{i + a}_{j + b}")
            for e in (t or {}).get("drive") or []:
                if len(e["pts"]) < 2:
                    continue
                k = _key(e)
                if k in seen:
                    continue
                seen.add(k)
                edges.append(e)
    # The nodes where a street meets a level: an edge on a deck or in a tunnel ends there.
    off_ground = set()
    for e in edges:
        spans = e.get("levels") or [[0, e.get("level") or (-1 if e.get("tunnel") else int(bool(e.get("bridge"))))]]
        if spans[0][1] != 0:
            off_ground.add(str(e.get("u")))
        if spans[-1][1] != 0:
            off_ground.add(str(e.get("v")))
    out = []
    for e in edges:
        line = LineString(e["pts"])
        if not line.intersects(near):
            continue
        deck = bool(e.get("bridge") or e.get("level"))
        if e.get("tunnel") and not e.get("levels"):
            continue
        spans = e.get("levels") or [[0, e.get("level") or int(deck)]]
        parts = level_parts(line, spans, deck)
        w = float(e.get("width") or 6.0)
        kr, kl = [float(x) if x else w / 2 for x in (e.get("kerb") or [w / 2, w / 2])]  # (the map writes them [right, left])
        kl, kr = min(kl, w), min(kr, w)
        for n, (part, level) in enumerate(parts):
            if level != 0 or part.length < LEAST:
                continue
            first = (n > 0 and parts[n - 1][1] != 0) or (n == 0 and str(e.get("u")) in off_ground)
            last = (n < len(parts) - 1 and parts[n + 1][1] != 0) or (n == len(parts) - 1 and str(e.get("v")) in off_ground)
            clip = part.intersection(near)
            for p in shapely.get_parts(shapely.line_merge(clip) if clip.geom_type == "MultiLineString" else clip):
                if p.geom_type != "LineString" or p.length < LEAST:
                    continue
                a0, a1 = shapely.Point(p.coords[0]), shapely.Point(p.coords[-1])
                at0, at1 = a0.distance(shapely.Point(part.coords[0])) < 0.01, a1.distance(shapely.Point(part.coords[-1])) < 0.01
                out.append(dict(pts=np.asarray(p.coords, float)[:, :2], kl=kl, kr=kr,
                                ends=(first and at0, last and at1),
                                # (Where the edge itself goes onto a deck: the street runs on
                                # over it, so that end is pinned to it, see PIN_OWN.)
                                own=(n > 0 and parts[n - 1][1] > 0 and at0, n < len(parts) - 1 and parts[n + 1][1] > 0 and at1)))
    return out


def stations(piece):
    """Station points along a piece, STATION m apart (ends included), their unit
    directions and the unit normals to their left."""
    p = piece["pts"]
    seg = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    n = max(2, int(round(seg[-1] / STATION)) + 1)
    s = np.linspace(0, seg[-1], n)
    xy = np.c_[np.interp(s, seg, p[:, 0]), np.interp(s, seg, p[:, 1])]
    d = np.zeros_like(xy)
    d[1:-1] = xy[2:] - xy[:-2]
    d[0], d[-1] = xy[1] - xy[0], xy[-1] - xy[-2]
    u = d / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]
    return xy, u, np.c_[-u[:, 1], u[:, 0]]


def carriageway(tile_of, i, j, reach=REACH):
    """The carriageways round tile (i, j) as the tiles draw them, their "road" and "sett"
    polygons, one geometry (prepared), or None: the technical map's surveyed surfaces
    where it has the street (kerb to kerb, the lay-bys and bays with them), the map's
    width elsewhere."""
    tile = tile_of(f"{i}_{j}")
    if not tile:
        return None
    near = box(*tile["box"]).buffer(reach + 10.0)
    polys = []
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            roads = ((tile_of(f"{i + a}_{j + b}") or {}).get("roads") or {})
            for kind in ("road", "sett"):
                for r in roads.get(kind) or []:
                    if len(r) and len(r[0]) >= 3:
                        polys.append(shapely.Polygon(r[0], [h for h in r[1:] if len(h) >= 3]))
    if not polys:
        return None
    # (Each tile's own are cut at its edges: joined, so a width runs on across a seam.)
    out = shapely.intersection(shapely.union_all(shapely.make_valid(np.array(polys, dtype=object)), grid_size=0.01), near)
    if out.is_empty:
        return None
    shapely.prepare(out)
    return out


def station_widths(piece, xy, nrm, carriage=None, others=None):
    """Each station's half widths (left, right) out to the carriageway's edge, stepped out
    along its normal on `carriage` (`carriageway`), each side no more than WIDER past the
    map's kerb there (the same in every tile: a cap from the piece's own stations differed
    between two tiles cutting Sokolovská differently, 11 m against 7, a 1.4 m step at their
    seam); the map's kerbs (`kl`, `kr`) where a station isn't on it or there
    is none. (A street's line in the map runs a metre or two off the middle in places,
    and its kerbs are one width for the whole way: at bends, junctions, bays and
    narrowings the carriageway was somewhere else.) Past the map's kerb a side stops where
    `others` begins, the other streets' carriageways as the map has them: the survey's
    surfaces run on from one street onto the next beside it, and by the Mrázovka tunnel's
    portal a ramp 7.5 m wide over the link from Mozartova was tied to it and held it 2 m
    over its road."""
    n = len(xy)
    own = (float(piece["kl"]), float(piece["kr"]))
    if carriage is None:
        return np.full(n, own[0]), np.full(n, own[1])
    out = []
    for sgn, mine in zip((1.0, -1.0), own):
        ts = np.arange(0.0, max(own) + 2 * WIDER + 1e-9, WIDTH_STEP)
        pts = xy[:, None, :] + sgn * nrm[:, None, :] * ts[None, :, None]
        on = shapely.contains_xy(carriage, pts[..., 0].ravel(), pts[..., 1].ravel()).reshape(n, len(ts))
        if others is not None:
            past = ts > mine
            theirs = shapely.contains_xy(others, pts[:, past, 0].ravel(), pts[:, past, 1].ravel()).reshape(n, int(past.sum()))
            on[:, past] &= ~theirs
        first_off = np.where(on.all(axis=1), len(ts), np.argmin(on, axis=1))
        w = np.where(on[:, 0], np.minimum(ts[np.maximum(first_off - 1, 0)] + WIDTH_STEP / 2, mine + WIDER), mine)
        if n >= 3:
            from scipy.ndimage import median_filter
            w = median_filter(w, size=3, mode="nearest")
        out.append(np.maximum(w, NARROWEST))
    return out[0], out[1]


def others(pieces, cws, tree, k):
    """The carriageways of the pieces other than `k` near it, as the map has them (`cws`:
    each piece's line, `kl` to its left and `kr` to its right; `tree`, their STRtree), one
    prepared geometry or None."""
    reach = LineString(pieces[k]["pts"]).buffer(max(pieces[k]["kl"], pieces[k]["kr"]) + WIDER + 1.0)
    near = [cws[m] for m in tree.query(reach) if m != k]
    if not near:
        return None
    out = shapely.union_all(near)
    shapely.prepare(out)
    return out


def fit_network(pieces, lidar_at, dsm_at=None, under_at=None, decks_at=None, city_at=None, carriage=None, fallback=None):
    """Each piece's profile: a list, per piece, of dict(xy, u, n, z, c, seen) or None
    (too little seen). `lidar_at`, `dsm_at`, `city_at`: (xs, ys) -> heights (NaN none);
    `under_at(xs, ys)`: True under one of the map's decks; `decks_at(x, y)`: the heights
    of the map's levels there; `carriage`: the carriageways' outline (`carriageway`), which
    each station's width is read off (`station_widths`). `fallback(xs, ys)` supplies
    centreline heights for pieces entirely outside both surveys."""
    if not pieces:
        return []
    geo = [stations(p) for p in pieces]
    if carriage is not None:
        lines = [LineString(p["pts"]) for p in pieces]
        cws = [shapely.union_all([shapely.buffer(line, p["kl"], single_sided=True), shapely.buffer(line, -p["kr"], single_sided=True)])
               for p, line in zip(pieces, lines)]
        tree = shapely.STRtree(cws)
    widths = [station_widths(p, xy, nrm, carriage, others(pieces, cws, tree, k) if carriage is not None else None)
              for k, (p, (xy, _, nrm)) in enumerate(zip(pieces, geo))]
    if carriage is not None:
        # (In a junction the carriageway runs on along the crossing street: there a station
        # keeps the map's widths, the crossing street's own stations having the rest.)
        mine = np.repeat(np.arange(len(pieces)), [len(g[0]) for g in geo])
        pxy, pu, pn = (np.concatenate([g[a] for g in geo]) for a in range(3))
        mkl = np.array([pieces[o]["kl"] for o in mine])
        mkr = np.array([pieces[o]["kr"] for o in mine])
        crossed = np.zeros(len(pxy), bool)
        reach = float(max(mkl.max(), mkr.max())) + STATION
        for a, near in enumerate(cKDTree(pxy).query_ball_point(pxy, reach)):
            for m in near:
                if mine[m] == mine[a]:
                    continue
                d = pxy[a] - pxy[m]
                if abs(float(d @ pu[m])) <= STATION / 2 + 1e-6 and -mkr[m] <= float(d @ pn[m]) <= mkl[m]:
                    crossed[a] = True
                    break
        at = np.r_[0, np.cumsum([len(g[0]) for g in geo])]
        widths = [(np.where(crossed[at[k]:at[k + 1]], pieces[k]["kl"], wl), np.where(crossed[at[k]:at[k + 1]], pieces[k]["kr"], wr))
                  for k, (wl, wr) in enumerate(widths)]
    sizes = np.array([len(g[0]) for g in geo])
    base = np.r_[0, np.cumsum(sizes)]
    N = int(base[-1])  # stations; unknowns: z (0..N-1), c (N..2N-1)
    rows_xy, rows_k, rows_t = [], [], []
    for pi, (xy, u, nrm) in enumerate(geo):
        wl, wr = widths[pi]
        for f in ACROSS:
            t = f * (wl if f > 0 else wr)
            rows_xy.append(xy + nrm * t[:, None])
            rows_k.append(base[pi] + np.arange(len(xy)))
            rows_t.append(t)
    qxy, qk, qt = np.concatenate(rows_xy), np.concatenate(rows_k), np.concatenate(rows_t)
    L = np.asarray(lidar_at(qxy[:, 0], qxy[:, 1]), float)
    D = np.asarray(dsm_at(qxy[:, 0], qxy[:, 1]), float) if dsm_at is not None else np.full(len(qxy), np.nan)
    beneath = under_at(qxy[:, 0], qxy[:, 1]) if under_at is not None else np.zeros(len(qxy), bool)
    D_all = D  # (under the decks too: at a piece's end on its deck, the deck)
    D = np.where(beneath, np.nan, D)
    with np.errstate(invalid="ignore"):
        # (Under a deck the LiDAR alone: the surface model there is the deck. With nothing
        # read there the street under the Mozartova flyover was bridged across from the
        # streets 3 m up beside it.)
        plain = np.isfinite(L) & ((np.isfinite(D) & (np.abs(L - D) <= SEEN)) | beneath)
    if dsm_at is None:
        plain = np.isfinite(L)
    # The smoothing and the joins: rows of a sparse matrix, each with its weight.
    reg_r, reg_c, reg_v, reg_w = [], [], [], []
    nreg = 0

    def add(cols, vals, w, rhs=0.0):
        nonlocal nreg
        reg_r.extend([nreg] * len(cols))
        reg_c.extend(cols)
        reg_v.extend(vals)
        reg_w.append((w, rhs))
        nreg += 1
    for pi in range(len(pieces)):
        k0, n = base[pi], sizes[pi]
        for k in range(1, n - 1):
            add([k0 + k - 1, k0 + k, k0 + k + 1], [1.0, -2.0, 1.0], BEND)
        for k in range(1, n):
            add([N + k0 + k - 1, N + k0 + k], [-1.0, 1.0], TWIST)
        for k in range(n):
            add([N + k0 + k], [1.0], LEAN)
    # Joined: a station on another piece's carriageway takes its surface there.
    allxy = np.concatenate([g[0] for g in geo])
    allu = np.concatenate([g[1] for g in geo])
    alln = np.concatenate([g[2] for g in geo])
    owner = np.repeat(np.arange(len(pieces)), sizes)
    kl = np.concatenate([w[0] for w in widths])
    kr = np.concatenate([w[1] for w in widths])
    tree = cKDTree(allxy)
    reach = float(max(kl.max(), kr.max())) + STATION
    for a, near in enumerate(tree.query_ball_point(allxy, reach)):
        for m in near:
            if owner[m] == owner[a]:
                continue
            d = allxy[a] - allxy[m]
            along, t = float(d @ allu[m]), float(d @ alln[m])
            if abs(along) > STATION / 2 + 1e-6:
                continue
            if not (-(kr[m] - INSET) <= t <= kl[m] - INSET) and abs(t) > 1e-6:
                continue
            add([a, m, N + m], [1.0, -1.0, -t], CROSSING)
    # Outside both surveys, fit the longitudinal profile from the coarse
    # terrain at the centre only. Its sideways slope is the hillside's.
    if fallback is not None:
        surveyed = np.bincount(owner[qk], weights=np.isfinite(L) | np.isfinite(D_all), minlength=len(pieces))
        take = (surveyed[owner[qk]] == 0) & (qt == 0) & ~beneath
        if take.any():
            L = L.copy()
            L[take] = fallback(*qxy[take].T)
            # At a fork the other branch can otherwise tilt this road
            # to match the hillside. Supply the missing crossfall prior.
            for k in qk[take & np.isfinite(L)]:
                add([N + k], [1.0], CROSSING)
    obs_z = np.where(plain, L, np.nan)

    def solve(obs, wobs, pins):
        A = sp.coo_matrix((np.ones(len(qk)), (np.arange(len(qk)), qk)), shape=(len(qk), 2 * N)).tocsr() \
            + sp.coo_matrix((qt, (np.arange(len(qk)), N + qk)), shape=(len(qk), 2 * N)).tocsr()
        R = sp.coo_matrix((reg_v, (reg_r, reg_c)), shape=(nreg, 2 * N)).tocsr()
        rw = np.array([w for w, _ in reg_w])
        rhs = np.array([r for _, r in reg_w])
        Wd = sp.diags(np.where(np.isfinite(obs), wobs, 0.0))
        M = A.T @ Wd @ A + R.T @ sp.diags(rw) @ R
        b = A.T @ (np.where(np.isfinite(obs), wobs, 0.0) * np.nan_to_num(obs)) + R.T @ (rw * rhs)
        if pins:
            k, h = np.array([p[0] for p in pins]), np.array([p[1] for p in pins])
            M = M + sp.coo_matrix((np.full(len(k), PIN), (k, k)), shape=(2 * N, 2 * N))
            b = b + np.bincount(k, weights=PIN * h, minlength=2 * N)
        M = M + sp.eye(2 * N) * 1e-6
        return spla.spsolve(M.tocsc(), b)
    # (Where a piece has nothing plainly seen, anything the LiDAR has, robustly: better than nothing.)
    seen_per = np.bincount(owner[qk], weights=np.isfinite(obs_z).astype(float), minlength=len(pieces))
    for pi in np.flatnonzero(seen_per < FEW * len(ACROSS)):
        mine = owner[qk] == pi
        obs_z[mine] = L[mine]
    if city_at is not None:
        # (And a weak pull to the ground as it is, so a piece nothing saw keeps it.)
        C = np.asarray(city_at(allxy[:, 0], allxy[:, 1]), float)
        for k in np.flatnonzero(np.isfinite(C)):
            add([k], [1.0], 1e-3, float(C[k]))
    w0 = np.ones(len(qk))
    x = solve(obs_z, w0, [])
    for _ in range(2):
        r = np.where(np.isfinite(obs_z), obs_z - (x[qk] + qt * x[N + qk]), 0.0)
        w0 = 1.0 / (1.0 + (r / 0.15) ** 2)
        x = solve(obs_z, w0, [])
    # The pins: each end at a level, that level's height nearest the first surface; else,
    # if the surface model at the end sees one, that one, read under the deck's outline
    # too: there it is the deck. (Císařská louka: the bare-earth LiDAR under the bridge's
    # end has the harbour's bank, the fit followed it 4 m down, and the surface model there
    # has the deck: 194.7 m, the map's 194.6 m.)
    pins = []
    if decks_at is not None:
        with np.errstate(invalid="ignore"):
            n_d = np.bincount(qk, weights=np.isfinite(D_all).astype(float), minlength=N)
            seen_d = np.bincount(qk, weights=np.nan_to_num(D_all), minlength=N) / np.maximum(n_d, 1)
            seen_d[n_d == 0] = np.nan
        for pi, p in enumerate(pieces):
            for end, k in ((0, base[pi]), (1, base[pi] + sizes[pi] - 1)):
                if p["ends"][end]:
                    levels = decks_at(*allxy[k])
                    hs = [h for h in levels if abs(h - x[k]) <= (PIN_OWN if p.get("own", (False, False))[end] else PIN_NEAR)]
                    ref = x[k]
                    if not hs and np.isfinite(seen_d[k]):
                        hs, ref = [h for h in levels if abs(h - seen_d[k]) <= PIN_NEAR], seen_d[k]
                    if hs:
                        pins.append((k, min(hs, key=lambda h: abs(h - ref))))
    if pins:
        # (The first surface again, with them: what it reads near a pinned end is judged
        # against the deck's height, not the bank's.)
        x = solve(obs_z, w0, pins)
    first = x[qk] + qt * x[N + qk]
    # Each reading against the first surface: the LiDAR's, else the surface model's.
    with np.errstate(invalid="ignore"):
        use_l = np.abs(L - first) <= MATCH
        use_d = ~use_l & (np.abs(D - first) <= MATCH)
    meas = np.where(use_l, L, np.where(use_d, D, np.nan))
    w = np.ones(len(qk))
    for _ in range(ROUNDS):
        x = solve(meas, w, pins)
        r = np.where(np.isfinite(meas), meas - (x[qk] + qt * x[N + qk]), 0.0)
        scale = np.where(r > 0, ABOVE, HOLE)
        w = 1.0 / (1.0 + (r / scale) ** 2)
    seen_k = np.bincount(qk, weights=np.isfinite(meas).astype(float), minlength=N) > 0
    pinned = {k for k, _ in pins}
    out = []
    for pi, (xy, u, nrm) in enumerate(geo):
        sl = slice(base[pi], base[pi + 1])
        if seen_k[sl].sum() < FEW:
            out.append(None)
            continue
        # (Past its last reading a piece's fit only carries on its last slope: out of the
        # scans at the city's edge, by Řepy, 3 m down a metre for 100 m, a pit to 178 m. So
        # it ends at its first and last station seen, but where a level pins that end.)
        idx = np.flatnonzero(seen_k[sl])
        a = 0 if base[pi] in pinned else int(idx[0])
        b = sizes[pi] if base[pi] + sizes[pi] - 1 in pinned else int(idx[-1]) + 1
        if b - a < 2:
            out.append(None)
            continue
        z, c = x[sl][a:b], x[N:][sl][a:b]
        out.append(dict(xy=xy[a:b], u=u[a:b], n=nrm[a:b], z=z, c=c, seen=seen_k[sl][a:b], kl=widths[pi][0][a:b], kr=widths[pi][1][a:b]))
    return out


def overhead(tile_of, i, j):
    """What the map has on a deck round tile (i, j), streets and paths, as far as their
    kerbs (the survey's, for a street) and OVERHEAD m on: the surface model sees it from
    above, over the street under it; not past the deck's ends. (The map's own deck outlines, `held_ground`'s
    "decks", are half the way's width: under the flyover at Mozartova the surface model
    took the street under it 3.5 m up to the deck.)"""
    from tin_tiles import level_parts
    parts = []
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            t = tile_of(f"{i + a}_{j + b}")
            for kind in ("drive", "walk"):
                for e in (t or {}).get(kind) or []:
                    if len(e["pts"]) < 2 or not (e.get("bridge") or (e.get("level") or 0) > 0 or e.get("levels")):
                        continue
                    deck = bool(e.get("bridge") or e.get("level"))
                    spans = e.get("levels") or [[0, e.get("level") or int(deck)]]
                    w = float(e.get("width") or (6.0 if kind == "drive" else 2.0))
                    reach = max([float(x) for x in (e.get("kerb") or []) if x] + [w / 2]) + OVERHEAD
                    # (Square at the deck's ends: round ones reached a kerb and more past a
                    # flyover's end onto the street beyond, which then lost its surface model
                    # and dived to the valley floor in the LiDAR, 5 m under the deck's end.)
                    parts += [p.buffer(reach, cap_style="flat") for p, level in level_parts(LineString(e["pts"]), spans, deck) if level > 0]
    if not parts:
        return None
    over = shapely.union_all(parts)
    shapely.prepare(over)
    return over


def ribbons(tile_of, i, j, lidar_at, dsm_at=None, under_at=None, decks_at=None, city_at=None, with_under=False, survey=True, fallback=None):
    """The fitted ribbons round tile (i, j) (`fit_network`'s, the Nones left out), the
    surface model not read under the map's decks (`under_at`) nor under what is on one
    (`overhead`). With `with_under`, (ribbons, that test of where it isn't read, the
    carriageways' outline the widths were read off). `survey`: False for the map's kerbs alone."""
    pieces = network(tile_of, i, j)
    over = overhead(tile_of, i, j)
    if over is not None:
        inner = under_at
        under_at = lambda xs, ys: shapely.contains_xy(over, xs, ys) | (inner(xs, ys) if inner is not None else False)  # noqa: E731
    carriage = carriageway(tile_of, i, j) if survey else None
    ribs = [r for r in fit_network(pieces, lidar_at, dsm_at, under_at, decks_at, city_at, carriage, fallback) if r is not None]
    return (ribs, under_at, carriage) if with_under else ribs


def surface_at(ribs, X, Y, mask=None, ref=None):
    """The ribbons' height at each cell of the grid X, Y (NaN off them, and off `mask`)
    and, per cell, how far inside its ribbon's kerb it lies (m; negative outside). Where
    ribbons that overlap lie OFF m or more apart (a bridge's approach over the quay street
    beside it, Palackého: 6 m), the one nearest `ref` there (the scans), and those within
    OFF of it: a blend of the two was neither."""
    hz, best = np.full(X.shape, np.nan), np.full(X.shape, -np.inf)
    if not ribs or (mask is not None and not mask.any()):
        return hz, best
    # (Each ribbon densified to a quarter metre between its stations.)
    P, Z, C, U, Nn, KL, KR, RID = [], [], [], [], [], [], [], []
    for rid, r in enumerate(ribs):
        xy = r["xy"]
        seg = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
        s = np.arange(0, seg[-1] + 1e-9, 0.25)
        P.append(np.c_[np.interp(s, seg, xy[:, 0]), np.interp(s, seg, xy[:, 1])])
        Z.append(np.interp(s, seg, r["z"]))
        C.append(np.interp(s, seg, r["c"]))
        k = np.clip(np.searchsorted(seg, s, side="right") - 1, 0, len(xy) - 1)
        U.append(r["u"][k])
        Nn.append(r["n"][k])
        KL.append(np.interp(s, seg, np.broadcast_to(np.asarray(r["kl"], float), len(xy))))
        KR.append(np.interp(s, seg, np.broadcast_to(np.asarray(r["kr"], float), len(xy))))
        RID.append(np.full(len(s), rid))
    P, Z, C, U, Nn = np.concatenate(P), np.concatenate(Z), np.concatenate(C), np.concatenate(U), np.concatenate(Nn)
    KL, KR, RID = np.concatenate(KL), np.concatenate(KR), np.concatenate(RID)
    tree = cKDTree(P)
    cells = np.ones(X.shape, bool) if mask is None else mask
    q = np.c_[X[cells], Y[cells]]
    reach = float(max(KL.max(), KR.max())) + FADE
    K = 16
    d, idx = tree.query(q, k=K, distance_upper_bound=reach)
    ok = np.isfinite(d)
    idx = np.where(ok, idx, 0)
    # (Each ribbon once per cell: its nearest point, the first in the list.)
    rid = np.where(ok, RID[idx], -1)
    first = np.ones(rid.shape, bool)
    for a in range(1, K):
        first[:, a] = ~(rid[:, :a] == rid[:, a:a + 1]).any(axis=1)
    ok &= first
    dx, dy = q[:, :1] - P[idx][..., 0], q[:, 1:] - P[idx][..., 1]
    t = dx * Nn[idx][..., 0] + dy * Nn[idx][..., 1]
    along = dx * U[idx][..., 0] + dy * U[idx][..., 1]
    kerb = np.where(t >= 0, KL[idx], KR[idx])
    inside = kerb - np.abs(t)
    ok &= (np.abs(along) <= 0.3) & (inside >= -FADE)
    h = Z[idx] + C[idx] * np.clip(t, -KR[idx], KL[idx])
    # Blended towards the ribbon whose line is nearest (in its own half widths).
    w = np.where(ok, np.clip((inside + FADE) / FADE, 0, 1) / (0.2 + np.abs(t) / np.maximum(kerb, 0.5)) ** 2, 0.0)
    if ref is not None:
        r = ref[cells][:, None]
        with np.errstate(invalid="ignore"):
            gap = np.where(ok, np.abs(h - r), np.inf)
        pick = np.argmin(gap, axis=1)
        known = np.isfinite(gap[np.arange(len(gap)), pick])
        # (Without a reading, the ribbon weighed most.)
        pick = np.where(known, pick, np.argmax(w, axis=1))
        hp = h[np.arange(len(h)), pick][:, None]
        keep = np.abs(h - hp) < OFF
        w = np.where(keep, w, 0.0)
        ok &= keep
    sw = w.sum(axis=1)
    out = np.where(sw > 0, (w * np.nan_to_num(h)).sum(axis=1) / np.maximum(sw, 1e-12), np.nan)
    hz[cells] = out
    best[cells] = np.where(ok, inside, -np.inf).max(axis=1)
    return hz, best


def apply(new, lines, X, Y, ribs, carriage, water=None, walls=None, lidar=None, dsm=None, roof=None):
    """The ribbons on the surface `new` (grid X, Y): the carriageway cells (`carriage`: a
    street under a bridge too, whose ground is the street) take their height, the ground
    CORRIDOR m beside them the change (whole for KEEP m) ramped back, and the step lines on the carriageway
    levelled. (new, lines, cells changed). With `lidar` and `dsm` (the surface model, NaN
    where it isn't read), not where both scans lie OFF m or more from the ribbon: a kerb
    in the survey 7 m out reached onto a terrace 6 m up (Palackého, Mezi Vodami). With
    `roof` (the cells over a tunnel, where `dsm` is read too), the ground over the tunnel
    beside the carriageway is the street's out to the tunnel's mouth, wherever the surface
    model has it no more than OFF under the street (nor PARAPET over): the LiDAR there is
    the tunnel's floor."""
    if not ribs or carriage is None or not carriage.any():
        return new, lines, 0
    import tram_ribbons
    g = X[0, 1] - X[0, 0]
    ref = None
    if lidar is not None:
        ref = np.where(np.isfinite(lidar), lidar, dsm) if dsm is not None else lidar
    rib, inside = surface_at(ribs, X, Y, carriage, ref)
    bed = carriage & np.isfinite(rib) & (inside >= 0)
    if lidar is not None:
        # (Both read and both off: under a deck, where the surface model isn't read, the
        # LiDAR alone is no say. Beside Palackého's abutment it read Hořejší nábřeží under
        # the bridge 2.5 m up the abutment's slope, and the bridge's approach ran down
        # over the street.)
        with np.errstate(invalid="ignore"):
            far = lambda a: np.isfinite(a) & (np.abs(a - rib) >= OFF)  # noqa: E731
            # (And agreeing with each other: a terrace is where both see it. Where they
            # lie OFF and more apart, one over the street and one under it, they say
            # nothing against it: by the Mrázovka tunnel's portal on the link from
            # Mozartova to Radlická the surface model is 1.2 m over the ribbon and the
            # LiDAR a trench 1.8 m under it, and the carriageway kept the trench, a dip
            # of 1.7 m a car drove into.)
            # (On the same side, not within OFF of each other: on a bank beside the street
            # the surface model sees the trees over the LiDAR's ground, and Jeřabinová's
            # carriageway was laid 4 m into the bank, a cliff at its edge.)
            both = far(lidar) & (far(dsm) & (np.sign(lidar - rib) == np.sign(dsm - rib)) if dsm is not None else True)
            # (Only a patch BANK m wide somewhere, kept whole: the scans' 1-2 m grid blurs a wall at
            # the kerb a metre onto the road, and V Borovičkách kept that strip, a 3 m
            # climb in its last metre, a lean of 47 %.)
            # (Past the grid's edge counts as bank: the tile's margin cuts strips across.)
            from scipy.ndimage import binary_erosion
            r = max(1, int(round(BANK / 2 / g)))
            yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
            disk = xx * xx + yy * yy <= r * r
            from scipy.ndimage import label
            parts, _ = label(both)
            core = binary_erosion(both, structure=disk, border_value=1)
            both &= np.isin(parts, np.unique(parts[core & (parts > 0)]))
            if both.any():
                line = cKDTree(np.concatenate([r["xy"] for r in ribs]))
                d, _ = line.query(np.c_[X[both], Y[both]])
                both[both] = d >= LANE
            bed &= ~both
    if water is not None:
        bed &= ~water
    if not bed.any():
        return new, lines, 0
    street = bed
    if roof is not None and dsm is not None and roof.any():
        # Over a tunnel, out to its mouth: the street's height, the nearest carriageway
        # cell's, where the surface model sees the street's level and the cells join the
        # carriageway. (Jeremiášova by Stodůlky: the footway's underpass reaches 4 m past
        # the kerb, and that ground stayed on the LiDAR's floor 4 m down, the underpass's
        # lining standing in the open.)
        d0, (r0, c0) = distance_transform_edt(~bed, return_indices=True)
        near = rib[r0, c0]
        with np.errstate(invalid="ignore"):
            top = roof & ~bed & (d0 * g <= CORRIDOR) & np.isfinite(dsm) & (dsm - near > -OFF) & (dsm - near < PARAPET)
        if water is not None:
            top &= ~water
        if top.any():
            from scipy.ndimage import label
            parts, _ = label(bed | top)
            top &= np.isin(parts, np.unique(parts[bed]))
            rib = np.where(top, near, rib)
            bed = bed | top
    before = new
    want = np.where(bed, rib - before, 0.0)
    # The corridor: CORRIDOR m beside the carriageway, short of walls beside the street.
    d_bed, (ri, ci) = distance_transform_edt(~bed, return_indices=True)
    d_bed = d_bed * g
    if street is not bed:
        # (The change carried is the carriageway's: beside the ground over a tunnel the
        # ground is the street's already, and its lift off the tunnel's floor raised a
        # bump there.)
        _, (ri, ci) = distance_transform_edt(~street, return_indices=True)
    region = (d_bed > 0) & (d_bed <= CORRIDOR)
    held = (d_bed > CORRIDOR) & (d_bed <= CORRIDOR + 1.0)
    barrier = np.zeros(X.shape, bool)
    if walls is not None and len(walls) > 1:
        wxy = walls[:, :2]
        step = np.abs(walls[:, 2] - walls[:, 3])
        cr = np.clip(np.round((wxy[:, 1] - Y[0, 0]) / g).astype(int), 0, X.shape[0] - 1)
        cc = np.clip(np.round((wxy[:, 0] - X[0, 0]) / g).astype(int), 0, X.shape[1] - 1)
        # (A wall beside the street, not one on its carriageway: the lattice's outline across it.)
        beside = ~bed[cr, cc] & tram_ribbons.faced(wxy, step, lidar, X, Y) & (step >= WALL_FACE)
        if beside.any():
            db = cKDTree(wxy[beside]).query(np.c_[X.ravel(), Y.ravel()], distance_upper_bound=BARRIER)[0].reshape(X.shape)
            barrier = np.isfinite(db) & ~bed & (d_bed <= CORRIDOR + 1.0)
            # Behind a wall, out of the street's sight: held.
            from scipy.ndimage import label
            free = (region | bed) & ~barrier
            parts, _ = label(free)
            keep = np.unique(parts[bed & ~barrier])
            behind = region & ~np.isin(parts, keep)
            held |= behind
            region &= ~behind & ~barrier
    if water is not None:
        region &= ~water
        held |= water & (d_bed <= CORRIDOR + 1.0)
    carried = want[ri, ci] * np.clip((CORRIDOR - d_bed) / (CORRIDOR - KEEP), 0, 1)
    if lidar is not None:
        # Not where it takes the ground off the LiDAR: below a cutting's edge beside the
        # street, the floor of the cutting (Mozartova, the ramps down to Mrázovka: the
        # floor 8 m under the street beside it rose to it).
        with np.errstate(invalid="ignore"):
            off = np.isfinite(lidar) & (np.abs(before + carried - lidar) > np.abs(before - lidar) + AGREE)
        # (Neither held: the step between them is the LiDAR's own, the cutting's face.)
        region &= ~off
    want = np.where(bed, want, np.where(region, carried, 0.0))
    change, _ = tram_ribbons.ramped(want, bed, region | bed, held & ~bed, g, before, lidar)
    # (A wall's own cells keep their ground: the change stops short of them.)
    change = np.where(barrier, 0.0, change)
    new = before + change
    changed = int((np.abs(change) > 0.05).sum())
    if len(lines):
        lines = tram_ribbons.sides_to_ground(lines, before, new, X, Y)
        lr = np.clip(np.round((lines[:, 1] - Y[0, 0]) / g).astype(int), 0, X.shape[0] - 1)
        lc = np.clip(np.round((lines[:, 0] - X[0, 0]) / g).astype(int), 0, X.shape[1] - 1)
        # (On the carriageway, more than INSET in from its edge: no wall stands there.)
        deep = bed & (distance_transform_edt(bed) * g > INSET + 0.25)
        on = deep[lr, lc]
        if on.any():
            z = map_coordinates(new, [(lines[on, 1] - Y[0, 0]) / g, (lines[on, 0] - X[0, 0]) / g], order=1, mode="nearest")
            lines[on, 2] = z
            lines[on, 3] = z
    return new, lines, changed
