"""ab.py JOBS: step 2 (a) and (b). Each tile's walls decided out to tile + 72 m from its own records at 100 and at 150 m; then every tuning edge, from the two tiles' own reads at 100 m.
Differences are metres of line: walls (by where each stretch begins and ends), what a station is told as, steps over 1 mm, and stations only one of them has."""
import pickle, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import common as K
def slim(w): return dict(key=w.keys(), p=w.p, L=w.before + w.after, own=w.own, kind=w.kind, step=w.step, wall=w.wall, gap=np.column_stack([w.before, w.after]), lack=w.lack, gentle=w.gentle)
def cmp(a, b, zone):
    x0, y0, x1, y1 = zone; q = lambda w: (w["p"][:, 0] >= x0) & (w["p"][:, 0] <= x1) & (w["p"][:, 1] >= y0) & (w["p"][:, 1] <= y1)
    za, zb = q(a), q(b); ia = {k: j for j, k in enumerate(a["key"]) if za[j]}; ib = {k: j for j, k in enumerate(b["key"]) if zb[j]}
    both = [k for k in ia if k in ib]; i = np.array([ia[k] for k in both], int); j = np.array([ib[k] for k in both], int)
    one = sum(a["L"][ia[k]] for k in ia if k not in ib) + sum(b["L"][ib[k]] for k in ib if k not in ia)
    onew = sum(a["own"][ia[k]].sum() for k in ia if k not in ib) + sum(b["own"][ib[k]].sum() for k in ib if k not in ia)
    L = a["L"][i]; cov = lambda w, n: np.minimum(w["own"][n].sum(2), w["gap"][n]).sum(1)
    dw = np.minimum(np.abs(a["own"][i] - b["own"][j]).sum((1, 2)), L); s = np.abs(a["step"][i] - b["step"][j]); nan = np.isnan(a["step"][i]) != np.isnan(b["step"][j])
    return dict(line=float(L.sum()), wall=float(cov(a, i).sum()), differs=float(dw[dw > 1e-6].sum() + onew), kind=float(L[a["kind"][i] != b["kind"][j]].sum()), step=float(L[nan | (np.nan_to_num(s) > .001)].sum()), one=float(one), at=np.round(a["p"][i][(dw > 1e-6) | nan | (np.nan_to_num(s) > .001)][:4], 1).tolist())
def one(t):
    W = K.walls(); r = {}
    for m in (100, 150):
        d = K.load(t, m); t0 = time.perf_counter(); w = W.Walls(d["data"], d["lidar"], d["box"], d["over"]); w.geometry(); r[m] = slim(w); r[m]["s"] = time.perf_counter() - t0
    (K.P / "out/w").mkdir(exist_ok=True); (K.P / "out/w" / f"{t}.pkl").write_bytes(pickle.dumps(dict(r[100], box=d["box"])))
    b = d["box"]; return t, cmp(r[100], r[150], [b[0] - 72, b[1] - 72, b[2] + 72, b[3] + 72]), r[100]["s"], max(r[100]["lack"], r[150]["lack"]), len(w.p)
def edge(e):
    a, b = (pickle.loads((K.P / "out/w" / f"{t}.pkl").read_bytes()) for t in e); A, B = a["box"], b["box"]
    return e, cmp(a, b, [max(A[0], B[0]) - 50, max(A[1], B[1]) - 50, min(A[2], B[2]) + 50, min(A[3], B[3]) + 50])
def say(name, R):
    s = {k: round(sum(c[k] for _, c in R), 2) for k in ("line", "wall", "differs", "kind", "step", "one")}; print(name, len(R), s); [print("   ", n, {k: (round(v, 2) if k != "at" else v) for k, v in c.items()}) for n, c in R if c["differs"] or c["kind"] or c["step"] or c["one"]]
if __name__ == "__main__":
    ts = K.TUNING
    with ProcessPoolExecutor(int(sys.argv[1])) as ex:
        R = list(ex.map(one, ts)); E = list(ex.map(edge, K.EDGES))
    sec = np.array([r[2] for r in R]); pickle.dump((R, E), open(K.P / "out/ab.pkl", "wb"))
    say("(a) records 100 against 150 m, inside tile + 72 m; tiles", [(r[0], r[1]) for r in R]); print("largest lack of LiDAR", max(r[3] for r in R))
    say("(b) edges, the ground both tiles have within 50 m (100 m band and 50 m past its ends)", E)
    print("walls out to tile + 72 m, s a tile: median %.1f, mean %.1f, largest %.1f (%s)" % (np.median(sec), sec.mean(), sec.max(), R[int(sec.argmax())][0]))
