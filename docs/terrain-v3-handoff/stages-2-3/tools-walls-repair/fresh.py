"""fresh.py JOBS: real tiles read again. (1) the patched Lidar against HEAD's: z, filled, range bit for bit, by how evidence.py makes it. (2) holes planted in LiDAR at the same places of the map (1 cell in 200), records 100 against 150 m: metres of wall that differ inside tile + 72 m, before and after the repair."""
import sys, numpy as np, shapely
from concurrent.futures import ProcessPoolExecutor
import common as K, ab
TS = "59_62 60_62 61_62 62_62 59_63 60_63 61_64 60_61 52_66 50_76 54_78 38_67 54_57 52_56 63_62 58_60 55_54 87_73 65_63 62_64".split()
def read(t, m):
    from terrain3 import build as B, corridors as C, verdict as V
    from terrain3.spikes import records as R
    tb = R.tile_box(*map(int, t.split("_"))); x = [int(np.floor(tb[0] - m)), int(np.floor(tb[1] - m)), int(np.ceil(tb[2] + m)), int(np.ceil(tb[3] + m))]
    data = B.restrict(R.read_box(x), x); V.attach(data, str(V.VERDICT / f"store-{V.store_key()[0]}"), x); w = B.Work(data, [tb], max(m - 90, 6), None); B.evidence(w)
    dark = shapely.union_all([w.over.buffer(C.SLOT / 2).buffer(-C.SLOT / 2), w.aloft]); return tb, w, {k: w.data[k] for k in ("lines", "areas")}, shapely.union_all([dark, w.roofs])
def one(t):
    from terrain3 import corridors as C
    new, W, O = K.new_lidar(), K.walls(), K.old_walls(); s = {}; same = True; n = 0
    for m in (100, 150):
        tb, w, data, over = read(t, m); L = w.lidar; d = dict(x0=L.x0, y0=L.y0, z=L.z)
        N = new(d, hide=w.hide); same &= all(np.array_equal(getattr(L, k), getattr(N, k), equal_nan=True) for k in ("z", "filled", "range")) and not N.stand.any()
        yy, xx = np.mgrid[0:L.z.shape[0], 0:L.z.shape[1]]; X, Y = (xx + int(L.x0)).astype(np.int64), (yy + int(L.y0)).astype(np.int64)
        gone = ((X * 73856093) ^ (Y * 19349663)) % 200 == 0; z = np.where(gone, np.nan, L.z); n = int(gone.sum()); q = dict(d, z=z)
        a, b = C.Lidar(q, hide=w.hide), new(q, hide=w.hide); same &= all(np.array_equal(getattr(a, k), getattr(b, k), equal_nan=True) for k in ("z", "filled", "range"))
        s[m] = [ab.slim(M.Walls(data, l, tb, over)) for M, l in ((O, a), (W, b))]
    zone = [tb[0] - 72, tb[1] - 72, tb[2] + 72, tb[3] + 72]; return t, same, n, [ab.cmp(s[100][i], s[150][i], zone) for i in (0, 1)]
if __name__ == "__main__":
    assert set(TS) <= set(K.TUNING), set(TS) - set(K.TUNING)
    with ProcessPoolExecutor(int(sys.argv[1])) as ex: R = list(ex.map(one, TS))
    for t, same, n, (b, a) in R: print(t, "Lidar equal bit for bit:", same, "holes", n, "| before: wall %.0f differs %.2f step %.1f kind %.1f" % (b["wall"], b["differs"], b["step"], b["kind"]), "| after: wall %.0f differs %.2f step %.1f kind %.1f" % (a["wall"], a["differs"], a["step"], a["kind"]))
    print("ALL equal", all(r[1] for r in R), "before", {k: round(sum(r[3][0][k] for r in R), 2) for k in ("wall", "differs", "step", "kind", "one")}, "after", {k: round(sum(r[3][1][k] for r in R), 2) for k in ("wall", "differs", "step", "kind", "one")})
