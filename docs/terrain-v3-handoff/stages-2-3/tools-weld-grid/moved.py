"""holes mended or moved: for G's 1-3 point holes, what S (and T) tells within 5 m on the route, and the mesh's floor there; and S's no-floor points where G had none within 0.5 m"""
import json, pickle, sys, collections
from pathlib import Path
import numpy as np, shapely
from terrain3_compare import gate as GA
T3 = Path(__file__).resolve().parents[1] / "runs"; RUNS = sys.argv[1:]
def rep(r, s, t): return json.loads((T3 / r / s / "reports" / f"{t}.json").read_text(encoding="utf-8"))
bare = lambda d: [(p[0], p[1], p[3], p[4]) for p in d["problems"] if p[7] == "no floor at all"]
c = collections.Counter()
for s in ("census", "regions"):
    for f in sorted((T3 / "G" / s / "reports").glob("*.json")):
        t = f.stem; D = {r: rep(r, s, t) for r in ("G", *RUNS)}; b = {r: bare(D[r]) for r in D}
        for r in RUNS:
            for (x, y) in (("G", r), (r, "G")):
                for p in b[y]:
                    if not any(q[0] == p[0] and np.hypot(q[2] - p[2], q[3] - p[3]) <= .5 for q in b[x]): c[f"{s}: no floor in {y}, not in {x}"] += 1
        near = {(round(p[2], 2), round(p[3], 2)) for p in b["G"]}
        for x in GA.faults_of(t, D["G"]):
            if x.status or len(x.points) > 3 or not all((round(a, 2), round(o, 2)) in near for a, o, _ in x.points): continue
            line = f"{s}/{t} {x.kind} {x.route} @{x.at[0]:.2f},{x.at[1]:.2f}"
            for r in RUNS:
                w = [(p[2], p[7][:50]) for p in D[r]["problems"] if p[0] == x.route and np.hypot(p[3] - x.at[0], p[4] - x.at[1]) <= 5]; T = np.asarray(pickle.loads((T3 / r / s / "mesh" / f"{t}.pkl").read_bytes())["r"].mesh.t, float); g = shapely.polygons(T[:, :, :2]); k = np.flatnonzero(shapely.intersects(g, shapely.Point(*x.at)) & (shapely.area(g) > 1e-7)); n = np.cross(T[k, 1] - T[k, 0], T[k, 2] - T[k, 0]); up = np.abs(n[:, 2]) / np.linalg.norm(n, axis=1)
                line += f" | {r}: {collections.Counter(w).most_common(2) or 'nothing told'}; steepest floor there {np.degrees(np.arccos(np.clip(up.min(), 0, 1))):.0f} deg"
            print(line)
print(dict(c))
