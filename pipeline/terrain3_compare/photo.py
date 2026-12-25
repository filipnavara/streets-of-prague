"""How far the solved surfaces, and the map's own, are from IPR's photo mesh (2023), from above:

    python -m terrain3_compare.photo [--drawn /tmp/drawn_of_v2.json]
    python -m terrain3_compare.photo --region R1 --floors DIR [--json OUT] [--workers 6]

The second form measures a test region's floors (terrain3_compare.photo_drawn's grids) by
class: decks, open streets, rail beds, footpaths and other open ground, from the survey. On the
open floors (streets, footpaths, other open ground) the vehicle band, mesh VEHICLE_LOW to
VEHICLE_HIGH above the floor (parked cars in the 2023 mesh), is left out of the numbers and its
area reported; on every class the floor-above-mesh area (floor more than FLOOR_ABOVE over the
mesh, which no car, tree or roof explains) is reported in m2 and as located clusters.

The photo mesh is no input of the solver. It is the top of everything: trees, cars, parapets and
masts are in it, so read the medians and the share over half a metre, not the extremes; and what
is under a deck or a roof it can't see. Only the cached nodes are read.
"""
import argparse
import json
import pickle

import numpy as np
import photomesh
import shapely
from pyproj import Transformer

from terrain3.sources import OUT, SITES, load

from .drawn import triangles

CELL = 0.25  # m
FLOORS = ("ballast", "asphalt", "paving", "grass", "earth", "stairs")


def top(t, box, chunk=4_000_000):
    """The highest surface at each cell's middle (-inf where nothing is).

    Every triangle lists the cell middles in its bounding box, a few million at a time,
    and keeps those inside it."""
    x0, y0, x1, y1 = box
    nx, ny = int(round((x1 - x0) / CELL)), int(round((y1 - y0) / CELL))
    out = np.full(nx * ny, -np.inf)
    t = np.asarray(t, float)
    u, v, z = (t[:, :, 0] - x0) / CELL - 0.5, (t[:, :, 1] - y0) / CELL - 0.5, t[:, :, 2]
    i0, i1 = np.maximum(np.ceil(u.min(1)), 0).astype(np.int64), np.minimum(np.floor(u.max(1)), nx - 1).astype(np.int64)
    j0, j1 = np.maximum(np.ceil(v.min(1)), 0).astype(np.int64), np.minimum(np.floor(v.max(1)), ny - 1).astype(np.int64)
    d = (u[:, 1] - u[:, 0]) * (v[:, 2] - v[:, 0]) - (u[:, 2] - u[:, 0]) * (v[:, 1] - v[:, 0])
    w, h = i1 - i0 + 1, j1 - j0 + 1
    keep = np.flatnonzero((w > 0) & (h > 0) & (np.abs(d) > 1e-9))
    n = w[keep] * h[keep]
    ends = np.cumsum(n)
    start = 0
    while start < len(keep):
        stop = int(np.searchsorted(ends, (ends[start - 1] if start else 0) + chunk, "right")) or start + 1
        stop = max(stop, start + 1)
        k, m = keep[start:stop], n[start:stop]
        f = np.repeat(k, m)
        r = np.arange(m.sum()) - np.repeat(np.cumsum(m) - m, m)  # each cell's place in its box
        x, y = i0[f] + r % w[f], j0[f] + r // w[f]
        du, dv = x - u[f, 0], y - v[f, 0]
        p = (du * (v[f, 2] - v[f, 0]) - (u[f, 2] - u[f, 0]) * dv) / d[f]
        q = ((u[f, 1] - u[f, 0]) * dv - du * (v[f, 1] - v[f, 0])) / d[f]
        ok = (p >= -1e-6) & (q >= -1e-6) & (p + q <= 1 + 1e-6)
        f, p, q = f[ok], p[ok], q[ok]
        np.maximum.at(out, (y[ok] * nx + x[ok]), z[f, 0] + p * (z[f, 1] - z[f, 0]) + q * (z[f, 2] - z[f, 0]))
        start = stop
    return out.reshape(ny, nx)


def mesh(box, crs):
    """The cached photo-mesh triangles that reach a box, in `crs`, and how many nodes over it
    have no geometry in the cache."""
    there, back = Transformer.from_crs(crs, 3857, always_xy=True), Transformer.from_crs(3857, crs, always_xy=True)
    out, missing = [np.empty((0, 3, 3))], 0
    for n in photomesh.nodes_over(there.transform_bounds(*box), 16, cached_only=True):
        if not (photomesh.NODES / f"nodes_{n['id']}_geometries_0").is_file():
            missing += 1
            continue
        p, _ = photomesh.triangles(n)
        out.append(np.column_stack([*back.transform(p[:, 0], p[:, 1]), p[:, 2]]).reshape(-1, 3, 3))
    return np.concatenate(out), missing


def photo(box, crs):
    t, missing = mesh(box, crs)
    return top(t, box), missing


# A region's floors against the mesh, by class. The classes come from the survey (areas and
# rail axes), never from what is measured; each is open to the sky but decks, whose tops are.
TRANSPORT = ("road", "rail", "bridge", "tram", "pavement", "median")
UNDER = 2.0  # m: mesh this far above the floor is a tree, a roof or a vehicle's top, not the floor
BLOCK = 10.0  # m: the cells of a worst place
# The vehicle band (owner, 25 December). IPR's 2023 photo mesh has the cars parked along the
# kerbs in it: mesh 0.8 to 2.0 m above an open floor is a car's or a van's body, not the ground,
# and it alone made the open streets' p95 1.04 m in R1 and 1.10 m in R2 (V1 fails the same way).
# On the open floors (VEHICLE_CLASSES) those cells are left out of bias, median, p95 and the
# share over 0.5 m, and their area is reported ("vehicle band dropped m2"): the band would also
# hide a real floor 0.8-2 m too low. Decks and rail beds keep every cell (no car parks there).
# A floor above the mesh (d > 0) is never in the band; FLOOR_ABOVE measures it apart.
VEHICLE_LOW = 0.8   # m: a car's roof is at least this far above the street it stands on
VEHICLE_HIGH = UNDER  # m: and a van's at most this; higher mesh is dropped everywhere already
VEHICLE_CLASSES = ("open streets", "footpaths", "other open ground")
# Floor-above-mesh: a floor more than FLOOR_ABOVE over the mesh can't be a car, a tree or a roof
# (they are all above the floor), so it is a fault of the floor; the owner wants its area near
# zero. Its cells are clustered on a CLUSTER_GRID m grid (a grid cell counts with CLUSTER_FILL
# cells over, gaps of one grid cell closed), and a cluster of CLUSTER_M2 m2 or more is listed.
FLOOR_ABOVE = 0.5   # m
CLUSTER_GRID = 2.0  # m
CLUSTER_FILL = 8    # 0.25 m cells over FLOOR_ABOVE in a grid cell (0.5 m2 of its 4 m2)
CLUSTER_M2 = 2.0    # m2
# The open-floor bar (owner's absolute bar): |bias|, median |d| and p95 |d| at most these.
BAR = {"bias": 0.10, "median |d|": 0.15, "p95 |d|": 0.5}


def classes(d):
    """{class: shapely geometry} of a record, in its metres."""
    polys = lambda f: shapely.union_all([shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:])) for a in d["areas"] if f(a)] or [shapely.Polygon()])
    buildings = polys(lambda a: a["kind"] == "building")
    levels = sorted({a["level"] for a in d["areas"] if a["level"] >= 1})
    above = {L: polys(lambda a, L=L: a["level"] > L) for L in levels}
    # A deck is a transport area above ground with nothing over it.
    decks = shapely.union_all([polys(lambda a, L=L: a["kind"] in TRANSPORT and a["level"] == L).difference(above[L].buffer(1)) for L in levels] or [shapely.Polygon()])
    decks = decks.difference(buildings.buffer(1)).buffer(-0.5)
    cover = polys(lambda a: a["level"] >= 1).buffer(2).union(buildings.buffer(1))
    rails = shapely.union_all([shapely.LineString(r["pts"][:, :2]) for r in d["rails"] if r["mode"] == "rail" and len(r["pts"]) > 1] or [shapely.Polygon()])
    streets = polys(lambda a: a["kind"] in ("road", "tram", "median") and a["level"] == 0).buffer(-0.5).difference(cover)
    beds = rails.buffer(1.3).difference(cover)
    paths = polys(lambda a: a["kind"] == "pavement" and a["level"] == 0).buffer(-0.5).difference(cover).difference(beds)
    paved = polys(lambda a: a["kind"] in TRANSPORT and a["level"] <= 0).buffer(0.5)
    other = shapely.box(*d["manifest"]["box"]).difference(paved.union(rails.buffer(3)).union(cover))
    return {"decks": decks, "open streets": streets.difference(beds), "rail beds": beds, "footpaths": paths, "other open ground": other}


def _tile(job):
    """One tile of a region: per class, floor minus mesh at every cell both see, and the
    10 m blocks with their medians."""
    k, box, floor_path, crs, shapes = job
    floor = np.load(floor_path).astype(float)
    seen, missing = photo(box, crs)
    ny, nx = floor.shape
    x, y = np.meshgrid(box[0] + (np.arange(nx) + 0.5) * CELL, box[1] + (np.arange(ny) + 0.5) * CELL)
    both = np.isfinite(floor) & np.isfinite(seen)
    d = floor - seen
    kept = both & (d >= -UNDER)
    out = {"tile": k, "missing": missing, "cells": int(ny * nx), "seen": int(np.isfinite(seen).sum()), "classes": {}}
    b = int(BLOCK / CELL)
    for name, wkb in shapes.items():
        g = shapely.from_wkb(wkb).intersection(shapely.box(*box))
        m = shapely.contains_xy(g, x, y) if not g.is_empty else np.zeros_like(both)
        worst = []
        for j in range(0, ny, b):
            for i in range(0, nx, b):
                s = kept[j:j + b, i:i + b] & m[j:j + b, i:i + b]
                if s.sum() >= max(20, 0.4 * m[j:j + b, i:i + b].sum()):
                    v = d[j:j + b, i:i + b][s]
                    worst.append((float(np.median(v)), int(s.sum()), float(x[j, i] + BLOCK / 2 - CELL / 2), float(y[j, i] + BLOCK / 2 - CELL / 2)))
        worst = sorted(worst, key=lambda w: -abs(w[0]))[:20]
        hi = m & kept & (d > FLOOR_ABOVE)
        out["classes"][name] = {"cells": int(m.sum()), "both": int((m & both).sum()), "kept": int((m & kept).sum()),
                                "d": d[m & kept].astype(np.float32), "worst": worst,
                                "above": np.column_stack([x[hi], y[hi], d[hi]])}
    return out


def vehicle_class(name):
    """Whether a class (or a split of one, e.g. "open streets away from it") is an open floor
    whose vehicle band is left out."""
    return any(name == c or name.startswith(c + " ") for c in VEHICLE_CLASSES)


def numbers(v, vehicles=False):
    """bias (median d), mean, median |d|, p95 |d|, share over 0.5 m: the judge's numbers, and the
    floor-above-mesh area (d > FLOOR_ABOVE). With `vehicles`, the cells in the vehicle band
    (VEHICLE_LOW <= -d <= VEHICLE_HIGH) are left out of the judge's numbers; their area and the
    p95 with them are reported beside."""
    if not len(v):
        return None
    v = np.asarray(v, float)
    above = round(float((v > FLOOR_ABOVE).sum() * CELL ** 2), 1)
    band = (-v >= VEHICLE_LOW) & (-v <= VEHICLE_HIGH) if vehicles else np.zeros(len(v), bool)
    w = v[~band]
    if not len(w):
        return None
    a = np.abs(w)
    out = {"bias": round(float(np.median(w)), 3), "mean": round(float(np.mean(w)), 3), "median |d|": round(float(np.median(a)), 3),
           "p95 |d|": round(float(np.percentile(a, 95)), 3), "over 0.5 m": round(float((a > 0.5).mean()), 4), "m2": round(float(len(w) * CELL ** 2)),
           "floor above mesh m2": above}
    if vehicles:
        out["vehicle band dropped m2"] = round(float(band.sum() * CELL ** 2))
        out["p95 |d| with the vehicle band"] = round(float(np.percentile(np.abs(v), 95)), 3)
    return out


def meets(n):
    """Whether a class's numbers meet the open-floor bar."""
    return bool(n) and abs(n["bias"]) <= BAR["bias"] and n["median |d|"] <= BAR["median |d|"] and n["p95 |d|"] <= BAR["p95 |d|"]


def above_clusters(p, wgs=None):
    """[cluster] of floor-above-mesh cells p (rows x, y, d), largest first: each with its m2 (of
    cells over FLOOR_ABOVE), middle, lat/lon (with a transformer to 4326), median and max d, box."""
    from scipy import ndimage
    p = np.asarray(p, float).reshape(-1, 3)
    if not len(p):
        return []
    x0, y0 = p[:, 0].min() - 2 * CLUSTER_GRID, p[:, 1].min() - 2 * CLUSTER_GRID  # a margin: closing must not eat the edge
    gi, gj = ((p[:, 1] - y0) // CLUSTER_GRID).astype(int), ((p[:, 0] - x0) // CLUSTER_GRID).astype(int)
    cnt = np.zeros((gi.max() + 3, gj.max() + 3), int)
    np.add.at(cnt, (gi, gj), 1)
    occ = ndimage.binary_closing(cnt >= CLUSTER_FILL, np.ones((3, 3)))
    lab, n = ndimage.label(occ, np.ones((3, 3)))
    cl = lab[gi, gj]
    out = []
    for k in range(1, n + 1):
        q = p[cl == k]
        m2 = len(q) * CELL ** 2
        if m2 < CLUSTER_M2:
            continue
        c = {"m2": round(m2, 1), "x": round(float(q[:, 0].mean()), 1), "y": round(float(q[:, 1].mean()), 1),
             "median d": round(float(np.median(q[:, 2])), 2), "max d": round(float(q[:, 2].max()), 2),
             "box": [round(float(v), 1) for v in (q[:, 0].min(), q[:, 1].min(), q[:, 0].max(), q[:, 1].max())]}
        if wgs is not None:
            lon, lat = wgs.transform(c["x"], c["y"])
            c["at"] = [round(lat, 6), round(lon, 6)]
        out.append(c)
    return sorted(out, key=lambda c: -c["m2"])


def summarize(name, res, wgs=None):
    """One class's report from `_tile`'s results: the judge's numbers (the vehicle band left out
    on the open floors), the dropped area, the floor-above-mesh area and its clusters, the bar."""
    v = np.concatenate([r["classes"][name]["d"] for r in res]) if res else np.empty(0)
    p = np.concatenate([r["classes"][name].get("above", np.empty((0, 3))) for r in res]) if res else np.empty((0, 3))
    n = numbers(v, vehicle_class(name))
    if n is None:
        return None
    cl = above_clusters(p, wgs)
    n["floor above mesh clusters"] = len(cl)
    n["floor above mesh m2 in clusters"] = round(sum(c["m2"] for c in cl), 1)
    n["meets the open-floor bar"] = None if name.startswith("decks") else meets(n)  # decks: their own bar, per station
    n["floor above mesh, clusters"] = cl
    return n


def line(c, n):
    """One printed line of a class's numbers."""
    s = (f"  {c:38s} {n['m2']:8.0f} m2  bias {n['bias']:+.3f}  median|d| {n['median |d|']:.3f}  p95 {n['p95 |d|']:.3f}  over 0.5 m {100 * n['over 0.5 m']:4.1f} %"
         f"  floor above mesh {n['floor above mesh m2']:.0f} m2 in {n['floor above mesh clusters']} clusters ({n['floor above mesh m2 in clusters']:.0f} m2)")
    if "vehicle band dropped m2" in n:
        s += f"  vehicle band dropped {n['vehicle band dropped m2']:.0f} m2 (p95 with it {n['p95 |d| with the vehicle band']:.3f})"
    bar = n["meets the open-floor bar"]
    return s + ("  bar: n/a" if bar is None else "  bar: met" if bar else "  bar: not met")


def region(name, floors, workers=6, out_json=None):
    """A test region's floors (photo_drawn's grids) against the photo mesh, by class."""
    from concurrent.futures import ProcessPoolExecutor
    from pathlib import Path

    from terrain3.spikes.records import BBOX, MAP, read_box, tile_box
    from terrain3 import sources as S
    from .photo_drawn import tiles

    index = json.loads((MAP / "index.json").read_text(encoding="utf-8"))
    ts = tiles(name)
    boxes = {f"{i}_{j}": tile_box(i, j, index) for i, j in ts}
    whole = (min(b[0] for b in boxes.values()) - 5, min(b[1] for b in boxes.values()) - 5, max(b[2] for b in boxes.values()) + 5, max(b[3] for b in boxes.values()) + 5)
    d = read_box(tuple(int(round(v)) for v in whole))
    shapes = {k: shapely.to_wkb(g) for k, g in classes(d).items()}
    crs = S.Frame(BBOX).crs
    jobs = [(k, b, Path(floors) / f"{k}.npy", crs, shapes) for k, b in boxes.items() if (Path(floors) / f"{k}.npy").exists()]
    print(f"{name}: {len(jobs)} of {len(boxes)} tiles have a floor")
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(_tile, jobs))
    wgs = Transformer.from_crs(crs, 4326, always_xy=True)
    report = {"region": name, "tiles": len(res), "missing nodes": sum(r["missing"] for r in res),
              "seen share": round(sum(r["seen"] for r in res) / max(1, sum(r["cells"] for r in res)), 4), "classes": {}}
    print(f"{report['missing nodes']} photo nodes not cached; mesh over {100 * report['seen share']:.1f} % of cells")
    print(f"d = floor minus mesh top (m), cells with the mesh more than {UNDER} m above the floor dropped; on {', '.join(VEHICLE_CLASSES)}"
          f" also the vehicle band, mesh {VEHICLE_LOW}-{VEHICLE_HIGH} m above the floor")
    for c in shapes:
        cells, both, kept = (sum(r["classes"][c][f] for r in res) for f in ("cells", "both", "kept"))
        worst = sorted((w for r in res for w in r["classes"][c]["worst"]), key=lambda w: -abs(w[0]))[:20]
        n = summarize(c, res, wgs)
        report["classes"][c] = {**(n or {}), "class m2": round(cells * CELL ** 2), "dropped (mesh > 2 m above)": round((both - kept) / max(1, both), 4),
                                "worst": [{"median d": round(m, 2), "x": round(x, 1), "y": round(y, 1), "at": [round(q, 6) for q in wgs.transform(x, y)[::-1]]} for m, _, x, y in worst]}
        if n:
            print(line(c, n) + f"  (dropped {100 * report['classes'][c]['dropped (mesh > 2 m above)']:.1f} % over {UNDER} m)")
    if out_json:
        Path(out_json).write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", default="prague")
    ap.add_argument("--window", default="solve")
    ap.add_argument("--drawn", help="terrain3_compare/dump.js's answer on the map to compare with")
    ap.add_argument("--region", help="a test region (R1, R2) instead of a site: its floors from --floors")
    ap.add_argument("--floors", help="photo_drawn's grids of the region")
    ap.add_argument("--json", help="where the region's numbers go")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    if a.region:
        region(a.region, a.floors, a.workers, a.json)
        return
    site = json.loads(SITES.read_text(encoding="utf-8"))[a.site]
    data = load(OUT / f"{site.get('records', a.site)}.json.gz")
    boxes = np.array(site["output"], float)
    box = (*boxes[:, :2].min(0), *boxes[:, 2:].max(0))
    b = pickle.loads((OUT / f"{a.site}.{a.window}.pkl").read_bytes())
    tops = {"solved": top(np.asarray(b["t"])[[k in FLOORS for k in b["kind"]]], box)}
    if a.drawn:
        tops["drawn"] = top(triangles(a.drawn, site["output"])[0], box)
    seen, missing = photo(box, data["manifest"]["crs"])
    x, y = np.meshgrid(box[0] + (np.arange(seen.shape[1]) + 0.5) * CELL, box[1] + (np.arange(seen.shape[0]) + 0.5) * CELL)
    inside = shapely.contains_xy(shapely.union_all([shapely.box(*r).buffer(-0.5) for r in boxes]), x, y) & np.isfinite(seen)
    area = lambda kind, level: shapely.union_all([shapely.make_valid(shapely.Polygon(p["rings"][0], p["rings"][1:])) for p in data["areas"] if p["kind"] == kind and p["level"] == level])
    decks = shapely.union_all([area(k, 1) for k in ("road", "rail", "bridge")])
    rows = {"rail beds, 1.3 m of an axis": shapely.union_all([shapely.LineString(p) for _, m, p, _ in b["routes"] if m == "rail" and len(p) > 1]).buffer(1.3),
            "railway surfaces": area("rail", 0).union(area("rail", 1)).buffer(-0.5), "road decks": area("road", 1).buffer(-0.5),
            "streets in the open": area("road", 0).buffer(-0.5).difference(decks.buffer(2))}
    print(f"{missing} photo nodes not cached; metres above the photo mesh: median, 10th and 90th percentile, share over 0.5 m off")
    for name, g in rows.items():
        k = inside & shapely.contains_xy(g, x, y)
        if not k.any():
            continue
        d = {n: z[k & np.isfinite(z)] - seen[k & np.isfinite(z)] for n, z in tops.items()}
        print(f"  {name:28s} {k.sum() * CELL**2:6.0f} m2 ", " | ".join(f"{n} {np.median(v):+.2f} {np.percentile(v, 10):+.2f} {np.percentile(v, 90):+.2f} {100 * (np.abs(v) > 0.5).mean():4.1f}%" for n, v in d.items()))


if __name__ == "__main__":
    main()
