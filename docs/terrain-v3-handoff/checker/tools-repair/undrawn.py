"""Walks below ground (below()) that variant V tells nowhere (no cluster of any kind names them) and that are open to the sky for over MEETS on ground, or that the build's own ledger calls unresolved; with HEAD's word."""
import sys, json, kit, numpy as np, shapely
from concurrent.futures import ProcessPoolExecutor
b = lambda s: s.split("#")[0].split("~")[0].split("@")[0]
def names(rep): return {b(p) for f in rep.get("features", []) if f.get("clusters") for p in f["route"].split("+")}
def one(j):
    v, w, k = j; u, d, out, kept = kit.tile(w, k)
    if d is None: return []
    r = kept["r"]; m = kit.Mesh(r.mesh.t, r.mesh.owner); E = kit.variant(v)[0]; rn = kit.judge(v, u, d, out, r, m); rh = kit.judge("head", u, d, out, r, m); N, H = names(rn), names(rh); box = shapely.union_all([shapely.box(*x) for x in out]); res = []
    for x in d["ways"]:
        t = x["tags"]
        if len(x["pts"]) < 2 or not E.below(t): continue
        l = shapely.LineString(x["pts"][:, :2]).intersection(box); i = b(x["id"])
        if l.length <= .5 or i in N: continue
        ps = np.array([p for g in shapely.get_parts(l) if g.length > .5 for p in E.points(g)]); f = m.heights_many(ps)
        on = [str(m.owners[q[0][1]]).split("/")[0] if q and not any(h < q[0][0] - 1.8 for h, a in q) else "" for q in f]; op = sum(bool(o) for o in on)
        led = str(r.ledger.get(x["id"]))
        if op * .5 > 2 or "UNRES" in led: res.append([w, k, x["id"], t["highway"], t.get("level"), t.get("layer"), t.get("tunnel"), t.get("covered"), "m", round(l.length, 1), "open", op * .5, sorted(set(on) - {""}), "HEAD tells" if i in H else "HEAD quiet", led[:90]])
    return res
if __name__ == "__main__":
    L = [("nine", k) for k in kit.NINE] + [(w, p.stem) for w in ("regions", "census") for p in sorted(kit.MESH[w].glob("*_*.pkl")) if p.stem not in kit.NINE]
    with ProcessPoolExecutor(10) as ex:
        for x in ex.map(one, [(sys.argv[1], *z) for z in L]):
            for q in x: print(*q, flush=True)
