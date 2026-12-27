"""why.py JOBS: what the wall that the station shift moves is, in the run that lacks it."""
import sys, numpy as np, shapely, common as K, cde
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
def near(w, o, n, d):
    """station that owns each sample"""
    out = np.full(o[-1], -1); a = np.round((w.at - w.before) / d[w.piece]).astype(int); b = np.round((w.at + w.after) / d[w.piece]).astype(int)
    for j, (q, x, y) in enumerate(zip(o[w.piece], a, b)): out[q + x:q + y] = j
    return out
def one(t):
    W = K.walls(); D = K.load(t, 100); r = lambda **k: W.Walls(D["data"], D["lidar"], D["box"], D["over"], past=24., **k); w, v = r(), r(shift=.5); c = Counter(); (A, SA, o, n, d), (C, SC, *_) = cde.samples(w), cde.samples(v); k = np.repeat(np.arange(len(n)), n); at = (np.arange(o[-1]) - o[k] + .5) * d[k]; p = w.pieces[k, :2] + (at / w.length[k])[:, None] * (w.pieces[k, 2:] - w.pieces[k, :2]); inb = shapely.intersects_xy(shapely.box(*D["box"]), *p.T); jw, jv = near(w, o, n, d), near(v, o, n, d)
    for X, Y, SX, x, y, jx, jy in ((A, C, SA, w, v, jw, jv), (C, A, SC, v, w, jv, jw)):
        m = np.flatnonzero(X & ~Y & inb & (jx >= 0) & (jy >= 0)); q, h = jy[m], jx[m]; s = np.abs(y.step[q]); tag = np.where(y.kind[q] >= 2, "undecided", np.where(y.kind[q] == 1, "high side", np.where(y.gentle[q], "gentle", np.where(s > .7, "over .7", np.where(s > .35, ".35-.7, no run", "under .35"))))); st = np.where(x.strip[h], "strip", "seen"); big = np.where(SX[m] > .7, ">.7", "<.7"); sh = np.where(x.length[k[m]] < 1, "piece<1", np.where(x.length[k[m]] < 4, "1-4", ">4"))
        for a, b, g, e, l in zip(tag, st, big, sh, d[k[m]]): c["has: " + b + " " + g + " | lacks: " + a] += l; c["length " + e] += l
    return c
if __name__ == "__main__":
    a, b = K.old_sets(); T = Counter()
    with ProcessPoolExecutor(int(sys.argv[1])) as ex:
        for c in ex.map(one, (a + b)[::2]): T.update(c)
    s = sum(v for k, v in T.items() if k.startswith("has")); [print(f"{v:7.0f} m {100 * v / s:5.1f} %  {k}") for k, v in T.most_common()]
