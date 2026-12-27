"""My plants. Whole objects (a passage part, a flight, a street, a track, a tram's way as one owner's connected floor), 12 m stretches of
whatever is ridden, and lowered ceilings; on tiles the builder did not plant. H and N judge each; what each newly tells is compared by route."""
import sys, json, time, zlib, collections
from concurrent.futures import ProcessPoolExecutor
import numpy as np, shapely
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import copy, kit
CHECK = kit.S / "next/s1c-check/out"
SEED = 20260991; VS = ("head", "S2")
USED = set("60_62 59_61 61_62 61_63 60_61 58_64 59_59 61_65 65_65 55_59 61_66 76_39 45_65 60_76 51_53 72_54".split())
NOF = ("wall", "kerb", "lining", "soffit")
def comps(T):
    key = np.round(T.reshape(-1, 3), 2); _, v = np.unique(key, axis=0, return_inverse=True); v = v.reshape(-1, 3); n = v.max() + 1
    g = sparse.coo_matrix((np.ones(len(v) * 2), (np.r_[v[:, 0], v[:, 1]], np.r_[v[:, 1], v[:, 2]])), (n, n)); return connected_components(g, False)[1][v[:, 0]]
def shifted(r, k, dz):
    q = copy.copy(r); q.mesh = copy.copy(r.mesh); sh = np.asarray(r.mesh.t).shape; T = np.array(r.mesh.t, float).reshape(-1, 3, 3)
    if dz is None: T[k] = [[-1e5, -1e5, 0], [-1e5 + 1, -1e5, 0], [-1e5, -1e5 + 1, 0]]
    else: T[k, :, 2] += dz
    q.mesh.t = T.reshape(sh); return q
def news(b, a):
    """{route: points newly told or over .2 worse} from reports b (before), a (after)."""
    old = collections.defaultdict(list); out = collections.defaultdict(list)
    for p in b["problems"]: old[p[0].split("#")[0]].append(p)
    for p in a["problems"]:
        r = p[0].split("#")[0]; v = lambda q: 99 if q[6] is None else abs(q[6])
        if not any(o[2] == p[2] and None not in (o[3], p[3]) and abs(o[3] - p[3]) + abs(o[4] - p[4]) < 1.1 and v(p) <= v(o) + .2 for o in old[r]): out[r].append([p[2], p[3], p[4], p[6], p[7][:70]])
    # (and labels the gate would take for new ones: another way or another check)
    lab = lambda q: {(f["route"], "+".join(c["checks"])): f for f in q["features"] if f["status"] not in ("clean", "faults") for c in f.get("clusters", [])}
    la, lb = lab(a), lab(b)
    for k in la.keys() - lb.keys(): out[k[0].split("~")[0]].append([k[1], *la[k]["at"][:2], None, "label"])
    return out
def one(j):
    w, k, want = j; t0 = time.time(); u, d, out, kept = kit.tile(w, k); r = kept.get("r")
    if d is None: return w, k, []
    rng = np.random.default_rng(zlib.crc32(f"{SEED} {k}".encode())); T = np.asarray(r.mesh.t, float).reshape(-1, 3, 3)
    kind = np.array([str(x) for x in r.mesh.kind], object); own = np.array([str(x) for x in r.mesh.owner], object); fl = ~np.isin(kind, NOF); c = T.mean(1)[:, :2]
    box = shapely.union_all([shapely.box(*b) for b in out]).buffer(-3); inb = shapely.contains_xy(box, *c.T); P = []
    cls = lambda o: "passage" if o.startswith("walk/subway") else "flight" if o.startswith("walk/") else {"road": "street", "rail": "track", "tram": "tram", "deck": None}.get(o.split("/")[0])
    objs = collections.defaultdict(list)
    for o in np.unique(own[fl & inb]):
        q = cls(o)
        if q is None: continue
        i = np.flatnonzero((own == o) & fl)
        lab = comps(T[i])
        for n in np.unique(lab):
            z = i[lab == n]; A = shapely.area(shapely.polygons(T[z][:, :, :2])).sum()
            if inb[z].mean() > .6 and A > (6 if q in ("passage", "flight") else 40): objs[q].append((o, z))
    for q, n in want.items():
        L = objs.get(q, [])
        for i in rng.permutation(len(L))[:n]:
            o, z = L[i]; dz = [None, .6, -.6, .9, -.9, 1.3, -1.3, 1.7, -1.7, .45, -.45][rng.integers(11)]
            P.append(("whole " + q, o, z, dz))
            if q == "passage":   # (with its ceiling and walls, as a solver would misplace it)
                h = shapely.union_all(shapely.polygons(T[z][:, :, :2]).tolist()).buffer(.3); near = np.flatnonzero((own == o) & shapely.intersects_xy(h, *c.T)); P.append(("whole passage and ceiling", o, near, dz if dz else -.9))
    ways = [x for x in d["ways"] if len(x["pts"]) > 1 and x["tags"].get("highway") and "~" not in x["id"]]
    m = kit.Mesh(r.mesh.t, r.mesh.owner); En = kit.variant("S2")[0]
    cov = [x for x in ways if (x["tags"].get("tunnel", "no") != "no" or x["tags"].get("covered", "no") != "no" or En.below(x["tags"])) and not En.absent(x["tags"])]
    for i in rng.permutation(len(cov))[:want.get("stretch", 0)]:
        l = shapely.LineString(cov[i]["pts"][:, :2]).intersection(box)
        if l.is_empty or l.geom_type != "LineString" or l.length < 4: continue
        s = rng.uniform(0, max(0, l.length - 12)); g = shapely.ops.substring(l, s, s + 12); z = np.flatnonzero(fl & (shapely.distance(shapely.points(c), g) < 1.8))
        # (the lowest floor there with another over it, else the only one)
        p = np.array(g.interpolate(.5, normalized=True).coords[0]); h = m.heights(*p)
        if not h or not len(z): continue
        lo = min(a for a, _ in h); z = z[np.abs(T[z].mean(1)[:, 2] - lo) < 1.5]
        if len(z): P.append(("covered stretch", cov[i]["id"], z, [None, .6, -.6, .9, -.9, 1.3, -1.3][rng.integers(7)]))
    roof = [x for x in ways if x["tags"]["highway"] in En.ROADS and x["tags"].get("tunnel", "no") != "no"]
    for x in roof[:want.get("ceiling", 0)]:
        l = shapely.LineString(x["pts"][:, :2]).intersection(box)
        z = np.flatnonzero((kind == "soffit") & (shapely.distance(shapely.points(c), l) < 4)) if not l.is_empty else []
        if len(z): P.append(("ceiling", x["id"], z, float([-.5, -1., -2.][rng.integers(3)])))
    base = {v: kit.judge(v, u, d, out, r, m) for v in VS}; res = []
    for q, o, z, dz in P:
        s = shifted(r, z, dz); ms = kit.Mesh(s.mesh.t, s.mesh.owner); a = {v: kit.judge(v, u, d, out, s, ms) for v in VS}; e = {v: news(base[v], a[v]) for v in a}
        xy = c[z]; near = lambda f: any(cKDTree(xy).query([q_[1], q_[2]])[0] < 6 for v in f.values() for q_ in v if q_[1] is not None)
        lost = {i: v[:2] + [len(v)] for i, v in e["head"].items() if i not in e["S2"]}
        res.append({"kind": q, "owner": o, "dz": dz, "at": xy.mean(0).round(1).tolist(), "tri": len(z), "H": len(e["head"]), "N": len(e["S2"]), "nearH": near(e["head"]), "nearN": near(e["S2"]), "lost": lost, "stood": {i: [f["status"] for f in base["S2"]["features"] if f["route"].split("#")[0] == i][:2] for i in lost}, "gained": [i for i in e["S2"] if i not in e["head"]][:5]})
    return w, k, res, round(time.time() - t0)
if __name__ == "__main__":
    import shapely.ops
    jobs = int(sys.argv[1]); und, oth = [], []
    for l in open(CHECK / "cover.jsonl", encoding="utf-8"):
        w, k, x = json.loads(l)
        if x is None or k in USED: continue
        (und if any(q[1] == "walk" and q[2] in ("moved", "tighter", "absent", "looser") for q in x["rows"]) else oth).append((w, k))
    rng = np.random.default_rng(SEED); oth = [oth[i] for i in rng.permutation(len(oth))[:40]]
    J = [(w, k, dict(passage=4, flight=2, street=2, track=1, tram=1, stretch=3, ceiling=2)) for w, k in und] + [(w, k, dict(street=2, track=2, tram=2, stretch=2, ceiling=1)) for w, k in oth]
    if len(sys.argv) > 3:   # (named tiles, more in each, another seed's places: OUT W,K W,K ..)
        J = [(*x.split(","), dict(passage=8, flight=8, street=8, track=4, tram=3, stretch=14, ceiling=4)) for x in sys.argv[4:]]
    print(len(und), "tiles with walks below,", len(oth), "others", flush=True)
    if len(sys.argv) == 3: J = J[:int(sys.argv[2])]
    f = open(kit.X / ("out/" + (sys.argv[3] if len(sys.argv) > 3 else "plants") + ".jsonl"), "w", encoding="utf-8")
    with ProcessPoolExecutor(jobs) as ex:
        for x in ex.map(one, J): f.write(json.dumps(x) + "\n"); f.flush(); print(x[0], x[1], len(x[2]), x[3:], flush=True)
