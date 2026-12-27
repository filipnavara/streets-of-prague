"""Every deep walk (absent by its tags) that variant V calls clean in the 396 tiles, with its tags and what is over it."""
import sys, json, kit, numpy as np, shapely
from concurrent.futures import ProcessPoolExecutor
def one(j):
    v, w, k = j; u, d, out, kept = kit.tile(w, k)
    if d is None: return []
    E = kit.variant(v)[0]; deep = {x["id"]: x for x in d["ways"] if len(x["pts"]) > 1 and E.absent(x["tags"])}
    if not deep: return []
    r = kept["r"]; m = kit.Mesh(r.mesh.t, r.mesh.owner); j = E.judge(d, out, m, m); box = shapely.union_all([shapely.box(*b) for b in out]); res = []
    for i, x in deep.items():
        l = shapely.LineString(x["pts"][:, :2]).intersection(box)
        if l.length <= 0 or i.split("~")[0] in j["absent"]: continue
        ps = [np.array(p) for g in shapely.get_parts(l) if g.length > .5 for p in E.points(g)]
        f = m.heights_many(np.array(ps)) if ps else []
        op = sum(1 for q in f if q and not any(h < q[0][0] - 1.8 for h, a in q)); 
        res.append([w, k, i, round(l.length, 1), len(ps), "open pts", op, {a: c for a, c in x["tags"].items() if a in ("highway", "level", "layer", "tunnel", "covered", "indoor", "note", "name", "access")},
                    [[(round(h, 1), str(m.owners[a])[:22]) for h, a in q] for q in f[:: max(1, len(f) // 3)]][:4], r.ledger.get(i)])
    return res
if __name__ == "__main__":
    L = [("nine", k) for k in kit.NINE] + [(w, p.stem) for w in ("regions", "census") for p in sorted(kit.MESH[w].glob("*_*.pkl")) if p.stem not in kit.NINE]
    with ProcessPoolExecutor(10) as ex:
        for x in ex.map(one, [(sys.argv[1], *z) for z in L]):
            for q in x: print(*q, flush=True)
