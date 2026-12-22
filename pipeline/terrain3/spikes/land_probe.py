"""Spike (b) follow-up: why land differs between a tile's window and the joint window.

Reruns pinned.solve(key, full=True) with Land instrumented (monkeypatched from here, no
solver file is touched) and writes, per window, every land region's grid, its masks (deck
`over`, `dark`, steep LiDAR, within CLEAR of a Faces wall, `good`), `told`, `sure`, and the
inputs Land was given (regions, faces, walls, over, dark, tubes, the window).

    python -m terrain3.spikes.land_probe OUTDIR [KEY ...] [--jobs 4]
"""
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import shapely
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

from .. import ground as G
from ..faces import CLEAR
from ..ground import STEEP, FLUSH


def _fit(self, g, lidar, points, over, edges, walls, patch=None):
    """A copy of ground.Land._fit that also records what it decided on."""
    dbg = {"g": shapely.to_wkb(g)}
    self._dbg.append(dbg)
    x0, y0, x1, y1 = g.bounds
    gx, gy = np.meshgrid(np.arange(np.floor(x0), np.ceil(x1) + 1), np.arange(np.floor(y0), np.ceil(y1) + 1))
    xy = np.column_stack([gx.ravel(), gy.ravel()])
    shapely.prepare(g)
    xy = xy[shapely.contains_xy(g, *xy.T)]
    near = g.buffer(0.3)
    shapely.prepare(near)
    lines = points[shapely.contains_xy(near, *points[:, :2].T)] if len(points) else points
    dbg["xy"] = xy
    dbg["lidar"] = lidar.at(xy) if len(xy) else np.zeros(0)
    dbg["lines in"] = len(lines)
    if not len(xy):
        z = float(np.median(lines[:, 2])) if len(lines) else None
        dbg["case"] = "empty"
        return {"xy": None, "z": z}
    index = {(int(a), int(b)): k for k, (a, b) in enumerate(xy)}
    rows, cols, vals, want, sig, robust = [], [], [], [], [], []
    kind = []

    def row(entries, value, sigma, r, what="smooth"):
        for c, v in entries:
            rows.append(len(want)), cols.append(c), vals.append(v)
        want.append(value), sig.append(sigma), robust.append(r), kind.append(what)
    pairs = [(k, index.get((int(a) + dx, int(b) + dy)), index.get((int(a) + 2 * dx, int(b) + 2 * dy)))
             for k, (a, b) in enumerate(xy) for dx, dy in ((1, 0), (0, 1))]
    first = [(a, b) for a, b, _ in pairs if b is not None]
    ok = np.zeros(0, bool)
    if first:
        ok = shapely.covers(g, shapely.linestrings(np.stack([xy[[a for a, _ in first]], xy[[b for _, b in first]]], 1)))
    joined = {p for p, o in zip(first, ok) if o}
    for a, b, c in pairs:
        if (a, b) in joined:
            row([(a, 1), (b, -1)], 0, 0.6, False)
            if (b, c) in joined:
                row([(a, 1), (b, -2), (c, 1)], 0, 0.08, False)
    in_over = shapely.contains_xy(over, *xy.T)
    steep = ~(lidar.at(xy, lidar.range) < STEEP)
    good = ~in_over & ~steep
    dbg["over"], dbg["steep"] = in_over, steep
    dbg["wall d"] = shapely.distance(walls, shapely.points(xy)) if walls is not None and not walls.is_empty else np.full(len(xy), np.inf)
    dbg["dark"] = shapely.contains_xy(self.dark, *xy.T)
    dbg["tubes"] = shapely.contains_xy(self.tubes, *xy.T)
    dbg["wall fallback"] = False
    if walls is not None and not walls.is_empty:
        clear = good & (shapely.distance(walls, shapely.points(xy)) > CLEAR)
        if clear.any():
            good = clear
        else:
            dbg["wall fallback"] = True
        if len(lines) and patch:
            below = patch(lines[:, :2]) - lines[:, 2] > 1.5
            lines = lines[~(below & shapely.contains_xy(self.tubes, *lines[:, :2].T))]
        if len(lines) and good.any():
            seen_ = cKDTree(xy[good])
            d, k = seen_.query(lines[:, :2], k=min(6, int(good.sum())))
            z = lidar.at(xy[good])[k.reshape(len(lines), -1)]
            wrong = (shapely.distance(walls, shapely.points(lines[:, :2])) < 0.3) & (d.reshape(len(lines), -1)[:, 0] < 6) & (np.abs(np.median(z, 1) - lines[:, 2]) > 1.0)
            lines = lines[~wrong | shapely.contains_xy(self.dark, *lines[:, :2].T)]
    dbg["narrow"] = False
    if patch and walls is not None and not walls.is_empty and shapely.distance(walls, shapely.points(xy)).max() <= CLEAR:
        z = patch(xy)
        if np.isfinite(z).any():
            dbg["narrow"] = True
            good = np.zeros(len(xy), bool)
            for k in np.flatnonzero(np.isfinite(z)):
                row([(k, 1)], z[k], 0.12, True, "patch")
            if len(lines):
                v = patch(lines[:, :2])
                lines = lines[~(np.abs(v - lines[:, 2]) > 0.5)]
    for k, z in zip(np.flatnonzero(good), lidar.at(xy)[good]):
        row([(k, 1)], z, 0.12, True, "lidar")
    dbg["good"] = good
    tree = cKDTree(xy)
    line_node = np.zeros(len(xy), bool)
    if len(lines):
        d, k = tree.query(lines[:, :2], distance_upper_bound=1.5)
        for i in np.flatnonzero(np.isfinite(d)):
            row([(k[i], 1)], lines[i, 2], 0.08 + 0.1 * d[i], True, "line")
            line_node[k[i]] = True
    dbg["line node"] = line_node
    dbg["lines used"] = len(lines)
    if not any(robust):
        dbg["case"] = "nothing told"
        return {"xy": xy, "z": None, "tree": tree}
    a, b = np.array(sorted(joined), int).reshape(-1, 2).T
    ncomp, part = connected_components(sparse.coo_matrix((np.ones(len(a)), (a, b)), (len(xy), len(xy))), directed=False)
    told = np.zeros(len(xy), bool)
    told[[c for c, w in zip(cols, rows) if robust[w]]] = True
    sure = np.isin(part, part[told])
    dbg["part"], dbg["told"], dbg["sure"] = part, told, sure
    shape = (lambda: (len(want), len(xy)))
    weight = np.ones(len(want))

    def solve(weight):
        A = sparse.csr_matrix((vals, (rows, cols)), shape())
        W = sparse.diags(weight / np.array(sig) ** 2)
        z = spsolve((A.T @ W @ A + 1e-9 * sparse.eye(len(xy))).tocsc(), A.T @ (W @ np.array(want)))
        return np.atleast_1d(z), (A @ z - want) / np.array(sig)
    for turn in range(8):
        z, away = solve(weight)
        weight = np.where(robust, 1 / (1 + (away / 2) ** 2) ** (0.5 if turn < 3 else 1.0), 1.0)
    dbg["z robust"] = z.copy()
    p, h = edges
    d, k = tree.query(p, distance_upper_bound=1.5) if len(p) else (np.zeros(0), np.zeros(0, int))
    flush = np.zeros(len(xy), bool)
    for i in np.flatnonzero(np.isfinite(d)):
        if abs(z[k[i]] - h[i]) < FLUSH:
            row([(k[i], 1)], h[i], 0.05 + 0.1 * d[i], False, "edge")
            flush[k[i]] = True
    dbg["edge node"] = flush
    weight = np.r_[weight, np.ones(len(want) - len(weight))]
    z, away = solve(weight)
    dbg["z"] = z.copy()
    dbg["case"] = "fit"
    dbg["sys"] = {"rows": np.array(rows, np.int32), "cols": np.array(cols, np.int32), "vals": np.array(vals, np.float32),
                  "want": np.array(want), "sig": np.array(sig), "robust": np.array(robust), "kind": np.array(kind), "weight": weight.copy()}
    # weights of lidar/line rows per node (min), to see what IRLS rejected
    wl = np.full(len(xy), np.nan)
    rr = np.array(rows)
    cc = np.array(cols)
    kk = np.array(kind)
    for w_i in np.flatnonzero(np.isin(kk, ["lidar", "line", "patch"])):
        pass
    by_row = {}
    for r_, c_ in zip(rr, cc):
        by_row.setdefault(r_, c_)
    for r_ in range(len(kind)):
        if kind[r_] in ("lidar", "line", "patch"):
            c_ = by_row[r_]
            wl[c_] = weight[r_] if np.isnan(wl[c_]) else min(wl[c_], weight[r_])
    dbg["min weight"] = wl
    if not sure.all():
        xy, z = xy[sure], z[sure]
        tree, index = cKDTree(xy), {(int(a), int(b)): k for k, (a, b) in enumerate(xy)}
    return {"xy": xy, "z": z, "tree": tree, "index": index}


_init = G.Land.__init__


def __init__(self, regions, lidar, lines, over, edges, under=(), walls=None, dark=None, patches=None, tubes=None):
    self._dbg = []
    self._args = {"regions": [shapely.to_wkb(g) for g in regions], "over": shapely.to_wkb(over),
                  "dark": shapely.to_wkb(dark if dark is not None else over),
                  "walls": shapely.to_wkb(walls) if walls is not None else None,
                  "tubes": shapely.to_wkb(tubes) if tubes is not None else None,
                  "whose": [p.__defaults__[0] for p in patches] if patches else None,
                  "under": [shapely.to_wkb(p) for p, _ in under]}
    _init(self, regions, lidar, lines, over, edges, under, walls, dark, patches, tubes)


def go(args):
    key, outdir = args
    from . import pinned as PN
    from .. import build as B
    G.Land._fit = _fit
    G.Land.__init__ = __init__
    outdir = Path(outdir)
    captured = {}
    orig_sw = B.solve_window

    def sw(*a, **k):
        r = orig_sw(*a, **k)
        captured["land"] = {"dbg": r.land._dbg, "args": r.land._args}
        captured["faces"] = {"shapes": [shapely.to_wkb(s) for s in r.faces.shapes], "walls": shapely.to_wkb(r.faces.walls)}
        captured["regions"] = [shapely.to_wkb(g) for g in r.regions]
        return r
    B.solve_window = sw
    PN._write = lambda key_, full, rec: None
    t0 = time.perf_counter()
    rec = PN.solve(key, full=True)
    rec = {k: v for k, v in rec.items() if k not in ("owned", "profiles", "calls", "crossings")}
    rec["probe"] = captured
    rec["probe s"] = round(time.perf_counter() - t0, 1)
    (outdir / f"{key}.land.pkl").write_bytes(pickle.dumps(rec, protocol=5))
    return key, rec.get("status"), rec["probe s"]


if __name__ == "__main__":
    from multiprocessing import Pool
    outdir = sys.argv[1]
    jobs = 4
    keys = [a for a in sys.argv[2:] if not a.startswith("--")]
    if "--jobs" in sys.argv:
        jobs = int(sys.argv[sys.argv.index("--jobs") + 1])
        keys = [k for k in keys if k != str(jobs)]
    with Pool(jobs, maxtasksperchild=1) as pool:
        for res in pool.imap_unordered(go, [(k, outdir) for k in keys]):
            print(*res, flush=True)
