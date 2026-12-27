"""Per tile: what HEAD judges of each route point and N does not, or with more slack; own report equality with the builder's."""
import sys, json, time, collections
from concurrent.futures import ProcessPoolExecutor
import numpy as np, shapely, kit
def ev(E, data, out):
    o = {}
    for rid, mode, line, z, _ in E.evidence(data, shapely.union_all([shapely.box(*b) for b in out])):
        p = E.points(line); q = [z(x) for x in p]
        o[rid] = mode, p, np.array([[float(a), float(b)] for a, b in q]).reshape(-1, 2)
    return o
def one(j):
    w, k = j; u, d, out, r = kit.tile(w, k)
    if d is None: return w, k, None
    m = kit.Mesh(r.mesh.t, r.mesh.owner); res = {"rows": []}
    Eh, En = kit.variant("H")[0], kit.variant("N")[0]
    a, b = ev(Eh, d, out), ev(En, d, out); tags = {x["id"]: x["tags"] for x in d["ways"]}
    reached = En.reached(d); 
    rep = {t: kit.judge(t, u, d, out, r, m) for t in ("H", "N")}
    for t, v in (("H", "head"), ("N", "2H")):
        B = kit.builder(v, w, k); res["same " + t] = json.dumps(B.get("features"), sort_keys=True) == json.dumps(rep[t].get("features"), sort_keys=True); res["cl " + t] = [rep[t].get("clusters"), B.get("clusters")]
    absent = {f["route"] for f in rep["N"]["features"] if f["status"] == "absent"}
    for rid, (mode, p, q) in a.items():
        i = rid.split("#")[0]; ab = i.split("~")[0] in absent
        n = b.get(rid)
        if n is None or len(n[2]) != len(q):
            res["rows"].append([rid, mode, "absent" if ab else "gone", len(p) * .5, 0, None, None, p[len(p)//2].tolist(), tags.get(i, {}).get("highway")]); continue
        h, s = q.T; hn, sn = n[2].T; k1 = np.isfinite(h); k2 = np.isfinite(hn)
        lost = k1 & ~k2; loose = k1 & k2 & (sn > s + .05); moved = k1 & k2 & (np.abs(h - hn) > .35); tight = k1 & k2 & (sn < s - .05)
        for name, z in (("unknown", lost), ("looser", loose), ("moved", moved), ("tighter", tight)):
            if z.any(): 
                y = np.flatnonzero(z)[z.sum() // 2]
                res["rows"].append([rid, mode, name, z.sum() * .5, float(np.median((sn - s)[z])) if name != "unknown" else None, float(h[y]), float(hn[y]), p[y].tolist(), tags.get(i, {}).get("highway")])
    res["lying"] = sorted(i for i in reached if i.split("~")[0] not in absent)
    res["reached"] = len(reached); res["absent"] = len(absent); res["m"] = {md: sum(len(p) * .5 for m_, p, _ in a.values() if m_ == md) for md in ("walk", "road", "rail", "tram")}
    return w, k, res
if __name__ == "__main__":
    jobs = int(sys.argv[1]); L = [("nine", k) for k in kit.NINE] + [(w, p.stem) for w in ("regions", "census") for p in sorted(kit.MESH[w].glob("*_*.pkl")) if p.stem not in kit.NINE]
    if len(sys.argv) > 2: L = L[:int(sys.argv[2])]
    t0 = time.time(); f = open(kit.X / "out/cover.jsonl", "w", encoding="utf-8")
    with ProcessPoolExecutor(jobs) as ex:
        for x in ex.map(one, L): f.write(json.dumps(x) + "\n"); f.flush(); print(x[0], x[1], x[2] and (x[2]["same H"], x[2]["same N"], x[2]["cl H"], x[2]["cl N"]), round(time.time() - t0), flush=True)
