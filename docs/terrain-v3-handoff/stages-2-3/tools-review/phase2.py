"""phase2.py JOBS: as phase.py's last line, on 30 more tuning tiles drawn by seed 2712 (not the ten of phase.py): walls on tile-metre LiDAR
against walls on map-metre LiDAR; and, for comparison by the same count on the same tiles, stations moved half a spacing on map-metre LiDAR."""
import json, pickle, random, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, shapely
import ab2 as A, phase as P
T = json.loads((P.NEXT / "tiles.json").read_text(encoding="utf-8"))["tuning"]
MORE = random.Random(2712).sample(sorted(set(T) - set(P.TILES)), 30)
def cut(g, x): return shapely.intersection(g, shapely.box(x[0] - 72, x[1] - 72, x[2] + 72, x[3] + 72))
def one(job):
    t, new = job
    from terrain3 import walls as W
    if new and not (P.OUT / f"{t}.0.0.pkl").exists(): P.one((t, 0.0))
    g = P.get(t, 0.0); d = A.load(t, 100); x = d["box"]
    a = W.Walls(d["data"], d["lidar"], x, d["over"]).geometry(); s = W.Walls(d["data"], d["lidar"], x, d["over"], shift=0.5).geometry()
    a, s, b = cut(a, x), cut(s, x), cut(g["g"], x)
    sd = lambda p, q: p.difference(q.buffer(0.03)).length + q.difference(p.buffer(0.03)).length  # (not by exact overlay: stations that moved cut the same line elsewhere, and ends are snapped to 1 cm)
    return t, a.length, b.length, sd(a, b), s.length, sd(a, s)
if __name__ == "__main__":
    n = int(sys.argv[1]); assert n <= 10
    with ProcessPoolExecutor(n) as ex: Rr = list(ex.map(one, [(t, False) for t in P.TILES] + [(t, True) for t in MORE]))
    for name, rows in (("the ten of phase.py", Rr[:10]), ("30 more", Rr[10:]), ("all 40", Rr)):
        a, b, dab, s, das = (sum(r[k] for r in rows) for k in (1, 2, 3, 4, 5))
        print(f"{name}: wall on map-metre LiDAR {a:.0f} m, on tile-metre LiDAR {b:.0f} m, in one only {dab:.0f} m = {100 * dab / (a + b):.2f} % of both; stations half a spacing on: {s:.0f} m, in one only {das:.0f} m = {100 * das / (a + s):.2f} %")
    for r in Rr: print("   ", r[0], *(round(v, 1) for v in r[1:]), "phase %.1f %% shift %.1f %%" % (100 * r[3] / max(r[1] + r[2], 1e-9), 100 * r[5] / max(r[1] + r[4], 1e-9)))
