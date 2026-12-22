"""How far the solved surfaces, and the map's own, are from IPR's photo mesh (2023), from above:

    python -m terrain3_compare.photo [--drawn /tmp/drawn_of_v2.json]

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


def top(t, box):
    """The highest surface at each cell's middle."""
    x0, y0, x1, y1 = box
    nx, ny = int((x1 - x0) / CELL), int((y1 - y0) / CELL)
    out = np.full((ny, nx), -np.inf)
    a, b = (t[:, :, 0] - x0) / CELL - 0.5, (t[:, :, 1] - y0) / CELL - 0.5
    for u, v, z in zip(a, b, t[:, :, 2]):
        i0, i1 = max(0, int(np.ceil(u.min()))), min(nx - 1, int(np.floor(u.max())))
        j0, j1 = max(0, int(np.ceil(v.min()))), min(ny - 1, int(np.floor(v.max())))
        d = (u[1] - u[0]) * (v[2] - v[0]) - (u[2] - u[0]) * (v[1] - v[0])
        if i1 < i0 or j1 < j0 or abs(d) < 1e-9:
            continue
        x, y = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1))
        p = ((x - u[0]) * (v[2] - v[0]) - (u[2] - u[0]) * (y - v[0])) / d
        q = ((u[1] - u[0]) * (y - v[0]) - (x - u[0]) * (v[1] - v[0])) / d
        s = out[j0:j1 + 1, i0:i1 + 1]
        np.maximum(s, np.where((p >= -1e-6) & (q >= -1e-6) & (p + q <= 1 + 1e-6), z[0] + p * (z[1] - z[0]) + q * (z[2] - z[0]), -np.inf), out=s)
    return out


def photo(box, crs):
    there, back = Transformer.from_crs(crs, 3857, always_xy=True), Transformer.from_crs(3857, crs, always_xy=True)
    out, missing = [], 0
    for n in photomesh.nodes_over(there.transform_bounds(*box), 16, cached_only=True):
        if not (photomesh.NODES / f"nodes_{n['id']}_geometries_0").is_file():
            missing += 1
            continue
        p, _ = photomesh.triangles(n)
        out.append(np.column_stack([*back.transform(p[:, 0], p[:, 1]), p[:, 2]]).reshape(-1, 3, 3))
    return top(np.concatenate(out), box), missing


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", default="prague")
    ap.add_argument("--window", default="solve")
    ap.add_argument("--drawn", help="terrain3_compare/dump.js's answer on the map to compare with")
    a = ap.parse_args()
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
