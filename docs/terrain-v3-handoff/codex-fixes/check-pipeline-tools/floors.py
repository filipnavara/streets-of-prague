from common import *
setup("new")
import numpy as np, shapely, collections
from concurrent.futures import ProcessPoolExecutor
from terrain3 import payload
from terrain3.oracle import Mesh
def one(k):
    r = kept(k)["r"]; m = r.mesh; d = data(k); out = []
    T = np.asarray(m.t, float); T4 = np.asarray(m.t, "<f4"); lev = np.array([-99 if l is None else l for l in m.level]); g = np.array(getattr(m, "ground", [False]*len(lev)), bool)
    kinds = np.array(m.kind, object); keys = [x.tobytes() for x in T4]
    out.append((k, "levels", dict(collections.Counter(lev.tolist())), "ground", int(g.sum()), "hasground", hasattr(m, "ground"), "kinds no level", dict(collections.Counter(kinds[lev == -99].tolist())), "kinds with", dict(collections.Counter(kinds[lev > -99].tolist()))))
    nset = len(set(keys)); out.append((k, "tris", len(keys), "distinct f32", nset, "f64 dup", len(keys) - len({x.tobytes() for x in T})))
    dd = collections.defaultdict(list); [dd[x].append(i) for i, x in enumerate(keys)]
    dup = [v for v in dd.values() if len(v) > 1]
    out.append((k, "dups", len(dup), "with different owners", sum(len({m.owner[i] for i in v}) > 1 for v in dup), "different level", sum(len({m.level[i] for i in v}) > 1 for v in dup)))
    a64 = np.linalg.norm(np.cross(T[:,1]-T[:,0], T[:,2]-T[:,0]), axis=1)/2; q = T4.astype(float); a32 = np.linalg.norm(np.cross(q[:,1]-q[:,0], q[:,2]-q[:,0]), axis=1)/2
    out.append((k, "degenerate f64", int((a64 < 1e-9).sum()), "f32", int((a32 < 1e-9).sum()), "f32 rounding max m", float(np.abs(q-T).max())))
    ix = index()
    for n, (dx, dy) in {"whole": (0,0), "e2": (2,0), "corner20cm": (.2,.2), "mid": (125,125), "wminus3": (-3,-3)}.items():
        o = [ix["origin"][0]+dx, ix["origin"][1]+dy]; miss = part = 0; area = 0; bad = []; streets = collections.Counter(); sarea = collections.Counter(); total = 0
        ap = d["tile"]
        for a in range(int((ap[0]+o[0])//250), int((ap[2]+o[0]-1e-6)//250)+1):
            for b in range(int((ap[1]+o[1])//250), int((ap[3]+o[1]-1e-6)//250)+1):
                f = C/"out/new"/k/n/"tiles"/f"{a}_{b}.solved.bin.gz"; box = shapely.box(a*250-o[0], b*250-o[1], (a+1)*250-o[0], (b+1)*250-o[1]).intersection(shapely.box(*ap))
                if box.area < 1e-3: continue
                if not f.exists(): bad.append((a, b, "NO FILE", box.area)); continue
                h, dr, st = payload.read(f.read_bytes())
                have = {(l, x.tobytes()) for l, ts in st for x in ts}
                P = shapely.polygons(T[:, :, :2]); shapely.prepare(box)
                near = shapely.intersects(box, P) & (lev > -99)
                for i in np.flatnonzero(near):
                    total += 1
                    if (int(lev[i]), keys[i]) not in have: miss += 1; area += shapely.intersection(P[i], box).area
                    if g[i] and (0, keys[i]) not in have: part += 1
                # each file's own drawn floors: floor in the SAME file under them?
                ts = np.concatenate([x for _, x in st]) if st else np.zeros((0,3,3)); M = Mesh(ts, [0]*len(ts))
                for kind, x in dr:
                    if kind in ("soffit","wall","lining","web","head","railing","riser","kerb","sleeper","bed"): continue
                    x = x.astype(float); c = x.mean(1); ar = np.linalg.norm(np.cross(x[:,1]-x[:,0], x[:,2]-x[:,0]), axis=1)/2
                    ins = shapely.contains_xy(box, *c[:, :2].T)
                    hs = M.heights_many(c[:, :2]); tol = .12 if kind == "tread" else .02
                    for zz, h_, w, i_ in zip(c[:,2], hs, ar, ins):
                        if w > 1e-4 and not any(abs(v-zz) < tol for v, _ in h_): streets[kind, bool(i_)] += 1; sarea[kind, bool(i_)] += w
        out.append((k, n, "floor tris", total, "missing from file", miss, round(area, 3), "ground missing", part, bad, "drawn without floor", {kk: (streets[kk], round(sarea[kk], 2)) for kk in streets}))
    return out
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        for o in ex.map(one, TILES):
            for x in o: print(*x, flush=True)
