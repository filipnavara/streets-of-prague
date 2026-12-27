import json, sys, collections; from pathlib import Path; import numpy as np
T3 = Path(__file__).resolve().parents[1] / "runs"; A, B = sys.argv[1:3]; c = collections.defaultdict(list)
for s in ("census", "regions"):
    for f in sorted((T3 / A / s / "reports").glob("*.json")):
        g = [[(p[0], p[1], p[3], p[4]) for p in json.loads((T3 / r / s / "reports" / f.name).read_text(encoding="utf-8"))["problems"] if p[7] == "no floor at all"] for r in (A, B)]
        for p in g[1]:
            d = min([np.hypot(q[2] - p[2], q[3] - p[3]) for q in g[0] if q[0] == p[0]], default=np.inf)
            if d > .5: c[s, f.stem, p[0], p[1]].append((round(p[2], 1), round(p[3], 1), round(float(d), 1)))
for k, v in c.items(): print(*k, len(v), v[:3])
