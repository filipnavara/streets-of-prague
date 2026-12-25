"""The whole-surface check: a report on V3's solved surface against the built map's (V1), never
an input of the solver or of the checker.

    python -m terrain3_compare.surface_check v1 --set SET --out DIR [--batch 25]
    python -m terrain3_compare.surface_check run --set SET --mesh MESHDIR --v1 DIR --out DIR [--jobs 12]
    python -m terrain3_compare.surface_check summary DIR [DIR ...] [--json OUT]
    python -m terrain3_compare.surface_check sample --set SET --mesh MESHDIR --out DIR [--n 6] [--run]

SET: 300 (the census), fresh (G1's 100), squares (the 56 station squares), regions (R1 and R2),
or tiles:i_j,... MESHDIR holds each unit's kept solve (<key>.pkl, as the census and area tools
solve it: {"r": the solve, "extra": {...}}).

`v1` reads the built map's own surface (public/data/praha_now, V1) where the game stands on it:
each unit is loaded in the game with `nosolved` (scripts/scene.mjs, surface_v1.js) and, at the
middle of every CELL cell, the ground (world.terrainAt), the open water's level (world.waterAt,
terrainAt on the water's side) and every bridge or tunnel level the tile has there
(world.levelAt). That is what the game itself builds from the tile files (the height lattice,
the tin meshes, their fits and the levels), read through the game, not rebuilt here.

`run` reports, per unit:

1. Surface. V3's ground (the floor one stands on at level 0, payload.ground_floor: what the
   game gets) minus V1's ground, per cell. Every 8-connected patch of cells more than OFF apart
   (each sign on its own) with its area, signed max and median, centroid, and two other signals'
   votes: open-ground LiDAR (never on or under a deck, a roof, a building, cover, a tunnel's way
   or water: expect.lidar_open, OSM's bridge and water outlines, V1's and V3's decks) and,
   where its nodes are cached (R1, R2), the photo mesh (the ground under the mesh's top, as
   photo_judge reads it; shut only where something stands over the ground: a building, a level
   of V1's, a deck of V3's, a bridge, water, not round them: `photo_shut`). A signal sides with
   a surface where it reads at least SEEN of the patch's cells (MIN_SEEN at least), the median
   distance to that surface is within AGREE and the other surface is at least AGREE further.
   V3's open land is fitted to that same LiDAR, so LiDAR on V3 is no evidence (circular); LiDAR
   counts only against V3. The photo mesh ranks where it votes (`verdict`):
     photo V1: "likely V3 fault" if LiDAR is with V1 too, else "V3 fault (photo)";
     photo V3: "V1 fault (photo)", or "signals disagree" if LiDAR is with V1;
     no photo vote: LiDAR with V1 "V3 fault? (LiDAR only)", LiDAR with V3 "LiDAR fits V3
     (circular)"; a signal near neither "neither surface"; none "unverified".
   And, whatever V1 does (`flags`): "V3 off both" where V3 is more than FAR from every signal
   that reads the patch (told by which: photo+lidar, photo, lidar), "photo with V1" where the
   photo mesh is within NEAR of V1 and V3 more than FAR from it. Each patch has its misplaced
   volume (m3, the sum of |V3 - V1| over its cells): the summary's "worst 30" are by it.
2. Levels. Every bridge or tunnel level V1 has (each connected piece of it) must have a V3 floor
   (of any level, or the ground) within LEVEL_TOL of it at the same cell: the cells where none
   is, as connected pieces of at least MIN_MISSING m2, with their length, V1's height, the
   nearest V3 floor there and the OSM ways (bridge, tunnel, covered, layer) over them. And every
   OSM bridge way (footbridges too) at STATION steps: where V1 has a deck within a cell of it, a
   V3 floor within a cell and LEVEL_TOL of that deck; stretches of MIN_STRETCH or more without
   one are listed with the way's id and tags. A bridge way V1 has no deck under is told
   ("not judged"), not judged.
   Each piece of a V1 level is told by what V1 has there (`level_class`): a deck as "road
   bridge", "rail bridge", "footbridge" or "other deck" (no bridge way: a survey deck) by the
   bridge ways over it; an underground level as "building basement" (half of it or more inside
   a building: V1's tunnel levels in buildings are not necessarily floors), else by its tunnel
   ways "road tunnel", "metro/rail tunnel", "service tunnel", "foot tunnel", or "unknown". The
   summary's inventory has V1's area and the missing area of each. A missing bridge stretch is
   told by its way the same way.
3. Water. V3's ground over the map's open water (the game's, which is OSM's water with the weirs
   cleared) more than WATER_ABOVE above the water's level, as patches; and OSM water outlines'
   cells the game has no water on, counted.

`sample` draws N places of each set (seed SEED) and writes, for each, a test map of its one tile
from the kept solve (payload.write) and a t.look script for V3 (that map) and V1 (`nosolved`):
top-down and eye-height views. With --run it runs them (scene.mjs), one at a time.

Nothing here judges a route or replaces the checker; it is the whole surface, as a report.
"""
import argparse
import collections
import json
import pickle
import random
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import shapely
from scipy import ndimage

CELL = 2.0          # m: the grid the surfaces are compared on
OFF = 2.0           # m: V3 this far from V1 is a patch
AGREE = 1.0         # m: a signal sides with a surface this near it, and at least this nearer than the other
SEEN = 0.2          # share of a patch's cells a signal must read to vote
MIN_SEEN = 3        # and at least this many cells
UNDER = 2.0         # m: the photo mesh this far above the higher surface is a tree, a roof or a vehicle (photo.UNDER)
PHOTO_LOW = 20      # percentile of the mesh cells left: the ground beside what stands lower than UNDER (photo_judge.LOW)
PHOTO_SEEN = 0.5    # share of a cell's mesh cells that must be left
PHOTO_CELL = 0.25   # m: photo.top's grid
LEVEL_TOL = 1.0     # m: a V3 floor this near a V1 level is that level
MIN_MISSING = 8.0   # m2: a missing piece of a level smaller than this is not listed (counted)
STATION = 1.0       # m along an OSM bridge way
MIN_STRETCH = 3.0   # m: a bridge way's stretch without its deck shorter than this is not listed (counted)
WATER_ABOVE = 0.5   # m over the water's level
FAR = 2.0           # m: V3 this far from a signal is off it ("V3 off both", "photo with V1")
NEAR = 1.0          # m: the photo mesh this near V1 is with it ("photo with V1")
WORST = 30          # the worst patches listed in the summary
BASEMENT = 0.5      # share of an underground level's piece inside buildings that makes it a basement
CAR_HW = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street",
          "service", "busway", "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link", "road"}  # structures.CAR_HW
FOOT_HW = {"footway", "path", "pedestrian", "steps", "cycleway", "bridleway", "corridor", "track"}
RAILS = {"rail", "tram", "subway", "light_rail", "narrow_gauge", "monorail", "funicular", "preserved"}
DECK_CLASSES = ("road bridge", "rail bridge", "footbridge", "other deck")
UNDER_CLASSES = ("road tunnel", "metro/rail tunnel", "service tunnel", "foot tunnel", "building basement", "unknown")
SEED = 20261224
FLOORS = ("ballast", "asphalt", "paving", "grass", "earth", "stairs", "bed")  # what is stood on (payload.FLOORS, and the rail bed)
V1_LEVELS = (-4, -3, -2, -1, 1, 2, 3, 4, 5, 6)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


# --- grids ----------------------------------------------------------------------------------

def shape(box, cell=CELL):
    return int(round((box[2] - box[0]) / cell)), int(round((box[3] - box[1]) / cell))


def centres(box, cell=CELL):
    nx, ny = shape(box, cell)
    return np.meshgrid(box[0] + (np.arange(nx) + 0.5) * cell, box[1] + (np.arange(ny) + 0.5) * cell)


def hits(t, box, cell=CELL, chunk=4_000_000):
    """(flat cell index, z) of every triangle over every cell middle of a box (rows north)."""
    x0, y0 = box[0], box[1]
    nx, ny = shape(box, cell)
    t = np.asarray(t, float).reshape(-1, 3, 3)
    if not len(t):
        return np.empty(0, np.int64), np.empty(0)
    u, v, z = (t[:, :, 0] - x0) / cell - 0.5, (t[:, :, 1] - y0) / cell - 0.5, t[:, :, 2]
    i0, i1 = np.maximum(np.ceil(u.min(1)), 0).astype(np.int64), np.minimum(np.floor(u.max(1)), nx - 1).astype(np.int64)
    j0, j1 = np.maximum(np.ceil(v.min(1)), 0).astype(np.int64), np.minimum(np.floor(v.max(1)), ny - 1).astype(np.int64)
    d = (u[:, 1] - u[:, 0]) * (v[:, 2] - v[:, 0]) - (u[:, 2] - u[:, 0]) * (v[:, 1] - v[:, 0])
    w, h = i1 - i0 + 1, j1 - j0 + 1
    keep = np.flatnonzero((w > 0) & (h > 0) & (np.abs(d) > 1e-9))
    n = w[keep] * h[keep]
    ends = np.cumsum(n)
    idx, zs = [np.empty(0, np.int64)], [np.empty(0)]
    start = 0
    while start < len(keep):
        stop = max(int(np.searchsorted(ends, (ends[start - 1] if start else 0) + chunk, "right")), start + 1)
        k, m = keep[start:stop], n[start:stop]
        f = np.repeat(k, m)
        r = np.arange(m.sum()) - np.repeat(np.cumsum(m) - m, m)
        x, y = i0[f] + r % w[f], j0[f] + r // w[f]
        du, dv = x - u[f, 0], y - v[f, 0]
        p = (du * (v[f, 2] - v[f, 0]) - (u[f, 2] - u[f, 0]) * dv) / d[f]
        q = ((u[f, 1] - u[f, 0]) * dv - du * (v[f, 1] - v[f, 0])) / d[f]
        ok = (p >= -1e-6) & (q >= -1e-6) & (p + q <= 1 + 1e-6)
        f, p, q = f[ok], p[ok], q[ok]
        idx.append(y[ok] * nx + x[ok])
        zs.append(z[f, 0] + p * (z[f, 1] - z[f, 0]) + q * (z[f, 2] - z[f, 0]))
        start = stop
    return np.concatenate(idx), np.concatenate(zs)


def top(t, box, cell=CELL):
    """The highest triangle over each cell middle (NaN where none)."""
    nx, ny = shape(box, cell)
    i, z = hits(t, box, cell)
    out = np.full(nx * ny, -np.inf)
    np.maximum.at(out, i, z)
    out[~np.isfinite(out)] = np.nan
    return out.reshape(ny, nx)


def top_of(hit_i, hit_z, shp):
    """The highest hit in each cell of a grid of shape shp (NaN where none)."""
    out = np.full(shp[0] * shp[1], -np.inf)
    np.maximum.at(out, hit_i, hit_z)
    out[~np.isfinite(out)] = np.nan
    return out.reshape(shp)


def nearest_floor(hit_i, hit_z, want, n):
    """For each cell, the V3 floor height nearest `want` (flat, NaN where want is NaN or no floor)."""
    best = np.full(n, np.inf)
    val = np.full(n, np.nan)
    ok = np.isfinite(want[hit_i])
    i, z = hit_i[ok], hit_z[ok]
    d = np.abs(z - want[i])
    order = np.lexsort((d, i))  # by cell, nearest first
    i, z, d = i[order], z[order], d[order]
    first = np.r_[True, i[1:] != i[:-1]]
    best[i[first]] = d[first]
    val[i[first]] = z[first]
    return val, best


# --- signals --------------------------------------------------------------------------------

def lidar_at(lidar, X, Y):
    """Bilinear LiDAR at points from its 1 m grid ({"x0", "y0", "z"[rows north]}): NaN unless
    all four nodes are finite."""
    z = np.asarray(lidar["z"], float)
    u, v = X - lidar["x0"], Y - lidar["y0"]
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    inside = (i >= 0) & (j >= 0) & (i + 1 < z.shape[1]) & (j + 1 < z.shape[0])
    out = np.full(X.shape, np.nan)
    i, j, fu, fv = i[inside], j[inside], (u - np.floor(u))[inside], (v - np.floor(v))[inside]
    out[inside] = (z[j, i] * (1 - fu) + z[j, i + 1] * fu) * (1 - fv) + (z[j + 1, i] * (1 - fu) + z[j + 1, i + 1] * fu) * fv
    return out


def photo_ground(fine, high, sub):
    """The photo mesh's ground in each cell from its top on a grid `sub` times finer (`fine`,
    rows north): of the fine cells no more than UNDER above `high` (the higher surface's
    height in the cell), the PHOTO_LOW-th percentile, where at least PHOTO_SEEN of them are left
    (NaN elsewhere)."""
    ny, nx = high.shape
    f = np.asarray(fine, float)[:ny * sub, :nx * sub]
    if f.shape != (ny * sub, nx * sub):
        f = np.pad(f, ((0, ny * sub - f.shape[0]), (0, nx * sub - f.shape[1])), constant_values=np.nan)
    b = f.reshape(ny, sub, nx, sub).transpose(0, 2, 1, 3).reshape(ny, nx, sub * sub)
    b = np.where(np.isfinite(b) & (b - high[:, :, None] <= UNDER), b, np.nan)
    left = np.isfinite(b).sum(2)
    out = np.full((ny, nx), np.nan)
    ok = left >= PHOTO_SEEN * sub * sub
    if ok.any():
        out[ok] = np.nanpercentile(b[ok], PHOTO_LOW, axis=1)
    return out


def side(v3, v1, ref, cells):
    """Which surface a signal sides with over a patch (arrays of its cells; ref NaN where the
    signal is not read): (vote, cells read, median |V3 - ref|, median |V1 - ref|). vote: "V3",
    "V1", "neither" (it is within AGREE of neither), "unclear" (near both, or too close to
    call), or None (it reads too few cells)."""
    ok = np.isfinite(ref) & np.isfinite(v3) & np.isfinite(v1)
    n = int(ok.sum())
    if n < max(MIN_SEEN, SEEN * cells):
        return None, n, None, None
    e3, e1 = float(np.median(np.abs(v3[ok] - ref[ok]))), float(np.median(np.abs(v1[ok] - ref[ok])))
    if e3 <= AGREE and e1 >= e3 + AGREE:
        vote = "V3"
    elif e1 <= AGREE and e3 >= e1 + AGREE:
        vote = "V1"
    elif e3 > AGREE and e1 > AGREE:
        vote = "neither"
    else:
        vote = "unclear"
    return vote, n, round(e3, 2), round(e1, 2)


def verdict(lidar, photo):
    """What two signals' votes say of a patch. The photo mesh ranks; LiDAR counts only against
    V3, since V3's open land is fitted to it (LiDAR on V3 is circular)."""
    if photo == "V1":
        return "likely V3 fault" if lidar == "V1" else "V3 fault (photo)"
    if photo == "V3":
        return "signals disagree" if lidar == "V1" else "V1 fault (photo)"
    if lidar == "V1":
        return "V3 fault? (LiDAR only)"
    if lidar == "V3":
        return "LiDAR fits V3 (circular)"
    if "neither" in (lidar, photo) or "unclear" in (lidar, photo):
        return "neither surface"
    return "unverified"


def flags(lidar, photo):
    """Whatever V1 does: (flags, which signals V3 is off). lidar, photo: `side`'s answers. "V3
    off both": V3 more than FAR from every signal that reads the patch (one at least); "photo
    with V1": the photo mesh within NEAR of V1 and V3 more than FAR from it."""
    out, by = [], None
    read = [(n, s) for n, s in (("photo", photo), ("lidar", lidar)) if s[2] is not None]
    if read and all(s[2] > FAR for _, s in read):
        out.append("V3 off both")
        by = "+".join(n for n, _ in read)
    if photo[2] is not None and photo[3] <= NEAR and photo[2] > FAR:
        out.append("photo with V1")
    return out, by


# --- the three parts --------------------------------------------------------------------------

def components(mask):
    """8-connected parts of a bool grid: (labels, count)."""
    return ndimage.label(mask, structure=np.ones((3, 3), int))


def extent(cells_xy, cell=CELL):
    """The long side of the smallest rotated rectangle round a set of cell middles (m), at least a cell."""
    if len(cells_xy) < 3:
        return cell * len(cells_xy)
    r = shapely.MultiPoint(cells_xy).minimum_rotated_rectangle
    if r.geom_type != "Polygon":
        return float(r.length) + cell
    c = np.asarray(r.exterior.coords)
    return float(max(np.hypot(*(c[1] - c[0])), np.hypot(*(c[2] - c[1])))) + cell


def surface_patches(v3, v1, box, lidar=None, photo=None, cell=CELL, lonlat=None, water=None, under=None):
    """Part 1. v3, v1: grids of the ground (NaN where none); lidar, photo: the two signals' ground
    on the same grid (NaN where not read); water: the map's open water (a bool grid), judged by
    part 3 and left out here (V1's ground there is the water's surface, V3's the bed); under:
    {name: bool grid} of what stands over the ground, each patch tells its share of each. The
    patches more than OFF apart, largest first."""
    X, Y = centres(box, cell)
    d = v3 - v1
    if water is not None:
        d = np.where(water, np.nan, d)
    out = []
    for sign in (1, -1):
        lab, n = components(np.isfinite(d) & (sign * d > OFF))
        for k in range(1, n + 1):
            m = lab == k
            dd = d[m]
            worst = dd[np.argmax(np.abs(dd))]
            cx, cy = float(X[m].mean()), float(Y[m].mean())
            p = {"cells": int(m.sum()), "m2": round(float(m.sum() * cell * cell), 1), "max": round(float(worst), 2),
                 "median": round(float(np.median(dd)), 2), "x": round(cx, 1), "y": round(cy, 1),
                 "v3 median": round(float(np.median(v3[m])), 2), "v1 median": round(float(np.median(v1[m])), 2),
                 "length": round(extent(np.column_stack([X[m], Y[m]]), cell), 1)}
            if lonlat:
                lon, lat = lonlat(cx, cy)
                p["at"] = [round(lat, 6), round(lon, 6)]
            lv = side(v3[m], v1[m], lidar[m] if lidar is not None else np.full(m.sum(), np.nan), m.sum())
            pv = side(v3[m], v1[m], photo[m] if photo is not None else np.full(m.sum(), np.nan), m.sum())
            p["lidar"] = {"vote": lv[0], "cells": lv[1], "|v3-l|": lv[2], "|v1-l|": lv[3]}
            p["photo"] = {"vote": pv[0], "cells": pv[1], "|v3-m|": pv[2], "|v1-m|": pv[3]}
            p["verdict"] = verdict(lv[0], pv[0])
            p["flags"], by = flags(lv, pv)
            if by:
                p["off both by"] = by
            p["m3"] = round(float(np.abs(dd).sum() * cell * cell), 1)
            if under:
                p["under"] = {k: round(float(g[m].mean()), 2) for k, g in under.items()}
            out.append(p)
    return sorted(out, key=lambda p: -p["m2"])


def deck_vote(v3, v1, mesh):
    """Which height of a deck the photo mesh's top sides with (arrays over a piece's cells; v3
    NaN where V3 has no floor there): `side`'s vote, or where V3 has none, "V1" if the mesh is
    within AGREE of V1's deck, "neither" if it is not, None if it reads too few cells."""
    ok = np.isfinite(mesh) & np.isfinite(v1)
    if np.isfinite(v3[ok]).sum() >= max(MIN_SEEN, SEEN * len(v1)):
        return side(v3, v1, mesh, len(v1))[0]
    if ok.sum() < max(MIN_SEEN, SEEN * len(v1)):
        return None
    return "V1" if np.median(np.abs(v1[ok] - mesh[ok])) <= AGREE else "neither"


def is_deck_way(t):
    return t.get("bridge", "no") != "no" or way_layer(t) > 0


def is_tunnel_way(t):
    return t.get("tunnel", "no") not in ("no", "building_passage") or (way_layer(t) < 0 and t.get("tunnel") != "building_passage")


def way_class(t):
    """What a way is: "road", "rail", "foot" or None."""
    if t.get("highway") in CAR_HW:
        return "road"
    if t.get("railway") in RAILS:
        return "rail"
    if t.get("highway") in FOOT_HW:
        return "foot"
    return None


def level_class(level, tags, inside_share=0.0):
    """What a piece of a V1 level is, by the tags of the ways over it (bridge ways for a deck,
    tunnel ways underground) and its share inside buildings."""
    kinds = {way_class(t) for t in tags}
    if level > 0:
        return "road bridge" if "road" in kinds else "rail bridge" if "rail" in kinds else "footbridge" if "foot" in kinds else "other deck"
    if inside_share >= BASEMENT:
        return "building basement"
    if any(way_class(t) == "road" and t.get("highway") != "service" for t in tags):
        return "road tunnel"
    return "metro/rail tunnel" if "rail" in kinds else "service tunnel" if "road" in kinds else "foot tunnel" if "foot" in kinds else "unknown"


def way_cells(ways, box, cell=CELL, keep=lambda t: True):
    """[(tags, flat cell indices)] of the ways `keep` takes: the cells their lines pass, and the
    cells round those (a cell's reach either side)."""
    nx, ny = shape(box, cell)
    out = []
    for w in ways:
        if len(w["pts"]) < 2 or not keep(w["tags"]):
            continue
        line = shapely.LineString(np.asarray(w["pts"], float)[:, :2])
        s = np.arange(0.0, line.length + cell / 4, cell / 4)
        xy = shapely.get_coordinates(shapely.line_interpolate_point(line, s))
        c, r = np.floor((xy[:, 0] - box[0]) / cell).astype(int), np.floor((xy[:, 1] - box[1]) / cell).astype(int)
        m = np.zeros((ny, nx), bool)
        ok = (c >= 0) & (c < nx) & (r >= 0) & (r < ny)
        if not ok.any():
            continue
        m[r[ok], c[ok]] = True
        m = ndimage.binary_dilation(m, structure=np.ones((3, 3), bool))
        out.append((w["tags"], np.flatnonzero(m)))
    return out


def missing_levels(v1_levels, hit_i, hit_z, box, cell=CELL, ways=(), lonlat=None, photo=None, inside=None):
    """Part 2a. v1_levels: {level: grid of its height (NaN off it)}; hit_i, hit_z: every V3 floor
    over every cell. The pieces of V1's levels with no V3 floor within LEVEL_TOL, and the totals.
    photo: a callable giving the photo mesh's top (as photo_ground reads it) under a grid of
    heights, or None; a piece over the ground gets its vote (`deck_vote`). inside: a bool grid
    of the cells inside buildings. Each connected piece of a V1 level is told by `level_class`;
    the totals have each class's area ("class <c> m2") and missing area ("class <c> missing m2"),
    and each missing piece the class of the piece of V1's level it is in."""
    X, Y = centres(box, cell)
    n = X.size
    out, totals = [], collections.Counter()
    decks = way_cells(ways, box, cell, is_deck_way)
    tunnels = way_cells(ways, box, cell, is_tunnel_way)
    for level, h in sorted(v1_levels.items()):
        h = np.asarray(h, float)
        if not np.isfinite(h).any():
            continue
        near, dist = nearest_floor(hit_i, hit_z, h.ravel(), n)
        near, dist = near.reshape(h.shape), dist.reshape(h.shape)
        on = np.isfinite(h)
        miss = on & ~(dist <= LEVEL_TOL)
        totals[f"level {level} m2"] += float(on.sum() * cell * cell)
        totals[f"level {level} missing m2"] += float(miss.sum() * cell * cell)
        whole, kw = components(on)
        flat_whole = whole.ravel()
        over = collections.defaultdict(list)
        for tags, idx in (decks if level > 0 else tunnels):
            for q in np.unique(flat_whole[idx]):
                if q:
                    over[int(q)].append(tags)
        cls = {}
        for q in range(1, kw + 1):
            m = whole == q
            share = float(inside[m].mean()) if inside is not None else 0.0
            cls[q] = level_class(level, over.get(q, []), share)
            totals[f"class {cls[q]} m2"] += float(m.sum() * cell * cell)
            totals[f"class {cls[q]} missing m2"] += float((m & miss).sum() * cell * cell)
        lab, k = components(miss)
        for q in range(1, k + 1):
            m = lab == q
            a = float(m.sum() * cell * cell)
            if a < MIN_MISSING:
                totals["small pieces"] += 1
                continue
            cx, cy = float(X[m].mean()), float(Y[m].mean())
            piece = shapely.MultiPoint(np.column_stack([X[m], Y[m]])).buffer(cell * 0.75)
            off = near[m] - h[m]
            p = {"level": int(level), "class": cls[int(np.bincount(whole[m]).argmax())], "m2": round(a, 1),
                 "length": round(extent(np.column_stack([X[m], Y[m]]), cell), 1),
                 "v1 median": round(float(np.median(h[m])), 2), "x": round(cx, 1), "y": round(cy, 1),
                 "v3 nearest floor off (median)": round(float(np.nanmedian(off)), 2) if np.isfinite(off).any() else None,
                 "v3 floor share": round(float(np.isfinite(off).mean()), 2),
                 "ways": sorted({w["id"] for w in ways if len(w["pts"]) > 1 and shapely.LineString(w["pts"][:, :2]).intersects(piece)
                                 and any(w["tags"].get(t, "no") != "no" for t in ("bridge", "tunnel", "covered", "layer"))})}
            tags = {w["id"]: w["tags"] for w in ways}
            p["what"] = sorted({" ".join(f"{k}={tags[i][k]}" for k in ("highway", "railway", "bridge", "tunnel", "covered", "layer", "name") if k in tags[i]) for i in p["ways"]})[:6]
            if photo is not None and level > 0:
                M = photo(np.fmax(h, near))
                p["photo"] = deck_vote(near[m], h[m], M[m])
            if lonlat:
                lon, lat = lonlat(cx, cy)
                p["at"] = [round(lat, 6), round(lon, 6)]
            out.append(p)
    return sorted(out, key=lambda p: -p["m2"]), dict(totals)


def way_layer(tags):
    try:
        return int(float(str(tags.get("layer", "0")).split(";")[0]))
    except ValueError:
        return 0


def bridge_stretches(ways, hit_i, hit_z, v1_levels, box, cell=CELL, lonlat=None, photo=None):
    """Part 2b. Each OSM bridge way at STATION steps inside the box: where V1 has a deck (a level
    over 0) within a cell, is there a V3 floor within a cell and LEVEL_TOL of it? Stretches of
    MIN_STRETCH or more without one, and the totals. photo: as for `missing_levels`; each stretch
    gets the mesh's vote at its stations' cells."""
    nx, ny = shape(box, cell)
    decks = {L: np.asarray(h, float) for L, h in v1_levels.items() if L > 0}
    M = None
    if photo is not None and decks:
        hi_ = np.fmax.reduce([h for h in decks.values()])
        M = photo(np.fmax(hi_, top_of(hit_i, hit_z, (ny, nx))))
    order = np.argsort(hit_i, kind="stable")
    hi, hz = hit_i[order], hit_z[order]
    out, totals = [], collections.Counter()
    clip = shapely.box(*box)
    for w in ways:
        t = w["tags"]
        if t.get("bridge", "no") == "no" or len(w["pts"]) < 2 or not (t.get("highway") or t.get("railway")):
            continue
        line = shapely.LineString(w["pts"][:, :2]).intersection(clip)
        for part in shapely.get_parts(line):
            if part.geom_type != "LineString" or part.length < STATION:
                continue
            s = np.arange(STATION / 2, part.length, STATION)
            pts = shapely.get_coordinates(shapely.line_interpolate_point(part, s))
            status = []
            for x, y in pts:
                c, r = int((x - box[0]) // cell), int((y - box[1]) // cell)
                rs, cs = slice(max(r - 1, 0), min(r + 2, ny)), slice(max(c - 1, 0), min(c + 2, nx))
                want = [h[rs, cs] for L, h in sorted(decks.items(), key=lambda kv: (kv[0] != way_layer(t), kv[0]))]
                want = [v[np.isfinite(v)] for v in want]
                want = next((v for v in want if len(v)), None)
                if want is None:
                    status.append((None, np.nan))
                    continue
                ref = float(np.median(want))
                rr, cc = np.meshgrid(np.arange(ny)[rs], np.arange(nx)[cs], indexing="ij")
                zs = [hz[np.searchsorted(hi, k, "left"):np.searchsorted(hi, k, "right")] for k in (rr * nx + cc).ravel()]
                zs = np.concatenate(zs) if zs else np.empty(0)
                d = np.abs(zs - ref)
                mz = M[r, c] if M is not None and 0 <= r < ny and 0 <= c < nx else np.nan
                status.append((bool(len(d) and d.min() <= LEVEL_TOL), ref, float(zs[np.argmin(d)] - ref) if len(d) else np.nan, mz))
            totals["bridge m"] += len(status) * STATION
            totals["not judged m"] += sum(st[0] is None for st in status) * STATION
            totals["deck m"] += sum(st[0] is True for st in status) * STATION
            totals["missing m"] += sum(st[0] is False for st in status) * STATION
            run = []
            for q, st in enumerate(status + [(True, 0.0, 0.0, np.nan)]):
                if st[0] is False:
                    run.append(q)
                    continue
                if run:
                    length = len(run) * STATION
                    if length >= MIN_STRETCH:
                        mid = pts[run[len(run) // 2]]
                        offs = [status[i][2] for i in run if np.isfinite(status[i][2])]
                        p = {"way": w["id"], "class": level_class(1, [t]), "m": round(length, 1), "v1 deck": round(float(np.median([status[i][1] for i in run])), 2),
                             "v3 nearest floor off (median)": round(float(np.median(offs)), 2) if offs else None,
                             "x": round(float(mid[0]), 1), "y": round(float(mid[1]), 1),
                             "tags": {k: t[k] for k in ("highway", "railway", "bridge", "layer", "name", "footway") if k in t}}
                        if lonlat:
                            lon, lat = lonlat(*mid)
                            p["at"] = [round(lat, 6), round(lon, 6)]
                        if M is not None:
                            v1d = np.array([status[i][1] for i in run])
                            v3d = np.array([status[i][1] + status[i][2] for i in run])
                            p["photo"] = deck_vote(v3d, v1d, np.array([status[i][3] for i in run]))
                        out.append(p)
                    else:
                        totals["short stretches"] += 1
                    run = []
    return sorted(out, key=lambda p: -p["m"]), dict(totals)


def water_patches(v3, water, box, cell=CELL, lonlat=None, v1=None, photo=None):
    """Part 3. v3: V3's ground; water: the water's level where the map has open water (NaN
    elsewhere). The patches of V3 ground more than WATER_ABOVE above it. photo: the photo
    mesh's ground on the grid (NaN where not read): each patch gets its vote, "water" (the mesh
    on the water's level: V3's ground is the fault) or "V3" (on V3's ground: the map's water is)."""
    X, Y = centres(box, cell)
    d = v3 - water
    lab, n = components(np.isfinite(d) & (d > WATER_ABOVE))
    out = []
    for k in range(1, n + 1):
        m = lab == k
        cx, cy = float(X[m].mean()), float(Y[m].mean())
        p = {"m2": round(float(m.sum() * cell * cell), 1), "max": round(float(d[m].max()), 2), "median": round(float(np.median(d[m])), 2),
             "water": round(float(np.median(water[m])), 2), "x": round(cx, 1), "y": round(cy, 1),
             "length": round(extent(np.column_stack([X[m], Y[m]]), cell), 1)}
        if v1 is not None:
            dv = (v1 - water)[m]
            p["v1 above water (median)"] = round(float(np.nanmedian(dv)), 2) if np.isfinite(dv).any() else None
        if photo is not None:
            pv = side(v3[m], water[m], photo[m], m.sum())
            p["photo"] = {"vote": {"V1": "water"}.get(pv[0], pv[0]), "cells": pv[1], "|v3-m|": pv[2], "|water-m|": pv[3]}
        if lonlat:
            lon, lat = lonlat(cx, cy)
            p["at"] = [round(lat, 6), round(lon, 6)]
        out.append(p)
    totals = {"water m2": float(np.isfinite(water).sum() * cell * cell), "v3 over water m2": float((np.isfinite(d)).sum() * cell * cell),
              "above m2": float(sum(p["m2"] for p in out))}
    return sorted(out, key=lambda p: -p["m2"]), totals


# --- V3 from a kept solve -------------------------------------------------------------------

def v3_surfaces(mesh, box, cell=CELL):
    """(ground grid, hit cells, hit heights, deck grid) of a solve's mesh over a box: the ground
    is payload.ground_floor's (level 0 and the decks that are the ground), the hits every floor
    of any level, the decks the highest floor of a level over 0."""
    t = np.asarray(mesh.t, float)
    level = np.array([-99 if l is None else l for l in mesh.level])
    kind = np.array(mesh.kind, object)[:len(level)]
    ground = np.array(getattr(mesh, "ground", [False] * len(level)), bool)[:len(level)]
    t = t[:len(level)]
    g = top(t[(level == 0) | ground], box, cell)
    floor = np.isin(kind, FLOORS) & (level != -99)
    hi, hz = hits(t[floor], box, cell)
    decks = top(t[floor & (level >= 1)], box, cell)
    return g, hi, hz, decks


# --- inputs ---------------------------------------------------------------------------------

def frame():
    from terrain3 import sources as S
    from terrain3.spikes.records import BBOX
    return S.Frame(BBOX)


def lonlat_of():
    f = frame()
    return lambda x, y: f.wgs.transform(x, y, direction="INVERSE")


def units(which):
    """[{key, set, stratum, box}] of a set."""
    from terrain3.spikes import census as CEN
    from terrain3.spikes import records as R
    index = json.loads((R.MAP / "index.json").read_text(encoding="utf-8"))
    if which == "squares":
        from terrain3_compare import area
        x0, y0, x1, y1, size = json.loads(area.SITES.read_text(encoding="utf-8"))["station"]["area"]
        return [{"key": f"{x:g}_{y:g}", "set": which, "stratum": "station", "box": [x, y, x + size, y + size]}
                for y in np.arange(y0, y1, size).tolist() for x in np.arange(x0, x1, size).tolist()]
    if which == "regions":
        from .photo_drawn import tiles as region_tiles
        return [{"key": f"{i}_{j}", "set": which, "stratum": r, "box": R.tile_box(i, j, index)} for r in ("R1", "R2") for i, j in region_tiles(r)]
    if which.startswith("tiles:"):
        return [{"key": k, "set": which, "stratum": "extra", "box": R.tile_box(*map(int, k.split("_")), index)} for k in which[6:].split(",")]
    return [{"key": k, "set": which, "stratum": s, "box": R.tile_box(*map(int, k.split("_")), index)} for k, s, _ in CEN.tiles("census" if which == "300" else "g1")]


def tiles_of(box):
    from terrain3.spikes import records as R
    index = json.loads((R.MAP / "index.json").read_text(encoding="utf-8"))
    T, (ox, oy) = index["tile"], index["origin"]
    i0, i1 = int(np.floor((box[0] + ox) / T + 1e-6)), int(np.ceil((box[2] + ox) / T - 1e-6)) - 1
    j0, j1 = int(np.floor((box[1] + oy) / T + 1e-6)), int(np.ceil((box[3] + oy) / T - 1e-6)) - 1
    return [f"{i}_{j}" for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)]


def read_v1(path):
    """The V1 sample of a unit: (ground, water level, {level: grid})."""
    z = np.load(path)
    return z["g"].astype(float), z["w"].astype(float), {int(k[1:]): z[k].astype(float) for k in z.files if k.startswith("L")}


OSM_AREAS = {"bridge outlines": [("man_made", "bridge")], "water outlines": [("natural", "water"), ("waterway", "riverbank")]}


def osm_outlines(box):
    """{"bridge outlines", "water outlines": [polygon]} of OSM areas reaching a box (map metres),
    from the city's extract (filtered once into the pipeline cache, as the land check did)."""
    import hashlib
    import os
    import tempfile
    from terrain3 import sources as S
    out = {k: [] for k in OSM_AREAS}
    pbf = S.CACHE / "osm" / "praha.osm.pbf"
    st = pbf.stat()
    pairs = sorted({kv for kvs in OSM_AREAS.values() for kv in kvs})
    tag = hashlib.sha1(repr(pairs).encode()).hexdigest()[:10]
    cache = S.CACHE / "landcheck"
    cache.mkdir(parents=True, exist_ok=True)
    only = cache / f"{pbf.name.split('.')[0]}-areas-{tag}-{st.st_size}-{int(st.st_mtime)}.osm.pbf"
    if not only.exists():
        part = only.with_suffix(f".{os.getpid()}.part.pbf")
        subprocess.run([S.OSMIUM, "tags-filter", str(pbf), *(f"wr/{k}={v}" for k, v in pairs), "-o", str(part), "--overwrite"], check=True, capture_output=True)
        os.replace(part, only)
    f = frame()
    lon, lat = f.wgs.transform([box[0], box[0], box[2], box[2]], [box[1], box[3], box[1], box[3]], direction="INVERSE")
    with tempfile.TemporaryDirectory() as tmp:
        cut, js = Path(tmp) / "cut.osm.pbf", Path(tmp) / "out.geojsonseq"
        subprocess.run([S.OSMIUM, "extract", "-s", "smart", "-b", f"{min(lon)},{min(lat)},{max(lon)},{max(lat)}", str(only), "-o", str(cut)], check=True, capture_output=True)
        subprocess.run([S.OSMIUM, "export", str(cut), "-f", "geojsonseq", "-o", str(js)], check=True, capture_output=True)
        for line in js.read_text(encoding="utf-8").splitlines():
            line = line.lstrip("\x1e").strip()
            if not line:
                continue
            feat = json.loads(line)
            tags = feat.get("properties", {})
            keys = [k for k, kvs in OSM_AREAS.items() if any(tags.get(a) == b for a, b in kvs)]
            if not keys or feat["geometry"]["type"] not in ("Polygon", "MultiPolygon"):
                continue
            g = shapely.geometry.shape(feat["geometry"])
            g = shapely.make_valid(shapely.transform(g, lambda c: np.column_stack(f.wgs.transform(c[:, 0], c[:, 1]))))
            if g.intersects(shapely.box(*box)):
                for k in keys:
                    out[k].append(g)
    return out


def shut(data, osm, X, Y, v1_levels, v3_decks):
    """Cells where no signal is read as the ground: the checker's own mask (expect.lidar_open:
    decks, roofs, buildings, anything surveyed off the ground, tunnels, covered ways, mapped
    bridges), OSM's buildings among the records' rooms, OSM's bridge outlines, V1's levels and
    V3's decks. Water is shut for LiDAR only (`water` apart). Also the cells inside a building
    (a survey building or OSM's), where the game draws the building over the ground."""
    from terrain3.expect import lidar_open
    parts, houses = [lidar_open(data)], []
    for a in data["areas"]:
        if a["kind"] == "building":
            houses.append(shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:])))
    for w in data.get("rooms", []):
        p = w["pts"][:, :2] if len(w["pts"]) else w["pts"]
        if len(p) > 3 and np.hypot(*(p[0] - p[-1])) < 0.05 and (w["tags"].get("building") or w["tags"].get("building:part") or w["tags"].get("man_made") == "bridge"):
            parts.append(shapely.make_valid(shapely.Polygon(p)).buffer(1.0))
            if w["tags"].get("building") or w["tags"].get("building:part"):
                houses.append(shapely.make_valid(shapely.Polygon(p)))
    parts += [g.buffer(1.5) for g in osm["bridge outlines"]]
    g = shapely.union_all([p for p in parts if not p.is_empty]) if parts else shapely.Polygon()
    m = shapely.contains_xy(g, X, Y) if not g.is_empty else np.zeros(X.shape, bool)
    for h in v1_levels.values():
        m |= ndimage.binary_dilation(np.isfinite(h), iterations=1)
    m |= ndimage.binary_dilation(np.isfinite(v3_decks), iterations=1)
    water = shapely.union_all(osm["water outlines"]) if osm["water outlines"] else shapely.Polygon()
    wm = shapely.contains_xy(water, X, Y) if not water.is_empty else np.zeros(X.shape, bool)
    hm = shapely.union_all(houses) if houses else shapely.Polygon()
    hm = shapely.contains_xy(hm, X, Y) if not hm.is_empty else np.zeros(X.shape, bool)
    return m, wm, hm


def photo_shut(X, Y, houses, v1_levels, v3_decks, bridges=()):
    """Cells where the photo mesh is not read as the ground: inside a building, under a level of
    V1's or a deck of V3's, inside a bridge outline. Only the cells themselves, not round them:
    the mesh is read at PHOTO_CELL and photo_ground drops what stands more than UNDER over the
    ground (a roof's edge, a deck's rim), so there is no LiDAR-style bleed to keep clear of
    (that the LiDAR mask, `shut`, keeps clear of)."""
    m = np.array(houses, bool)
    for h in v1_levels.values():
        m |= np.isfinite(h)
    m |= np.isfinite(v3_decks)
    if bridges:
        g = shapely.union_all(list(bridges))
        if not g.is_empty:
            m |= shapely.contains_xy(g, X, Y)
    return m


def read_data(box):
    from terrain3.spikes import records as R
    b = [int(np.floor(box[0])) - 4, int(np.floor(box[1])) - 4, int(np.ceil(box[2])) + 4, int(np.ceil(box[3])) + 4]
    return R.read_box(b, chosen=R.picked(b))


def photo_fine(box):
    """The photo mesh's top on photo.top's grid over a box, and the nodes not cached; None where no node is cached."""
    from . import photo as P
    t, missing = P.mesh(box, frame().crs)
    if not len(t):
        return None, missing
    return P.top(t, box), missing


def one(job):
    """The report of one unit."""
    u, mesh_dir, v1_dir = job
    t0 = time.perf_counter()
    rep = {"key": u["key"], "set": u["set"], "stratum": u["stratum"], "box": u["box"]}
    f = Path(mesh_dir) / f"{u['key']}.pkl"
    v = Path(v1_dir) / f"{u['key']}.npz"
    if not f.exists() or not v.exists():
        return {**rep, "status": "no input", "why": [str(p) for p in (f, v) if not p.exists()]}
    kept = pickle.load(f.open("rb"))
    if "error" in kept:
        return {**rep, "status": "refused", "why": kept["error"]}
    try:
        box = u["box"]
        g3, hi, hz, decks3 = v3_surfaces(kept["r"].mesh, box)
        g1, w1, levels1 = read_v1(v)
        X, Y = centres(box)
        data = read_data(box)
        osm = osm_outlines(box)
        closed, wet, inside = shut(data, osm, X, Y, levels1, decks3)
        bridges = list(osm["bridge outlines"]) + [shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:])) for a in data["areas"] if a["level"] > 0]
        bridges += [shapely.LineString(w["pts"][:, :2]).buffer(2.0) for w in data["ways"] if len(w["pts"]) > 1 and w["tags"].get("bridge", "no") != "no"]
        pclosed = photo_shut(X, Y, inside, levels1, decks3, bridges)
        L = lidar_at(data["lidar"], X, Y)
        L[closed | wet | np.isfinite(w1)] = np.nan
        fine, missing = photo_fine(box)
        sub = int(round(CELL / PHOTO_CELL))
        M = Mw = deck = None
        water = np.isfinite(w1)
        if fine is not None:
            M = photo_ground(fine, np.fmax(g3, g1), sub)
            M[pclosed | wet | water] = np.nan
            Mw = photo_ground(fine, np.fmax(g3, w1), sub)
            Mw[closed] = np.nan
            deck = lambda high: photo_ground(fine, high, sub)
        ll = lonlat_of()
        levels_over = np.zeros(g3.shape, bool)
        for h in levels1.values():
            levels_over |= np.isfinite(h)
        under = {"v1 level": levels_over, "v3 deck": np.isfinite(decks3), "building": inside, "mask": closed, "photo mask": pclosed}
        rep["surface"] = surface_patches(g3, g1, box, L, M, lonlat=ll, water=water, under=under)
        both = np.isfinite(g3) & np.isfinite(g1) & ~water
        rep["surface totals"] = {"compared m2": float(both.sum() * CELL ** 2), "no v3 ground m2": float((~np.isfinite(g3) & np.isfinite(g1)).sum() * CELL ** 2),
                                 "off m2": float((both & (np.abs(g3 - g1) > OFF)).sum() * CELL ** 2),
                                 "lidar read m2": float(np.isfinite(L).sum() * CELL ** 2), "photo read m2": float(np.isfinite(M).sum() * CELL ** 2) if M is not None else 0.0,
                                 "photo nodes missing": missing}
        rep["levels"], rep["level totals"] = missing_levels(levels1, hi, hz, box, ways=data["ways"], lonlat=ll, photo=deck, inside=inside)
        rep["bridges"], rep["bridge totals"] = bridge_stretches(data["ways"], hi, hz, levels1, box, lonlat=ll, photo=deck)
        rep["water"], rep["water totals"] = water_patches(g3, w1, box, lonlat=ll, photo=Mw)
        osm_wet = wet & ~np.isfinite(w1)
        rep["water totals"]["osm water without the map's m2"] = float(osm_wet.sum() * CELL ** 2)
        rep["status"] = "ok"
    except Exception as e:
        import traceback
        return {**rep, "status": "crashed", "why": f"{type(e).__name__}: {e}", "where": traceback.format_exc()[-1500:]}
    rep["s"] = round(time.perf_counter() - t0, 1)
    return rep


# --- the commands ---------------------------------------------------------------------------

def sample_v1(us, out, batch=25, url=None, log=print):
    """Read V1 in the game for each unit not yet read: <out>/<key>.npz."""
    import base64
    out.mkdir(parents=True, exist_ok=True)
    ll = lonlat_of()
    js = (HERE / "surface_v1.js").read_text(encoding="utf-8")
    todo = [u for u in us if not (out / f"{u['key']}.npz").exists()]
    log(f"{len(todo)} of {len(us)} units to read")
    dec = lambda s, n: np.frombuffer(base64.b64decode(s), "<f4").reshape(n)
    for a in range(0, len(todo), batch):
        part = todo[a:a + batch]
        spec = []
        for u in part:
            b = u["box"]
            lon, lat = ll((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
            spec.append({"key": u["key"], "at": [round(lat, 7), round(lon, 7)], "box": b, "tiles": tiles_of(b)})
        script = f"const UNITS={json.dumps(spec)}, CELL={CELL};\n{js}"
        cmd = ["node", str(ROOT / "scripts" / "scene.mjs"), "eval", "--fresh", "--stdin", "--extra", "&nosolved"] + (["--url", url] if url else [])
        t = time.time()
        r = subprocess.run(cmd, input=script, capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
        if r.returncode:
            log("batch failed:", r.stderr.strip()[-800:])
            continue
        try:
            res = json.loads(r.stdout[r.stdout.index("{"):])["res"]
        except Exception as e:
            log("batch unreadable:", repr(e), r.stdout[:300], r.stderr[-300:])
            continue
        for q in res:
            if q.get("missing"):
                log(q["key"], "tiles not loaded:", q["missing"])
                continue
            shp = (q["ny"], q["nx"])
            arrays = {"g": dec(q["g"], shp), "w": dec(q["w"], shp), **{f"L{k}": dec(s, shp) for k, s in q["levels"].items()}}
            np.savez_compressed(out / f"{q['key']}.npz", **arrays)
        log(f"batch {a // batch + 1}: {len(res)} units in {time.time() - t:.0f} s")


V3_SUSPECT = ("likely V3 fault", "V3 fault (photo)", "V3 fault? (LiDAR only)")


def flag_counts(patches, what=None):
    """Counts (or areas) of the flags over patches, "V3 off both" told by its signals."""
    c = collections.Counter()
    for p in patches:
        for f in p.get("flags", []):
            k = f"{f} ({p.get('off both by')})" if f == "V3 off both" else f
            c[k] += p[what] if what else 1
    return c


def classes(patches):
    """Counts of the verdicts and the flags over patches."""
    return collections.Counter(p["verdict"] for p in patches) + flag_counts(patches)


def worst_row(p):
    keep = ("unit", "set", "stratum", "at", "m2", "m3", "max", "median", "v3 median", "v1 median", "length", "lidar", "photo", "verdict", "flags", "off both by", "under")
    return {k: p[k] for k in keep if k in p}


def summarize(reports):
    """Counts and the worst places over a set of unit reports. A unit in two sets (a census tile
    that is also a region's) counts once: the first report of its key and box."""
    seen_units, kept = set(), []
    for r in reports:
        k = (r["key"], tuple(np.round(r["box"], 2)))
        if k not in seen_units:
            seen_units.add(k)
            kept.append(r)
    reports, dropped = kept, len(reports) - len(kept)
    s = {"units": len(reports), "duplicates dropped": dropped, "status": dict(collections.Counter(r["status"] for r in reports))}
    ok = [r for r in reports if r["status"] == "ok"]
    patches = [dict(p, unit=r["key"], set=r["set"], stratum=r["stratum"]) for r in ok for p in r["surface"]]
    big = lambda p, a: p["m2"] >= a
    seen = [p for p in patches if (p.get("under") or {}).get("building", 0) < 0.5]
    s["per unit"] = {}
    for r in ok:
        ps = r["surface"]
        outside = [p for p in ps if (p.get("under") or {}).get("building", 0) < 0.5 and big(p, 20)]
        c = {"all": dict(classes(ps)), ">= 20 m2": dict(classes(outside))}
        if c["all"]:
            s["per unit"][r["key"]] = c
    s["surface"] = {"patches": len(patches), "m2": round(sum(p["m2"] for p in patches)),
                    "outside buildings": {"patches": len(seen), "m2": round(sum(p["m2"] for p in seen)), ">= 20 m2": sum(big(p, 20) for p in seen),
                                          "by verdict, >= 20 m2": dict(collections.Counter(p["verdict"] for p in seen if big(p, 20)))},
                    "by size": {"< 20 m2": sum(p["m2"] < 20 for p in patches), "20-100 m2": sum(20 <= p["m2"] < 100 for p in patches), ">= 100 m2": sum(big(p, 100) for p in patches)},
                    "by verdict": dict(collections.Counter(p["verdict"] for p in patches)),
                    "by verdict, >= 20 m2": dict(collections.Counter(p["verdict"] for p in patches if big(p, 20))),
                    "compared m2": round(sum(r["surface totals"]["compared m2"] for r in ok)),
                    "off m2": round(sum(r["surface totals"]["off m2"] for r in ok)),
                    "no v3 ground m2": round(sum(r["surface totals"]["no v3 ground m2"] for r in ok)),
                    "by stratum (patches >= 20 m2)": dict(collections.Counter(p["stratum"] for p in patches if big(p, 20))),
                    "flags": {"all": dict(flag_counts(patches)), "outside buildings": dict(flag_counts(seen)),
                              "outside buildings, >= 20 m2": dict(flag_counts([p for p in seen if big(p, 20)]))},
                    "flags m2": {"all": dict(flag_counts(patches, "m2")), "outside buildings, >= 20 m2": dict(flag_counts([p for p in seen if big(p, 20)], "m2"))},
                    "classes by set, outside buildings, >= 20 m2": {k: dict(classes([p for p in seen if big(p, 20) and p["set"] == k])) for k in sorted({p["set"] for p in seen})}}
    levels = [dict(p, unit=r["key"], set=r["set"]) for r in ok for p in r["levels"]]
    lt = collections.Counter()
    for r in ok:
        lt.update(r["level totals"])
    inv = {"decks": {}, "underground": {}}
    for part, names in (("decks", DECK_CLASSES), ("underground", UNDER_CLASSES)):
        for c in names:
            if lt.get(f"class {c} m2"):
                inv[part][c] = {"v1 m2": round(lt[f"class {c} m2"]), "missing m2": round(lt.get(f"class {c} missing m2", 0)),
                                "pieces": sum(p.get("class") == c for p in levels)}
    s["levels"] = {"missing pieces": len(levels), "missing m2": round(sum(p["m2"] for p in levels)), "inventory": inv,
                   "totals": {k: round(v) for k, v in sorted(lt.items()) if not k.startswith("class ")},
                   "by level": dict(collections.Counter(p["level"] for p in levels)),
                   "decks by photo vote": dict(collections.Counter(str(p.get("photo")) for p in levels if p["level"] > 0))}
    bridges = [dict(p, unit=r["key"], set=r["set"]) for r in ok for p in r["bridges"]]
    bt = collections.Counter()
    for r in ok:
        bt.update(r["bridge totals"])
    s["bridges"] = {"missing stretches": len(bridges), "missing m": round(sum(p["m"] for p in bridges)), "totals": {k: round(v) for k, v in sorted(bt.items())},
                    "by photo vote (m)": {k: round(sum(p["m"] for p in bridges if str(p.get("photo")) == k)) for k in sorted({str(p.get("photo")) for p in bridges})},
                    "footbridge m": round(sum(p["m"] for p in bridges if p["tags"].get("highway") in ("footway", "path", "pedestrian", "steps", "cycleway"))),
                    "by class (m)": {c: round(sum(p["m"] for p in bridges if p.get("class") == c)) for c in DECK_CLASSES if any(p.get("class") == c for p in bridges)}}
    water = [dict(p, unit=r["key"], set=r["set"]) for r in ok for p in r["water"]]
    wt = collections.Counter()
    for r in ok:
        wt.update(r["water totals"])
    s["water"] = {"patches": len(water), "m2": round(sum(p["m2"] for p in water)), "totals": {k: round(v) for k, v in sorted(wt.items())},
                  "by photo vote (m2)": {k: round(sum(p["m2"] for p in water if str((p.get("photo") or {}).get("vote")) == k)) for k in sorted({str((p.get("photo") or {}).get("vote")) for p in water})}}
    s["worst 30"] = [worst_row(p) for p in sorted(seen, key=lambda p: -p.get("m3", 0))[:WORST]]
    suspects = [p for p in seen if p.get("flags") or p["verdict"] in V3_SUSPECT]
    s["worst 30 V3 suspects"] = [worst_row(p) for p in sorted(suspects, key=lambda p: -p.get("m3", 0))[:WORST]]
    s["top surface"] = sorted(seen, key=lambda p: -p["m2"])[:20]
    s["top surface by height"] = sorted([p for p in seen if p["m2"] >= 8], key=lambda p: -abs(p["median"]))[:20]
    s["top levels"] = sorted(levels, key=lambda p: -p["m2"])[:20]
    s["top bridges"] = sorted(bridges, key=lambda p: -p["m"])[:20]
    s["top water"] = sorted(water, key=lambda p: -p["m2"])[:20]
    s["crashed"] = [(r["key"], r.get("why")) for r in reports if r["status"] == "crashed"]
    return s


def place_script(p, name, map_dir=None):
    """A scene.mjs eval script: top-down and eye-height views of a place, as t.look takes them."""
    lat, lon = p["at"]
    views = [{"top": 120, "label": "from above, 120 m"}, "high",
             {"from": 0, "dist": 30, "eye": 1.6, "label": "eye, from S"}, {"from": 90, "dist": 30, "eye": 1.6, "label": "eye, from W"},
             {"from": 180, "dist": 30, "eye": 1.6, "label": "eye, from N"}, {"from": 270, "dist": 30, "eye": 1.6, "label": "eye, from E"}]
    return (f"await t.go([{lat}, {lon}], {{ heading: 0 }});\nt.time('13:00'); t.weather('clear'); t.season('07-15');\n"
            f"const r = await t.look([{lat}, {lon}], {{ heading: 0, size: {{ L: 20, W: 20, H: 4 }}, name: {json.dumps(name)}, views: {json.dumps(views)} }});\n"
            f"return {{ sheet: r.sheet, heights: t.heights([{lat}, {lon}]) }};\n")


def draw(us, n, seed=SEED, lonlat=None, rim=20.0):
    """N places of a set's units, seeded by the seed and the set's name: a unit at random, then a
    point at random in its box, at least `rim` m inside it."""
    rng = random.Random(f"{seed}-{us[0]['set'] if us else ''}")
    picks = []
    while len(picks) < n and us:
        u = rng.choice(us)
        b = u["box"]
        x, y = rng.uniform(b[0] + rim, b[2] - rim), rng.uniform(b[1] + rim, b[3] - rim)
        p = {"unit": u["key"], "set": u["set"], "x": round(x, 1), "y": round(y, 1)}
        if lonlat:
            lon, lat = lonlat(x, y)
            p["at"] = [round(lat, 6), round(lon, 6)]
        picks.append(p)
    return picks


def sample(us, mesh_dir, out, n, seed=SEED, run=False, log=print):
    """N seeded places of a set: a one-tile test map from the kept solve and V3 / V1 sheets."""
    from terrain3 import payload
    from terrain3.spikes import records as R
    out.mkdir(parents=True, exist_ok=True)
    index = json.loads((R.MAP / "index.json").read_text(encoding="utf-8"))
    tiled = [u for u in us if (Path(mesh_dir) / f"{u['key']}.pkl").exists()]
    picks = draw(tiled, n, seed, lonlat_of())
    lines = ["#!/bin/bash", f"# {len(picks)} seeded places (seed {seed}) of set {us[0]['set'] if us else ''}: V3 (test map) and V1 (nosolved) sheets", f"cd {ROOT.as_posix()}"]
    for q, p in enumerate(picks):
        kept = pickle.load((Path(mesh_dir) / f"{p['unit']}.pkl").open("rb"))
        if "error" in kept:
            p["status"] = "refused"
            continue
        maps = out / "maps" / p["unit"]
        if not (maps / R.MAP.name / "index.json").exists():
            tiles = tiles_of(next(u["box"] for u in us if u["key"] == p["unit"]))
            if len(tiles) != 1:
                p["status"] = "not one tile"  # (a station square: its own window, not a map tile)
                continue
            i, j = map(int, tiles[0].split("_"))
            tile = R.tile_box(i, j, index)
            from terrain3.build import restrict
            box = [int(np.floor(tile[0] - 90)), int(np.floor(tile[1] - 90)), int(np.ceil(tile[2] + 90)), int(np.ceil(tile[3] + 90))]
            data = restrict(R.read_box(box, chosen=R.picked(box)), box)
            folder = maps / R.MAP.name
            size, _ = payload.write(folder, kept["r"], data, [tile], index["tile"], index)
            ix = dict(index, solved=sorted(size))
            (folder / "index.json").write_text(json.dumps(ix, separators=(",", ":")), encoding="utf-8")
        for mode in ("v3", "v1"):
            name = f"surface-{p['set']}-{q}-{p['unit']}-{mode}".replace(":", "_").replace(",", "_")
            js = out / f"{name}.js"
            js.write_text(place_script(p, name), encoding="utf-8")
            extra = '--extra "&nosolved"' if mode == "v1" else f'--map "{maps.as_posix()}"'
            lines.append(f'node scripts/scene.mjs eval --fresh --size 1600x1000 {extra} --stdin < "{js.as_posix()}" > "{(out / (name + ".json")).as_posix()}"')
        p["status"] = "scripted"
    sh = out / "run.sh"
    sh.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "places.json").write_text(json.dumps(picks, indent=1), encoding="utf-8")
    log(f"{sum(p.get('status') == 'scripted' for p in picks)} places scripted: {sh}")
    if run:
        subprocess.run(["bash", str(sh)], cwd=ROOT)
    return picks


def text(s, title):
    """The summary as lines."""
    L = [f"== {title}: {s['units']} units {s['status']}"]
    su = s["surface"]
    L.append(f"surface: {su['patches']} patches over {OFF:g} m, {su['m2']} m2 of {su['compared m2']} m2 compared; no V3 ground {su['no v3 ground m2']} m2")
    L.append(f"  by size {su['by size']}")
    L.append(f"  by verdict {su['by verdict']}")
    L.append(f"  by verdict, >= 20 m2 {su['by verdict, >= 20 m2']}")
    L.append(f"  outside buildings {su['outside buildings']}")
    L.append(f"  flags {su['flags']}")
    L.append(f"  flags m2 {su['flags m2']}")
    L.append(f"  classes by set (outside buildings, >= 20 m2) {su['classes by set, outside buildings, >= 20 m2']}")
    L.append(f"level inventory: decks {s['levels']['inventory']['decks']}")
    L.append(f"  underground {s['levels']['inventory']['underground']}")
    L.append(f"levels: {s['levels']['missing pieces']} missing pieces, {s['levels']['missing m2']} m2; {s['levels']['totals']}")
    L.append(f"  by level {s['levels']['by level']}; decks by photo vote {s['levels']['decks by photo vote']}")
    L.append(f"bridges: {s['bridges']['missing stretches']} missing stretches, {s['bridges']['missing m']} m (footbridges {s['bridges']['footbridge m']} m); {s['bridges']['totals']}")
    L.append(f"  by photo vote (m) {s['bridges']['by photo vote (m)']}; by class (m) {s['bridges']['by class (m)']}")
    L.append(f"water: {s['water']['patches']} patches, {s['water']['m2']} m2; {s['water']['totals']}; by photo vote (m2) {s['water']['by photo vote (m2)']}")
    f = lambda p: f"{p['unit']:>11s} {p.get('at')} "
    sig = lambda p: (f"lidar {p['lidar']['vote']} |v3-l| {p['lidar'].get('|v3-l|')} |v1-l| {p['lidar'].get('|v1-l|')}; "
                     f"photo {p['photo']['vote']} |v3-m| {p['photo'].get('|v3-m|')} |v1-m| {p['photo'].get('|v1-m|')}")
    for name in ("worst 30", "worst 30 V3 suspects"):
        L.append(f"{name} (misplaced volume, outside buildings):")
        L += [f"  {f(p)}{p['m2']:7.0f} m2 {p.get('m3', 0):8.0f} m3 max {p['max']:+7.2f} med {p['median']:+7.2f} {sig(p)} -> {p['verdict']} {p.get('flags')} {p.get('off both by') or ''}" for p in s[name]]
    L.append("per unit (all patches; >= 20 m2 outside buildings):")
    L += [f"  {k:>11s} {v['all']} ; {v['>= 20 m2']}" for k, v in sorted(s["per unit"].items())]
    L.append("top surface patches outside buildings (area):")
    L += [f"  {f(p)}{p['m2']:7.0f} m2 len {p['length']:5.0f} max {p['max']:+7.2f} med {p['median']:+7.2f} v3 {p['v3 median']:.1f} v1 {p['v1 median']:.1f} lidar {p['lidar']['vote']} photo {p['photo']['vote']} -> {p['verdict']} under {p.get('under')}" for p in s["top surface"]]
    L.append("top surface patches outside buildings (|median|, 8 m2 and up):")
    L += [f"  {f(p)}{p['m2']:7.0f} m2 max {p['max']:+7.2f} med {p['median']:+7.2f} lidar {p['lidar']['vote']} photo {p['photo']['vote']} -> {p['verdict']}" for p in s["top surface by height"]]
    L.append("top missing levels:")
    L += [f"  {f(p)}level {p['level']:+d} {p.get('class')} {p['m2']:6.0f} m2 len {p['length']:5.0f} v1 {p['v1 median']:.1f} v3 off {p['v3 nearest floor off (median)']} photo {p.get('photo')} ways {p['ways'][:3]} {p.get('what', [])[:3]}" for p in s["top levels"]]
    L.append("top missing bridge stretches:")
    L += [f"  {f(p)}{p['way']} {p.get('class')} {p['m']:5.0f} m v1 deck {p['v1 deck']:.1f} v3 off {p['v3 nearest floor off (median)']} photo {p.get('photo')} {p['tags']}" for p in s["top bridges"]]
    L.append("top water patches:")
    L += [f"  {f(p)}{p['m2']:6.0f} m2 max {p['max']:+.2f} med {p['median']:+.2f} water {p['water']:.1f} photo {(p.get('photo') or {}).get('vote')}" for p in s["top water"]]
    return L


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["v1", "run", "summary", "sample"])
    ap.add_argument("dirs", nargs="*")
    ap.add_argument("--set")
    ap.add_argument("--mesh")
    ap.add_argument("--v1")
    ap.add_argument("--out")
    ap.add_argument("--jobs", type=int, default=12)
    ap.add_argument("--batch", type=int, default=25)
    ap.add_argument("--url")
    ap.add_argument("--only")
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args()
    if a.what == "summary":
        reps = [json.loads(f.read_text(encoding="utf-8")) for d in a.dirs for f in sorted((Path(d) / "units").glob("*.json"))]
        s = summarize(reps)
        print("\n".join(text(s, " + ".join(a.dirs))))
        if a.json:
            Path(a.json).write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
        return
    us = units(a.set)
    if a.only:
        us = [u for u in us if u["key"] in a.only.split(",")]
    if a.what == "v1":
        sample_v1(us, Path(a.out), a.batch, a.url, log=lambda *x: print(*x, flush=True))
        return
    if a.what == "sample":
        sample(us, a.mesh, Path(a.out), a.n, run=a.run)
        return
    out = Path(a.out)
    (out / "units").mkdir(parents=True, exist_ok=True)
    reps = []
    with ProcessPoolExecutor(a.jobs) as ex:
        futs = [ex.submit(one, (u, a.mesh, a.v1)) for u in us]
        for n, fu in enumerate(as_completed(futs), 1):
            r = fu.result()
            reps.append(r)
            (out / "units" / f"{r['key']}.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
            print(n, r["key"], r["status"], r.get("s"), len(r.get("surface", [])), flush=True)
    s = summarize(reps)
    (out / "summary.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(text(s, str(out))))


if __name__ == "__main__":
    main()
