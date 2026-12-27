"""gaps.py JOBS: short breaks in walls. Neighbouring stations with no wall, together at most 5 m of line, that meet wall on two sides or more; by what they are told as. 107 tiles, inside the tile."""
import sys, numpy as np, shapely, common as K
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
def one(t):
    W = K.walls(); D = K.load(t, 100); w = W.Walls(D["data"], D["lidar"], D["box"], D["over"], past=24.); n = len(w.p); c = Counter()
    if not n: return c
    a, ha, b, hb = w._joints(); no = ~w.wall; L = w.before + w.after; k = no[a] & no[b]; g = connected_components(coo_matrix((np.ones(k.sum()), (a[k], b[k])), (n, n)), directed=False)[1]
    size = np.bincount(g[no], L[no], n); m = no[a] & w.wall[b]; touch = np.bincount(g[a[m]], minlength=n); short = no & (size[g] <= 5) & (touch[g] >= 2) & shapely.intersects_xy(shapely.box(*D["box"]), *w.p.T)
    kind = np.where(w.kind == 1, "high side's line", np.where(w.kind == 2, "edge of a cover", np.where(w.kind == 3, "under cover", np.where(w.kind == 4, "blind", np.where(w.gentle, "gentle strip", np.where(np.abs(np.nan_to_num(w.step)) > .35, "over 0.35, out of run or other side", "under 0.35"))))))
    for x in np.unique(kind[short]): c[str(x)] = float(L[short & (kind == x)].sum())
    c["gaps"] = len(np.unique(g[short])); c["wall"] = float(np.minimum(w.own.sum(2), np.c_[w.before, w.after]).sum(1)[shapely.intersects_xy(shapely.box(*D["box"]), *w.p.T)].sum()); return c
if __name__ == "__main__":
    a, b = K.old_sets(); T = Counter()
    with ProcessPoolExecutor(int(sys.argv[1])) as ex:
        for c in ex.map(one, a + b): T.update(c)
    print({k: round(v) for k, v in T.most_common()})
