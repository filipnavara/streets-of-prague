"""carried.py: in the kept solves of L, how far corners were carried in Land.meet, and how many of those moved over 3 cm have no met corner within reach that is not across a wall"""
import collections, pickle; from pathlib import Path; import numpy as np, shapely
from scipy.spatial import cKDTree
from terrain3.ground import CARRY, MEET
R = Path(__file__).resolve().parents[1] / "runs/L"; tot = collections.Counter(); big = 0
for s in ("census", "regions"):
    for f in sorted((R / s / "mesh").glob("*_*.pkl")):
        r = pickle.loads(f.read_bytes()).get("r")
        if r is None or not hasattr(r, "land"): tot["no land kept"] += 1; continue
        L = r.land; raw = {g: dict(zip(k, L.at(g, np.array(list(k))))) for g, k in L.known.items()}; at = collections.defaultdict(list)
        for g, k in raw.items():
            for p, z in k.items():
                if np.isfinite(z): at[p].append((g, z))
        met = collections.defaultdict(set)
        for p, w in at.items():
            z = [v for _, v in w]
            if len(w) > 1 and max(z) - min(z) < MEET: [met[g].add(p) for g, _ in w]
        for g, k in raw.items():
            m = np.array(sorted(met[g])).reshape(-1, 2)
            for p, z in k.items():
                d = L.known[g][p] - z
                if p in met[g] or not abs(d) > 1e-9: continue
                tot["carried"] += 1; big = max(big, abs(d))
                if abs(d) < .03: continue
                tot["over 3 cm"] += 1; q = m[np.hypot(*(m - p).T) <= CARRY]
                ok = [not (L.walls is not None and shapely.crosses(L.walls, l := shapely.LineString([p, a])) and min(shapely.distance(shapely.intersection(L.walls, l), shapely.points([p, a]))) > .03) for a in q]
                tot["over 3 cm, every met corner across a wall"] += not any(ok); n = min(q.tolist(), key=lambda a: np.hypot(a[0] - p[0], a[1] - p[1])); tot["over 3 cm, strictly crossing a wall line to the nearest"] += bool(L.walls is not None and shapely.crosses(L.walls, shapely.LineString([p, n])))
        pass
        tot["NaN where a height was"] += sum(np.isnan(L.known[g][p]) and np.isfinite(z) for g, k in raw.items() for p, z in k.items())
print(dict(tot), "most", round(big, 3))
