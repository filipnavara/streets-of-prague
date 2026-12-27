"""cde.py JOBS OUT: step 2 (c), (d), (e) on every tuning tile, from each tile's own 100 m read; walls whole inside the tile.
(c) noise runs against the base, on samples each 5 cm of every piece in the tile: metres that are wall in one run only, over both runs' wall. "Over 0.7": only wall whose own station's step is over 0.7 m in the run that has it.
(d) the probe's own ruler points (P, sl, sp in probe/out/ruler), kept as they are: 2 m each. The strip test is the probe's (strip.py), on these walls.
(e) undecided line."""
import pickle, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np, shapely
import common as K
VAR = {"bars +10 %": dict(start=.77, go=.385), "bars -10 %": dict(start=.63, go=.315), "stations half a spacing on": dict(shift=.5), "stations a quarter on": dict(shift=.25)}
STEP = .05
def samples(w):
    """wall or not, and the step of the station it belongs to, each 5 cm of all pieces"""
    n = np.maximum(np.round(w.length / STEP).astype(int), 1); o = np.r_[0, np.cumsum(n)]; wall = np.zeros(o[-1], bool); st = np.zeros(o[-1]); d = w.length / n
    i, lo, hi = w.spans(); k = w.piece[i]; a, b = np.round(lo / d[k]).astype(int), np.round(hi / d[k]).astype(int)
    for q, x, y, s in zip(o[k], a, b, np.abs(np.nan_to_num(w.step[i]))): wall[q + x:q + y] = True; st[q + x:q + y] = s
    return wall, st, o, n, d
def one(t):
    W = K.walls(); from terrain3.faces import outline
    D = K.load(t, 100); box = D["box"]; run = lambda **k: W.Walls(D["data"], D["lidar"], box, D["over"], past=24., **k); w = run(); g = w.geometry(); B = shapely.box(*box); r = {}
    A, SA, o, n, d = samples(w); k = np.repeat(np.arange(len(n)), n); at = (np.arange(o[-1]) - o[k] + .5) * d[k]; s = w.pieces; p = s[k, :2] + (at / w.length[k])[:, None] * (s[k, 2:] - s[k, :2]); inb = shapely.intersects_xy(B, *p.T); m = lambda q: float(d[k][q & inb].sum())
    r["wall"], r["wall07"] = m(A), m(A & (SA > .7)); r["union"] = g.intersection(B).length; r["c"] = {}
    for name, kw in VAR.items():
        v = run(**kw); C, SC, *_ = samples(v); h = v.geometry()
        r["c"][name] = dict(wall=m(C), wall07=m(C & (SC > .7)), moved=m(A != C), moved07=m(A & ~C & (SA > .7)) + m(C & ~A & (SC > .7)), old=g.intersection(B).difference(h.buffer(.06)).length + h.intersection(B).difference(g.buffer(.06)).length, union=h.intersection(B).length)
    L = w.before + w.after; hs = shapely.union_all([outline(a) for a in D["data"]["areas"] if a["kind"] == "building"]); shapely.prepare(hs); shapely.prepare(D["over"]); q = shapely.points(w.p); inb = shapely.intersects_xy(B, *w.p.T)
    nh, no, h12, o12 = shapely.dwithin(hs, q, .3), shapely.dwithin(D["over"], q, .3), shapely.dwithin(hs, q, 12.), shapely.dwithin(D["over"], q, 12.); on = nh | no; un = w.kind >= 2; f = lambda x: float(L[inb & x].sum())
    r["e"] = {"line": f(True), "open": f(~on), "undecided": f(un), "open undecided": f(~on & un), "open, neither within 12": f(~on & un & ~h12 & ~o12), "edge": f(w.kind == 2), "under": f(w.kind == 3), "blind": f(w.kind == 4), "blind, cover within 12": f((w.kind == 4) & (h12 | o12)), "strip wall": f(w.wall & w.strip), "wall stations": f(w.wall), "gentle over 0.7": f(w.gentle & (np.abs(w.step) > .7))}
    f = K.PROBE / "out/ruler" / f"{t}.pkl"; r["d"] = None
    if f.exists():
        R = pickle.loads(f.read_bytes()); near = {x: R["near"][x] for x in ("today", "af", "st")}; near["walls.py"] = shapely.distance(g, shapely.points(R["P"])) if not g.is_empty else np.full(len(R["P"]), 99.); r["d"] = dict(P=R["P"], sl=R["sl"], sp=R["sp"], near=near, share=R["share"])
    r["strip"] = strip(t, w, box, inb & w.wall & ~on)
    return t, r
def strip(t, w, B, who):
    from terrain3_compare import photo as PH; from terrain3 import sources as S; from terrain3.spikes.records import BBOX
    if t not in K.T["photo-judged tiles inside tuning"]: return None
    pb = [B[0] - 20, B[1] - 20, B[2] + 20, B[3] + 20]; ph, _ = PH.photo(pb, S.Frame(BBOX).crs); out = []; miss = np.isnan(w.side).any(1); L0 = w.before + w.after
    for j in np.flatnonzero(who):
        n = w.left[j] * (1 if w.step[j] > 0 else -1); X = w.width[j].max() if miss[j] else 0.; r = np.arange(-3., X + 3.01, .25); L = []
        for e in (-.5, 0, .5):
            p = w.p[j] + r[:, None] * n + e * w.along[j]; a, b = ((p[:, 1] - pb[1]) / .25).astype(int), ((p[:, 0] - pb[0]) / .25).astype(int); L.append(ph[a, b])
        L = np.array(L); L[~np.isfinite(L)] = np.nan
        if np.isnan(L).any(): out.append((L0[j], X, miss[j], 0, 0, abs(w.step[j]), *w.p[j])); continue
        z = np.median(L, 0); lo, hi = z[r <= -1], z[r >= X + 1]; s = np.median(hi) - np.median(lo); hl = w.far[j].max(), w.far[j].min()
        sm = np.ptp(lo) < .6 and np.ptp(hi) < .6; ok = sm and abs(np.median(hi) - hl[0]) < .6 and abs(np.median(lo) - hl[1]) < .6
        m = max((z[4:] - z[:-4]).max(), 0); out.append((L0[j], X, miss[j], (4 if sm and not ok else 0 if not ok else 1 if s < .35 else 2 if s < .7 else 3), (-1 if sm and not ok and abs(s) < .35 else m / max(s, .1)), abs(w.step[j]), *w.p[j]))
    return np.array(out).reshape(-1, 8)
def table(R, ts, which):
    acc = {}
    for t in ts:
        d = R[t]["d"]
        if d is None: continue
        s = d[which]
        for n, x in d["near"].items(): w = x < .05; acc[n] = acc.get(n, 0) + 2 * np.array([(s == 1).sum(), (s == 3).sum(), ((s == 1) & w).sum(), ((s == 3) & w).sum(), ((s == 3) & (x > 1)).sum(), ((s == 2) & w).sum()])
    print("             level   step | false  right  missed  wall at 0.35-0.7"); [print(f"   {n:9s}", *(f"{v:7d}" for v in q)) for n, q in acc.items()]
def report(R):
    a, b = K.old_sets(); a, b = [t for t in a if t in R], [t for t in b if t in R]
    for name, ts in (("107 tiles of the probe", a + b), (f"all {len(R)} tuning tiles", list(R))):
        S = lambda f: sum(f(R[t]) for t in ts); w, w7, u = S(lambda r: r["wall"]), S(lambda r: r["wall07"]), S(lambda r: r["union"]); print(f"(c) {name}: wall {w:.0f} m (as one geometry {u:.0f}), over 0.7 m {w7:.0f}")
        for v in VAR: c = {k: S(lambda r: r["c"][v][k]) for k in ("wall", "wall07", "moved", "moved07", "old", "union")}; print(f"   {v:28s} wall {c['wall']:.0f}; moved {c['moved']:.0f} m = {100 * c['moved'] / (w + c['wall']):.2f} % of all; over 0.7: {c['moved07']:.0f} m = {100 * c['moved07'] / (w7 + c['wall07']):.2f} %; by the probe's count {100 * c['old'] / (u + c['union']):.2f} %")
        e = {k: S(lambda r: r["e"][k]) for k in next(iter(R.values()))["e"]}; print(f"(e) {name}:", {k: round(v) for k, v in e.items()}, f"-> neither within 12 m: {100 * e['open, neither within 12'] / e['open']:.2f} % of open line; undecided {100 * e['open undecided'] / e['open']:.2f} %")
    ph = K.T["photo-judged tiles inside tuning"]; print("(d) photo mesh,", len(ph), "tiles"); table(R, ph, "sp"); print("(d) LiDAR, the 67 tiles", len(a)); table(R, a, "sl"); print("(d) LiDAR, the other 40", len(b)); table(R, b, "sl")
    A = np.vstack([R[t]["strip"] for t in ph]); print("(d) walls in photo tiles: metres | judged | smooth but off LiDAR (level) | under 0.35 | 0.35-0.7 | over 0.7: abrupt / between / slope")
    for n, m in (("both sides seen", A[:, 2] == 0), ("strips, all", A[:, 2] == 1), ("strip 0-1 m", (A[:, 2] == 1) & (A[:, 1] < 1)), ("strip 1-3 m", (A[:, 2] == 1) & (A[:, 1] >= 1) & (A[:, 1] < 3)), ("strip 3-6 m", (A[:, 2] == 1) & (A[:, 1] >= 3) & (A[:, 1] < 6)), ("strip 6-12 m", (A[:, 2] == 1) & (A[:, 1] >= 6))):
        q = A[m]; s = lambda k: round(q[k, 0].sum()); g = q[:, 3] == 3; j = s((q[:, 3] > 0) & (q[:, 3] < 4)); print(f"   {n:16s} {s(slice(None)):6d} | {j:5d} | {s(q[:, 3] == 4):4d} ({s((q[:, 3] == 4) & (q[:, 4] == -1))}) | {s(q[:, 3] == 1):4d} = {100 * q[q[:, 3] == 1, 0].sum() / max(q[(q[:, 3] > 0) & (q[:, 3] < 4), 0].sum(), 1e-9):.1f} % | {s(q[:, 3] == 2):4d} | {s(g & (q[:, 4] >= .6))} / {s(g & (q[:, 4] < .6) & (q[:, 4] >= .35))} / {s(g & (q[:, 4] < .35))}")
if __name__ == "__main__":
    with ProcessPoolExecutor(int(sys.argv[1])) as ex: R = dict(ex.map(one, K.TUNING))
    pickle.dump(R, open(K.P / "out" / f"{sys.argv[2]}.pkl", "wb")); report(R)
