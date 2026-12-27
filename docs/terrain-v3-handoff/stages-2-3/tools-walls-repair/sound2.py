"""the tiles sound.py names: where they differ, and a new read of both against the kept ones"""
import numpy as np, common as K, fresh as F
from concurrent.futures import ProcessPoolExecutor
def eq(d, w, data):
    L, M = d["lidar"], w.lidar; r = {k: int((getattr(L, k) != getattr(M, k)).sum()) for k in ("z", "filled", "range")} if L.z.shape == M.z.shape else "shape"
    f = lambda D: sorted([(l["kind"], l["level"], l["pts"][:, :2].tobytes()) for l in D["lines"]] + [(a["kind"], a["level"], *(g[:, :2].tobytes() for g in a["rings"])) for a in D["areas"]]); return r, "records equal", f(d["data"]) == f(data)
def one(t):
    a, b = K.load(t, 100), K.load(t, 150); L, M = a["lidar"], b["lidar"]; i, j = int(L.x0 - M.x0), int(L.y0 - M.y0); h, w = L.z.shape; D = L.filled != M.filled[j:j + h, i:i + w]; D[:30] = D[-30:] = False; D[:, :30] = D[:, -30:] = False; y, x = np.nonzero(D); o = [t, "differs in columns, rows of", D.shape, (x.min(), x.max(), y.min(), y.max()) if len(x) else None]
    for m, d in ((100, a), (150, b)):
        W = K.walls(); tb, w_, data, over = F.read(t, m); o += [m, *eq(d, w_, data)]
    return o
if __name__ == "__main__":
    with ProcessPoolExecutor(6) as ex:
        for o in ex.map(one, "55_51 59_62 59_63 60_63 62_64 62_65 62_66 76_71 83_90".split()): print(*o)
