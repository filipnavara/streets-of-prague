"""names.py A B [NOISE]: every name the gate asks for between A and B, faults within 5 m on one route as one (all listed), what stood there in A and stands in B, the photo mesh at the place, and whether NOISE has a fault of the route within 5 m that A lacks. Writes out/names-A-B.json"""
import json, pickle, re, sys
from pathlib import Path
import numpy as np
O = Path(__file__).resolve().parents[1]; A, B = sys.argv[1:3]; noise = sys.argv[3] if len(sys.argv) > 3 else None
d = json.loads((O / "out" / f"gate-{A}-{B}.json").read_text(encoding="utf-8")); rx = re.compile(r"(census|regions)/(\d+_\d+) (\S+) (\S+) @(-?[\d.]+),(-?[\d.]+)")
from terrain3.spikes import records as R; from terrain3 import sources as S; from terrain3_compare import photo as P
ix = json.loads((R.MAP / "index.json").read_text(encoding="utf-8")); crs = S.Frame(R.BBOX).crs; rep = {}
def report(r, s, t):
    if (r, s, t) not in rep: rep[r, s, t] = json.loads((O / "runs" / r / s / "reports" / f"{t}.json").read_text(encoding="utf-8"))["problems"]
    return rep[r, s, t]
def near(r, s, t, rid, x, y, m=5.0): return [p for p in report(r, s, t) if p[0] == rid and np.hypot(p[3] - x, p[4] - y) <= m]
def told(ps):
    c = {}
    for p in ps: c.setdefault(p[2], []).append(p[6])
    return {k: (len(v), None if all(q is None or not np.isfinite(q) for q in v) else round(max((abs(q) for q in v if q is not None and np.isfinite(q))), 2)) for k, v in c.items()}
out = []
for it in d["items"]:
    for n in it.get("names", []):
        m = rx.search(n) if isinstance(n, str) else None
        if not m or it["state"] == "pass": continue
        s, t, rid, kinds, x, y = *m.groups()[:4], float(m[5]), float(m[6]); state = "new" if "[new]" in n else "grown"
        q = {"set": s, "tile": t, "route": rid, "kinds": kinds, "at": [x, y], "state": state, "class": re.search(r"\] (track|street|footpath)", n)[1] if re.search(r"\] (track|street|footpath)", n) else "", "item": it["item"].split(": ", 1)[1], "says": n.split("] ", 1)[-1]}
        old = next((o for o in out if o["route"] == rid and o["class"] == q["class"] and np.hypot(o["at"][0] - x, o["at"][1] - y) <= 5), None)
        if old: old.setdefault("members", []).append(q); continue
        q["before"], q["after"] = told(near(A, s, t, rid, x, y)), told(near(B, s, t, rid, x, y))
        if noise: q["noise run"] = told(near(noise, s, t, rid, x, y))
        box = R.tile_box(*map(int, t.split("_")), ix); i, j = int((y - box[1]) / P.CELL), int((x - box[0]) / P.CELL); w = (slice(max(i - 2, 0), i + 3), slice(max(j - 2, 0), j + 3))
        fl = lambda r: np.load(O / "runs" / r / s / "floors" / f"{t}.npy").astype(float)[w]
        q["top A, B"] = [round(float(np.nanmedian(np.where(np.isfinite(v), v, np.nan))), 2) if np.isfinite(v).any() else None for v in (fl(A), fl(B))]
        try: v = P.photo(box, crs)[0][w]; q["photo"] = round(float(np.nanmedian(v)), 2) if np.isfinite(v).any() else None
        except Exception: q["photo"] = None
        out.append(q)
(O / "out" / f"names-{A}-{B}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
from collections import Counter
print(Counter((q["class"], q["state"], q["item"][:60]) for q in out), "members", sum(len(q.get("members", [])) for q in out))
for q in out: print(f"{q['set']}/{q['tile']} {q['route']} {q['class']} {q['state']} @{q['at'][0]},{q['at'][1]} | {q['says'][:95]} | A {q['before']} B {q['after']} N {q.get('noise run')} | top {q['top A, B']} photo {q['photo']} +{len(q.get('members', []))}")
