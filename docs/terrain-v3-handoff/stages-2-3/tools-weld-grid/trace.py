"""trace.py A B [NOISE]: for each strict name (track, street) of names-A-B.json: at the fault points B has within 5 m, the nearest floor to the running line in A, B, NOISE (height and owner), and a cause by rule. Writes out/trace-A-B.json"""
import collections, json, pickle, sys
from pathlib import Path
import numpy as np, shapely
O = Path(__file__).resolve().parents[1]; A, B = sys.argv[1:3]; R3 = sys.argv[1:4]
names = [q for q in json.loads((O / "out" / f"names-{A}-{B}.json").read_text(encoding="utf-8")) if q["class"] in ("track", "street")]
mem = {}
def mesh(r, s, t):
    if (r, s, t) not in mem:
        m = pickle.loads((O / "runs" / r / s / "mesh" / f"{t}.pkl").read_bytes())["r"].mesh; T = np.asarray(m.t, float); k = np.array([l is not None for l in m.level]); T, own = T[k], np.array(m.owner, object)[k]
        P = json.loads((O / "runs" / r / s / "reports" / f"{t}.json").read_text(encoding="utf-8"))["problems"]; mem[r, s, t] = (T, own, shapely.STRtree(shapely.polygons(T[:, :, :2])), P)
        for k in list(mem)[:-6]: del mem[k]
    return mem[r, s, t]
def floor(r, s, t, x, y, z):
    T, own, tree, _ = mesh(r, s, t); best = (None, "")
    for i in tree.query(shapely.Point(x, y), predicate="intersects"):
        a, b, c = T[i]; n = np.cross(b - a, c - a)
        if abs(n[2]) < 1e-9: continue
        h = a[2] - (n[0] * (x - a[0]) + n[1] * (y - a[1])) / n[2]
        if best[0] is None or abs(h - z) < abs(best[0] - z): best = (h, own[i])
    return best
out = []
for q in names:
    s, t, rid, (x, y) = q["set"], q["tile"], q["route"], q["at"]; pt = {r: [p for p in mesh(r, s, t)[3] if p[0] == rid and np.hypot(p[3] - x, p[4] - y) <= 5] for r in R3}
    key = lambda p: (p[2], round(p[3]), round(p[4])); had = {key(p) for p in pt[A]}; fresh = [p for p in pt[B] if key(p) not in had] or pt[B]; rows = []
    for p in fresh[:40]:
        z = p[5]; f = [floor(r, s, t, p[3], p[4], z) for r in R3]; rows.append((p[2], p[6], f))
    d = [abs(f[1][0] - f[0][0]) for _, _, f in rows if f[0][0] is not None and f[1][0] is not None]; own = collections.Counter(f[1][1].split("/")[0] for *_, f in rows); owA = collections.Counter(f[0][1].split("/")[0] for *_, f in rows)
    md = max(d) if d else None; kind = collections.Counter(p[2] for p in fresh); wa = collections.Counter(p[2] for p in pt[A]); worst = lambda ps: max([abs(p[6]) for p in ps if p[6] is not None and np.isfinite(p[6])] or [0]); wA, wB = worst(pt[A]), worst(pt[B])
    if not pt[A] and md is not None and md < .15: c = "threshold: floors within 0.15 m of before, the checker's step limit is crossed"
    elif pt[A] and abs(wA - wB) < .1: c = "old fault, as large within 5 m; its worst point or its count moved"
    elif own.get("land", 0) >= .5 * len(rows): c = "land beside or under the route read at other nodes"
    elif owA and own and owA.most_common(1)[0][0] != own.most_common(1)[0][0]: c = "another floor is the nearest at the points (cells cut elsewhere)"
    else: c = "the route's own or a crossing floor moved"
    q.update({"cause": c, "moved up to": None if md is None else round(md, 2), "owner A": dict(owA), "owner B": dict(own), "worst A, B": [round(wA, 2), round(wB, 2)], "points": [len(pt[r]) for r in R3], "in noise run": None if len(R3) < 3 else bool(pt[R3[2]]), "fresh": dict(kind)})
    out.append(q)
(O / "out" / f"trace-{A}-{B}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
print(collections.Counter(q["cause"] for q in out)); print("in noise run", sum(bool(q["in noise run"]) for q in out), "of", len(out))
for q in out: print(f"{'*' if '0.05' not in q['item'] else ' '} {q['set'][:3]}/{q['tile']} {q['route']} {q['class'][:2]} {q['state'][:3]} @{q['at'][0]},{q['at'][1]} worst {q['worst A, B']} n {q['points']} moved {q['moved up to']} own {q['owner A']}>{q['owner B']} photo {q['photo']} top {q['top A, B']} {q['fresh']} | {q['cause'][:34]}")
