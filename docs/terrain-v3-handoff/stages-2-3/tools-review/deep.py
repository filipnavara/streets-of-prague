"""deep.py MINE THEIRS: everything a kept solve holds (all that could be pickled), compared piece by piece: my run against s3-fix's.
Left out: `ms` (timings), and `weld`, `grid` and `one`, which the patches add to say how a solve was made."""
import pickle, sys, types; from pathlib import Path
import numpy as np, shapely
N = Path(__file__).resolve().parents[2]; SKIP = {"ms", "weld", "grid", "one"}
def eq(a, b, path, out, depth=0):
    if len(out) > 5 or depth > 12: return
    if type(a).__name__ in ("cKDTree", "STRtree", "KDTree"): return  # (built from what is compared beside them)
    if type(a) is not type(b): out.append((path, "type", type(a).__name__, type(b).__name__)); return
    if isinstance(a, np.ndarray):
        if a.shape != b.shape or a.dtype != b.dtype: out.append((path, "shape")); return
        if a.dtype == object: [eq(x, y, path + "[]", out, depth + 1) for x, y in zip(a.ravel(), b.ravel())]; return
        if a.tobytes() != b.tobytes(): out.append((path, "values"))
    elif isinstance(a, shapely.Geometry):
        if a.wkb != b.wkb: out.append((path, "geometry"))
    elif isinstance(a, dict):
        if list(a) != list(b):
            try: same = set(a) == set(b)
            except TypeError: same = False
            if not same: out.append((path, "keys")); return
        for k in a:
            if k in b: eq(a[k], b[k], f"{path}.{k}"[:120], out, depth + 1)
    elif isinstance(a, (list, tuple)):
        if len(a) != len(b): out.append((path, "length", len(a), len(b))); return
        for i, (x, y) in enumerate(zip(a, b)): eq(x, y, f"{path}[{i}]" if i < 3 else path + "[..]", out, depth + 1)
    elif isinstance(a, (set, frozenset)):
        try:
            if a != b: out.append((path, "set"))
        except Exception: pass
    elif isinstance(a, (str, bytes, int, bool, type(None))):
        if a != b: out.append((path, "value", str(a)[:40], str(b)[:40]))
    elif isinstance(a, float):
        if not (a == b or (a != a and b != b)): out.append((path, "value", a, b))
    elif hasattr(a, "__dict__"):
        skip = SKIP | ({"walls"} if type(a).__name__ == "Land" else set())  # (patch 3 keeps the walls on the land, for its carry)
        eq({k: v for k, v in vars(a).items() if k not in skip}, {k: v for k, v in vars(b).items() if k not in skip}, path, out, depth + 1)
    else:
        try:
            if pickle.dumps(a) != pickle.dumps(b): out.append((path, "pickle", type(a).__name__))
        except Exception: out.append((path, "not compared", type(a).__name__))
n = same = 0; kinds = {}
for s in ("census", "regions"):
    for f in sorted((N / "review-2-3/runs" / sys.argv[1] / s / "mesh").glob("*_*.pkl")):
        a = pickle.loads(f.read_bytes()); b = pickle.loads((N / "s3-fix/runs" / sys.argv[2] / s / "mesh" / f.name).read_bytes()); n += 1; out = []
        ka, kb = set(vars(a["r"])) - SKIP, set(vars(b["r"])) - SKIP
        if ka != kb: out.append(("attributes", sorted(ka ^ kb)))
        eq(a["r"], b["r"], "r", out); same += not out
        for o in out: kinds[o[0] if isinstance(o[0], str) else str(o[0])] = kinds.get(o[0], 0) + 1
        if out and n - same <= 5: print(s, f.stem, out[:4])
print(sys.argv[1], "against s3-fix", sys.argv[2], ":", n, "set-tiles; everything kept is equal on", same, "; kept attributes of the first:", sorted(ka)[:60]); print("what differs, by path:", dict(sorted(kinds.items(), key=lambda x: -x[1])[:15]))
