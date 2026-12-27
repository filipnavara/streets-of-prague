"""sound.py JOBS: the two kept inputs of each tuning tile (100 m, 150 m; read and written apart) against each other where both hold the ground: LiDAR's z, filled and range, and every record whole inside the smaller box"""
import sys, numpy as np
from concurrent.futures import ProcessPoolExecutor
import common as K
def one(t):
    a, b = K.load(t, 100), K.load(t, 150); L, M = a["lidar"], b["lidar"]; i, j = int(L.x0 - M.x0), int(L.y0 - M.y0); h, w = L.z.shape; bad = []
    for k, e in (("z", 0), ("filled", 30), ("range", 30)):
        p, q = getattr(L, k), getattr(M, k)[j:j + h, i:i + w]; s = slice(e, -e or None); n = int((p[s, s] != q[s, s]).sum()); bad += [(k, n)] if n else []
    x0, y0, x1, y1 = a["rec"]; n = 0
    def key(r, P): return [(r["kind"], r["level"], np.round(p, 6).tobytes()) for p in P if (p[:, 0] > x0 + 1).all() and (p[:, 0] < x1 - 1).all() and (p[:, 1] > y0 + 1).all() and (p[:, 1] < y1 - 1).all()]
    for k, f in (("lines", lambda r: [r["pts"][:, :2]]), ("areas", lambda r: [g[:, :2] for g in r["rings"]])):
        A, B = ({q for r in d["data"][k] for q in key(r, f(r))} for d in (a, b)); n += len(A); bad += [(k, len(A - B), len(B - A))] if A != B else []
    return t, n, bad
if __name__ == "__main__":
    with ProcessPoolExecutor(int(sys.argv[1])) as ex: R = list(ex.map(one, K.TUNING))
    print("tiles", len(R), "records compared", sum(r[1] for r in R)); [print(*r) for r in R if r[2]]
