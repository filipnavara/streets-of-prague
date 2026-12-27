"""phase.py JOBS: walls.py with LiDAR sampled on the tile-metre grid (patch 2's records, grid T) on the nine station tiles and 62_62 (all tuning).
Each tile's own read, 100 m past it. Tells: (b) on the edges between them, as ab2.py; and how much wall differs from the same tile's walls on
map-metre LiDAR (the kept inputs of s2/in), as a share of both runs' wall inside tile + 72 m."""
import json, pickle, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, shapely
import ab2 as A
NEXT = Path(__file__).resolve().parents[2]
TILES = [f"{i}_{j}" for i in (59, 60, 61) for j in (61, 62, 63)] + ["62_62"]
OUT = NEXT / "review-2-3/out/phase"
def read(t, shift):
    from terrain3 import build as B, corridors as C, verdict as V, sources as S
    from terrain3.spikes import records as R, census as CEN
    ix = json.loads((CEN.MAP / "index.json").read_text(encoding="utf-8")); grid = R.tile_grid(ix, shift)
    tb = list(R.tile_box(*map(int, t.split("_")), ix)); m = 100
    box = [int(np.floor(tb[0] - m)), int(np.floor(tb[1] - m)), int(np.ceil(tb[2] + m)), int(np.ceil(tb[3] + m))]
    big = [box[0] - 2, box[1] - 2, box[2] + 2, box[3] + 2]
    data = B.restrict(R.read_box(box, chosen=R.picked(big), grid=grid), box); V.attach(data, str(V.VERDICT / f"store-{V.store_key()[0]}"), box)
    w = B.Work(data, [tb], 10, None); B.evidence(w)
    dark = shapely.union_all([w.over.buffer(C.SLOT / 2).buffer(-C.SLOT / 2), w.aloft])
    return {"box": tb, "data": {k: w.data[k] for k in ("lines", "areas")}, "lidar": w.lidar, "over": shapely.union_all([dark, w.roofs]), "grid": grid}
def one(job):
    t, shift = job
    from terrain3 import walls as W
    d = read(t, shift); L = d["lidar"]
    holes = int((~np.isfinite(L.z)).sum())
    w = W.Walls(d["data"], L, d["box"], d["over"])
    r = dict(g=w.geometry(), key=w.keys(), p=w.p, step=w.step, kind=w.kind, L=w.before + w.after, box=d["box"], lack=w.lack, x0=(L.x0, L.y0), holes=holes, stand=int(L.stand.sum()))
    OUT.mkdir(parents=True, exist_ok=True); (OUT / f"{t}.{shift}.pkl").write_bytes(pickle.dumps(r)); return t, shift, r["x0"], holes, r["stand"], r["lack"]
def get(t, shift): return pickle.loads((OUT / f"{t}.{shift}.pkl").read_bytes())
if __name__ == "__main__":
    n = int(sys.argv[1]); assert n <= 10
    with ProcessPoolExecutor(n) as ex:
        for r in ex.map(one, [(t, s) for s in (0.0, 1.25) for t in TILES]): print(*r, flush=True)
    E = [e for e in json.loads((NEXT / "tiles.json").read_text(encoding="utf-8"))["tuning edges"] if e[0] in TILES and e[1] in TILES]
    for s in (0.0, 1.25):
        tot = dict(wall=0.0, differs=0.0, kind=0, step_mm=0)
        for e in E:
            a, b = get(e[0], s), get(e[1], s); X, Y = a["box"], b["box"]
            d = A.diff(a, b, [max(X[0], Y[0]) - 50, max(X[1], Y[1]) - 50, min(X[2], Y[2]) + 50, min(X[3], Y[3]) + 50])
            for k in tot: tot[k] += d[k]
            if d["differs"] > 1e-6 or d["kind"] or d["step_mm"]: print("   ", e, d)
        print(f"(b) on LiDAR of the tile-metre grid, shift {s}: edges", len(E), {k: round(v, 2) for k, v in tot.items()})
    def moved(name, pairs):
        both = dif = 0.0
        for t, a, b in pairs:
            x = a["box"]; z = shapely.box(x[0] - 72, x[1] - 72, x[2] + 72, x[3] + 72)
            ga, gb = shapely.intersection(a["g"], z), shapely.intersection(b["g"], z)
            both += ga.length + gb.length; dif += shapely.symmetric_difference(ga, gb, grid_size=0.001).length
        print(name, "wall in both runs together %.0f m, in one only %.0f m, share %.2f %%" % (both, dif, 100 * dif / both))
    moved("tile-metre LiDAR against the same grid moved 1.25 m (0.25 m in phase):", [(t, get(t, 0.0), get(t, 1.25)) for t in TILES])
    moved("tile-metre LiDAR against map-metre LiDAR (s2's kept inputs):", [(t, get(t, 0.0), A.walls(t, 100)) for t in TILES])
