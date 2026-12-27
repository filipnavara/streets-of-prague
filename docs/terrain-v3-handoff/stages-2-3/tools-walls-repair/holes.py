"""holes.py JOBS: each tuning tile's kept inputs: holes in LiDAR; nodes walls.py reads that LiDAR hides (its height there is another cell's)"""
import sys, pickle, numpy as np, shapely
from concurrent.futures import ProcessPoolExecutor
import common as K
def one(t):
    W = K.walls(); r = [t]
    for m in (100, 150):
        d = K.load(t, m); L = d["lidar"]; r.append(int((~np.isfinite(L.z)).sum()))
        if m == 100:
            w = W.Walls(d["data"], L, d["box"], d["over"]); j, i = (w.q[:, 1] - L.y0).astype(int), (w.q[:, 0] - L.x0).astype(int); D = np.abs(L.filled[j, i] - L.z[j, i]); r += [len(w.q), int((D > 0).sum()), int((D > .3).sum()), float(D.max()), w.q[D > .3][:3].tolist()]
    return r
if __name__ == "__main__":
    with ProcessPoolExecutor(int(sys.argv[1])) as ex: R = list(ex.map(one, K.TUNING))
    print("tiles", len(R), "holes at 100 / 150 m", sum(r[1] for r in R), sum(r[-1] for r in R)); print("nodes read", sum(r[2] for r in R), "of them hidden", sum(r[3] for r in R), "by over 0.3 m", sum(r[4] for r in R)); [print(*r) for r in R if r[3]]
