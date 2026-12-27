"""walls.py A B: vertical faces over 0.35 m high of run A that run B has nowhere within 3 cm (or under half as high), and the other way; and what the weld removed: widths, areas, and whether a removed cell stood between floors of the same or other heights."""
import collections, json, pickle, sys
from pathlib import Path
import numpy as np, shapely
T3 = Path(__file__).resolve().parents[1] / "runs"; A, B = (sys.argv + ["", ""])[1:3]; K = Path(__file__).resolve().parents[1]
def load(r, s, t):
    k = pickle.loads((T3 / r / s / "mesh" / f"{t}.pkl").read_bytes()); return k.get("r")
def faces(r):
    T = np.asarray(r.mesh.t, float); own = np.array(r.mesh.owner, object); kind = np.array(r.mesh.kind, object)
    a = np.abs((T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 2, 0] - T[:, 0, 0]) * (T[:, 1, 1] - T[:, 0, 1])) / 2
    v = (a < 1e-6) & (np.ptp(T[:, :, 2], axis=1) > .05); T, own, kind = T[v], own[v], kind[v]
    segs = collections.defaultdict(lambda: [np.inf, -np.inf, set()])
    for q, o in zip(T, own):
        p = q[:, :2]; d = [(np.hypot(*(p[i] - p[j])), i, j) for i, j in ((0, 1), (1, 2), (0, 2))]; L, i, j = max(d)
        if L < .005: continue
        e = tuple(sorted((tuple(np.round(p[i], 3)), tuple(np.round(p[j], 3))))); s = segs[e]; s[0] = min(s[0], q[:, 2].min()); s[1] = max(s[1], q[:, 2].max()); s[2].add(o)
    return segs
def lost(a, b):
    kb = list(b); tree = shapely.STRtree([shapely.LineString(e) for e in kb]); hb = np.array([b[e][1] - b[e][0] for e in kb]); out = []
    for e, (lo, hi, o) in a.items():
        if hi - lo < .35: continue
        l = shapely.LineString(e)
        if l.length < .02: continue
        n = max(int(l.length / .1), 1); pts = [l.interpolate((i + .5) / n, normalized=True) for i in range(n)]; miss = 0
        i, k = tree.query(pts, predicate="dwithin", distance=.03) if len(kb) else (np.array([]), np.array([]))
        for q in range(n):
            h = hb[k[i == q]]
            if not len(h) or h.max() < .5 * (hi - lo): miss += 1
        if miss: out.append((round(l.length * miss / n, 3), round(hi - lo, 2), *map(float, np.round(np.mean(e, 0), 2)), sorted(o)))
    return out
if __name__ == "__main__":
    res = {}; tot = collections.Counter(); W = []; H = []
    for s in ("census", "regions"):
        for f in sorted((T3 / A / s / "mesh").glob("*_*.pkl")):
            a, b = load(A, s, f.stem), load(B, s, f.stem)
            if a is None or b is None: tot["refused"] += 1; continue
            fa, fb = faces(a), faces(b); la, lb = lost(fa, fb), lost(fb, fa); res[f"{s}/{f.stem}"] = {"lost": la, "gained": lb}
            tot["wall m " + A] += sum(shapely.LineString(e).length for e, v in fa.items() if v[1] - v[0] >= .35); tot["wall m " + B] += sum(shapely.LineString(e).length for e, v in fb.items() if v[1] - v[0] >= .35)
            tot["lost m"] += sum(x[0] for x in la); tot["gained m"] += sum(x[0] for x in lb)
            if hasattr(a, "cells") and hasattr(b, "cells"):
                kb = {shapely.normalize(g).wkb for g in b.cells}; gone = [g for g in a.cells if shapely.normalize(g).wkb not in kb]; t = [g for g in gone if g.buffer(-.0099).is_empty]
                tot["cells"] += len(a.cells); tot["thin cells gone"] += len(t); w = [2 * g.area / g.length for g in t]; W += w; big = [g for g in t if not g.buffer(-.01).is_empty]; tot["gone though 2 cm"] += len(big)
                tot["still under 2 cm in B"] += sum(g.buffer(-.0099).is_empty for g in b.cells); tot["area A"] += sum(g.area for g in a.cells); tot["area B"] += sum(g.area for g in b.cells)
    (K / "out" / f"walls-{A}-{B}.json").write_text(json.dumps(res)); print({k: round(v, 2) for k, v in tot.items()}); print("width of removed cells (2A/P) max", max(W) if W else None)
    for w in ("lost", "gained"):
        x = sorted(((*v, k) for k, r in res.items() for v in r[w]), key=lambda v: -v[0] * v[1])[:25]; print(w, len(x)); [print("  ", *v) for v in x]
