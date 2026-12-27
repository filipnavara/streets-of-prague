"""near.py SET TILE X Y ROUTE RUN=dir...: the floors, walls and cells round a place in kept runs, and the report's points there"""
import json, pickle, sys
from pathlib import Path
import numpy as np, shapely
s, t, x, y, rid = sys.argv[1:6]; x, y = float(x), float(y); p = shapely.Point(x, y); m = float(__import__("os").environ.get("M", .05))
for a in sys.argv[6:]:
    n, d = a.split("=", 1); d = Path(d) / s; r = pickle.loads((d / "mesh" / f"{t}.pkl").read_bytes())["r"]
    P = [q for q in json.loads((d / "reports" / f"{t}.json").read_text(encoding="utf-8"))["problems"] if q[0] == rid and np.hypot(q[3] - x, q[4] - y) <= 5]
    print("==", n, len(P)); [print("  ", q[1:]) for q in sorted(P, key=lambda q: np.hypot(q[3] - x, q[4] - y))[:14]]
    T = np.asarray(r.mesh.t, float); g = shapely.polygons(T[:, :, :2]); a = shapely.area(g); k = np.flatnonzero(shapely.distance(g, p) < m)
    for i in k: print("   tri", r.mesh.owner[i], r.mesh.kind[i], r.mesh.level[i], "area %.5f" % a[i], (T[i] - [x, y, 0]).round(3).tolist())
    for g in getattr(r, "cells", []):
        if g.distance(p) < m: c = shapely.get_coordinates(g) - [x, y]; print("   cell %.5f w %.4f" % (g.area, 2 * g.area / g.length), c.round(3).tolist())
